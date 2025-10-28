"""
Validation schemas for threat intelligence data.
"""
from pydantic import BaseModel, Field, HttpUrl, validator
from typing import List, Dict, Optional, Union
from datetime import datetime
from enum import Enum

class Severity(str, Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    info = "info"

class ThreatActor(BaseModel):
    name: str
    aliases: List[str] = []
    description: Optional[str]
    tools: List[str] = []
    ttps: List[str] = []
    targeted_countries: List[str] = []
    targeted_sectors: List[str] = []

class Indicator(BaseModel):
    type: str
    value: str
    confidence: float = Field(ge=0.0, le=1.0)
    seen_at: datetime
    valid_until: Optional[datetime]
    source: str
    tags: List[str] = []

class MalwareFamily(BaseModel):
    name: str
    type: str
    aliases: List[str] = []
    description: Optional[str]
    capabilities: List[str] = []
    indicators: List[Indicator] = []

class Vulnerability(BaseModel):
    cve_id: Optional[str]
    description: str
    severity: Severity
    cvss_score: Optional[float] = Field(None, ge=0.0, le=10.0)
    affected_products: List[str]
    remediation: Optional[str]
    exploitation_status: Optional[str]

class ThreatReport(BaseModel):
    id: str
    title: str
    source: str
    published_date: datetime
    threat_actors: List[ThreatActor] = []
    malware_families: List[MalwareFamily] = []
    vulnerabilities: List[Vulnerability] = []
    indicators: List[Indicator] = []
    ttps: List[str] = []
    summary: str
    details: str
    confidence: float = Field(ge=0.0, le=1.0)

class NetworkEvent(BaseModel):
    timestamp: datetime
    source_ip: str
    destination_ip: str
    source_port: Optional[int]
    destination_port: Optional[int]
    protocol: str
    bytes_sent: Optional[int]
    bytes_received: Optional[int]
    duration: Optional[float]
    flags: Optional[str]
    status: str
    severity: Severity
    category: str
    signature: Optional[str]

class CloudSecurityFinding(BaseModel):
    finding_id: str
    provider: str
    service: str
    region: str
    resource_id: str
    finding_type: str
    severity: Severity
    description: str
    remediation: Optional[str]
    first_seen: datetime
    last_seen: datetime
    status: str

class RansomwareIncident(BaseModel):
    group_name: str
    variant: Optional[str]
    first_seen: datetime
    last_seen: datetime
    targeted_sectors: List[str]
    targeted_countries: List[str]
    ransom_notes: List[str]
    file_extensions: List[str]
    indicators: List[Indicator]
    attack_vectors: List[str]

class SupplyChainIssue(BaseModel):
    package_name: str
    package_manager: str
    version_affected: str
    ecosystem: str
    vulnerability: Optional[Vulnerability]
    dependencies: List[str]
    published_date: datetime
    fixed_version: Optional[str]
    recommendation: str

# Aggregated data models for training
class TrainingExample(BaseModel):
    """Base model for training examples"""
    text: str
    label: str
    metadata: Dict[str, Union[str, int, float, bool, List[str]]]
    confidence: float = Field(ge=0.0, le=1.0)
    source: str
    timestamp: datetime

class ThreatDetectionExample(TrainingExample):
    """Training example for threat detection"""
    threat_type: str
    severity: Severity
    indicators: List[Indicator]
    suggested_actions: List[str]

class VulnerabilityExample(TrainingExample):
    """Training example for vulnerability assessment"""
    vulnerability: Vulnerability
    exploit_likelihood: float = Field(ge=0.0, le=1.0)
    patch_available: bool
    workaround_available: bool

class IncidentResponseExample(TrainingExample):
    """Training example for incident response"""
    incident_phase: str
    incident_type: str
    recommended_actions: List[str]
    timeline: List[Dict[str, Union[datetime, str]]]

# Validation functions
def validate_training_data(data: List[TrainingExample]) -> bool:
    """Validate training data against schemas"""
    try:
        for example in data:
            if isinstance(example, dict):
                TrainingExample(**example)
        return True
    except Exception as e:
        raise ValueError(f"Invalid training data: {str(e)}")

def validate_threat_report(report: Dict) -> ThreatReport:
    """Validate threat report data"""
    return ThreatReport(**report)

def validate_network_event(event: Dict) -> NetworkEvent:
    """Validate network event data"""
    return NetworkEvent(**event)