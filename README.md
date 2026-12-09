# AER-SCLS — Autonomous Emergency Response & Supply Chain Logistics Swarm

**Tagline:** *Intelligent Multi-Agent Coordination for Disaster Relief*

AER-SCLS is an AI-powered emergency response and supply chain platform that coordinates essential supply distribution during disasters. It monitors weather conditions and simulated vehicle locations, tracks warehouse inventories, computes safe delivery routes avoiding blocked corridors, and coordinates relief orders through an eight-agent **LangGraph** swarm with human-in-the-loop dispatch approval.

## Live Deployment & Links

- **GitHub Pages UI:** [https://shivabalaji2576-lgtm.github.io/AER-SCLS/](https://shivabalaji2576-lgtm.github.io/AER-SCLS/) *(published via [`.github/workflows/deploy-pages.yml`](./.github/workflows/deploy-pages.yml), connected to the Render backend)*
- **Live Full-Stack App (Render):** [https://aer-scls.onrender.com](https://aer-scls.onrender.com)
- **Live Backend Health & API Docs:** [https://aer-scls.onrender.com/api/health](https://aer-scls.onrender.com/api/health) · [https://aer-scls.onrender.com/docs](https://aer-scls.onrender.com/docs)
- **GitHub Repository:** [https://github.com/shivabalaji2576-lgtm/AER-SCLS.git](https://github.com/shivabalaji2576-lgtm/AER-SCLS.git)
- **API Keys Required:** **None** — runs out of the box using built-in deterministic AI fallback (`deterministic-rules-v1`), Open-Meteo weather, OSRM/Dijkstra routing, and SQLite.

---

## Problem Statement & Solution Overview

- **Chosen Vertical:** **Autonomous Emergency Response & Supply Chain Logistics Swarm (AER-SCLS)** — Disaster Relief & Emergency Supply Chain Operations.
- **Approach and Logic:** Hybrid **Multi-Agent + Deterministic Logistics** architecture. An eight-agent **LangGraph** state graph orchestrates situational reasoning (`Ollama` local open-weight models, optional cloud fallback, or `deterministic-rules-v1`), while all safety-critical calculations (per-capita demand estimation, negative-stock prevention, duplicate allocation locks, vehicle weight-capacity guards, and blocked-road Dijkstra/OSRM detours) execute strictly in deterministic Python + SQLAlchemy transactions. Human coordinators explicitly approve staged allocations before dispatch.
- **How the Solution Works:**
  1. Incidents and live weather (**Open-Meteo** with offline simulated fallback) enter via the Disaster Monitoring module or the interactive Simulation Lab.
  2. Eight collaborative **LangGraph** agents (`Disaster Detection` → `Situation Analysis` → `Demand Prediction` → `Inventory Management` → `Route Optimization` → `Fleet Allocation` → `Human Approval Gate` → `Dispatch Coordination` → `Monitoring & Feedback`) compute demand, reserve stock across nearest suitable warehouses, pick non-blocked routes, and match vehicles by capacity.
  3. After human approval, dispatch orders go live on the Leaflet/OpenStreetMap command map and update in real time via WebSockets, dynamically replanning around simulated road blockages, vehicle breakdowns, and supply shortages.
- **Assumptions Made:**
  1. Per-capita baseline supply rules (`food_packets`, `drinking_water`, `medicines`, `first_aid_kits`, blankets) use transparent configurable demo multipliers rather than clinical medical triage prescriptions.
  2. Fleet GPS coordinates, road-closure toggles, and simulation lab incidents are clearly labelled simulated operational telemetry (`DEMO_MODE=true`), and open routing paths represent candidate corridors requiring ground verification during real disasters.
  3. Built to stay lightweight (`< 2 MB` total repo, single `main` branch) and work cleanly without paid API keys.

---

## Key Features

- **Emergency Command Dashboard:** 14 live KPIs (active/critical incidents, affected population, pending requests, warehouses, vehicles, supplies, low-stock warnings, active/disrupted/completed deliveries, AI agents), 7 Recharts analytics charts, Human Approval queue, and live AI activity feed.
- **Disaster Monitoring & Affected Locations:** Incident CRUD, close & delete controls, disaster photo uploads, Open-Meteo weather integration, and per-zone affected population/access status management.
- **Interactive Emergency Map (Leaflet + OpenStreetMap):** Color-coded markers for disasters, affected villages, warehouses, emergency vehicles, blocked roads, and clickable delivery/alternative routes with legend.
- **Warehouses & Transactional Inventory:** Multi-warehouse tracking across 10+ emergency categories (including Food Packets, Drinking Water, Medicines, First-Aid Kits, Clothing, Blankets, Rescue Equipment, Hygiene Kits, Emergency Kits), expiry dates, negative-stock prevention, duplicate-allocation prevention, and transaction audit ledger.
- **Emergency Supply Requests & Details History:** Requesting organization, required delivery time, AI priority recommendations, sorting/filtering, safe cancellation releasing stock/vehicles, and full Request History inspector.
- **Fleet & Route Optimization:** Vehicle registration, fuel/operational status, simulated GPS movement ticks, manual capacity-checked assignment, breakdown recovery, and Dijkstra/OSRM routing with blockage avoidance.
- **AI Model Control Center & Swarm History:** Visual 8-agent LangGraph workflow diagram, input/output/explanation inspector, Ollama local open-weight model support (`qwen2.5:7b`, `qwen2.5vl:3b`) with transparent deterministic fallback.
- **Disaster Simulation Lab:** Repeatable Flood (3 villages), Cyclone, Earthquake, Landslide, Road Blockage, Vehicle Breakdown, Medicine Shortage, Population Escalation, Severity Escalation, Pause/Resume, Complete Delivery Tracking, and Reset Demo.
- **RBAC Security & Notifications:** PBKDF2-SHA256 + JWT auth across 5 roles (`ADMIN`, `EMERGENCY_COORDINATOR`, `WAREHOUSE_MANAGER`, `FLEET_MANAGER`, `RELIEF_PARTNER`) plus WebSocket & in-app notifications.

---

## System Architecture

```mermaid
flowchart LR
  UI["React 18 + Vite + Tailwind + Leaflet + Recharts"] -->|REST JSON & WebSocket| API["FastAPI Backend (backend/app/main.py)"]
  API --> AUTH["PBKDF2-SHA256 + JWT RBAC"]
  API --> SWARM["Central LangGraph 8-Agent Orchestrator"]
  API --> DET["Deterministic Services: Dijkstra/OSRM + Demand/Capacity Rules"]
  SWARM --> MM["AI Model Manager (Ollama -> Optional Key -> Deterministic Fallback)"]
  API --> DB["SQLAlchemy 2.x (SQLite WAL default / PostgreSQL-ready, 21 Tables)"]
  API --> EXT["Open-Meteo Weather & OSRM Public APIs (Graceful Offline Fallback)"]
```

## Multi-Agent Workflow

```mermaid
flowchart TD
  D1["1. Disaster Detection Agent"] --> D2["2. Situation Analysis Agent"]
  D2 --> D3["3. Demand Prediction Agent"]
  D3 --> D4["4. Inventory Management Agent"]
  D4 -->|Shortage > 0| ESC1["inventory_escalation"]
  D4 -->|Stock Covered| D5["5. Route Optimization Agent"]
  ESC1 --> D5
  D5 --> D6["6. Fleet Allocation Agent"]
  D6 -->|No Suitable Vehicle| ESC2["coordinator_escalation"]
  D6 -->|Vehicles Matched| GATE["Human Approval Gate"]
  GATE --> D7["7. Dispatch Coordination Agent"]
  D7 --> D8["8. Monitoring & Feedback Agent"]
  ESC2 --> D8
  D8 -->|Road Block / Breakdown| D5
```

## Database Relationship Summary

See [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) for full details across all 21 tables:
- `roles` 1─* `users`
- `disaster_incidents` 1─* `affected_locations` & `supply_requests`
- `warehouses` 1─* `inventory_items` 1─* `inventory_transactions`
- `supply_requests` 1─* `supply_allocations` & `delivery_orders`
- `drivers` 1─* `vehicles` 1─* `delivery_orders` 1─* `delivery_tracking`
- `workflow_runs` 1─* `agent_executions` 1─* `agent_decisions`
- Supporting operational tables: `road_conditions`, `notifications`, `simulation_events`, `model_configurations`, `partners`.

---

## Local Installation & Execution

### Prerequisites
- Python **3.11+** (verified on Python 3.14)
- Node.js **20+** and npm
- Optional: [Ollama](https://ollama.com/) (`ollama pull qwen2.5:7b`)

### 1. Environment Configuration
Copy `.env.example` to `.env` if you want to customize settings. **No paid API keys are required.**

### 2. Backend Setup & Run
```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. Frontend Setup & Run
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173/`. You can also launch both terminals on Windows via `.\start_dev.ps1`.

### 4. Render Deployment
- **Option A (Docker — Single URL):** Create a **Docker** Web Service from repo root (uses `Dockerfile`, builds `frontend/dist` and starts `uvicorn app.main:app` serving both `/` UI and `/api/*`).
- **Option B (Python Backend + GitHub Pages/Static Frontend):** Set **Root Directory** to `backend`, **Build Command** to `pip install -r requirements.txt`, and **Start Command** to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; publish the UI via [`.github/workflows/deploy-pages.yml`](./.github/workflows/deploy-pages.yml) or a Render Static Site (`VITE_API_BASE_URL` = backend URL). No paid API keys are required (`DEMO_MODE=true`).

---

## Running Automated Tests

### Backend Unit & End-to-End Tests (`pytest`)
```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests -v
```

### Frontend Unit & Workflow Tests (`vitest`)
```powershell
cd frontend
npm test
```

### Production Bundle Check
```powershell
cd frontend
npm run build
```

---

## End-to-End Demo Scenario (Disaster Simulation Lab)

1. Open **Disaster Simulation Lab** and click **1. Simulate Flood (3 Villages)**.
2. Observe all 8 LangGraph agents execute and stage 3 relief orders in **Awaiting Approval**.
3. Click **Approve & Dispatch Orders** (Human Approval Gate) → Dispatch Agent creates active delivery orders and deducts stock transactionally.
4. Click **5. Block a Road** → Monitoring & Route Agents detect the blocked NH-16 corridor, calculate a detour around it, and update the Leaflet map.
5. Click **10. Complete Delivery Tracking** → Active orders advance to `100%` (`Delivered`) and assigned vehicles return to `Available`.
6. Click **11. Reset Simulation** (or **Reset Demo** in the header) to restore the clean baseline.

---

## Truthfulness & Known Limitations

- **Simulated vs. Live Data:** Road closures, vehicle GPS coordinates, and Disaster Simulation Lab events are explicitly labelled simulated datasets. Weather uses live Open-Meteo when reachable and falls back to clearly-labelled simulated weather offline. Standard OSRM/OSM routing does not prove real-world road safety during disasters.
- **AI Execution Mode:** If Ollama is not running or a model tag is not downloaded, all agents run transparently in `deterministic_fallback` mode and display that badge in the UI.
- **LP Solver on Python 3.14:** `ortools` lacks a Python 3.14 `protobuf` wheel and PuLP 4.3.1 ships without a bundled CBC binary, so warehouse allocations use the built-in deterministic distance-ordered exact allocator unless OR-Tools/solver binaries are installed.
- **Portable Architecture:** Configured purely via environment variables (SQLite by default, PostgreSQL-compatible via `DATABASE_URL`) with no cloud deployment coupling.

## Documentation Index

- [API_DOCUMENTATION.md](./API_DOCUMENTATION.md)
- [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md)
- [AI_AGENT_WORKFLOW.md](./AI_AGENT_WORKFLOW.md)
- [PROJECT_ARCHITECTURE.md](./PROJECT_ARCHITECTURE.md)
- [SETUP_GUIDE.md](./SETUP_GUIDE.md)
- [.env.example](./.env.example)
