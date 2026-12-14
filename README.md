# Multi-Level LLM Function Calling & Agent Triage Architecture

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async%20API-009688?style=flat-square&logo=fastapi&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-LCEL%20%26%20Agents-1C3C3C?style=flat-square)
![Pydantic](https://img.shields.io/badge/Pydantic-Guardrails-E92063?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)

A structured progression of **multi-tool LLM function-calling architectures** implemented across three abstraction tiers — from a baseline ReAct agent (`basic_agent.py`), to an LCEL multi-step reasoning chain (`mid_level_agent.py`), to a guardrailed stateful agent with dynamic intent-based prompt routing and self-correction (`senior_agent.py`) — accompanied by **37 logged interaction traces** in `dialogue_logs/`.

---

## Architecture Progression

```mermaid
flowchart LR
    U["User Ticket / Turn"] --> R["Intent Prompt Router<br/>(prompt_router.py)"]
    R --> A["Agent Core<br/>(Junior ReAct / Mid LCEL / Senior Guardrailed)"]
    A --> V["Pydantic Tool-Call Validator & Self-Correction<br/>(models/validation.py)"]
    V --> T1["lookup_customer_details(email)"]
    V --> T2["search_knowledge_base(query)"]
    V --> T3["escalate_to_human(dept, summary)"]
    T1 --> M["Stateful Conversation Memory<br/>(models/conversation.py)"]
    T2 --> M
    T3 --> M
    M --> O["FastAPI Response<br/>(/api/v1/process-ticket · /api/v1/conversation)"]
```

---

## Tier Comparison Matrix

| Tier | Implementation | Orchestration | Guardrails & Memory | Evaluation Traces |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1 (Baseline)** | `code/src/agents/basic_agent.py` | `create_react_agent` with 3 tools | Basic system prompt, stateless | `dialogue_logs/*junior*` |
| **Tier 2 (Structured)** | `code/src/agents/mid_level_agent.py` | LangChain Expression Language (LCEL) | Persona prompts, few-shot examples, multi-step reasoning, structured output | `dialogue_logs/*midlevel*` |
| **Tier 3 (Guardrailed)** | `code/src/agents/senior_agent.py` + `prompt_router.py` | Dynamic intent routing across 7 categories | Pre-execution Pydantic validation, automatic self-correction retries, bounded tool-call budget, stateful conversation memory | `dialogue_logs/*senior*` |

---

## Repository Structure

```text
multi-level-function-calling/
├── code/
│   ├── src/
│   │   ├── agents/
│   │   │   ├── basic_agent.py        # Tier 1: ReAct multi-tool baseline
│   │   │   ├── mid_level_agent.py    # Tier 2: LCEL structured reasoning
│   │   │   ├── senior_agent.py       # Tier 3: Guardrails, self-correction & memory
│   │   │   └── prompt_router.py      # 7-category intent classifier & dynamic router
│   │   ├── models/
│   │   │   ├── conversation.py       # Stateful multi-turn session store
│   │   │   └── validation.py         # Pydantic tool schemas & GuardrailsConfig
│   │   ├── tools/customer_tools.py   # Customer lookup, KB search & escalation tools
│   │   └── main.py                   # FastAPI application entrypoint
│   ├── multi_tool_agent.py           # Standalone multi-tool runner
│   ├── test_agent.py                 # Automated agent test suite
│   ├── Dockerfile & docker-compose.yml
│   └── README.md                     # Detailed service & API documentation
└── dialogue_logs/
    ├── 01_backend_architecture.md    # Architecture design log
    ├── JOURNAL.md                    # Experiment & iteration notes
    └── *_agent_interaction.md        # 37 multi-tier evaluation transcripts
```

---

## API Endpoints & Quick Start

| Method & Path | Purpose |
| :--- | :--- |
| `POST /api/v1/process-ticket` | Classify intent, invoke validated tools, and return structured triage output |
| `POST /api/v1/conversation` | Continue a stateful multi-turn session by `conversation_id` |
| `GET /api/v1/conversation/{id}` | Retrieve persisted multi-turn conversation history |
| `GET /api/v1/stats` | Inspect tool usage, validation self-corrections, and intent distribution |
| `GET /health` | Service health check |

```bash
cd code
pip install -r requirements.txt
python -m src.main
# Or with Docker:
docker-compose up --build
```

Run tests:

```bash
cd code
pytest
```

See [`code/README.md`](code/README.md) for full configuration and payload examples.
