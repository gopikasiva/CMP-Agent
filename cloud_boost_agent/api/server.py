"""FastAPI Backend REST Server for Cloud Boost Agent."""

from typing import Dict, Any, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from cloud_boost_agent.config import settings
from cloud_boost_agent.agent.orchestrator import CloudBoostOrchestrator
from cloud_boost_agent.tools.validation_matrix import ValidationMatrixTool
from cloud_boost_agent.tools.payload_builder import PayloadBuilderTool
from cloud_boost_agent.core.models import (
    UserIdentity,
    ProjectContext,
    EnvironmentSpec,
)

app = FastAPI(
    title="Cognizant Cloud Boost Agent Orchestrator API",
    description="Backend API template for Cloud Boost Conversational Intake & Multi-Cloud Provisioning",
    version="1.0.0",
)

sessions: Dict[str, CloudBoostOrchestrator] = {}

class ChatRequest(BaseModel):
    session_id: str
    message: str

class ResetRequest(BaseModel):
    session_id: str

class ValidateRequest(BaseModel):
    env_name: Optional[str] = None
    scope: Optional[str] = None
    csp: Optional[str] = None
    data_classification: Optional[str] = None
    exposure_inbound: bool = False
    requested_vpn: bool = False
    env_type: Optional[str] = None
    uses_genai: bool = False

class DirectSubmitRequest(BaseModel):
    requester: UserIdentity
    project_context: ProjectContext
    request_type: str = "Subscription"
    environment_spec: EnvironmentSpec

def get_or_create_orchestrator(session_id: str) -> CloudBoostOrchestrator:
    if session_id not in sessions:
        sessions[session_id] = CloudBoostOrchestrator(session_id=session_id)
    return sessions[session_id]

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "cognizant-cloud-boost-agent",
        "version": "1.0.0",
        "gcp_project": settings.GCP_PROJECT_ID,
    }

@app.post("/api/v1/intake/chat")
async def process_chat(payload: ChatRequest):
    """Processes a conversational turn with the Cloud Boost Orchestrator."""
    orchestrator = get_or_create_orchestrator(payload.session_id)
    response = orchestrator.process_message(payload.message)
    return response

@app.post("/api/v1/intake/reset")
async def reset_intake(payload: ResetRequest):
    """Resets the intake session."""
    orchestrator = CloudBoostOrchestrator(session_id=payload.session_id)
    sessions[payload.session_id] = orchestrator
    return {
        "status": "reset",
        "session_id": payload.session_id,
        "greeting": orchestrator.get_initial_greeting(),
        "state": orchestrator.state.model_dump(),
    }

@app.get("/api/v1/intake/state/{session_id}")
async def get_intake_state(session_id: str):
    """Retrieves current session state."""
    orchestrator = get_or_create_orchestrator(session_id)
    return orchestrator.state.model_dump()

@app.post("/api/v1/intake/validate")
async def validate_parameters(payload: ValidateRequest):
    """Directly evaluates validation matrix and enterprise policies."""
    results = {}
    if payload.env_name:
        results["name_validation"] = ValidationMatrixTool.validate_name(payload.env_name)
    if payload.scope:
        results["scope_check"] = ValidationMatrixTool.check_scope(payload.scope)
    if payload.csp:
        results["allowed_regions"] = ValidationMatrixTool.get_csp_regions(payload.csp)
        results["vpn_check"] = ValidationMatrixTool.check_vpn_rule(payload.csp, payload.requested_vpn)
    
    results["allowed_environment_types"] = ValidationMatrixTool.get_allowed_env_types(
        classification_str=payload.data_classification,
        exposure_inbound=payload.exposure_inbound,
    )
    
    if payload.env_type:
        results["car_check"] = ValidationMatrixTool.check_car_prerequisite(
            env_type_str=payload.env_type,
            uses_genai=payload.uses_genai,
        )
    return results

@app.post("/api/v1/intake/submit")
async def direct_submit_ritm(payload: DirectSubmitRequest):
    """Directly creates a canonical ServiceNow RITM payload object."""
    ritm = PayloadBuilderTool.build_ritm_payload(
        requester=payload.requester,
        project_context=payload.project_context,
        request_type=payload.request_type,
        env_spec=payload.environment_spec,
    )
    return ritm.model_dump()
