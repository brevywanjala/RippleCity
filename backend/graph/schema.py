"""
RippleCity Graph Schema Definition
Defines node labels, relationship types, property schemas, operational states, and validation rules.
"""

from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, field_validator


class InfrastructureType(str, Enum):
    POWER_STATION = "PowerStation"
    SUBSTATION = "Substation"
    TRANSFORMER = "Transformer"
    WATER_TREATMENT_PLANT = "WaterTreatmentPlant"
    WATER_PUMP = "WaterPump"
    WATER_RESERVOIR = "WaterReservoir"
    HOSPITAL = "Hospital"
    EMERGENCY_FACILITY = "EmergencyFacility"
    TELECOM_TOWER = "TelecomTower"
    TRAFFIC_JUNCTION = "TrafficJunction"
    ROAD = "Road"
    RESIDENTIAL_DISTRICT = "ResidentialDistrict"
    INDUSTRIAL_FACILITY = "IndustrialFacility"
    BACKUP_GENERATOR = "BackupGenerator"


class OperationalStatus(str, Enum):
    OPERATIONAL = "OPERATIONAL"
    DEGRADED = "DEGRADED"
    AT_RISK = "AT_RISK"
    FAILED = "FAILED"
    RECOVERING = "RECOVERING"


class RelationshipType(str, Enum):
    POWERS = "POWERS"
    SUPPLIES_WATER_TO = "SUPPLIES_WATER_TO"
    CONNECTED_TO = "CONNECTED_TO"
    DEPENDS_ON = "DEPENDS_ON"
    SERVES = "SERVES"
    HAS_BACKUP = "HAS_BACKUP"
    TRANSPORTS_TO = "TRANSPORTS_TO"
    LOCATED_IN = "LOCATED_IN"
    PROVIDES_SERVICE_TO = "PROVIDES_SERVICE_TO"


# Valid source -> target connections for semantic integrity
VALID_RELATIONSHIP_RULES = {
    RelationshipType.POWERS: {
        "sources": {InfrastructureType.POWER_STATION, InfrastructureType.SUBSTATION, InfrastructureType.TRANSFORMER, InfrastructureType.BACKUP_GENERATOR},
        "targets": {InfrastructureType.SUBSTATION, InfrastructureType.TRANSFORMER, InfrastructureType.WATER_TREATMENT_PLANT, InfrastructureType.WATER_PUMP, InfrastructureType.HOSPITAL, InfrastructureType.EMERGENCY_FACILITY, InfrastructureType.TELECOM_TOWER, InfrastructureType.TRAFFIC_JUNCTION, InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.INDUSTRIAL_FACILITY}
    },
    RelationshipType.SUPPLIES_WATER_TO: {
        "sources": {InfrastructureType.WATER_RESERVOIR, InfrastructureType.WATER_TREATMENT_PLANT, InfrastructureType.WATER_PUMP},
        "targets": {InfrastructureType.WATER_TREATMENT_PLANT, InfrastructureType.WATER_PUMP, InfrastructureType.HOSPITAL, InfrastructureType.EMERGENCY_FACILITY, InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.INDUSTRIAL_FACILITY}
    },
    RelationshipType.HAS_BACKUP: {
        "sources": {InfrastructureType.HOSPITAL, InfrastructureType.WATER_PUMP, InfrastructureType.SUBSTATION, InfrastructureType.TELECOM_TOWER, InfrastructureType.EMERGENCY_FACILITY},
        "targets": {InfrastructureType.BACKUP_GENERATOR}
    },
    RelationshipType.SERVES: {
        "sources": {InfrastructureType.HOSPITAL, InfrastructureType.EMERGENCY_FACILITY, InfrastructureType.TELECOM_TOWER, InfrastructureType.SUBSTATION, InfrastructureType.WATER_PUMP},
        "targets": {InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.INDUSTRIAL_FACILITY, InfrastructureType.HOSPITAL}
    },
    RelationshipType.CONNECTED_TO: {
        "sources": {InfrastructureType.TRAFFIC_JUNCTION, InfrastructureType.ROAD, InfrastructureType.SUBSTATION, InfrastructureType.POWER_STATION},
        "targets": {InfrastructureType.TRAFFIC_JUNCTION, InfrastructureType.ROAD, InfrastructureType.SUBSTATION, InfrastructureType.POWER_STATION}
    },
    RelationshipType.LOCATED_IN: {
        "sources": set(InfrastructureType),
        "targets": {InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.INDUSTRIAL_FACILITY}
    },
    RelationshipType.PROVIDES_SERVICE_TO: {
        "sources": {InfrastructureType.TELECOM_TOWER, InfrastructureType.EMERGENCY_FACILITY, InfrastructureType.HOSPITAL},
        "targets": {InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.HOSPITAL, InfrastructureType.EMERGENCY_FACILITY, InfrastructureType.TRAFFIC_JUNCTION}
    },
    RelationshipType.DEPENDS_ON: {
        "sources": set(InfrastructureType),
        "targets": set(InfrastructureType)
    },
    RelationshipType.TRANSPORTS_TO: {
        "sources": {InfrastructureType.ROAD, InfrastructureType.TRAFFIC_JUNCTION},
        "targets": {InfrastructureType.ROAD, InfrastructureType.TRAFFIC_JUNCTION, InfrastructureType.RESIDENTIAL_DISTRICT, InfrastructureType.INDUSTRIAL_FACILITY, InfrastructureType.HOSPITAL}
    }
}


