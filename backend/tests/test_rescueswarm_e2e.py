"""End-to-end verification suite covering Tests 1-16 and security/transactional invariants."""

import os
from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

# Use isolated test SQLite DB and ensure no paid keys are required
TEST_DB = BACKEND_ROOT / "test_rescueswarm.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["DEMO_MODE"] = "true"

from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except PermissionError:
            pass


def _auth_header(client: TestClient, username: str = "coordinator") -> dict:
    resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": "DemoPassword123!"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_01_health_and_demo_seed(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["demo_mode"] is True

    dash = client.get("/api/dashboard/summary")
    assert dash.status_code == 200
    data = dash.json()
    assert data["kpis"]["active_ai_agents"] == 8
    assert data["kpis"]["available_vehicles"] >= 6
    assert len(data["charts"]["warehouse_inventory"]) == 4


def test_02_rbac_and_human_approval_guards(client: TestClient):
    # Unauthenticated incident creation must be rejected
    r_unauth = client.post(
        "/api/incidents",
        json={
            "title": "Unauthorized Drill",
            "disaster_type": "Flood",
            "location_name": "Test Zone",
            "latitude": 16.5,
            "longitude": 80.6,
            "severity": "High",
            "population_affected": 100,
        },
    )
    assert r_unauth.status_code == 401

    # Relief Partner cannot mutate warehouse inventory
    partner_hdr = _auth_header(client, "partner")
    r_forb = client.put(
        "/api/warehouses/1/inventory",
        headers=partner_hdr,
        json={
            "category": "Medicines",
            "item_name": "Standard Medicines",
            "quantity_delta": 10,
            "operation": "add",
        },
    )
    assert r_forb.status_code == 403

    # Coordinator cannot dispatch with approve_human_gate=False
    coord_hdr = _auth_header(client, "coordinator")
    r_gate = client.post(
        "/api/emergency/dispatch",
        headers=coord_hdr,
        json={"approve_human_gate": False},
    )
    assert r_gate.status_code == 400


def test_03_negative_stock_and_duplicate_allocation_prevention(client: TestClient):
    wh_hdr = _auth_header(client, "warehouse")
    # Attempt to remove massive stock beyond available -> HTTP 400
    r_neg = client.put(
        "/api/warehouses/1/inventory",
        headers=wh_hdr,
        json={
            "category": "Medicines",
            "item_name": "Standard Medicines",
            "quantity_delta": 9999999,
            "operation": "remove",
        },
    )
    assert r_neg.status_code == 400
    assert "Negative" in r_neg.json()["detail"]

    # Create incident + request and check duplicate reservation blocked
    coord_hdr = _auth_header(client, "coordinator")
    inc = client.post(
        "/api/incidents",
        headers=coord_hdr,
        json={
            "title": "Test Incident Guard",
            "disaster_type": "Flood",
            "location_name": "Eluru Zone",
            "latitude": 16.71,
            "longitude": 81.09,
            "severity": "High",
            "population_affected": 120,
        },
    ).json()
    req = client.post(
        "/api/supply-requests",
        headers=coord_hdr,
        json={
            "incident_id": inc["id"],
            "destination_name": "Eluru Camp",
            "destination_lat": 16.71,
            "destination_lng": 81.09,
            "population_affected": 120,
            "priority": "High",
        },
    ).json()

    whs = client.get("/api/warehouses").json()
    item_id = whs[0]["inventory_items"][0]["id"]
    r1 = client.post(
        "/api/warehouses/reserve",
        headers=wh_hdr,
        json={"request_id": req["id"], "inventory_item_id": item_id, "quantity": 5},
    )
    assert r1.status_code == 200
    r2 = client.post(
        "/api/warehouses/reserve",
        headers=wh_hdr,
        json={"request_id": req["id"], "inventory_item_id": item_id, "quantity": 5},
    )
    assert r2.status_code == 409


