# NextGen RescueSwarm AI — API Documentation

Base URL (local dev): `http://127.0.0.1:8000` (Interactive OpenAPI docs available at `/docs`).

## Authentication & RBAC
- `POST /api/auth/login` — Authenticate with username & password (`JWT Bearer`).
- `POST /api/auth/demo-login/{role_name}` — Issue demo JWT for role switching (active only when `DEMO_MODE=true`).
- `GET /api/auth/me` — Current user profile & role.
- `GET /api/auth/users`, `POST /api/auth/users` — Admin user management.

## Dashboard & Telemetry
- `GET /api/health` — Service health & demo mode status.
- `GET /api/dashboard/summary` — 11 KPIs, 7 chart series, pending approvals, and live AI activity feed.
- `WS /ws/live` — WebSocket endpoint for live dashboard updates.

## Disasters & Weather
- `GET /api/incidents` — Filter/search/paginate incidents (`disaster_type`, `severity`, `status`, `search`).
- `GET /api/incidents/{id}` — Detailed incident view (locations, weather, vehicles, orders, AI analysis).
- `POST /api/incidents` — Create incident (`EMERGENCY_COORDINATOR` / `ADMIN`), fetch weather, optionally trigger LangGraph swarm.
- `PUT /api/incidents/{id}` — Update severity/status/population.
- `POST /api/incidents/{id}/close` — Close incident (`status = "Resolved"`).
- `DELETE /api/incidents/{id}` — Delete incident when no active delivery orders exist.
- `POST /api/incidents/{id}/image` — Upload disaster photo (`PNG/JPG/WEBP`).
- `POST /api/incidents/{id}/refresh-weather` — Refresh weather snapshot (`Open-Meteo` or simulated fallback).
- `POST /api/incidents/{id}/locations`, `PUT /api/incidents/{id}/locations/{location_id}` — Add or update affected locations and recalculate incident population.

## Warehouses & Inventory
- `GET /api/warehouses` — List active warehouses with stock totals & low-stock indicators.
- `GET /api/warehouses/nearest?lat=&lng=&category=` — Distance-ranked suitable warehouses.
- `POST /api/warehouses`, `PUT /api/warehouses/{id}`, `DELETE /api/warehouses/{id}` — Warehouse CRUD.
- `PUT /api/warehouses/{id}/inventory` — Atomic `add` / `remove` / `set` stock mutation with negative-stock prevention.
- `GET /api/warehouses/{id}/history` — Stock transaction ledger.
- `POST /api/warehouses/reserve`, `POST /api/inventory/reserve` — Transactional reservation with duplicate-allocation protection.
- `POST /api/warehouses/release`, `POST /api/inventory/release` — Release reserved allocations back to available stock.
- `GET /api/inventory` — Aggregate inventory across warehouses (includes `expiry_date`, `updated_at`).

## Emergency Fleet & Deliveries
- `GET /api/vehicles`, `GET /api/vehicles/drivers` — Fleet & driver listings.
- `POST /api/vehicles`, `PUT /api/vehicles/{id}` — Register or update vehicle (`FLEET_MANAGER` / `ADMIN`).
- `POST /api/vehicles/{id}/breakdown` — Mark breakdown and trigger automatic replacement replanning.
- `POST /api/vehicles/{id}/restore` — Repair/restore a broken-down vehicle to Operational standby.
- `POST /api/vehicles/tick-movement` — Advance simulated vehicle GPS coordinates along active routes.
- `GET /api/deliveries`, `GET /api/deliveries/{id}` — Relief orders + tracking history.
- `POST /api/deliveries/{id}/advance` — Step or complete delivery.
- `POST /api/deliveries/{id}/assign-vehicle` — Manually assign/reassign an operational vehicle with capacity & duplicate checks.

## Supply Requests & Routing
- `GET /api/supply-requests`, `GET /api/supply-requests/{id}`, `POST /api/supply-requests`, `PUT /api/supply-requests/{id}` — Request lifecycle & full history detail view.
- `POST /api/supply-requests/{id}/approve` — Human authorization & dispatch trigger.
- `POST /api/supply-requests/{id}/cancel` — Cancel & release reserved inventory.
- `POST /api/routes/calculate` — Compute primary & alternative routes via Dijkstra/OSRM.
- `GET /api/road-conditions`, `POST /api/road-conditions/toggle` — Inspect & toggle blocked corridors.

## Multi-Agent AI Orchestrator & Model Control Center
- `POST /api/emergency/analyze` — Run full 8-agent LangGraph workflow (stages at human approval gate).
- `POST /api/emergency/dispatch` — Execute human-approved Dispatch -> Monitoring leg.
- `POST /api/emergency/replan` — Recompute routes & fleet assignments on disruption.
- `GET /api/emergency/workflows` — Workflow run audit log.
- `GET /api/agents/status`, `GET /api/agents/activity` — Agent health & structured decision logs.
- `GET /api/models/status`, `POST /api/models/select`, `POST /api/models/test` — AI Model Control Center.

## Disaster Simulation Lab
- `POST /api/simulation/flood` — 3-village flood scenario (500 Critical, 300 High, 200 Medium) + full swarm.
- `POST /api/simulation/cyclone`, `/earthquake`, `/landslide` — Multi-hazard drills.
- `POST /api/simulation/road-blockage` — Blocks primary corridor & triggers Route/Fleet replanning.
- `POST /api/simulation/vehicle-breakdown` — Triggers Fleet replacement.
- `POST /api/simulation/medicine-shortage` — Reduces stock & searches alternative warehouses.
- `POST /api/simulation/increase-population`, `/increase-severity`, `/new-request`, `/advance-deliveries`, `/pause`, `/reset` — Escalation, pause/resume, simulated delivery completion, & Demo Reset.

## Notifications & Partners
- `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all`
- `GET /api/partners`, `POST /api/partners`
