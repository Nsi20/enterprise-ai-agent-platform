# Nexora Enterprise AI Agent Platform - Architectural Specification

## System Topology & Flow

```
                      ┌─────────────────────────┐
                      │       React UI          │
                      │    Control Plane        │
                      └────────────┬────────────┘
                                   │
                                   ▼
                      ┌─────────────────────────┐
                      │        FastAPI          │
                      │       API Gateway       │
                      └────────────┬────────────┘
                                   │
                                   ▼
                 ┌─────────────────────────────────┐
                 │       CENTRAL INTENT ROUTER     │
                 │                                 │
                 │  1. Safety Pre-check            │
                 │  2. Rule/Semantic Classifier   │
                 │  3. LLM Fallback                │
                 │  4. Schema Validation           │
                 │  5. Policy Enforcement           │
                 └───────────────┬─────────────────┘
                                 │
          ┌──────────────────────┼──────────────────────┐
          │                      │                      │
          ▼                      ▼                      ▼
    ┌───────────┐          ┌───────────┐          ┌───────────┐
    │ RAG NODE  │          │ SQL NODE  │          │ MCP NODE  │
    └─────┬─────┘          └─────┬─────┘          └─────┬─────┘
          │                      │                      │
          ▼                      ▼                      ▼
       Qdrant                Supabase              MCP Tools
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 │
                                 ▼
                      ┌─────────────────────────┐
                      │   HUMAN ESCALATION      │
                      │                         │
                      │ Approval Queue          │
                      │ Approve / Reject        │
                      └────────────┬────────────┘
                                   │
                                   ▼
                      ┌─────────────────────────┐
                      │     EXECUTION /         │
                      │     RESPONSE            │
                      └─────────────────────────┘
```

## Router Pipeline & Safety Hierarchy

1. **Safety Pre-Check**: Deterministic evaluation of high-risk keywords (e.g., `delete`, `drop`, `transfer > $500`, `grant admin`). Immediate escalation bypass to `HUMAN_ESCALATION`.
2. **Rule / Semantic Classifier**: High-precision regex and semantic match engine for standard queries.
3. **LLM Router Adapter**: Structured JSON output classifier via OpenAI / EURI API Gateway.
4. **Target Node Dispatch**:
   - `RAG_SEARCH`: Top-K document retrieval from Qdrant vector store.
   - `SQL_DB`: Structured query validation & execution against PostgreSQL / Supabase.
   - `MCP_TOOLS`: External action invocation (Slack, API health checks, Ticket creation).
   - `HUMAN_ESCALATION`: High-risk queueing requiring explicit approval/rejection.
   - `DIRECT_REPLY`: Conversational responses.
