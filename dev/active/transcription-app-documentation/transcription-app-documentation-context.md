# Transcription Application Documentation - Context

**Last Updated: 2025-10-30**

---

## Project Overview

**Application Name:** Transcription Application
**Purpose:** Self-hosted audio/video transcription with AI-powered speaker diarization and summarization
**Repository:** `/home/ionut/16-transcripter`
**Status:** Functional, production-ready, needs comprehensive documentation

---

## Key Files and Their Roles

### Backend Core Files

| File | Lines | Purpose | Documentation Priority |
|------|-------|---------|----------------------|
| `backend/main.py` | 1,274 | All FastAPI routes and business logic | HIGH - API docs |
| `backend/models.py` | 66 | SQLAlchemy models (4 models) | HIGH - Data model docs |
| `backend/schemas.py` | 159 | Pydantic validation schemas (20+ schemas) | HIGH - API docs |
| `backend/database.py` | ~50 | SQLAlchemy configuration | MEDIUM |
| `backend/transcription.py` | ~200 | WhisperX integration | HIGH - ML pipeline docs |
| `backend/summarization.py` | ~150 | OpenAI integration | HIGH - ML pipeline docs |
| `backend/google_drive.py` | ~200 | Google Drive API integration | MEDIUM |
| `backend/prompts.py` | ~100 | LLM prompt templates | MEDIUM |

### Frontend Core Files

| File | Purpose | Documentation Priority |
|------|---------|----------------------|
| `frontend/src/App.js` | Main application component, state management | HIGH |
| `frontend/src/components/ConversationList.js` | List view | MEDIUM |
| `frontend/src/components/ConversationDetail.js` | Detail view with transcript | HIGH |
| `frontend/src/components/UploadForm.js` | File upload UI | MEDIUM |
| `frontend/src/components/SpeakerManagement.js` | Speaker editing | MEDIUM |
| `frontend/src/components/TagsPage.js` | Tag hierarchy management | MEDIUM |

### Configuration Files

| File | Purpose | Documentation Priority |
|------|---------|----------------------|
| `backend/.env.example` | Environment variable template | HIGH |
| `backend/requirements.txt` | Python dependencies | HIGH |
| `frontend/package.json` | Node.js dependencies | MEDIUM |
| `CLAUDE.md` | Existing documentation | HIGH - use as reference |
| `backend/alembic.ini` | Database migration config | LOW |

### Scripts

| File | Purpose | Documentation Priority |
|------|---------|----------------------|
| `./start` | Start both backend and frontend | HIGH |
| `./be_start` | Start backend only (with CUDA env) | HIGH |

---

## Data Models (SQLAlchemy)

### 1. Conversation
**Purpose:** Represents a transcribed conversation/recording

**Fields:**
- `id` (Integer, PK) - Unique identifier
- `title` (String) - Conversation title (AI-generated or user-defined)
- `summary` (Text, nullable) - AI-generated summary
- `original_filename` (String, nullable) - Original uploaded file name
- `file_path` (String, nullable) - Path to audio file on disk
- `created_at` (DateTime) - Auto-generated timestamp
- `updated_at` (DateTime, nullable) - Auto-updated timestamp

**Relationships:**
- One-to-Many: `speakers` (Speaker)
- One-to-Many: `transcript_segments` (TranscriptSegment)
- Many-to-Many: `tags` (Tag) via `conversation_tag` association table

**Cascade:** All delete-orphan (deleting conversation removes speakers and segments)

### 2. Speaker
**Purpose:** Represents a speaker identified in the conversation

**Fields:**
- `id` (Integer, PK) - Unique identifier
- `original_name` (String) - Diarization name (e.g., "SPEAKER_00")
- `friendly_name` (String) - User-editable name (e.g., "John Doe")
- `conversation_id` (Integer, FK) - Foreign key to Conversation

**Relationships:**
- Many-to-One: `conversation` (Conversation)
- One-to-Many: `segments` (TranscriptSegment)

