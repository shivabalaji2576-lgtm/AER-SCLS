"""AI Agents status/activity and AI Model Control Center APIs."""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import ROLE_ADMIN, ROLE_COORDINATOR, require_roles
from app.config import settings
from app.database import get_db
from app.models import AgentDecision, AgentExecution, ModelConfiguration, User
from app.schemas import ModelSelectRequest, ModelTestRequest
from app.services.agents.nodes import AGENT_SPECS
from app.services.ai_model_manager import MODEL_CATALOG_METADATA, ai_model_manager


router = APIRouter(tags=["AI Agents & Model Control Center"])


@router.get("/api/agents/status")
def get_agents_status(db: Session = Depends(get_db)):
    configs = {c.agent_name: c for c in db.query(ModelConfiguration).all()}
    result = []
    for agent_name, role_desc in AGENT_SPECS:
        last_exec = (
            db.query(AgentExecution)
            .filter(AgentExecution.agent_name == agent_name)
            .order_by(AgentExecution.id.desc())
            .first()
        )
        total_runs = db.query(AgentExecution).filter(AgentExecution.agent_name == agent_name).count()
        cfg = configs.get(agent_name) or configs.get("__ACTIVE_DEFAULT__")
        result.append(
            {
                "agent_name": agent_name,
                "role": role_desc,
                "configured_provider": cfg.provider if cfg else "ollama",
                "configured_model": cfg.model_name if cfg else settings.OLLAMA_MODEL,
                "total_runs": total_runs,
                "last_execution_mode": last_exec.execution_mode if last_exec else "ready",
                "last_model_used": last_exec.model_used if last_exec else (cfg.model_name if cfg else "deterministic-rules-v1"),
                "last_status": last_exec.status if last_exec else "Idle",
                "last_latency_ms": last_exec.latency_ms if last_exec else 0,
                "last_run_at": last_exec.created_at.isoformat() if last_exec and last_exec.created_at else None,
            }
        )
    return result


@router.get("/api/agents/activity")
def get_agents_activity(
    agent_name: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(AgentExecution)
    if agent_name:
        q = q.filter(AgentExecution.agent_name == agent_name)
    execs = q.order_by(AgentExecution.id.desc()).limit(min(limit, 200)).all()
    dec_map = {
        d.agent_execution_id: d
        for d in db.query(AgentDecision)
        .filter(AgentDecision.agent_execution_id.in_([e.id for e in execs] or [-1]))
        .all()
    }
    return [
        {
            "id": e.id,
            "workflow_run_id": e.workflow_run_id,
            "agent_name": e.agent_name,
            "agent_role": e.agent_role,
            "execution_mode": e.execution_mode,
            "model_used": e.model_used,
            "status": e.status,
            "latency_ms": e.latency_ms,
            "summary": dec_map[e.id].summary if e.id in dec_map else "",
            "reasoning": dec_map[e.id].reasoning if e.id in dec_map else "",
            "confidence": dec_map[e.id].confidence if e.id in dec_map else None,
            "requires_approval": dec_map[e.id].requires_approval if e.id in dec_map else False,
            "input_summary": e.input_summary,
            "output_json": e.output_json,
            "error_message": e.error_message,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in execs
    ]


@router.get("/api/models/status")
def get_models_status(db: Session = Depends(get_db)):
    configs = db.query(ModelConfiguration).order_by(ModelConfiguration.id.asc()).all()
    default_cfg = next((c for c in configs if c.agent_name == "__ACTIVE_DEFAULT__"), None)
    endpoint = default_cfg.endpoint_url if default_cfg else settings.OLLAMA_BASE_URL
    ollama_info = ai_model_manager.get_installed_ollama_models(endpoint)

    total_exec = sum(c.total_executions or 0 for c in configs if c.agent_name != "__ACTIVE_DEFAULT__")
    total_fail = sum(c.failed_executions or 0 for c in configs if c.agent_name != "__ACTIVE_DEFAULT__")
    latencies = [c.avg_response_ms for c in configs if c.agent_name != "__ACTIVE_DEFAULT__" and (c.total_executions or 0) > 0]
    avg_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    # Never expose secret API key values — expose booleans only
    return {
        "active_model": {
            "provider": default_cfg.provider if default_cfg else "ollama",
            "model_name": default_cfg.model_name if default_cfg else settings.OLLAMA_MODEL,
            "model_type": default_cfg.model_type if default_cfg else "reasoning",
            "is_local": default_cfg.is_local if default_cfg else True,
            "endpoint_url": endpoint,
            "license_info": default_cfg.license_info if default_cfg else "Verify model card",
        },
        "execution_priority": [p.strip() for p in settings.AI_PROVIDER_PRIORITY.split(",") if p.strip()],
        "ollama": ollama_info,
        "cloud_providers": {
            "gemini_configured": bool(settings.GEMINI_API_KEY),
            "gemini_model": settings.GEMINI_MODEL,
            "openai_configured": bool(settings.OPENAI_API_KEY),
            "openai_model": settings.OPENAI_MODEL,
        },
        "metrics": {
            "total_executions": total_exec,
            "failed_executions": total_fail,
            "avg_response_ms": avg_ms,
        },
        "catalog": [
            {"model_name": name, **meta} for name, meta in MODEL_CATALOG_METADATA.items()
        ],
        "agent_assignments": [
            {
                "id": c.id,
                "agent_name": c.agent_name,
                "provider": c.provider,
                "model_name": c.model_name,
                "endpoint_url": c.endpoint_url,
                "model_type": c.model_type,
                "license_info": c.license_info,
                "is_local": c.is_local,
                "total_executions": c.total_executions,
                "failed_executions": c.failed_executions,
                "avg_response_ms": c.avg_response_ms,
                "last_success_at": c.last_success_at.isoformat() if c.last_success_at else None,
                "last_status": c.last_status,
            }
            for c in configs
            if c.agent_name != "__ACTIVE_DEFAULT__"
        ],
    }


@router.post("/api/models/select")
def select_active_model(
    payload: ModelSelectRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles([ROLE_ADMIN])),
):
    meta = MODEL_CATALOG_METADATA.get(payload.model_name, {})
    is_local = payload.provider in ("ollama", "deterministic")
    endpoint = payload.endpoint_url or settings.OLLAMA_BASE_URL
    license_info = meta.get("license_info", f"{payload.provider} ({payload.model_name})")

    targets = (
        db.query(ModelConfiguration).filter(ModelConfiguration.agent_name == payload.agent_name).all()
        if payload.agent_name
        else db.query(ModelConfiguration).all()
    )
    if not targets:
        raise HTTPException(status_code=404, detail="Model configuration target not found")

    for cfg in targets:
        cfg.provider = payload.provider
        cfg.model_name = payload.model_name
        cfg.endpoint_url = endpoint
        cfg.is_local = is_local
        cfg.license_info = license_info
        cfg.last_status = f"Switched to {payload.provider}:{payload.model_name}"

    db.commit()
    return {
        "updated": len(targets),
        "provider": payload.provider,
        "model_name": payload.model_name,
        "is_local": is_local,
        "endpoint_url": endpoint,
    }


@router.post("/api/models/test")
def test_model_connection(
    payload: ModelTestRequest,
    _: User = Depends(require_roles([ROLE_ADMIN, ROLE_COORDINATOR])),
):
    return ai_model_manager.test_connection(
        provider=payload.provider,
        model_name=payload.model_name,
        endpoint_url=payload.endpoint_url,
    )
