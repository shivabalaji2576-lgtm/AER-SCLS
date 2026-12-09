# AER-SCLS — Setup & Testing Guide

## 1. Prerequisites
- **Python 3.11+** (verified on Python 3.14)
- **Node.js 20+** and **npm**
- **Optional:** [Ollama](https://ollama.com/) for local open-weight models (`qwen2.5:7b`, `qwen2.5vl:3b`)
- **Optional:** PostgreSQL / Supabase connection URI (SQLite is preconfigured out of the box)

## 2. Environment Setup

Copy `.env.example` to `.env` in the repository root if you wish to customize settings. **No paid API keys are required.**

## 3. Backend Installation & Startup

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\uvicorn app.main:app --reload --port 8000
```

On startup, FastAPI automatically creates the database schema (`rescueswarm.db`) and seeds the `DEMO MODE` dataset (4 warehouses, 8 vehicles, 20 regional road segments, RBAC roles/users, relief partners, and a baseline cyclone drill).

## 4. Frontend Installation & Startup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite automatically proxies `/api`, `/uploads`, and `/ws` to `http://127.0.0.1:8000`.

## 5. Optional Local AI Setup (Ollama)

On a 16 GB RAM machine:
```powershell
ollama pull qwen2.5:7b
# Optional vision model for uploaded disaster photos:
ollama pull qwen2.5vl:3b
```
Verify installed models in **AI Model Control Center** inside the dashboard (`Test Connection` -> `Save Model`). If Ollama is not running or a model tag is not pulled, all 8 agents automatically fall back to deterministic rule-based execution and clearly label `Deterministic Fallback` in the activity feed.

## 6. Demo Credentials & Role Switcher

In `DEMO MODE`, you can switch roles instantly from the top navigation bar or log in via **Login**:
- `admin` / `DemoPassword123!` (`ADMIN`)
- `coordinator` / `DemoPassword123!` (`EMERGENCY_COORDINATOR`)
- `warehouse` / `DemoPassword123!` (`WAREHOUSE_MANAGER`)
- `fleet` / `DemoPassword123!` (`FLEET_MANAGER`)
- `partner` / `DemoPassword123!` (`RELIEF_PARTNER`)

*(For production, set `DEMO_MODE=false` and provide a unique `JWT_SECRET_KEY` of at least 32 characters in `.env`. The backend refuses to start with the demo signing key or a short key in production mode.)*

## 7. Running Automated Tests

```powershell
backend\venv\Scripts\python.exe -m pytest backend\tests\test_rescueswarm_e2e.py -v
```

## 8. Hackathon Demo Script

1. Open **Disaster Simulation Lab** and click **1. Simulate Flood (3 Villages)**.
2. Observe all 8 LangGraph agents execute in the trace and inspect the **Awaiting Approval** stage.
3. Click **Approve & Dispatch Orders** (human-in-the-loop gate) -> Dispatch Agent generates 3 delivery orders and Monitoring Agent begins tracking.
4. Click **5. Block a Road** -> Route Optimization Agent detects the blocked NH-16 corridor, calculates an alternative detour, and updates the interactive Leaflet map.
5. Click **6. Vehicle Breakdown** or **7. Medicine Shortage** to watch real-time fleet replacement and alternative warehouse lookup.
6. Click **Reset Demo** in the top bar anytime to restore the clean baseline.
