"""Shared structured JSON workflow state for the LangGraph multi-agent orchestrator."""

from typing import Any, Dict, List, Optional, TypedDict


class SwarmWorkflowState(TypedDict, total=False):
    workflow_run_id: int
    trigger_type: str
    incident_id: int
    request_ids: List[int]
    approve_human_gate: bool
    replan_mode: bool
    replan_delivery_order_id: Optional[int]
    replan_reason: Optional[str]

    # Structured outputs exchanged across the 8 agents
    disaster_detection: Dict[str, Any]
    situation_analysis: Dict[str, Any]
    demand_prediction: Dict[str, Any]
    inventory_management: Dict[str, Any]
    route_optimization: Dict[str, Any]
    fleet_allocation: Dict[str, Any]
    human_approval_status: str
    dispatch_result: Dict[str, Any]
    monitoring_feedback: Dict[str, Any]

    # Control / retry / audit fields
    needs_alternative_warehouse: bool
    needs_vehicle_reassignment: bool
    needs_route_recalc: bool
    reassigned_in_fleet: List[str]
    coordinator_alerts: List[str]
    execution_trace: List[Dict[str, Any]]
    errors: List[str]
    final_explanation: str
