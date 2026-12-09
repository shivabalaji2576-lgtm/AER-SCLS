"""Disaster monitoring, incident CRUD, image uploads, and weather integration."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import uuid
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session, joinedload

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, get_optional_user, require_roles
from app.config import settings
from app.database import get_db
from app.models import (
    AffectedLocation,
    DeliveryOrder,
    DisasterIncident,
    SupplyRequest,
    User,
    WorkflowRun,
)
from app.schemas import AffectedLocationCreate, AffectedLocationUpdate, IncidentCreate, IncidentUpdate
from app.services.agents.orchestrator import run_full_emergency_workflow
from app.services.notification_service import create_notification
from app.services.optimization_service import compute_supply_demand
from app.services.weather_service import get_weather_for_coordinates


router = APIRouter(prefix="/api/incidents", tags=["Disasters"])


def _serialize_incident(inc: DisasterIncident, include_details: bool = False) -> dict:
    base = {
        "id": inc.id,
        "incident_code": inc.incident_code,
        "title": inc.title,
        "disaster_type": inc.disaster_type,
        "location_name": inc.location_name,
        "latitude": inc.latitude,
        "longitude": inc.longitude,
        "severity": inc.severity,
        "population_affected": inc.population_affected,
        "estimated_requirements": inc.estimated_requirements or {},
        "status": inc.status,
        "description": inc.description,
        "image_url": inc.image_url,
        "weather_snapshot": inc.weather_snapshot or {},
        "ai_analysis": inc.ai_analysis or {},
        "is_simulated": inc.is_simulated,
        "affected_locations": [
            {
                "id": loc.id,
                "name": loc.name,
                "location_type": loc.location_type,
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "population_affected": loc.population_affected,
                "priority": loc.priority,
                "access_status": loc.access_status,
                "notes": loc.notes,
            }
            for loc in (inc.affected_locations or [])
        ],
        "created_at": inc.created_at.isoformat() if inc.created_at else None,
        "updated_at": inc.updated_at.isoformat() if inc.updated_at else None,
    }
    if include_details:
        base["delivery_orders"] = [
            {
                "id": d.id,
                "order_code": d.order_code,
                "status": d.status,
                "distance_km": d.distance_km,
                "estimated_duration_min": d.estimated_duration_min,
                "progress_pct": d.progress_pct,
                "vehicle_code": d.vehicle.vehicle_code if d.vehicle else None,
                "vehicle_type": d.vehicle.vehicle_type if d.vehicle else None,
                "destination": d.request.destination_name if d.request else None,
            }
            for d in (inc.delivery_orders or [])
        ]
        base["supply_requests"] = [
            {
                "id": r.id,
                "request_code": r.request_code,
                "destination_name": r.destination_name,
                "population_affected": r.population_affected,
                "priority": r.priority,
                "ai_recommended_priority": r.ai_recommended_priority,
                "status": r.status,
                "human_approved": r.human_approved,
                "required_supplies": r.required_supplies,
            }
            for r in (inc.supply_requests or [])
        ]
    return base


@router.get("")
def list_incidents(
    disaster_type: Optional[str] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    q = db.query(DisasterIncident).options(joinedload(DisasterIncident.affected_locations))
    if disaster_type:
        q = q.filter(DisasterIncident.disaster_type == disaster_type)
    if severity:
        q = q.filter(DisasterIncident.severity == severity)
    if status:
        q = q.filter(DisasterIncident.status == status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            DisasterIncident.title.ilike(like)
            | DisasterIncident.location_name.ilike(like)
            | DisasterIncident.incident_code.ilike(like)
        )
    total = q.count()
    rows = (
        q.order_by(DisasterIncident.created_at.desc(), DisasterIncident.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_incident(r) for r in rows],
    }


@router.get("/{incident_id}")
def get_incident_detail(incident_id: int, db: Session = Depends(get_db)):
    inc = (
        db.query(DisasterIncident)
        .options(
            joinedload(DisasterIncident.affected_locations),
            joinedload(DisasterIncident.supply_requests),
            joinedload(DisasterIncident.delivery_orders).joinedload(DeliveryOrder.vehicle),
            joinedload(DisasterIncident.delivery_orders).joinedload(DeliveryOrder.request),
        )
        .filter(DisasterIncident.id == incident_id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    data = _serialize_incident(inc, include_details=True)
    runs = (
        db.query(WorkflowRun)
        .filter(WorkflowRun.incident_id == incident_id)
        .order_by(WorkflowRun.id.desc())
        .limit(10)
        .all()
    )
    data["workflow_runs"] = [
        {
            "id": r.id,
            "run_code": r.run_code,
            "status": r.status,
            "current_step": r.current_step,
            "ai_execution_mode": r.ai_execution_mode,
            "explanation": r.explanation,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]
    return data


@router.post("", status_code=201)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    weather = get_weather_for_coordinates(
        payload.latitude, payload.longitude, payload.disaster_type
    )
    est = payload.estimated_requirements or compute_supply_demand(
        payload.population_affected, payload.severity, payload.disaster_type
    )
    code = f"INC-{datetime.now(timezone.utc).strftime('%Y')}-{uuid.uuid4().hex[:4].upper()}"
    inc = DisasterIncident(
        incident_code=code,
        title=payload.title,
        disaster_type=payload.disaster_type,
        location_name=payload.location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        severity=payload.severity,
        population_affected=payload.population_affected,
        estimated_requirements=est,
        status="Active",
        description=payload.description,
        weather_snapshot=weather,
        is_simulated=payload.is_simulated,
        created_by=user.id,
    )
    db.add(inc)
    db.flush()

    if payload.affected_locations:
        for loc in payload.affected_locations:
            db.add(
                AffectedLocation(
                    incident_id=inc.id,
                    name=loc.name,
                    location_type=loc.location_type,
                    latitude=loc.latitude,
                    longitude=loc.longitude,
                    population_affected=loc.population_affected,
                    priority=loc.priority,
                    access_status=loc.access_status,
                    notes=loc.notes,
                )
            )
    else:
        db.add(
            AffectedLocation(
                incident_id=inc.id,
                name=payload.location_name,
                location_type="Zone",
                latitude=payload.latitude,
                longitude=payload.longitude,
                population_affected=payload.population_affected,
                priority=payload.severity,
                access_status="Accessible",
            )
        )

    create_notification(
        db,
        title=f"New {payload.severity} {payload.disaster_type} Incident: {code}",
        message=f"{payload.title} at {payload.location_name} ({payload.population_affected} affected).",
        category="disaster_alert",
        severity="critical" if payload.severity == "Critical" else "high",
        reference_type="incident",
        reference_id=str(inc.id),
    )
    db.commit()

    workflow_res = None
    if payload.run_ai_pipeline:
        workflow_res = run_full_emergency_workflow(
            db,
            incident_id=inc.id,
            approve_human_gate=False,
            trigger_type="incident_created",
        )

    db.refresh(inc)
    out = _serialize_incident(inc)
    if workflow_res:
        out["workflow"] = workflow_res
    return out


@router.put("/{incident_id}")
def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    for field in ("title", "severity", "population_affected", "status", "description", "estimated_requirements"):
        val = getattr(payload, field)
        if val is not None:
            setattr(inc, field, val)
    db.commit()
    db.refresh(inc)
    return _serialize_incident(inc)


@router.post("/{incident_id}/image")
async def upload_incident_image(
    incident_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: Optional[User] = Depends(get_optional_user),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")

    ext = Path(file.filename or "image.jpg").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, WEBP images are supported")

    filename = f"inc_{incident_id}_{uuid.uuid4().hex[:8]}{ext}"
    dest = Path(settings.UPLOAD_DIR) / filename
    content = await file.read()
    dest.write_bytes(content)

    inc.image_url = f"/uploads/{filename}"
    db.commit()
    return {"incident_id": incident_id, "image_url": inc.image_url}


@router.post("/{incident_id}/refresh-weather")
def refresh_incident_weather(incident_id: int, db: Session = Depends(get_db)):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    weather = get_weather_for_coordinates(inc.latitude, inc.longitude, inc.disaster_type)
    inc.weather_snapshot = weather
    db.commit()
    return weather


@router.post("/{incident_id}/close")
def close_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    inc.status = "Resolved"
    db.commit()
    db.refresh(inc)
    return _serialize_incident(inc)


@router.delete("/{incident_id}")
def delete_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    active_orders = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.incident_id == incident_id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .count()
    )
    if active_orders > 0:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete incident with active delivery orders; close or cancel active deliveries first.",
        )
    db.query(DeliveryOrder).filter(DeliveryOrder.incident_id == incident_id).delete()
    db.query(WorkflowRun).filter(WorkflowRun.incident_id == incident_id).update({"incident_id": None})
    db.delete(inc)
    db.commit()
    return {"deleted": True, "incident_id": incident_id}


@router.post("/{incident_id}/locations", status_code=201)
def add_affected_location(
    incident_id: int,
    payload: AffectedLocationCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    inc = (
        db.query(DisasterIncident)
        .options(joinedload(DisasterIncident.affected_locations))
        .filter(DisasterIncident.id == incident_id)
        .first()
    )
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    loc = AffectedLocation(
        incident_id=incident_id,
        name=payload.name,
        location_type=payload.location_type,
        latitude=payload.latitude,
        longitude=payload.longitude,
        population_affected=payload.population_affected,
        priority=payload.priority,
        access_status=payload.access_status,
        notes=payload.notes,
    )
    db.add(loc)
    db.flush()
    all_locs = db.query(AffectedLocation).filter(AffectedLocation.incident_id == incident_id).all()
    inc.population_affected = sum(l.population_affected for l in all_locs)
    db.commit()
    db.refresh(loc)
    return {
        "id": loc.id,
        "incident_id": loc.incident_id,
        "name": loc.name,
        "location_type": loc.location_type,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "population_affected": loc.population_affected,
        "priority": loc.priority,
        "access_status": loc.access_status,
        "notes": loc.notes,
    }


@router.put("/{incident_id}/locations/{location_id}")
def update_affected_location(
    incident_id: int,
    location_id: int,
    payload: AffectedLocationUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_COORDINATOR, ROLE_ADMIN])),
):
    loc = (
        db.query(AffectedLocation)
        .filter(AffectedLocation.id == location_id, AffectedLocation.incident_id == incident_id)
        .first()
    )
    if not loc:
        raise HTTPException(status_code=404, detail="Affected location not found")
    for field in ("name", "location_type", "population_affected", "priority", "access_status", "notes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(loc, field, val)
    db.flush()
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == incident_id).first()
    all_locs = db.query(AffectedLocation).filter(AffectedLocation.incident_id == incident_id).all()
    if inc and all_locs:
        inc.population_affected = sum(l.population_affected for l in all_locs)
    db.commit()
    db.refresh(loc)
    return {
        "id": loc.id,
        "incident_id": loc.incident_id,
        "name": loc.name,
        "location_type": loc.location_type,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "population_affected": loc.population_affected,
        "priority": loc.priority,
        "access_status": loc.access_status,
        "notes": loc.notes,
    }
