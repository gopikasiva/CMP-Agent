# Cognizant Cloud Boost | Conversational Agent Orchestrator Backend Template

A production-ready Python backend starter template for **Cognizant Cloud Boost (Cloud Orchestration)**, powered by Google Cloud Vertex AI (Gemini 3.1 Pro & Gemini 3.6 Flash).

This template provides a modular, low-latency, and deterministic conversational intake engine that replaces manual ServiceNow (SNOW) catalog form-filling with a guided agent workflow across **Google Cloud, AWS, and Microsoft Azure**.

---

## 1. Architecture Overview

The backend uses the **Unified Agent + Tool Pattern**: a core orchestrator (Gemini 3.1 Pro & 3.6 Flash) equipped with 5 specialized deterministic Python toolkits.

```
                                  +---------------------------------------+
                                  |   Enterprise User (SSO: Priya Nair)   |
                                  +-------------------+-------------------+
                                                      |
                                                      v
                                  +---------------------------------------+
                                  |   FastAPI REST API / Webhook Layer    |
                                  +-------------------+-------------------+
                                                      |
                                                      v
                                  +---------------------------------------+
                                  |      Security Guardrail Shield        |
                                  |    (PII & Prompt Injection Check)     |
                                  +-------------------+-------------------+
                                                      |
                                                      v
                                  +---------------------------------------+
                                  |    Cloud Boost Master Orchestrator    |
                                  |      (Gemini 3.1 Pro & 3.6 Flash)     |
                                  +---+---------------+---------------+---+
                                      |               |               |
            +-------------------------+               |               +-------------------------+
            |                                         |                                         |
            v                                         v                                         v
+------------------------+               +------------------------+               +------------------------+
|  Identity & EDS Tool   |               |   Validation Matrix    |               |  Payload & Execution   |
|  - SSO Token Decode    |               |   - Naming Regex       |               |  - ServiceNow RITMs    |
|  - Project Discovery   |               |   - Matrix Intersect   |               |  - AUTO / MANUAL / CAR |
|  - PM / Director / BU  |               |   - Resale Policy Stop |               |  - Prisma Onboarding   |
+------------------------+               +------------------------+               +------------------------+
```

---

## 2. 10-Step Conversational Intake Lifecycle

| Step | Stage | Tool / Handler | Functionality |
| :--- | :--- | :--- | :--- |
| **1** | **Authenticate & Greet** | `IdentityEDSTool` | SSO identifies user (Name, Email ID, Associate ID). |
| **2** | **Choose Request Type** | `CloudBoostOrchestrator` | Captures *Cloud Subscription* vs. *Cloud Resources*. |
| **3** | **Select Project** | `IdentityEDSTool` | Lists tagged projects (e.g. `PRJ-100420`, `PRJ-100788`, `PRJ-101344`). |
| **4** | **Auto-Populate Context** | `IdentityEDSTool` | Fetches PM, Director, and Business Unit from EDS for user confirmation. |
| **5** | **Collect Details** | `CloudBoostOrchestrator` | Dynamic 13-question sequence (Name, Purpose, Budget, Scope, CSP, Regulated, Classification, Exposure, Type, Region, VPN, GenAI). |
| **6** | **Validate** | `ValidationMatrixTool` | Enforces naming (`^[a-z0-9]{1,10}$`), Resale blocker, Classification $\cap$ Exposure intersection. |
| **7** | **Accept T&C** | `KnowledgeBaseTool` | Mandates acknowledgment of ownership and compliance terms. |
| **8** | **Build & Submit Payload** | `PayloadBuilderTool` | Generates structured ServiceNow RITM JSON payload. |
| **9** | **Approval Routing** | `ExecutionTrackerTool` | Routes to **`AUTO`** (Procurement Cart), **`MANUAL`** (L1/L2 Review), or **`CAR`** (7-10 day security review). |
| **10** | **Provisioning & Closure** | `ExecutionTrackerTool` | Issues Account ID and triggers mandatory **Prisma Cloud** onboarding. |

