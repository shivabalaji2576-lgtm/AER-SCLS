"""Warehouse & inventory management endpoints with transactional stock protection."""

from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.auth import ROLE_ADMIN, ROLE_WAREHOUSE, get_optional_user, require_roles
from app.database import get_db
from app.models import (
    DeliveryOrder,
    InventoryItem,
    InventoryTransaction,
    SupplyAllocation,
    SupplyRequest,
    User,
    Warehouse,
)
from app.schemas import (
    InventoryUpdateRequest,
    ReleaseInventoryRequest,
    ReserveInventoryRequest,
    WarehouseCreate,
    WarehouseUpdate,
)
from app.services.notification_service import create_notification
from app.services.routing_service import haversine_km


router = APIRouter(prefix="/api/warehouses", tags=["Warehouses & Inventory"])


def _serialize_warehouse(wh: Warehouse) -> dict:
    items = [
        {
            "id": it.id,
            "category": it.category,
            "item_name": it.item_name,
            "unit": it.unit,
            "current_stock": it.current_stock,
            "reserved_stock": it.reserved_stock,
            "available_stock": it.available_stock,
            "reorder_level": it.reorder_level,
            "expiry_date": it.expiry_date,
            "is_low_stock": it.available_stock <= it.reorder_level,
            "updated_at": it.updated_at.isoformat() if it.updated_at else None,
        }
        for it in (wh.inventory_items or [])
    ]
    return {
        "id": wh.id,
        "warehouse_code": wh.warehouse_code,
        "name": wh.name,
        "address": wh.address,
        "latitude": wh.latitude,
        "longitude": wh.longitude,
        "manager_name": wh.manager_name,
        "total_capacity": wh.total_capacity,
        "is_active": wh.is_active,
        "total_current_stock": sum(i["current_stock"] for i in items),
        "total_reserved_stock": sum(i["reserved_stock"] for i in items),
        "total_available_stock": sum(i["available_stock"] for i in items),
        "low_stock_count": sum(1 for i in items if i["is_low_stock"]),
        "inventory_items": items,
        "created_at": wh.created_at.isoformat() if wh.created_at else None,
    }


@router.get("")
def list_warehouses(
    search: Optional[str] = None,
    low_stock_only: bool = False,
    db: Session = Depends(get_db),
):
    q = db.query(Warehouse).options(joinedload(Warehouse.inventory_items)).filter(Warehouse.is_active.is_(True))
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(Warehouse.name.ilike(like) | Warehouse.address.ilike(like) | Warehouse.warehouse_code.ilike(like))
    rows = q.order_by(Warehouse.id.asc()).all()
    data = [_serialize_warehouse(w) for w in rows]
    if low_stock_only:
        data = [w for w in data if w["low_stock_count"] > 0]
    return data


@router.get("/nearest")
def find_nearest_warehouse(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    category: Optional[str] = None,
    min_qty: int = Query(1, ge=0),
    db: Session = Depends(get_db),
):
    warehouses = (
        db.query(Warehouse)
        .options(joinedload(Warehouse.inventory_items))
        .filter(Warehouse.is_active.is_(True))
        .all()
    )
    ranked = []
    for w in warehouses:
        dist = round(haversine_km(w.latitude, w.longitude, lat, lng), 2)
        cat_avail = sum(
            it.available_stock for it in w.inventory_items if (not category or it.category == category)
        )
        if cat_avail >= min_qty:
            ranked.append(
                {
                    "warehouse_id": w.id,
                    "warehouse_code": w.warehouse_code,
                    "name": w.name,
                    "distance_km": dist,
                    "matching_available_stock": cat_avail,
                }
            )
    ranked.sort(key=lambda x: x["distance_km"])
    return ranked


