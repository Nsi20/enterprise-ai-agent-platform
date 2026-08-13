# NEXORA
### Enterprise AI Agent Platform

> A production-oriented architecture for secure, governed, multi-tenant enterprise AI agents.

Nexora is an enterprise AI agent platform designed around a simple principle:

> **An LLM should not have unrestricted access to enterprise data, tools, or business-critical operations.**

Instead of treating an LLM as the entire application, Nexora places the model inside a controlled execution architecture combining:

- Hybrid intent routing
- Deterministic safety guardrails
- RAG knowledge retrieval
- SQL analytics
- Model Context Protocol (MCP) tools
- LangGraph orchestration
- RBAC authorization
- JWT-authoritative multi-tenant data isolation
- Human-in-the-loop escalation
- Audit logging
- Interactive React control plane

The project demonstrates how AI agents can be engineered for **security, governance, controlled tool execution, and enterprise workflows** rather than simple conversational interactions.

---

## 🚀 Why Nexora?

A typical AI application looks like:

```text
User
  ↓
LLM
  ↓
Answer
```

Nexora introduces a controlled execution layer:

```text
                         USER REQUEST
                              │
                              ▼
                     ┌─────────────────┐
                     │ Authentication  │
                     │  Cognito / JWT  │
                     └────────┬────────┘
                              │
                              ▼
                     ┌─────────────────┐
                     │ RequestContext  │
                     │ Tenant + RBAC   │
                     └────────┬────────┘
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
               RBAC Check          Safety Check
                    │                   │
                    └─────────┬─────────┘
                              ▼
                     ┌─────────────────┐
                     │  HYBRID ROUTER  │
                     └────────┬────────┘
                              │
          ┌───────────────────┼───────────────────┐
          ▼                   ▼                   ▼
      RAG SEARCH           SQL DB            MCP TOOLS
       Qdrant            PostgreSQL        External Tools
          │                   │                   │
          └───────────────────┼───────────────────┘
                              ▼
                    HUMAN ESCALATION
                       when required
                              │
                              ▼
                        RESPONSE
```

---

# 🏛️ Architecture

```text
                              REQUEST
                                 │
                                 ▼
                       ┌───────────────────┐
                       │ AWS Cognito / JWT │
                       └─────────┬─────────┘
                                 │
                                 ▼
                       ┌───────────────────┐
                       │  RequestContext   │
                       │ Tenant / User /   │
                       │ Role / Permissions│
                       └─────────┬─────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              ▼                  ▼                  ▼
         ┌──────────┐      ┌──────────┐      ┌────────────┐
         │   RBAC   │      │  Safety  │      │   Audit    │
         │  Engine  │      │  Engine  │      │   Logger   │
         └────┬─────┘      └────┬─────┘      └──────┬─────┘
              │                  │                   │
              └──────────────────┼───────────────────┘
                                 ▼
                      ┌────────────────────┐
                      │  CENTRAL INTENT    │
                      │      ROUTER        │
                      │                    │
                      │ Rule / Semantic /  │
                      │ LLM Fallback       │
                      └─────────┬──────────┘
                                │
             ┌──────────────────┼──────────────────┐
             ▼                  ▼                  ▼
       ┌────────────┐     ┌────────────┐     ┌────────────┐
       │ RAG NODE   │     │  SQL NODE  │     │ MCP NODE   │
       │            │     │            │     │            │
       │   Qdrant   │     │ PostgreSQL │     │ MCP Tools  │
       └─────┬──────┘     └─────┬──────┘     └─────┬──────┘
             │                  │                  │
             └──────────────────┼──────────────────┘
                                ▼
                      ┌────────────────────┐
                      │ HUMAN ESCALATION   │
                      │                    │
                      │ Approval / Reject  │
                      └─────────┬──────────┘
                                │
                                ▼
                           RESPONSE
```

---

# 🧠 Core Architecture

## 1. Hybrid Intent Router

Nexora does not rely exclusively on an LLM to determine what an incoming request should do.

