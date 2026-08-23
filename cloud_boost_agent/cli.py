"""Interactive Terminal CLI for Cloud Boost Agent."""

import sys
from cloud_boost_agent.agent.orchestrator import CloudBoostOrchestrator

def main():
    print("=" * 65)
    print("⚡ Cognizant Cloud Boost Agent - Interactive Terminal CLI")
    print("=" * 65)
    
    orchestrator = CloudBoostOrchestrator()
    print(f"\nAgent: {orchestrator.get_initial_greeting()}\n")
    
    while True:
        try:
            user_input = input("You > ").strip()
            if not user_input:
                continue
            if user_input.lower() in ("exit", "quit", "q"):
                print("\nExiting Cloud Boost Agent CLI. Goodbye!")
                break
            
            response = orchestrator.process_message(user_input)
            print(f"\nAgent (Step {response.get('step')}): {response.get('content')}\n")
            
            if orchestrator.state.current_step == 10 and orchestrator.state.ritm:
                print("-" * 65)
                print("📋 Generated ServiceNow RITM Number:", orchestrator.state.ritm.ritm_number)
                print("🎯 Approval Route Path:", orchestrator.state.ritm.approval_path.value)
                print("🔒 Prisma Onboarding ID:", orchestrator.state.prisma.account_id if orchestrator.state.prisma else "N/A")
                print("-" * 65)
                print("\nSession completed. Start another request or type 'exit'.")
                break
                
        except (KeyboardInterrupt, EOFError):
            print("\nSession aborted.")
            break

if __name__ == "__main__":
    main()
