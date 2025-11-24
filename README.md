# Transcriber Project

Local application to transcribe, summarize, organize, and search audio/video content.

## Overview

This project aims to provide a self-hosted solution for managing meeting recordings, interviews, or other audio/video files. It leverages AI models for transcription (WhisperX) and summarization (LLMs) and provides robust search capabilities.

See the detailed PRD for full requirements.

## Transcription Engine Modes

This application supports **three transcription engine modes** with different capabilities and use cases. Choose the mode that best fits your needs.

### Quick Start

**Production Mode (Default - WhisperX 3.3.1):**
```bash
./start
```

**Option A (WhisperX 3.7.4 - 6x faster):**
```bash
./start --new
```

**Voxtral (Placeholder - Not Yet Available):**
```bash
./start --voxtral  # Currently raises NotImplementedError
```

### Mode Comparison

| Feature | Production | Option A | Voxtral |
|---------|-----------|----------|---------|
| **Model** | WhisperX 3.3.1 | WhisperX 3.7.4 | Mistral Voxtral |
| **Status** | ✅ Stable | ✅ Ready | ❌ Placeholder |
| **Speed** | Baseline | ✅ 6x faster | ✅ Even faster |
| **Accuracy** | Baseline | ≈ Same | ✅ Better |
| **Word-level timestamps** | ✅ Yes | ✅ Yes | ❌ Not yet |
| **Speaker diarization** | ✅ pyannote | ✅ pyannote | ⚠️ Basic only |
| **HybridRAG support** | ✅ Yes | ✅ Yes | 🔄 Planned |
| **Cost** | Free (self-hosted) | Free (self-hosted) | 50% cheaper API |

### Production Mode (Default)

**WhisperX 3.3.1 + PyTorch 2.6.0 + pyannote.audio 3.3.2**

**Use when:**
- You need maximum stability and proven performance
- You're running in production with existing transcriptions
- You don't need the 6x speed improvement

**Features:**
- ✅ Stable and battle-tested
- ✅ Full word-level timestamps
- ✅ Excellent speaker diarization
- ✅ HybridRAG semantic search enabled by default
- ✅ All features fully functional

**Start command:**
```bash
./start  # No flags needed, this is the default
```

### Option A (WhisperX 3.7.4)

**WhisperX 3.7.4 + PyTorch 2.8.0 + large-v3-turbo model**

**Use when:**
- You want 6x faster transcription (large-v3-turbo model)
- You need the latest WhisperX features
- You're starting a new project or testing performance improvements

**Features:**
- ✅ **6x faster** than Production (large-v3-turbo model)
- ✅ Latest WhisperX improvements
- ✅ Same accuracy as Production
- ✅ Full word-level timestamps
- ✅ pyannote.audio 3.3.2 diarization
- ✅ HybridRAG semantic search enabled

**Start command:**
```bash
./start --new
```

**Requirements:**
```bash
cd backend
source venv/bin/activate
pip install -r requirements_option_a.txt
```

**Startup Logs (Option A):**
```
======================================================================
TRANSCRIPTION ENGINE STARTUP
======================================================================
Mode: Option A (WhisperX 3.7.4)
Device: CUDA
CUDA Device: NVIDIA GeForce RTX 4090
CUDA Version: 12.8
PyTorch Version: 2.8.0+cu128
HybridRAG Enabled: True
----------------------------------------------------------------------
Loading transcription models...
✅ Transcription models loaded successfully
======================================================================
```

### Voxtral (Placeholder - Not Yet Available)

**Mistral AI Voxtral Small 24B / Mini 3B**

**Status:** ❌ **Placeholder implementation only**

**Blocker:** Voxtral currently lacks **word-level timestamp support** (only segment-level), which is critical for our segment editing features.

**Why placeholder exists:**
- Voxtral outperforms WhisperX on accuracy and speed
- 50% lower API costs ($0.001/min vs $0.002/min)
- Built-in Q&A and summarization (could eliminate OpenAI dependency)
- **BUT:** Missing word-level timestamps required for precise segment alignment

**When available:**
- Monitor Mistral AI announcements for word-level timestamp support
- See `docs/VOXTRAL_INTEGRATION_GUIDE.md` for complete roadmap
- Estimated implementation time: 1-2 weeks after feature release

**Start command (currently raises error):**
```bash
./start --voxtral
# Error: NotImplementedError: Voxtral integration pending word-level timestamps
# See docs/VOXTRAL_INTEGRATION_GUIDE.md for roadmap
```