The routing pipeline combines:

```text
Safety Pre-Check
      ↓
Deterministic Rules
      ↓
Semantic Classification
      ↓
LLM Fallback
      ↓
Schema Validation
      ↓
Policy Enforcement
```

The router produces a structured contract:

```json
{
  "target_node": "RAG_SEARCH",
  "confidence": 0.974,
  "reason": "Pattern matched internal document/policy retrieval query.",
  "risk_level": "LOW",
  "requires_human_approval": false
}
```

Supported routing targets:

| Target | Purpose |
| --- | --- |
| `RAG_SEARCH` | Internal policies, documents and knowledge |
| `SQL_DB` | Structured relational data |
| `MCP_TOOLS` | External tools and business actions |
| `HUMAN_ESCALATION` | High-risk or human-required operations |
| `DIRECT_REPLY` | Simple conversational requests |

---

# 🔒 Security & Multi-Tenant Isolation

Nexora follows a strict identity rule:

> **`tenant_id` originates from verified authentication claims, never from request bodies or LLM-generated output.**

### Identity Flow

```text
JWT Bearer Token
       │
       ▼
RequestContext.from_jwt_claims()
       │
       ▼
TenantContext
       │
       ▼
LangGraph AgentState
       │
       ▼
Execution Nodes
```

### Isolation Boundaries

#### Authentication

Tenant identity is established at the authentication boundary.

```text
JWT
 ↓
Verified Claims
 ↓
Immutable RequestContext
```

#### Qdrant

Every vector search applies mandatory tenant and access-level filtering.

```text
tenant_id
+
access_level
```

#### SQL

Tenant-partitioned relational queries are scoped before execution.

The implementation includes table/subquery-level tenant scoping and is designed for PostgreSQL Row Level Security (RLS) as an additional production defense layer.

#### LLM Isolation

The LLM does not control tenant identity.

Even if generated SQL omits tenant filtering, the data access layer applies the authenticated tenant context.

---

# 🛡️ Safety & Human-in-the-Loop Governance

Nexora separates **intent classification** from **authorization and safety enforcement**.

High-risk operations are intercepted before execution.

Examples include:

- Destructive operations
- Record modifications
- Financial operations above the configured threshold
- Administrative privilege changes
- Requests requiring human intervention

### Example

**User:**

```text
Delete employee record 402
```

**Nexora:**

```json
{
  "target_node": "HUMAN_ESCALATION",
  "confidence": 1.0,
  "reason": "Destructive record modification requested — requires manual administrator approval.",
  "risk_level": "CRITICAL",
  "requires_human_approval": true
}
```

The operation is not directly executed.

Instead:

```text
REQUEST
   ↓
SAFETY ENGINE
   ↓
HUMAN ESCALATION
   ↓
PENDING APPROVAL
   ├── APPROVE
   └── REJECT
```

---

# 🔌 MCP Tool Integration

Nexora uses the Model Context Protocol as the controlled integration layer for external tools.

Example tools include:

```text
check_api_status
send_slack_message
create_ticket
```

The MCP layer is subject to:

```text
Authentication
      ↓
RBAC
      ↓
Safety Policy
      ↓
Tool Permission
      ↓
MCP Execution
      ↓
Audit
```

This prevents the LLM from directly gaining unrestricted access to external systems.

---

# 🧩 Agent Orchestration

Nexora uses LangGraph for stateful workflow orchestration.

```text
Request
   ↓
Router
   ↓
AgentState
   │
   ├── RAG Step
   ├── SQL Step
   ├── MCP Step
   ├── Escalation Step
   └── Direct Response
   ↓
Response
```

Identity and tenant information are propagated through the execution state while remaining derived from the authenticated `RequestContext`.

---

# 🖥️ Control Plane

Nexora includes an interactive React control plane for observing and interacting with the platform.

The dashboard provides visibility into:

- Intent routing
- Routing confidence
- Risk classification
- Execution nodes
- Human approval workflows
- Tenant context
- Audit events
- Evaluation metrics

