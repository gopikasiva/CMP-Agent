"""Validation Matrix & Business Rule Checking Tool."""

from typing import Dict, Any, List, Optional
from cloud_boost_agent.core.models import (
    DataClassification,
    CSPType,
)
from cloud_boost_agent.core.rules import (
    validate_environment_name,
    get_allowed_environment_types,
    validate_vpn_access,
    CSP_REGIONS,
    RESALE_BLOCK_MESSAGE,
)

class ValidationMatrixTool:
    """Evaluates business rules, matrix intersections, and enterprise guardrails."""

    @staticmethod
    def validate_name(name: str) -> Dict[str, Any]:
        valid, msg = validate_environment_name(name)
        return {"valid": valid, "message": msg, "field": "env_name"}

    @staticmethod
    def check_scope(scope: str) -> Dict[str, Any]:
        """Checks scope. If Resale, halts immediately."""
        if scope.strip().lower() == "resale":
            return {
                "valid": False,
                "is_halt": True,
                "message": RESALE_BLOCK_MESSAGE,
                "field": "scope",
            }
        return {"valid": True, "is_halt": False, "message": "Scope accepted.", "field": "scope"}

    @staticmethod
    def get_allowed_env_types(
        classification_str: Optional[str],
        exposure_inbound: bool,
    ) -> List[str]:
        """Calculates allowed Environment Types based on matrix intersection."""
        classification = None
        if classification_str:
            for c in DataClassification:
                if c.value.lower() == classification_str.strip().lower():
                    classification = c
                    break
        types = get_allowed_environment_types(classification, exposure_inbound)
        return [t.value for t in types]

    @staticmethod
    def get_csp_regions(csp_str: str) -> List[str]:
        """Returns valid regions for the selected cloud provider."""
        for csp in CSPType:
            if csp.value.lower() == csp_str.strip().lower():
                return CSP_REGIONS.get(csp, [])
        return []

    @staticmethod
    def check_vpn_rule(csp_str: str, requested_vpn: bool) -> Dict[str, Any]:
        """Evaluates VPN rule based on CSP."""
        csp = CSPType.GCP
        for c in CSPType:
            if c.value.lower() == csp_str.strip().lower():
                csp = c
                break
        valid, final_vpn, msg = validate_vpn_access(csp, requested_vpn)
        return {"valid": valid, "final_vpn_required": final_vpn, "message": msg}

    @staticmethod
    def check_car_prerequisite(env_type_str: str, uses_genai: bool) -> Dict[str, Any]:
        """Checks if CAR approval RITM prerequisite applies."""
        is_prod = env_type_str.strip().lower() == "production"
        if is_prod and uses_genai:
            return {
                "car_required": True,
                "message": (
                    "A CAR approval RITM is required first: complete the CAR approvals via the "
                    "CAR article (validation 7-10 days: 1C DevSpace 2-3 days + Security & Architecture review min 5 days) "
                    "and share the CAR RITM with this request before it proceeds."
                ),
            }
        return {
            "car_required": False,
            "message": "No CAR prerequisite required for this configuration.",
        }
