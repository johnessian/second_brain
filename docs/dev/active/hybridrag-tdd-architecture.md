# HybridRAG TDD Migration - Architecture Documentation

**Last Updated**: 2025-01-15
**Status**: Planning Complete
**Version**: 1.0

---

## Table of Contents

1. [Current System Architecture](#current-system-architecture)
2. [HybridRAG Additions](#hybridrag-additions)
3. [Data Model](#data-model)
4. [Dual-Mode Operation](#dual-mode-operation)
5. [API Endpoints](#api-endpoints)
6. [Code Organization](#code-organization)
7. [Test Organization](#test-organization)
8. [Technology Stack](#technology-stack)

---

## Current System Architecture

### Overview
```
┌─────────────────────────────────────────────────────────┐
│                    React Frontend                       │
│              (http://localhost:3000)                    │
└─────────────────────────────────────────────────────────┘
                         │
                         │ HTTP/REST
                         ▼
┌─────────────────────────────────────────────────────────┐
│                  FastAPI Backend                        │
│              (http://localhost:8000)                    │
│                                                          │
│  ┌──────────────────────────────────────────────┐      │
│  │            Router Layer                       │      │
│  │  - conversations.py (11 endpoints)           │      │
│  │  - speakers.py (3 endpoints)                 │      │
│  │  - segments.py (2 endpoints)                 │      │
│  │  - tags.py (8 endpoints)                     │      │
│  │  - health.py (2 endpoints)                   │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         Service Layer                         │      │
│  │  - conversation_service.py                   │      │
│  │  - speaker_service.py                        │      │
│  │  - segment_service.py                        │      │
│  │  - tag_service.py                            │      │
│  │  - file_service.py                           │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         External Integrations                 │      │
│  │  - transcription.py (WhisperX)               │      │
│  │  - summarization.py (OpenAI)                 │      │
│  │  - google_drive.py (Google Drive)            │      │
│  └──────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│               SQLite Database                           │
│          (transcriber-main.db)                          │
│                                                          │
│  Tables:                                                │
│  - conversations                                        │
│  - speakers                                             │
│  - transcript_segments                                  │
│  - tags                                                 │
│  - conversation_tag (association)                       │
└─────────────────────────────────────────────────────────┘
```

### Current Data Flow: Upload & Transcribe
```
1. User uploads audio file
   │
   ▼
2. File saved to uploads/
   │
   ▼
3. WhisperX transcribes (language detection or forced)
   │
   ▼
4. Pyannote diarizes (identifies speakers)
   │
   ▼
5. Segments & speakers saved to database
   │
   ▼
6. OpenAI generates title from transcript
   │
   ▼
7. Return conversation with segments
```

### Current Data Flow: Search/List
```
1. User requests conversation list
   │
   ▼
2. SQL query: SELECT * FROM conversations WHERE ...
   │
   ▼
3. Filter by tags, date, etc. (SQL WHERE clauses)
   │
   ▼
4. Return paginated results
```

---

## HybridRAG Additions

### New Components
```
┌─────────────────────────────────────────────────────────┐
│                  FastAPI Backend                        │
│                    (Enhanced)                           │
│                                                          │
│  ┌──────────────────────────────────────────────┐      │
│  │         NEW: Feature Flags                    │      │
│  │  - Feature flag middleware                   │      │
│  │  - Mode detection (legacy vs HybridRAG)      │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         NEW: Search Router                    │      │
│  │  - /search endpoint                          │      │
│  │  - Dual-mode routing                         │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         NEW: Embedding Service                │      │
│  │  - sentence-transformers/all-MiniLM-L6-v2   │      │
│  │  - PII detection & sanitization              │      │
│  │  - Batch embedding generation                │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         NEW: Vector Search Service            │      │
│  │  - ChromaDB integration                      │      │
│  │  - Cosine similarity search                  │      │
│  │  - Metadata filtering                        │      │
│  └──────────────────────────────────────────────┘      │
│                         │                                │
│  ┌──────────────────────────────────────────────┐      │
│  │         NEW: LLM Security Service             │      │
│  │  - Prompt injection detection                │      │
│  │  - Output sanitization                       │      │
│  │  - Rate limiting                             │      │
│  └──────────────────────────────────────────────┘      │
└─────────────────────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────┐
│          SQLite Database (Enhanced)                     │
│                                                          │
│  Existing Tables:                                       │
│  - conversations                                        │
│  - speakers                                             │
│  - transcript_segments                                  │
│  - tags                                                 │
│  - conversation_tag                                     │
│                                                          │
│  NEW Tables:                                            │
│  - conversation_embeddings                              │
│  - segment_embeddings                                   │
└─────────────────────────────────────────────────────────┘
                         │
                         │ (NEW)
                         ▼
┌─────────────────────────────────────────────────────────┐
│              ChromaDB Vector Store                      │
│          (backend/chroma_storage/)                      │
│                                                          │
│  Collections:                                           │
│  - conversations (conversation-level embeddings)        │
│  - segments (segment-level embeddings)                  │
└─────────────────────────────────────────────────────────┘
```

### HybridRAG Data Flow: Upload & Transcribe
```
1. User uploads audio file
   │
   ▼
2. File saved to uploads/
   │
   ▼
3. WhisperX transcribes
   │
   ▼
4. Pyannote diarizes
   │
   ▼
5. Segments & speakers saved to database
   │
   ▼
6. OpenAI generates title
   │
   ├─────────────────────────────────────┐
   │                                     │
   │ (LEGACY MODE)                (HYBRIDRAG MODE)
   │                                     │
   ▼                                     ▼
7. Return conversation          7a. Generate embeddings
                                    - Conversation title + summary
                                    - Each transcript segment
                                   │
                                   ▼
                                7b. Save embeddings to database
                                   │
                                   ▼
                                7c. Index in ChromaDB
                                   │
                                   ▼
                                7d. Return conversation
```

### HybridRAG Data Flow: Search
```
User submits search query
   │
   ├─────────────────────────────────────┐
   │                                     │
   │ (LEGACY MODE)                (HYBRIDRAG MODE)
   │                                     │
   ▼                                     ▼
SQL keyword search               1. Generate query embedding
   │                                    │
   │                                    ▼
   │                             2. Vector search in ChromaDB
   │                                - Cosine similarity
   │                                - Top-k results
   │                                    │
   │                                    ▼
   │                             3. Combine with SQL filters
   │                                - Date range
   │                                - Tags
   │                                - Speakers
   │                                    │
   ▼                                    ▼
Return results                   Return results
   │                                    │
   └─────────────────┬──────────────────┘
                     ▼
         Response includes X-Mode header
         (legacy or hybridrag)
```

---

## Data Model

### Existing Tables

#### conversations
```sql
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY,
    title TEXT,
    audio_file_path TEXT,
    language TEXT,
    transcription_date DATETIME,
    summary TEXT,
    created_at DATETIME,
    updated_at DATETIME
);
```

#### speakers
```sql
CREATE TABLE speakers (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER,
    original_name TEXT,
    friendly_name TEXT,
    created_at DATETIME,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);
```

#### transcript_segments
```sql
CREATE TABLE transcript_segments (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER,
    speaker_id INTEGER,
    start_time REAL,
    end_time REAL,
    text TEXT,
    created_at DATETIME,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (speaker_id) REFERENCES speakers(id) ON DELETE SET NULL
);
```

#### tags
```sql
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    parent_id INTEGER,
    created_at DATETIME,
    updated_at DATETIME,
    FOREIGN KEY (parent_id) REFERENCES tags(id) ON DELETE CASCADE
);
```

#### conversation_tag (association)
```sql
CREATE TABLE conversation_tag (
    conversation_id INTEGER,
    tag_id INTEGER,
    PRIMARY KEY (conversation_id, tag_id),
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES tags(id) ON DELETE CASCADE
);
```

### NEW Tables (Phase 2)

#### conversation_embeddings
```sql
CREATE TABLE conversation_embeddings (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    embedding JSON NOT NULL,          -- 384-dimensional vector as JSON
    embedding_model VARCHAR NOT NULL, -- "all-MiniLM-L6-v2"
    created_at DATETIME NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX ix_conversation_embeddings_conversation_id
    ON conversation_embeddings(conversation_id);
```

**Schema Details**:
- `embedding`: JSON array of 384 floats (e.g., `[0.123, -0.456, ...]`)
- `embedding_model`: Tracks which model generated the embedding (for future upgrades)
- `created_at`: Timestamp for tracking embedding generation
- Multiple embeddings per conversation allowed (for model upgrades)

#### segment_embeddings
```sql
CREATE TABLE segment_embeddings (
    id INTEGER PRIMARY KEY,
    segment_id INTEGER NOT NULL,
    embedding JSON NOT NULL,          -- 384-dimensional vector as JSON
    embedding_model VARCHAR NOT NULL, -- "all-MiniLM-L6-v2"
    created_at DATETIME NOT NULL,
    FOREIGN KEY (segment_id) REFERENCES transcript_segments(id) ON DELETE CASCADE
);

CREATE INDEX ix_segment_embeddings_segment_id
    ON segment_embeddings(segment_id);
```

### Entity Relationship Diagram (Enhanced)

```
┌─────────────────────┐
│   conversations     │
│─────────────────────│
│ id (PK)             │
│ title               │
│ audio_file_path     │
│ language            │
│ transcription_date  │
│ summary             │
└─────────────────────┘
          │
          │ 1:N
          │
          ├──────────────────────────────────┐
          │                                  │
          ▼                                  ▼
┌─────────────────────┐          ┌─────────────────────────┐
│     speakers        │          │ conversation_embeddings │ (NEW)
│─────────────────────│          │─────────────────────────│
│ id (PK)             │          │ id (PK)                 │
│ conversation_id (FK)│          │ conversation_id (FK)    │
│ original_name       │          │ embedding (JSON)        │
│ friendly_name       │          │ embedding_model         │
└─────────────────────┘          │ created_at              │
          │                      └─────────────────────────┘
          │ 1:N
          │
          ▼
┌─────────────────────┐
│ transcript_segments │
│─────────────────────│
│ id (PK)             │
│ conversation_id (FK)│
│ speaker_id (FK)     │
│ start_time          │
│ end_time            │
│ text                │
└─────────────────────┘
          │
          │ 1:N
          │
          ▼
┌─────────────────────┐
│ segment_embeddings  │ (NEW)
│─────────────────────│
│ id (PK)             │
│ segment_id (FK)     │
│ embedding (JSON)    │
│ embedding_model     │
│ created_at          │
└─────────────────────┘


┌─────────────────────┐
│        tags         │
│─────────────────────│
│ id (PK)             │
│ name                │
│ parent_id (FK)      │ (self-referential)
└─────────────────────┘
          │
          │ M:N
          │
          ▼
┌─────────────────────┐
│  conversation_tag   │
│─────────────────────│
│ conversation_id (FK)│
│ tag_id (FK)         │
└─────────────────────┘
```

---

## Dual-Mode Operation

### Mode Detection Flow
```
┌─────────────────────────────────┐
│   Application Startup           │
│   ./start [--new]               │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│   Parse Command Line Args       │
│   --new flag present?           │
└─────────────────────────────────┘
                │
         ┌──────┴──────┐
         │             │
        Yes           No
         │             │
         ▼             ▼
export HYBRIDRAG_    (default)
ENABLED=true         false
         │             │
         └──────┬──────┘
                ▼
┌─────────────────────────────────┐
│   FastAPI Startup               │
│   Load settings from .env       │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│   Feature Flag Middleware       │
│   Reads HYBRIDRAG_ENABLED       │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│   Every API Response            │
│   X-Mode: legacy | hybridrag    │
└─────────────────────────────────┘
```

### Request Routing Pattern
```python
# Example: Search endpoint
@router.get("/search")
async def search_conversations(query: str):
    """Search conversations - dual mode support"""
    from services.feature_flags import is_hybridrag_enabled

    if is_hybridrag_enabled():
        # HybridRAG: Vector + SQL search
        return await _search_hybridrag(query)
    else:
        # LEGACY: SQL-only search - DELETE ON ROLLOVER
        return await _search_legacy(query)
```

### Mode Comparison Matrix

| Feature | Legacy Mode | HybridRAG Mode |
|---------|-------------|----------------|
| **Search** | SQL keyword LIKE | Vector similarity + SQL |
| **Performance** | Fast (indexed SQL) | Slower (embedding generation) |
| **Relevance** | Exact matches only | Semantic understanding |
| **Dependencies** | SQLite only | SQLite + ChromaDB + sentence-transformers |
| **Storage** | Minimal | Higher (embeddings) |
| **API Endpoints** | 27 endpoints | 28 endpoints (+search) |
| **Response Headers** | X-Mode: legacy | X-Mode: hybridrag |
| **Feature Parity** | Full functionality | Full functionality + RAG |

---

## API Endpoints

### Existing Endpoints (27)

#### System (2)
- `GET /` - API root (welcome message)
- `GET /health` - Liveness probe

#### Health Checks (1)
- `GET /health/ready` - Readiness probe

#### Conversations (11)
- `GET /conversations/` - List conversations
- `GET /conversations/{id}` - Get conversation details
- `POST /conversations/upload_audio` - Upload audio file
- `POST /conversations/upload_audio_url` - Upload from URL
- `POST /conversations/upload_youtube` - Upload from YouTube
- `POST /conversations/{id}/regenerate` - Re-transcribe
- `POST /conversations/{id}/summarize` - Generate summary
- `POST /conversations/{id}/regenerate_title` - Regenerate title
- `POST /conversations/{id}/regenerate_summary` - Regenerate summary
- `POST /conversations/{id}/save-to-gdrive` - Export to Google Drive
- `DELETE /conversations/{id}` - Delete conversation

#### Speakers (3)
- `PUT /conversations/{id}/speakers` - Rename speaker
- `POST /conversations/{id}/speakers/{source_id}/merge` - Merge speakers
- `DELETE /conversations/{id}/speakers/{id}` - Delete speaker

#### Segments (2)
- `POST /conversations/{id}/segments/{segment_id}/reassign` - Reassign segment
- `DELETE /conversations/{id}/segments/{segment_id}` - Delete segment

#### Tags (8)
- `GET /tags` - List all tags
- `POST /tags/` - Create tag
- `PATCH /tags/{id}` - Update tag
- `DELETE /tags/{id}` - Delete tag
- `GET /conversations/{id}/tags` - Get conversation tags
- `POST /conversations/{id}/tags` - Assign tags
- `DELETE /conversations/{id}/tags/{tag_id}` - Remove tag
- `GET /tags/{id}/conversations` - Get tagged conversations

### NEW Endpoints (Phase 5)

#### Search (1)
```python
GET /search
```

**Query Parameters**:
- `query` (required): Search query string
- `limit` (optional): Max results (default: 10)
- `offset` (optional): Pagination offset (default: 0)
- `date_from` (optional): Filter by date range
- `date_to` (optional): Filter by date range
- `tags` (optional): Filter by tag IDs
- `speakers` (optional): Filter by speaker IDs

**Response (Legacy Mode)**:
```json
{
  "mode": "legacy",
  "query": "budget meeting",
  "results": [
    {
      "conversation_id": 123,
      "title": "Q4 Budget Planning",
      "relevance_score": null,
      "matched_segments": [
        {
          "segment_id": 456,
          "text": "We need to discuss the budget...",
          "speaker": "John Doe",
          "start_time": 12.5,
          "end_time": 15.2
        }
      ]
    }
  ],
  "total": 1
}
```

**Response (HybridRAG Mode)**:
```json
{
  "mode": "hybridrag",
  "query": "budget meeting",
  "results": [
    {
      "conversation_id": 123,
      "title": "Q4 Budget Planning",
      "relevance_score": 0.876,
      "matched_segments": [
        {
          "segment_id": 456,
          "text": "We need to discuss the budget...",
          "speaker": "John Doe",
          "start_time": 12.5,
          "end_time": 15.2,
          "similarity_score": 0.923
        }
      ]
    },
    {
      "conversation_id": 789,
      "title": "Financial Review",
      "relevance_score": 0.745,
      "matched_segments": [...]
    }
  ],
  "total": 2
}
```

**Headers**:
- `X-Mode: legacy` or `X-Mode: hybridrag`

---

## Code Organization

### Directory Structure (Enhanced)

```
backend/
├── main.py                     (register routes, middleware)
├── config.py                   (settings + HYBRIDRAG_ENABLED)
├── dependencies.py             (dependency injection)
├── database.py                 (SQLAlchemy setup)
├── models.py                   (ORM models + embeddings)
├── schemas.py                  (Pydantic schemas)
│
├── routers/
│   ├── health.py               (health checks)
│   ├── conversations.py        (conversation endpoints)
│   ├── speakers.py             (speaker endpoints)
│   ├── segments.py             (segment endpoints)
│   ├── tags.py                 (tag endpoints)
│   └── search.py               (NEW - search endpoint)
│
├── services/
│   ├── conversation_service.py (business logic)
│   ├── speaker_service.py
│   ├── segment_service.py
│   ├── tag_service.py
│   ├── file_service.py
│   ├── feature_flags.py        (NEW - mode detection)
│   ├── embedding_service.py    (NEW - embedding generation)
│   ├── vector_search_service.py(NEW - ChromaDB integration)
│   ├── llm_security.py         (NEW - security hardening)
│   ├── rate_limiter.py         (NEW - rate limiting)
│   └── metrics_service.py      (NEW - monitoring)
│
├── middleware/
│   ├── error_handler.py        (global exception handling)
│   └── feature_flag_middleware.py (NEW - X-Mode header)
│
├── utils/
│   └── exceptions.py           (custom exceptions)
│
├── migrations/                 (Alembic migrations)
│   └── versions/
│       └── xxx_add_embeddings_tables.py (NEW - Phase 2)
│
├── tests/
│   ├── conftest.py             (shared fixtures)
│   ├── test_baseline.py        (4 integration tests)
│   │
│   ├── test_api_contracts/     (NEW - Phase 0)
│   │   └── test_all_endpoints.py
│   │
│   ├── test_security/          (NEW - Phase 0)
│   │   └── test_baseline_security.py
│   │
│   ├── test_dual_mode/         (NEW - Phase 0)
│   │   └── test_comparison_framework.py
│   │
│   ├── test_migrations/        (NEW - Phase 0)
│   │   ├── test_migration_framework.py
│   │   └── test_add_embeddings_tables.py (NEW - Phase 2)
│   │
│   ├── test_performance/       (NEW - Phase 0)
│   │   └── test_baseline_benchmarks.py
│   │
│   ├── test_services/
│   │   ├── test_conversation_service.py
│   │   ├── test_speaker_service.py
│   │   ├── test_segment_service.py
│   │   ├── test_tag_service.py
│   │   ├── test_feature_flags.py        (NEW - Phase 1)
│   │   ├── test_embedding_service.py    (NEW - Phase 3)
│   │   ├── test_vector_search_service.py(NEW - Phase 4)
│   │   └── test_llm_security.py         (NEW - Phase 7)
│   │
│   └── test_integration/
│       ├── test_workflows.py
│       ├── test_speaker_operations.py
│       ├── test_tag_operations.py
│       ├── test_error_handling.py
│       ├── test_export_operations.py
│       ├── test_health_checks.py
│       └── test_search_workflows.py     (NEW - Phase 5)
│
├── uploads/                    (audio files)
├── chroma_storage/             (NEW - ChromaDB persistence)
│
├── requirements.txt            (dependencies)
├── run_tests.sh                (CI/CD test runner)
└── test.sh                     (dev test runner)
```

### Legacy Code Marking Convention

**Mark legacy-only code for deletion**:
```python
# LEGACY FUNCTION - DELETE ON ROLLOVER
def search_legacy(query: str):
    """SQL keyword search (legacy mode only)"""
    # Implementation...
    pass
```

**Mark dual-mode code for simplification**:
```python
# SIMPLIFY ON ROLLOVER - Remove else branch
def search_conversations(query: str):
    if is_hybridrag_enabled():
        return search_hybridrag(query)
    else:
        # LEGACY - DELETE ON ROLLOVER
        return search_legacy(query)
```

**Mark files for deletion**:
```python
# FILE: services/legacy_search.py
# DELETE ENTIRE FILE ON ROLLOVER
```

### Files to Delete on Rollover

Document in `LEGACY_REMOVAL.md`:
- Any file marked "DELETE ENTIRE FILE ON ROLLOVER"
- Test files for legacy-only functionality
- Legacy-specific utilities

### Files to Simplify on Rollover

Document in `LEGACY_SIMPLIFICATION.md`:
- Files with dual-mode branching
- Remove `if is_hybridrag_enabled()` checks
- Remove legacy function implementations
- Simplify to single code path

---

## Test Organization

### Test Directory Structure

```
tests/
├── conftest.py                 (shared fixtures, test database setup)
│
├── test_api_contracts/         (API contract tests)
│   └── test_all_endpoints.py   (27 endpoint tests)
│
├── test_security/              (Security tests)
│   ├── test_baseline_security.py (input validation, file upload)
│   └── test_owasp_llm.py       (OWASP Top 10 for LLMs)
│
├── test_dual_mode/             (Dual-mode comparison tests)
│   ├── test_comparison_framework.py (base classes)
│   └── test_search_parity.py   (search equivalence)
│
├── test_migrations/            (Migration tests)
│   ├── test_migration_framework.py (helpers)
│   └── test_add_embeddings_tables.py (schema validation)
│
├── test_performance/           (Performance benchmarks)
│   └── test_baseline_benchmarks.py (baselines + comparisons)
│
├── test_services/              (Unit tests for services)
│   ├── test_conversation_service.py
│   ├── test_speaker_service.py
│   ├── test_segment_service.py
│   ├── test_tag_service.py
│   ├── test_file_service.py
│   ├── test_feature_flags.py
│   ├── test_embedding_service.py
│   ├── test_vector_search_service.py
│   ├── test_llm_security.py
│   └── test_rate_limiter.py
│
└── test_integration/           (Integration tests)
    ├── test_workflows.py
    ├── test_speaker_operations.py
    ├── test_tag_operations.py
    ├── test_error_handling.py
    ├── test_export_operations.py
    ├── test_health_checks.py
    └── test_search_workflows.py
```

### Test Execution Matrix

| Test Suite | Legacy Mode | HybridRAG Mode | Purpose |
|-------------|-------------|----------------|---------|
| **API Contracts** | ✅ | ✅ | Ensure all endpoints work |
| **Security** | ✅ | ✅ | Validate security measures |
| **Dual-Mode** | ✅ | ✅ | Compare results between modes |
| **Migrations** | ✅ | ✅ | Ensure safe schema changes |
| **Performance** | ✅ | ✅ | Compare performance |
| **Services** | ✅ | ✅ | Unit test business logic |
| **Integration** | ✅ | ✅ | Test workflows end-to-end |

### Test Execution Commands

```bash
# Run all tests (current mode)
pytest backend/tests/ -v --cov=backend --cov-report=html --cov-fail-under=82

# Run by test suite
pytest backend/tests/test_api_contracts/ -v
pytest backend/tests/test_security/ -v
pytest backend/tests/test_dual_mode/ -v
pytest backend/tests/test_migrations/ -v
pytest backend/tests/test_performance/ -v
pytest backend/tests/test_services/ -v
pytest backend/tests/test_integration/ -v

# Run by mode
HYBRIDRAG_ENABLED=false pytest backend/tests/ -v    # Legacy
HYBRIDRAG_ENABLED=true pytest backend/tests/ -v     # HybridRAG

# Run both modes (custom script)
./run_tests_dual_mode.sh

# Run only fast tests (exclude slow integration/benchmarks)
pytest backend/tests/ -v -m "not slow"

# Run only security tests
pytest backend/tests/test_security/ -v

# Coverage report
pytest backend/tests/ --cov=backend --cov-report=html
open htmlcov/index.html
```

---

## Technology Stack

### Core Framework
- **FastAPI**: Web framework (asynchronous, high-performance)
- **SQLAlchemy**: ORM for database operations
- **Alembic**: Database migrations
- **Pydantic**: Data validation and settings

### Database
- **SQLite**: Primary database (file-based, local)
- **ChromaDB**: Vector database (persistent, local)

### AI/ML Components

#### Transcription
- **WhisperX**: Audio transcription with language detection
- **Pyannote**: Speaker diarization (requires HF_TOKEN)

#### Summarization
- **OpenAI API**: GPT-3.5-turbo or GPT-4 for summaries and titles

#### Embeddings (NEW)
- **sentence-transformers**: Embedding generation library
- **all-MiniLM-L6-v2**: Embedding model
  - Dimensions: 384
  - Speed: Fast (CPU or GPU)
  - Size: ~80MB download
  - Performance: Good for semantic similarity

#### Vector Search (NEW)
- **ChromaDB**: Vector database
  - Storage: Persistent (survives restarts)
  - Search: Cosine similarity
  - Filtering: Metadata-based
  - API: Python-native

### Security (NEW)
- **Pattern-based detection**: Regex for PII, prompt injection
- **Rate limiting**: Custom implementation (10 req/min default)
- **Input validation**: Pydantic schemas
- **Output sanitization**: HTML entity encoding

### Testing
- **pytest**: Test framework
- **pytest-cov**: Coverage reporting
- **FastAPI TestClient**: API testing
- **Factory Boy**: Test data generation (optional)

### Frontend
- **React**: UI framework
- **axios**: HTTP client
- **Create React App**: Build tooling

### Development Tools
- **uvicorn**: ASGI server
- **black**: Code formatting (optional)
- **flake8**: Linting (optional)

### Dependencies (NEW in requirements.txt)

```txt
# Existing dependencies
fastapi==0.104.1
uvicorn[standard]==0.24.0
sqlalchemy==2.0.23
alembic==1.12.1
pydantic==2.5.0
pydantic-settings==2.1.0
openai==1.3.5
# ... other existing ...

# NEW: Embeddings
sentence-transformers==2.2.2

# NEW: Vector Database
chromadb==0.4.15

# NEW: Security
# (no new packages - using built-in regex, custom rate limiting)

# Testing (existing + new)
pytest==7.4.3
pytest-cov==4.1.0
pytest-asyncio==0.21.1
httpx==0.25.1  # for async test client
```

---

## Architecture Diagrams

### Component Interaction (HybridRAG Mode)

```
┌──────────────┐
│   Frontend   │
└──────────────┘
       │
       │ GET /search?query=budget
       ▼
┌──────────────────────────────────────────┐
│           FastAPI Backend                │
│                                          │
│  ┌────────────────────────────────┐     │
│  │  Feature Flag Middleware       │     │
│  │  (adds X-Mode: hybridrag)      │     │
│  └────────────────────────────────┘     │
│                │                         │
│                ▼                         │
│  ┌────────────────────────────────┐     │
│  │    Search Router               │     │
│  │  (routes to HybridRAG path)    │     │
│  └────────────────────────────────┘     │
│                │                         │
│                ▼                         │
│  ┌────────────────────────────────┐     │
│  │  LLM Security Service          │     │
│  │  (sanitize query, check rate)  │     │
│  └────────────────────────────────┘     │
│                │                         │
│                ▼                         │
│  ┌────────────────────────────────┐     │
│  │  Embedding Service             │     │
│  │  (query → embedding vector)    │     │
│  └────────────────────────────────┘     │
│                │                         │
│                ▼                         │
│  ┌────────────────────────────────┐     │
│  │  Vector Search Service         │     │
│  │  (ChromaDB cosine search)      │     │
│  └────────────────────────────────┘     │
│                │                         │
│                ▼                         │
│  ┌────────────────────────────────┐     │
│  │  Conversation Service          │     │
│  │  (enrich with metadata)        │     │
│  └────────────────────────────────┘     │
│                │                         │
└────────────────┼─────────────────────────┘
                 │
                 ▼
┌────────────────────────────────────────────┐
│  ChromaDB + SQLite                         │
│  (vector search + metadata retrieval)      │
└────────────────────────────────────────────┘
                 │
                 ▼
┌────────────────────────────────────────────┐
│  Response with results                     │
│  X-Mode: hybridrag                         │
└────────────────────────────────────────────┘
```

---

## Performance Considerations

### Legacy Mode Performance
- **Search**: Fast (SQL LIKE with indexes)
- **Storage**: Minimal (no embeddings)
- **Startup**: Fast (no model loading)
- **Memory**: Low (~200MB)

### HybridRAG Mode Performance
- **Search**: Slower (embedding generation + vector search)
  - Query embedding: ~10-50ms (CPU)
  - Vector search: ~50-200ms (depends on corpus size)
  - Total: ~100-300ms
- **Storage**: Higher (embeddings stored)
  - Per conversation: ~1.5KB (384 floats × 4 bytes)
  - Per segment: ~1.5KB
- **Startup**: Slower (model loading)
  - sentence-transformers model: ~2-5 seconds
  - ChromaDB initialization: ~1 second
  - Total: ~3-6 seconds
- **Memory**: Higher (~500MB with model loaded)

### Acceptable Performance Thresholds
- Search latency: ≤500ms (p95)
- Upload processing: ≤20% slower than legacy
- Memory usage: ≤1GB
- Startup time: ≤10 seconds

---

## Security Architecture

### Defense in Depth (Layers)

```
┌─────────────────────────────────────────┐
│  Layer 1: Input Validation              │
│  - Pydantic schemas                     │
│  - Type checking                        │
│  - Length limits                        │
└─────────────────────────────────────────┘
                 ▼
┌─────────────────────────────────────────┐
│  Layer 2: Security Service              │
│  - Prompt injection detection           │
│  - PII detection                        │
│  - Rate limiting                        │
└─────────────────────────────────────────┘
                 ▼
┌─────────────────────────────────────────┐
│  Layer 3: Business Logic                │
│  - Authorization checks                 │
│  - Data access controls                 │
└─────────────────────────────────────────┘
                 ▼
┌─────────────────────────────────────────┐
│  Layer 4: Output Sanitization           │
│  - HTML encoding                        │
│  - PII redaction                        │
│  - Error message filtering              │
└─────────────────────────────────────────┘
```

---

## Deployment Topology

### Current Deployment (Local)
```
┌──────────────────────────────────────┐
│      Host Machine (WSL2)             │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Backend (port 8000)           │ │
│  │  - FastAPI + WhisperX          │ │
│  │  - SQLite DB                   │ │
│  └────────────────────────────────┘ │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Frontend (port 3000)          │ │
│  │  - React dev server            │ │
│  └────────────────────────────────┘ │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Files                         │ │
│  │  - uploads/                    │ │
│  │  - transcriber-main.db         │ │
│  └────────────────────────────────┘ │
└──────────────────────────────────────┘
```

### HybridRAG Deployment (Local)
```
┌──────────────────────────────────────┐
│      Host Machine (WSL2)             │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Backend (port 8000)           │ │
│  │  - FastAPI + WhisperX          │ │
│  │  - sentence-transformers       │ │
│  │  - SQLite DB                   │ │
│  │  - ChromaDB                    │ │
│  └────────────────────────────────┘ │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Frontend (port 3000)          │ │
│  │  - React dev server            │ │
│  └────────────────────────────────┘ │
│                                      │
│  ┌────────────────────────────────┐ │
│  │  Files                         │ │
│  │  - uploads/                    │ │
│  │  - transcriber-main.db         │ │
│  │  - chroma_storage/             │ │ (NEW)
│  └────────────────────────────────┘ │
└──────────────────────────────────────┘
```

---

## Conclusion

This architecture documentation provides a complete reference for the HybridRAG TDD migration. Key takeaways:

1. **Dual-mode operation** ensures safe migration with zero risk
2. **New components** (embeddings, vector search, security) are additive
3. **Data model** extends existing schema without breaking changes
4. **Test organization** supports comprehensive validation
5. **Code organization** enables clean legacy removal

Refer to other documentation files for:
- **hybridrag-tdd-context.md**: Master context and planning details
- **hybridrag-tdd-tasks.md**: Detailed task breakdown
- **hybridrag-security-requirements.md**: OWASP security details
- **hybridrag-research-findings.md**: Research notes and sources
- **next-steps.md**: Immediate action items

---

**Document Version**: 1.0
**Last Updated**: 2025-01-15
**Author**: Claude (planning session)
