"""Identity and Enterprise Data Store (EDS) Integration Tool."""

import logging
from typing import List, Optional, Dict, Any
import requests
from cloud_boost_agent.config import settings
from cloud_boost_agent.core.models import UserIdentity, ProjectContext

logger = logging.getLogger(__name__)

# Offline Development Fallback Database
MOCK_EDS_DB: Dict[str, Dict[str, Any]] = {
    "PRJ-100420": {
        "project_id": "PRJ-100420",
        "pm_name": "Kavita Sharma",
        "pm_email": "kavita.sharma@example.com",
        "director_name": "Rajesh Gupta",
        "director_email": "rajesh.gupta@example.com",
        "business_unit": "Banking & Financial Services",
    },
    "PRJ-100788": {
        "project_id": "PRJ-100788",
        "pm_name": "Arun Mehta",
        "pm_email": "arun.mehta@example.com",
        "director_name": "S. Rao",
        "director_email": "s.rao@example.com",
        "business_unit": "Insurance",
    },
    "PRJ-101344": {
        "project_id": "PRJ-101344",
        "pm_name": "David Chen",
        "pm_email": "david.chen@example.com",
        "director_name": "Elena Rostova",
        "director_email": "elena.rostova@example.com",
        "business_unit": "Healthcare & Life Sciences",
    },
}

class IdentityEDSTool:
    """Provides SSO user context decode and EDS project lookups."""

    @staticmethod
    def get_current_user(email: str = "priya.nair@example.com") -> UserIdentity:
        """
        Decodes authenticated user profile from SSO token / Azure AD headers.
        In production, extracts claims from request.headers['X-MS-CLIENT-PRINCIPAL-NAME'].
        """
        return UserIdentity(
            name="Priya Nair",
            email=email,
            associate_id="COG-849201",
            manager_name="Arun Mehta",
            tagged_projects=["PRJ-100420", "PRJ-100788", "PRJ-101344"],
        )

    @staticmethod
    def list_user_projects(user_email: str = "priya.nair@example.com") -> List[str]:
        """
        Fetches the list of Project IDs tagged to the user from EDS.
        """
        if settings.EDS_API_ENDPOINT:
            try:
                headers = {"Authorization": f"Bearer {settings.EDS_API_TOKEN}"} if settings.EDS_API_TOKEN else {}
                resp = requests.get(
                    f"{settings.EDS_API_ENDPOINT}/users/{user_email}/projects",
                    headers=headers,
                    timeout=5,
                )
                if resp.status_code == 200:
                    return resp.json().get("projects", [])
            except Exception as e:
                logger.warning(f"Failed to query live EDS API ({e}), falling back to baseline.")

        return ["PRJ-100420", "PRJ-100788", "PRJ-101344"]

    @staticmethod
    def get_project_context(project_id: str) -> Optional[ProjectContext]:
        """
        Fetches PM, Director, and Business Unit metadata for a project from EDS.
        """
        clean_id = project_id.strip().upper()

        if settings.EDS_API_ENDPOINT:
            try:
                headers = {"Authorization": f"Bearer {settings.EDS_API_TOKEN}"} if settings.EDS_API_TOKEN else {}
                resp = requests.get(
                    f"{settings.EDS_API_ENDPOINT}/projects/{clean_id}",
                    headers=headers,
                    timeout=5,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return ProjectContext(
                        project_id=clean_id,
                        pm_name=data.get("pm_name", ""),
                        pm_email=data.get("pm_email", ""),
                        director_name=data.get("director_name", ""),
                        director_email=data.get("director_email", ""),
                        business_unit=data.get("business_unit", ""),
                    )
            except Exception as e:
                logger.warning(f"Failed to query EDS API for {clean_id} ({e}), falling back to baseline.")

        # Fallback to offline / mock DB
        if clean_id in MOCK_EDS_DB:
            return ProjectContext(**MOCK_EDS_DB[clean_id])
            
        return ProjectContext(
            project_id=clean_id,
            pm_name="Assigned PM",
            pm_email="pm@example.com",
            director_name="Assigned Director",
            director_email="director@example.com",
            business_unit="Enterprise BU",
        )
