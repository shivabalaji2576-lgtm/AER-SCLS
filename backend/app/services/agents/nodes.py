"""Eight specialized collaborative AI agents for NextGen RescueSwarm AI."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models import (
    AffectedLocation,
    AgentDecision,
    AgentExecution,
    DeliveryOrder,
    DeliveryTracking,
    DisasterIncident,
    InventoryItem,
    InventoryTransaction,
    RoadCondition,
    SupplyAllocation,
    SupplyRequest,
    Vehicle,
    Warehouse,
)
from app.services.ai_model_manager import ai_model_manager
from app.services.notification_service import create_notification
from app.services.optimization_service import (
    DEFAULT_SUPPLY_RULES_PER_PERSON,
    SEVERITY_MULTIPLIER,
    calculate_cargo_weight_kg,
    compute_supply_demand,
    optimize_warehouse_allocations,
    select_optimal_vehicle,
)
from app.services.routing_service import calculate_safe_route
from app.services.weather_service import get_weather_for_coordinates
from app.services.agents.state import SwarmWorkflowState


AGENT_SPECS = [
    ("Disaster Detection Agent", "Analyzes alerts, imagery, weather, and affected zones"),
    ("Situation Analysis Agent", "Evaluates population impact, urgency, and response priority"),
    ("Demand Prediction Agent", "Computes deterministic supply quantities and detects shortages"),
    ("Inventory Management Agent", "Optimizes warehouse allocation and reserves stock safely"),
    ("Route Optimization Agent", "Computes road routes avoiding blocked corridors via OSRM/Dijkstra"),
    ("Fleet Allocation Agent", "Matches operational vehicles meeting cargo capacity constraints"),
    ("Dispatch Agent", "Generates approved delivery orders and updates dispatch state"),
    ("Monitoring & Feedback Agent", "Tracks deliveries, detects delays/breakdowns, triggers replanning"),
]


def _log_agent_step(
    db: Session,
    state: SwarmWorkflowState,
    *,
    agent_name: str,
    agent_role: str,
    execution_mode: str,
    model_used: str,
    latency_ms: int,
    input_summary: Dict[str, Any],
    output_json: Dict[str, Any],
    decision_type: str,
    summary: str,
    reasoning: str,
    confidence: float = 0.94,
    requires_approval: bool = False,
    status: str = "Success",
    error_message: Optional[str] = None,
) -> Dict[str, Any]:
    run_id = state.get("workflow_run_id")
    ex = AgentExecution(
        workflow_run_id=run_id,
        agent_name=agent_name,
        agent_role=agent_role,
        execution_mode=execution_mode,
        model_used=model_used,
        status=status,
        latency_ms=latency_ms,
        input_summary=input_summary,
        output_json=output_json,
        error_message=error_message,
    )
    db.add(ex)
    db.flush()

    dec = AgentDecision(
        agent_execution_id=ex.id,
        workflow_run_id=run_id,
        agent_name=agent_name,
        decision_type=decision_type,
        summary=summary[:300],
        reasoning=reasoning,
        structured_data=output_json,
        confidence=confidence,
        requires_approval=requires_approval,
    )
    db.add(dec)
    db.flush()

    trace_entry = {
        "execution_id": ex.id,
        "agent_name": agent_name,
        "execution_mode": execution_mode,
        "model_used": model_used,
        "latency_ms": latency_ms,
        "summary": summary,
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    state.setdefault("execution_trace", []).append(trace_entry)
    return trace_entry


def disaster_detection_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 1: Disaster Detection Agent."""
    incident = (
        db.query(DisasterIncident)
        .options(joinedload(DisasterIncident.affected_locations))
        .filter(DisasterIncident.id == state["incident_id"])
        .first()
    )
    if not incident:
        state.setdefault("errors", []).append(f"Incident {state.get('incident_id')} not found")
        return state

    weather = incident.weather_snapshot or get_weather_for_coordinates(
        incident.latitude, incident.longitude, incident.disaster_type
    )
    incident.weather_snapshot = weather

    image_abs = None
    if incident.image_url and incident.image_url.startswith("/uploads/"):
        candidate = Path(settings.UPLOAD_DIR) / Path(incident.image_url).name
        if candidate.is_file():
            image_abs = str(candidate)

    locations_summary = [
        {
            "id": loc.id,
            "name": loc.name,
            "population_affected": loc.population_affected,
            "priority": loc.priority,
            "access_status": loc.access_status,
        }
        for loc in incident.affected_locations
    ]

    prompt = (
        "You are the Disaster Detection Agent for NextGen RescueSwarm AI. "
        "Return strict JSON with keys: detected_type, verified_severity, affected_zones_summary, "
        "immediate_hazard_notes, vision_assessment, confidence. "
        f"Incident: {json.dumps({'title': incident.title, 'type': incident.disaster_type, 'location': incident.location_name, 'severity': incident.severity, 'population': incident.population_affected, 'weather': weather, 'zones': locations_summary})}"
    )

    def _fallback() -> Dict[str, Any]:
        return {
            "detected_type": incident.disaster_type,
            "verified_severity": incident.severity,
            "affected_zones_summary": (
                f"{len(locations_summary)} affected location(s) around {incident.location_name}"
                if locations_summary
                else incident.location_name
            ),
            "immediate_hazard_notes": (
                f"{weather.get('condition', 'Severe conditions')} | "
                f"Rainfall {weather.get('rainfall_mm', 0)} mm/h | Wind {weather.get('wind_speed_kmh', 0)} km/h"
            ),
            "vision_assessment": (
                "Image attached; vision model unavailable so visual inspection deferred to coordinator."
                if image_abs
                else "No uploaded disaster imagery attached."
            ),
            "confidence": 0.93,
            "simulated_notice": "Simulated or demo incident data" if incident.is_simulated else "Reported field incident",
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db,
        "Disaster Detection Agent",
        prompt,
        _fallback,
        image_path=image_abs,
    )
    data = ai_res["data"]
    incident.ai_analysis = {**(incident.ai_analysis or {}), "disaster_detection": data}
    incident.status = "Responding" if incident.status == "Active" else incident.status

    summary = (
        f"Detected {incident.disaster_type} ({incident.severity}) at {incident.location_name} "
        f"impacting {len(locations_summary) or 1} zone(s) and {incident.population_affected} people."
    )
    _log_agent_step(
        db,
        state,
        agent_name="Disaster Detection Agent",
        agent_role=AGENT_SPECS[0][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"incident_id": incident.id, "disaster_type": incident.disaster_type},
        output_json=data,
        decision_type="disaster_classification",
        summary=summary,
        reasoning=data.get("immediate_hazard_notes", summary),
        confidence=float(data.get("confidence", 0.93)),
    )
    state["disaster_detection"] = data
    return state


