# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A local self-hosted transcription application that processes audio/video files using WhisperX for transcription with speaker diarization, OpenAI for summarization, and provides a hierarchical tagging system for organization.

**Architecture:** FastAPI backend + React frontend with SQLite database

**Current Version:** Phase 13 Complete (Technical Debt Sprint)

---

## Recent Changes (Phase 13 - Technical Debt Sprint)

Phase 13 was a 6-week technical debt sprint completed in November 2025:

### Week 1-2: Critical Fixes & AI Model Modernization
- Security-critical dependency updates (cryptography, certifi, idna)
- Pyannote upgraded to 3.4.0 (eliminates deprecation warnings)
- WhisperX upgraded to 3.7.4 with large-v3-turbo model (6x faster)
- Fixed deprecated `datetime.utcnow()` calls
- Database session management improvements

### Week 3: Configuration Modernization
- All `os.getenv()` calls migrated to centralized `config.py`
- Type-safe configuration with Pydantic Settings validation
- Proper logging configuration with request ID tracing

### Week 4: Architecture Modernization
- **Repository Pattern** implemented for all data access
- **Event Bus** system for domain events (conversation.created, speaker.merged, etc.)
- Dependency injection throughout service layer
- Clean separation: Routers → Services → Repositories → ORM

### Week 5: Testing Hardening
- 159 total tests (94.3% pass rate)
- Error path tests for OpenAI, WhisperX, and database failures
- OWASP Top 10 security tests
- Performance benchmarks with pytest-benchmark
- Concurrency tests

### Week 6: Documentation & Docker
- Comprehensive endpoint documentation with curl examples
- Architecture Decision Records (ADRs) in `docs/adr/`
- Docker configuration (Dockerfile, docker-compose.yml)
- Deployment guide in `docs/DEPLOYMENT.md`
- CI/CD pipeline in `.github/workflows/ci.yml`

---

## ⚠️ CRITICAL DEVELOPMENT PROTOCOL

**MANDATORY REQUIREMENT - READ FIRST:**

When working on this codebase, you **MUST** follow this protocol:

1. **ASK BEFORE IMPLEMENTING**: Before making any code changes, plans, or sub-plans, ask the user ALL questions you have about:
   - Requirements and expected behavior
   - Implementation choices and alternatives
   - Architecture decisions
   - Trade-offs between approaches
   - Edge cases and error handling
   - Testing strategies

2. **DO NOT PROCEED WITH QUESTIONS**: If you have ANY questions or uncertainties, **STOP** and ask the user. Do NOT:
   - Assume the user's preferences
   - Make implementation choices without explicit confirmation
   - Proceed with "best guesses"
   - Start coding before all requirements are clear

3. **WAIT FOR ANSWERS**: Only proceed with implementation AFTER:
   - All your questions have been answered
   - Requirements are crystal clear
   - Implementation approach is approved
   - You have explicit user confirmation to proceed

**Why This Matters**: This ensures we build exactly what the user wants, avoid rework, and maintain alignment between expectations and implementation.

**Example Good Practice**:
- ✅ "I have 3 questions about the error handling approach before I start coding..."
- ✅ "Should I use approach A (pros/cons) or approach B (pros/cons)?"
- ✅ "Here's my implementation plan. Does this match your expectations?"

**Example Bad Practice**:
- ❌ "I'll assume you want X and implement it..."
- ❌ "Starting implementation now..." (without asking clarifying questions)
- ❌ "I made implementation choice Y because it seemed reasonable..."

---

## Development Commands

### Start Full Application

**Start both backend and frontend:**
```bash
./start
```
This starts both servers and keeps them running. Press Ctrl+C to stop both.

### Backend

**Start backend server only:**
```bash
./be_start
```
Or manually:
```bash
LD_LIBRARY_PATH=/home/ionut/16-transcripter/backend/venv/lib/python3.12/site-packages/nvidia/cudnn/lib:$LD_LIBRARY_PATH backend/venv/bin/uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Run backend from backend/ directory:**
```bash
cd backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Install dependencies:**
```bash
cd backend
pip install -r requirements.txt
```

### Frontend

**Start frontend server:**
```bash
cd frontend
npm start
```

**Install dependencies:**
```bash
cd frontend
npm install
```

**Run tests:**
```bash
cd frontend
npm test
```

**Build for production:**
```bash
cd frontend
npm build
```

## Architecture

### Backend Structure (Modular)

**Core Application:**
- **main.py** (70 lines) - FastAPI app setup, CORS config, router registration, error handling
- **config.py** - Centralized configuration with Pydantic Settings
- **dependencies.py** - Dependency injection functions (get_db)
- **database.py** - SQLAlchemy database setup and session management
- **models.py** - SQLAlchemy ORM models (Conversation, Speaker, TranscriptSegment, Tag)
- **schemas.py** - Pydantic schemas for request/response validation