@router.post("", status_code=201)
def create_warehouse(
    payload: WarehouseCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    wh = Warehouse(
        warehouse_code=f"WH-{uuid.uuid4().hex[:5].upper()}",
        name=payload.name,
        address=payload.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        manager_name=payload.manager_name,
        total_capacity=payload.total_capacity,
        is_active=True,
    )
    db.add(wh)
    db.commit()
    db.refresh(wh)
    return _serialize_warehouse(wh)


@router.put("/{warehouse_id}")
def update_warehouse(
    warehouse_id: int,
    payload: WarehouseUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    wh = db.query(Warehouse).filter(Warehouse.id == warehouse_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    for field in ("name", "address", "manager_name", "total_capacity", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(wh, field, val)
    db.commit()
    db.refresh(wh)
    return _serialize_warehouse(wh)


@router.delete("/{warehouse_id}")
def delete_warehouse(
    warehouse_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN])),
):
    wh = db.query(Warehouse).filter(Warehouse.id == warehouse_id).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found")
    active_orders = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.warehouse_id == warehouse_id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .count()
    )
    if active_orders > 0:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete warehouse while active delivery orders reference it.",
        )
    wh.is_active = False
    db.commit()
    return {"deleted": True, "warehouse_id": warehouse_id}


@router.put("/{warehouse_id}/inventory")
def update_warehouse_inventory(
    warehouse_id: int,
    payload: InventoryUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    wh = db.query(Warehouse).filter(Warehouse.id == warehouse_id, Warehouse.is_active.is_(True)).first()
    if not wh:
        raise HTTPException(status_code=404, detail="Warehouse not found")

    item = (
        db.query(InventoryItem)
        .filter(
            InventoryItem.warehouse_id == warehouse_id,
            InventoryItem.category == payload.category,
            InventoryItem.item_name == payload.item_name,
        )
        .first()
    )
    if not item:
        if payload.operation == "remove" or payload.quantity_delta < 0:
            raise HTTPException(status_code=400, detail="Cannot remove stock for an item not in inventory (negative stock prevented).")
        item = InventoryItem(
            warehouse_id=warehouse_id,
            category=payload.category,
            item_name=payload.item_name,
            unit=payload.unit,
            current_stock=0,
            reserved_stock=0,
            reorder_level=payload.reorder_level,
            expiry_date=payload.expiry_date,
        )
        db.add(item)
        db.flush()

    prev = item.current_stock
    if payload.operation == "add":
        if payload.quantity_delta < 0:
            raise HTTPException(status_code=400, detail="Use operation='remove' for stock deductions.")
        new_stock = prev + payload.quantity_delta
        tx_type = "RESTOCK"
    elif payload.operation == "remove":
        qty = abs(payload.quantity_delta)
        if qty > item.available_stock:
            raise HTTPException(
                status_code=400,
                detail=f"Negative/reserved stock prevented: available stock is {item.available_stock}, requested removal is {qty}.",
            )
        new_stock = prev - qty
        tx_type = "ADJUST"
    else:
        if payload.quantity_delta < item.reserved_stock:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot set current stock ({payload.quantity_delta}) below reserved stock ({item.reserved_stock}).",
            )
        new_stock = payload.quantity_delta
        tx_type = "ADJUST"

    item.current_stock = new_stock
    item.reorder_level = payload.reorder_level
    if payload.expiry_date is not None:
        item.expiry_date = payload.expiry_date
    db.add(
        InventoryTransaction(
            inventory_item_id=item.id,
            warehouse_id=warehouse_id,
            transaction_type=tx_type,
            quantity_change=new_stock - prev,
            previous_stock=prev,
            new_stock=new_stock,
            reference_type="manual_update",
            reference_id=wh.warehouse_code,
            notes=payload.notes or f"Updated by {user.username}",
            performed_by=user.id,
        )
    )
    if item.available_stock <= item.reorder_level:
        create_notification(
            db,
            title=f"Low Stock Alert at {wh.name}",
            message=f"{item.category} available stock dropped to {item.available_stock} {item.unit}.",
            category="inventory_shortage",
            severity="warning",
            target_role=ROLE_WAREHOUSE,
            reference_type="warehouse",
            reference_id=str(wh.id),
        )
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "warehouse_id": wh.id,
        "category": item.category,
        "item_name": item.item_name,
        "current_stock": item.current_stock,
        "reserved_stock": item.reserved_stock,
        "available_stock": item.available_stock,
        "expiry_date": item.expiry_date,
        "is_low_stock": item.available_stock <= item.reorder_level,
    }