def situation_analysis_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 2: Situation Analysis Agent."""
    incident = (
        db.query(DisasterIncident)
        .options(joinedload(DisasterIncident.affected_locations))
        .filter(DisasterIncident.id == state["incident_id"])
        .first()
    )
    if not incident:
        return state

    req_query = db.query(SupplyRequest).filter(SupplyRequest.incident_id == incident.id)
    if state.get("request_ids"):
        req_query = req_query.filter(SupplyRequest.id.in_(state["request_ids"]))
    requests = [r for r in req_query.all() if r.status != "Cancelled"]

    # Ensure each affected location has an active supply request if none exist yet
    if not requests:
        if incident.affected_locations:
            for idx, loc in enumerate(incident.affected_locations, start=1):
                req = SupplyRequest(
                    request_code=f"REQ-{incident.id}-{idx}-{int(datetime.now(timezone.utc).timestamp()) % 10000}",
                    incident_id=incident.id,
                    affected_location_id=loc.id,
                    destination_name=loc.name,
                    destination_lat=loc.latitude,
                    destination_lng=loc.longitude,
                    population_affected=loc.population_affected,
                    required_supplies={},
                    priority=loc.priority,
                    status="Analyzing",
                )
                db.add(req)
                db.flush()
                requests.append(req)
        else:
            req = SupplyRequest(
                request_code=f"REQ-{incident.id}-1-{int(datetime.now(timezone.utc).timestamp()) % 10000}",
                incident_id=incident.id,
                destination_name=incident.location_name,
                destination_lat=incident.latitude,
                destination_lng=incident.longitude,
                population_affected=incident.population_affected,
                required_supplies={},
                priority=incident.severity,
                status="Analyzing",
            )
            db.add(req)
            db.flush()
            requests.append(req)

    state["request_ids"] = [r.id for r in requests]

    # Deterministic urgency scoring per request
    ranked: List[Dict[str, Any]] = []
    sev_weight = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}
    for r in requests:
        pop = r.population_affected
        if pop >= 450 or r.priority == "Critical" or incident.severity == "Critical":
            rec_prio = "Critical"
        elif pop >= 250 or r.priority == "High":
            rec_prio = "High"
        elif pop >= 100:
            rec_prio = "Medium"
        else:
            rec_prio = "Low"
        r.ai_recommended_priority = rec_prio
        if r.status == "Pending":
            r.status = "Analyzing"
        score = sev_weight.get(rec_prio, 2) * 1000 + pop
        ranked.append(
            {
                "request_id": r.id,
                "request_code": r.request_code,
                "destination": r.destination_name,
                "population": pop,
                "recommended_priority": rec_prio,
                "urgency_score": score,
            }
        )
    ranked.sort(key=lambda x: x["urgency_score"], reverse=True)

    prompt = (
        "You are the Situation Analysis Agent. Return strict JSON with keys: "
        "urgency_level, priority_order, immediate_needs, coordinator_brief. "
        f"Data: {json.dumps({'incident': incident.title, 'severity': incident.severity, 'ranked_zones': ranked})}"
    )

    def _fallback() -> Dict[str, Any]:
        top = ranked[0] if ranked else {}
        return {
            "urgency_level": incident.severity,
            "priority_order": ranked,
            "immediate_needs": [
                "Clean drinking water & emergency food rations",
                "First-aid & essential relief medicine kits",
                "Temporary shelter blankets & hygiene supplies",
            ],
            "coordinator_brief": (
                f"Evaluated {len(ranked)} relief zone(s). Top priority: "
                f"{top.get('destination', incident.location_name)} "
                f"({top.get('recommended_priority', incident.severity)}, {top.get('population', 0)} people)."
            ),
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Situation Analysis Agent", prompt, _fallback
    )
    data = ai_res["data"]
    data["priority_order"] = ranked
    incident.ai_analysis = {**(incident.ai_analysis or {}), "situation_analysis": data}

    _log_agent_step(
        db,
        state,
        agent_name="Situation Analysis Agent",
        agent_role=AGENT_SPECS[1][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"incident_id": incident.id, "requests_evaluated": len(ranked)},
        output_json=data,
        decision_type="priority_ranking",
        summary=data.get("coordinator_brief", f"Ranked {len(ranked)} affected relief zone(s)."),
        reasoning=f"Deterministic urgency ranking based on severity ({incident.severity}) and affected population.",
    )
    state["situation_analysis"] = data
    return state


def demand_prediction_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 3: Demand Prediction Agent (deterministic supply calculation)."""
    incident = db.query(DisasterIncident).filter(DisasterIncident.id == state["incident_id"]).first()
    requests = (
        db.query(SupplyRequest)
        .filter(SupplyRequest.id.in_(state.get("request_ids", [])))
        .all()
    )

    per_request_demand: List[Dict[str, Any]] = []
    aggregate_demand: Dict[str, int] = {}

    for req in requests:
        calculated = compute_supply_demand(
            population_affected=req.population_affected,
            severity=req.ai_recommended_priority or req.priority,
            disaster_type=incident.disaster_type if incident else "Flood",
            custom_overrides=req.required_supplies if req.required_supplies else None,
        )
        req.required_supplies = calculated
        cargo_kg = calculate_cargo_weight_kg(calculated)
        for cat, qty in calculated.items():
            aggregate_demand[cat] = aggregate_demand.get(cat, 0) + qty
        per_request_demand.append(
            {
                "request_id": req.id,
                "request_code": req.request_code,
                "destination": req.destination_name,
                "population": req.population_affected,
                "required_supplies": calculated,
                "estimated_cargo_kg": cargo_kg,
            }
        )

    # Compare aggregate demand against current available warehouse stock
    items = db.query(InventoryItem).all()
    available_by_cat: Dict[str, int] = {}
    for it in items:
        available_by_cat[it.category] = available_by_cat.get(it.category, 0) + it.available_stock

    shortages = {
        cat: max(0, needed - available_by_cat.get(cat, 0))
        for cat, needed in aggregate_demand.items()
        if needed > available_by_cat.get(cat, 0)
    }

    prompt = (
        "You are the Demand Prediction Agent. Explain the deterministic demand estimate below in JSON "
        "with keys: demand_summary, planning_disclaimer, shortage_highlights. "
        f"Data: {json.dumps({'aggregate_demand': aggregate_demand, 'available_stock': available_by_cat, 'shortages': shortages})}"
    )

    def _fallback() -> Dict[str, Any]:
        return {
            "demand_summary": f"Calculated deterministic 3-day relief baseline across {len(per_request_demand)} request(s).",
            "planning_disclaimer": "Planning baseline calculated via configurable deterministic per-capita rules (non-medical logistics baseline).",
            "shortage_highlights": shortages if shortages else {"status": "All requested categories covered by aggregate inventory"},
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Demand Prediction Agent", prompt, _fallback
    )
    output = {
        "per_request": per_request_demand,
        "aggregate_demand": aggregate_demand,
        "available_stock": available_by_cat,
        "projected_shortages": shortages,
        "assumptions": {
            "planning_horizon_days": 3,
            "per_person_baseline_rules": DEFAULT_SUPPLY_RULES_PER_PERSON,
            "severity_multipliers": SEVERITY_MULTIPLIER,
            "note": "Deterministic logistics planning heuristics (non-medical).",
        },
        "explanation": ai_res["data"],
    }

    _log_agent_step(
        db,
        state,
        agent_name="Demand Prediction Agent",
        agent_role=AGENT_SPECS[2][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"request_count": len(per_request_demand)},
        output_json=output,
        decision_type="demand_estimation",
        summary=(
            f"Estimated {sum(aggregate_demand.values())} total supply units across {len(per_request_demand)} zone(s); "
            f"{len(shortages)} category shortage(s) flagged."
        ),
        reasoning=output["explanation"].get("planning_disclaimer", ""),
    )
    state["demand_prediction"] = output
    return state