**Repository Layer** (data access - Phase 13):
- **repositories/base.py** - Generic BaseRepository with CRUD operations
- **repositories/conversation_repository.py** - Conversation data access
- **repositories/speaker_repository.py** - Speaker data access
- **repositories/segment_repository.py** - Segment data access
- **repositories/tag_repository.py** - Tag and tag assignment data access

**Service Layer** (business logic):
- **services/conversation_service.py** - Conversation CRUD, transcription processing, title/summary generation
- **services/speaker_service.py** - Speaker rename, merge, delete operations
- **services/segment_service.py** - Segment reassignment and deletion
- **services/tag_service.py** - Tag hierarchy management and conversation-tag assignments
- **services/file_service.py** - File upload, download, and cleanup operations

**Event System** (Phase 13):
- **events.py** - Domain event bus with publish/subscribe pattern
- Events: conversation.created, transcription_complete, speaker.merged, tag.assigned, etc.

**Router Layer** (API endpoints):
- **routers/health.py** - Health check endpoints (liveness, readiness probes)
- **routers/conversations.py** - Conversation endpoints (upload, regenerate, summarize, delete)
- **routers/speakers.py** - Speaker management endpoints (rename, merge, delete)
- **routers/segments.py** - Segment operations endpoints (reassign, delete)
- **routers/tags.py** - Tag management and tag-conversation assignment endpoints

**Utilities & Middleware:**
- **utils/exceptions.py** - Custom exception classes for domain errors
- **middleware/error_handler.py** - Global exception handling middleware

**External Integrations:**
- **transcription.py** - WhisperX integration for audio transcription and speaker diarization
- **summarization.py** - OpenAI API integration for generating conversation summaries and titles
- **prompts.py** - Prompt templates for LLM summarization
- **google_drive.py** - Google Drive API integration (optional)