@router.get("/{warehouse_id}/history")
def get_warehouse_inventory_history(warehouse_id: int, db: Session = Depends(get_db)):
    rows = (
        db.query(InventoryTransaction)
        .filter(InventoryTransaction.warehouse_id == warehouse_id)
        .order_by(InventoryTransaction.created_at.desc(), InventoryTransaction.id.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "inventory_item_id": r.inventory_item_id,
            "transaction_type": r.transaction_type,
            "quantity_change": r.quantity_change,
            "previous_stock": r.previous_stock,
            "new_stock": r.new_stock,
            "reference_type": r.reference_type,
            "reference_id": r.reference_id,
            "notes": r.notes,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


@router.post("/reserve")
def reserve_inventory(
    payload: ReserveInventoryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    req = db.query(SupplyRequest).filter(SupplyRequest.id == payload.request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Supply request not found")
    item = db.query(InventoryItem).filter(InventoryItem.id == payload.inventory_item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    dup = (
        db.query(SupplyAllocation)
        .filter(
            SupplyAllocation.request_id == payload.request_id,
            SupplyAllocation.inventory_item_id == payload.inventory_item_id,
            SupplyAllocation.status.in_(["Reserved", "Dispatched"]),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Duplicate allocation prevented: item already reserved for this request.")

    if payload.quantity > item.available_stock:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient available stock ({item.available_stock} available, {payload.quantity} requested).",
        )

    prev_avail = item.available_stock
    item.reserved_stock += payload.quantity
    alloc = SupplyAllocation(
        request_id=req.id,
        warehouse_id=item.warehouse_id,
        inventory_item_id=item.id,
        category=item.category,
        quantity_allocated=payload.quantity,
        status="Reserved",
    )
    db.add(alloc)
    db.add(
        InventoryTransaction(
            inventory_item_id=item.id,
            warehouse_id=item.warehouse_id,
            transaction_type="RESERVE",
            quantity_change=-payload.quantity,
            previous_stock=prev_avail,
            new_stock=item.available_stock,
            reference_type="supply_request",
            reference_id=req.request_code,
            notes=f"Reserved by {user.username}",
            performed_by=user.id,
        )
    )
    db.commit()
    return {"allocation_id": alloc.id, "reserved": payload.quantity, "available_stock": item.available_stock}


@router.post("/release")
def release_inventory_reservation(
    payload: ReleaseInventoryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    """Release reserved inventory allocations safely back to available stock."""
    q = db.query(SupplyAllocation).filter(SupplyAllocation.status == "Reserved")
    if payload.allocation_id:
        q = q.filter(SupplyAllocation.id == payload.allocation_id)
    elif payload.request_id:
        q = q.filter(SupplyAllocation.request_id == payload.request_id)
        if payload.inventory_item_id:
            q = q.filter(SupplyAllocation.inventory_item_id == payload.inventory_item_id)
    else:
        raise HTTPException(status_code=400, detail="Provide allocation_id or request_id")

    allocs = q.all()
    if not allocs:
        raise HTTPException(status_code=404, detail="No active reserved allocation found")

    released_total = 0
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
                    reference_type="manual_release",
                    reference_id=str(al.request_id),
                    notes=f"Released by {user.username}",
                    performed_by=user.id,
                )
            )
        al.status = "Released"
        released_total += al.quantity_allocated

    db.commit()
    return {"released_count": len(allocs), "released_quantity": released_total}


inventory_router = APIRouter(prefix="/api/inventory", tags=["Warehouses & Inventory"])


@inventory_router.get("")
def list_all_inventory(db: Session = Depends(get_db)):
    rows = db.query(InventoryItem).options(joinedload(InventoryItem.warehouse)).all()
    return [
        {
            "id": it.id,
            "warehouse_id": it.warehouse_id,
            "warehouse_name": it.warehouse.name if it.warehouse else None,
            "category": it.category,
            "item_name": it.item_name,
            "unit": it.unit,
            "current_stock": it.current_stock,
            "reserved_stock": it.reserved_stock,
            "available_stock": it.available_stock,
            "reorder_level": it.reorder_level,
            "expiry_date": it.expiry_date,
            "is_low_stock": it.available_stock <= it.reorder_level,
            "updated_at": it.updated_at.isoformat() if it.updated_at else None,
        }
        for it in rows
    ]


@inventory_router.post("/reserve")
def reserve_inventory_alias(
    payload: ReserveInventoryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    return reserve_inventory(payload, db, user)


@inventory_router.post("/release")
def release_inventory_alias(
    payload: ReleaseInventoryRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_WAREHOUSE])),
):
    return release_inventory_reservation(payload, db, user)