def inventory_management_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 4: Inventory Management Agent (transactional stock reservation)."""
    requests = (
        db.query(SupplyRequest)
        .filter(SupplyRequest.id.in_(state.get("request_ids", [])))
        .all()
    )
    # Process Critical & High priority requests first so scarce inventory goes to highest need
    prio_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    requests.sort(key=lambda r: prio_rank.get(r.priority, 2))

    allocation_plans: List[Dict[str, Any]] = []
    any_shortage = False
    all_shortages: Dict[str, int] = {}

    for req in requests:
        existing_allocs = (
            db.query(SupplyAllocation)
            .filter(SupplyAllocation.request_id == req.id, SupplyAllocation.status.in_(["Reserved", "Dispatched"]))
            .all()
        )
        if existing_allocs:
            # Reuse existing reservations to prevent duplicate allocation
            plan_allocs = [
                {
                    "warehouse_id": a.warehouse_id,
                    "warehouse_name": a.warehouse.name if a.warehouse else f"WH-{a.warehouse_id}",
                    "inventory_item_id": a.inventory_item_id,
                    "category": a.category,
                    "quantity": a.quantity_allocated,
                }
                for a in existing_allocs
            ]
            allocation_plans.append(
                {
                    "request_id": req.id,
                    "request_code": req.request_code,
                    "primary_warehouse_id": existing_allocs[0].warehouse_id,
                    "allocations": plan_allocs,
                    "shortages": {},
                    "reused_existing": True,
                }
            )
            continue

        opt = optimize_warehouse_allocations(
            db, req.required_supplies, req.destination_lat, req.destination_lng
        )

        # Transactional reservation guarding against negative stock
        reserved_records = []
        for alloc in opt["allocations"]:
            item = db.query(InventoryItem).filter(InventoryItem.id == alloc["inventory_item_id"]).first()
            if not item:
                continue
            qty = min(int(alloc["quantity"]), item.available_stock)
            if qty <= 0:
                continue
            prev_avail = item.available_stock
            item.reserved_stock += qty
            sa = SupplyAllocation(
                request_id=req.id,
                warehouse_id=alloc["warehouse_id"],
                inventory_item_id=item.id,
                category=alloc["category"],
                quantity_allocated=qty,
                status="Reserved",
            )
            db.add(sa)
            tx = InventoryTransaction(
                inventory_item_id=item.id,
                warehouse_id=alloc["warehouse_id"],
                transaction_type="RESERVE",
                quantity_change=-qty,
                previous_stock=prev_avail,
                new_stock=item.available_stock,
                reference_type="supply_request",
                reference_id=req.request_code,
                notes=f"Reserved by Inventory Agent for {req.destination_name}",
            )
            db.add(tx)
            reserved_records.append({**alloc, "quantity": qty})

        if opt["shortages"]:
            any_shortage = True
            for k, v in opt["shortages"].items():
                all_shortages[k] = all_shortages.get(k, 0) + v

        if req.status in ("Pending", "Analyzing"):
            req.status = "Allocated"

        allocation_plans.append(
            {
                "request_id": req.id,
                "request_code": req.request_code,
                "primary_warehouse_id": opt["primary_warehouse_id"],
                "alternative_warehouses_used": opt["alternative_warehouses_used"],
                "solver": opt["solver"],
                "allocations": reserved_records,
                "shortages": opt["shortages"],
            }
        )

    db.flush()

    if any_shortage:
        state["needs_alternative_warehouse"] = True
        state.setdefault("coordinator_alerts", []).append(
            f"Inventory shortage detected across secondary search: {all_shortages}"
        )
        create_notification(
            db,
            title="Critical Supply Shortage Detected",
            message=f"Shortages remain after multi-warehouse allocation: {all_shortages}",
            category="inventory_shortage",
            severity="warning",
            target_role="WAREHOUSE_MANAGER",
            reference_type="incident",
            reference_id=str(state.get("incident_id")),
        )

    prompt = (
        "You are the Inventory Management Agent. Summarize warehouse reservations and shortages in JSON "
        "with keys: allocation_summary, shortage_action. "
        f"Data: {json.dumps({'plans_count': len(allocation_plans), 'shortages': all_shortages})}"
    )

    def _fallback() -> Dict[str, Any]:
        return {
            "allocation_summary": f"Reserved inventory across {len(allocation_plans)} request(s) with multi-warehouse solver.",
            "shortage_action": (
                f"Alternative warehouse search exhausted; remaining deficit: {all_shortages}"
                if any_shortage
                else "All requested quantities successfully reserved."
            ),
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Inventory Management Agent", prompt, _fallback
    )

    output = {
        "plans": allocation_plans,
        "remaining_shortages": all_shortages,
        "has_shortages": any_shortage,
        "narrative": ai_res["data"],
    }
    _log_agent_step(
        db,
        state,
        agent_name="Inventory Management Agent",
        agent_role=AGENT_SPECS[3][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"requests": len(requests)},
        output_json=output,
        decision_type="inventory_reservation",
        summary=output["narrative"].get("allocation_summary", "Inventory checked and reserved."),
        reasoning=output["narrative"].get("shortage_action", ""),
    )
    state["inventory_management"] = output
    return state


def route_optimization_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 5: Route Optimization Agent (OSRM + Dijkstra avoiding blocked segments)."""
    requests = {
        r.id: r
        for r in db.query(SupplyRequest)
        .filter(SupplyRequest.id.in_(state.get("request_ids", [])))
        .all()
    }
    warehouses = {w.id: w for w in db.query(Warehouse).all()}
    plans = state.get("inventory_management", {}).get("plans", [])

    route_plans: List[Dict[str, Any]] = []
    for plan in plans:
        req = requests.get(plan["request_id"])
        wh = warehouses.get(plan.get("primary_warehouse_id"))
        if not req or not wh:
            continue
        route = calculate_safe_route(
            db,
            origin_lat=wh.latitude,
            origin_lng=wh.longitude,
            dest_lat=req.destination_lat,
            dest_lng=req.destination_lng,
            origin_name=wh.name,
            dest_name=req.destination_name,
        )
        route_plans.append(
            {
                "request_id": req.id,
                "request_code": req.request_code,
                "warehouse_id": wh.id,
                "warehouse_name": wh.name,
                "destination_name": req.destination_name,
                **route,
            }
        )

    blocked_count = sum(1 for r in db.query(RoadCondition).all() if r.is_blocked)
    prompt = (
        "You are the Route Optimization Agent. Explain the computed delivery routes in JSON "
        "with keys: route_summary, safety_caveat. "
        f"Data: {json.dumps({'routes': [{'dest': r['destination_name'], 'km': r['distance_km'], 'min': r['estimated_duration_min'], 'provider': r['route_provider']} for r in route_plans], 'blocked_segments': blocked_count})}"
    )

    def _fallback() -> Dict[str, Any]:
        avg_km = round(sum(r["distance_km"] for r in route_plans) / max(1, len(route_plans)), 1)
        return {
            "route_summary": (
                f"Calculated {len(route_plans)} delivery corridor(s) averaging {avg_km} km "
                f"while avoiding {blocked_count} blocked road segment(s)."
            ),
            "safety_caveat": "Simulated road conditions active; physical road passability must be confirmed by local authorities.",
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Route Optimization Agent", prompt, _fallback
    )

    output = {
        "routes": route_plans,
        "blocked_segments_avoided": blocked_count,
        "narrative": ai_res["data"],
    }
    _log_agent_step(
        db,
        state,
        agent_name="Route Optimization Agent",
        agent_role=AGENT_SPECS[4][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"routes_computed": len(route_plans), "blocked_count": blocked_count},
        output_json=output,
        decision_type="route_selection",
        summary=output["narrative"].get("route_summary", f"Computed {len(route_plans)} routes."),
        reasoning=output["narrative"].get("safety_caveat", ""),
    )
    state["route_optimization"] = output
    return state