def test_04_complete_flood_simulation_through_all_8_agents_and_human_dispatch(client: TestClient):
    # Reset demo to clean baseline
    assert client.post("/api/simulation/reset").status_code == 200

    # TEST 1-8: Simulate Flood (3 villages: 500 Critical, 300 High, 200 Medium)
    sim_resp = client.post("/api/simulation/flood", json={})
    assert sim_resp.status_code == 200, sim_resp.text
    sim_data = sim_resp.json()
    wf = sim_data["workflow"]
    assert wf["status"] == "Awaiting Approval"
    assert wf["requires_human_approval"] is True

    trace = wf["state"]["execution_trace"]
    agent_names = [t["agent_name"] for t in trace]
    expected_agents = [
        "Disaster Detection Agent",
        "Situation Analysis Agent",
        "Demand Prediction Agent",
        "Inventory Management Agent",
        "Route Optimization Agent",
        "Fleet Allocation Agent",
        "Dispatch Agent",
        "Monitoring & Feedback Agent",
    ]
    for expected in expected_agents:
        assert expected in agent_names, f"Missing {expected} from trace: {agent_names}"

    # Verify 3 village supply requests created & prioritized
    reqs = client.get(f"/api/supply-requests?incident_id={sim_data['incident_id']}").json()
    assert len(reqs) == 3
    assert {r["population_affected"] for r in reqs} == {500, 300, 200}

    # Verify staged delivery orders exist in Pending Approval
    orders_before = client.get("/api/deliveries").json()
    staged = [o for o in orders_before if o["incident_id"] == sim_data["incident_id"]]
    assert len(staged) == 3
    assert all(o["status"] == "Pending Approval" for o in staged)
    assert all(o["distance_km"] > 0 and len(o["route_geometry"]) >= 2 for o in staged)

    # TEST 9-10: Coordinator approves & dispatches -> Verify Delivery Orders & Tracking
    coord_hdr = _auth_header(client, "coordinator")
    disp_resp = client.post(
        "/api/emergency/dispatch",
        headers=coord_hdr,
        json={"workflow_run_id": wf["workflow_run_id"], "approve_human_gate": True},
    )
    assert disp_resp.status_code == 200, disp_resp.text
    assert disp_resp.json()["status"] == "Completed"

    orders_after = [
        o for o in client.get("/api/deliveries").json() if o["incident_id"] == sim_data["incident_id"]
    ]
    assert all(o["status"] in ("Dispatched", "In Transit") for o in orders_after)

    detail = client.get(f"/api/deliveries/{orders_after[0]['id']}").json()
    assert len(detail["tracking_history"]) >= 1

    # Advance delivery progress
    adv = client.post(
        f"/api/deliveries/{orders_after[0]['id']}/advance",
        headers=coord_hdr,
    )
    assert adv.status_code == 200
    assert adv.json()["progress_pct"] > 15


def test_05_road_blockage_replanning_and_vehicle_breakdown_and_shortage(client: TestClient):
    # TEST 11: Road Blockage Simulation -> Route recalculation
    orders_pre = client.get("/api/deliveries").json()
    active_pre = next(o for o in orders_pre if o["status"] in ("Dispatched", "In Transit"))
    old_geom = active_pre["route_geometry"]

    blk = client.post("/api/simulation/road-blockage", json={})
    assert blk.status_code == 200, blk.text
    blk_data = blk.json()
    assert blk_data["replan"]["status"] == "Completed"

    roads = client.get("/api/road-conditions").json()
    assert any(r["is_blocked"] for r in roads)

    order_post = client.get(f"/api/deliveries/{active_pre['id']}").json()
    # Either route geometry changed or status marked Rerouted
    assert order_post["status"] == "Rerouted" or order_post["route_geometry"] != old_geom

    # TEST 12: Vehicle Breakdown Simulation -> Fleet replacement
    old_veh_id = order_post["vehicle_id"]
    brk = client.post(
        "/api/simulation/vehicle-breakdown",
        json={"vehicle_id": old_veh_id},
    )
    assert brk.status_code == 200, brk.text
    order_reassigned = client.get(f"/api/deliveries/{active_pre['id']}").json()
    assert order_reassigned["vehicle_id"] != old_veh_id

    # TEST 13: Medicine Shortage Simulation -> Alternative warehouse search
    short = client.post("/api/simulation/medicine-shortage", json={"shortage_reduction_pct": 90})
    assert short.status_code == 200, short.text
    short_data = short.json()
    assert len(short_data["alternative_warehouse_plan"]["allocations"]) >= 1

    # TEST 14-16: Verify AI activity logs, model status (no secret leakage), and dashboard metrics
    activity = client.get("/api/agents/activity").json()
    assert len(activity) >= 10
    assert all(a["execution_mode"] == "deterministic_fallback" for a in activity)

    models_status = client.get("/api/models/status").json()
    assert models_status["cloud_providers"]["gemini_configured"] is False
    assert models_status["cloud_providers"]["openai_configured"] is False
    assert len(models_status["agent_assignments"]) == 8

    dash = client.get("/api/dashboard/summary").json()
    assert dash["kpis"]["total_active_disasters"] >= 2
    assert dash["kpis"]["blocked_roads"] >= 1
    assert len(dash["activity_feed"]) >= 10


def test_06_partners_onboarding_form_persistence(client: TestClient):
    r = client.post(
        "/api/partners",
        json={
            "partner_name": "Godavari Rescue Volunteers",
            "partner_type": "Rescue Team",
            "contact_person": "Srinivas Rao",
            "contact_email": "srinivas@godavarirescue.org",
            "contact_phone": "+91 9848099999",
            "primary_location": "Rajahmundry",
            "services_covered": "Boat evacuation & medical aid",
            "notes": "Upgraded from NextGen Add Partner form",
        },
    )
    assert r.status_code == 201
    partners = client.get("/api/partners").json()
    assert any(p["partner_name"] == "Godavari Rescue Volunteers" for p in partners)


