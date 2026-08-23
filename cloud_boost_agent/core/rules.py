"""Deterministic enterprise rules engine for Cloud Boost."""

import re
from typing import List, Tuple, Optional
from cloud_boost_agent.core.models import (
    EnvironmentType,
    DataClassification,
    CSPType,
    ApprovalPath,
)

# Allowed HOME regions by CSP
CSP_REGIONS = {
    CSPType.GCP: [
        "us-central1",
        "us-east1",
        "us-east4",
        "us-east5",
        "us-west1",
        "us-west2",
        "us-west3",
        "us-west4",
        "us-south1",
        "asia-south1",
        "asia-south2",
    ],
    CSPType.AWS: [
        "us-east-1",
        "us-east-2",
        "us-west-1",
        "us-west-2",
        "ap-south-1",
    ],
    CSPType.AZURE: [
        "centralus",
        "eastus",
        "eastus2",
        "northcentralus",
        "westus",
        "westcentralus",
        "westus2",
        "southcentralus",
        "westus3",
        "centralindia",
    ],
}

RESALE_BLOCK_MESSAGE = (
    "Cloud Orchestration does not support resale environments at this time, "
    "please contact the procurement team for your request."
)

def validate_environment_name(name: str) -> Tuple[bool, str]:
    """Max 10 chars, lowercase, no special characters, no spaces."""
    if not name:
        return False, "Environment name is required."
    if len(name) > 10:
        return False, f"Environment name '{name}' exceeds maximum 10 characters ({len(name)} chars)."
    if not re.match(r"^[a-z0-9]+$", name):
        return False, f"Environment name '{name}' must contain only lowercase letters and digits (no spaces or special characters)."
    return True, "Valid environment name."

def get_allowed_environment_types(
    classification: Optional[DataClassification],
    exposure_inbound: bool,
) -> List[EnvironmentType]:
    """
    Computes the intersection of data classification allowances and exposure allowances.
    """
    if classification == DataClassification.PUBLIC:
        class_allowed = {EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION}
    elif classification in (DataClassification.PRIVATE, DataClassification.CONFIDENTIAL):
        class_allowed = {EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION}
    elif classification == DataClassification.HIGHLY_CONFIDENTIAL:
        class_allowed = {EnvironmentType.PRODUCTION}
    else:
        class_allowed = {EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION}

    if exposure_inbound:
        exposure_allowed = {EnvironmentType.PRODUCTION}
    else:
        exposure_allowed = {EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION}

    intersection = class_allowed.intersection(exposure_allowed)
    order = [EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION]
    return [t for t in order if t in intersection]

def determine_approval_path(
    env_type: EnvironmentType,
    exposure_inbound: bool,
    uses_genai: bool,
) -> Tuple[ApprovalPath, str]:
    """
    Evaluates approval routing path (AUTO, MANUAL, CAR) and guidance message.
    """
    if env_type in (EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION):
        path = ApprovalPath.AUTO
        guidance = (
            "After PM & Director approval, L1 & L2 are auto-approved via the "
            "Procurement Cart - no manual approval needed."
        )
    elif env_type == EnvironmentType.PRODUCTION and not uses_genai:
        path = ApprovalPath.MANUAL
        guidance = (
            "After PM & Director approval, L1 & L2 require manual approval; "
            "expect additional review time."
        )
    elif env_type == EnvironmentType.PRODUCTION and uses_genai:
        path = ApprovalPath.CAR
        guidance = (
            "A CAR approval RITM is required first: complete the CAR approvals via the "
            "CAR article (validation 7-10 days: 1C DevSpace 2-3 days + Security & Architecture "
            "review min 5 days) and share the CAR RITM with this request; then PM & Director, then Manual L1 & L2."
        )
    else:
        path = ApprovalPath.MANUAL
        guidance = "Requires standard PM, Director, and L1/L2 approval."

    return path, guidance

def validate_vpn_access(csp: CSPType, requested_vpn: bool) -> Tuple[bool, bool, str]:
    """
    GCP: VPN is not offered (auto-set to No).
    AWS / Azure: VPN is optional (extra cost note).
    """
    if csp == CSPType.GCP:
        return True, False, "GCP Cloud Orchestration does not offer client VPN. VPN access has been set to No."
    return True, requested_vpn, "VPN access configured (additional cloud network gateway cost applies)."
