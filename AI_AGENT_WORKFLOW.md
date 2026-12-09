# NextGen RescueSwarm AI — Multi-Agent LangGraph Workflow

## 1. Central Orchestrator (`backend/app/services/agents/orchestrator.py`)

The orchestrator uses `langgraph.graph.StateGraph` operating over `SwarmWorkflowState` (a structured `TypedDict` passing JSON objects across nodes). Every node runs inside a SQLAlchemy nested savepoint with retry handling and logs an `AgentExecution` + `AgentDecision` record.

```
Disaster Detection ──▶ Situation Analysis ──▶ Demand Prediction ──▶ Inventory Management
                                                                           │
         ┌─── (shortage > 0: inventory_escalation) ◀───────────────────────┤ (covered)
         ▼                                                                 ▼
  Route Optimization ◀─────────────────────────────────────────────────────┘
         │
         ▼
  Fleet Allocation ─── (zero capacity-valid vehicles) ──▶ coordinator_escalation ──┐
         │                                                                           │
         ▼ (vehicles matched)                                                        │
 [Human Approval Gate] ──▶ Dispatch ──▶ Monitoring & Feedback ◀──────────────────────┘
                                                │
                                                └──▶ Replan (Road Block / Breakdown)
```

## 2. Specialized Agent Responsibilities

1. **Disaster Detection Agent:** Pulls weather (`Open-Meteo` or clearly-labelled simulated weather), checks attached incident imagery, classifies hazard severity, and extracts affected zone metadata.
2. **Situation Analysis Agent:** Evaluates population impact and access restrictions (`Cut Off`, `Partially Blocked`, `Accessible`), computes urgency scores, and sets `ai_recommended_priority` on supply requests.
3. **Demand Prediction Agent:** Runs deterministic per-capita supply calculations (water, food packets, blankets, emergency kits, hygiene kits, first-aid kits, standard relief medicine packs, medical equipment) and flags aggregate shortages.
4. **Inventory Management Agent:** Queries active warehouses sorted by distance, solves optimal multi-warehouse allocations, creates `SupplyAllocation` records with duplicate prevention, increments `reserved_stock`, and logs `RESERVE` transactions.
5. **Route Optimization Agent:** Runs Dijkstra on the regional corridor graph avoiding blocked segments (`road_conditions.is_blocked == True`), enriches with OSRM when corridors are clear, and computes alternative contingency routes.
6. **Fleet Allocation Agent:** Matches `Available` + `Operational` vehicles meeting `load_capacity_kg >= cargo_weight_kg`, preventing double assignments.
7. **Dispatch Agent:** Stages `Pending Approval` delivery orders until human authorization is granted (`POST /api/emergency/dispatch`), then atomically deducts `current_stock`, releases `reserved_stock`, marks vehicles `In Transit`, and emits tracking breadcrumbs.
8. **Monitoring & Feedback Agent:** Audits active deliveries against road blockages and vehicle breakdowns; triggers conditional replanning (`run_replan_workflow`) when disruptions are detected.

## 3. AI Execution Priority & Model Licensing

Execution priority configured via `AI_PROVIDER_PRIORITY=local,cloud,fallback`:
1. **Local Open-Weight (Ollama):** Checks `GET /api/tags` before calling `/api/generate` (never auto-pulls oversized weights).
2. **Optional Cloud Fallback:** Uses `GEMINI_API_KEY` or `OPENAI_API_KEY` only when configured.
3. **Deterministic Rule-Based Fallback:** Guarantees 100% functional execution offline and without API keys.

### Model License Notes
- `qwen2.5:7b`: Apache-2.0 (verify tag on Ollama library).
- `qwen2.5:3b` / `qwen2.5vl:3b`: Qwen Research License (non-OSI; review model card before commercial deployment).
- `llama3.1:8b`: Meta Llama 3.1 Community License (open-weight, not OSI-approved open source).
- `bge-m3`: MIT License.
- `deterministic-rules-v1`: Built-in deterministic project logic (zero external dependencies).
