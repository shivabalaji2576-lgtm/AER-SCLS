"""Relational database models for NextGen RescueSwarm AI."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=False, default="")
    permissions_json = Column(JSON, nullable=False, default=list)

    users = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    organization = Column(String(120), nullable=False, default="NextGen RescueSwarm")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    role = relationship("Role", back_populates="users")


class DisasterIncident(Base):
    __tablename__ = "disaster_incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_code = Column(String(32), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    disaster_type = Column(String(64), nullable=False, index=True)
    location_name = Column(String(160), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    severity = Column(String(32), nullable=False, index=True)
    population_affected = Column(Integer, nullable=False, default=0)
    estimated_requirements = Column(JSON, nullable=False, default=dict)
    status = Column(String(32), nullable=False, default="Active", index=True)
    description = Column(Text, nullable=False, default="")
    image_url = Column(String(500), nullable=True)
    weather_snapshot = Column(JSON, nullable=False, default=dict)
    ai_analysis = Column(JSON, nullable=False, default=dict)
    is_simulated = Column(Boolean, nullable=False, default=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("population_affected >= 0", name="ck_incident_pop_nonneg"),
        CheckConstraint(
            "severity IN ('Critical', 'High', 'Medium', 'Low')",
            name="ck_incident_severity",
        ),
        CheckConstraint(
            "status IN ('Active', 'Responding', 'Contained', 'Resolved')",
            name="ck_incident_status",
        ),
    )

    affected_locations = relationship(
        "AffectedLocation", back_populates="incident", cascade="all, delete-orphan"
    )
    supply_requests = relationship(
        "SupplyRequest", back_populates="incident", cascade="all, delete-orphan"
    )
    delivery_orders = relationship("DeliveryOrder", back_populates="incident")


class AffectedLocation(Base):
    __tablename__ = "affected_locations"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(
        Integer, ForeignKey("disaster_incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = Column(String(160), nullable=False)
    location_type = Column(String(64), nullable=False, default="Village")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    population_affected = Column(Integer, nullable=False, default=0)
    priority = Column(String(32), nullable=False, default="High")
    access_status = Column(String(64), nullable=False, default="Accessible")
    notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("population_affected >= 0", name="ck_location_pop_nonneg"),
        CheckConstraint("priority IN ('Critical', 'High', 'Medium', 'Low')", name="ck_location_priority"),
    )

    incident = relationship("DisasterIncident", back_populates="affected_locations")


class Warehouse(Base):
    __tablename__ = "warehouses"

    id = Column(Integer, primary_key=True, index=True)
    warehouse_code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    address = Column(String(255), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    manager_name = Column(String(120), nullable=False)
    manager_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    total_capacity = Column(Integer, nullable=False, default=50000)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("total_capacity > 0", name="ck_warehouse_capacity_pos"),
    )

    inventory_items = relationship(
        "InventoryItem", back_populates="warehouse", cascade="all, delete-orphan"
    )
    vehicles = relationship("Vehicle", back_populates="home_warehouse")


class InventoryItem(Base):
    __tablename__ = "inventory_items"

    id = Column(Integer, primary_key=True, index=True)
    warehouse_id = Column(
        Integer, ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category = Column(String(64), nullable=False, index=True)
    item_name = Column(String(160), nullable=False)
    unit = Column(String(32), nullable=False, default="units")
    current_stock = Column(Integer, nullable=False, default=0)
    reserved_stock = Column(Integer, nullable=False, default=0)
    reorder_level = Column(Integer, nullable=False, default=200)
    expiry_date = Column(String(32), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        UniqueConstraint("warehouse_id", "category", "item_name", name="uq_warehouse_cat_item"),
        CheckConstraint("current_stock >= 0", name="ck_inv_current_nonneg"),
        CheckConstraint("reserved_stock >= 0", name="ck_inv_reserved_nonneg"),
        CheckConstraint("reserved_stock <= current_stock", name="ck_inv_reserved_lte_current"),
    )

    warehouse = relationship("Warehouse", back_populates="inventory_items")
    transactions = relationship(
        "InventoryTransaction", back_populates="inventory_item", cascade="all, delete-orphan"
    )

    @property
    def available_stock(self) -> int:
        return max(0, (self.current_stock or 0) - (self.reserved_stock or 0))


class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"

    id = Column(Integer, primary_key=True, index=True)
    inventory_item_id = Column(
        Integer, ForeignKey("inventory_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False, index=True)
    transaction_type = Column(String(32), nullable=False)
    quantity_change = Column(Integer, nullable=False)
    previous_stock = Column(Integer, nullable=False)
    new_stock = Column(Integer, nullable=False)
    reference_type = Column(String(64), nullable=True)
    reference_id = Column(String(64), nullable=True)
    notes = Column(String(255), nullable=False, default="")
    performed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    inventory_item = relationship("InventoryItem", back_populates="transactions")


class Driver(Base):
    __tablename__ = "drivers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    phone = Column(String(32), nullable=False)
    license_number = Column(String(64), unique=True, nullable=False)
    status = Column(String(32), nullable=False, default="Available")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    vehicles = relationship("Vehicle", back_populates="driver")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_code = Column(String(32), unique=True, nullable=False, index=True)
    registration_number = Column(String(64), unique=True, nullable=False)
    vehicle_type = Column(String(64), nullable=False, index=True)
    load_capacity_kg = Column(Integer, nullable=False, default=3000)
    current_location_name = Column(String(160), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    driver_id = Column(Integer, ForeignKey("drivers.id"), nullable=True)
    availability_status = Column(String(32), nullable=False, default="Available", index=True)
    operational_status = Column(String(32), nullable=False, default="Operational")
    fuel_pct = Column(Integer, nullable=False, default=92)
    home_warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=True)
    current_assignment = Column(String(120), nullable=True)
    is_simulated_gps = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("load_capacity_kg > 0", name="ck_vehicle_cap_pos"),
        CheckConstraint(
            "availability_status IN ('Available', 'Assigned', 'In Transit', 'Maintenance', 'Unavailable')",
            name="ck_vehicle_avail_status",
        ),
    )

    driver = relationship("Driver", back_populates="vehicles")
    home_warehouse = relationship("Warehouse", back_populates="vehicles")
    delivery_orders = relationship("DeliveryOrder", back_populates="vehicle")


class SupplyRequest(Base):
    __tablename__ = "supply_requests"

    id = Column(Integer, primary_key=True, index=True)
    request_code = Column(String(32), unique=True, nullable=False, index=True)
    incident_id = Column(
        Integer, ForeignKey("disaster_incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    affected_location_id = Column(Integer, ForeignKey("affected_locations.id"), nullable=True)
    requesting_org = Column(String(120), nullable=False, default="District Relief Desk")
    destination_name = Column(String(160), nullable=False)
    destination_lat = Column(Float, nullable=False)
    destination_lng = Column(Float, nullable=False)
    population_affected = Column(Integer, nullable=False, default=0)
    required_supplies = Column(JSON, nullable=False, default=dict)
    priority = Column(String(32), nullable=False, default="High", index=True)
    ai_recommended_priority = Column(String(32), nullable=True)
    required_by = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, default="Pending", index=True)
    human_approved = Column(Boolean, nullable=False, default=False)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("population_affected >= 0", name="ck_req_pop_nonneg"),
        CheckConstraint(
            "priority IN ('Critical', 'High', 'Medium', 'Low')", name="ck_req_priority"
        ),
        CheckConstraint(
            "status IN ('Pending', 'Analyzing', 'Approved', 'Allocated', 'Dispatched', 'In Transit', 'Delivered', 'Delayed', 'Cancelled')",
            name="ck_req_status",
        ),
    )

    incident = relationship("DisasterIncident", back_populates="supply_requests")
    allocations = relationship(
        "SupplyAllocation", back_populates="request", cascade="all, delete-orphan"
    )
    delivery_orders = relationship("DeliveryOrder", back_populates="request")


class SupplyAllocation(Base):
    __tablename__ = "supply_allocations"

    id = Column(Integer, primary_key=True, index=True)
    request_id = Column(
        Integer, ForeignKey("supply_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False, index=True)
    inventory_item_id = Column(Integer, ForeignKey("inventory_items.id"), nullable=False)
    category = Column(String(64), nullable=False)
    quantity_allocated = Column(Integer, nullable=False)
    status = Column(String(32), nullable=False, default="Reserved")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint("quantity_allocated > 0", name="ck_alloc_qty_pos"),
        UniqueConstraint("request_id", "inventory_item_id", name="uq_alloc_request_item"),
    )

    request = relationship("SupplyRequest", back_populates="allocations")
    warehouse = relationship("Warehouse")
    inventory_item = relationship("InventoryItem")


class DeliveryOrder(Base):
    __tablename__ = "delivery_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_code = Column(String(32), unique=True, nullable=False, index=True)
    request_id = Column(Integer, ForeignKey("supply_requests.id"), nullable=False, index=True)
    incident_id = Column(Integer, ForeignKey("disaster_incidents.id"), nullable=False, index=True)
    warehouse_id = Column(Integer, ForeignKey("warehouses.id"), nullable=False)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True, index=True)
    status = Column(String(32), nullable=False, default="Pending Approval", index=True)
    cargo_summary = Column(JSON, nullable=False, default=dict)
    route_geometry = Column(JSON, nullable=False, default=list)
    alternative_routes = Column(JSON, nullable=False, default=list)
    distance_km = Column(Float, nullable=False, default=0.0)
    estimated_duration_min = Column(Float, nullable=False, default=0.0)
    route_provider = Column(String(64), nullable=False, default="local_graph_dijkstra")
    route_safety_note = Column(
        String(255),
        nullable=False,
        default="Simulated road conditions active — verify real-world access before physical dispatch.",
    )
    progress_pct = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_delivery_progress"),
        CheckConstraint(
            "status IN ('Pending Approval', 'Assigned', 'Dispatched', 'In Transit', 'Rerouted', 'Delayed', 'Delivered', 'Cancelled')",
            name="ck_delivery_status",
        ),
    )

    request = relationship("SupplyRequest", back_populates="delivery_orders")
    incident = relationship("DisasterIncident", back_populates="delivery_orders")
    warehouse = relationship("Warehouse")
    vehicle = relationship("Vehicle", back_populates="delivery_orders")
    tracking_points = relationship(
        "DeliveryTracking", back_populates="delivery_order", cascade="all, delete-orphan"
    )


class DeliveryTracking(Base):
    __tablename__ = "delivery_tracking"

    id = Column(Integer, primary_key=True, index=True)
    delivery_order_id = Column(
        Integer, ForeignKey("delivery_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    status = Column(String(64), nullable=False)
    event_note = Column(String(255), nullable=False, default="")
    is_simulated = Column(Boolean, nullable=False, default=True)
    recorded_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    delivery_order = relationship("DeliveryOrder", back_populates="tracking_points")


class RoadCondition(Base):
    __tablename__ = "road_conditions"

    id = Column(Integer, primary_key=True, index=True)
    segment_code = Column(String(48), unique=True, nullable=False, index=True)
    road_name = Column(String(160), nullable=False)
    from_node = Column(String(80), nullable=False)
    to_node = Column(String(80), nullable=False)
    start_lat = Column(Float, nullable=False)
    start_lng = Column(Float, nullable=False)
    end_lat = Column(Float, nullable=False)
    end_lng = Column(Float, nullable=False)
    midpoint_lat = Column(Float, nullable=False)
    midpoint_lng = Column(Float, nullable=False)
    condition = Column(String(32), nullable=False, default="Clear")
    is_blocked = Column(Boolean, nullable=False, default=False, index=True)
    is_simulated = Column(Boolean, nullable=False, default=True)
    verified_source = Column(
        String(160), nullable=False, default="Simulated / Unverified Field Condition"
    )
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_code = Column(String(48), unique=True, nullable=False, index=True)
    trigger_type = Column(String(64), nullable=False)
    incident_id = Column(Integer, ForeignKey("disaster_incidents.id"), nullable=True)
    request_id = Column(Integer, ForeignKey("supply_requests.id"), nullable=True)
    status = Column(String(32), nullable=False, default="Running", index=True)
    current_step = Column(String(64), nullable=False, default="Disaster Detection")
    state_json = Column(JSON, nullable=False, default=dict)
    explanation = Column(Text, nullable=False, default="")
    ai_execution_mode = Column(String(32), nullable=False, default="deterministic_fallback")
    requires_human_approval = Column(Boolean, nullable=False, default=True)
    approved_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, index=True)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"), nullable=True, index=True)
    agent_name = Column(String(80), nullable=False, index=True)
    agent_role = Column(String(120), nullable=False)
    execution_mode = Column(String(32), nullable=False, default="deterministic_fallback")
    model_used = Column(String(80), nullable=False, default="deterministic-rules-v1")
    status = Column(String(32), nullable=False, default="Success")
    latency_ms = Column(Integer, nullable=False, default=0)
    input_summary = Column(JSON, nullable=False, default=dict)
    output_json = Column(JSON, nullable=False, default=dict)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class AgentDecision(Base):
    __tablename__ = "agent_decisions"

    id = Column(Integer, primary_key=True, index=True)
    agent_execution_id = Column(
        Integer, ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"), nullable=True, index=True)
    agent_name = Column(String(80), nullable=False, index=True)
    decision_type = Column(String(80), nullable=False)
    summary = Column(String(300), nullable=False)
    reasoning = Column(Text, nullable=False, default="")
    structured_data = Column(JSON, nullable=False, default=dict)
    confidence = Column(Float, nullable=False, default=0.95)
    requires_approval = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(64), nullable=False, index=True)
    severity = Column(String(32), nullable=False, default="info")
    is_read = Column(Boolean, nullable=False, default=False, index=True)
    target_role = Column(String(64), nullable=True)
    reference_type = Column(String(64), nullable=True)
    reference_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)


class SimulationEvent(Base):
    __tablename__ = "simulation_events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(64), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    payload_json = Column(JSON, nullable=False, default=dict)
    workflow_run_id = Column(Integer, ForeignKey("workflow_runs.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class ModelConfiguration(Base):
    __tablename__ = "model_configurations"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String(80), unique=True, nullable=False, index=True)
    provider = Column(String(32), nullable=False, default="ollama")
    model_name = Column(String(120), nullable=False, default="qwen2.5:7b")
    endpoint_url = Column(String(255), nullable=False, default="http://localhost:11434")
    model_type = Column(String(32), nullable=False, default="reasoning")
    license_info = Column(String(160), nullable=False, default="Apache-2.0 (Qwen2.5 7B / verify model card)")
    is_local = Column(Boolean, nullable=False, default=True)
    is_active = Column(Boolean, nullable=False, default=True)
    total_executions = Column(Integer, nullable=False, default=0)
    failed_executions = Column(Integer, nullable=False, default=0)
    avg_response_ms = Column(Float, nullable=False, default=0.0)
    last_success_at = Column(DateTime(timezone=True), nullable=True)
    last_status = Column(String(64), nullable=False, default="Configured")
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Partner(Base):
    __tablename__ = "partners"

    id = Column(Integer, primary_key=True, index=True)
    partner_name = Column(String(160), nullable=False)
    partner_type = Column(String(64), nullable=False)
    contact_person = Column(String(120), nullable=False)
    contact_email = Column(String(120), nullable=False)
    contact_phone = Column(String(32), nullable=False)
    primary_location = Column(String(160), nullable=False)
    services_covered = Column(Text, nullable=False, default="")
    notes = Column(Text, nullable=False, default="")
    verified = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


Index("ix_supply_requests_inc_status", SupplyRequest.incident_id, SupplyRequest.status)
Index("ix_delivery_orders_inc_status", DeliveryOrder.incident_id, DeliveryOrder.status)
