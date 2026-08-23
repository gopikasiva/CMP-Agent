"""Example Python Client script for interacting with Cloud Boost Agent REST API."""

import requests
import json

BASE_URL = "http://localhost:8000"

def run_example():
    session_id = "test_client_001"
    
    # 1. Reset / Initialize intake
    print("--- 1. Initializing Session ---")
    resp = requests.post(f"{BASE_URL}/api/v1/intake/reset", json={"session_id": session_id})
    print(resp.json()["greeting"])

    # 2. Conversational turns
    turns = [
        "Subscription",
        "PRJ-100788",
        "Confirm",
        "insclaim01",
        "Automated insurance claims triage backend",
        "10000",
        "Internal Use",
        "GCP",
        "No",
        "Confidential",
        "No",
        "Non-Production",
        "us-central1",
        "No",
        "I accept",
    ]

    for user_msg in turns:
        print(f"\nUser: {user_msg}")
        chat_resp = requests.post(
            f"{BASE_URL}/api/v1/intake/chat",
            json={"session_id": session_id, "message": user_msg}
        ).json()
        print(f"Agent (Step {chat_resp.get('step')}):\n{chat_resp.get('content')}")

    # 3. Fetch final state
    state = requests.get(f"{BASE_URL}/api/v1/intake/state/{session_id}").json()
    print("\n--- Final Generated ServiceNow RITM Payload ---")
    print(json.dumps(state.get("ritm"), indent=2))

if __name__ == "__main__":
    run_example()