def fleet_allocation_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 6: Fleet Allocation Agent (deterministic capacity & availability matching)."""
    requests = {
        r.id: r
        for r in db.query(SupplyRequest)
        .filter(SupplyRequest.id.in_(state.get("request_ids", [])))
        .all()
    }
    warehouses = {w.id: w for w in db.query(Warehouse).all()}
    routes = state.get("route_optimization", {}).get("routes", [])

    assignments: List[Dict[str, Any]] = []
    used_vehicle_ids: List[int] = []
    unassigned_count = 0

    for rt in routes:
        req = requests.get(rt["request_id"])
        wh = warehouses.get(rt["warehouse_id"])
        if not req or not wh:
            continue

        # Check if request already has an active delivery order with an operational vehicle
        existing_order = (
            db.query(DeliveryOrder)
            .filter(
                DeliveryOrder.request_id == req.id,
                DeliveryOrder.status.notin_(["Cancelled", "Delivered"]),
            )
            .first()
        )
        if existing_order and existing_order.vehicle and existing_order.vehicle.operational_status == "Operational":
            assignments.append(
                {
                    "request_id": req.id,
                    "warehouse_id": wh.id,
                    "assigned": True,
                    "vehicle": {
                        "id": existing_order.vehicle.id,
                        "vehicle_code": existing_order.vehicle.vehicle_code,
                        "vehicle_type": existing_order.vehicle.vehicle_type,
                        "load_capacity_kg": existing_order.vehicle.load_capacity_kg,
                    },
                    "reused_existing": True,
                }
            )
            used_vehicle_ids.append(existing_order.vehicle.id)
            continue

        # Exclude broken-down vehicle if replacing an existing order's vehicle
        broken_vehicle_id = (
            existing_order.vehicle.id
            if existing_order and existing_order.vehicle and existing_order.vehicle.operational_status != "Operational"
            else None
        )
        exclude_ids = list(used_vehicle_ids)
        if broken_vehicle_id:
            exclude_ids.append(broken_vehicle_id)

        cargo_kg = calculate_cargo_weight_kg(req.required_supplies or {})
        preferred = "Ambulance" if (req.priority == "Critical" and cargo_kg < 1200) else None
        match = select_optimal_vehicle(
            db,
            warehouse_lat=wh.latitude,
            warehouse_lng=wh.longitude,
            required_cargo_kg=cargo_kg,
            preferred_type=preferred,
            exclude_vehicle_ids=exclude_ids,
        )
        if match["assigned"]:
            v_info = match["vehicle"]
            v_obj = db.query(Vehicle).filter(Vehicle.id == v_info["id"]).first()
            if v_obj:
                if existing_order and broken_vehicle_id:
                    # Reassign directly on active order so monitoring does not double-allocate
                    old_v = db.query(Vehicle).filter(Vehicle.id == broken_vehicle_id).first()
                    if old_v:
                        old_v.current_assignment = None
                    existing_order.vehicle_id = v_obj.id
                    v_obj.availability_status = (
                        "In Transit"
                        if existing_order.status in ("Dispatched", "In Transit", "Rerouted")
                        else "Assigned"
                    )
                    v_obj.current_assignment = existing_order.order_code
                    state.setdefault("reassigned_in_fleet", []).append(existing_order.order_code)
                    db.add(
                        DeliveryTracking(
                            delivery_order_id=existing_order.id,
                            vehicle_id=v_obj.id,
                            latitude=v_obj.latitude,
                            longitude=v_obj.longitude,
                            status=existing_order.status,
                            event_note=f"Fleet Agent reassigned order to {v_obj.vehicle_code} after vehicle breakdown.",
                            is_simulated=True,
                        )
                    )
                else:
                    v_obj.availability_status = "Assigned"
                    v_obj.current_assignment = req.request_code
                used_vehicle_ids.append(v_obj.id)
            assignments.append(
                {
                    "request_id": req.id,
                    "warehouse_id": wh.id,
                    "cargo_kg": cargo_kg,
                    **match,
                }
            )
        else:
            unassigned_count += 1
            state.setdefault("coordinator_alerts", []).append(match["reason"])
            assignments.append(
                {
                    "request_id": req.id,
                    "warehouse_id": wh.id,
                    "cargo_kg": cargo_kg,
                    **match,
                }
            )

    db.flush()
    if unassigned_count > 0:
        create_notification(
            db,
            title="Fleet Capacity / Availability Warning",
            message=f"{unassigned_count} relief request(s) could not be matched to a sufficient available vehicle.",
            category="vehicle_assigned",
            severity="warning",
            target_role="FLEET_MANAGER",
        )

    prompt = (
        "You are the Fleet Allocation Agent. Summarize vehicle allocations in JSON with keys: "
        "fleet_summary, operational_notes. "
        f"Data: {json.dumps({'assignments': len(assignments), 'unassigned': unassigned_count})}"
    )

    def _fallback() -> Dict[str, Any]:
        assigned_cnt = len(assignments) - unassigned_count
        return {
            "fleet_summary": f"Matched {assigned_cnt} operational vehicle(s) meeting cargo weight constraints ({unassigned_count} unassigned).",
            "operational_notes": "All assigned vehicles passed strict availability and load-capacity verification.",
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Fleet Allocation Agent", prompt, _fallback
    )

    output = {
        "assignments": assignments,
        "assigned_count": len(assignments) - unassigned_count,
        "unassigned_count": unassigned_count,
        "narrative": ai_res["data"],
    }
    _log_agent_step(
        db,
        state,
        agent_name="Fleet Allocation Agent",
        agent_role=AGENT_SPECS[5][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"routes": len(routes)},
        output_json=output,
        decision_type="fleet_matching",
        summary=output["narrative"].get("fleet_summary", "Fleet matched."),
        reasoning=output["narrative"].get("operational_notes", ""),
        requires_approval=True,
    )
    state["fleet_allocation"] = output
    return state


def _ensure_delivery_orders(state: SwarmWorkflowState, db: Session, approve_dispatch: bool) -> List[Dict[str, Any]]:
    """Create or update delivery orders from route + fleet plans."""
    routes_by_req = {r["request_id"]: r for r in state.get("route_optimization", {}).get("routes", [])}
    assign_by_req = {a["request_id"]: a for a in state.get("fleet_allocation", {}).get("assignments", [])}
    requests = {
        r.id: r
        for r in db.query(SupplyRequest)
        .filter(SupplyRequest.id.in_(state.get("request_ids", [])))
        .all()
    }

    orders_summary: List[Dict[str, Any]] = []
    for req_id, rt in routes_by_req.items():
        req = requests.get(req_id)
        if not req:
            continue
        assign = assign_by_req.get(req_id, {})
        v_info = assign.get("vehicle") or {}
        v_id = v_info.get("id")

        order = (
            db.query(DeliveryOrder)
            .filter(
                DeliveryOrder.request_id == req.id,
                DeliveryOrder.status.notin_(["Cancelled", "Delivered"]),
            )
            .first()
        )
        if not order:
            order = DeliveryOrder(
                order_code=f"ORD-{req.id}-{int(datetime.now(timezone.utc).timestamp()) % 100000}",
                request_id=req.id,
                incident_id=req.incident_id,
                warehouse_id=rt["warehouse_id"],
                vehicle_id=v_id,
                status="Dispatched" if approve_dispatch and v_id else "Pending Approval",
                cargo_summary=req.required_supplies or {},
                route_geometry=rt["route_geometry"],
                alternative_routes=rt.get("alternative_routes", []),
                distance_km=rt["distance_km"],
                estimated_duration_min=rt["estimated_duration_min"],
                route_provider=rt["route_provider"],
                route_safety_note=rt["route_safety_note"],
                progress_pct=15 if approve_dispatch and v_id else 0,
            )
            db.add(order)
            db.flush()
        else:
            order.route_geometry = rt["route_geometry"]
            order.alternative_routes = rt.get("alternative_routes", [])
            order.distance_km = rt["distance_km"]
            order.estimated_duration_min = rt["estimated_duration_min"]
            order.route_provider = rt["route_provider"]
            order.route_safety_note = rt["route_safety_note"]
            if v_id:
                order.vehicle_id = v_id
            if approve_dispatch and v_id and order.status in ("Pending Approval", "Assigned"):
                order.status = "Dispatched"
                order.progress_pct = max(order.progress_pct, 15)

        if approve_dispatch and v_id:
            req.human_approved = True
            req.approved_at = datetime.now(timezone.utc)
            if req.status in ("Pending", "Analyzing", "Allocated", "Approved"):
                req.status = "Dispatched"

            # Convert Reserved allocations -> Dispatched & decrement current_stock atomically
            allocs = (
                db.query(SupplyAllocation)
                .filter(SupplyAllocation.request_id == req.id, SupplyAllocation.status == "Reserved")
                .all()
            )
            for al in allocs:
                item = db.query(InventoryItem).filter(InventoryItem.id == al.inventory_item_id).first()
                if item:
                    qty = min(al.quantity_allocated, item.reserved_stock, item.current_stock)
                    prev_curr = item.current_stock
                    item.reserved_stock = max(0, item.reserved_stock - qty)
                    item.current_stock = max(0, item.current_stock - qty)
                    db.add(
                        InventoryTransaction(
                            inventory_item_id=item.id,
                            warehouse_id=al.warehouse_id,
                            transaction_type="DISPATCH",
                            quantity_change=-qty,
                            previous_stock=prev_curr,
                            new_stock=item.current_stock,
                            reference_type="delivery_order",
                            reference_id=order.order_code,
                            notes=f"Dispatched for {req.destination_name}",
                        )
                    )
                al.status = "Dispatched"

            v_obj = db.query(Vehicle).filter(Vehicle.id == v_id).first()
            if v_obj:
                v_obj.availability_status = "In Transit"
                v_obj.current_assignment = order.order_code

            db.add(
                DeliveryTracking(
                    delivery_order_id=order.id,
                    vehicle_id=v_id,
                    latitude=rt["route_geometry"][0][0] if rt["route_geometry"] else req.destination_lat,
                    longitude=rt["route_geometry"][0][1] if rt["route_geometry"] else req.destination_lng,
                    status="Dispatched",
                    event_note=f"Convoy departed {rt['warehouse_name']} toward {req.destination_name} (simulated GPS).",
                    is_simulated=True,
                )
            )
            create_notification(
                db,
                title=f"Relief Order {order.order_code} Dispatched",
                message=f"Dispatched to {req.destination_name} via {v_info.get('vehicle_code', 'Vehicle')} ({rt['distance_km']} km).",
                category="delivery_dispatched",
                severity="success",
                reference_type="delivery_order",
                reference_id=str(order.id),
            )

        orders_summary.append(
            {
                "delivery_order_id": order.id,
                "order_code": order.order_code,
                "request_code": req.request_code,
                "destination": req.destination_name,
                "status": order.status,
                "distance_km": order.distance_km,
                "vehicle_code": v_info.get("vehicle_code"),
            }
        )
    db.flush()
    return orders_summary


def dispatch_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 7: Dispatch Agent (honors human approval gate)."""
    approved = bool(state.get("approve_human_gate", False))
    orders_summary = _ensure_delivery_orders(state, db, approve_dispatch=approved)
    state["human_approval_status"] = "Approved" if approved else "Awaiting Human Approval"

    if not approved:
        create_notification(
            db,
            title="Human Approval Required for Relief Dispatch",
            message=f"{len(orders_summary)} relief delivery plan(s) are prepared and awaiting coordinator approval.",
            category="approval_required",
            severity="high",
            target_role="EMERGENCY_COORDINATOR",
            reference_type="workflow_run",
            reference_id=str(state.get("workflow_run_id")),
        )

    prompt = (
        "You are the Dispatch Agent. Summarize dispatch status in JSON with keys: dispatch_summary, next_step. "
        f"Data: {json.dumps({'approved': approved, 'orders': orders_summary})}"
    )

    def _fallback() -> Dict[str, Any]:
        if approved:
            return {
                "dispatch_summary": f"Dispatched {len(orders_summary)} authorized relief delivery order(s).",
                "next_step": "Handed off to Monitoring & Feedback Agent for live route and vehicle tracking.",
            }
        return {
            "dispatch_summary": f"Prepared {len(orders_summary)} delivery plan(s) in Pending Approval state.",
            "next_step": "Awaiting Emergency Coordinator approval before releasing physical convoy dispatch.",
        }

    ai_res = ai_model_manager.run_structured_reasoning(db, "Dispatch Agent", prompt, _fallback)
    output = {
        "human_approved": approved,
        "orders": orders_summary,
        "narrative": ai_res["data"],
    }
    _log_agent_step(
        db,
        state,
        agent_name="Dispatch Agent",
        agent_role=AGENT_SPECS[6][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"approved": approved, "order_count": len(orders_summary)},
        output_json=output,
        decision_type="dispatch_execution",
        summary=output["narrative"].get("dispatch_summary", "Dispatch staged."),
        reasoning=output["narrative"].get("next_step", ""),
        requires_approval=not approved,
    )
    state["dispatch_result"] = output
    return state


