"""ServiceNow Cloud Boost RITM Payload Builder Tool."""

import uuid
import datetime
from cloud_boost_agent.core.models import (
    UserIdentity,
    ProjectContext,
    EnvironmentSpec,
    RITMPayload,
)
from cloud_boost_agent.core.rules import determine_approval_path

class PayloadBuilderTool:
    """Builds valid, structured ServiceNow RITM payload objects."""

    @staticmethod
    def build_ritm_payload(
        requester: UserIdentity,
        project_context: ProjectContext,
        request_type: str,
        env_spec: EnvironmentSpec,
    ) -> RITMPayload:
        """Constructs the canonical RITM record payload."""
        now = datetime.datetime.utcnow()
        ritm_number = f"RITM{now.strftime('%Y%m')}{uuid.uuid4().hex[:5].upper()}"
        sys_id = f"sys_{uuid.uuid4().hex}"

        approval_path, guidance = determine_approval_path(
            env_type=env_spec.env_type,
            exposure_inbound=env_spec.exposure_inbound,
            uses_genai=env_spec.uses_genai,
        )

        if env_spec.terms_accepted and not env_spec.terms_timestamp:
            env_spec.terms_timestamp = now.isoformat()

        payload = RITMPayload(
            ritm_number=ritm_number,
            created_at=now.isoformat(),
            requester=requester,
            project_context=project_context,
            request_type=request_type,
            environment_spec=env_spec,
            approval_path=approval_path,
            approval_guidance=guidance,
            status="Submitted - Pending Approvals",
            sys_id=sys_id,
        )
        return payload
