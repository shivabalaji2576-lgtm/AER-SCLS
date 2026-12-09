"""Pydantic schemas for request validation and API serialization."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


SeverityType = Literal["Critical", "High", "Medium", "Low"]
DisasterType = Literal["Flood", "Cyclone", "Earthquake", "Landslide", "Heavy Rainfall", "Other"]
IncidentStatusType = Literal["Active", "Responding", "Contained", "Resolved"]
SupplyCategoryType = Literal[
    "Drinking Water",
    "Food Packets",
    "Medicines",
    "First-Aid Kits",
    "Blankets",
    "Emergency Kits",
    "Hygiene Kits",
    "Medical Equipment",
]
VehicleType = Literal["Heavy Truck", "Mini Truck", "Van", "Ambulance", "Rescue Vehicle"]
VehicleStatusType = Literal["Available", "Assigned", "In Transit", "Maintenance", "Unavailable"]
RequestStatusType = Literal[
    "Pending",
    "Analyzing",
    "Approved",
    "Allocated",
    "Dispatched",
    "In Transit",
    "Delivered",
    "Delayed",
    "Cancelled",
]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=3, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role_name: str
    organization: str = "NextGen RescueSwarm"


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    organization: str
    is_active: bool
    created_at: datetime


class AffectedLocationCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    location_type: str = "Village"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    population_affected: int = Field(0, ge=0)
    priority: SeverityType = "High"
    access_status: str = "Accessible"
    notes: str = ""


class AffectedLocationUpdate(BaseModel):
    name: Optional[str] = None
    location_type: Optional[str] = None
    population_affected: Optional[int] = Field(None, ge=0)
    priority: Optional[SeverityType] = None
    access_status: Optional[str] = None
    notes: Optional[str] = None


class AssignVehicleRequest(BaseModel):
    vehicle_id: int


class IncidentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    disaster_type: DisasterType
    location_name: str = Field(..., min_length=2, max_length=160)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    severity: SeverityType
    population_affected: int = Field(..., ge=0)
    estimated_requirements: Dict[str, int] = Field(default_factory=dict)
    description: str = ""
    is_simulated: bool = True
    affected_locations: List[AffectedLocationCreate] = Field(default_factory=list)
    run_ai_pipeline: bool = False


class IncidentUpdate(BaseModel):
    title: Optional[str] = None
    severity: Optional[SeverityType] = None
    population_affected: Optional[int] = Field(None, ge=0)
    status: Optional[IncidentStatusType] = None
    description: Optional[str] = None
    estimated_requirements: Optional[Dict[str, int]] = None


class WarehouseCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    address: str = Field(..., min_length=3, max_length=255)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    manager_name: str = Field(..., min_length=2, max_length=120)
    total_capacity: int = Field(50000, gt=0)


class WarehouseUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    manager_name: Optional[str] = None
    total_capacity: Optional[int] = Field(None, gt=0)
    is_active: Optional[bool] = None


class InventoryUpdateRequest(BaseModel):
    category: str = Field(..., min_length=2, max_length=64)
    item_name: str = Field(..., min_length=2, max_length=160)
    unit: str = "units"
    quantity_delta: int
    operation: Literal["add", "remove", "set"] = "add"
    reorder_level: int = Field(200, ge=0)
    expiry_date: Optional[str] = None
    notes: str = ""


class ReserveInventoryRequest(BaseModel):
    request_id: int
    inventory_item_id: int
    quantity: int = Field(..., gt=0)


class ReleaseInventoryRequest(BaseModel):
    allocation_id: Optional[int] = None
    request_id: Optional[int] = None
    inventory_item_id: Optional[int] = None


class VehicleCreate(BaseModel):
    registration_number: str = Field(..., min_length=3, max_length=64)
    vehicle_type: VehicleType
    load_capacity_kg: int = Field(..., gt=0)
    current_location_name: str = Field(..., min_length=2, max_length=160)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None
    home_warehouse_id: Optional[int] = None


class VehicleUpdate(BaseModel):
    current_location_name: Optional[str] = None
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    availability_status: Optional[VehicleStatusType] = None
    operational_status: Optional[str] = None
    load_capacity_kg: Optional[int] = Field(None, gt=0)
    driver_name: Optional[str] = None
    driver_phone: Optional[str] = None


class SupplyRequestCreate(BaseModel):
    incident_id: int
    affected_location_id: Optional[int] = None
    requesting_org: str = "District Relief Desk"
    destination_name: str = Field(..., min_length=2, max_length=160)
    destination_lat: float = Field(..., ge=-90, le=90)
    destination_lng: float = Field(..., ge=-180, le=180)
    population_affected: int = Field(..., ge=0)
    required_supplies: Dict[str, int] = Field(default_factory=dict)
    priority: SeverityType = "High"
    required_by: Optional[str] = None
    notes: str = ""


class SupplyRequestUpdate(BaseModel):
    priority: Optional[SeverityType] = None
    requesting_org: Optional[str] = None
    required_by: Optional[str] = None
    required_supplies: Optional[Dict[str, int]] = None
    status: Optional[RequestStatusType] = None
    notes: Optional[str] = None


class RouteCalcRequest(BaseModel):
    warehouse_id: Optional[int] = None
    origin_lat: Optional[float] = Field(None, ge=-90, le=90)
    origin_lng: Optional[float] = Field(None, ge=-180, le=180)
    destination_lat: float = Field(..., ge=-90, le=90)
    destination_lng: float = Field(..., ge=-180, le=180)
    destination_name: str = "Disaster Zone"


class RoadConditionToggleRequest(BaseModel):
    segment_id: Optional[int] = None
    segment_code: Optional[str] = None
    is_blocked: bool = True
    condition: str = "Blocked"
    trigger_replan: bool = True


class EmergencyAnalyzeRequest(BaseModel):
    incident_id: int
    request_ids: Optional[List[int]] = None
    include_vision: bool = False


class EmergencyDispatchRequest(BaseModel):
    workflow_run_id: Optional[int] = None
    request_ids: Optional[List[int]] = None
    approve_human_gate: bool = True


class EmergencyReplanRequest(BaseModel):
    delivery_order_id: Optional[int] = None
    incident_id: Optional[int] = None
    reason: str = "Road blockage or vehicle breakdown detected"


class ModelSelectRequest(BaseModel):
    provider: Literal["ollama", "gemini", "openai", "deterministic"]
    model_name: str = Field(..., min_length=1, max_length=120)
    endpoint_url: Optional[str] = None
    agent_name: Optional[str] = None


class ModelTestRequest(BaseModel):
    provider: Literal["ollama", "gemini", "openai", "deterministic"] = "ollama"
    model_name: str = "qwen2.5:7b"
    endpoint_url: Optional[str] = None


class PartnerCreate(BaseModel):
    partner_name: str = Field(..., min_length=2, max_length=160)
    partner_type: str = Field(..., min_length=2, max_length=64)
    contact_person: str = Field(..., min_length=2, max_length=120)
    contact_email: str = Field(..., min_length=5, max_length=120)
    contact_phone: str = Field(..., min_length=5, max_length=32)
    primary_location: str = Field(..., min_length=2, max_length=160)
    services_covered: str = ""
    notes: str = ""


class FloodSimulationInput(BaseModel):
    location_name: str = "Godavari Basin Cluster"
    village_a_pop: int = Field(500, ge=10)
    village_b_pop: int = Field(300, ge=10)
    village_c_pop: int = Field(200, ge=10)


class GenericSimulationInput(BaseModel):
    segment_id: Optional[int] = None
    vehicle_id: Optional[int] = None
    warehouse_id: Optional[int] = None
    incident_id: Optional[int] = None
    additional_population: int = Field(250, ge=10)
    shortage_reduction_pct: int = Field(85, ge=10, le=100)
    location_name: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
