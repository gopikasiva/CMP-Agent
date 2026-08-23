"""Unit tests for enterprise validation rules and matrix intersections."""

import unittest
from cloud_boost_agent.core.models import (
    DataClassification,
    EnvironmentType,
    CSPType,
    ApprovalPath,
)
from cloud_boost_agent.core.rules import (
    validate_environment_name,
    get_allowed_environment_types,
    determine_approval_path,
    validate_vpn_access,
    RESALE_BLOCK_MESSAGE,
)

class TestCloudBoostRules(unittest.TestCase):

    def test_naming_rules(self):
        # Valid names (max 10 chars, lowercase alphanumeric)
        self.assertTrue(validate_environment_name("insdev01")[0])
        self.assertTrue(validate_environment_name("bnkprod02")[0])

        # Invalid names
        self.assertFalse(validate_environment_name("toolongenvironmentname")[0])
        self.assertFalse(validate_environment_name("ins-dev-01")[0])
        self.assertFalse(validate_environment_name("INSDEV01")[0])
        self.assertFalse(validate_environment_name("ins dev")[0])

    def test_matrix_intersection(self):
        # Public + No Inbound -> Prod, Non-Prod, Innovation
        types = get_allowed_environment_types(DataClassification.PUBLIC, False)
        self.assertEqual(types, [EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION, EnvironmentType.INNOVATION])

        # Confidential + No Inbound -> Prod, Non-Prod
        types = get_allowed_environment_types(DataClassification.CONFIDENTIAL, False)
        self.assertEqual(types, [EnvironmentType.PRODUCTION, EnvironmentType.NON_PRODUCTION])

        # Highly Confidential -> Prod only
        types = get_allowed_environment_types(DataClassification.HIGHLY_CONFIDENTIAL, False)
        self.assertEqual(types, [EnvironmentType.PRODUCTION])

        # Inbound Exposure = Yes -> Prod only
        types = get_allowed_environment_types(DataClassification.PUBLIC, True)
        self.assertEqual(types, [EnvironmentType.PRODUCTION])

    def test_approval_routing(self):
        # Non-Prod -> AUTO
        path, _ = determine_approval_path(EnvironmentType.NON_PRODUCTION, False, False)
        self.assertEqual(path, ApprovalPath.AUTO)

        # Prod without GenAI -> MANUAL
        path, _ = determine_approval_path(EnvironmentType.PRODUCTION, False, False)
        self.assertEqual(path, ApprovalPath.MANUAL)

        # Prod with GenAI -> CAR
        path, _ = determine_approval_path(EnvironmentType.PRODUCTION, False, True)
        self.assertEqual(path, ApprovalPath.CAR)

    def test_gcp_vpn_rule(self):
        _, vpn_val, msg = validate_vpn_access(CSPType.GCP, True)
        self.assertFalse(vpn_val)

if __name__ == "__main__":
    unittest.main()
