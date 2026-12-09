"""Emergency Command Center dashboard statistics, charts, and live AI feed."""

from collections import defaultdict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import (
    AffectedLocation,
    AgentDecision,
    AgentExecution,
    DeliveryOrder,
    DisasterIncident,
    InventoryItem,
    ModelConfiguration,
    Notification,
    RoadCondition,
    SupplyRequest,
    Vehicle,
    Warehouse,
    WorkflowRun,
)
from app.services.agents.nodes import AGENT_SPECS


router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(db: Session = Depends(get_db)):
    incidents = db.query(DisasterIncident).options(joinedload(DisasterIncident.affected_locations)).all()
    active_incidents = [i for i in incidents if i.status in ("Active", "Responding")]
    locations = db.query(AffectedLocation).all()
    requests = db.query(SupplyRequest).all()
    vehicles = db.query(Vehicle).all()
    warehouses = db.query(Warehouse).options(joinedload(Warehouse.inventory_items)).filter(Warehouse.is_active.is_(True)).all()
    inventory = db.query(InventoryItem).all()
    deliveries = db.query(DeliveryOrder).all()
    roads = db.query(RoadCondition).all()
    executions = (
        db.query(AgentExecution)
        .order_by(AgentExecution.created_at.desc(), AgentExecution.id.desc())
        .limit(25)
        .all()
    )
    decisions = (
        db.query(AgentDecision)
        .order_by(AgentDecision.created_at.desc(), AgentDecision.id.desc())
        .limit(25)
        .all()
    )
    pending_runs = db.query(WorkflowRun).filter(WorkflowRun.status == "Awaiting Approval").all()
    unread_notifications = db.query(Notification).filter(Notification.is_read.is_(False)).count()

    # 11+ KPIs
    total_active_disasters = len(active_incidents)
    critical_incidents = sum(1 for i in active_incidents if i.severity == "Critical")
    available_warehouses = len(warehouses)
    total_affected_locations = len(locations)
    total_people_affected = sum(
        i.population_affected for i in active_incidents
    ) if active_incidents else sum(i.population_affected for i in incidents)
    active_emergency_requests = sum(
        1 for r in requests if r.status not in ("Delivered", "Cancelled")
    )
    available_vehicles = sum(
        1 for v in vehicles if v.availability_status == "Available" and v.operational_status == "Operational"
    )
    vehicles_in_transit = sum(1 for v in vehicles if v.availability_status in ("In Transit", "Assigned"))
    available_warehouse_supplies = sum(it.available_stock for it in inventory)
    critical_supply_shortages = sum(
        1 for it in inventory if it.available_stock <= it.reorder_level
    )
    pending_deliveries = sum(
        1 for d in deliveries if d.status in ("Pending Approval", "Assigned", "Dispatched", "In Transit", "Rerouted", "Delayed")
    )
    delayed_or_disrupted_deliveries = sum(
        1 for d in deliveries if d.status in ("Rerouted", "Delayed")
    )
    completed_deliveries = sum(1 for d in deliveries if d.status == "Delivered")
    active_ai_agents = len(AGENT_SPECS)

    # Chart 1: Disaster incidents by severity
    sev_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    for inc in incidents:
        sev_counts[inc.severity] = sev_counts.get(inc.severity, 0) + 1
    chart_severity = [{"severity": k, "count": v} for k, v in sev_counts.items()]

    # Chart 2: Emergency supply distribution (by category across active/all requests)
    dist_map = defaultdict(int)
    for req in requests:
        if req.status != "Cancelled":
            for cat, qty in (req.required_supplies or {}).items():
                dist_map[cat] += int(qty)
    chart_supply_distribution = [
        {"category": cat, "requested": qty} for cat, qty in dist_map.items()
    ]

    # Chart 3: Vehicle utilization
    veh_status = defaultdict(int)
    for v in vehicles:
        veh_status[v.availability_status] += 1
    chart_vehicle_utilization = [
        {"status": st, "count": cnt} for st, cnt in veh_status.items()
    ]

    # Chart 4: Delivery completion rate
    deliv_status = defaultdict(int)
    for d in deliveries:
        deliv_status[d.status] += 1
    total_deliv = max(1, len(deliveries))
    chart_delivery_rate = {
        "completion_pct": round((completed_deliveries / total_deliv) * 100, 1) if deliveries else 0.0,
        "breakdown": [{"status": st, "count": cnt} for st, cnt in deliv_status.items()],
    }

    # Chart 5: Warehouse inventory levels
    chart_warehouse_levels = []
    for wh in warehouses:
        curr = sum(it.current_stock for it in wh.inventory_items)
        res = sum(it.reserved_stock for it in wh.inventory_items)
        avail = sum(it.available_stock for it in wh.inventory_items)
        chart_warehouse_levels.append(
            {
                "warehouse": wh.name.replace(" Warehouse", "").replace(" Hub", ""),
                "available": avail,
                "reserved": res,
                "current": curr,
            }
        )

    # Chart 6: Supply demand vs availability
    avail_cat = defaultdict(int)
    for it in inventory:
        avail_cat[it.category] += it.available_stock
    all_cats = sorted(set(list(avail_cat.keys()) + list(dist_map.keys())))
    chart_demand_vs_avail = [
        {
            "category": cat,
            "demand": dist_map.get(cat, 0),
            "available": avail_cat.get(cat, 0),
        }
        for cat in all_cats
    ]

    # Chart 7: Incident & agent response timeline
    timeline = []
    for ex in reversed(executions[:12]):
        dec = next((d for d in decisions if d.agent_execution_id == ex.id), None)
        timeline.append(
            {
                "id": ex.id,
                "time": ex.created_at.strftime("%H:%M:%S") if ex.created_at else "",
                "agent": ex.agent_name,
                "latency_ms": ex.latency_ms,
                "mode": ex.execution_mode,
                "summary": dec.summary if dec else ex.agent_role,
            }
        )

    dec_by_exec = {d.agent_execution_id: d for d in decisions}
    activity_feed = [
        {
            "id": ex.id,
            "agent_name": ex.agent_name,
            "execution_mode": ex.execution_mode,
            "model_used": ex.model_used,
            "status": ex.status,
            "latency_ms": ex.latency_ms,
            "summary": dec_by_exec[ex.id].summary if ex.id in dec_by_exec else ex.agent_role,
            "reasoning": dec_by_exec[ex.id].reasoning if ex.id in dec_by_exec else "",
            "created_at": ex.created_at.isoformat() if ex.created_at else None,
        }
        for ex in executions
    ]

    default_model_cfg = (
        db.query(ModelConfiguration)
        .filter(ModelConfiguration.agent_name == "__ACTIVE_DEFAULT__")
        .first()
    )

    return {
        "demo_mode": settings.DEMO_MODE,
        "active_model": {
            "provider": default_model_cfg.provider if default_model_cfg else "ollama",
            "model_name": default_model_cfg.model_name if default_model_cfg else settings.OLLAMA_MODEL,
        },
        "kpis": {
            "total_active_disasters": total_active_disasters,
            "critical_incidents": critical_incidents,
            "available_warehouses": available_warehouses,
            "total_affected_locations": total_affected_locations,
            "total_people_affected": total_people_affected,
            "active_emergency_requests": active_emergency_requests,
            "available_vehicles": available_vehicles,
            "vehicles_in_transit": vehicles_in_transit,
            "available_warehouse_supplies": available_warehouse_supplies,
            "critical_supply_shortages": critical_supply_shortages,
            "pending_deliveries": pending_deliveries,
            "delayed_or_disrupted_deliveries": delayed_or_disrupted_deliveries,
            "completed_deliveries": completed_deliveries,
            "active_ai_agents": active_ai_agents,
            "blocked_roads": sum(1 for r in roads if r.is_blocked),
            "unread_notifications": unread_notifications,
            "pending_approvals": len(pending_runs),
        },
        "charts": {
            "incidents_by_severity": chart_severity,
            "supply_distribution": chart_supply_distribution,
            "vehicle_utilization": chart_vehicle_utilization,
            "delivery_completion": chart_delivery_rate,
            "warehouse_inventory": chart_warehouse_levels,
            "demand_vs_availability": chart_demand_vs_avail,
            "response_timeline": timeline,
        },
        "activity_feed": activity_feed,
        "pending_approvals": [
            {
                "workflow_run_id": r.id,
                "run_code": r.run_code,
                "incident_id": r.incident_id,
                "current_step": r.current_step,
                "explanation": r.explanation,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in pending_runs
        ],
    }
