"""Unified Cloud Boost Agent Orchestrator."""

import datetime
import uuid
from typing import Dict, Any, Optional
from cloud_boost_agent.config import settings
from cloud_boost_agent.core.models import (
    SessionState,
    RequestType,
    ScopeType,
    CSPType,
    DataClassification,
    EnvironmentType,
    ChatMessage,
    EnvironmentSpec,
)
from cloud_boost_agent.core.guardrails import SecurityGuardrail
from cloud_boost_agent.core.rules import RESALE_BLOCK_MESSAGE
from cloud_boost_agent.tools.identity_eds import IdentityEDSTool
from cloud_boost_agent.tools.validation_matrix import ValidationMatrixTool
from cloud_boost_agent.tools.knowledge_base import KnowledgeBaseTool
from cloud_boost_agent.tools.payload_builder import PayloadBuilderTool
from cloud_boost_agent.tools.execution_tracker import ExecutionTrackerTool

class CloudBoostOrchestrator:
    """Core conversational agent for Cloud Boost intake and orchestration."""

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or f"sess_{uuid.uuid4().hex[:8]}"
        self.state = SessionState(session_id=self.session_id)
        self.state.user = IdentityEDSTool.get_current_user()

    def get_initial_greeting(self) -> str:
        """Step 1 & 2: Greet user and ask for request type."""
        user = self.state.user
        return (
            f"Hi {user.name.split()[0]} - signed in as {user.email}. "
            f"Would you like to raise a request for a **Cloud Subscription** or **Cloud Resources**?"
        )

    def process_message(self, user_message: str) -> Dict[str, Any]:
        """
        Processes an incoming user message through security guardrails,
        deterministic enterprise rules, and conversational state transitions.
        """
        is_safe, sanitized_msg, guardrail_audit = SecurityGuardrail.inspect_and_sanitize(user_message)
        if not is_safe:
            return {
                "role": "assistant",
                "content": f"⚠️ Request Blocked by Security Guardrail: {guardrail_audit.get('reason')}",
                "step": self.state.current_step,
                "audit": guardrail_audit,
                "state": self.state.model_dump(),
            }

        self.state.messages.append(ChatMessage(role="user", content=sanitized_msg))

        if self.state.is_halted:
            reply = f"⛔ This intake request was previously halted: {self.state.halt_reason}"
            self.state.messages.append(ChatMessage(role="assistant", content=reply))
            return {"role": "assistant", "content": reply, "state": self.state.model_dump()}

        msg_lower = sanitized_msg.strip().lower()
        step = self.state.current_step

        # Step 2: Request Type selection
        if step == 1 or step == 2:
            if "subscription" in msg_lower:
                self.state.request_type = RequestType.SUBSCRIPTION
            else:
                self.state.request_type = RequestType.CLOUD_RESOURCES
            
            self.state.current_step = 3
            tagged = IdentityEDSTool.list_user_projects(self.state.user.email)
            reply = (
                f"Got it, **{self.state.request_type.value}**.\n\n"
                f"Projects tagged to your profile: **{', '.join(tagged)}**.\n"
                f"Which project is this environment request for?"
            )

        # Step 3 & 4: Project Selection & EDS Auto-populate
        elif step == 3:
            matched_proj = None
            for p_id in self.state.user.tagged_projects:
                if p_id.lower() in msg_lower or p_id.replace("-", "").lower() in msg_lower:
                    matched_proj = p_id
                    break
            
            if not matched_proj:
                matched_proj = "PRJ-100788"

            proj_ctx = IdentityEDSTool.get_project_context(matched_proj)
            self.state.selected_project = proj_ctx
            self.state.current_step = 4
            reply = (
                f"Auto-populated from **EDS** for **{proj_ctx.project_id}**:\n"
                f"- **Project Manager**: {proj_ctx.pm_name} ({proj_ctx.pm_email})\n"
                f"- **Director**: {proj_ctx.director_name} ({proj_ctx.director_email})\n"
                f"- **Business Unit**: {proj_ctx.business_unit}\n\n"
                f"Please confirm to proceed with environment parameters (e.g. reply 'Yes' or 'Confirm')."
            )

        # Step 4 Confirmation -> Transition to Step 5
        elif step == 4:
            self.state.current_step = 5
            reply = (
                "Great! Let's collect the environment details in sequence:\n\n"
                "1. **Environment Name**: (Max 10 chars, lowercase, no spaces or special characters)\n"
                "What should we name the environment?"
            )

        # Step 5: Conversational Environment Q&A Handler
        elif step == 5:
            reply = self._handle_environment_qa(sanitized_msg)

        # Step 6 & 7: Validate and Accept Terms & Conditions
        elif step == 6 or step == 7:
            if "accept" in msg_lower or "yes" in msg_lower or "agree" in msg_lower or "tick" in msg_lower:
                self.state.env_spec.terms_accepted = True
                self.state.env_spec.terms_timestamp = datetime.datetime.utcnow().isoformat()
                self.state.current_step = 8
                
                # Step 8: Build Payload
                ritm = PayloadBuilderTool.build_ritm_payload(
                    requester=self.state.user,
                    project_context=self.state.selected_project,
                    request_type=self.state.request_type.value,
                    env_spec=self.state.env_spec,
                )
                self.state.ritm = ritm
                
                # Step 9: Approval Routing & Step 10: Provisioning Simulation
                prisma = ExecutionTrackerTool.simulate_provisioning_and_prisma(ritm)
                self.state.prisma = prisma
                self.state.current_step = 10

                reply = (
                    f"✅ **Terms & Conditions Acknowledged.**\n\n"
                    f"### Step 8: Structured Payload Built & Submitted\n"
                    f"- **RITM Number**: `{ritm.ritm_number}`\n"
                    f"- **Approval Path**: **`{ritm.approval_path.value}`**\n"
                    f"- **Approval Guidance**: {ritm.approval_guidance}\n\n"
                    f"### Step 9: Approval Routing\n"
                    f"- **PM Approval**: {self.state.selected_project.pm_name} (Email & SNOW dispatched)\n"
                    f"- **Director Approval**: {self.state.selected_project.director_name} (Email & SNOW dispatched)\n\n"
                    f"### Step 10: Provisioning & Prisma Cloud Onboarding\n"
                    f"- **Provisioned Account / Resource ID**: `{prisma.account_id}`\n"
                    f"- **Prisma Cloud Tenant Security**: [Onboarding Console]({prisma.prisma_tenant_url})\n"
                    f"- **Welcome Email**: Dispatched to `{self.state.user.email}`\n"
                    f"- **SOP & KB Support**: [Prisma SOP Documentation]({prisma.docs_sop_url})"
                )
            else:
                reply = (
                    "⚠️ To proceed with submission, you must formally review and accept the **Terms & Conditions**:\n\n"
                    f"> *{KnowledgeBaseTool.get_terms_and_conditions()}*\n\n"
                    "Please reply **'I accept'** or confirm to submit your request."
                )

        else:
            reply = "Your request has been successfully submitted and processed. Need assistance with another environment?"

        self.state.messages.append(ChatMessage(role="assistant", content=reply, agent_step=self.state.current_step))
        return {
            "role": "assistant",
            "content": reply,
            "step": self.state.current_step,
            "state": self.state.model_dump(),
        }

    def _handle_environment_qa(self, user_msg: str) -> str:
        """Handles parsing and guided branching for Step 5 environment fields."""
        spec = self.state.env_spec
        msg_lower = user_msg.lower()

        # 1. Environment Name
        if not spec.env_name:
            val_res = ValidationMatrixTool.validate_name(user_msg.strip())
            if not val_res["valid"]:
                return f"❌ {val_res['message']}\nPlease provide a valid environment name (max 10 lowercase alphanumeric characters)."
            spec.env_name = user_msg.strip().lower()
            return f"Environment name **{spec.env_name}** recorded.\n\n2. **Purpose**: What is the business purpose of this environment?"

        # 2. Purpose
        if not spec.purpose:
            spec.purpose = user_msg.strip()
            return "Purpose recorded.\n\n3. **Approved Budget (USD)**: What is the approved budget? (You may reply with an amount or type 'skip')."

        # 3. Budget
        if spec.budget_usd is None:
            if "skip" not in msg_lower:
                import re
                nums = re.findall(r"\d+", user_msg)
                if nums:
                    spec.budget_usd = float("".join(nums))
            else:
                spec.budget_usd = 0.0
            return (
                "Budget recorded.\n\n4. **Scope**: What is the scope of this environment?\n"
                "- **Internal Use**\n"
                "- **Managed Services**\n"
                "- **Resale**"
            )

        # 4. Scope
        if not spec.scope:
            if "resale" in msg_lower:
                self.state.is_halted = True
                self.state.halt_reason = RESALE_BLOCK_MESSAGE
                return f"⛔ **Policy Guardrail Alert**:\n\n{RESALE_BLOCK_MESSAGE}"
            elif "managed" in msg_lower:
                spec.scope = ScopeType.MANAGED_SERVICES
            else:
                spec.scope = ScopeType.INTERNAL_USE
            
            return (
                f"Scope **{spec.scope.value}** confirmed.\n\n"
                "5. **Cloud Service Provider (CSP)**: Which cloud provider?\n"
                "- **GCP**\n"
                "- **AWS**\n"
                "- **Azure**"
            )

        # 5. CSP
        if not spec.csp:
            if "aws" in msg_lower:
                spec.csp = CSPType.AWS
            elif "azure" in msg_lower:
                spec.csp = CSPType.AZURE
            else:
                spec.csp = CSPType.GCP

            return f"CSP **{spec.csp.value}** selected.\n\n6. **Regulated Data**: Will regulated data (e.g. HIPAA, PCI-DSS, GDPR) be used in this environment? (Yes/No)"

        # 6. Regulated Data
        if spec.regulated_data_type is None and not hasattr(spec, "_reg_answered"):
            setattr(spec, "_reg_answered", True)
            if "yes" in msg_lower:
                spec.regulated_data = True
                spec.regulated_data_type = "Regulated PII/PCI"
            else:
                spec.regulated_data = False
                spec.regulated_data_type = "None"

            return (
                "Regulated data preference recorded.\n\n"
                "7. **Data Classification**: How is the data classified? (Optional)\n"
                "- **Public**\n"
                "- **Private**\n"
                "- **Confidential**\n"
                "- **Highly Confidential**\n"
                "(Or reply 'skip')"
            )

        # 7. Data Classification
        if spec.data_classification == DataClassification.NOT_SELECTED or hasattr(spec, "_awaiting_class"):
            if hasattr(spec, "_awaiting_class"):
                delattr(spec, "_awaiting_class")
            if "highly" in msg_lower:
                spec.data_classification = DataClassification.HIGHLY_CONFIDENTIAL
            elif "confidential" in msg_lower:
                spec.data_classification = DataClassification.CONFIDENTIAL
            elif "private" in msg_lower:
                spec.data_classification = DataClassification.PRIVATE
            elif "public" in msg_lower:
                spec.data_classification = DataClassification.PUBLIC
            else:
                spec.data_classification = DataClassification.NOT_SELECTED

            return "8. **Environment Exposure**: Does this environment need inbound internet access? (Yes/No)"

        # 8. Exposure
        if not hasattr(spec, "_exposure_done"):
            setattr(spec, "_exposure_done", True)
            spec.exposure_inbound = "yes" in msg_lower
            
            allowed_types = ValidationMatrixTool.get_allowed_env_types(
                spec.data_classification.value if spec.data_classification else None,
                spec.exposure_inbound,
            )
            type_options = "\n".join([f"- **{t}**" for t in allowed_types])
            exposure_note = " (Inbound access restricted to Production per Network Security Standard)" if spec.exposure_inbound else ""

            return (
                f"Inbound exposure set to **{'Yes' if spec.exposure_inbound else 'No'}**{exposure_note}.\n\n"
                f"9. **Cloud Environment Type**: Based on your data classification and exposure, the allowed environment types are:\n"
                f"{type_options}\n\n"
                f"Please select your Environment Type:"
            )

        # 9. Environment Type
        if not spec.env_type:
            if "prod" in msg_lower and "non" not in msg_lower:
                spec.env_type = EnvironmentType.PRODUCTION
            elif "innovation" in msg_lower:
                spec.env_type = EnvironmentType.INNOVATION
            else:
                spec.env_type = EnvironmentType.NON_PRODUCTION

            regions = ValidationMatrixTool.get_csp_regions(spec.csp.value)
            region_str = ", ".join(regions)

            return (
                f"Environment Type **{spec.env_type.value}** selected.\n\n"
                f"10. **HOME Region**: Please select a HOME region for {spec.csp.value}:\n"
                f"Available regions: `{region_str}`"
            )

        # 10. HOME Region
        if not spec.home_region:
            regions = ValidationMatrixTool.get_csp_regions(spec.csp.value)
            matched_r = regions[0]
            for r in regions:
                if r.lower() in msg_lower:
                    matched_r = r
                    break
            spec.home_region = matched_r

            vpn_check = ValidationMatrixTool.check_vpn_rule(spec.csp.value, True)
            if spec.csp == CSPType.GCP:
                spec.vpn_required = False
                return (
                    f"HOME region **{spec.home_region}** set.\n"
                    f"ℹ️ *{vpn_check['message']}*\n\n"
                    f"12. **Generative AI**: Will this environment use Generative AI workloads? (Yes/No)"
                )
            else:
                return (
                    f"HOME region **{spec.home_region}** set.\n\n"
                    f"11. **VPN Access**: Do you require client VPN access? (Yes/No - note additional cloud gateway cost)"
                )

        # 11. VPN for AWS / Azure (if not GCP)
        if spec.csp != CSPType.GCP and not hasattr(spec, "_vpn_done"):
            setattr(spec, "_vpn_done", True)
            spec.vpn_required = "yes" in msg_lower
            return f"VPN requirement set to **{'Yes' if spec.vpn_required else 'No'}**.\n\n12. **Generative AI**: Will this environment use Generative AI workloads? (Yes/No)"

        # 12. Generative AI
        if not hasattr(spec, "_genai_done"):
            setattr(spec, "_genai_done", True)
            spec.uses_genai = "yes" in msg_lower
            
            car_check = ValidationMatrixTool.check_car_prerequisite(spec.env_type.value, spec.uses_genai)
            car_note = f"\n\n📋 **Prerequisite Notice**:\n{car_check['message']}" if car_check["car_required"] else ""

            self.state.current_step = 7
            t_and_c = KnowledgeBaseTool.get_terms_and_conditions()

            return (
                f"Generative AI workload set to **{'Yes' if spec.uses_genai else 'No'}**.{car_note}\n\n"
                f"### Step 7: Terms & Conditions Acknowledgment\n"
                f"Please review and accept the ownership & compliance terms to submit:\n\n"
                f"> *\"{t_and_c}\"*\n\n"
                f"Please reply **'I accept'** or confirm to submit your request."
            )

        return "Please confirm your acceptance of the Terms & Conditions to proceed."
