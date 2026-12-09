# AER-SCLS — NextGen RescueSwarm AI

**AER-SCLS** is an AI-powered emergency response platform that uses specialised agents to monitor disasters, predict relief needs, manage supplies, allocate vehicles and optimise delivery routes. It coordinates emergency logistics, adapts to disruptions and helps deliver essential resources to affected communities efficiently.

**Autonomous Emergency Response & Supply Chain Logistics Swarm** — transformed from **NextGen Delivery Hub** (`https://nextgendelivery.niat.tech/`).

NextGen RescueSwarm AI upgrades the original NextGen Delivery Hub network portal (dark-navy + amber/orange visual identity, partner onboarding, ideology, founders, and control center branding) into a full-stack, multi-agent disaster response and relief supply chain platform.

## Key Capabilities

- **Emergency Command Center:** 11 live KPI cards backed by SQLAlchemy/SQLite (PostgreSQL-ready), 7 analytical Recharts visualizations, human-in-the-loop dispatch approval queue, and real-time AI swarm activity feed.
- **8 Specialized AI Agents + Central LangGraph Orchestrator:**
  1. Disaster Detection Agent (weather + imagery + severity classification)
  2. Situation Analysis Agent (urgency scoring + affected zone priority ranking)
  3. Demand Prediction Agent (deterministic configurable 3-day relief baseline)
  4. Inventory Management Agent (multi-warehouse allocation + transactional reservations)
  5. Route Optimization Agent (OSRM + local Dijkstra detour graph avoiding blocked roads)
  6. Fleet Allocation Agent (strict capacity & availability validation)
  7. Dispatch Agent (human-authorized order generation & atomic stock deduction)
  8. Monitoring & Feedback Agent (live telemetry, breakdown replacement, blockage replanning)
- **Open-Weight Local AI + Deterministic Fallback:** Works with local Ollama models (`qwen2.5:7b`, `qwen2.5vl:3b`), optional cloud providers (`GEMINI_API_KEY`, `OPENAI_API_KEY`), and always succeeds cleanly with built-in deterministic rules — **zero paid API credentials required**.
- **Disaster Simulation Lab:** One-click Flood (3 villages: 500 Critical, 300 High, 200 Medium), Cyclone, Earthquake, Landslide, Road Blockage, Vehicle Breakdown, Medicine Shortage, Population Escalation, New Emergency Request, Complete Delivery Tracking, and Reset Demo.
- **Interactive Leaflet + OpenStreetMap:** Live markers for incidents, affected villages, warehouses, emergency vehicles, blocked corridors, and clickable delivery routes with contingency alternatives.
- **Role-Based Access Control (RBAC):** `ADMIN`, `EMERGENCY_COORDINATOR`, `WAREHOUSE_MANAGER`, `FLEET_MANAGER`, and `RELIEF_PARTNER`.
- **Portable Architecture:** Environment-configured FastAPI + React + SQLAlchemy stack (SQLite default / PostgreSQL-ready) with no cloud-vendor lock-in.

## Quick Start

```powershell
# 1. Start Backend (from project root)
cd backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\uvicorn app.main:app --reload --port 8000

# 2. Start Frontend (in a second terminal)
cd frontend
npm install
npm run dev
```

Or run `.\start_dev.ps1` from the repository root on Windows.

## Automated Tests

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests -v
```

Open `http://localhost:5173`. See [SETUP_GUIDE.md](./SETUP_GUIDE.md) for Ollama, environment configuration, PostgreSQL switch, and testing instructions.

## Documentation Index

- [SETUP_GUIDE.md](./SETUP_GUIDE.md) — Installation, Ollama setup, Demo Mode, and testing
- [PROJECT_ARCHITECTURE.md](./PROJECT_ARCHITECTURE.md) — System architecture & upgrade mapping from NextGen Delivery Hub
- [AI_AGENT_WORKFLOW.md](./AI_AGENT_WORKFLOW.md) — 8-agent LangGraph state graph, fallback policy & model licensing notes
- [DATABASE_SCHEMA.md](./DATABASE_SCHEMA.md) — Relational schema, constraints, and transaction invariants
- [API_DOCUMENTATION.md](./API_DOCUMENTATION.md) — REST & WebSocket API reference
- [.env.example](./.env.example) — Safe configuration template (no secrets committed)
