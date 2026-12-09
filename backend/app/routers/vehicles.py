"""Emergency Fleet Management endpoints (vehicles, drivers, simulated movement, breakdowns)."""

from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, ROLE_FLEET, require_roles
from app.database import get_db
from app.models import DeliveryOrder, DeliveryTracking, Driver, User, Vehicle
from app.schemas import VehicleCreate, VehicleUpdate
from app.services.agents.orchestrator import run_replan_workflow
from app.services.notification_service import create_notification


router = APIRouter(prefix="/api/vehicles", tags=["Emergency Fleet"])


def _serialize_vehicle(v: Vehicle) -> dict:
    return {
        "id": v.id,
        "vehicle_code": v.vehicle_code,
        "registration_number": v.registration_number,
        "vehicle_type": v.vehicle_type,
        "load_capacity_kg": v.load_capacity_kg,
        "current_location_name": v.current_location_name,
        "latitude": v.latitude,
        "longitude": v.longitude,
        "availability_status": v.availability_status,
        "operational_status": v.operational_status,
        "fuel_pct": v.fuel_pct,
        "current_assignment": v.current_assignment,
        "home_warehouse_id": v.home_warehouse_id,
        "is_simulated_gps": v.is_simulated_gps,
        "driver": {
            "id": v.driver.id,
            "name": v.driver.name,
            "phone": v.driver.phone,
            "license_number": v.driver.license_number,
            "status": v.driver.status,
        }
        if v.driver
        else None,
        "updated_at": v.updated_at.isoformat() if v.updated_at else None,
    }


@router.get("")
def list_vehicles(
    vehicle_type: Optional[str] = None,
    availability_status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Vehicle).options(joinedload(Vehicle.driver))
    if vehicle_type:
        q = q.filter(Vehicle.vehicle_type == vehicle_type)
    if availability_status:
        q = q.filter(Vehicle.availability_status == availability_status)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            Vehicle.vehicle_code.ilike(like)
            | Vehicle.registration_number.ilike(like)
            | Vehicle.current_location_name.ilike(like)
        )
    rows = q.order_by(Vehicle.id.asc()).all()
    return [_serialize_vehicle(v) for v in rows]


@router.get("/drivers")
def list_drivers(db: Session = Depends(get_db)):
    rows = db.query(Driver).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "phone": d.phone,
            "license_number": d.license_number,
            "status": d.status,
        }
        for d in rows
    ]


@router.post("", status_code=201)
def register_vehicle(
    payload: VehicleCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_FLEET])),
):
    if db.query(Vehicle).filter(Vehicle.registration_number == payload.registration_number).first():
        raise HTTPException(status_code=409, detail="Registration number already registered")

    driver_id = None
    if payload.driver_name:
        d = Driver(
            name=payload.driver_name,
            phone=payload.driver_phone or "+91 9800000000",
            license_number=f"LIC-{uuid.uuid4().hex[:8].upper()}",
            status="Available",
        )
        db.add(d)
        db.flush()
        driver_id = d.id

    v = Vehicle(
        vehicle_code=f"VEH-{uuid.uuid4().hex[:4].upper()}",
        registration_number=payload.registration_number,
        vehicle_type=payload.vehicle_type,
        load_capacity_kg=payload.load_capacity_kg,
        current_location_name=payload.current_location_name,
        latitude=payload.latitude,
        longitude=payload.longitude,
        driver_id=driver_id,
        availability_status="Available",
        operational_status="Operational",
        home_warehouse_id=payload.home_warehouse_id,
        is_simulated_gps=True,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return _serialize_vehicle(v)


@router.put("/{vehicle_id}")
def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_FLEET])),
):
    v = db.query(Vehicle).options(joinedload(Vehicle.driver)).filter(Vehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    for field in (
        "current_location_name",
        "latitude",
        "longitude",
        "availability_status",
        "operational_status",
        "load_capacity_kg",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(v, field, val)

    if payload.driver_name and v.driver:
        v.driver.name = payload.driver_name
    if payload.driver_phone and v.driver:
        v.driver.phone = payload.driver_phone

    db.commit()
    db.refresh(v)
    return _serialize_vehicle(v)


@router.post("/{vehicle_id}/breakdown")
def report_vehicle_breakdown(
    vehicle_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_FLEET, ROLE_COORDINATOR])),
):
    """Mark vehicle unavailable/breakdown and trigger automatic fleet reassignment."""
    v = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    v.operational_status = "Breakdown"
    v.availability_status = "Unavailable"
    active_order = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.vehicle_id == vehicle_id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .first()
    )
    create_notification(
        db,
        title=f"Vehicle Breakdown Reported: {v.vehicle_code}",
        message=f"{v.vehicle_code} ({v.vehicle_type}) marked Unavailable. Triggering Fleet & Monitoring Agents.",
        category="vehicle_breakdown",
        severity="critical",
        target_role=ROLE_FLEET,
        reference_type="vehicle",
        reference_id=str(v.id),
    )
    db.commit()

    replan = None
    if active_order:
        replan = run_replan_workflow(
            db,
            incident_id=active_order.incident_id,
            delivery_order_id=active_order.id,
            reason=f"Vehicle {v.vehicle_code} reported breakdown",
        )
    return {"vehicle_id": vehicle_id, "status": "Breakdown", "replan": replan}


@router.post("/{vehicle_id}/restore")
def restore_vehicle_operational(
    vehicle_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_FLEET, ROLE_COORDINATOR])),
):
    """Restore a repaired vehicle to Operational / Available standby."""
    v = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    v.operational_status = "Operational"
    v.availability_status = "Available"
    v.current_assignment = None
    db.commit()
    db.refresh(v)
    return _serialize_vehicle(v)


@router.post("/tick-movement")
def simulate_vehicle_movement_tick(db: Session = Depends(get_db)):
    """Advance simulated GPS telemetry along active delivery routes."""
    active_orders = (
        db.query(DeliveryOrder)
        .options(joinedload(DeliveryOrder.vehicle))
        .filter(DeliveryOrder.status.in_(["Dispatched", "In Transit", "Rerouted"]))
        .all()
    )
    updated = []
    for order in active_orders:
        geom = order.route_geometry or []
        if not geom or not order.vehicle:
            continue
        new_pct = min(100, order.progress_pct + 25)
        order.progress_pct = new_pct
        idx = min(len(geom) - 1, int((new_pct / 100.0) * (len(geom) - 1)))
        lat, lng = geom[idx]
        order.vehicle.latitude = lat
        order.vehicle.longitude = lng
        if new_pct >= 100:
            order.status = "Delivered"
            order.vehicle.availability_status = "Available"
            order.vehicle.current_assignment = None
            if order.request:
                order.request.status = "Delivered"
            create_notification(
                db,
                title=f"Delivery Completed: {order.order_code}",
                message=f"{order.vehicle.vehicle_code} arrived at destination (simulated telemetry).",
                category="delivery_completed",
                severity="success",
                reference_type="delivery_order",
                reference_id=str(order.id),
            )
        else:
            order.status = "In Transit"

        db.add(
            DeliveryTracking(
                delivery_order_id=order.id,
                vehicle_id=order.vehicle.id,
                latitude=lat,
                longitude=lng,
                status=order.status,
                event_note=f"Simulated GPS progress updated to {new_pct}%",
                is_simulated=True,
            )
        )
        updated.append(
            {
                "order_code": order.order_code,
                "vehicle_code": order.vehicle.vehicle_code,
                "progress_pct": new_pct,
                "status": order.status,
                "latitude": lat,
                "longitude": lng,
            }
        )
    db.commit()
    return {"updated_count": len(updated), "updates": updated}