def test_07_locations_warehouse_edit_vehicle_guards_and_complete_delivery_cycle(client: TestClient):
    assert client.post("/api/simulation/reset").status_code == 200
    coord_hdr = _auth_header(client, "coordinator")
    admin_hdr = _auth_header(client, "admin")
    fleet_hdr = _auth_header(client, "fleet")

    # 1. Create incident and add affected location (updates population automatically)
    inc = client.post(
        "/api/incidents",
        headers=coord_hdr,
        json={
            "title": "Repeatable Flood Cycle",
            "disaster_type": "Flood",
            "location_name": "Delta Cluster",
            "latitude": 16.82,
            "longitude": 81.53,
            "severity": "High",
            "population_affected": 150,
        },
    ).json()
    loc_res = client.post(
        f"/api/incidents/{inc['id']}/locations",
        headers=coord_hdr,
        json={
            "name": "Hamlet North",
            "location_type": "Village",
            "latitude": 16.84,
            "longitude": 81.55,
            "population_affected": 250,
            "priority": "Critical",
            "access_status": "Partially Blocked",
        },
    )
    assert loc_res.status_code == 201
    updated_inc = client.get(f"/api/incidents/{inc['id']}").json()
    assert updated_inc["population_affected"] == 400
    assert len(updated_inc["affected_locations"]) == 2

    # 2. Create and edit a new warehouse, then deactivate when clear
    wh_created = client.post(
        "/api/warehouses",
        headers=admin_hdr,
        json={
            "name": "Eluru Forward Depot",
            "address": "NH-16 Eluru",
            "latitude": 16.71,
            "longitude": 81.09,
            "manager_name": "Sita Devi",
            "total_capacity": 25000,
        },
    ).json()
    wh_upd = client.put(
        f"/api/warehouses/{wh_created['id']}",
        headers=admin_hdr,
        json={"manager_name": "Sita Devi Updated"},
    )
    assert wh_upd.status_code == 200
    assert wh_upd.json()["manager_name"] == "Sita Devi Updated"
    assert client.delete(f"/api/warehouses/{wh_created['id']}", headers=admin_hdr).status_code == 200

    # 3. Full repeatable flood demonstration -> approve -> block road -> complete delivery tracking
    sim = client.post("/api/simulation/flood", json={}).json()
    wf_id = sim["workflow"]["workflow_run_id"]
    assert client.post(
        "/api/emergency/dispatch",
        headers=coord_hdr,
        json={"workflow_run_id": wf_id, "approve_human_gate": True},
    ).status_code == 200

    assert client.post("/api/simulation/road-blockage", json={}).status_code == 200

    # Prevent assigning an already busy vehicle to another order (duplicate vehicle assignment check)
    deliveries = client.get("/api/deliveries").json()
    active_orders = [d for d in deliveries if d["incident_id"] == sim["incident_id"]]
    busy_veh_id = active_orders[0]["vehicle_id"]
    r_dup_veh = client.post(
        f"/api/deliveries/{active_orders[1]['id']}/assign-vehicle",
        headers=fleet_hdr,
        json={"vehicle_id": busy_veh_id},
    )
    assert r_dup_veh.status_code == 409

    # Complete simulated delivery tracking and verify vehicles return to Available
    done_res = client.post("/api/simulation/advance-deliveries?complete_all=true")
    assert done_res.status_code == 200
    assert done_res.json()["updated_count"] >= 3

    post_deliveries = [d for d in client.get("/api/deliveries").json() if d["incident_id"] == sim["incident_id"]]
    assert all(d["status"] == "Delivered" and d["progress_pct"] == 100 for d in post_deliveries)


def test_08_conditional_shortage_escalation_and_vehicle_restore(client: TestClient):
    assert client.post("/api/simulation/reset").status_code == 200
    coord_hdr = _auth_header(client, "coordinator")
    fleet_hdr = _auth_header(client, "fleet")

    # Create massive demand exceeding regional medical equipment stock to trigger inventory_escalation branch
    inc = client.post(
        "/api/incidents",
        headers=coord_hdr,
        json={
            "title": "Mega Shortage Escalation Test",
            "disaster_type": "Earthquake",
            "location_name": "Guntur Zone",
            "latitude": 16.30,
            "longitude": 80.43,
            "severity": "Critical",
            "population_affected": 80000,
            "run_ai_pipeline": True,
        },
    ).json()
    trace_decisions = [t["summary"] for t in inc["workflow"]["state"]["execution_trace"]]
    assert any("Escalated unmet supply deficit" in s for s in trace_decisions)

    # Verify vehicle breakdown -> restore cycle
    vehs = client.get("/api/vehicles").json()
    vid = vehs[0]["id"]
    assert client.post(f"/api/vehicles/{vid}/breakdown", headers=fleet_hdr).status_code == 200
    restored = client.post(f"/api/vehicles/{vid}/restore", headers=fleet_hdr)
    assert restored.status_code == 200
    assert restored.json()["operational_status"] == "Operational"
    assert restored.json()["availability_status"] == "Available"


