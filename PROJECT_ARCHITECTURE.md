# NextGen RescueSwarm AI — Project Architecture

## 1. Transformation from NextGen Delivery Hub

The original **NextGen Delivery Hub** (`index.html` + `style.css`) provided the visual identity (`#020617` / `#0a1a33` dark navy surfaces, `#f59e0b` / `#f97316` / `#facc15` amber-orange highlights, `Roboto` typography, `.main-navbar`, `.feature-card`, `.detail-card`, `.founder-card`, `.partner-card`, `.footer-bar`) and domain sections (`Home`, `Why Us?`, `Ideology`, `Partners`, `Founders`).

| Original NextGen Module | NextGen RescueSwarm AI Module |
|---|---|
| Logistics Network | Emergency Response Network (`PartnersAndAboutPage.jsx`) |
| Shippers / Partners | Relief Organizations & Partner Onboarding (`/api/partners`) |
| Brokers | Emergency Coordinators (`EMERGENCY_COORDINATOR` role) |
| Fleet Owners | Emergency Vehicle Providers & Fleet Ops (`FleetPage.jsx`) |
| Logistics Employee Control Center | Emergency Command Center (`CommandDashboard.jsx`) |
| Load Management | Emergency Supply Requests (`SupplyRequestsPage.jsx`) |
| Route Management | Safe Emergency Route Planning (`RoutePlannerPage.jsx`) |
| Delivery Management | Relief Delivery Management (`DeliveriesPage.jsx`) |

## 2. Layered Stack

```
┌───────────────────────────────────────────────────────────────────────────┐
│ React 18 + Vite + Tailwind CSS + Preserved NextGen CSS + Recharts + Leaflet │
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