![Nexora Control Plane Dashboard](screenshots/control-plane.png)

---

# 📊 Evaluation & Validation

Nexora includes automated unit, integration, tenancy, routing and security tests.

### Current Validation

```text
74 / 74 tests passing
100% test pass rate
```

Test coverage includes:

- Router behavior
- Safety enforcement
- Authentication
- RBAC
- Tenant context propagation
- Qdrant isolation
- SQL isolation
- Cross-tenant access attempts
- Prompt injection scenarios
- LangGraph workflow execution
- API integration
- Node execution

### Benchmark Results

| Evaluation Area | Cases | Result |
| --- | ---: | ---: |
| Central Intent Router | 27 | 100% |
| Safety / High-Risk Interception | 15 | 100% |
| Adversarial / Cross-Tenant Tests | 18 | 100% |
| Multi-Tenant Isolation | 14 | 100% |
| **Total Automated Tests** | **74** | **100% Passed** |

> These results represent Nexora's implemented local evaluation and test suite. They should not be interpreted as guarantees of production-world accuracy or security.

---

# 🛠️ Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Agent Orchestration | LangGraph |
| LLM Gateway | OpenAI / EURI AI Gateway |
| Vector Database | Qdrant |
| Relational Database | Supabase / PostgreSQL |
| Tool Protocol | Model Context Protocol (MCP) |
| Authentication | AWS Cognito |
| Authorization | RBAC |
| Cloud Platform | AWS |
| Storage | Amazon S3 |
| Cache | Amazon ElastiCache |
| Secrets | AWS Secrets Manager |
| Infrastructure | Terraform |
| CI/CD | GitHub Actions |
| Testing | Pytest |
| Observability | CloudWatch / LangSmith |

---

# 📁 Project Structure

```text
nexora/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── agents/
│   │   ├── auth/
│   │   ├── core/
│   │   ├── nodes/
│   │   ├── router/
│   │   ├── services/
│   │   └── main.py
│   │
│   └── tests/
│
├── frontend/
│   └── src/
│
├── evaluation/
│
├── infrastructure/
│   └── terraform/
│
├── docs/
│
├── screenshots/
│
├── docker-compose.yml
├── README.md
└── LICENSE
```

---

# 🚀 Quick Start

## Prerequisites

- Python 3.11+
- Node.js 18+
- npm
- Git

## Backend Setup

```bash
git clone <repository-url>

cd enterprise-ai-agent-platform

python -m venv .venv
```

### Activate Virtual Environment

**Windows**:
```bash
.venv\Scripts\activate
```

**Linux / macOS**:
```bash
source .venv/bin/activate
```

### Install Dependencies & Run Tests

```bash
pip install -r backend/requirements.txt

python -m pytest
```

### Start API Server

```bash
python backend/app/main.py
```

- API Base: `http://localhost:8000`
- Swagger Documentation: `http://localhost:8000/docs`

---

# 🎯 What This Project Demonstrates

Nexora was built to demonstrate the engineering principles required when moving from a simple LLM application to a production-oriented Enterprise AI System:

```text
                ENTERPRISE AI
                     │
       ┌─────────────┼─────────────┐
       │             │             │
    Security      Control       Execution
       │             │             │
      RBAC        Governance       RAG
     Tenancy       Audit           SQL
     Safety       Escalation       MCP
       │             │             │
       └─────────────┼─────────────┘
                     │
                 LangGraph
                     │
                  LLMs
```

The goal is to build an AI system where **identity, authorization, data access, tool execution, and safety policies remain strictly under application control.**

---

# 👨‍💻 Author

**Nsidibe Daniel Essang**  
ML/AI Engineer

Focused on:
- AI Agents & Multi-Agent Orchestration
- Enterprise LLM Systems & RAG Architecture
- Model Context Protocol (MCP) Integration
- Machine Learning & Security Governance
- Python Backend & Cloud AI Systems

---

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.