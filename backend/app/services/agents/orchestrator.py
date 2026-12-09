"""Central LangGraph Multi-Agent Orchestrator for NextGen RescueSwarm AI."""

from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
import uuid
from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.models import DeliveryOrder, SupplyRequest, WorkflowRun
from app.services.agents.nodes import (
    demand_prediction_node,
    disaster_detection_node,
    dispatch_node,
    fleet_allocation_node,
    inventory_management_node,
    monitoring_feedback_node,
    route_optimization_node,
    situation_analysis_node,
)
from app.services.agents.state import SwarmWorkflowState


def _wrap_node(
    db: Session,
    run: WorkflowRun,
    step_label: str,
    fn: Callable[[SwarmWorkflowState, Session], SwarmWorkflowState],
):
    """Wrap an agent node with savepoint retry protection and live WorkflowRun progress updates."""

    def _runner(state: SwarmWorkflowState) -> SwarmWorkflowState:
        run.current_step = step_label
        last_err: Optional[Exception] = None
        for attempt in range(2):
            try:
                with db.begin_nested():
                    updated = fn(dict(state), db)
                return updated
            except Exception as exc:
                last_err = exc
        state.setdefault("errors", []).append(f"{step_label} failed after retry: {last_err}")
        return state

    return _runner


def _inventory_escalation_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Conditional escalation step when shortages remain after primary multi-warehouse search."""
    from app.services.agents.nodes import _log_agent_step
    from app.services.notification_service import create_notification

    inv = state.get("inventory_management", {})
    shortages = inv.get("remaining_shortages", {})
    create_notification(
        db,
        title="Coordinator Escalation: Unmet Relief Stock Deficit",
        message=f"All regional warehouses searched; external relief procurement needed for: {shortages}",
        category="inventory_shortage",
        severity="critical",
        target_role="ADMIN",
        reference_type="incident",
        reference_id=str(state.get("incident_id")),
    )
    _log_agent_step(
        db,
        state,
        agent_name="Inventory Management Agent",
        agent_role="Secondary shortage escalation & procurement alert",
        execution_mode="deterministic_fallback",
        model_used="deterministic-rules-v1",
        latency_ms=1,
        input_summary={"remaining_shortages": shortages},
        output_json={"escalation": True, "unmet_shortages": shortages},
        decision_type="shortage_escalation",
        summary=f"Escalated unmet supply deficit ({shortages}) to Emergency Coordinator & Relief Partners.",
        reasoning="Conditional LangGraph branch triggered by remaining_shortages > 0.",
        requires_approval=True,
    )
    return state


def _coordinator_escalation_node(state: SwarmWorkflowState, db: Session) -> SwarmWorkflowState:
    """Conditional escalation step when zero operational vehicles satisfy cargo constraints."""
    from app.services.agents.nodes import _log_agent_step
    from app.services.notification_service import create_notification

    alerts = state.get("coordinator_alerts", [])
    create_notification(
        db,
        title="Dispatch Halted: Insufficient Fleet Capacity",
        message="No available vehicle met cargo weight constraints. Coordinator intervention required.",
        category="vehicle_assigned",
        severity="critical",
        target_role="FLEET_MANAGER",
        reference_type="incident",
        reference_id=str(state.get("incident_id")),
    )
    _log_agent_step(
        db,
        state,
        agent_name="Fleet Allocation Agent",
        agent_role="Fleet capacity escalation gate",
        execution_mode="deterministic_fallback",
        model_used="deterministic-rules-v1",
        latency_ms=1,
        input_summary={"alerts": alerts},
        output_json={"dispatch_halted": True, "alerts": alerts},
        decision_type="fleet_escalation",
        summary="Halted automatic staging because no available vehicle satisfies capacity constraints.",
        reasoning="Conditional LangGraph branch prevented unsafe vehicle overloading.",
        requires_approval=True,
    )
    state["human_approval_status"] = "Awaiting Fleet/Coordinator Intervention"
    return state


def _route_after_inventory(state: SwarmWorkflowState) -> str:
    """Conditional edge: escalate shortage when alternative warehouses cannot cover demand."""
    if state.get("needs_alternative_warehouse"):
        return "inventory_escalation"
    return "route_optimization"


def _route_after_fleet(state: SwarmWorkflowState) -> str:
    """Conditional edge: halt dispatch if zero suitable vehicles were assigned."""
    fleet = state.get("fleet_allocation", {})
    if fleet.get("assigned_count", 0) == 0 and fleet.get("unassigned_count", 0) > 0:
        return "coordinator_escalation"
    return "dispatch"


def _summarize_execution_mode(trace: List[Dict[str, Any]]) -> str:
    modes = {t.get("execution_mode", "deterministic_fallback") for t in trace}
    if "local_ollama" in modes:
        return "local_ollama"
    if "cloud_api" in modes:
        return "cloud_api"
    return "deterministic_fallback"


def run_full_emergency_workflow(
    db: Session,
    *,
    incident_id: int,
    request_ids: Optional[List[int]] = None,
    approve_human_gate: bool = False,
    trigger_type: str = "emergency_analysis",
    approved_by_user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute the full 8-agent LangGraph emergency response workflow."""
    run = WorkflowRun(
        run_code=f"RUN-{uuid.uuid4().hex[:8].upper()}",
        trigger_type=trigger_type,
        incident_id=incident_id,
        request_id=request_ids[0] if request_ids else None,
        status="Running",
        current_step="Disaster Detection",
        requires_human_approval=not approve_human_gate,
        approved_by=approved_by_user_id if approve_human_gate else None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    initial_state: SwarmWorkflowState = {
        "workflow_run_id": run.id,
        "trigger_type": trigger_type,
        "incident_id": incident_id,
        "request_ids": request_ids or [],
        "approve_human_gate": approve_human_gate,
        "replan_mode": False,
        "coordinator_alerts": [],
        "execution_trace": [],
        "errors": [],
    }

    graph = StateGraph(SwarmWorkflowState)
    graph.add_node("disaster_detection", _wrap_node(db, run, "Disaster Detection", disaster_detection_node))
    graph.add_node("situation_analysis", _wrap_node(db, run, "Situation Analysis", situation_analysis_node))
    graph.add_node("demand_prediction", _wrap_node(db, run, "Demand Prediction", demand_prediction_node))
    graph.add_node("inventory_management", _wrap_node(db, run, "Inventory Management", inventory_management_node))
    graph.add_node("inventory_escalation", _wrap_node(db, run, "Inventory Escalation", _inventory_escalation_node))
    graph.add_node("route_optimization", _wrap_node(db, run, "Route Optimization", route_optimization_node))
    graph.add_node("fleet_allocation", _wrap_node(db, run, "Fleet Allocation", fleet_allocation_node))
    graph.add_node("coordinator_escalation", _wrap_node(db, run, "Coordinator Escalation", _coordinator_escalation_node))
    graph.add_node("dispatch", _wrap_node(db, run, "Dispatch", dispatch_node))
    graph.add_node("monitoring_feedback", _wrap_node(db, run, "Monitoring & Feedback", monitoring_feedback_node))

    graph.set_entry_point("disaster_detection")
    graph.add_edge("disaster_detection", "situation_analysis")
    graph.add_edge("situation_analysis", "demand_prediction")
    graph.add_edge("demand_prediction", "inventory_management")
    graph.add_conditional_edges(
        "inventory_management",
        _route_after_inventory,
        {
            "inventory_escalation": "inventory_escalation",
            "route_optimization": "route_optimization",
        },
    )
    graph.add_edge("inventory_escalation", "route_optimization")
    graph.add_edge("route_optimization", "fleet_allocation")
    graph.add_conditional_edges(
        "fleet_allocation",
        _route_after_fleet,
        {
            "coordinator_escalation": "coordinator_escalation",
            "dispatch": "dispatch",
        },
    )
    graph.add_edge("coordinator_escalation", "monitoring_feedback")
    graph.add_edge("dispatch", "monitoring_feedback")
    graph.add_edge("monitoring_feedback", END)

    compiled = graph.compile()
    final_state: SwarmWorkflowState = compiled.invoke(initial_state)

    trace = final_state.get("execution_trace", [])
    run.ai_execution_mode = _summarize_execution_mode(trace)
    run.state_json = {
        "disaster_detection": final_state.get("disaster_detection", {}),
        "situation_analysis": final_state.get("situation_analysis", {}),
        "demand_prediction": final_state.get("demand_prediction", {}),
        "inventory_management": final_state.get("inventory_management", {}),
        "route_optimization": final_state.get("route_optimization", {}),
        "fleet_allocation": final_state.get("fleet_allocation", {}),
        "dispatch_result": final_state.get("dispatch_result", {}),
        "monitoring_feedback": final_state.get("monitoring_feedback", {}),
        "coordinator_alerts": final_state.get("coordinator_alerts", []),
        "execution_trace": trace,
    }
    run.explanation = (
        f"Orchestrator completed {len(trace)} agent step(s) for Incident #{incident_id}. "
        f"Mode: {run.ai_execution_mode}. Status: {final_state.get('human_approval_status', 'Completed')}."
    )
    run.status = "Completed" if approve_human_gate else "Awaiting Approval"
    run.current_step = "Monitoring & Feedback" if approve_human_gate else "Human Approval Gate"
    run.completed_at = datetime.now(timezone.utc) if approve_human_gate else None
    db.commit()

    return {
        "workflow_run_id": run.id,
        "run_code": run.run_code,
        "status": run.status,
        "current_step": run.current_step,
        "ai_execution_mode": run.ai_execution_mode,
        "requires_human_approval": run.requires_human_approval,
        "explanation": run.explanation,
        "state": run.state_json,
    }


def approve_and_dispatch_workflow(
    db: Session,
    *,
    workflow_run_id: Optional[int] = None,
    request_ids: Optional[List[int]] = None,
    approved_by_user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Execute the human-approved Dispatch -> Monitoring LangGraph leg."""
    run = None
    if workflow_run_id:
        run = db.query(WorkflowRun).filter(WorkflowRun.id == workflow_run_id).first()

    if run is not None:
        prior_state = dict(run.state_json or {})
        state: SwarmWorkflowState = {
            "workflow_run_id": run.id,
            "trigger_type": "human_approved_dispatch",
            "incident_id": run.incident_id or 0,
            "request_ids": request_ids or [
                p["request_id"]
                for p in prior_state.get("inventory_management", {}).get("plans", [])
            ],
            "approve_human_gate": True,
            "route_optimization": prior_state.get("route_optimization", {}),
            "fleet_allocation": prior_state.get("fleet_allocation", {}),
            "inventory_management": prior_state.get("inventory_management", {}),
            "execution_trace": list(prior_state.get("execution_trace", [])),
            "coordinator_alerts": list(prior_state.get("coordinator_alerts", [])),
            "errors": [],
        }
        run.status = "Running"
        run.requires_human_approval = False
        run.approved_by = approved_by_user_id
    else:
        reqs = (
            db.query(SupplyRequest).filter(SupplyRequest.id.in_(request_ids or [])).all()
            if request_ids
            else db.query(SupplyRequest)
            .filter(SupplyRequest.status.in_(["Pending", "Analyzing", "Allocated", "Approved"]))
            .all()
        )
        inc_id = reqs[0].incident_id if reqs else 1
        return run_full_emergency_workflow(
            db,
            incident_id=inc_id,
            request_ids=[r.id for r in reqs],
            approve_human_gate=True,
            trigger_type="human_approved_dispatch",
            approved_by_user_id=approved_by_user_id,
        )

    graph = StateGraph(SwarmWorkflowState)
    graph.add_node("dispatch", _wrap_node(db, run, "Dispatch", dispatch_node))
    graph.add_node("monitoring_feedback", _wrap_node(db, run, "Monitoring & Feedback", monitoring_feedback_node))
    graph.set_entry_point("dispatch")
    graph.add_edge("dispatch", "monitoring_feedback")
    graph.add_edge("monitoring_feedback", END)
    compiled = graph.compile()
    final_state: SwarmWorkflowState = compiled.invoke(state)

    trace = final_state.get("execution_trace", [])
    run.state_json = {
        **(run.state_json or {}),
        "dispatch_result": final_state.get("dispatch_result", {}),
        "monitoring_feedback": final_state.get("monitoring_feedback", {}),
        "execution_trace": trace,
    }
    run.status = "Completed"
    run.current_step = "Completed"
    run.completed_at = datetime.now(timezone.utc)
    run.explanation = (
        f"Coordinator approved dispatch. {len(final_state.get('dispatch_result', {}).get('orders', []))} "
        "delivery order(s) active under Monitoring & Feedback Agent."
    )
    db.commit()

    return {
        "workflow_run_id": run.id,
        "run_code": run.run_code,
        "status": run.status,
        "current_step": run.current_step,
        "ai_execution_mode": run.ai_execution_mode,
        "explanation": run.explanation,
        "state": run.state_json,
    }


def run_replan_workflow(
    db: Session,
    *,
    incident_id: Optional[int] = None,
    delivery_order_id: Optional[int] = None,
    reason: str = "Road blockage or vehicle breakdown detected",
) -> Dict[str, Any]:
    """Execute conditional replanning across Monitoring -> Route -> Fleet -> Monitoring."""
    if not incident_id and delivery_order_id:
        order = db.query(DeliveryOrder).filter(DeliveryOrder.id == delivery_order_id).first()
        if order:
            incident_id = order.incident_id
    if not incident_id:
        active_order = (
            db.query(DeliveryOrder)
            .filter(DeliveryOrder.status.notin_(["Delivered", "Cancelled"]))
            .order_by(DeliveryOrder.id.desc())
            .first()
        )
        incident_id = active_order.incident_id if active_order else 1

    orders = (
        db.query(DeliveryOrder)
        .filter(
            DeliveryOrder.incident_id == incident_id,
            DeliveryOrder.status.notin_(["Delivered", "Cancelled"]),
        )
        .all()
    )
    req_ids = [o.request_id for o in orders]

    run = WorkflowRun(
        run_code=f"RPL-{uuid.uuid4().hex[:8].upper()}",
        trigger_type="autonomous_replan",
        incident_id=incident_id,
        status="Replanning",
        current_step="Monitoring & Feedback",
        requires_human_approval=False,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    initial_state: SwarmWorkflowState = {
        "workflow_run_id": run.id,
        "trigger_type": "autonomous_replan",
        "incident_id": incident_id,
        "request_ids": req_ids,
        "approve_human_gate": True,
        "replan_mode": True,
        "replan_delivery_order_id": delivery_order_id,
        "replan_reason": reason,
        "inventory_management": {
            "plans": [
                {
                    "request_id": o.request_id,
                    "primary_warehouse_id": o.warehouse_id,
                }
                for o in orders
            ]
        },
        "coordinator_alerts": [reason],
        "execution_trace": [],
        "errors": [],
    }

    graph = StateGraph(SwarmWorkflowState)
    graph.add_node("route_optimization", _wrap_node(db, run, "Route Optimization", route_optimization_node))
    graph.add_node("fleet_allocation", _wrap_node(db, run, "Fleet Allocation", fleet_allocation_node))
    graph.add_node("monitoring_feedback", _wrap_node(db, run, "Monitoring & Feedback", monitoring_feedback_node))
    graph.set_entry_point("route_optimization")
    graph.add_edge("route_optimization", "fleet_allocation")
    graph.add_edge("fleet_allocation", "monitoring_feedback")
    graph.add_edge("monitoring_feedback", END)

    compiled = graph.compile()
    final_state: SwarmWorkflowState = compiled.invoke(initial_state)

    trace = final_state.get("execution_trace", [])
    run.ai_execution_mode = _summarize_execution_mode(trace)
    run.state_json = {
        "reason": reason,
        "route_optimization": final_state.get("route_optimization", {}),
        "fleet_allocation": final_state.get("fleet_allocation", {}),
        "monitoring_feedback": final_state.get("monitoring_feedback", {}),
        "execution_trace": trace,
    }
    run.status = "Completed"
    run.current_step = "Completed"
    run.completed_at = datetime.now(timezone.utc)
    run.explanation = (
        f"Autonomous replanning triggered ({reason}). "
        f"{len(final_state.get('monitoring_feedback', {}).get('rerouted_orders', []))} route(s) updated, "
        f"{len(final_state.get('monitoring_feedback', {}).get('reassigned_orders', []))} vehicle(s) reassigned."
    )
    db.commit()

    return {
        "workflow_run_id": run.id,
        "run_code": run.run_code,
        "status": run.status,
        "ai_execution_mode": run.ai_execution_mode,
        "explanation": run.explanation,
        "state": run.state_json,
    }
