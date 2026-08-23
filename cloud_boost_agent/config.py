"""Configuration module for Cloud Boost Agent Orchestrator."""

import os
from pydantic import BaseModel

class Settings(BaseModel):
    # Google Cloud & Vertex AI settings
    GCP_PROJECT_ID: str = os.getenv("GCP_PROJECT_ID", "your-gcp-project-id")
    GCP_LOCATION: str = os.getenv("GCP_LOCATION", "us-central1")
    ORCHESTRATOR_MODEL: str = os.getenv("ORCHESTRATOR_MODEL", "gemini-3.1-pro-preview")
    FAST_MODEL: str = os.getenv("FAST_MODEL", "gemini-3.6-flash")

    # API Server Settings
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"

    # Enterprise Backend URLs (Optional / Production wiring)
    SERVICENOW_INSTANCE_URL: str = os.getenv("SERVICENOW_INSTANCE_URL", "https://your-instance.service-now.com")
    EDS_API_ENDPOINT: str = os.getenv("EDS_API_ENDPOINT", "https://eds.corp.example.com/api/v1")
    PRISMA_CLOUD_API_URL: str = os.getenv("PRISMA_CLOUD_API_URL", "https://api.prismacloud.io")

settings = Settings()
