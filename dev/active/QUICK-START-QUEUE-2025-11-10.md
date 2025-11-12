# Quick Start: Queue Implementation

**Last Updated:** 2025-11-10 22:30 UTC
**Status:** Backend 80% done, ready to test or continue

---

## Current State

### ✅ What's Working:
- Database table `transcription_queue` created
- WebSocket endpoint at `/queue/ws`
- Background worker configured to start on app startup
- Queue management API (8 endpoints)
- `upload_audio` endpoint converted to queue-based

### ⏳ What's Not Done:
- `upload_audio_url` endpoint (needs conversion)
- `upload_youtube` endpoint (needs conversion)
- Frontend (not started)

---

## To Resume Work

### Option 1: Test What's Done

```bash
# Start backend
cd /home/ionut/16-transcripter/backend
source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# In another terminal, test upload
curl -X POST http://localhost:8000/conversations/upload_audio \
  -F "file=@test.mp3" \
  -F "language=en"

# Should return:
# {"queue_id": 1, "position": 1, "message": "File added to queue at position 1"}

# Check queue
curl http://localhost:8000/queue/

# Test WebSocket (install wscat: npm install -g wscat)
wscat -c ws://localhost:8000/queue/ws
```

### Option 2: Complete Backend

**File:** `backend/routers/conversations.py`
**Task:** Convert 2 more upload endpoints

**Find them:**
```bash
grep -n "async def upload_audio_url" routers/conversations.py
grep -n "async def upload_youtube" routers/conversations.py
```

**Pattern to follow:** Lines 43-106 (upload_audio)

**Key changes:**
1. Change return type to `schemas.QueueUploadResponse`
2. Import `QueueService`
3. Instead of processing immediately, call:
```python
queue_item = queue_service.create_queue_item(
    upload_method='url',  # or 'youtube'
    original_filename=extracted_filename,
    source_url=url,
    language=language
)
position = queue_service.get_pending_count()
return schemas.QueueUploadResponse(
    queue_id=queue_item.id,
    position=position,
    message=f"Added to queue at position {position}"
)
```

### Option 3: Start Frontend

**Create:** `frontend/src/hooks/useWebSocket.js`
**Reference:** See SESSION-HANDOFF-QUEUE-2025-11-10.md for code

**Test connection first:**
```javascript
const ws = new WebSocket('ws://localhost:8000/queue/ws');
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

## Files Changed (Uncommitted)

### New Files (7):
1. `backend/websocket_manager.py`
2. `backend/routers/queue.py`
3. `backend/queue_worker.py`
4. `backend/services/queue_service.py`
5. `backend/migrations/versions/0a62efa8a0b6_add_transcription_queue_table.py`
6. `dev/active/QUEUE-IMPLEMENTATION-2025-11-10.md`
7. `dev/active/SESSION-HANDOFF-QUEUE-2025-11-10.md`

### Modified Files (6):
1. `backend/models.py` (added TranscriptionQueue)
2. `backend/schemas.py` (added queue schemas)
3. `backend/main.py` (import queue, start worker)
4. `backend/routers/conversations.py` (upload_audio converted)
5. `backend/migrations/env.py` (Alembic config - not critical)
6. Frontend files from previous session (dialog removal)

---

## Key Endpoints

### Queue API:
- `WS /queue/ws` - WebSocket for real-time updates
- `GET /queue/` - List queue items
- `GET /queue/status` - Summary
- `POST /queue/pause` - Pause queue
- `POST /queue/resume` - Resume queue
- `POST /queue/{id}/cancel` - Cancel item
- `POST /queue/{id}/retry` - Retry failed
- `DELETE /queue/{id}` - Remove item

### Upload API (Modified):
- `POST /conversations/upload_audio` ✅ Returns QueueUploadResponse
- `POST /conversations/upload_audio_url` ⏳ Still returns Conversation
- `POST /conversations/upload_youtube` ⏳ Still returns Conversation

---

## Database

**Table:** `transcription_queue`

**Check it:**
```bash
sqlite3 /home/ionut/16-transcripter/transcriber-main.db
> .schema transcription_queue
> SELECT * FROM transcription_queue;
```

---

## Architecture Overview

```
User Upload → Queue API → Database (pending)
                              ↓
                         Worker Loop (asyncio)
                              ↓
                         Process Item:
                         1. Download (if URL)
                         2. Transcribe
                         3. Diarize
                         4. Save segments
                         5. Generate title
                              ↓
                         Database (completed)
                              ↓
                         Auto-delete (5s)

Throughout: WebSocket broadcasts to all clients
```

---

## Troubleshooting

### Worker Not Starting
**Check logs on startup:** Should see "Transcription queue worker started"

**Manual start:**
```python
from backend.queue_worker import transcription_worker
import asyncio
asyncio.run(transcription_worker.start())
```

### WebSocket Connection Fails
**Check:** CORS settings in main.py
**Test:** Use wscat or browser console
```javascript
new WebSocket('ws://localhost:8000/queue/ws')
```

### Queue Not Processing
**Check worker status:**
```bash
curl http://localhost:8000/queue/status
```

**Check database:**
```bash
sqlite3 /home/ionut/16-transcripter/transcriber-main.db \
  "SELECT id, status, original_filename FROM transcription_queue;"
```

---

## Next Steps

1. **If testing:** Follow Option 1 above
2. **If finishing backend:** Follow Option 2 above
3. **If starting frontend:** Follow Option 3 above

**Full details in:**
- `QUEUE-IMPLEMENTATION-2025-11-10.md` (comprehensive)
- `SESSION-HANDOFF-QUEUE-2025-11-10.md` (session details)

---

**Estimated Time Remaining:**
- Backend: 30-60 min
- Frontend: 5-6 hours
- **Total: 6-7 hours**
