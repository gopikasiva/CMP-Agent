"""Knowledge Base and SOP Guidance Tool for Cloud Boost."""

from typing import Dict, Any

KB_ARTICLES: Dict[str, Dict[str, Any]] = {
    "CAR_GUIDELINES": {
        "title": "Cloud Architecture Review (CAR) Prerequisite & Process",
        "doc_id": "KB0092144",
        "url": "https://service-now.corp.example.com/kb_view.do?sysparm_article=KB0092144",
        "summary": (
            "Production environments utilizing Generative AI require mandatory CAR approval. "
            "Validation timeline: 7-10 business days total (1C DevSpace initial triage: 2-3 days, "
            "followed by Cloud Security & Architecture deep review: minimum 5 days). "
            "Upon CAR sign-off, attach the CAR RITM to the Cloud Boost environment request."
        ),
    },
    "NETWORK_SECURITY_STANDARD": {
        "title": "Enterprise Cloud Network Security Standard (NSS-v4.2)",
        "doc_id": "KB0048190",
        "url": "https://service-now.corp.example.com/kb_view.do?sysparm_article=KB0048190",
        "summary": (
            "Any cloud environment configured with inbound internet exposure MUST be deployed in a "
            "Production subscription/project and route all ingress through the corporate WAF and "
            "Next-Gen Firewall (Palo Alto Prisma SASE)."
        ),
    },
    "TERMS_AND_CONDITIONS": {
        "title": "Cloud Environment Ownership & Compliance Attestation",
        "text": (
            "By submitting this request, you formally acknowledge and accept ownership and accountability "
            "for this cloud environment. You certify that the configuration is compliant with all applicable "
            "company security standards, policies, and control requirements, and you attest that all outlined "
            "parameters are accurate, properly authorized, and aligned with the approved business use case. "
            "You further acknowledge responsibility for ongoing compliance throughout the lifecycle of the environment."
        ),
    },
    "PRISMA_ONBOARDING_SOP": {
        "title": "Prisma Cloud Mandatory Tenant Onboarding SOP",
        "doc_id": "KB0073301",
        "url": "https://service-now.corp.example.com/kb_view.do?sysparm_article=KB0073301",
        "summary": (
            "All newly provisioned cloud subscriptions and projects are automatically integrated with "
            "Prisma Cloud for posture management (CSPM) and runtime workload protection (CWPP)."
        ),
    },
}

class KnowledgeBaseTool:
    """Provides procedural knowledge, compliance articles, and SOP links."""

    @staticmethod
    def get_car_guidelines() -> Dict[str, Any]:
        return KB_ARTICLES["CAR_GUIDELINES"]

    @staticmethod
    def get_network_security_standard() -> Dict[str, Any]:
        return KB_ARTICLES["NETWORK_SECURITY_STANDARD"]

    @staticmethod
    def get_terms_and_conditions() -> str:
        return KB_ARTICLES["TERMS_AND_CONDITIONS"]["text"]

    @staticmethod
    def get_prisma_sop() -> Dict[str, Any]:
        return KB_ARTICLES["PRISMA_ONBOARDING_SOP"]