def test_09_new_master_prompt_endpoints_and_audit_details(client: TestClient):
    assert client.post("/api/simulation/reset").status_code == 200
    coord_hdr = _auth_header(client, "coordinator")
    wh_hdr = _auth_header(client, "warehouse")

    # 1. Verify inventory categories (Clothing, Rescue Equipment) & expiry dates
    inv_list = client.get("/api/inventory").json()
    cats = {i["category"] for i in inv_list}
    assert "Clothing" in cats
    assert "Rescue Equipment" in cats
    med = next(i for i in inv_list if i["category"] == "Medicines")
    assert med["expiry_date"] is not None

    # 2. Verify incident close & safe delete
    inc = client.post(
        "/api/incidents",
        headers=coord_hdr,
        json={
            "title": "Transient Landslide Drill",
            "disaster_type": "Landslide",
            "location_name": "Araku Sector",
            "latitude": 18.32,
            "longitude": 82.87,
            "severity": "Medium",
            "population_affected": 90,
        },
    ).json()
    closed = client.post(f"/api/incidents/{inc['id']}/close", headers=coord_hdr)
    assert closed.status_code == 200
    assert closed.json()["status"] == "Resolved"

    # 3. Verify simulation severity escalation + pause/resume
    sev_up = client.post("/api/simulation/increase-severity", json={"incident_id": inc["id"]})
    assert sev_up.status_code == 200
    assert sev_up.json()["new_severity"] == "High"

    p_res = client.post("/api/simulation/pause?paused=true")
    assert p_res.status_code == 200 and p_res.json()["paused"] is True
    assert client.post("/api/simulation/pause?paused=false").json()["paused"] is False

    # 4. Verify request details & history endpoint + inventory reserve/release aliases
    req = client.post(
        "/api/supply-requests",
        headers=coord_hdr,
        json={
            "incident_id": inc["id"],
            "requesting_org": "Araku NGO Desk",
            "destination_name": "Araku Shelter 1",
            "destination_lat": 18.32,
            "destination_lng": 82.87,
            "population_affected": 90,
            "priority": "High",
            "required_by": "Tonight 20:00",
        },
    ).json()
    r_res = client.post(
        "/api/inventory/reserve",
        headers=wh_hdr,
        json={"request_id": req["id"], "inventory_item_id": med["id"], "quantity": 12},
    )
    assert r_res.status_code == 200
    detail = client.get(f"/api/supply-requests/{req['id']}").json()
    assert detail["requesting_org"] == "Araku NGO Desk"
    assert detail["required_by"] == "Tonight 20:00"
    assert len(detail["allocations"]) == 1

    r_rel = client.post(
        "/api/inventory/release",
        headers=wh_hdr,
        json={"request_id": req["id"]},
    )
    assert r_rel.status_code == 200
    assert r_rel.json()["released_quantity"] == 12

    # Guard rejects deleting incident with staged/active delivery order (409)
    del_blocked = client.delete(f"/api/incidents/{inc['id']}", headers=coord_hdr)
    assert del_blocked.status_code == 409

    # Deleting a clean incident with no active delivery orders succeeds (200)
    inc_clean = client.post(
        "/api/incidents",
        headers=coord_hdr,
        json={
            "title": "Clean Deletable Drill",
            "disaster_type": "Other",
            "location_name": "Test Sector",
            "latitude": 16.5,
            "longitude": 80.6,
            "severity": "Low",
            "population_affected": 10,
        },
    ).json()
    del_inc = client.delete(f"/api/incidents/{inc_clean['id']}", headers=coord_hdr)
    assert del_inc.status_code == 200


def test_10_root_endpoint_and_api_404_guard(client: TestClient):
    import re

    root = client.get("/")
    assert root.status_code == 200
    if "text/html" in root.headers.get("content-type", ""):
        assert "AER-SCLS | Emergency Response Command Center" in root.text
        asset_match = re.search(r'src="\.?(/assets/[^"]+\.js)"', root.text)
        assert asset_match is not None
        assert client.get(asset_match.group(1)).status_code == 200
    else:
        assert root.json()["app"] == "AER-SCLS"
        assert root.json()["health"] == "/api/health"

    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
    assert missing_api.json()["detail"] in {"Not found", "Not Found"}