def monitoring_feedback_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Agent 8: Monitoring and Feedback Agent."""
    incident_id = state.get("incident_id")
    orders_query = db.query(DeliveryOrder).options(
        joinedload(DeliveryOrder.vehicle),
        joinedload(DeliveryOrder.warehouse),
        joinedload(DeliveryOrder.request),
    )
    if incident_id:
        orders_query = orders_query.filter(DeliveryOrder.incident_id == incident_id)
    active_orders = orders_query.filter(
        DeliveryOrder.status.notin_(["Delivered", "Cancelled"])
    ).all()

    blocked_roads = db.query(RoadCondition).filter(RoadCondition.is_blocked.is_(True)).all()
    alerts: List[str] = []
    rerouted_orders: List[str] = []
    reassigned_orders: List[str] = list(state.get("reassigned_in_fleet", []))

    for order in active_orders:
        # 1. Check vehicle breakdown (if not already replaced by Fleet Allocation Agent)
        if order.vehicle and order.vehicle.operational_status == "Breakdown":
            state["needs_vehicle_reassignment"] = True
            wh = order.warehouse
            cargo_kg = calculate_cargo_weight_kg(order.cargo_summary or {})
            replacement = select_optimal_vehicle(
                db,
                warehouse_lat=wh.latitude if wh else 16.5,
                warehouse_lng=wh.longitude if wh else 80.6,
                required_cargo_kg=cargo_kg,
                exclude_vehicle_ids=[order.vehicle.id],
            )
            if replacement["assigned"]:
                old_code = order.vehicle.vehicle_code
                order.vehicle.current_assignment = None
                new_id = replacement["vehicle"]["id"]
                new_v = db.query(Vehicle).filter(Vehicle.id == new_id).first()
                if new_v:
                    new_v.availability_status = "In Transit" if order.status in ("Dispatched", "In Transit", "Rerouted") else "Assigned"
                    new_v.current_assignment = order.order_code
                order.vehicle_id = new_id
                reassigned_orders.append(order.order_code)
                alerts.append(f"Order {order.order_code}: replaced broken-down {old_code} with {replacement['vehicle']['vehicle_code']}.")
                create_notification(
                    db,
                    title=f"Vehicle Reassigned for {order.order_code}",
                    message=f"Replaced unavailable {old_code} with {replacement['vehicle']['vehicle_code']}.",
                    category="vehicle_breakdown",
                    severity="warning",
                    reference_type="delivery_order",
                    reference_id=str(order.id),
                )

        # 2. Check road blockages or explicit replanning trigger
        if blocked_roads and order.warehouse and order.request:
            new_route = calculate_safe_route(
                db,
                origin_lat=order.warehouse.latitude,
                origin_lng=order.warehouse.longitude,
                dest_lat=order.request.destination_lat,
                dest_lng=order.request.destination_lng,
                origin_name=order.warehouse.name,
                dest_name=order.request.destination_name,
            )
            if new_route["route_geometry"] != order.route_geometry or state.get("replan_mode"):
                order.route_geometry = new_route["route_geometry"]
                order.alternative_routes = new_route["alternative_routes"]
                order.distance_km = new_route["distance_km"]
                order.estimated_duration_min = new_route["estimated_duration_min"]
                order.route_provider = new_route["route_provider"]
                order.route_safety_note = new_route["route_safety_note"]
                if order.status in ("Dispatched", "In Transit"):
                    order.status = "Rerouted"
                rerouted_orders.append(order.order_code)
                alerts.append(
                    f"Order {order.order_code}: recalculated safe detour ({new_route['distance_km']} km, {new_route['estimated_duration_min']} min)."
                )
                db.add(
                    DeliveryTracking(
                        delivery_order_id=order.id,
                        vehicle_id=order.vehicle_id,
                        latitude=new_route["route_geometry"][0][0],
                        longitude=new_route["route_geometry"][0][1],
                        status="Rerouted",
                        event_note=f"Rerouted around {len(blocked_roads)} blocked segment(s).",
                        is_simulated=True,
                    )
                )

    db.flush()

    prompt = (
        "You are the Monitoring & Feedback Agent. Summarize fleet & route monitoring in JSON with keys: "
        "monitoring_summary, replanning_triggered. "
        f"Data: {json.dumps({'active_orders': len(active_orders), 'rerouted': rerouted_orders, 'reassigned': reassigned_orders, 'blocked_roads': len(blocked_roads)})}"
    )

    def _fallback() -> Dict[str, Any]:
        return {
            "monitoring_summary": (
                f"Monitored {len(active_orders)} active order(s); "
                f"{len(rerouted_orders)} route(s) recalculated, {len(reassigned_orders)} vehicle(s) reassigned."
            ),
            "replanning_triggered": bool(rerouted_orders or reassigned_orders),
        }

    ai_res = ai_model_manager.run_structured_reasoning(
        db, "Monitoring & Feedback Agent", prompt, _fallback
    )
    output = {
        "monitored_orders": len(active_orders),
        "rerouted_orders": rerouted_orders,
        "reassigned_orders": reassigned_orders,
        "alerts": alerts,
        "narrative": ai_res["data"],
    }
    _log_agent_step(
        db,
        state,
        agent_name="Monitoring & Feedback Agent",
        agent_role=AGENT_SPECS[7][1],
        execution_mode=ai_res["execution_mode"],
        model_used=ai_res["model_used"],
        latency_ms=ai_res["latency_ms"],
        input_summary={"active_orders": len(active_orders), "blocked_roads": len(blocked_roads)},
        output_json=output,
        decision_type="monitoring_feedback",
        summary=output["narrative"].get("monitoring_summary", "Monitoring cycle complete."),
        reasoning="; ".join(alerts) if alerts else "All monitored deliveries nominal (simulated telemetry).",
    )
    state["monitoring_feedback"] = output
    return state
