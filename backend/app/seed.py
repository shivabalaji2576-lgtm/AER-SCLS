"""Database initialization, realistic demo dataset, and Reset Demo handler."""

from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth import (
    ROLE_ADMIN,
    ROLE_COORDINATOR,
    ROLE_FLEET,
    ROLE_PARTNER,
    ROLE_WAREHOUSE,
    hash_password,
)
from app.config import settings
from app.models import (
    AffectedLocation,
    AgentDecision,
    AgentExecution,
    DeliveryOrder,
    DeliveryTracking,
    DisasterIncident,
    Driver,
    InventoryItem,
    InventoryTransaction,
    ModelConfiguration,
    Notification,
    Partner,
    RoadCondition,
    Role,
    SimulationEvent,
    SupplyAllocation,
    SupplyRequest,
    User,
    Vehicle,
    Warehouse,
    WorkflowRun,
)
from app.services.agents.nodes import AGENT_SPECS
from app.services.ai_model_manager import MODEL_CATALOG_METADATA
from app.services.routing_service import REGIONAL_NODES, calculate_safe_route


ROAD_SEGMENTS_SEED = [
    ("SEG-VJA-ELR", "NH-16 Vijayawada–Eluru Express Corridor", "WH_VIJAYAWADA", "JCT_ELURU", "Clear"),
    ("SEG-ELR-RJY", "NH-16 Eluru–Rajahmundry Godavari Bridge", "JCT_ELURU", "JCT_RAJAHMUNDRY", "Clear"),
    ("SEG-ELR-VLA", "Kovvur Canal Link Road (Eluru–Village A)", "JCT_ELURU", "VILLAGE_A", "Clear"),
    ("SEG-RJY-VLA", "Rajahmundry–Godavari Village A Road", "JCT_RAJAHMUNDRY", "VILLAGE_A", "Clear"),
    ("SEG-VLA-VLB", "Delta Corridor Village A–Village B", "VILLAGE_A", "VILLAGE_B", "Clear"),
    ("SEG-VLB-VLC", "Delta Corridor Village B–Village C", "VILLAGE_B", "VILLAGE_C", "Clear"),
    ("SEG-VJA-GNT", "Vijayawada–Guntur Southern Bypass", "WH_VIJAYAWADA", "JCT_GUNTUR", "Clear"),
    ("SEG-GNT-NRS", "Guntur–Narsapur Coastal Detour Highway", "JCT_GUNTUR", "JCT_NARSAPUR", "Clear"),
    ("SEG-NRS-VLC", "Narsapur–Palakollu Village C Corridor", "JCT_NARSAPUR", "VILLAGE_C", "Clear"),
    ("SEG-VJA-KHM", "NH-65/365BG Vijayawada–Khammam Corridor", "WH_VIJAYAWADA", "JCT_KHAMMAM", "Clear"),
    ("SEG-HYD-KHM", "NH-65 Hyderabad–Khammam Relief Highway", "WH_HYDERABAD", "JCT_KHAMMAM", "Clear"),
    ("SEG-KHM-BHD", "Khammam–Bhadrachalam Upper Basin Road", "JCT_KHAMMAM", "JCT_BHADRACHALAM", "Clear"),
    ("SEG-BHD-RJY", "Bhadrachalam–Rajahmundry Ridge Highway", "JCT_BHADRACHALAM", "JCT_RAJAHMUNDRY", "Clear"),
    ("SEG-VZG-KAK", "NH-16 Visakhapatnam–Kakinada Coastal Artery", "WH_VIZAG", "JCT_KAKINADA", "Clear"),
    ("SEG-KAK-RJY", "Kakinada–Rajahmundry Canal Highway", "JCT_KAKINADA", "JCT_RAJAHMUNDRY", "Clear"),
    ("SEG-KAK-CYC", "Kakinada–Coastal Cyclone Zone Road", "JCT_KAKINADA", "ZONE_CYCLONE", "Clear"),
    ("SEG-VZG-LND", "Visakhapatnam–Eastern Ghats Hill Corridor", "WH_VIZAG", "ZONE_LANDSLIDE", "Clear"),
    ("SEG-TPT-NLR", "Tirupati–Nellore Relief Link", "WH_TIRUPATI", "JCT_NELLORE", "Clear"),
    ("SEG-NLR-ONG", "NH-16 Nellore–Ongole Highway", "JCT_NELLORE", "JCT_ONGOLE", "Clear"),
    ("SEG-ONG-GNT", "NH-16 Ongole–Guntur Highway", "JCT_ONGOLE", "JCT_GUNTUR", "Clear"),
]


