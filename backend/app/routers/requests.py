"""Emergency Supply Request CRUD, AI priority, approval, and safe cancellation."""

from datetime import datetime, timezone
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, require_roles
from app.database import get_db
from app.models import (
    DeliveryOrder,
    DisasterIncident,
    InventoryItem,
    InventoryTransaction,
    SupplyAllocation,
    SupplyRequest,
    User,
)
from app.schemas import SupplyRequestCreate, SupplyRequestUpdate
from app.services.agents.orchestrator import approve_and_dispatch_workflow, run_full_emergency_workflow
from app.services.notification_service import create_notification
from app.services.optimization_service import compute_supply_demand


router = APIRouter(prefix="/api/supply-requests", tags=["Supply Requests"])


def _serialize_request(r: SupplyRequest) -> dict:
    return {
        "id": r.id,
        "request_code": r.request_code,
        "incident_id": r.incident_id,
        "affected_location_id": r.affected_location_id,
        "requesting_org": r.requesting_org,
        "destination_name": r.destination_name,
        "destination_lat": r.destination_lat,
        "destination_lng": r.destination_lng,
        "population_affected": r.population_affected,
        "required_supplies": r.required_supplies or {},
        "priority": r.priority,
        "ai_recommended_priority": r.ai_recommended_priority,
        "required_by": r.required_by,
        "status": r.status,
        "human_approved": r.human_approved,
        "approved_at": r.approved_at.isoformat() if r.approved_at else None,
        "notes": r.notes,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.get("")
def list_supply_requests(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    incident_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(SupplyRequest)
    if status:
        q = q.filter(SupplyRequest.status == status)
    if priority:
        q = q.filter(SupplyRequest.priority == priority)
    if incident_id:
        q = q.filter(SupplyRequest.incident_id == incident_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(SupplyRequest.destination_name.ilike(like) | SupplyRequest.request_code.ilike(like))
    rows = q.order_by(SupplyRequest.created_at.desc(), SupplyRequest.id.desc()).all()
    return [_serialize_request(r) for r in rows]


@router.get("/{request_id}")
def get_supply_request_detail(request_id: int, db: Session = Depends(get_db)):
    from sqlalchemy.orm import joinedload

    req = (
        db.query(SupplyRequest)
        .options(
            joinedload(SupplyRequest.incident),
            joinedload(SupplyRequest.allocations).joinedload(SupplyAllocation.warehouse),
            joinedload(SupplyRequest.delivery_orders).joinedload(DeliveryOrder.vehicle),
            joinedload(SupplyRequest.delivery_orders).joinedload(DeliveryOrder.tracking_points),
        )
        .filter(SupplyRequest.id == request_id)
        .first()
    )
    if not req:
        raise HTTPException(status_code=404, detail="Supply request not found")

    data = _serialize_request(req)
    data["incident"] = (
        {
            "id": req.incident.id,
            "incident_code": req.incident.incident_code,
            "title": req.incident.title,
            "disaster_type": req.incident.disaster_type,
            "severity": req.incident.severity,
        }
        if req.incident
        else None
    )
    data["allocations"] = [
        {
            "id": al.id,
            "warehouse_id": al.warehouse_id,
            "warehouse_name": al.warehouse.name if al.warehouse else f"WH-{al.warehouse_id}",
            "category": al.category,
            "quantity_allocated": al.quantity_allocated,
            "status": al.status,
            "created_at": al.created_at.isoformat() if al.created_at else None,
        }
        for al in (req.allocations or [])
    ]
    data["delivery_orders"] = [
        {
            "id": d.id,
            "order_code": d.order_code,
            "status": d.status,
            "distance_km": d.distance_km,
            "estimated_duration_min": d.estimated_duration_min,
            "progress_pct": d.progress_pct,
            "vehicle_code": d.vehicle.vehicle_code if d.vehicle else None,
            "tracking_history": [
                {
                    "status": t.status,
                    "event_note": t.event_note,
                    "recorded_at": t.recorded_at.isoformat() if t.recorded_at else None,
                }
                for t in sorted(d.tracking_points or [], key=lambda x: x.id, reverse=True)
            ],
        }
        for d in (req.delivery_orders or [])
    ]
    return data


@router.post("", status_code=201)
def create_supply_request(
    payload: SupplyRequestCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Referenced incident not found")

    supplies = payload.required_supplies or compute_supply_demand(
        payload.population_affected, payload.priority, inc.disaster_type
    )
    ai_rec = "Critical" if (payload.population_affected >= 450 or payload.priority == "Critical") else payload.priority
    req = SupplyRequest(
        request_code=f"REQ-{uuid.uuid4().hex[:5].upper()}",
        incident_id=payload.incident_id,
        affected_location_id=payload.affected_location_id,
        requesting_org=payload.requesting_org,
        destination_name=payload.destination_name,
        destination_lat=payload.destination_lat,
        destination_lng=payload.destination_lng,
        population_affected=payload.population_affected,
        required_supplies=supplies,
        priority=payload.priority,
        ai_recommended_priority=ai_rec,
        required_by=payload.required_by,
        status="Pending",
        notes=payload.notes,
    )
    db.add(req)
    create_notification(
        db,
        title=f"New Emergency Supply Request ({req.priority})",
        message=f"Request {req.request_code} created for {req.destination_name} ({req.population_affected} affected).",
        category="emergency_request",
        severity="critical" if req.priority == "Critical" else "high",
        reference_type="supply_request",
        reference_id=str(req.id),
    )
    db.commit()
    db.refresh(req)
    return _serialize_request(req)


@router.put("/{request_id}")
def update_supply_request(
    request_id: int,
    payload: SupplyRequestUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    req = db.query(SupplyRequest).filter(SupplyRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Supply request not found")
    for field in ("priority", "requesting_org", "required_by", "required_supplies", "status", "notes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(req, field, val)
    db.commit()
    db.refresh(req)
    return _serialize_request(req)


@router.post("/{request_id}/approve")
def approve_supply_request(
    request_id: int,
    dispatch_now: bool = True,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    req = db.query(SupplyRequest).filter(SupplyRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Supply request not found")
    if req.status == "Cancelled":
        raise HTTPException(status_code=400, detail="Cannot approve a cancelled request")

    req.human_approved = True
    req.approved_by = user.id
    req.approved_at = datetime.now(timezone.utc)
    if req.status in ("Pending", "Analyzing"):
        req.status = "Approved"
    db.commit()

    if dispatch_now:
        res = run_full_emergency_workflow(
            db,
            incident_id=req.incident_id,
            request_ids=[req.id],
            approve_human_gate=True,
            trigger_type="request_approved_dispatch",
            approved_by_user_id=user.id,
        )
        return {"approved": True, "request_id": req.id, "workflow": res}

    return {"approved": True, "request_id": req.id}


@router.post("/{request_id}/cancel")
def cancel_supply_request(
    request_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    req = db.query(SupplyRequest).filter(SupplyRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Supply request not found")
    if req.status in ("Delivered", "Cancelled"):
        raise HTTPException(status_code=400, detail=f"Request is already {req.status}")

    # Release reserved inventory safely inside transaction
    allocs = (
        db.query(SupplyAllocation)
        .filter(SupplyAllocation.request_id == req.id, SupplyAllocation.status == "Reserved")
        .all()
    )
    for al in allocs:
        item = db.query(InventoryItem).filter(InventoryItem.id == al.inventory_item_id).first()
        if item:
            prev_avail = item.available_stock
            item.reserved_stock = max(0, item.reserved_stock - al.quantity_allocated)
            db.add(
                InventoryTransaction(
                    inventory_item_id=item.id,
                    warehouse_id=al.warehouse_id,
                    transaction_type="RELEASE",
                    quantity_change=al.quantity_allocated,
                    previous_stock=prev_avail,
                    new_stock=item.available_stock,
                    reference_type="supply_request_cancel",
                    reference_id=req.request_code,
                    notes=f"Released reservation on cancellation by {user.username}",
                    performed_by=user.id,
                )
            )
        al.status = "Released"

    # Cancel active/pending delivery orders and release assigned operational vehicles
    active_orders = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.request_id == req.id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .all()
    )
    for order in active_orders:
        order.status = "Cancelled"
        if order.vehicle:
            if order.vehicle.operational_status == "Operational":
                order.vehicle.availability_status = "Available"
            order.vehicle.current_assignment = None

    req.status = "Cancelled"
    db.commit()
    return {"cancelled": True, "request_id": req.id}
