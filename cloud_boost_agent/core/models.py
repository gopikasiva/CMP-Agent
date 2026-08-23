"""Pydantic data models for Cloud Boost Agent."""

import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class RequestType(str, Enum):
    SUBSCRIPTION = "Subscription"
    CLOUD_RESOURCES = "Cloud Resources"

class ScopeType(str, Enum):
    INTERNAL_USE = "Internal Use"
    MANAGED_SERVICES = "Managed Services"
    RESALE = "Resale"

class CSPType(str, Enum):
    AZURE = "Azure"
    AWS = "AWS"
    GCP = "GCP"

class DataClassification(str, Enum):
    PUBLIC = "Public"
    PRIVATE = "Private"
    CONFIDENTIAL = "Confidential"
    HIGHLY_CONFIDENTIAL = "Highly Confidential"
    NOT_SELECTED = "Not Selected"

class EnvironmentType(str, Enum):
    PRODUCTION = "Production"
    NON_PRODUCTION = "Non-Production"
    INNOVATION = "Innovation"

class ApprovalPath(str, Enum):
    AUTO = "AUTO"
    MANUAL = "MANUAL"
    CAR = "CAR"

class ProjectContext(BaseModel):
    project_id: str
    pm_name: str
    pm_email: str
    director_name: str
    director_email: str
    business_unit: str

class UserIdentity(BaseModel):
    name: str = "Priya Nair"
    email: str = "priya.nair@example.com"
    associate_id: str = "COG-849201"
    manager_name: str = "Arun Mehta"
    tagged_projects: List[str] = ["PRJ-100420", "PRJ-100788", "PRJ-101344"]

class EnvironmentSpec(BaseModel):
    env_name: Optional[str] = None
    purpose: Optional[str] = None
    budget_usd: Optional[float] = None
    scope: Optional[ScopeType] = None
    csp: Optional[CSPType] = None
    regulated_data: bool = False
    regulated_data_type: Optional[str] = None
    data_classification: Optional[DataClassification] = DataClassification.NOT_SELECTED
    exposure_inbound: bool = False
    env_type: Optional[EnvironmentType] = None
    home_region: Optional[str] = None
    vpn_required: bool = False
    uses_genai: bool = False
    terms_accepted: bool = False
    terms_timestamp: Optional[str] = None

class RITMPayload(BaseModel):
    ritm_number: str
    created_at: str
    requester: UserIdentity
    project_context: ProjectContext
    request_type: str
    environment_spec: EnvironmentSpec
    approval_path: ApprovalPath
    approval_guidance: str
    status: str = "Submitted"
    sys_id: str

class PrismaOnboardingDetails(BaseModel):
    account_id: str
    cloud_provider: str
    region: str
    prisma_tenant_url: str
    onboarding_status: str = "Provisioned & Onboarded"
    welcome_email_sent: bool = True
    assigned_ritm: str
    docs_sop_url: str

class ChatMessage(BaseModel):
    role: str
    content: str
    agent_step: Optional[int] = None
    timestamp: str = Field(default_factory=lambda: datetime.datetime.utcnow().isoformat())

class SessionState(BaseModel):
    session_id: str
    current_step: int = 1
    user: UserIdentity = Field(default_factory=UserIdentity)
    selected_project: Optional[ProjectContext] = None
    request_type: Optional[RequestType] = None
    env_spec: EnvironmentSpec = Field(default_factory=EnvironmentSpec)
    ritm: Optional[RITMPayload] = None
    prisma: Optional[PrismaOnboardingDetails] = None
    is_halted: bool = False
    halt_reason: Optional[str] = None
    messages: List[ChatMessage] = Field(default_factory=list)