WAREHOUSE_SEED = [
    (
        "WH-001",
        "Vijayawada Central Relief Hub",
        "Autonagar Industrial Logistics Park, Vijayawada, AP",
        16.5062,
        80.6480,
        "Ramesh Naidu",
        80000,
        {
            "Drinking Water": (18000, "liters", 3000),
            "Food Packets": (14000, "packs", 2500),
            "Medicines": (1200, "kits", 250),
            "First-Aid Kits": (800, "kits", 150),
            "Clothing": (2200, "sets", 350),
            "Blankets": (3500, "units", 500),
            "Rescue Equipment": (180, "sets", 30),
            "Emergency Kits": (1400, "kits", 250),
            "Hygiene Kits": (1600, "kits", 250),
            "Medical Equipment": (45, "units", 10),
        },
    ),
    (
        "WH-002",
        "Visakhapatnam Coastal Relief Depot",
        "Port Logistics Corridor, Visakhapatnam, AP",
        17.6868,
        83.2185,
        "Lakshmi Prasad",
        65000,
        {
            "Drinking Water": (15000, "liters", 2500),
            "Food Packets": (12000, "packs", 2000),
            "Medicines": (1500, "kits", 200),
            "First-Aid Kits": (900, "kits", 150),
            "Clothing": (1800, "sets", 300),
            "Blankets": (2800, "units", 400),
            "Rescue Equipment": (210, "sets", 30),
            "Emergency Kits": (1200, "kits", 200),
            "Hygiene Kits": (1300, "kits", 200),
            "Medical Equipment": (55, "units", 10),
        },
    ),
    (
        "WH-003",
        "Hyderabad Strategic Reserve Warehouse",
        "Shamshabad Emergency Logistics Complex, Hyderabad, TS",
        17.3850,
        78.4867,
        "Vikram Reddy",
        100000,
        {
            "Drinking Water": (24000, "liters", 4000),
            "Food Packets": (20000, "packs", 3500),
            "Medicines": (2400, "kits", 300),
            "First-Aid Kits": (1400, "kits", 200),
            "Clothing": (3200, "sets", 450),
            "Blankets": (5000, "units", 600),
            "Rescue Equipment": (300, "sets", 40),
            "Emergency Kits": (2200, "kits", 300),
            "Hygiene Kits": (2500, "kits", 300),
            "Medical Equipment": (80, "units", 15),
        },
    ),
    (
        "WH-004",
        "Tirupati South Disaster Hub",
        "Renigunta Logistics Zone, Tirupati, AP",
        13.6288,
        79.4192,
        "Ananya Rao",
        50000,
        {
            "Drinking Water": (10000, "liters", 1500),
            "Food Packets": (9000, "packs", 1500),
            "Medicines": (750, "kits", 150),
            "First-Aid Kits": (500, "kits", 100),
            "Clothing": (1200, "sets", 200),
            "Blankets": (2000, "units", 300),
            "Rescue Equipment": (120, "sets", 20),
            "Emergency Kits": (850, "kits", 150),
            "Hygiene Kits": (950, "kits", 150),
            "Medical Equipment": (30, "units", 8),
        },
    ),
]


def ensure_roles_and_users(db: Session) -> None:
    """Create RBAC roles and clearly-labelled demo users if missing."""
    role_defs = [
        (ROLE_ADMIN, "Full platform administration, user management, and AI model config", ["*"]),
        (
            ROLE_COORDINATOR,
            "Create incidents/requests, review AI recommendations, approve dispatches",
            ["incidents:write", "requests:write", "emergency:approve", "deliveries:read"],
        ),
        (
            ROLE_WAREHOUSE,
            "Manage warehouses, stock restocks/adjustments, and confirm allocations",
            ["warehouses:write", "inventory:write"],
        ),
        (
            ROLE_FLEET,
            "Register vehicles, manage drivers, handle breakdowns and assignments",
            ["vehicles:write", "deliveries:update"],
        ),
        (
            ROLE_PARTNER,
            "View assigned relief deliveries and submit partner updates",
            ["deliveries:read", "partners:write"],
        ),
    ]
    role_map = {}
    for name, desc, perms in role_defs:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, description=desc, permissions_json=perms)
            db.add(role)
            db.flush()
        role_map[name] = role

    demo_pw = hash_password("DemoPassword123!")
    users_seed = [
        ("admin", "admin@rescueswarm.demo", "Command Administrator", ROLE_ADMIN, "NextGen RescueSwarm HQ"),
        ("coordinator", "coordinator@rescueswarm.demo", "Emergency Coordinator", ROLE_COORDINATOR, "State Emergency Ops Center"),
        ("warehouse", "warehouse@rescueswarm.demo", "Ramesh Naidu (Warehouse)", ROLE_WAREHOUSE, "Vijayawada Central Relief Hub"),
        ("fleet", "fleet@rescueswarm.demo", "Karthik Fleet Lead", ROLE_FLEET, "NextGen Emergency Fleet Ops"),
        ("partner", "partner@rescueswarm.demo", "RedCross Relief Partner", ROLE_PARTNER, "Coastal Relief NGO Network"),
    ]
    for uname, email, full_name, rname, org in users_seed:
        if not db.query(User).filter(User.username == uname).first():
            db.add(
                User(
                    username=uname,
                    email=email,
                    full_name=full_name,
                    password_hash=demo_pw,
                    role_id=role_map[rname].id,
                    organization=org,
                )
            )
    db.flush()


