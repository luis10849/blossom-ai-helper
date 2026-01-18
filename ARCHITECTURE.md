# Blossom Banking Helper Architecture

## Table of Contents
1. [Overview](#overview)
2. [Architecture Diagram](#architecture-diagram)
3. [Request Flow](#request-flow)
4. [Project Structure](#project-structure)
5. [Modules in Detail](#modules-in-detail)
6. [Technologies Used](#technologies-used)
7. [Common Interview Questions](#common-interview-questions)

---

## Overview

**Blossom Banking Helper** is a RAG (Retrieval-Augmented Generation) agent that answers questions about banking login and security.

### What is RAG?

```
┌─────────────────────────────────────────────────────────────────────┐
│                           RAG = Retrieval + Generation              │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   1. RETRIEVAL                                                      │
│      ┌─────────┐    ┌──────────────┐    ┌─────────────┐            │
│      │  User   │───▶│ Search in    │───▶│  Relevant   │            │
│      │ Question│    │ Vector DB    │    │  Documents  │            │
│      └─────────┘    └──────────────┘    └─────────────┘            │
│                                                                     │
│   2. GENERATION                                                     │
│      ┌─────────────┐    ┌─────────┐    ┌───────────┐               │
│      │  Documents  │───▶│   LLM   │───▶│   Final   │               │
│      │ + Question  │    │ (GPT-4) │    │  Answer   │               │
│      └─────────────┘    └─────────┘    └───────────┘               │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

**RAG Advantage**: The LLM responds with updated and domain-specific information, not just its general knowledge.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                              USER                                   │
│                         (Web Browser)                               │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        PRESENTATION LAYER                           │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │                    static/index.html                          │ │
│  │                    (Chat UI - HTML/CSS/JS)                    │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │ HTTP POST /api/v1/chat
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                            API LAYER                                │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────┐ │
│  │  src/api/       │  │                 │  │                     │ │
│  │  main.py        │  │   routes.py     │  │    models.py        │ │
│  │  (FastAPI App)  │  │   (Endpoints)   │  │    (Schemas)        │ │
│  └─────────────────┘  └─────────────────┘  └─────────────────────┘ │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                          AGENT LAYER                                │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │                   src/agent/graph.py                          │ │
│  │                   (LangGraph Workflow)                        │ │
│  │                                                               │ │
│  │   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐  │ │
│  │   │ Classify │──▶│ Retrieve │──▶│  Tools   │──▶│ Generate │  │ │
│  │   │  Intent  │   │   Docs   │   │(Holidays)│   │  Answer  │  │ │
│  │   └──────────┘   └──────────┘   └──────────┘   └──────────┘  │ │
│  │                                                               │ │
│  │   Related files:                                              │ │
│  │   - state.py   → Defines agent state                          │ │
│  │   - nodes.py   → Implements each node                         │ │
│  │   - prompts.py → System prompts                               │ │
│  └───────────────────────────────────────────────────────────────┘ │
└────────────────────────┬────────────────────┬───────────────────────┘
                         │                    │
                         ▼                    ▼
┌────────────────────────────────┐  ┌─────────────────────────────────┐
│      RETRIEVAL LAYER           │  │        TOOLS LAYER              │
│  ┌──────────────────────────┐  │  │  ┌───────────────────────────┐  │
│  │  src/retrieval/          │  │  │  │  src/tools/holidays.py    │  │
│  │  vectorstore.py          │  │  │  │  (Nager.Date API)         │  │
│  │  (ChromaDB)              │  │  │  │                           │  │
│  │           │              │  │  │  │  Gets US federal holidays │  │
│  │           ▼              │  │  │  │  to calculate business    │  │
│  │  ┌────────────────────┐  │  │  │  │  days                     │  │
│  │  │  ingestion.py      │  │  │  │  └───────────────────────────┘  │
│  │  │  (Loads PDFs/MD)   │  │  │  └─────────────────────────────────┘
│  │  └────────────────────┘  │  │
│  └──────────────────────────┘  │
└────────────────────────────────┘
           │
           ▼
┌────────────────────────────────┐  ┌─────────────────────────────────┐
│        CHROMADB                │  │         OPENAI API              │
│   (Vector Database)            │  │   - GPT-4o-mini (LLM)           │
│   Stores document embeddings   │  │   - text-embedding-3-small      │
│                                │  │     (Embeddings)                │
└────────────────────────────────┘  └─────────────────────────────────┘
```

---

## Request Flow

When a user asks a question, this is what happens step by step:

```
┌─────────────────────────────────────────────────────────────────────┐
│                    COMPLETE FLOW OF A QUESTION                      │
└─────────────────────────────────────────────────────────────────────┘

User: "I got locked out after entering the wrong password"
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 1: RECEPTION (src/api/routes.py)                               │
├─────────────────────────────────────────────────────────────────────┤
│ • FastAPI receives POST /api/v1/chat                                │
│ • Validates request with Pydantic (ChatRequest)                     │
│ • Calls run_agent(user_query)                                       │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 2: INTENT CLASSIFICATION (classify_intent)                     │
├─────────────────────────────────────────────────────────────────────┤
│ • The LLM analyzes the question                                     │
│ • Determines intent: "account_lockout"                              │
│ • Decides if in scope (yes) or out of scope                         │
│ • Decides if holiday check is needed (no)                           │
│                                                                     │
│ Possible intents:                                                   │
│ - password_reset    - mfa_issue         - enrollment                │
│ - account_lockout   - device_management - username_recovery         │
│ - phone_banking     - general_security  - out_of_scope              │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 3: DOCUMENT RETRIEVAL (retrieve_documents)                     │
├─────────────────────────────────────────────────────────────────────┤
│ • Generates optimized query for search                              │
│ • Converts query to embedding (numeric vector)                      │
│ • Searches ChromaDB for 5 most similar documents                    │
│ • Returns relevant chunks about "lockout"                           │
│                                                                     │
│ Documents found:                                                    │
│ ┌─────────────────────────────────────────────────────────────────┐ │
│ │ 1. login_security_items.md - "Account lockout after 5 attempts" │ │
│ │ 2. magic_training_back_office.md - "How to unlock accounts"     │ │
│ │ 3. personal_banking_training.md - "30 minute lockout duration"  │ │
│ └─────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 4: CHECK TOOLS (check_holidays) - CONDITIONAL                  │
├─────────────────────────────────────────────────────────────────────┤
│ • If question mentions "holiday", "business day", "when will"       │
│   → Calls Nager.Date API to get holidays                            │
│ • In this case NOT needed (no timing keywords)                      │
│                                                                     │
│ If needed:                                                          │
│ ┌─────────────────────────────────────────────────────────────────┐ │
│ │ GET https://date.nager.at/api/v3/PublicHolidays/2024/US         │ │
│ │ → Returns list of federal holidays                              │ │
│ └─────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 5: ANSWER GENERATION (generate_answer)                         │
├─────────────────────────────────────────────────────────────────────┤
│ • Combines: System Prompt + Documents + Question                    │
│ • Sends to GPT-4o-mini                                              │
│ • Generates empathetic and helpful response                         │
│ • Extracts citations from used documents                            │
│                                                                     │
│ Prompt sent to LLM:                                                 │
│ ┌─────────────────────────────────────────────────────────────────┐ │
│ │ SYSTEM: "You are a friendly banking assistant..."               │ │
│ │ CONTEXT: [Retrieved documents]                                  │ │
│ │ USER: "I got locked out after entering the wrong password"      │ │
│ └─────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│ STEP 6: RESPONSE TO USER                                            │
├─────────────────────────────────────────────────────────────────────┤
│ {                                                                   │
│   "answer": "I understand how frustrating it can be to get locked  │
│              out! After 5 failed login attempts, your account is   │
│              automatically locked for 30 minutes...",              │
│   "citations": [                                                   │
│     {"source": "login_security_items.md", "section": "Lockout"}    │
│   ],                                                               │
│   "intent": "account_lockout",                                     │
│   "timing_ms": 1234                                                │
│ }                                                                   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
blossom-banking-helper/
│
├── 📁 data/
│   └── 📁 pdfs/                      # Knowledge base
│       ├── login_security_items.md   # Password and lockout policies
│       ├── magic_training_back_office.md    # Admin procedures
│       ├── magic_training_member_admin.md   # Member management
│       ├── personal_banking_training.md     # Login UX
│       ├── phone_banking_training.md        # Phone banking
│       └── sign_up_online_access.md         # Enrollment
│
├── 📁 src/
│   │
│   ├── 📄 config.py                  # Centralized configuration
│   │
│   ├── 📁 agent/                     # Agent logic
│   │   ├── graph.py                  # LangGraph workflow
│   │   ├── nodes.py                  # Node implementations
│   │   ├── state.py                  # Agent state (TypedDict)
│   │   └── prompts.py                # System prompts
│   │
│   ├── 📁 retrieval/                 # Semantic search
│   │   ├── ingestion.py              # Document loading and chunking
│   │   └── vectorstore.py            # ChromaDB wrapper
│   │
│   ├── 📁 tools/                     # External tools
│   │   └── holidays.py               # Holidays API
│   │
│   └── 📁 api/                       # HTTP layer
│       ├── main.py                   # FastAPI app
│       ├── routes.py                 # Endpoints
│       └── models.py                 # Pydantic schemas
│
├── 📁 static/
│   └── index.html                    # Chat interface
│
├── 📁 scripts/
│   ├── ingest.py                     # Ingestion script
│   └── eval.py                       # Evaluation with 10 prompts
│
├── 📁 tests/                         # Test suite
│
├── 📄 Dockerfile                     # Containerization
├── 📄 docker-compose.yml
├── 📄 Makefile                       # Useful commands
└── 📄 requirements.txt               # Dependencies
```

---

## Modules in Detail

### 1. `src/config.py` - Configuration

**Purpose**: Centralize all configuration using environment variables.

```python
# Uses pydantic-settings for configuration validation
class Settings(BaseSettings):
    openai_api_key: str          # OpenAI API key
    llm_model: str               # LLM model (gpt-4o-mini)
    embedding_model: str         # Embeddings model
    chroma_persist_dir: str      # ChromaDB directory
    retrieval_top_k: int         # How many docs to retrieve (5)
    llm_temperature: float       # Temperature for reproducibility
    llm_top_p: float             # Top-p for determinism
```

**Why is this important?**
- Separation of configuration and code
- Easy to switch between environments (dev/prod)
- Secrets not hardcoded

---

### 2. `src/retrieval/ingestion.py` - Ingestion Pipeline

**Purpose**: Convert documents into chunks and extract metadata.

```
┌─────────────────────────────────────────────────────────────────────┐
│                     INGESTION PIPELINE                              │
└─────────────────────────────────────────────────────────────────────┘

   Original Document               Chunks (fragments)
   ┌─────────────────┐            ┌─────────────────┐
   │ # Password      │            │ Chunk 1:        │
   │ Policy          │            │ "Password must  │
   │                 │   ──────▶  │ be 8-20 chars"  │
   │ Password must   │            ├─────────────────┤
   │ be 8-20 chars   │            │ Chunk 2:        │
   │ with uppercase  │            │ "with uppercase │
   │ ...             │            │ and lowercase"  │
   │ ...             │            ├─────────────────┤
   │ ...             │            │ Chunk 3: ...    │
   └─────────────────┘            └─────────────────┘
                                         │
                                         ▼
                                  ┌─────────────────┐
                                  │ + Metadata:     │
                                  │ - source        │
                                  │ - tags          │
                                  │ - section       │
                                  │ - chunk_id      │
                                  └─────────────────┘
```

**Key functions**:
- `load_documents()` - Loads MD/PDF files
- `chunk_documents()` - Splits into ~1000 char fragments with overlap
- `extract_metadata_tags()` - Identifies topics (password, lockout, mfa, etc.)

---

### 3. `src/retrieval/vectorstore.py` - Vector Database

**Purpose**: Store and search documents by semantic similarity.

```
┌─────────────────────────────────────────────────────────────────────┐
│                    VECTOR SEARCH                                    │
└─────────────────────────────────────────────────────────────────────┘

    Question: "How do I reset my password?"
                    │
                    ▼
    ┌───────────────────────────────┐
    │     EMBEDDING (OpenAI)        │
    │  Text → Vector [0.1, 0.8...] │
    └───────────────────────────────┘
                    │
                    ▼
    ┌───────────────────────────────────────────────────────────────┐
    │                    CHROMADB                                   │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │ Doc 1   │  │ Doc 2   │  │ Doc 3   │  │ Doc 4   │  ...    │
    │  │[0.2,0.7]│  │[0.1,0.9]│  │[0.8,0.1]│  │[0.3,0.6]│         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    │       │            │                          │              │
    │       │      ┌─────┴─────┐                    │              │
    │       │      │ MOST      │                    │              │
    │       │      │ SIMILAR   │                    │              │
    │       │      └───────────┘                    │              │
    └───────────────────────────────────────────────────────────────┘
                    │
                    ▼
    Most similar documents: [Doc 2, Doc 1, Doc 4]
```

**Main class**: `VectorStoreManager`
- `add_documents()` - Adds docs with embeddings
- `similarity_search()` - Finds K most similar

---

### 4. `src/tools/holidays.py` - Holidays Tool

**Purpose**: Query US holidays to calculate business days.

```
┌─────────────────────────────────────────────────────────────────────┐
│                    HOLIDAYS TOOL                                    │
└─────────────────────────────────────────────────────────────────────┘

    User asks: "When will my password reset be processed?"
                                    │
                                    ▼
    ┌───────────────────────────────────────────────────────────────┐
    │              Nager.Date API (Free)                            │
    │  GET https://date.nager.at/api/v3/PublicHolidays/2024/US     │
    │                                                               │
    │  Response:                                                    │
    │  [                                                            │
    │    {"date": "2024-01-01", "name": "New Year's Day"},         │
    │    {"date": "2024-01-15", "name": "MLK Day"},                │
    │    ...                                                        │
    │  ]                                                            │
    └───────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
    ┌───────────────────────────────────────────────────────────────┐
    │  Next business day calculation                                │
    │  - Excludes Saturdays and Sundays                             │
    │  - Excludes federal holidays                                  │
    │  → "Next business day: January 2, 2024"                       │
    └───────────────────────────────────────────────────────────────┘
```

**Why is it useful?**
- If someone starts a process on Friday or a holiday
- The agent can inform when it will be processed

---

### 5. `src/agent/` - The System's Brain

#### 5.1 `state.py` - Agent State

Defines what information is maintained during processing:

```python
class AgentState(TypedDict):
    messages: List[BaseMessage]     # Conversation history
    user_query: str                 # Current question
    intent: Optional[str]           # Classified intent
    is_in_scope: bool              # Is it in scope?
    retrieved_docs: List[Document]  # Retrieved documents
    citations: List[Citation]       # Citations for response
    tool_calls: List[ToolCallInfo]  # Tools used
    final_answer: Optional[str]     # Generated answer
    error: Optional[str]            # Error if any
```

#### 5.2 `nodes.py` - Graph Nodes

Each node is a function that does a specific task:

```
┌─────────────────────────────────────────────────────────────────────┐
│                         AGENT NODES                                 │
└─────────────────────────────────────────────────────────────────────┘

┌─────────────────┐
│ classify_intent │  → Determines what user wants
│                 │  → Uses LLM to classify
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│retrieve_documents│ → Searches in ChromaDB
│                 │  → Generates optimized query
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ check_holidays  │  → If timing info needed
│  (conditional)  │  → Calls external API
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ generate_answer │  → Combines everything
│                 │  → Generates final response
└─────────────────┘
```

#### 5.3 `graph.py` - LangGraph Workflow

Defines how nodes are connected:

```python
# Create graph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("classify_intent", classify_intent)
workflow.add_node("retrieve", retrieve_documents)
workflow.add_node("check_holidays", check_holidays)
workflow.add_node("generate_answer", generate_answer)

# Define conditional flow
workflow.add_conditional_edges(
    "classify_intent",
    should_retrieve,  # Decision function
    {
        "retrieve": "retrieve",        # If in scope → search
        "out_of_scope": "handle_out_of_scope"  # If not → reject
    }
)
```

#### 5.4 `prompts.py` - System Prompts

```python
SYSTEM_PROMPT = """You are a friendly and helpful customer service
assistant for Blossom Bank. Your role is to help members with:
- Login and password issues
- Account lockouts
- MFA and verification codes
...

## Your Personality
- Warm and empathetic
- Clear and concise
- Professional
"""
```

---

### 6. `src/api/` - HTTP Layer

#### 6.1 `models.py` - Data Schemas

```python
class ChatRequest(BaseModel):
    message: str           # User's question
    session_id: str | None # For tracking
    user_type: str         # "member" or "staff"

class ChatResponse(BaseModel):
    answer: str            # Agent's response
    citations: List[Citation]  # Sources used
    tool_calls: List[ToolCall] # Tools used
    intent: str            # Detected intent
    timing_ms: int         # Response time
```

#### 6.2 `routes.py` - Endpoints

```
┌─────────────────────────────────────────────────────────────────────┐
│                         API ENDPOINTS                               │
└─────────────────────────────────────────────────────────────────────┘

┌──────────────────┬────────┬─────────────────────────────────────────┐
│ Endpoint         │ Method │ Description                             │
├──────────────────┼────────┼─────────────────────────────────────────┤
│ /api/v1/health   │ GET    │ Service health check                    │
│ /api/v1/chat     │ POST   │ Send message, receive response          │
│ /api/v1/chat/stream│ GET  │ Streaming with Server-Sent Events       │
│ /api/v1/stats    │ GET    │ Vector store statistics                 │
└──────────────────┴────────┴─────────────────────────────────────────┘
```

#### 6.3 `main.py` - FastAPI Application

```python
app = FastAPI(
    title="Blossom Banking Helper",
    description="RAG agent for banking security questions"
)

# Middleware
app.add_middleware(CORSMiddleware, ...)

# Routes
app.include_router(router, prefix="/api/v1")

# Static files (UI)
app.mount("/", StaticFiles(directory="static"))
```

---

### 7. `static/index.html` - Chat Interface

Simple interface with vanilla HTML/CSS/JavaScript:

```
┌─────────────────────────────────────────────────────────────────────┐
│  Blossom Bank Help Center                                           │
│  Login & Security Support                                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │                                                               │ │
│  │  User: I got locked out after entering the wrong password    │ │
│  │                                                               │ │
│  │  Bot: I understand how frustrating it can be to get locked   │ │
│  │       out! After 5 failed login attempts, your account is    │ │
│  │       automatically locked for 30 minutes...                 │ │
│  │                                                               │ │
│  │     Sources (2)                                              │ │
│  │                                                               │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  Try asking: [Locked out] [Reset password] [Verification codes]    │
│                                                                     │
│  ┌─────────────────────────────────────────────────┐ ┌──────────┐ │
│  │ Type your question...                           │ │   Send   │ │
│  └─────────────────────────────────────────────────┘ └──────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Technologies Used

| Technology | Purpose | Why chosen? |
|------------|---------|-------------|
| **LangGraph** | Agent orchestration | More flexible than LangChain for complex flows |
| **FastAPI** | HTTP API | Async, fast, automatic documentation |
| **ChromaDB** | Vector database | Easy to use, local persistence |
| **OpenAI GPT-4o-mini** | LLM | Fast, economical, good quality |
| **OpenAI Embeddings** | Vectorization | Simple integration with LLM |
| **Pydantic** | Data validation | Type hints + runtime validation |
| **Docker** | Containerization | Consistent deployment |

---

## Common Interview Questions

### 1. What is RAG and why did you use it?

**Answer**: RAG (Retrieval-Augmented Generation) combines information search with text generation. I used it because:
- The LLM doesn't know our specific banking security policies
- RAG allows updating information without retraining the model
- Reduces "hallucinations" by basing responses on real documents
- Provides citations to verify information

### 2. Why LangGraph instead of basic LangChain?

**Answer**: LangGraph offers:
- Explicit flow control with graphs
- Typed state with TypedDict
- Easy to add conditional nodes (e.g., check holidays only when needed)
- Better error handling and recovery
- More flexible for non-linear flows

### 3. How does semantic search work?

**Answer**:
1. Documents are converted to vectors (embeddings) using OpenAI
2. Stored in ChromaDB
3. When a question arrives, it's also converted to a vector
4. Closest vectors are found (cosine similarity)
5. Corresponding documents are used as context

### 4. How do you handle out-of-scope questions?

**Answer**:
1. The first node (`classify_intent`) determines if question is about login/security
2. If classified as `out_of_scope`, search is skipped
3. A predefined response is returned redirecting to appropriate channel

### 5. How do you ensure response quality?

**Answer**:
- **Well-designed prompts**: Clear instructions about tone and content
- **Citations**: User can verify where information comes from
- **Evaluation script**: 10 test prompts with latency metrics
- **Automated tests**: Verify retrieval, tools, and API

### 6. How would you scale this system?

**Answer**:
- **Vector database**: Migrate from ChromaDB to Pinecone/Weaviate
- **Cache**: Add Redis for caching frequent responses
- **Queue**: Use Celery/RabbitMQ for async request processing
- **LLM**: Use own model or higher capacity
- **Kubernetes**: Orchestrate multiple instances

### 7. What metrics would you monitor in production?

**Answer**:
- Latency p50, p95, p99
- Error rate
- Intent distribution
- Retrieval quality (document relevance)
- User satisfaction (thumbs up/down)
- API cost (tokens used)

---

## Useful Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Ingest documents
python scripts/ingest.py

# Run server
make run

# Run tests
make test

# Run evaluation
python scripts/eval.py

# Docker
docker compose up -d
```

---

*Document created for Blossom Banking Helper project reference*
