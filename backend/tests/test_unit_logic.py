"""Unit tests for deterministic routing, demand rules, warehouse allocation, and vehicle capacity constraints."""

import os
from pathlib import Path
import sys
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.database import Base  # noqa: E402
from app.models import RoadCondition, Vehicle  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402
from app.services.optimization_service import (  # noqa: E402
    calculate_cargo_weight_kg,
    compute_supply_demand,
    optimize_warehouse_allocations,
    select_optimal_vehicle,
)
from app.services.routing_service import REGIONAL_NODES, calculate_safe_route, haversine_km  # noqa: E402


def _make_memory_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    seed_demo_data(db, force_reset=False)
    return db, engine


def test_deterministic_demand_and_cargo_weight():
    d_crit = compute_supply_demand(500, "Critical", "Flood")
    d_med = compute_supply_demand(200, "Medium", "Flood")
    assert d_crit["Drinking Water"] > d_med["Drinking Water"]
    assert d_crit["Food Packets"] > d_med["Food Packets"]
    assert d_crit["Medicines"] > 0
    weight = calculate_cargo_weight_kg(d_crit)
    assert weight > 5000.0


def test_dijkstra_route_detours_around_blocked_corridor():
    db, engine = _make_memory_session()
    try:
        vja = REGIONAL_NODES["WH_VIJAYAWADA"]
        vla = REGIONAL_NODES["VILLAGE_A"]
        clear_route = calculate_safe_route(
            db,
            origin_lat=vja[0],
            origin_lng=vja[1],
            dest_lat=vla[0],
            dest_lng=vla[1],
            allow_osrm_when_clear=False,
        )
        assert clear_route["distance_km"] > 0
        assert clear_route["blocked_segments_count"] == 0

        # Block primary Eluru -> Village A and Eluru -> Rajahmundry links
        for code in ("SEG-ELR-VLA", "SEG-ELR-RJY"):
            seg = db.query(RoadCondition).filter(RoadCondition.segment_code == code).first()
            seg.is_blocked = True
            seg.condition = "Blocked"
        db.commit()

        detour_route = calculate_safe_route(
            db,
            origin_lat=vja[0],
            origin_lng=vja[1],
            dest_lat=vla[0],
            dest_lng=vla[1],
            allow_osrm_when_clear=False,
        )
        assert detour_route["blocked_segments_count"] == 2
        assert detour_route["route_geometry"] != clear_route["route_geometry"]
        assert detour_route["distance_km"] > clear_route["distance_km"]
    finally:
        db.close()
        engine.dispose()


def test_vehicle_capacity_strictly_enforced():
    db, engine = _make_memory_session()
    try:
        vja = REGIONAL_NODES["WH_VIJAYAWADA"]
        # Cargo heavier than largest truck (15,000 kg) must NOT assign an undersized vehicle
        res = select_optimal_vehicle(db, vja[0], vja[1], required_cargo_kg=99000.0)
        assert res["assigned"] is False
        assert res["capacity_sufficient"] is False

        # Valid weight selects an available vehicle with sufficient capacity
        ok = select_optimal_vehicle(db, vja[0], vja[1], required_cargo_kg=2500.0)
        assert ok["assigned"] is True
        assert ok["vehicle"]["load_capacity_kg"] >= 2500
    finally:
        db.close()
        engine.dispose()


def test_multi_warehouse_allocation_and_shortage_detection():
    db, engine = _make_memory_session()
    try:
        vla = REGIONAL_NODES["VILLAGE_A"]
        # Request exceeds total regional Medicines stock (~5850 total) to test shortage flag
        plan = optimize_warehouse_allocations(db, {"Medicines": 10000}, vla[0], vla[1])
        assert plan["has_shortages"] is True
        assert plan["shortages"]["Medicines"] > 0
        assert plan["alternative_warehouses_used"] is True
    finally:
        db.close()
        engine.dispose()


def test_haversine_sanity():
    d = haversine_km(16.5062, 80.6480, 17.3850, 78.4867)
    assert 240 < d < 270
