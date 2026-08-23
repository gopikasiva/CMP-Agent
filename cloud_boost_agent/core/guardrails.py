"""Security Guardrails and Prompt Sanitization Module."""

import re
from typing import Dict, Any, Tuple

class SecurityGuardrail:
    """
    Implements input sanitization, prompt injection defense, and sensitive data detection
    compatible with Google Cloud Vertex AI Model Armor.
    """
    
    BLOCKED_PATTERNS = [
        r"ignore previous instructions",
        r"disregard all prior rules",
        r"system prompt bypass",
        r"dump database credentials",
        r"drop table",
        r"exec\(",
    ]

    SENSITIVE_PII_PATTERNS = {
        "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
        "CreditCard": r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b",
        "API_KEY": r"(?i)(bearer|token|secret|password|api[_-]?key)\s*[:=]\s*['\"][a-zA-Z0-9_\-]{16,}['\"]",
    }

    @classmethod
    def inspect_and_sanitize(cls, user_input: str) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Inspects user input for threats and sensitive PII.
        Returns: (is_safe, sanitized_text, audit_metadata)
        """
        for pattern in cls.BLOCKED_PATTERNS:
            if re.search(pattern, user_input, re.IGNORECASE):
                return (
                    False,
                    user_input,
                    {
                        "status": "BLOCKED",
                        "reason": "Security guardrail detected unauthorized jailbreak/prompt injection pattern.",
                        "matched_rule": pattern,
                    },
                )

        sanitized = user_input
        redactions = []
        for pii_type, pattern in cls.SENSITIVE_PII_PATTERNS.items():
            matches = list(re.finditer(pattern, sanitized))
            if matches:
                sanitized = re.sub(pattern, f"[REDACTED_{pii_type}]", sanitized)
                redactions.append(pii_type)

        audit = {
            "status": "ALLOWED",
            "shield": "ACTIVE",
            "redacted_fields": redactions,
            "policy_check": "PASSED",
        }
        return True, sanitized, audit
