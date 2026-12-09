"""Deterministic supply demand estimation, warehouse inventory optimization, and fleet matching."""

import math
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session, joinedload

from app.models import InventoryItem, Vehicle, Warehouse
from app.services.routing_service import haversine_km

try:
    from ortools.linear_solver import pywraplp
    HAS_ORTOOLS = True
except Exception:
    HAS_ORTOOLS = False

try:
    import pulp
    HAS_PULP = True
except Exception:
    HAS_PULP = False


# Configurable per-person planning rules (explicitly non-medical logistics baselines)
DEFAULT_SUPPLY_RULES_PER_PERSON: Dict[str, float] = {
    "Drinking Water": 9.0,      # liters / 3-day emergency reserve
    "Food Packets": 6.0,        # packets / 3-day emergency reserve
    "Blankets": 0.5,            # 1 per 2 people
    "Clothing": 0.5,            # 1 emergency clothing set per 2 people
    "Emergency Kits": 0.25,     # 1 per 4-person household
    "Hygiene Kits": 0.25,       # 1 per 4-person household
    "First-Aid Kits": 0.04,     # 1 per 25 people
    "Medicines": 0.08,          # standard relief kits per ~12.5 people
    "Rescue Equipment": 0.02,   # 1 rescue set per 50 people
    "Medical Equipment": 0.005, # 1 unit per 200 people
}

SEVERITY_MULTIPLIER: Dict[str, float] = {
    "Critical": 1.25,
    "High": 1.10,
    "Medium": 1.00,
    "Low": 0.85,
}

UNIT_WEIGHT_KG: Dict[str, float] = {
    "Drinking Water": 1.0,
    "Food Packets": 0.5,
    "Medicines": 0.4,
    "First-Aid Kits": 1.2,
    "Clothing": 1.0,
    "Blankets": 1.5,
    "Rescue Equipment": 6.0,
    "Emergency Kits": 4.0,
    "Hygiene Kits": 1.5,
    "Medical Equipment": 12.0,
}


def compute_supply_demand(
    population_affected: int,
    severity: str = "High",
    disaster_type: str = "Flood",
    custom_overrides: Optional[Dict[str, int]] = None,
) -> Dict[str, int]:
    """Deterministically calculate supply requirements from population and severity."""
    mult = SEVERITY_MULTIPLIER.get(severity, 1.0)
    demand: Dict[str, int] = {}
    pop = max(0, int(population_affected))

    for category, factor in DEFAULT_SUPPLY_RULES_PER_PERSON.items():
        if disaster_type in ("Flood", "Cyclone") and category in ("Drinking Water", "Medicines"):
            cat_mult = mult * 1.15
        elif disaster_type == "Earthquake" and category in ("First-Aid Kits", "Medical Equipment"):
            cat_mult = mult * 1.30
        else:
            cat_mult = mult

        qty = int(math.ceil(pop * factor * cat_mult))
        if pop > 0 and qty == 0:
            qty = 1
        demand[category] = qty

    if custom_overrides:
        for cat, val in custom_overrides.items():
            if val is not None and int(val) > 0:
                demand[cat] = int(val)
    return demand


def calculate_cargo_weight_kg(supplies: Dict[str, int]) -> float:
    """Calculate total cargo weight in kilograms deterministically."""
    total = 0.0
    for category, qty in supplies.items():
        total += max(0, int(qty)) * UNIT_WEIGHT_KG.get(category, 1.0)
    return round(total, 2)


