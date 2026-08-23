"""Identity and Enterprise Data Store (EDS) Integration Tool."""

from typing import List, Optional, Dict, Any
from cloud_boost_agent.core.models import UserIdentity, ProjectContext

# Mock / Baseline EDS Database (Replace with real REST/GraphQL API connector in production)
EDS_DATABASE: Dict[str, Dict[str, Any]] = {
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
        """Decodes SSO identity token and returns user profile."""
        return UserIdentity(
            name="Priya Nair",
            email=email,
            associate_id="COG-849201",
            manager_name="Arun Mehta",
            tagged_projects=["PRJ-100420", "PRJ-100788", "PRJ-101344"],
        )

    @staticmethod
    def list_user_projects(user_email: str = "priya.nair@example.com") -> List[str]:
        """Returns the list of project IDs tagged to the user."""
        return ["PRJ-100420", "PRJ-100788", "PRJ-101344"]

    @staticmethod
    def get_project_context(project_id: str) -> Optional[ProjectContext]:
        """Fetches PM, Director, and Business Unit from EDS."""
        clean_id = project_id.strip().upper()
        if clean_id in EDS_DATABASE:
            data = EDS_DATABASE[clean_id]
            return ProjectContext(**data)
        return None
