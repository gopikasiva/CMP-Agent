"""Integration test for the 10-step intake flow."""

import unittest
from cloud_boost_agent.agent.orchestrator import CloudBoostOrchestrator
from cloud_boost_agent.core.models import ApprovalPath

class TestIntakeFlow(unittest.TestCase):

    def test_full_conversational_intake(self):
        orchestrator = CloudBoostOrchestrator(session_id="test_flow")
        
        # Step 2: Choose Request Type
        res = orchestrator.process_message("Subscription")
        self.assertEqual(orchestrator.state.current_step, 3)

        # Step 3: Select Project
        res = orchestrator.process_message("PRJ-100788")
        self.assertEqual(orchestrator.state.current_step, 4)
        self.assertEqual(orchestrator.state.selected_project.pm_name, "Arun Mehta")

        # Step 4: Confirm EDS
        res = orchestrator.process_message("Confirm")
        self.assertEqual(orchestrator.state.current_step, 5)

        # Step 5 Q1: Name
        res = orchestrator.process_message("claimsdev")
        # Step 5 Q2: Purpose
        res = orchestrator.process_message("Development and integration testing")
        # Step 5 Q3: Budget
        res = orchestrator.process_message("5000")
        # Step 5 Q4: Scope
        res = orchestrator.process_message("Internal Use")
        # Step 5 Q5: CSP
        res = orchestrator.process_message("GCP")
        # Step 5 Q6: Regulated Data
        res = orchestrator.process_message("No")
        # Step 5 Q7: Data Classification
        res = orchestrator.process_message("Public")
        # Step 5 Q8: Exposure
        res = orchestrator.process_message("No")
        # Step 5 Q9: Env Type
        res = orchestrator.process_message("Non-Production")
        # Step 5 Q10: HOME Region
        res = orchestrator.process_message("us-central1")
        # Step 5 Q12: GenAI
        res = orchestrator.process_message("No")
        self.assertEqual(orchestrator.state.current_step, 7)

        # Step 7: Accept Terms & Conditions
        res = orchestrator.process_message("I accept")
        self.assertEqual(orchestrator.state.current_step, 10)
        self.assertIsNotNone(orchestrator.state.ritm)
        self.assertEqual(orchestrator.state.ritm.approval_path, ApprovalPath.AUTO)
        self.assertIsNotNone(orchestrator.state.prisma)

if __name__ == "__main__":
    unittest.main()
