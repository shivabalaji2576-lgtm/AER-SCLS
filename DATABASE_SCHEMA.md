# NextGen RescueSwarm AI — Database Schema

Implemented via SQLAlchemy 2.x ORM in `backend/app/models.py`. Runs on SQLite (WAL mode + `PRAGMA foreign_keys=ON`) by default and supports PostgreSQL / Supabase via `DATABASE_URL`.

## Core Tables (21 Entities)

| # | Table | Purpose & Key Constraints |
|---|---|---|
| 1 | `roles` | RBAC roles (`ADMIN`, `EMERGENCY_COORDINATOR`, `WAREHOUSE_MANAGER`, `FLEET_MANAGER`, `RELIEF_PARTNER`) |
| 2 | `users` | Authenticated operators with PBKDF2-SHA256 password hashes & FK to `roles.id` |
| 3 | `disaster_incidents` | Incidents with coordinates, severity check (`Critical/High/Medium/Low`), status check, weather & AI JSON |
| 4 | `affected_locations` | Villages/wards per incident (`ON DELETE CASCADE`), population non-negative check |
| 5 | `warehouses` | Relief depots with geo-coordinates, manager, positive capacity constraint |
| 6 | `inventory_items` | Stock per warehouse/category (`UniqueConstraint(warehouse_id, category, item_name)`, `current_stock >= 0`, `reserved_stock >= 0`, `reserved_stock <= current_stock`, `expiry_date`) |
| 7 | `inventory_transactions` | Immutable audit ledger (`RESTOCK`, `RESERVE`, `RELEASE`, `DISPATCH`, `ADJUST`, `SIMULATE_SHORTAGE`) |
| 8 | `drivers` | Driver directory with unique license numbers |
| 9 | `vehicles` | Fleet units (`Heavy Truck`, `Mini Truck`, `Van`, `Ambulance`, `Rescue Vehicle`), positive capacity, `fuel_pct`, & status check |
| 10 | `supply_requests` | Relief requests (`requesting_org`, `required_by`, AI recommended priority, human approval flag, status validation including `Delayed`) |
| 11 | `supply_allocations` | Stock reservations (`UniqueConstraint(request_id, inventory_item_id)` prevents duplicate allocation) |
| 12 | `delivery_orders` | Dispatched or staged orders with route geometry JSON, alternatives, distance/ETA, safety note |
| 13 | `delivery_tracking` | GPS progress checkpoints (`is_simulated` flag) |
| 14 | `road_conditions` | Regional corridor segments (`is_blocked`, `condition`, `is_simulated`, `verified_source`) |
| 15 | `workflow_runs` | LangGraph orchestrator execution records, state snapshot, and approval status |
| 16 | `agent_executions` | Per-agent invocation logs, execution mode, model used, and latency (`ms`) |
| 17 | `agent_decisions` | Structured decision reasoning, confidence, and approval requirement flags |
| 18 | `notifications` | In-app notification center entries with read status & category |
| 19 | `simulation_events` | Simulation Lab audit log linked to `workflow_runs.id` |
| 20 | `model_configurations` | Active provider/model/endpoint per agent + execution metrics & license notes |
| 21 | `partners` | Relief & logistics partners submitted via the upgraded NextGen Partner portal |
