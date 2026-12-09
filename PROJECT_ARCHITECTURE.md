# AER-SCLS — Project Architecture

## 1. Platform Module Mapping

AER-SCLS features a dark-navy (`#020617` / `#0a1a33`) and amber/orange (`#f59e0b` / `#f97316` / `#facc15`) command-center interface built across dedicated emergency logistics workflows:

| Emergency Capability | AER-SCLS Module |
|---|---|
| Emergency Response Network | `PartnersAndAboutPage.jsx` |
| Relief Organizations & Partners | `/api/partners` |
| Emergency Coordinators | `EMERGENCY_COORDINATOR` role |
| Emergency Fleet Management | `FleetPage.jsx` |
| Emergency Command Center | `CommandDashboard.jsx` |
| Emergency Supply Requests | `SupplyRequestsPage.jsx` |
| Safe Emergency Route Planning | `RoutePlannerPage.jsx` |
| Relief Delivery Management | `DeliveriesPage.jsx` |

## 2. Layered Stack

```
┌───────────────────────────────────────────────────────────────────────────┐
│ React 18 + Vite + Tailwind CSS + Recharts + Leaflet                       │
└──────────────────────────────┬────────────────────────────────────────────┘
                               │ HTTP/JSON + Vite Proxy (/api, /ws, /uploads)
┌──────────────────────────────▼────────────────────────────────────────────┐
│ FastAPI Application (backend/app/main.py)                                 │
│  • Auth & RBAC (PBKDF2-SHA256 + JWT)                                      │
│  • Rate Limiter & Pydantic Input Validation                               │
│  • Routers: dashboard, incidents, warehouses, vehicles, requests,         │
│    deliveries, routes, emergency, agents_models, simulation, partners     │
└───────┬──────────────────────────┬───────────────────────────┬────────────┘
        │                          │                           │
┌───────▼────────┐      ┌──────────▼──────────┐      ┌─────────▼───────────┐
│ LangGraph 8-   │      │ Deterministic Ops   │      │ External/Local      │
│ Agent Swarm    │      │ • Dijkstra Router   │      │ Integrations        │
│ (orchestrator) │      │ • Demand Rules      │      │ • Ollama (local)    │
│                │      │ • Allocation Solver │      │ • Open-Meteo        │
│                │      │ • Capacity Validator│      │ • OSRM (when clear) │
└───────┬────────┘      └──────────┬──────────┘      └─────────────────────┘
        │                          │
┌───────▼──────────────────────────▼────────────────────────────────────────┐
│ SQLAlchemy 2.x Relational Store (SQLite WAL default / PostgreSQL-ready)   │
│ 21 Tables with Foreign Keys, CheckConstraints & Transactional Reservations│
└───────────────────────────────────────────────────────────────────────────┘
```

## 3. Deterministic vs. LLM Division of Responsibility

- **Deterministic Python / Optimization:**
  - Supply demand calculation (`compute_supply_demand`)
  - Multi-warehouse stock reservation (`optimize_warehouse_allocations` + DB `CheckConstraint`)
  - Vehicle capacity & availability validation (`select_optimal_vehicle`)
  - Road network distance, ETA, and blockage-avoidance pathfinding (`calculate_safe_route` via Dijkstra / OSRM)
- **AI Reasoning Layer (`AIModelManager`):**
  - Interprets disaster context, weather alerts, imagery (when vision model installed), shortage narratives, and operational recommendations via Ollama -> optional Cloud -> Deterministic fallback.