class NodeModel(BaseModel):
    id: str = Field(..., description="Unique node identifier, e.g. 'SUB-04'")
    name: str = Field(..., description="Human-readable entity name")
    type: InfrastructureType = Field(..., description="Infrastructure node label/type")
    status: OperationalStatus = Field(default=OperationalStatus.OPERATIONAL, description="Current operational state")
    capacity: float = Field(default=100.0, ge=0.0, description="Nominal capacity in standard engineering units (MW, L/s, beds, lines)")
    demand: float = Field(default=80.0, ge=0.0, description="Nominal demand / load in standard units")
    lat: float = Field(default=-1.286389, description="WGS84 latitude")
    lng: float = Field(default=36.817223, description="WGS84 longitude")
    criticality: float = Field(default=0.5, ge=0.0, le=1.0, description="Impact score from 0.0 (low) to 1.0 (life-critical)")
    has_backup: bool = Field(default=False, description="Whether an active backup system is available")
    backup_duration_minutes: float = Field(default=0.0, ge=0.0, description="Duration in minutes backup can sustain service")
    backup_fuel_level: float = Field(default=1.0, ge=0.0, le=1.0, description="Backup fuel or battery level (0.0 to 1.0)")
    failure_propagation_delay_minutes: float = Field(default=15.0, ge=0.0, description="Delay before downstream failure triggers")
    service_threshold: float = Field(default=0.6, ge=0.0, le=1.0, description="Minimum fraction of required input needed to avoid failure")
    population_served: int = Field(default=0, ge=0, description="Direct or indirect population served by this facility")
    district: Optional[str] = Field(default=None, description="Administrative or synthetic district tag")
    source: str = Field(default="verified_seed", description="Provenance tracking source")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")
    last_updated: Optional[str] = Field(default=None, description="ISO timestamp of last update")


class RelationshipModel(BaseModel):
    source_id: str = Field(..., description="Source node ID")
    target_id: str = Field(..., description="Target node ID")
    type: RelationshipType = Field(..., description="Relationship type")
    capacity: float = Field(default=100.0, ge=0.0, description="Transmission capacity in standard engineering units")
    flow: float = Field(default=80.0, ge=0.0, description="Current throughput or flow")
    propagation_delay_minutes: float = Field(default=0.0, ge=0.0, description="Transmission delay for cascade failure")
    redundancy_level: int = Field(default=1, ge=1, description="Number of redundant parallel circuits/pipes (N+1)")
    is_active: bool = Field(default=True, description="Whether this connection is currently active")
    source: str = Field(default="verified_seed", description="Provenance tracking source")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")
    status: str = Field(default="ACCEPTED", description="ACCEPTED, PENDING_REVIEW, or REJECTED")
    last_updated: Optional[str] = Field(default=None, description="ISO timestamp")


def validate_relationship_integrity(source_type: InfrastructureType, rel_type: RelationshipType, target_type: InfrastructureType) -> tuple[bool, str]:
    """Validates domain integrity of a relationship between two node types."""
    rules = VALID_RELATIONSHIP_RULES.get(rel_type)
    if not rules:
        return False, f"Unknown relationship type: {rel_type}"
    if source_type not in rules["sources"]:
        return False, f"Invalid source type '{source_type}' for relationship '{rel_type}'"
    if target_type not in rules["targets"]:
        return False, f"Invalid target type '{target_type}' for relationship '{rel_type}'"
    return True, "Valid"