def ensure_model_configurations(db: Session) -> None:
    """Seed AI Model Control Center entries for the default configuration and all 8 agents."""
    default_meta = MODEL_CATALOG_METADATA.get(settings.OLLAMA_MODEL, {})
    entries = [("__ACTIVE_DEFAULT__", settings.OLLAMA_MODEL, "reasoning")]
    for agent_name, _ in AGENT_SPECS:
        model = settings.OLLAMA_MODEL
        mtype = "reasoning"
        if agent_name == "Disaster Detection Agent":
            mtype = "reasoning+vision"
        entries.append((agent_name, model, mtype))

    for target_name, model_name, mtype in entries:
        if not db.query(ModelConfiguration).filter(ModelConfiguration.agent_name == target_name).first():
            db.add(
                ModelConfiguration(
                    agent_name=target_name,
                    provider="ollama",
                    model_name=model_name,
                    endpoint_url=settings.OLLAMA_BASE_URL,
                    model_type=mtype,
                    license_info=default_meta.get(
                        "license_info", "Apache-2.0 / Open-weight (verify Ollama model card)"
                    ),
                    is_local=True,
                    is_active=True,
                    last_status="Ready (Auto-fallback to Deterministic if Ollama offline)",
                )
            )
    db.flush()


def seed_demo_data(db: Session, force_reset: bool = False) -> None:
    """Populate initial demo dataset safely (idempotent unless force_reset=True)."""
    if force_reset:
        # Clear operational tables in FK-safe order while preserving user accounts/roles
        for model in [
            SimulationEvent,
            Notification,
            AgentDecision,
            AgentExecution,
            WorkflowRun,
            DeliveryTracking,
            DeliveryOrder,
            SupplyAllocation,
            SupplyRequest,
            InventoryTransaction,
            InventoryItem,
            Vehicle,
            Driver,
            RoadCondition,
            AffectedLocation,
            DisasterIncident,
            Warehouse,
            Partner,
        ]:
            db.query(model).delete()
        db.flush()

    ensure_roles_and_users(db)
    ensure_model_configurations(db)

    if db.query(Warehouse).count() > 0 and not force_reset:
        return

    # 1. Road network segments
    for seg_code, road_name, fnode, tnode, cond in ROAD_SEGMENTS_SEED:
        slat, slng = REGIONAL_NODES[fnode]
        elat, elng = REGIONAL_NODES[tnode]
        db.add(
            RoadCondition(
                segment_code=seg_code,
                road_name=road_name,
                from_node=fnode,
                to_node=tnode,
                start_lat=slat,
                start_lng=slng,
                end_lat=elat,
                end_lng=elng,
                midpoint_lat=round((slat + elat) / 2.0, 5),
                midpoint_lng=round((slng + elng) / 2.0, 5),
                condition=cond,
                is_blocked=False,
                is_simulated=True,
                verified_source="Simulated Road Network Baseline",
            )
        )

    # 2. Warehouses & Inventory
    wh_objs = []
    for code, name, addr, lat, lng, mgr, cap, stock_map in WAREHOUSE_SEED:
        wh = Warehouse(
            warehouse_code=code,
            name=name,
            address=addr,
            latitude=lat,
            longitude=lng,
            manager_name=mgr,
            total_capacity=cap,
            is_active=True,
        )
        db.add(wh)
        db.flush()
        wh_objs.append(wh)
        for cat, (qty, unit, reorder) in stock_map.items():
            expiry = None
            if cat == "Medicines":
                expiry = "2027-06-30"
            elif cat == "Food Packets":
                expiry = "2027-03-31"
            elif cat == "First-Aid Kits":
                expiry = "2028-01-15"
            item = InventoryItem(
                warehouse_id=wh.id,
                category=cat,
                item_name=f"Standard {cat}",
                unit=unit,
                current_stock=qty,
                reserved_stock=0,
                reorder_level=reorder,
                expiry_date=expiry,
            )
            db.add(item)
            db.flush()
            db.add(
                InventoryTransaction(
                    inventory_item_id=item.id,
                    warehouse_id=wh.id,
                    transaction_type="RESTOCK",
                    quantity_change=qty,
                    previous_stock=0,
                    new_stock=qty,
                    reference_type="demo_seed",
                    reference_id=code,
                    notes="Initial demo relief reserve stock",
                )
            )

    # 3. Drivers & Emergency Fleet (all 5 categories)
    drivers_seed = [
        ("Suresh Babu", "+91 9848011101", "AP16-2019-0011"),
        ("Mahesh Kumar", "+91 9848011102", "AP16-2020-0022"),
        ("Priya Sharma", "+91 9848011103", "TS09-2021-0033"),
        ("Venkat Rao", "+91 9848011104", "AP31-2018-0044"),
        ("Arjun Verma", "+91 9848011105", "AP16-2022-0055"),
        ("Imran Khan", "+91 9848011106", "TS09-2020-0066"),
        ("Deepak Singh", "+91 9848011107", "AP03-2021-0077"),
        ("Kiran Patel", "+91 9848011108", "AP31-2023-0088"),
    ]
    driver_objs = []
    for dname, phone, lic in drivers_seed:
        d = Driver(name=dname, phone=phone, license_number=lic, status="Available")
        db.add(d)
        db.flush()
        driver_objs.append(d)

    vehicles_seed = [
        ("VEH-101", "AP-16-TR-4401", "Heavy Truck", 12000, wh_objs[0], "Available"),
        ("VEH-102", "AP-16-MT-4402", "Mini Truck", 6000, wh_objs[0], "Available"),
        ("VEH-103", "AP-16-VN-4403", "Van", 3000, wh_objs[0], "Available"),
        ("VEH-104", "AP-16-AM-4404", "Ambulance", 1500, wh_objs[0], "Available"),
        ("VEH-201", "AP-31-TR-5501", "Heavy Truck", 14000, wh_objs[1], "Available"),
        ("VEH-202", "AP-31-RV-5502", "Rescue Vehicle", 4500, wh_objs[1], "Available"),
        ("VEH-301", "TS-09-TR-6601", "Heavy Truck", 15000, wh_objs[2], "Available"),
        ("VEH-401", "AP-03-MT-7701", "Mini Truck", 5500, wh_objs[3], "Available"),
    ]
    vehicle_objs = []
    for idx, (vcode, reg, vtype, cap, wh, avail) in enumerate(vehicles_seed):
        v = Vehicle(
            vehicle_code=vcode,
            registration_number=reg,
            vehicle_type=vtype,
            load_capacity_kg=cap,
            current_location_name=wh.name,
            latitude=wh.latitude,
            longitude=wh.longitude,
            driver_id=driver_objs[idx].id,
            availability_status=avail,
            operational_status="Operational",
            home_warehouse_id=wh.id,
            is_simulated_gps=True,
        )
        db.add(v)
        db.flush()
        vehicle_objs.append(v)

    # 4. Relief Partners (carrying forward NextGen Delivery Hub partners + emergency NGOs)
    partners_seed = [
        ("Coastal Relief NGO Network", "Relief Organization", "Meera Krishnan", "meera@coastalrelief.org", "+91 9823456711", "Vijayawada / Godavari Delta", "Last-mile food, medical triage camps, volunteer dispatch", True),
        ("RapidMed Emergency Fleet", "Emergency Vehicle Provider", "Raghavendra Rao", "ops@rapidmedfleet.org", "+91 9823456712", "Visakhapatnam & Coastal AP", "Ambulances, refrigerated medicine vans, rescue 4x4s", True),
        ("Flipkart Relief Logistics Wing", "Relief Organization", "Logistics Desk", "relief@flipkart.com", "+91 9823456713", "Pan-India Hubs", "Supply consolidation and rapid warehouse staging", True),
        ("Amazon Disaster Relief Hub", "Warehouse Partner", "Disaster Ops", "disaster-relief@amazon.com", "+91 9823456714", "Hyderabad / Vijayawada", "Emergency kits, tarpaulins, and bulk pallet storage", True),
    ]
    for pname, ptype, cp, ce, phone, loc, svc, ver in partners_seed:
        db.add(
            Partner(
                partner_name=pname,
                partner_type=ptype,
                contact_person=cp,
                contact_email=ce,
                contact_phone=phone,
                primary_location=loc,
                services_covered=svc,
                notes="Seeded partner directory entry",
                verified=ver,
            )
        )

    # 5. Initial baseline simulated incident + 1 completed historical delivery so charts/KPIs populate meaningfully
    inc = DisasterIncident(
        incident_code="INC-2026-001",
        title="Simulated Coastal Cyclone Preparedness Alert",
        disaster_type="Cyclone",
        location_name="Kakinada Coastal Sector",
        latitude=17.1200,
        longitude=82.3400,
        severity="High",
        population_affected=350,
        estimated_requirements={
            "Drinking Water": 3600,
            "Food Packets": 2400,
            "Medicines": 45,
            "First-Aid Kits": 20,
            "Blankets": 200,
            "Emergency Kits": 100,
        },
        status="Responding",
        description="Baseline DEMO MODE cyclone preparedness drill on the Kakinada coastal corridor.",
        weather_snapshot={
            "source": "simulated_weather_fallback",
            "is_simulated": True,
            "label": "SIMULATED WEATHER DATA (Demo Baseline)",
            "temperature_c": 25.6,
            "rainfall_mm": 38.0,
            "wind_speed_kmh": 64.0,
            "condition": "Simulated Coastal Gale & Heavy Rain",
            "alerts": ["[SIMULATED WEATHER ADVISORY] Demo baseline cyclonic drill active."],
        },
        ai_analysis={
            "summary": "Initial demo preparedness scenario staged for Kakinada Coastal Sector."
        },
        is_simulated=True,
    )
    db.add(inc)
    db.flush()

    loc_c = AffectedLocation(
        incident_id=inc.id,
        name="Kakinada Coastal Shelter A",
        location_type="Ward",
        latitude=17.1200,
        longitude=82.3400,
        population_affected=350,
        priority="High",
        access_status="Accessible",
        notes="Pre-positioned coastal cyclone relief shelter (DEMO)",
    )
    db.add(loc_c)
    db.flush()

    req_done = SupplyRequest(
        request_code="REQ-DEMO-100",
        incident_id=inc.id,
        affected_location_id=loc_c.id,
        destination_name="Kakinada Coastal Shelter A",
        destination_lat=17.1200,
        destination_lng=82.3400,
        population_affected=350,
        required_supplies={"Drinking Water": 3000, "Food Packets": 2000, "First-Aid Kits": 20},
        priority="High",
        ai_recommended_priority="High",
        status="Delivered",
        human_approved=True,
        approved_at=datetime.now(timezone.utc),
        notes="Completed baseline demo delivery for dashboard telemetry.",
    )
    db.add(req_done)
    db.flush()

    rt = calculate_safe_route(
        db,
        origin_lat=wh_objs[1].latitude,
        origin_lng=wh_objs[1].longitude,
        dest_lat=17.1200,
        dest_lng=82.3400,
        origin_name=wh_objs[1].name,
        dest_name="Kakinada Coastal Shelter A",
        allow_osrm_when_clear=False,
    )
    order_done = DeliveryOrder(
        order_code="ORD-DEMO-100",
        request_id=req_done.id,
        incident_id=inc.id,
        warehouse_id=wh_objs[1].id,
        vehicle_id=vehicle_objs[5].id,
        status="Delivered",
        cargo_summary=req_done.required_supplies,
        route_geometry=rt["route_geometry"],
        alternative_routes=rt["alternative_routes"],
        distance_km=rt["distance_km"],
        estimated_duration_min=rt["estimated_duration_min"],
        route_provider=rt["route_provider"],
        route_safety_note=rt["route_safety_note"],
        progress_pct=100,
    )
    db.add(order_done)
    db.flush()

    db.add(
        DeliveryTracking(
            delivery_order_id=order_done.id,
            vehicle_id=vehicle_objs[5].id,
            latitude=17.1200,
            longitude=82.3400,
            status="Delivered",
            event_note="Baseline demo shipment confirmed delivered at coastal shelter (simulated).",
            is_simulated=True,
        )
    )

    db.add(
        Notification(
            title="DEMO MODE Active — RescueSwarm Ready",
            message=(
                "NextGen RescueSwarm AI initialized with sample warehouses, fleet, road corridors, "
                "and baseline cyclone drill. Open Simulation Lab to trigger Flood or Road Blockage."
            ),
            category="disaster_alert",
            severity="info",
            reference_type="incident",
            reference_id=str(inc.id),
        )
    )

    db.commit()
