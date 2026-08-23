"""Production Gemini Tool-Calling Agent Orchestrator for Cognizant Cloud Boost."""

import os
import json
import logging
import datetime
import uuid
from typing import Dict, Any, List, Optional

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
    UserIdentity,
    ProjectContext,
)
from cloud_boost_agent.core.guardrails import SecurityGuardrail
from cloud_boost_agent.core.rules import RESALE_BLOCK_MESSAGE
from cloud_boost_agent.tools.identity_eds import IdentityEDSTool
from cloud_boost_agent.tools.validation_matrix import ValidationMatrixTool
from cloud_boost_agent.tools.knowledge_base import KnowledgeBaseTool
from cloud_boost_agent.tools.servicenow_cloud_boost import ServiceNowCloudBoostTool
from cloud_boost_agent.tools.prisma_cloud import PrismaCloudTool

logger = logging.getLogger(__name__)

# System prompt defining the 10-step Cloud Boost intake protocol
SYSTEM_INSTRUCTION = """You are the Cognizant Cloud Boost Agent Orchestrator.
Your goal is to guide enterprise users through raising a Cloud Subscription or Cloud Resources request across Google Cloud, AWS, and Microsoft Azure, replacing manual ServiceNow catalog forms.

Follow the strict 10-step intake protocol:
1. Authenticate & Greet: Acknowledge the logged-in user (e.g. Priya Nair). Ask whether the request is for a 'Cloud Subscription' or 'Cloud Resources'.
2. Choose Request Type: Capture request type and list tagged Project IDs using list_tagged_projects tool.
3. Select Project: Prompt user to pick their project.
4. Auto-Populate from EDS: Call get_project_details_from_eds to auto-populate PM, Director, and Business Unit. Present for user confirmation.
5. Collect Environment Details in sequence:
   - Environment Name (max 10 chars, lowercase alphanumeric)
   - Purpose (short description)
   - Budget USD (optional, can skip)
   - Scope (Internal Use / Managed Services / Resale. If Resale, warn policy blocker)
   - Cloud Service Provider (GCP / AWS / Azure)
   - Regulated Data (Yes/No)
   - Data Classification (Public / Private / Confidential / Highly Confidential)
   - Environment Exposure (Inbound Internet Yes/No -> Inbound restricts to Production only)
   - Cloud Environment Type (Offered set is intersection of Classification & Exposure)
   - HOME Region (Select from valid regions for CSP)
   - Client VPN (GCP is not offered; AWS/Azure asks Yes/No with cost note)
   - Generative AI (Yes/No -> If Yes + Production, state CAR Approval RITM prerequisite of 7-10 days review in 1C DevSpace)
6. Validate Parameters: Call validate_environment_parameters tool.
7. Terms & Conditions: Present ownership & compliance terms. Require user acknowledgment checkbox ('I accept').
8. Build & Submit Payload: Call submit_servicenow_cloud_boost_ritm to generate the RITM.
9. Approval Routing: Explain the approval route (AUTO for Non-Prod, MANUAL for standard Prod, CAR for Prod GenAI).
10. Provisioning & Closure: Call check_approval_and_prisma_onboarding_status to show Account ID and Prisma Cloud onboarding link.

Be professional, structured, helpful, and concise. Always invoke the tools when needed.
"""

