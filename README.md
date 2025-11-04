# Transcriber Project

Local application to transcribe, summarize, organize, and search audio/video content.

## Overview

This project aims to provide a self-hosted solution for managing meeting recordings, interviews, or other audio/video files. It leverages AI models for transcription (WhisperX) and summarization (LLMs) and provides robust search capabilities.

See the detailed PRD for full requirements.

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
