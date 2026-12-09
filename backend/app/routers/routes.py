"""Safe Emergency Route Planning & Road Condition management endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET, require_roles
from app.database import get_db
from app.models import RoadCondition, User, Warehouse
from app.schemas import RoadConditionToggleRequest, RouteCalcRequest
from app.services.agents.orchestrator import run_replan_workflow
from app.services.notification_service import create_notification
from app.services.routing_service import calculate_safe_route


router = APIRouter(tags=["Routing & Road Conditions"])


@router.post("/api/routes/calculate")
def calculate_route_endpoint(payload: RouteCalcRequest, db: Session = Depends(get_db)):
    origin_lat = payload.origin_lat
    origin_lng = payload.origin_lng
    origin_name = "Custom Origin"

    if payload.warehouse_id:
        wh = db.query(Warehouse).filter(Warehouse.id == payload.warehouse_id).first()
        if not wh:
            raise HTTPException(status_code=404, detail="Warehouse not found")
        origin_lat = wh.latitude
        origin_lng = wh.longitude
        origin_name = wh.name

    if origin_lat is None or origin_lng is None:
        raise HTTPException(status_code=400, detail="Provide either warehouse_id or origin_lat/origin_lng")

    return calculate_safe_route(
        db,
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        dest_lat=payload.destination_lat,
        dest_lng=payload.destination_lng,
        origin_name=origin_name,
        dest_name=payload.destination_name,
    )


@router.get("/api/road-conditions")
def list_road_conditions(db: Session = Depends(get_db)):
    rows = db.query(RoadCondition).order_by(RoadCondition.id.asc()).all()
    return [
        {
            "id": r.id,
            "segment_code": r.segment_code,
            "road_name": r.road_name,
            "from_node": r.from_node,
            "to_node": r.to_node,
            "start_lat": r.start_lat,
            "start_lng": r.start_lng,
            "end_lat": r.end_lat,
            "end_lng": r.end_lng,
            "midpoint_lat": r.midpoint_lat,
            "midpoint_lng": r.midpoint_lng,
            "condition": r.condition,
            "is_blocked": r.is_blocked,
            "is_simulated": r.is_simulated,
            "verified_source": r.verified_source,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        }
        for r in rows
    ]


@router.post("/api/road-conditions/toggle")
def toggle_road_condition(
    payload: RoadConditionToggleRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET])),
):
    q = db.query(RoadCondition)
    seg = None
    if payload.segment_id:
        seg = q.filter(RoadCondition.id == payload.segment_id).first()
    elif payload.segment_code:
        seg = q.filter(RoadCondition.segment_code == payload.segment_code).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Road segment not found")

    seg.is_blocked = payload.is_blocked
    seg.condition = payload.condition if payload.is_blocked else "Clear"
    seg.verified_source = "Simulated Road Blockage Control (Unverified Field Drill)"
    create_notification(
        db,
        title=f"Road Condition Update: {seg.road_name}",
        message=f"Segment {seg.segment_code} marked {'BLOCKED (' + seg.condition + ')' if seg.is_blocked else 'CLEAR'} (simulated).",
        category="road_blockage" if seg.is_blocked else "route_recalculated",
        severity="critical" if seg.is_blocked else "info",
        reference_type="road_condition",
        reference_id=str(seg.id),
    )
    db.commit()

    replan = None
    if payload.trigger_replan and payload.is_blocked:
        replan = run_replan_workflow(
            db,
            reason=f"Simulated road blockage on {seg.road_name} ({seg.segment_code})",
        )
    return {
        "segment_id": seg.id,
        "segment_code": seg.segment_code,
        "is_blocked": seg.is_blocked,
        "condition": seg.condition,
        "replan": replan,
    }
