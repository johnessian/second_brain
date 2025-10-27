# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A local self-hosted transcription application that processes audio/video files using WhisperX for transcription with speaker diarization, OpenAI for summarization, and provides a hierarchical tagging system for organization.

**Architecture:** FastAPI backend + React frontend with SQLite database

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

### Backend Structure

- **main.py** - FastAPI application with all API endpoints
- **models.py** - SQLAlchemy models (Conversation, Speaker, TranscriptSegment, Tag)
- **schemas.py** - Pydantic schemas for request/response validation
- **database.py** - SQLAlchemy database setup and session management
- **transcription.py** - WhisperX integration for audio transcription and speaker diarization
- **summarization.py** - OpenAI API integration for generating conversation summaries and titles
- **prompts.py** - Prompt templates for LLM summarization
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

### Frontend Structure

- **App.js** - Main application component with conversation list and detail views
- **components/** - React components for UI elements
- Built with Create React App using react-scripts
- Uses axios for API calls to backend at `http://localhost:8000`

### Key API Endpoints

**Conversation Management:**
- `GET /conversations/` - List all conversations
- `GET /conversations/{id}` - Get conversation details with segments and speakers
- `POST /conversations/upload_audio` - Upload audio file
- `POST /conversations/upload_audio_url` - Download and transcribe from URL
- `POST /conversations/upload_youtube` - Download and transcribe YouTube video
- `POST /conversations/{id}/regenerate` - Re-transcribe with optional language parameter
- `DELETE /conversations/{id}` - Delete conversation and audio file

**Speaker Management:**
- `PUT /conversations/{id}/speakers` - Rename speaker (update friendly_name)
- `POST /conversations/{id}/speakers/{source_id}/merge` - Merge speakers
- `DELETE /conversations/{id}/speakers/{id}` - Delete speaker and segments

**Segment Management:**
- `POST /conversations/{id}/segments/{segment_id}/reassign` - Reassign segment to different speaker
- `DELETE /conversations/{id}/segments/{segment_id}` - Delete segment

**Summarization:**
- `POST /conversations/{id}/summarize` - Generate summary
- `POST /conversations/{id}/regenerate_title` - Regenerate title
- `POST /conversations/{id}/regenerate_summary` - Regenerate summary

**Tag Management:**
- `GET /tags` - Get all tags (hierarchical tree)
- `POST /tags/` - Create new tag
- `PATCH /tags/{id}` - Update tag (name or parent)
- `DELETE /tags/{id}` - Delete tag (must have no children or conversations)
- `GET /conversations/{id}/tags` - Get conversation's tags
- `POST /conversations/{id}/tags` - Assign tags to conversation
- `DELETE /conversations/{id}/tags/{tag_id}` - Remove tag from conversation
- `GET /tags/{id}/conversations` - Get conversations with specific tag

## Important Notes

- **Model Loading:** WhisperX models are loaded on startup in `@app.on_event("startup")`. First transcription may be slow if models aren't preloaded.
- **CUDA Configuration:** The be_start script sets LD_LIBRARY_PATH for CUDA/cuDNN libraries required by WhisperX.
- **Language Support:** Transcription supports 'en' (English), 'ro' (Romanian), 'cs' (Czech). Auto-detects if not specified.
- **Database:** SQLite database file stored at root level as `transcriber-main.db`.
- **CORS:** Backend configured to allow requests from `http://localhost:3000` (React dev server).
- **File Storage:** Uploaded audio files stored in `backend/uploads/` directory.
- **Tag Constraints:** Cannot delete tags with children or assigned conversations. Cannot modify special tags (Root, Uncategorized).
