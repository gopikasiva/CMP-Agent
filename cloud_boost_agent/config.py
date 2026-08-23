"""Configuration settings for Cloud Boost Agent Orchestrator."""

import os
from typing import Optional
from pydantic import BaseModel, Field

class Settings(BaseModel):
    # Google Cloud & Gemini AI Configuration
    GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "your-gcp-project-id")
    GCP_LOCATION: str = os.getenv("GCP_LOCATION", "us-central1")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY", None)
    
    # Model Selection: Gemini 3.1 Pro (Deep Reasoning) or Gemini 3.6 Flash (Fast Response)
    ORCHESTRATOR_MODEL: str = os.getenv("ORCHESTRATOR_MODEL", "gemini-3.1-pro-preview")
    FAST_MODEL: str = os.getenv("FAST_MODEL", "gemini-3.6-flash")

    # API Server Configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # Enterprise Backend Integrations (Set to empty string for offline mock fallback)
    SERVICENOW_INSTANCE_URL: str = os.getenv("SERVICENOW_INSTANCE_URL", "")
    SERVICENOW_API_USER: str = os.getenv("SERVICENOW_API_USER", "")
    SERVICENOW_API_PASSWORD: str = os.getenv("SERVICENOW_API_PASSWORD", "")
    
    EDS_API_ENDPOINT: str = os.getenv("EDS_API_ENDPOINT", "")
    EDS_API_TOKEN: str = os.getenv("EDS_API_TOKEN", "")

    PRISMA_CLOUD_API_URL: str = os.getenv("PRISMA_CLOUD_API_URL", "")
    PRISMA_CLOUD_ACCESS_KEY: str = os.getenv("PRISMA_CLOUD_ACCESS_KEY", "")
    PRISMA_CLOUD_SECRET_KEY: str = os.getenv("PRISMA_CLOUD_SECRET_KEY", "")

    # Enable offline mock fallback when backend credentials are not provided
    USE_MOCK_BACKENDS_IF_UNCONFIGURED: bool = True

settings = Settings()
