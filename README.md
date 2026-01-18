# Blossom Banking Helper

A production-minded RAG (Retrieval-Augmented Generation) agent for banking login and security questions, built with LangGraph, FastAPI, and ChromaDB.

## Features

- **Intelligent Q&A**: Answers questions about password reset, account lockouts, MFA, device management, and more
- **RAG Pipeline**: Retrieves relevant information from a curated knowledge base
- **Holiday Awareness**: Integrates with Nager.Date API to provide business day calculations
- **Modern Chat UI**: Clean, responsive web interface
- **Production Ready**: Docker support, health checks, comprehensive testing

## Architecture

![Architecture Diagram](architecture.svg)

For detailed architecture documentation, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Tech Stack

| Component | Technology | Rationale |
|-----------|------------|-----------|
| **Orchestration** | LangGraph | Flexible agentic workflows, better state management |
| **LLM** | OpenAI GPT-4o-mini | Fast, cost-effective, good instruction following |
| **Embeddings** | OpenAI text-embedding-3-small | Good quality/cost ratio |
| **Vector Store** | ChromaDB | Easy setup, local persistence |
| **API** | FastAPI | Async support, automatic OpenAPI docs |
| **Holidays API** | Nager.Date | Free, no auth required, reliable |

## Quick Start

### Prerequisites

- Python 3.11+
- OpenAI API key

### Installation

1. **Clone and setup**:
```bash
cd blossom-banking-helper
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure environment**:
```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

3. **Ingest the knowledge base**:
```bash
python scripts/ingest.py
```

4. **Run the server**:
```bash
make run
# Or: python -m uvicorn src.api.main:app --reload
```

5. **Open the UI**:
Navigate to http://localhost:8000

### Docker Deployment

```bash
# Build and run with Docker Compose
docker compose up -d

# View logs
docker compose logs -f

# Stop
docker compose down
```

## Project Structure

```
blossom-banking-helper/
├── data/
│   └── pdfs/                    # Knowledge base documents
├── src/
│   ├── config.py                # Settings (pydantic-settings)
│   ├── agent/
│   │   ├── graph.py             # LangGraph workflow
│   │   ├── nodes.py             # Node implementations
│   │   ├── state.py             # TypedDict state
│   │   └── prompts.py           # System prompts
│   ├── retrieval/
│   │   ├── ingestion.py         # PDF → chunks pipeline
│   │   └── vectorstore.py       # ChromaDB wrapper
│   ├── tools/
│   │   └── holidays.py          # Nager.Date API tool
│   └── api/
│       ├── main.py              # FastAPI app
│       ├── routes.py            # Endpoints
│       └── models.py            # Request/Response schemas
├── static/
│   └── index.html               # Chat UI
├── tests/                       # Test suite
├── scripts/
│   ├── ingest.py                # Data ingestion
│   └── eval.py                  # Evaluation script
├── Dockerfile
├── docker-compose.yml
├── Makefile
└── README.md
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/health` | GET | Health check |
| `/api/v1/chat` | POST | Send a message (rate limited: 10/min) |
| `/api/v1/chat/stream` | GET | SSE streaming (node-level events) |
| `/api/v1/chat/stream/tokens` | GET | SSE streaming (real token-level) |
| `/api/v1/stats` | GET | Vector store stats |

### Chat Request

```json
POST /api/v1/chat
{
  "message": "I got locked out of my account",
  "session_id": "optional-session-id",
  "user_type": "member"
}
```

### Chat Response

```json
{
  "answer": "I understand how frustrating it can be...",
  "citations": [
    {
      "source": "login_security_items.md",
      "content": "Account is locked after 5 failed attempts...",
      "section": "Lockout Rules"
    }
  ],
  "tool_calls": [],
  "intent": "account_lockout",
  "is_in_scope": true,
  "timing_ms": 1234
}
```

## Knowledge Base Topics

The assistant can help with:

- **Password Reset**: Requirements, self-service, staff-assisted
- **Account Lockout**: Duration, unlock options, prevention
- **MFA/Verification Codes**: Setup, troubleshooting, expiration
- **Device Management**: Remember This Device, trusted devices
- **Online Banking Enrollment**: Steps, requirements, troubleshooting
- **Username Recovery**: Self-service options
- **Phone Banking**: PIN management, lockouts
- **Security Policies**: General security information

## Development

### Running Tests

```bash
# Run all tests
make test

# Run with coverage
pytest tests/ -v --cov=src --cov-report=html
```

### Running Evaluation

```bash
# Run the 10-prompt evaluation
make eval
# Or: python scripts/eval.py
```

### Linting

```bash
# Check for issues
make lint

# Auto-format
make format
```

## Bonus Features

This implementation includes several bonus features for production readiness:

- **Real Token Streaming**: `/api/v1/chat/stream/tokens` endpoint streams tokens as they're generated
- **MCP Server**: `src/mcp/holidays_server.py` exposes holidays tool via Model Context Protocol
- **Conversation Memory**: Session-based memory for context retention across messages
- **Input Validation**: Prompt injection protection and sanitization
- **Rate Limiting**: 10 requests/minute per IP using slowapi
- **Quality Gates**: Pre-commit hooks with ruff, mypy, and bandit

### Using Pre-commit Hooks

```bash
# Install pre-commit
pip install pre-commit

# Install hooks
pre-commit install

# Run manually
pre-commit run --all-files
```

### Running the MCP Server

```bash
python -m src.mcp.holidays_server
```

## Configuration

Key environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | Your OpenAI API key (required) |
| `LLM_MODEL` | gpt-4o-mini | OpenAI model for generation |
| `EMBEDDING_MODEL` | text-embedding-3-small | OpenAI model for embeddings |
| `CHROMA_PERSIST_DIR` | ./chroma_db | ChromaDB storage location |
| `RETRIEVAL_TOP_K` | 5 | Number of documents to retrieve |
| `LOG_LEVEL` | INFO | Logging verbosity |

## Sample Prompts

Try these queries to test the system:

1. "I got locked out after entering the wrong password. Can I unlock myself?"
2. "What are the password rules? Can you list them quickly?"
3. "Why do I keep getting verification codes when I log in?"
4. "How often does 'remember this device' expire?"
5. "I forgot my username — how do I recover it?"
6. "I changed phones and now my codes don't work. What should I do?"
7. "Please help me reset my password safely."
8. "Can I unlock a phone-banking user without calling support?"
9. "I signed up, but I'm stuck — where do I finish my setup?"
10. "If I start a password reset on a federal holiday, when should I expect the next step?"

## License

MIT License - see LICENSE file for details.
