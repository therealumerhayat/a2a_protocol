# A2A Python Protocol

> A production-quality, educational implementation of the **Agent-to-Agent (A2A)** protocol in Python — built with FastAPI, Pydantic, and async/await architecture.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-green.svg)](https://fastapi.tiangolo.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Code style: PEP8](https://img.shields.io/badge/code%20style-PEP8-orange.svg)](https://peps.python.org/pep-0008/)

---

## 📖 What is the A2A Protocol?

The **Agent-to-Agent (A2A) protocol** is a structured communication standard that enables software agents to:

- **Discover** each other's capabilities without out-of-band documentation
- **Negotiate** which skills are available and how to call them
- **Exchange messages** inside a well-defined envelope (request/response)
- **Stream responses** progressively over WebSocket for real-time feedback
- **Maintain conversation state** across multiple turns

Unlike plain REST APIs, A2A wraps every message in a protocol envelope that carries semantic metadata — who is sending, what skill is being invoked, conversation context, and tracing IDs. This makes it possible to build dynamic, self-organising multi-agent systems where no central registry is required.

---

## 🤔 Why Agent-to-Agent Systems Matter

Modern AI applications are not single-model monoliths. Real production systems are networks of specialised agents:

| Agent | Responsibility |
|---|---|
| Orchestrator | Decomposes complex user goals into sub-tasks |
| Summariser | Condenses long documents |
| Classifier | Routes intent to the right handler |
| Memory Agent | Manages long-term context |
| Tool Agent | Executes code, searches the web, or calls APIs |

For these agents to cooperate, they need a **shared language** — a protocol. A2A is that language. It lets agents be written independently, deployed anywhere, and wired together without tight coupling.

---

## 🗺️ High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         A2A SYSTEM OVERVIEW                         │
└─────────────────────────────────────────────────────────────────────┘

  ┌──────────┐      A2ARequest        ┌─────────────────────────────┐
  │          │ ───────────────────►  │        FastAPI Server        │
  │  Client  │                       │                             │
  │          │ ◄───────────────────  │  ┌──────────────────────┐   │
  │ (HTTP or │      A2AResponse      │  │   AgentExecutor      │   │
  │ WebSocket│                       │  │                      │   │
  └──────────┘                       │  │  ┌────────────────┐  │   │
                                     │  │  │ Skill Registry │  │   │
  ┌──────────┐   WebSocket Stream    │  │  │                │  │   │
  │ Streaming│ ──────────────────►  │  │  │ • Summarize    │  │   │
  │  Client  │                       │  │  │ • Classify     │  │   │
  │          │ ◄── chunk ─ chunk ─   │  │  │ • Converse     │  │   │
  └──────────┘       ─── done ───    │  │  └────────────────┘  │   │
                                     │  └──────────────────────┘   │
                                     │                             │
  ┌──────────┐   GET /agent-card     │  ┌──────────────────────┐   │
  │  Peer    │ ───────────────────►  │  │     AgentCard        │   │
  │  Agent   │                       │  │  (Discovery JSON)    │   │
  │          │ ◄───────────────────  │  └──────────────────────┘   │
  └──────────┘    AgentCard JSON     │                             │
                                     │  ┌──────────────────────┐   │
                                     │  │ ConversationStore    │   │
                                     │  │  (Multi-turn Memory) │   │
                                     │  └──────────────────────┘   │
                                     └─────────────────────────────┘
```

---

## 🔄 Flow Explanation

### 1. Agent Card Registration
When the server starts, it builds an `AgentCard` — a JSON document describing the agent's identity, version, and every skill it exposes. This card is published at `GET /agent-card`. Peer agents call this endpoint to discover capabilities before sending any requests.

### 2. Skill Exposure
Each skill registers itself with the `AgentExecutor`. It declares:
- A unique `skill_id`
- Input/output Pydantic schemas (self-validating)
- Whether it supports streaming

### 3. Request Flow (One-Shot)
```
Client → POST /execute (A2ARequest envelope)
       → Routes module parses & validates envelope
       → Hydrates multi-turn history if conversation_id present
       → AgentExecutor dispatches to correct skill
       → Skill validates payload, executes, returns result
       → Routes module wraps result in A2AResponse
       → JSON response returned to client
```

### 4. Streaming Flow
```
Client → WS connect /ws/stream
       → Client sends A2ARequest JSON as first message
       → Server dispatches to skill's async generator
       → Chunks flow: {"type":"chunk","seq":0,"content":"Hello "}
       → Terminal: {"type":"done","total_chunks":N}
```

### 5. Multi-Turn State Management
```
Client sends: { "conversation_id": "conv-abc123", ... }
Server:
  1. Looks up ConversationStore["conv-abc123"]
  2. Creates session if not found
  3. Prepends history to payload before calling skill
  4. After execution, records new exchange in session
  5. Next request with same ID gets updated history
```

---

## 📁 Folder Structure

```
a2a_protocol/
│
├── a2a/                   ← Core protocol library
│   ├── __init__.py        ← Public surface / exports
│   ├── agent_card.py      ← Identity & capability descriptor
│   ├── agent_skills.py    ← Skill base class + 3 implementations
│   ├── executor.py        ← Central request dispatcher
│   ├── protocol.py        ← Request/Response envelope models
│   ├── streaming.py       ← Async streaming utilities
│   ├── multiturn.py       ← Conversation session store
│   └── utils.py           ← Shared helpers (logger, IDs, timing)
│
├── server/                ← FastAPI server layer
│   ├── app.py             ← App factory + Uvicorn entry point
│   ├── routes.py          ← All HTTP and WebSocket routes
│   └── config.py          ← Environment-variable configuration
│
├── client/                ← Python client library
│   ├── client.py          ← Async HTTP + WebSocket client
│   └── interactive_chat.py← Terminal interactive chat
│
├── examples/              ← Runnable demo scripts
│   ├── basic_agent.py     ← Direct skill execution (no server needed)
│   ├── streaming_demo.py  ← Real-time WebSocket streaming
│   └── multiturn_demo.py  ← Scripted multi-turn conversation
│
├── tests/                 ← Pytest test suite
│   ├── conftest.py
│   ├── test_agent_card.py
│   ├── test_executor.py
│   └── test_protocol.py
│
├── .env.example           ← Environment variable template
├── requirements.txt
├── setup.py
├── pytest.ini
├── LICENSE
└── .gitignore
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10 or higher
- pip

### Step 1 — Clone the repository
```bash
git clone https://github.com/therealumerhayat/a2a-python-protocol.git
cd a2a-python-protocol
```

### Step 2 — Create a virtual environment
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### Step 3 — Install dependencies
```bash
pip install -r requirements.txt
```

### Step 4 — Configure environment (optional)
```bash
cp .env.example .env
# Edit .env if you want to change port, agent name, etc.
```

### Step 5 — Start the server
```bash
uvicorn server.app:app --reload
```

You should see:
```
INFO | a2a.server.app | A2A server started | agent=A2A Reference Agent | base_url=http://localhost:8000
```

Open your browser at **http://localhost:8000/docs** for the interactive Swagger UI.

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

All tests should pass with output like:
```
tests/test_agent_card.py::TestAgentCard::test_basic_creation PASSED
tests/test_executor.py::TestExecution::test_summarization_executes PASSED
tests/test_protocol.py::TestA2AProtocol::test_parse_request_valid PASSED
...
```

---

## 🔌 API Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Health check |
| `GET` | `/agent-card` | Full AgentCard JSON |
| `GET` | `/skills` | List of registered skills |
| `POST` | `/execute` | One-shot skill execution |
| `GET` | `/conversations` | Active session list |
| `DELETE` | `/conversations/{id}` | Clear a session |
| `WS` | `/ws/stream` | Real-time streaming |
| `GET` | `/docs` | Swagger UI |

---

## 🎮 Running the Examples

### Basic demo (no server needed)
```bash
python examples/basic_agent.py
```

### Stream output over WebSocket
```bash
# Terminal 1 — server must be running
uvicorn server.app:app --reload

# Terminal 2
python examples/streaming_demo.py
```

### Multi-turn scripted conversation
```bash
python examples/multiturn_demo.py
```

### Live interactive chat
```bash
python client/interactive_chat.py
```
Commands inside the chat: `/card`, `/skills`, `/history`, `/clear`, `/quit`

---

## 🧩 Code Walkthrough

### AgentCard — the agent's business card
```python
from a2a import AgentCard, AgentMetadata, SkillReference

card = AgentCard(
    agent_id="my-agent-001",
    name="My Agent",
    description="Does useful things.",
    skills=[
        SkillReference(
            skill_id="summarization",
            name="Text Summarizer",
            description="Summarises long text.",
            streaming_supported=True,
        )
    ],
)

print(card.model_dump_json(indent=2))
```

### Executing a skill directly
```python
import asyncio
from a2a import AgentExecutor, SummarizationSkill

async def main():
    executor = AgentExecutor()
    executor.register(SummarizationSkill())

    result = await executor.execute("summarization", {
        "text": "Long article goes here...",
        "max_sentences": 2,
    })
    print(result["result"]["summary"])

asyncio.run(main())
```

### Streaming via the client
```python
import asyncio
from client.client import A2AClient

async def main():
    async with A2AClient("http://localhost:8000") as client:
        async for chunk in client.stream("conversation", {"message": "Hello!"}):
            print(chunk, end="", flush=True)
    print()

asyncio.run(main())
```

---

## 🔍 Behind the Scenes

When you call `POST /execute`, here is exactly what happens at each layer:

1. **FastAPI** receives the JSON body and passes it to the route handler.
2. **A2AProtocol.parse_request()** validates it into a typed `A2ARequest` object — catching malformed inputs before they reach any skill.
3. If a `conversation_id` is present, **ConversationStore** fetches prior turns and injects them into the payload.
4. **AgentExecutor.execute()** looks up the skill by `skill_id`. If not found, a `404` is returned immediately.
5. The **skill** receives a plain dict, validates it against its own Pydantic schema, executes async logic, and returns a typed result dict.
6. The executor wraps the result; the route wraps it again in an `A2AResponse` envelope with the original `message_id` for correlation.
7. The response hits the wire as JSON.

For WebSocket streaming, steps 1–4 are the same, but step 5 calls `skill.stream()` — an async generator that yields text chunks, each forwarded immediately over the open WebSocket connection.

---

## ⚠️ Common Mistakes

| Mistake | Fix |
|---|---|
| `ModuleNotFoundError: a2a` | Run commands from the project root directory |
| WebSocket connection refused | Make sure the server is running (`uvicorn server.app:app`) |
| `422 Unprocessable Entity` on `/execute` | Your request body is missing `skill_id` or `payload` |
| Tests fail with `ScopeMismatch` | Ensure `pytest.ini` has `asyncio_mode = auto` |
| `RuntimeError: Event loop closed` | Use `asyncio.run()` only once at the top level |

---

## 🔮 Future Improvements

- **Persistent session storage** — swap in-memory `ConversationStore` for Redis or PostgreSQL
- **Authentication** — add JWT or API key middleware to lock down `/execute`
- **Real LLM integration** — replace mock skill implementations with OpenAI / Anthropic / Gemini calls
- **Agent federation** — let agents discover and call each other automatically using their AgentCards
- **Observability** — add OpenTelemetry tracing spans per skill execution
- **Rate limiting** — protect skills from abuse with slowapi middleware
- **Schema registry** — publish skill schemas to a central registry for dynamic agent wiring

---

## 👨‍💻 Author

**Muhammad Umer**
📧 [umerhayat282@gmail.com](mailto:umerhayat282@gmail.com)
🔗 [linkedin.com/in/therealumerhayat](https://www.linkedin.com/in/therealumerhayat)

Muhammad Umer is a Python engineer and AI systems architect with a focus on building production-grade agentic systems. He designs distributed agent pipelines, implements LLM-powered backends, and maintains open-source tooling that bridges the gap between research-grade AI and real-world deployment. His work reflects a philosophy of clean architecture, strong type safety, and systems that are genuinely understandable — not just functional.

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  Built with precision. Designed for engineers who think in systems.
</p>