---

## 3. Directory Structure

```
cloud-boost-agent-template/
├── pyproject.toml                     # Dependencies & package metadata
├── requirements.txt                   # Standard pip requirements
├── .env.example                       # Environment variables template
├── Dockerfile                         # Container definition
├── docker-compose.yml                 # Local container orchestration
├── README.md                          # Customer documentation
├── cloud_boost_agent/
│   ├── __init__.py
│   ├── config.py                      # Settings & environment parser
│   ├── cli.py                         # Interactive terminal CLI tool
│   ├── core/
│   │   ├── __init__.py
│   │   ├── models.py                  # Pydantic schemas (RITM, State, Users)
│   │   ├── rules.py                   # Pure Python matrix intersection rules
│   │   └── guardrails.py              # Prompt sanitization & PII redaction
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── identity_eds.py            # SSO decode & EDS adapter
│   │   ├── validation_matrix.py       # Enterprise policy & region validator
│   │   ├── knowledge_base.py          # CAR guidelines & SOP knowledge
│   │   ├── payload_builder.py         # ServiceNow RITM payload builder
│   │   └── execution_tracker.py       # Approval routing & Prisma adapter
│   ├── agent/
│   │   ├── __init__.py
│   │   └── orchestrator.py            # Main conversational state machine
│   └── api/
│       ├── __init__.py
│       └── server.py                  # FastAPI REST endpoints
├── tests/
│   ├── test_rules.py                  # Unit tests for policy & matrix logic
│   └── test_flow.py                   # Integration tests for 10-step intake
└── examples/
    ├── example_client.py              # Sample Python REST API client script
    └── sample_ritm_payload.json       # Example canonical ServiceNow RITM object
```

---

## 4. Quickstart Guide

### Prerequisites
- Python 3.10+
- Google Cloud Project with Vertex AI API enabled
- Application Default Credentials (`gcloud auth application-default login`)

### Local Setup
```bash
# 1. Clone repository and navigate to folder
cd cloud-boost-agent-template

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
```

### Option A: Run the Interactive Terminal CLI
Test the guided conversational flow immediately in your terminal:
```bash
python -m cloud_boost_agent.cli
```

### Option B: Start the REST API Server
```bash
uvicorn cloud_boost_agent.api.server:app --host 0.0.0.0 --port 8000 --reload
```
- **API Documentation (Swagger UI)**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`

### Option C: Run via Docker Compose
```bash
docker-compose up --build
```

---

## 5. REST API Reference

### `POST /api/v1/intake/chat`
Processes a conversational user message and advances the state machine.
```json
{
  "session_id": "session_123",
  "message": "Subscription"
}
```

### `POST /api/v1/intake/reset`
Resets the session state and returns the authenticated user greeting.
```json
{
  "session_id": "session_123"
}
```

### `GET /api/v1/intake/state/{session_id}`
Retrieves the complete session state including captured specs and generated RITM.

### `POST /api/v1/intake/validate`
Directly evaluates the validation matrix without conversational state.
```json
{
  "env_name": "claimsdev",
  "data_classification": "Confidential",
  "exposure_inbound": false,
  "csp": "GCP"
}
```

---

## 6. How to Wire Real Enterprise Integrations

1. **Enterprise Data Store (EDS)**:
   - Edit `cloud_boost_agent/tools/identity_eds.py` and replace `EDS_DATABASE` lookups with HTTP calls to your EDS API endpoint.
2. **ServiceNow (Cloud Boost RITM Table)**:
   - In `cloud_boost_agent/tools/payload_builder.py`, attach your ServiceNow Table API endpoint (`/api/now/table/sc_req_item`) to dispatch `RITMPayload` directly into ServiceNow upon Step 8 completion.
3. **Prisma Cloud Onboarding**:
   - In `cloud_boost_agent/tools/execution_tracker.py`, invoke the Prisma Cloud API (`POST /cloud/name`) to automatically register newly provisioned subscriptions.

---

## 7. Running Unit Tests

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```