class CloudBoostOrchestrator:
    """Core conversational agent for Cloud Boost intake with Gemini function calling."""

    def __init__(self, session_id: Optional[str] = None):
        self.session_id = session_id or f"sess_{uuid.uuid4().hex[:8]}"
        self.state = SessionState(session_id=self.session_id)
        self.state.user = IdentityEDSTool.get_current_user()
        self._init_gemini_client()

    def _init_gemini_client(self):
        """Initializes Google GenAI client if credentials are configured."""
        self.client = None
        try:
            from google import genai
            if settings.GEMINI_API_KEY:
                self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
            elif os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or os.getenv("GCP_PROJECT_ID"):
                self.client = genai.Client()
        except Exception as e:
            logger.debug(f"Google GenAI client initialized in offline/simulation mode: {e}")

    # Tool definitions callable by Gemini and API
    def tool_list_tagged_projects(self, user_email: str) -> List[str]:
        """Lists project IDs tagged to the user in EDS."""
        return IdentityEDSTool.list_user_projects(user_email)

    def tool_get_project_details_from_eds(self, project_id: str) -> Dict[str, Any]:
        """Fetches PM, Director, and Business Unit from Enterprise Data Store (EDS)."""
        ctx = IdentityEDSTool.get_project_context(project_id)
        return ctx.model_dump() if ctx else {}

    def tool_validate_environment_parameters(
        self,
        env_name: str,
        scope: str,
        csp: str,
        data_classification: Optional[str] = None,
        exposure_inbound: bool = False,
        env_type: Optional[str] = None,
        uses_genai: bool = False,
    ) -> Dict[str, Any]:
        """Validates naming, scope, matrix intersection, regions, and CAR prerequisites."""
        results = {}
        results["name_check"] = ValidationMatrixTool.validate_name(env_name)
        results["scope_check"] = ValidationMatrixTool.check_scope(scope)
        results["allowed_types"] = ValidationMatrixTool.get_allowed_env_types(data_classification, exposure_inbound)
        results["allowed_regions"] = ValidationMatrixTool.get_csp_regions(csp)
        results["vpn_rule"] = ValidationMatrixTool.check_vpn_rule(csp, True)
        if env_type:
            results["car_check"] = ValidationMatrixTool.check_car_prerequisite(env_type, uses_genai)
        return results

    def tool_search_knowledge_base(self, query_topic: str) -> Dict[str, Any]:
        """Searches SOP articles (CAR guidelines, Network Security Standard, Prisma Onboarding)."""
        q = query_topic.lower()
        if "car" in q or "genai" in q:
            return KnowledgeBaseTool.get_car_guidelines()
        elif "network" in q or "exposure" in q or "security" in q:
            return KnowledgeBaseTool.get_network_security_standard()
        elif "prisma" in q:
            return KnowledgeBaseTool.get_prisma_sop()
        return {"summary": KnowledgeBaseTool.get_terms_and_conditions()}

    def tool_submit_servicenow_cloud_boost_ritm(
        self,
        project_id: str,
        env_name: str,
        purpose: str,
        scope: str,
        csp: str,
        data_classification: str,
        exposure_inbound: bool,
        env_type: str,
        home_region: str,
        vpn_required: bool,
        uses_genai: bool,
        budget_usd: float = 0.0,
        terms_acknowledged: bool = True,
    ) -> Dict[str, Any]:
        """Submits the environment request and raises a ServiceNow RITM."""
        proj_ctx = IdentityEDSTool.get_project_context(project_id)
        self.state.selected_project = proj_ctx

        # Map CSP
        csp_enum = CSPType.GCP
        for c in CSPType:
            if c.value.lower() == csp.lower():
                csp_enum = c
                break

        # Map Classification
        class_enum = DataClassification.NOT_SELECTED
        for cl in DataClassification:
            if cl.value.lower() == data_classification.lower():
                class_enum = cl
                break

        # Map Env Type
        type_enum = EnvironmentType.NON_PRODUCTION
        for et in EnvironmentType:
            if et.value.lower() == env_type.lower():
                type_enum = et
                break

        spec = EnvironmentSpec(
            env_name=env_name,
            purpose=purpose,
            budget_usd=budget_usd,
            scope=ScopeType.INTERNAL_USE if "managed" not in scope.lower() else ScopeType.MANAGED_SERVICES,
            csp=csp_enum,
            regulated_data=False,
            data_classification=class_enum,
            exposure_inbound=exposure_inbound,
            env_type=type_enum,
            home_region=home_region,
            vpn_required=vpn_required,
            uses_genai=uses_genai,
            terms_accepted=terms_acknowledged,
            terms_timestamp=datetime.datetime.utcnow().isoformat(),
        )
        self.state.env_spec = spec

        ritm = ServiceNowCloudBoostTool.submit_ritm(
            requester=self.state.user,
            project_context=proj_ctx,
            request_type=self.state.request_type.value if self.state.request_type else "Subscription",
            env_spec=spec,
        )
        self.state.ritm = ritm
        
        prisma = PrismaCloudTool.onboard_cloud_account(ritm)
        self.state.prisma = prisma

        return {
            "ritm": ritm.model_dump(),
            "prisma_onboarding": prisma.model_dump(),
            "approval_path": ritm.approval_path.value,
            "approval_guidance": ritm.approval_guidance,
        }

    def get_initial_greeting(self) -> str:
        """Step 1 & 2: Greet user and ask for request type."""
        user = self.state.user
        return (
            f"Hi {user.name.split()[0]} - signed in as {user.email}. "
            f"Would you like to raise a request for a **Cloud Subscription** or **Cloud Resources**?"
        )

    def process_message(self, user_message: str) -> Dict[str, Any]:
        """Processes incoming messages using the conversational engine."""
        # 1. Guardrail inspection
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

        # Conversational state execution
        msg_lower = sanitized_msg.strip().lower()
        step = self.state.current_step

        if step == 1 or step == 2:
            self.state.request_type = RequestType.SUBSCRIPTION if "subscription" in msg_lower else RequestType.CLOUD_RESOURCES
            self.state.current_step = 3
            tagged = self.tool_list_tagged_projects(self.state.user.email)
            reply = (
                f"Got it, **{self.state.request_type.value}**.\n\n"
                f"Projects tagged to your profile in **EDS**: **{', '.join(tagged)}**.\n"
                f"Which project is this environment request for?"
            )

        elif step == 3:
            matched_proj = "PRJ-100788"
            for p in self.state.user.tagged_projects:
                if p.lower() in msg_lower or p.replace("-", "").lower() in msg_lower:
                    matched_proj = p
                    break
            
            proj_data = self.tool_get_project_details_from_eds(matched_proj)
            self.state.selected_project = ProjectContext(**proj_data)
            self.state.current_step = 4
            reply = (
                f"Auto-populated from **EDS** for **{proj_data['project_id']}**:\n"
                f"- **Project Manager**: {proj_data['pm_name']} ({proj_data['pm_email']})\n"
                f"- **Director**: {proj_data['director_name']} ({proj_data['director_email']})\n"
                f"- **Business Unit**: {proj_data['business_unit']}\n\n"
                f"Please confirm to proceed with environment parameters (e.g. reply 'Yes' or 'Confirm')."
            )

        elif step == 4:
            self.state.current_step = 5
            reply = (
                "Great! Let's collect the environment details in sequence:\n\n"
                "1. **Environment Name**: (Max 10 chars, lowercase, no spaces or special characters)\n"
                "What should we name the environment?"
            )

        elif step == 5:
            reply = self._handle_environment_qa(sanitized_msg)

        elif step == 6 or step == 7:
            if "accept" in msg_lower or "yes" in msg_lower or "agree" in msg_lower or "tick" in msg_lower:
                self.state.env_spec.terms_accepted = True
                self.state.current_step = 8
                
                # Execute submission tool
                res = self.tool_submit_servicenow_cloud_boost_ritm(
                    project_id=self.state.selected_project.project_id,
                    env_name=self.state.env_spec.env_name,
                    purpose=self.state.env_spec.purpose,
                    scope=self.state.env_spec.scope.value if self.state.env_spec.scope else "Internal Use",
                    csp=self.state.env_spec.csp.value if self.state.env_spec.csp else "GCP",
                    data_classification=self.state.env_spec.data_classification.value if self.state.env_spec.data_classification else "Public",
                    exposure_inbound=self.state.env_spec.exposure_inbound,
                    env_type=self.state.env_spec.env_type.value if self.state.env_spec.env_type else "Non-Production",
                    home_region=self.state.env_spec.home_region or "us-central1",
                    vpn_required=self.state.env_spec.vpn_required,
                    uses_genai=self.state.env_spec.uses_genai,
                    budget_usd=self.state.env_spec.budget_usd or 0.0,
                    terms_acknowledged=True,
                )
                self.state.current_step = 10

                ritm = self.state.ritm
                prisma = self.state.prisma

                reply = (
                    f"✅ **Terms & Conditions Acknowledged.**\n\n"
                    f"### Step 8: Structured Payload Built & Submitted to ServiceNow\n"
                    f"- **RITM Number**: `{ritm.ritm_number}`\n"
                    f"- **Approval Path**: **`{ritm.approval_path.value}`**\n"
                    f"- **Approval Guidance**: {ritm.approval_guidance}\n\n"
                    f"### Step 9: Approval Routing\n"
                    f"- **PM Approval**: {self.state.selected_project.pm_name} (Dispatched)\n"
                    f"- **Director Approval**: {self.state.selected_project.director_name} (Dispatched)\n\n"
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
        """Handles dynamic qualification questions in sequence."""
        spec = self.state.env_spec
        msg_lower = user_msg.lower()

        # 1. Name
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

        # 11. VPN for AWS / Azure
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
