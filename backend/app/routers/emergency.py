"""Central AI Orchestrator APIs (analyze, human-approved dispatch, replan, workflows)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, require_roles
from app.database import get_db
from app.models import DisasterIncident, User, WorkflowRun
from app.schemas import EmergencyAnalyzeRequest, EmergencyDispatchRequest, EmergencyReplanRequest
from app.services.agents.orchestrator import (
    approve_and_dispatch_workflow,
    run_full_emergency_workflow,
    run_replan_workflow,
)


router = APIRouter(prefix="/api/emergency", tags=["AI Orchestrator"])


@router.post("/analyze")
def analyze_emergency(
    payload: EmergencyAnalyzeRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    inc = db.query(DisasterIncident).filter(DisasterIncident.id == payload.incident_id).first()
    if not inc:
        raise HTTPException(status_code=404, detail="Disaster incident not found")
    return run_full_emergency_workflow(
        db,
        incident_id=payload.incident_id,
        request_ids=payload.request_ids,
        approve_human_gate=False,
        trigger_type="manual_ai_analyze",
    )


@router.post("/dispatch")
def dispatch_emergency(
    payload: EmergencyDispatchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    if not payload.approve_human_gate:
        raise HTTPException(
            status_code=400,
            detail="Human authorization (approve_human_gate=true) is required before dispatch.",
        )
    return approve_and_dispatch_workflow(
        db,
        workflow_run_id=payload.workflow_run_id,
        request_ids=payload.request_ids,
        approved_by_user_id=user.id,
    )


@router.post("/replan")
def replan_emergency(
    payload: EmergencyReplanRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    return run_replan_workflow(
        db,
        incident_id=payload.incident_id,
        delivery_order_id=payload.delivery_order_id,
        reason=payload.reason,
    )


@router.get("/workflows")
def list_workflows(db: Session = Depends(get_db)):
    rows = db.query(WorkflowRun).order_by(WorkflowRun.id.desc()).limit(30).all()
    return [
        {
            "id": r.id,
            "run_code": r.run_code,
            "trigger_type": r.trigger_type,
            "incident_id": r.incident_id,
            "status": r.status,
            "current_step": r.current_step,
            "ai_execution_mode": r.ai_execution_mode,
            "requires_human_approval": r.requires_human_approval,
            "explanation": r.explanation,
            "state": r.state_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]