def optimize_warehouse_allocations(
    db: Session,
    required_supplies: Dict[str, int],
    dest_lat: float,
    dest_lng: float,
) -> Dict[str, Any]:
    """Find optimal multi-warehouse inventory allocations minimizing transport distance.

    Uses Google OR-Tools linear solver when available, with deterministic greedy fallback.
    """
    warehouses = (
        db.query(Warehouse)
        .options(joinedload(Warehouse.inventory_items))
        .filter(Warehouse.is_active.is_(True))
        .all()
    )

    wh_distances: Dict[int, float] = {
        w.id: max(1.0, round(haversine_km(w.latitude, w.longitude, dest_lat, dest_lng), 2))
        for w in warehouses
    }
    warehouses_sorted = sorted(warehouses, key=lambda w: wh_distances[w.id])

    allocations: List[Dict[str, Any]] = []
    shortages: Dict[str, int] = {}
    solver_used = "ortools_lp" if HAS_ORTOOLS else ("pulp_lp" if HAS_PULP else "deterministic_greedy")

    for category, needed in required_supplies.items():
        needed = int(needed)
        if needed <= 0:
            continue

        candidates: List[Tuple[Warehouse, InventoryItem, int, float]] = []
        for w in warehouses_sorted:
            for item in w.inventory_items:
                if item.category == category and item.available_stock > 0:
                    candidates.append((w, item, item.available_stock, wh_distances[w.id]))

        if not candidates:
            shortages[category] = needed
            continue

        total_avail = sum(c[2] for c in candidates)
        target = min(needed, total_avail)

        if HAS_PULP and not HAS_ORTOOLS and len(candidates) > 1:
            try:
                safe_name = category.replace(" ", "_").replace("-", "_")
                prob = pulp.LpProblem(f"alloc_{safe_name}", pulp.LpMinimize)
                vars_x = [
                    prob.add_variable(f"x_{i}", lowBound=0, upBound=avail, cat="Integer")
                    for i, (_, _, avail, _) in enumerate(candidates)
                ]
                prob += pulp.lpSum(x * dist for x, (_, _, _, dist) in zip(vars_x, candidates))
                prob += pulp.lpSum(vars_x) == target
                solve_res = prob.solve()
                is_opt = (
                    solve_res == 1
                    or getattr(solve_res, "status", None) == "Optimal"
                    or getattr(prob, "status", None) == 1
                )
                if is_opt:
                    for i, (w, item, avail, dist) in enumerate(candidates):
                        val = int(round(pulp.value(vars_x[i]) or 0))
                        if val > 0:
                            allocations.append(
                                {
                                    "warehouse_id": w.id,
                                    "warehouse_name": w.name,
                                    "warehouse_lat": w.latitude,
                                    "warehouse_lng": w.longitude,
                                    "distance_km": dist,
                                    "inventory_item_id": item.id,
                                    "item_name": item.item_name,
                                    "category": category,
                                    "quantity": val,
                                }
                            )
                    if needed > target:
                        shortages[category] = needed - target
                    continue
            except Exception:
                # Fall through cleanly to deterministic distance-sorted exact allocator
                pass

        if HAS_ORTOOLS and len(candidates) > 1:
            solver = pywraplp.Solver.CreateSolver("GLOP")
            if solver is not None:
                vars_x = [
                    solver.NumVar(0.0, float(avail), f"x_{i}")
                    for i, (_, _, avail, _) in enumerate(candidates)
                ]
                solver.Add(solver.Sum(vars_x) >= float(target))
                solver.Add(solver.Sum(vars_x) <= float(target))
                objective = solver.Objective()
                for x, (_, _, _, dist) in zip(vars_x, candidates):
                    objective.SetCoefficient(x, dist)
                objective.SetMinimization()
                status = solver.Solve()
                if status == pywraplp.Solver.OPTIMAL:
                    remaining = target
                    for i, (w, item, avail, dist) in enumerate(candidates):
                        val = int(round(vars_x[i].solution_value()))
                        val = min(val, avail, remaining)
                        if val > 0:
                            allocations.append(
                                {
                                    "warehouse_id": w.id,
                                    "warehouse_name": w.name,
                                    "warehouse_lat": w.latitude,
                                    "warehouse_lng": w.longitude,
                                    "distance_km": dist,
                                    "inventory_item_id": item.id,
                                    "item_name": item.item_name,
                                    "category": category,
                                    "quantity": val,
                                }
                            )
                            remaining -= val
                    # Fill rounding remainder deterministically if needed
                    if remaining > 0:
                        for w, item, avail, dist in candidates:
                            already = sum(
                                a["quantity"]
                                for a in allocations
                                if a["inventory_item_id"] == item.id and a["category"] == category
                            )
                            spare = avail - already
                            if spare > 0 and remaining > 0:
                                add_q = min(spare, remaining)
                                existing = next(
                                    (
                                        a
                                        for a in allocations
                                        if a["inventory_item_id"] == item.id and a["category"] == category
                                    ),
                                    None,
                                )
                                if existing:
                                    existing["quantity"] += add_q
                                else:
                                    allocations.append(
                                        {
                                            "warehouse_id": w.id,
                                            "warehouse_name": w.name,
                                            "warehouse_lat": w.latitude,
                                            "warehouse_lng": w.longitude,
                                            "distance_km": dist,
                                            "inventory_item_id": item.id,
                                            "item_name": item.item_name,
                                            "category": category,
                                            "quantity": add_q,
                                        }
                                    )
                                remaining -= add_q
                    if needed > target:
                        shortages[category] = needed - target
                    continue

        # Deterministic nearest-warehouse greedy allocation
        solver_used = "deterministic_greedy"
        remaining = needed
        for w, item, avail, dist in candidates:
            if remaining <= 0:
                break
            take = min(avail, remaining)
            if take > 0:
                allocations.append(
                    {
                        "warehouse_id": w.id,
                        "warehouse_name": w.name,
                        "warehouse_lat": w.latitude,
                        "warehouse_lng": w.longitude,
                        "distance_km": dist,
                        "inventory_item_id": item.id,
                        "item_name": item.item_name,
                        "category": category,
                        "quantity": take,
                    }
                )
                remaining -= take
        if remaining > 0:
            shortages[category] = remaining

    primary_wh_id = allocations[0]["warehouse_id"] if allocations else (warehouses_sorted[0].id if warehouses_sorted else None)
    return {
        "solver": solver_used,
        "allocations": allocations,
        "shortages": shortages,
        "has_shortages": len(shortages) > 0,
        "primary_warehouse_id": primary_wh_id,
        "alternative_warehouses_used": len({a["warehouse_id"] for a in allocations}) > 1,
    }