**Documentation:**
- Integration Guide: `docs/VOXTRAL_INTEGRATION_GUIDE.md`
- Research Findings: `docs/dev/active/VOXTRAL_RESEARCH_2025_01_24.md`
- Placeholder Requirements: `backend/requirements_voxtral.txt`

### Legacy Mode (No HybridRAG)

**Use when:**
- You want to disable HybridRAG semantic search
- You don't need embedding generation or vector search

**Start command:**
```bash
./start --legacy
```

**Differences:**
- ❌ No HybridRAG semantic search
- ❌ No embedding generation
- ❌ No ChromaDB vector store
- ✅ Transcription and basic search still work

### Switching Between Modes

**Important:** Each mode uses a different virtual environment and package versions. You may need to reinstall dependencies when switching.

**From Production to Option A:**
```bash
cd backend
source venv/bin/activate
pip install -r requirements_option_a.txt
cd ..
./start --new
```

**From Option A back to Production:**
```bash
cd backend
source venv/bin/activate
pip install -r requirements.txt
cd ..
./start
```

**Check current mode:**
Look for the startup logs when the server starts:
```
Mode: Production (WhisperX 3.3.1)
# or
Mode: Option A (WhisperX 3.7.4)
```

## Tech Stack

*   **Frontend**: React
*   **Backend**: Python, FastAPI
*   **Transcription**: WhisperX
*   **Database**: SQLite (default), potentially Postgres
*   **Vector Search**: ChromaDB (or similar)
*   **Summarization/QA**: OpenAI API / Local LLM

## Setup

### Backend

1.  Navigate to the `backend` directory: `cd backend`
2.  Create a virtual environment: `python -m venv venv`
3.  Activate the environment: `source venv/bin/activate` (Linux/macOS/WSL) or `.\venv\Scripts\activate` (Windows)
4.  Install dependencies: `pip install -r requirements.txt`
5.  (Optional) Create a `.env` file for environment variables (e.g., `DATABASE_URL`, `OPENAI_API_KEY`).
6.  Run the development server: `uvicorn main:app --reload --host 0.0.0.0 --port 8000`

### Frontend

1.  Navigate to the `frontend` directory: `cd ../frontend`
2.  Install Node.js and npm/yarn if you haven't already.
3.  Initialize the React project (if not already done): `npm install -g create-react-app` then `npx create-react-app .` (or use Vite: `npm create vite@latest . -- --template react`)
4.  Install dependencies: `npm install` (or `yarn install`)
5.  Start the development server: `npm start` (or `yarn start`, or `npm run dev` for Vite)

## Development Tools

### Endpoint Audit Tool

The endpoint audit tool helps ensure all API endpoints are properly migrated during refactoring. It extracts and compares FastAPI endpoints across files and directories.

**Usage:**

```bash
# List all endpoints in a file or directory
python dev/tools/audit_endpoints.py list backend/routers/

# Compare old vs new implementation
python dev/tools/audit_endpoints.py compare backend/main_old.py backend/routers/

# Generate detailed migration report
python dev/tools/audit_endpoints.py compare backend/main_old.py backend/routers/ --report
```

**When to use:**
- Before major refactoring: Create baseline endpoint inventory
- After refactoring: Verify 100% endpoint migration
- During code reviews: Validate no endpoints were accidentally removed
- In CI/CD: Automate endpoint coverage checks

**Example output:**
```
✅ MIGRATED (24 endpoints):
  GET    /conversations/
  POST   /conversations/upload_audio
  ...

❌ MISSING IN NEW CODE (0 endpoints):
  (none)

✅ All endpoints accounted for!
```

See `dev/templates/refactoring-checklist.md` for a complete refactoring workflow that uses this tool.

### Refactoring Checklist

When performing major refactorings, follow the checklist template at:
```
dev/templates/refactoring-checklist.md
```

This template ensures:
- All endpoints are tracked and migrated
- Tests pass at each phase
- Documentation is updated
- No functionality is accidentally lost

## TODO

*   Implement backend API endpoints (upload, transcription, diarization, speaker renaming, summarization, tagging, search).
*   Integrate WhisperX.
*   Integrate LLM for summarization/QA.
*   Integrate Vector DB (ChromaDB) for semantic search.
*   Build out React frontend components (Upload form, Conversation list/view, Speaker editor, Search interface).
*   Add authentication/user management if needed.
