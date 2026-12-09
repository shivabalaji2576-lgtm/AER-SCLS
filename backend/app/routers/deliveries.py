"""Relief Delivery Management & live tracking endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET, ROLE_PARTNER, require_roles
from app.database import get_db
from app.models import DeliveryOrder, DeliveryTracking, SupplyAllocation, User, Vehicle
from app.schemas import AssignVehicleRequest
from app.services.notification_service import create_notification
from app.services.optimization_service import calculate_cargo_weight_kg


router = APIRouter(prefix="/api/deliveries", tags=["Relief Deliveries"])


def _serialize_delivery(d: DeliveryOrder, include_tracking: bool = False) -> dict:
    data = {
        "id": d.id,
        "order_code": d.order_code,
        "request_id": d.request_id,
        "incident_id": d.incident_id,
        "warehouse_id": d.warehouse_id,
        "warehouse_name": d.warehouse.name if d.warehouse else None,
        "destination_name": d.request.destination_name if d.request else None,
        "destination_lat": d.request.destination_lat if d.request else None,
        "destination_lng": d.request.destination_lng if d.request else None,
        "priority": d.request.priority if d.request else "High",
        "vehicle_id": d.vehicle_id,
        "vehicle": {
            "id": d.vehicle.id,
            "vehicle_code": d.vehicle.vehicle_code,
            "registration_number": d.vehicle.registration_number,
            "vehicle_type": d.vehicle.vehicle_type,
            "availability_status": d.vehicle.availability_status,
            "operational_status": d.vehicle.operational_status,
            "latitude": d.vehicle.latitude,
            "longitude": d.vehicle.longitude,
            "driver_name": d.vehicle.driver.name if d.vehicle.driver else "Unassigned",
            "driver_phone": d.vehicle.driver.phone if d.vehicle.driver else "",
        }
        if d.vehicle
        else None,
        "status": d.status,
        "cargo_summary": d.cargo_summary or {},
        "route_geometry": d.route_geometry or [],
        "alternative_routes": d.alternative_routes or [],
        "distance_km": d.distance_km,
        "estimated_duration_min": d.estimated_duration_min,
        "route_provider": d.route_provider,
        "route_safety_note": d.route_safety_note,
        "progress_pct": d.progress_pct,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    }
    if include_tracking:
        data["tracking_history"] = [
            {
                "id": t.id,
                "latitude": t.latitude,
                "longitude": t.longitude,
                "status": t.status,
                "event_note": t.event_note,
                "is_simulated": t.is_simulated,
                "recorded_at": t.recorded_at.isoformat() if t.recorded_at else None,
            }
            for t in sorted(d.tracking_points or [], key=lambda x: x.id, reverse=True)
        ]
    return data


@router.get("")
def list_deliveries(status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(DeliveryOrder).options(
        joinedload(DeliveryOrder.warehouse),
        joinedload(DeliveryOrder.request),
        joinedload(DeliveryOrder.vehicle),
    )
    if status:
        q = q.filter(DeliveryOrder.status == status)
    rows = q.order_by(DeliveryOrder.id.desc()).all()
    return [_serialize_delivery(d) for d in rows]


@router.get("/{delivery_id}")
def get_delivery_detail(delivery_id: int, db: Session = Depends(get_db)):
    d = (
        db.query(DeliveryOrder)
        .options(
            joinedload(DeliveryOrder.warehouse),
            joinedload(DeliveryOrder.request),
            joinedload(DeliveryOrder.vehicle),
            joinedload(DeliveryOrder.tracking_points),
        )
        .filter(DeliveryOrder.id == delivery_id)
        .first()
    )
    if not d:
        raise HTTPException(status_code=404, detail="Delivery order not found")
    return _serialize_delivery(d, include_tracking=True)


@router.post("/{delivery_id}/advance")
def advance_delivery_progress(
    delivery_id: int,
    mark_delivered: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET, ROLE_PARTNER])),
):
    d = (
        db.query(DeliveryOrder)
        .options(joinedload(DeliveryOrder.vehicle), joinedload(DeliveryOrder.request))
        .filter(DeliveryOrder.id == delivery_id)
        .first()
    )
    if not d:
        raise HTTPException(status_code=404, detail="Delivery order not found")
    if d.status in ("Delivered", "Cancelled"):
        return _serialize_delivery(d)
    if d.status == "Pending Approval":
        raise HTTPException(status_code=400, detail="Delivery must be approved & dispatched first.")

    geom = d.route_geometry or []
    new_pct = 100 if mark_delivered else min(100, d.progress_pct + 35)
    d.progress_pct = new_pct
    lat = d.request.destination_lat if d.request else 16.5
    lng = d.request.destination_lng if d.request else 80.6
    if geom:
        idx = min(len(geom) - 1, int((new_pct / 100.0) * (len(geom) - 1)))
        lat, lng = geom[idx]

    if new_pct >= 100:
        d.status = "Delivered"
        if d.request:
            d.request.status = "Delivered"
            allocs = db.query(SupplyAllocation).filter(SupplyAllocation.request_id == d.request_id).all()
            for a in allocs:
                if a.status == "Dispatched":
                    a.status = "Delivered"
        if d.vehicle:
            d.vehicle.availability_status = "Available"
            d.vehicle.current_assignment = None
            d.vehicle.latitude = lat
            d.vehicle.longitude = lng
        create_notification(
            db,
            title=f"Relief Delivery Completed: {d.order_code}",
            message=f"Supplies delivered to {d.request.destination_name if d.request else 'destination'}.",
            category="delivery_completed",
            severity="success",
            reference_type="delivery_order",
            reference_id=str(d.id),
        )
    else:
        d.status = "In Transit"
        if d.vehicle:
            d.vehicle.latitude = lat
            d.vehicle.longitude = lng

    db.add(
        DeliveryTracking(
            delivery_order_id=d.id,
            vehicle_id=d.vehicle_id,
            latitude=lat,
            longitude=lng,
            status=d.status,
            event_note=f"Delivery progress updated to {new_pct}% (simulated telemetry).",
            is_simulated=True,
        )
    )
    db.commit()
    db.refresh(d)
    return _serialize_delivery(d)


@router.post("/{delivery_id}/assign-vehicle")
def assign_vehicle_to_delivery(
    delivery_id: int,
    payload: AssignVehicleRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET])),
):
    """Manually assign or reassign an available vehicle with strict capacity & duplicate guards."""
    d = (
        db.query(DeliveryOrder)
        .options(joinedload(DeliveryOrder.vehicle), joinedload(DeliveryOrder.request))
        .filter(DeliveryOrder.id == delivery_id)
        .first()
    )
    if not d:
        raise HTTPException(status_code=404, detail="Delivery order not found")
    if d.status in ("Delivered", "Cancelled"):
        raise HTTPException(status_code=400, detail=f"Cannot assign vehicle to a {d.status} order.")

    v = db.query(Vehicle).filter(Vehicle.id == payload.vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if v.operational_status != "Operational" or v.availability_status != "Available":
        raise HTTPException(
            status_code=409,
            detail=f"Vehicle {v.vehicle_code} is unavailable ({v.availability_status} / {v.operational_status}).",
        )

    dup_order = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.vehicle_id == v.id,
            DeliveryOrder.id != d.id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .first()
    )
    if dup_order:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate vehicle assignment prevented: {v.vehicle_code} is already assigned to {dup_order.order_code}.",
        )

    cargo_kg = calculate_cargo_weight_kg(d.cargo_summary or {})
    if v.load_capacity_kg < cargo_kg:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient vehicle capacity: cargo is {cargo_kg} kg, {v.vehicle_code} max capacity is {v.load_capacity_kg} kg.",
        )

    if d.vehicle and d.vehicle.id != v.id:
        if d.vehicle.operational_status == "Operational":
            d.vehicle.availability_status = "Available"
        d.vehicle.current_assignment = None

    d.vehicle_id = v.id
    v.availability_status = (
        "In Transit" if d.status in ("Dispatched", "In Transit", "Rerouted") else "Assigned"
    )
    v.current_assignment = d.order_code
    db.add(
        DeliveryTracking(
            delivery_order_id=d.id,
            vehicle_id=v.id,
            latitude=v.latitude,
            longitude=v.longitude,
            status=d.status,
            event_note=f"Vehicle {v.vehicle_code} assigned ({v.load_capacity_kg} kg capacity).",
            is_simulated=True,
        )
    )
    db.commit()
    db.refresh(d)
    return _serialize_delivery(d)