def select_optimal_vehicle(
    db: Session,
    warehouse_lat: float,
    warehouse_lng: float,
    required_cargo_kg: float,
    preferred_type: Optional[str] = None,
    exclude_vehicle_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """Deterministically select the best available vehicle meeting capacity and status constraints."""
    excluded = set(exclude_vehicle_ids or [])
    available_vehicles = (
        db.query(Vehicle)
        .options(joinedload(Vehicle.driver))
        .filter(
            Vehicle.availability_status == "Available",
            Vehicle.operational_status == "Operational",
        )
        .all()
    )
    candidates = [v for v in available_vehicles if v.id not in excluded]
    if not candidates:
        return {
            "assigned": False,
            "reason": "No operational vehicles currently available in fleet.",
            "vehicle": None,
            "capacity_sufficient": False,
        }

    # Prefer vehicles whose capacity covers cargo weight; avoid assigning under-sized vehicles
    sufficient = [v for v in candidates if v.load_capacity_kg >= required_cargo_kg]
    if not sufficient:
        # Check if multiple available vehicles or partial dispatch could help, but strictly enforce capacity check
        largest = max(candidates, key=lambda v: v.load_capacity_kg)
        return {
            "assigned": False,
            "reason": (
                f"Insufficient single-vehicle capacity: cargo requires {required_cargo_kg:.1f} kg, "
                f"largest available vehicle ({largest.vehicle_code}) carries {largest.load_capacity_kg} kg."
            ),
            "vehicle": None,
            "capacity_sufficient": False,
            "largest_available_kg": largest.load_capacity_kg,
        }

    def _score(v: Vehicle) -> Tuple[int, float, int]:
        type_penalty = 0 if (not preferred_type or v.vehicle_type == preferred_type) else 1
        dist = haversine_km(v.latitude, v.longitude, warehouse_lat, warehouse_lng)
        # Tight capacity fit minimizes wasted heavy truck utilization
        slack = v.load_capacity_kg - int(required_cargo_kg)
        return (type_penalty, round(dist, 2), slack)

    best = min(sufficient, key=_score)
    dist_km = round(haversine_km(best.latitude, best.longitude, warehouse_lat, warehouse_lng), 2)
    return {
        "assigned": True,
        "vehicle": {
            "id": best.id,
            "vehicle_code": best.vehicle_code,
            "registration_number": best.registration_number,
            "vehicle_type": best.vehicle_type,
            "load_capacity_kg": best.load_capacity_kg,
            "driver_name": best.driver.name if best.driver else "Unassigned",
            "driver_phone": best.driver.phone if best.driver else "",
            "distance_to_warehouse_km": dist_km,
        },
        "capacity_sufficient": True,
        "required_cargo_kg": required_cargo_kg,
    }