**Notes:**
- `friendly_name` initially set to `original_name`
- Users can rename via API
- Speakers can be merged (target speaker absorbs source speaker's segments)

### 3. TranscriptSegment
**Purpose:** Represents a single utterance/segment of transcribed text

**Fields:**
- `id` (Integer, PK) - Unique identifier
- `text` (Text) - Transcribed text
- `start_time` (String) - Segment start time (seconds)
- `end_time` (String) - Segment end time (seconds)
- `speaker_id` (Integer, FK) - Foreign key to Speaker
- `conversation_id` (Integer, FK) - Foreign key to Conversation

**Relationships:**
- Many-to-One: `speaker` (Speaker)
- Many-to-One: `conversation` (Conversation)

**Notes:**
- Time stored as string for flexibility (could be float)
- Segments can be reassigned to different speakers
- Segments can be deleted individually

### 4. Tag
**Purpose:** Hierarchical categorization system for conversations

**Fields:**
- `id` (Integer, PK) - Unique identifier
- `name` (String(64)) - Tag name
- `parent_id` (Integer, FK, nullable) - Foreign key to parent Tag
- `is_special` (Boolean) - Marks special tags (Root, Uncategorized)

**Relationships:**
- Self-referential: `parent` (Tag) and `children` (Tag[])
- Many-to-Many: `conversations` (Conversation[]) via `conversation_tag` association table

**Constraints:**
- Unique constraint on (parent_id, name) - same name allowed under different parents
- Cannot delete tags with children
- Cannot delete tags assigned to conversations
- Cannot modify special tags

**Special Tags:**
- "Root" - Top-level parent (parent_id = NULL)
- "Uncategorized" - Default tag for conversations

---

## API Endpoint Groups

### Conversation Management (7 endpoints)
1. `GET /conversations/` - List all conversations
2. `GET /conversations/{id}` - Get conversation details
3. `POST /conversations/upload_audio` - Upload local audio file
4. `POST /conversations/upload_audio_url` - Upload from URL
5. `POST /conversations/upload_youtube` - Upload from YouTube
6. `POST /conversations/{id}/regenerate` - Re-transcribe conversation
7. `DELETE /conversations/{id}` - Delete conversation

### Speaker Management (3 endpoints)
1. `PUT /conversations/{id}/speakers` - Rename speaker
2. `POST /conversations/{id}/speakers/{source_id}/merge` - Merge speakers
3. `DELETE /conversations/{id}/speakers/{id}` - Delete speaker

### Segment Management (2 endpoints)
1. `POST /conversations/{id}/segments/{segment_id}/reassign` - Reassign segment
2. `DELETE /conversations/{id}/segments/{segment_id}` - Delete segment

### Summarization (3 endpoints)
1. `POST /conversations/{id}/summarize` - Generate summary
2. `POST /conversations/{id}/regenerate_title` - Regenerate title
3. `POST /conversations/{id}/regenerate_summary` - Regenerate summary

### Tag Management (6 endpoints)
1. `GET /tags` - Get all tags (hierarchical)
2. `POST /tags/` - Create new tag
3. `PATCH /tags/{id}` - Update tag
4. `DELETE /tags/{id}` - Delete tag
5. `POST /conversations/{id}/tags` - Assign tags to conversation
6. `DELETE /conversations/{id}/tags/{tag_id}` - Remove tag from conversation
7. `GET /conversations/{id}/tags` - Get conversation's tags
8. `GET /tags/{id}/conversations` - Get conversations with tag

### Google Drive (1 endpoint)
1. `POST /conversations/{id}/save_to_google_drive` - Save transcript to Google Drive

**Total Endpoints: ~25+**

---

## Technology Stack

### Backend
- **Framework:** FastAPI 0.1.0
- **ORM:** SQLAlchemy
- **Validation:** Pydantic v2
- **Database:** SQLite (primary), PostgreSQL-compatible
- **AI/ML:**
  - WhisperX (speech-to-text + diarization)
  - OpenAI API (GPT-3.5-turbo for summarization)
  - PyTorch, TorchVision, TorchAudio
  - Librosa (audio processing)
- **Integrations:**
  - Google Drive API (export)
  - yt-dlp (YouTube downloads)
- **Server:** Uvicorn (ASGI)
- **Environment:** Python 3.12 with venv

### Frontend
- **Framework:** React 19
- **Language:** JavaScript (not TypeScript)
- **HTTP Client:** axios
- **Build Tool:** react-scripts (Create React App)
- **UI:** Custom CSS (no UI library like MUI)
- **Special Libraries:**
  - react-markdown (markdown rendering)
  - rc-tree or react-complex-tree (tag hierarchy)
  - react-dnd (drag and drop)

### Infrastructure
- **GPU:** CUDA/cuDNN (for WhisperX acceleration)
- **Model Storage:** Local filesystem
- **Audio Storage:** `backend/uploads/` directory
- **Logs:** Python logging module

---

## Environment Variables (Required)

| Variable | Required | Purpose | Example |
|----------|----------|---------|---------|
| `DATABASE_URL` | Yes | Database connection string | `sqlite:///./transcriber-main.db` |
| `HF_TOKEN` | Yes | Hugging Face token for Pyannote | `hf_xxxxx...` |
| `OPENAI_API_KEY` | Yes | OpenAI API access | `sk-xxxxx...` |
| `SUMMARY_MODEL` | No | OpenAI model to use | `gpt-3.5-turbo` (default) |
| `MAX_SUMMARY_TOKENS` | No | Token limit for summaries | `500` (default) |
| `GOOGLE_CREDENTIALS_FILE` | No | Path to Google OAuth JSON | `./google_credentials.json` |

---

## Audio Processing Pipeline

### Step 1: Upload
- **Sources:** Local file, URL, YouTube video
- **Storage:** `backend/uploads/` directory
- **Filename:** Sanitized (spaces → underscores), collision handling

### Step 2: Database Record Creation
- Create `Conversation` record with temporary title "Untitled Conversation"
- Store `file_path` and `original_filename`
- Commit to database

### Step 3: Transcription (WhisperX)
- **Model:** Whisper (loaded at startup)
- **Language:** Auto-detect or forced ('en', 'ro', 'cs')
- **Output:** Segments with text, start_time, end_time, speaker

### Step 4: Speaker Diarization (Pyannote)
- **Model:** Pyannote (via WhisperX)
- **Output:** Speaker labels (SPEAKER_00, SPEAKER_01, etc.)
- **Requires:** HF_TOKEN in environment

### Step 5: Database Storage
- Create `Speaker` records for each unique speaker
- Create `TranscriptSegment` records for each segment
- Link segments to speakers via `speaker_id`

### Step 6: Title Generation (OpenAI)
- **Trigger:** Automatic after transcription
- **Prompt:** Generate title from transcript
- **Model:** GPT-3.5-turbo (configurable)
- **Update:** Conversation.title

### Step 7: Summarization (OpenAI, On-Demand)
- **Trigger:** Manual via `/conversations/{id}/summarize`
- **Prompt:** Summarize conversation
- **Model:** GPT-3.5-turbo (configurable)
- **Update:** Conversation.summary

---

## Key Design Decisions

### Decision 1: Monolithic Backend Structure
**Rationale:** Rapid development, simple deployment
**Trade-off:** main.py is 1,274 lines (needs refactoring)
**Future:** Should be split into routers, services, repositories

### Decision 2: SQLite Database
**Rationale:** Self-hosted, no external dependencies, simple setup
**Trade-off:** Not suitable for concurrent writes (production may need PostgreSQL)
**Compatibility:** Code is PostgreSQL-compatible

### Decision 3: Speaker Diarization
**Rationale:** Automatic speaker identification improves usability
**Trade-off:** Requires HF_TOKEN, adds processing time
**User Control:** Users can rename, merge, delete speakers

### Decision 4: Hierarchical Tags
**Rationale:** Flexible organization system
**Trade-off:** More complex than flat tags
**Implementation:** Self-referential foreign key with unique constraint

### Decision 5: On-Demand Summarization
**Rationale:** Save OpenAI API costs
**Trade-off:** Requires manual trigger
**Alternative:** Could auto-summarize after transcription

### Decision 6: No Authentication
**Current State:** Open API (no auth)
**Rationale:** Local/self-hosted deployment
**Risk:** Not suitable for public internet
**Future:** Add authentication for production

---

## Claude Code Infrastructure

### Installed Skills
1. **skill-developer** - Meta-skill for creating Claude skills
2. **backend-dev-guidelines** - FastAPI/Python patterns (adapted from Node.js)
3. **frontend-dev-guidelines** - React/JavaScript patterns (adapted from TypeScript/MUI)

### Installed Agents
1. **code-architecture-reviewer** - Reviews code architecture
2. **documentation-architect** - Creates comprehensive documentation
3. **auto-error-resolver** - Resolves common errors
4. **refactor-planner** - Plans refactoring strategies
5. **plan-reviewer** - Reviews implementation plans
6. **code-refactor-master** - Executes refactoring
7. **web-research-specialist** - Researches technical topics

### Hooks
1. **skill-activation-prompt** - Auto-suggests skills
2. **post-tool-use-tracker** - Tracks file changes

---

## Dependencies (Python)

From `backend/requirements.txt`:
```
fastapi
uvicorn[standard]
torch
torchvision
torchaudio
librosa
python-dotenv
sqlalchemy
python-multipart
git+https://github.com/m-bain/whisperx.git
openai
google-api-python-client
google-auth-httplib2
google-auth-oauthlib
```

---

## Common Development Tasks

### Start Application
```bash
# Both servers
./start

# Backend only (with CUDA)
./be_start

# Backend manually
cd backend
source venv/bin/activate
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Frontend
cd frontend
npm start
```

### Database Migrations
```bash
cd backend
source venv/bin/activate
alembic revision --autogenerate -m "Description"
alembic upgrade head
```

### Add Dependencies
```bash
# Backend
cd backend
source venv/bin/activate
pip install <package>
pip freeze > requirements.txt

# Frontend
cd frontend
npm install <package>
```

---

## Known Issues & Limitations

1. **Monolithic Backend:** main.py is too large, needs refactoring
2. **No Authentication:** API is open (OK for local use, not production)
3. **SQLite Limitations:** Not ideal for concurrent writes
4. **CUDA Dependency:** Requires GPU for optimal performance
5. **Memory Usage:** WhisperX models require significant RAM
6. **No WebSockets:** Real-time transcription progress not available
7. **Error Handling:** Some error cases could be more graceful

---

## Next Immediate Steps

1. Create `docs/` directory structure
2. Start with architecture documentation (Phase 1)
3. Generate API reference documentation (Phase 2)
4. Create deployment guides (Phase 3)

---

## Resources

- **CLAUDE.md** - Existing project documentation
- **Backend Guidelines** - `.claude/skills/backend-dev-guidelines/SKILL.md`
- **Frontend Guidelines** - `.claude/skills/frontend-dev-guidelines/SKILL.md`
- **WhisperX Docs** - https://github.com/m-bain/whisperx
- **FastAPI Docs** - https://fastapi.tiangolo.com/
- **OpenAI API Docs** - https://platform.openai.com/docs/

---

**Documentation Ownership:** This project needs a documentation maintainer to keep docs updated with code changes.