**Testing** (159 tests, 75%+ coverage):
- **tests/conftest.py** - Shared test fixtures and database setup
- **tests/test_baseline.py** - 4 baseline integration tests
- **tests/test_services/** - Service unit tests (one file per service)
- **tests/test_integration/** - Integration tests (workflows, speaker ops, tag ops, error handling, export ops, health checks)
- **tests/test_error_paths/** - Error handling tests (OpenAI, WhisperX, database) - Phase 13
- **tests/test_security/** - OWASP Top 10 security tests - Phase 13
- **tests/test_performance/** - Benchmarks and concurrency tests - Phase 13

**Development Tools:**
- **run_tests.sh** - CI/CD test runner with 75% coverage enforcement
- **test.sh** - Quick development test runner
- **migrations/** - Alembic migrations for database schema changes

### Data Model

**Conversation** → **TranscriptSegments** ← **Speaker**
- Each Conversation has multiple TranscriptSegments and Speakers
- Segments link to a Speaker via speaker_id foreign key
- Speakers have original_name (from diarization) and friendly_name (user-editable)

**Hierarchical Tags:**
- Tags form a tree structure with parent_id relationships
- Special tags: "Root" (top-level parent) and "Uncategorized" (default)
- Many-to-many relationship with Conversations via conversation_tag association table
- Tags must have unique names within the same parent level

### Audio Processing Flow

1. **Upload** - Audio file uploaded via `/conversations/upload_audio`, `/conversations/upload_audio_url`, or `/conversations/upload_youtube`
2. **Transcription** - WhisperX processes audio with language detection (or forced language: 'en', 'ro', 'cs')
3. **Diarization** - Pyannote identifies speakers (requires HF_TOKEN in .env)
4. **Database Storage** - Segments and speakers saved to DB
5. **Title Generation** - OpenAI generates conversation title from transcript
6. **Summarization** - On-demand via `/conversations/{id}/summarize`

### Environment Variables

Required in `backend/.env`:
- `DATABASE_URL` - SQLite or PostgreSQL connection string
- `HF_TOKEN` - Hugging Face token for Pyannote diarization models
- `OPENAI_API_KEY` - For summarization and title generation
- `SUMMARY_MODEL` - Model to use (default: gpt-3.5-turbo)
- `MAX_SUMMARY_TOKENS` - Token limit for summaries
- `WHISPER_MODEL_SIZE` - Whisper model (default: large-v3-turbo)
- `HYBRIDRAG_ENABLED` - Enable semantic search (default: false)

### Current Model Versions (Phase 13)

```
WhisperX: 3.7.4
Whisper Model: large-v3-turbo (6x faster than large-v2)
Pyannote Audio: 3.4.0
PyTorch: 2.8.0+cu128
Python: 3.12.3
```

### Dependency Version Policy

**Philosophy**: Use the latest stable versions of all dependencies without version pinning unless there's a specific, unmitigatable breaking change.

**Rationale**:
- **Security**: Latest versions include critical security fixes and CVE patches
- **Features**: Access to newest capabilities and performance improvements
- **Maintainability**: Reduced technical debt from outdated dependencies
- **Best Practices**: Breaking changes should be addressed through code updates, not version avoidance

**Version Management**:
- **No version pinning** unless specific incompatibility exists
- **Regular updates** via `pip install --upgrade`
- **Security monitoring** for critical dependencies
- **Immediate updates** for security-critical fixes

**Current Minimum Versions**:
- **FastAPI**: `>=0.118.2` (ensures modern dependency exception handling pattern)
- **Other dependencies**: No version constraints unless incompatibility

### FastAPI Modern Dependency Pattern

**Version**: 0.118.2 or higher (using latest available)

**Required Pattern**: This project uses the modern FastAPI pattern for yield-based dependencies with proper exception handling.

**Dependency Pattern**:
```python
def get_db():
    """Database session dependency with modern exception handling."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()  # Rollback transaction on error
        raise          # Re-raise for FastAPI to handle
    finally:
        db.close()     # Always close session
```

**Why This Matters**:
- **Memory Safety**: Prevents database connection pool leaks
- **Security**: Prevents DoS via resource exhaustion (OWASP LLM10)
- **Transaction Integrity**: Ensures proper rollback on errors
- **Exception Handling**: Allows FastAPI to properly log and handle exceptions

**Implementation**: All database dependencies in `backend/dependencies.py` follow this pattern.

**Installation**:
```bash
cd backend
pip install --upgrade -r requirements.txt
```

### Frontend Structure

- **App.js** - Main application component with conversation list and detail views
- **components/** - React components for UI elements
- Built with Create React App using react-scripts
- Uses axios for API calls to backend at `http://localhost:8000`

### Key API Endpoints

**Total: 38 endpoints across 9 routers**

**System:**
- `GET /` - API root endpoint (welcome message)

**Health Checks:**
- `GET /health` - Liveness probe (application is running)
- `GET /health/ready` - Readiness probe (can serve traffic, checks DB and models)

**Metrics & Observability:** (5 endpoints - Phase 8)
- `GET /metrics/summary` - Overall system metrics summary
- `GET /metrics/embeddings` - Embedding generation statistics
- `GET /metrics/search` - Search performance metrics
- `GET /metrics/costs` - API cost breakdown by service
- `GET /metrics/errors` - Error statistics and recent errors

**Conversation Management:** (11 endpoints)
- `GET /conversations/` - List all conversations with pagination
- `GET /conversations/{id}` - Get conversation details with segments and speakers
- `POST /conversations/upload_audio` - Upload audio file for transcription
- `POST /conversations/upload_audio_url` - Download and transcribe from URL
- `POST /conversations/upload_youtube` - Download and transcribe YouTube video
- `POST /conversations/{id}/regenerate` - Re-transcribe with optional language parameter
- `POST /conversations/{id}/summarize` - Generate AI summary
- `POST /conversations/{id}/regenerate_title` - Regenerate AI-generated title
- `POST /conversations/{id}/regenerate_summary` - Regenerate AI-generated summary
- `POST /conversations/{id}/save-to-gdrive` - Export transcript to Google Drive (SRT format)
- `DELETE /conversations/{id}` - Delete conversation and audio file

**Speaker Management:** (3 endpoints)
- `PUT /conversations/{id}/speakers` - Rename speaker (update friendly_name)
- `POST /conversations/{id}/speakers/{source_id}/merge` - Merge two speakers
- `DELETE /conversations/{id}/speakers/{id}` - Delete speaker and associated segments

**Segment Management:** (2 endpoints)
- `POST /conversations/{id}/segments/{segment_id}/reassign` - Reassign segment to different speaker
- `DELETE /conversations/{id}/segments/{segment_id}` - Delete transcript segment

**Tag Management:** (8 endpoints)
- `GET /tags` - Get all tags (hierarchical tree structure)
- `POST /tags/` - Create new tag
- `PATCH /tags/{id}` - Update tag name or parent
- `DELETE /tags/{id}` - Delete tag (must have no children or conversations)
- `GET /conversations/{id}/tags` - Get tags assigned to conversation
- `POST /conversations/{id}/tags` - Assign tags to conversation
- `DELETE /conversations/{id}/tags/{tag_id}` - Remove tag from conversation
- `GET /tags/{id}/conversations` - Get all conversations with specific tag

## Database Location (CRITICAL - Read First!)

**⚠️ IMPORTANT: Always verify database location from configuration, not assumptions!**

### Correct Database Path

The SQLite database is located at **PROJECT ROOT**, not in the backend directory:

```
CORRECT: /home/ionut/16-transcripter/transcriber-main.db
WRONG:   /home/ionut/16-transcripter/backend/transcriber-main.db ❌
```

### How to Find Database Location

**ALWAYS read from `.env` file:**
```bash
# View database configuration
cat backend/.env | grep DATABASE_URL

# Shows:
DATABASE_URL=sqlite:////home/ionut/16-transcripter/transcriber-main.db
```

### Verify Database State

**Before making ANY assumptions about the database, run:**
```bash
cd backend
python scripts/verify_database.py
```

**Output shows:**
- Database file path (from .env)
- File size and modification time
- Table counts (conversations, segments, embeddings)
- Migration status and requirements

### Database Access

**Using SQLite CLI (absolute path):**
```bash
# CORRECT - Use absolute path
sqlite3 /home/ionut/16-transcripter/transcriber-main.db "SELECT COUNT(*) FROM conversations;"

# WRONG - Don't assume location
sqlite3 transcriber-main.db "SELECT COUNT(*) FROM conversations;"  # May fail!
```

**From Python code:**
```python
# Configuration automatically loads from .env
from backend.config import settings
# DATABASE_URL is parsed by SQLAlchemy
```

### Current Database State (as of 2025-11-16)

```
✅ Conversations: 29
✅ Transcript Segments: 13,636
✅ Speakers: 99
✅ Tags: 3
❌ Conversation Embeddings: 0 (requires migration for HybridRAG)
❌ Segment Embeddings: 0 (requires migration for HybridRAG)
```

### HybridRAG Migration

If you've enabled HybridRAG mode (`HYBRIDRAG_ENABLED=true`), existing conversations need embeddings:

**Quick migration:**
```bash
# 1. Enable HybridRAG
export HYBRIDRAG_ENABLED=true

# 2. Run migration (~11 minutes for current data)
curl -X POST http://localhost:8000/conversations/batch-embed

# 3. Verify
python backend/scripts/verify_database.py
```

**See also:**
- `backend/docs/MIGRATION_QUICK_START.md` - Step-by-step migration guide
- `backend/docs/MIGRATION_PLAN.md` - Comprehensive migration documentation
- `backend/docs/RETROSPECTIVE_DATABASE_LOCATION_ERROR.md` - Lessons learned about database location

---

## Important Notes

- **Model Loading:** WhisperX models are loaded on startup in `@app.on_event("startup")`. First transcription may be slow if models aren't preloaded.
- **CUDA Configuration:** The be_start script sets LD_LIBRARY_PATH for CUDA/cuDNN libraries required by WhisperX.
- **Language Support:** Transcription supports 'en' (English), 'ro' (Romanian), 'cs' (Czech). Auto-detects if not specified.
- **CORS:** Backend configured to allow requests from `http://localhost:3000` (React dev server).
- **File Storage:** Uploaded audio files stored in `backend/uploads/` directory.
- **Tag Constraints:** Cannot delete tags with children or assigned conversations. Cannot modify special tags (Root, Uncategorized).
- This repository is not published to Github. This repo is only hosted locally, on my computer. Do not try to push changes to an `origin`.

---

## Docker Deployment

Docker support was added in Phase 13 Week 6:

```bash
# Quick start with Docker
cp .env.docker.example .env
# Edit .env with your API keys

docker-compose build
docker-compose up -d

# Access at http://localhost:3000
```

See `docs/DEPLOYMENT.md` for full deployment guide.

---

## Architecture Decision Records

Key architectural decisions are documented in `docs/adr/`:

1. **ADR-001**: SQLite as primary database (simplicity for self-hosted)
2. **ADR-002**: WhisperX for transcription (local GPU processing)
3. **ADR-003**: Sentence Transformers for embeddings (local execution)
4. **ADR-004**: Repository Pattern architecture (clean separation)
5. **ADR-005**: In-memory queue vs Celery (simplicity for single-user)

---

## Development Phases

| Phase | Status | Description |
|-------|--------|-------------|
| 0-8 | ✅ Complete | Core features, HybridRAG, metrics |
| 12 | ✅ Complete | Additional features |
| 13 | ✅ Complete | Technical Debt Sprint |
| 14 | 📋 Planned | Model Benchmarking & Evaluation |
| 9 | 📋 Planned | Advanced Error Handling |
| 10-11, 15-17 | 📋 Planned | Future phases |