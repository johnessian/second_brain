# System Architecture Overview

**Last Updated:** 2025-10-30

---

## Table of Contents

- [High-Level Architecture](#high-level-architecture)
- [Component Overview](#component-overview)
- [Technology Stack](#technology-stack)
- [Design Principles](#design-principles)
- [Request Flow](#request-flow)
- [Data Flow](#data-flow)
- [External Integrations](#external-integrations)
- [Deployment Architecture](#deployment-architecture)

---

## High-Level Architecture

The Transcription Application follows a **three-tier architecture**:

```
┌─────────────────────────────────────────────────────────────┐
│                      PRESENTATION TIER                       │
│                    React Frontend (SPA)                      │
│                                                               │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │Conversation│ │ Speaker  │ │   Tag    │ │  Upload │       │
│  │   List    │ │Management│ │Management│ │  Form   │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                                                               │
│                  HTTP/REST API (axios)                       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      APPLICATION TIER                         │
│                   FastAPI Backend (Python)                    │
│                                                               │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                   main.py (1,274 lines)               │   │
│  │    • Conversation Routes (7 endpoints)                │   │
│  │    • Speaker Routes (3 endpoints)                     │   │
│  │    • Segment Routes (2 endpoints)                     │   │
│  │    • Tag Routes (8 endpoints)                         │   │
│  │    • Summarization Routes (3 endpoints)               │   │
│  │    • Google Drive Routes (1 endpoint)                 │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                               │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐              │
│  │transcription│ │summarization│ │google_drive│              │
│  │    .py     │ │    .py     │ │    .py     │              │
│  │(WhisperX)  │ │  (OpenAI)  │ │(Drive API) │              │
│  └────────────┘ └────────────┘ └────────────┘              │
│                                                               │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐              │
│  │ models.py  │ │ schemas.py │ │database.py │              │
│  │(SQLAlchemy)│ │ (Pydantic) │ │  (Config)  │              │
│  └────────────┘ └────────────┘ └────────────┘              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                         DATA TIER                            │
│                                                               │
│  ┌─────────────────┐      ┌──────────────────┐             │
│  │  SQLite Database │      │  File Storage    │             │
│  │                  │      │                   │             │
│  │ • Conversations  │      │ backend/uploads/ │             │
│  │ • Speakers       │      │ • Audio files    │             │
│  │ • Segments       │      │ • Video files    │             │
│  │ • Tags           │      │                   │             │
│  └─────────────────┘      └──────────────────┘             │
└─────────────────────────────────────────────────────────────┘
```

---

## Component Overview

### Frontend (React SPA)

**Location:** `frontend/src/`

**Purpose:** Single-Page Application providing user interface

**Key Components:**
- `App.js` - Main application component with state management
- `ConversationList.js` - Display list of conversations
- `ConversationDetail.js` - Show transcript with speakers and segments
- `UploadForm.js` - Upload audio/video files
- `SpeakerManagement.js` - Rename, merge, delete speakers
- `TagsPage.js` - Manage hierarchical tag tree

**Communication:** REST API calls via axios to backend (port 8000)

**State Management:** React hooks (useState, useEffect) in App.js

**Styling:** Custom CSS (no UI framework)

### Backend (FastAPI)

**Location:** `backend/`

**Purpose:** RESTful API server handling all business logic

**Core Files:**

| File | Lines | Purpose |
|------|-------|---------|
| `main.py` | 1,274 | All API endpoints and route handlers |
| `models.py` | 66 | SQLAlchemy ORM models (4 tables) |
| `schemas.py` | 159 | Pydantic validation schemas (20+) |
| `database.py` | ~50 | Database configuration and session management |
| `transcription.py` | ~200 | WhisperX integration for speech-to-text |
| `summarization.py` | ~150 | OpenAI API integration for AI summaries |
| `google_drive.py` | ~200 | Google Drive API for export functionality |
| `prompts.py` | ~100 | LLM prompt templates for summarization |

**Middleware:**
- CORS middleware for cross-origin requests from frontend
- Request/response logging

**Startup Tasks:**
- Load WhisperX models into memory at startup
- Create database tables if they don't exist

### Database (SQLite)

**Location:** `transcriber-main.db` (project root)

**Purpose:** Persistent storage for all application data

**Tables:**
- `conversations` - Transcribed conversations/recordings
- `speakers` - Speaker identities in conversations
- `transcript_segments` - Individual utterances/segments
- `tags` - Hierarchical tag tree
- `conversation_tag` - Many-to-many association table

**Relationships:**
- Conversation → Speakers (one-to-many, cascade delete)
- Conversation → TranscriptSegments (one-to-many, cascade delete)
- Conversation ↔ Tags (many-to-many)
- Speaker → TranscriptSegments (one-to-many)
- Tag → Tag (self-referential for hierarchy)

### External Services

**WhisperX:**
- **Purpose:** Speech recognition + speaker diarization
- **Model:** Whisper (large-v2 or v3) with Pyannote diarization
- **Integration:** Local inference (requires GPU or CPU fallback)
- **Output:** Timestamped segments with speaker labels

**OpenAI API:**
- **Purpose:** Generate titles and summaries
- **Model:** GPT-3.5-turbo (configurable)
- **Integration:** HTTP API calls
- **Cost:** Pay-per-token usage

**Google Drive API:**
- **Purpose:** Export transcripts to Google Drive
- **Integration:** OAuth 2.0 authentication
- **Optional:** Can be disabled if not needed

---

## Technology Stack

### Backend Technologies

| Technology | Version | Purpose |
|------------|---------|---------|
| **Python** | 3.12 | Programming language |
| **FastAPI** | Latest | Web framework for APIs |
| **Uvicorn** | Latest | ASGI server |
| **SQLAlchemy** | Latest | ORM for database access |
| **Pydantic** | v2 | Data validation and serialization |
| **WhisperX** | Latest | Speech recognition + diarization |
| **PyTorch** | Latest | ML framework (required by WhisperX) |
| **OpenAI** | Latest | OpenAI API client |
| **yt-dlp** | Latest | YouTube video download |
| **aiohttp** | Latest | Async HTTP client |
| **python-dotenv** | Latest | Environment variable management |
| **google-api-python-client** | Latest | Google Drive API |

### Frontend Technologies

| Technology | Version | Purpose |
|------------|---------|---------|
| **React** | 19.1.0 | UI framework |
| **JavaScript** | ES6+ | Programming language (not TypeScript) |
| **axios** | Latest | HTTP client for API calls |
| **react-markdown** | Latest | Markdown rendering |
| **react-complex-tree** | Latest | Hierarchical tree component |
| **react-dnd** | Latest | Drag and drop |
| **react-scripts** | 5.0.1 | Create React App build tools |

### Infrastructure

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Database** | SQLite | Relational database |
| **File Storage** | Local filesystem | Audio/video file storage |
| **GPU Acceleration** | CUDA/cuDNN | WhisperX performance |
| **Process Manager** | systemd (optional) | Service management |
| **Reverse Proxy** | nginx (optional) | Production deployment |

---

## Design Principles

### 1. Self-Hosted First

**Principle:** Designed for local/private deployment with full data control

**Benefits:**
- Complete data privacy
- No external service dependencies (except OpenAI for summarization)
- One-time setup, no ongoing subscriptions

**Trade-offs:**
- Requires local hardware (GPU recommended)
- User responsible for backups
- No built-in collaboration features

### 2. Monolithic Simplicity (Current State)

**Principle:** Single backend service with all logic in one place

**Benefits:**
- Easy to understand and deploy
- Simple debugging
- No distributed system complexity

**Trade-offs:**
- main.py is 1,274 lines (needs refactoring)
- Difficult to test in isolation
- Harder to scale horizontally

**Future:** Planned refactoring to modular architecture (see refactoring docs)

### 3. REST API Design

**Principle:** Clean REST endpoints with standard HTTP methods

**Benefits:**
- Easy to integrate with any client
- Well-documented patterns
- Frontend-agnostic (can swap React for anything)

**Standards:**
- GET for reads
- POST for creates
- PUT/PATCH for updates
- DELETE for deletes
- Proper HTTP status codes

### 4. AI-Powered Intelligence

**Principle:** Leverage AI for transcription, diarization, and summarization

**Benefits:**
- State-of-the-art accuracy (WhisperX)
- Automatic speaker identification
- Intelligent summaries and titles

**Trade-offs:**
- Requires GPU for performance
- OpenAI API has cost
- Model loading time on startup

### 5. Flexible Organization

**Principle:** Hierarchical tags for flexible conversation organization

**Benefits:**
- User-defined categorization
- Supports complex taxonomies
- Tags can be nested infinitely

**Implementation:**
- Self-referential foreign key
- Unique constraint on (parent_id, name)
- Special tags: Root, Uncategorized

---

## Request Flow

### Typical User Request Flow

```
User Action (Browser)
        │
        ▼
React Component
        │
        ▼
axios HTTP Request (e.g., GET /conversations/)
        │
        ▼
FastAPI Route Handler (@app.get("/conversations/"))
        │
        ▼
Validate Request (Pydantic)
        │
        ▼
Database Query (SQLAlchemy)
        │
        ▼
Format Response (Pydantic Schema)
        │
        ▼
Return JSON Response
        │
        ▼
axios receives response
        │
        ▼
React Component updates state
        │
        ▼
UI re-renders with new data
```

### File Upload Flow (More Complex)

```
User uploads file
        │
        ▼
React UploadForm component
        │
        ▼
POST /conversations/upload_audio (multipart/form-data)
        │
        ▼
FastAPI receives file
        │
        ▼
Save file to backend/uploads/
        │
        ▼
Create Conversation record in database
        │
        ▼
Call transcription.transcribe_audio()
        │
        ├─▶ Load WhisperX model (if not loaded)
        │
        ├─▶ Transcribe audio → get segments with timestamps
        │
        ├─▶ Diarize speakers → label segments (SPEAKER_00, etc.)
        │
        ├─▶ Create Speaker records
        │
        └─▶ Create TranscriptSegment records
        │
        ▼
Call summarization.generate_title()
        │
        └─▶ OpenAI API: Generate title from transcript
        │
        ▼
Update Conversation.title in database
        │
        ▼
Return Conversation response to frontend
        │
        ▼
Frontend displays success + new conversation
```

---

## Data Flow

### Audio Processing Pipeline

See [AI/ML Pipeline](ai-ml-pipeline.md) for detailed documentation.

**Summary:**
1. **Upload** - Audio file uploaded to backend
2. **Storage** - File saved to backend/uploads/
3. **Database** - Conversation record created
4. **Transcription** - WhisperX processes audio
5. **Diarization** - Pyannote identifies speakers
6. **Storage** - Segments and speakers saved to DB
7. **Title Generation** - OpenAI creates title
8. **Summarization** (on-demand) - OpenAI generates summary

---

## External Integrations

### WhisperX (Local)

**Type:** Local ML inference
**Authentication:** None (local models)
**Configuration:** Models loaded at startup
**Dependencies:** PyTorch, CUDA (optional)

**Models Used:**
- Whisper: Speech recognition
- Pyannote: Speaker diarization (requires HF_TOKEN)

### OpenAI API (Cloud)

**Type:** HTTP API
**Authentication:** API key (OPENAI_API_KEY)
**Configuration:** Model selection (SUMMARY_MODEL)
**Cost:** Pay-per-token

**Endpoints Used:**
- Chat completions for title generation
- Chat completions for summarization

### Google Drive API (Cloud, Optional)

**Type:** HTTP API
**Authentication:** OAuth 2.0
**Configuration:** Credentials file (google_credentials.json)
**Purpose:** Export transcripts to Google Drive

---

## Deployment Architecture

### Development Environment

```
┌─────────────────────────────────────────────┐
│           Developer Machine                  │
│                                               │
│  ┌──────────────────────────────────────┐   │
│  │  Terminal 1: Backend                  │   │
│  │  ./be_start or uvicorn main:app      │   │
│  │  Port 8000                            │   │
│  └──────────────────────────────────────┘   │
│                                               │
│  ┌──────────────────────────────────────┐   │
│  │  Terminal 2: Frontend                 │   │
│  │  cd frontend && npm start             │   │
│  │  Port 3000                            │   │
│  └──────────────────────────────────────┘   │
│                                               │
│  Browser: http://localhost:3000              │
└─────────────────────────────────────────────┘
```

### Production Environment (Recommended)

```
┌─────────────────────────────────────────────────┐
│              Production Server                   │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  nginx (Reverse Proxy)                 │     │
│  │  Port 80/443 (HTTPS)                   │     │
│  └──────────┬─────────────────────────────┘     │
│             │                                     │
│             ├─▶ /api/* → Backend (8000)         │
│             └─▶ /* → Frontend (Static files)    │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  Backend (systemd service)             │     │
│  │  uvicorn main:app --port 8000          │     │
│  └────────────────────────────────────────┘     │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  Frontend (Static Build)               │     │
│  │  npm run build → serve via nginx       │     │
│  └────────────────────────────────────────┘     │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  SQLite Database                       │     │
│  │  transcriber-main.db                   │     │
│  └────────────────────────────────────────┘     │
└─────────────────────────────────────────────────┘
```

### Docker Deployment (Future)

```
┌─────────────────────────────────────────────────┐
│           Docker Compose Stack                   │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  frontend container                     │     │
│  │  nginx serving React build              │     │
│  │  Port 3000                              │     │
│  └────────────────────────────────────────┘     │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  backend container                      │     │
│  │  FastAPI + WhisperX                     │     │
│  │  Port 8000                              │     │
│  └────────────────────────────────────────┘     │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  Volume: database                       │     │
│  │  SQLite file                            │     │
│  └────────────────────────────────────────┘     │
│                                                   │
│  ┌────────────────────────────────────────┐     │
│  │  Volume: uploads                        │     │
│  │  Audio/video files                      │     │
│  └────────────────────────────────────────┘     │
└─────────────────────────────────────────────────┘
```

---

## Security Considerations

### Current State

**Authentication:** ❌ None implemented
- API is completely open
- Suitable for local/private networks only
- **Do NOT expose to public internet without authentication**

**CORS:** ✅ Configured
- Allows requests from localhost:3000
- Should be updated for production domain

**File Upload:** ⚠️ Basic validation
- Filename sanitization implemented
- No file type validation (trusts user)
- No virus scanning

### Recommendations for Production

1. **Add Authentication** (JWT, OAuth2, etc.)
2. **Implement Authorization** (user permissions)
3. **Add Rate Limiting** (prevent abuse)
4. **Validate File Types** (whitelist extensions)
5. **Use HTTPS** (SSL/TLS certificates)
6. **Secure Environment Variables** (never commit .env)
7. **Regular Backups** (database + uploaded files)

---

## Performance Considerations

### Current Bottlenecks

1. **Transcription** - CPU/GPU intensive, can take minutes for long audio
2. **Speaker Diarization** - Adds significant processing time
3. **Model Loading** - 10-30 seconds at startup
4. **Large Audio Files** - Memory intensive

### Optimization Strategies

1. **GPU Acceleration** - Use CUDA for 10-50x speedup
2. **Model Caching** - Keep models loaded in memory
3. **Background Jobs** - Use Celery or similar for async transcription
4. **Streaming** - Stream transcription progress to frontend
5. **Database Indexes** - Add indexes on frequently queried columns
6. **CDN** - Serve frontend static assets from CDN

---

## Future Architecture Improvements

### Planned Refactoring

**Goal:** Transform monolithic main.py into modular architecture

**Target Structure:**
```
backend/
├── routers/          # APIRouter by domain
├── services/         # Business logic
├── repositories/     # Data access
└── schemas/          # Split by domain
```

**Benefits:**
- Testable business logic
- Clear separation of concerns
- Easier to maintain and extend

**See:** [Backend Refactoring Plan](/home/ionut/16-transcripter/documentation/refactoring/)

### Potential Enhancements

1. **WebSocket Support** - Real-time transcription progress
2. **Background Job Queue** - Celery + Redis for async tasks
3. **PostgreSQL** - Better concurrency than SQLite
4. **Authentication** - JWT or OAuth2 implementation
5. **Multi-tenancy** - Support multiple users
6. **Caching Layer** - Redis for frequently accessed data
7. **Microservices** - Split into separate services (future)

---

## Related Documentation

- [Data Models](data-models.md) - Database schema details
- [AI/ML Pipeline](ai-ml-pipeline.md) - Audio processing flow
- [API Reference](../api/README.md) - Complete API documentation
- [Deployment Guide](../deployment/production.md) - Production setup

---

**Questions or suggestions?** See [Contributing Guide](../development/contributing.md)
