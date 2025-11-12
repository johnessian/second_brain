# Queue-Based Upload System Implementation

**Status:** 🟡 IN PROGRESS (Backend ~80% complete, Frontend not started)
**Last Updated:** 2025-11-10 22:30 UTC
**Branch:** master (working directly)

---

## Overview

Implementing a queue-based upload system that allows:
- Multiple file uploads without blocking
- Serial background processing (one file at a time)
- Real-time WebSocket progress updates
- Pause/resume/cancel/retry functionality
- Database persistence (survives restarts)

---

## Implementation Status

### ✅ Phase 1: Database & Models (COMPLETE)

**Files Created/Modified:**
1. **`backend/models.py`** (lines 67-93) - Added TranscriptionQueue model
   - Status tracking: pending, downloading, transcribing, aligning, diarizing, title_generating, completed, failed, cancelled
   - Progress tracking: progress_percent (0-100), current_stage (human-readable)
   - Timestamps: created_at, started_at, completed_at
   - Relationship to Conversation via conversation_id

2. **`backend/schemas.py`** (lines 152-203) - Added queue Pydantic schemas
   - QueueItemBase, QueueItemCreate, QueueItemResponse
   - QueueItemUpdate, QueueStatusUpdate
   - QueueUploadResponse (for API responses)

3. **Database Table Created**
   - Table: `transcription_queue`
   - Verified with: `sqlite3 /home/ionut/16-transcripter/transcriber-main.db ".schema transcription_queue"`
   - Indexes on: id, conversation_id, status

### ✅ Phase 2: WebSocket Infrastructure (COMPLETE)

**Files Created:**
1. **`backend/websocket_manager.py`** (157 lines)
   - QueueWebSocketManager class
   - Methods:
     - `connect(websocket, client_id)` - Accept connections
     - `disconnect(client_id)` - Clean up
     - `broadcast(message)` - Send to all clients
     - `broadcast_queue_update(queue_item_dict)` - Specialized for queue updates
     - `send_initial_state(websocket, queue_items)` - On connect
   - Global instance: `websocket_manager`

2. **`backend/routers/queue.py`** (272 lines)
   - WebSocket endpoint: `WS /queue/ws`
   - Management endpoints:
     - `GET /queue/` - List queue items
     - `GET /queue/status` - Queue summary
     - `POST /queue/{id}/cancel` - Cancel item
     - `DELETE /queue/{id}` - Remove item
     - `POST /queue/pause` - Pause processing
     - `POST /queue/resume` - Resume processing
     - `POST /queue/{id}/retry` - Retry failed item

3. **`backend/main.py`** - Modified
   - Line 19: Import queue router
   - Line 73: Register queue router
   - Lines 54-67: Startup event modified to start worker

### ✅ Phase 3: Background Worker (COMPLETE)

**Files Created:**
1. **`backend/queue_worker.py`** (357 lines)
   - TranscriptionWorker class
   - Serial processing: One item at a time
   - Methods:
     - `start()` - Main worker loop
     - `stop()` - Graceful shutdown
     - `pause()` / `resume()` - Control processing
     - `_process_item(queue_id)` - Process one item through all stages
     - `_download_file()` - Stage 1: Download from URL/YouTube
     - `_process_transcription()` - Stage 2: Transcribe + diarize + save
     - `_generate_title()` - Stage 3: AI title generation
     - `_update_status()` - Update DB + broadcast WebSocket
     - `_check_cancelled()` - Check for cancellation between stages
   - Global instance: `transcription_worker`
   - Auto-removes completed items after 5 seconds

**Processing Stages & Progress:**
- Download (URL/YouTube): 10% → 30%
- Transcribing: 30% → 40%
- Diarizing: 40% → 60%
- Saving: 60% → 80%
- Title generation: 80% → 90%
- Complete: 100%

### ✅ Phase 4: Queue Service & Modified Endpoints (80% COMPLETE)

**Files Created:**
1. **`backend/services/queue_service.py`** (228 lines)
   - QueueService class
   - CRUD operations:
     - `create_queue_item()` - Add to queue
     - `get_queue_items()` - List all
     - `get_queue_item(id)` - Get by ID
     - `get_pending_count()` - Count pending
     - `get_processing_item()` - Currently processing
     - `cancel_item(id)` - Mark cancelled
     - `remove_item(id)` - Delete from queue
     - `retry_failed_item(id)` - Reset to pending
     - `clear_completed()` - Cleanup

**Files Modified:**
1. **`backend/routers/conversations.py`** (lines 43-106)
   - ✅ `upload_audio` - Modified to use queue (COMPLETE)
     - Returns: QueueUploadResponse instead of Conversation
     - Saves file, creates queue item, returns queue_id and position
   - ⏳ `upload_audio_url` - Needs modification (line 109+)
   - ⏳ `upload_youtube` - Needs modification

### ⏳ Phase 5-9: Frontend (NOT STARTED)

**Planned Files to Create:**
1. `frontend/src/hooks/useWebSocket.js` - WebSocket connection hook
2. `frontend/src/components/QueueStatusBar.js` - Bottom status bar
3. `frontend/src/components/QueueItem.js` - Individual queue item display
4. `frontend/src/components/QueueStatusBar.css` - Styling

**Files to Modify:**
1. `frontend/src/App.js` - Add status bar, listen for completed items
2. `frontend/src/components/UploadForm.js` - Non-blocking uploads

---

## Key Architecture Decisions

### 1. Serial Processing (Not Parallel)
**Decision:** Process one file at a time
**Reason:** GPU memory constraints, simpler queue management
**Implementation:** Single worker with asyncio.Queue-like behavior

### 2. WebSocket for Updates (Not Polling)
**Decision:** Real-time bidirectional WebSocket
**Reason:** Instant updates, better UX, native FastAPI support
**Implementation:** FastAPI WebSocket + broadcast pattern

### 3. Database Persistence
**Decision:** Store queue in database (not in-memory)
**Reason:** Survive server restarts, user requirement
**Implementation:** TranscriptionQueue model with SQLAlchemy

### 4. Stage-Based Progress (Not Percentage)
**Decision:** Show stage names + estimated progress
**Reason:** WhisperX doesn't provide fine-grained progress
**Implementation:** Manual progress updates at stage boundaries

### 5. Auto-Remove Completed
**Decision:** Delete completed items after 5 seconds
**Reason:** User requirement - completed items become conversations
**Implementation:** Worker sleeps 5s after completion, then deletes

### 6. Cancellation Between Stages
**Decision:** Check cancellation flag between stages only
**Reason:** Cannot interrupt WhisperX mid-processing
**Implementation:** `_check_cancelled()` called before each stage

### 7. Background Processing with asyncio
**Decision:** Use `asyncio.to_thread()` for blocking calls
**Reason:** Keep worker responsive, proper async/await pattern
**Implementation:** Wrap `process_transcription()` and `generate_title()` in executor

---

## Technical Challenges Solved

### Challenge 1: Mixing Async and Sync Code
**Problem:** `process_transcription()` and WhisperX are synchronous
**Solution:** Use `asyncio.get_event_loop().run_in_executor()` to run sync code in thread pool
**Code:**
```python
success = await loop.run_in_executor(
    None,
    service.process_transcription,
    conversation,
    item.language
)
```

### Challenge 2: Database Sessions in Background Tasks
**Problem:** SQLAlchemy sessions not thread-safe
**Solution:** Create new session per queue item, close after processing
**Code:**
```python
db = SessionLocal()
try:
    # ... process item ...
finally:
    db.close()
```

### Challenge 3: WebSocket Broadcasting
**Problem:** Need to update all connected clients
**Solution:** Store connections in dict, iterate and send to all
**Code:**
```python
for client_id, connection in self.active_connections.items():
    await connection.send_json(message)
```

### Challenge 4: Worker Startup
**Problem:** Worker needs to start with FastAPI
**Solution:** Use `@app.on_event("startup")` with `asyncio.create_task()`
**Code:**
```python
@app.on_event("startup")
async def startup_event():
    # ... load models ...
    asyncio.create_task(transcription_worker.start())
```

---

## Current State & Next Steps

### Exact Current State
- **Last file edited:** `backend/routers/conversations.py`
- **Last modification:** upload_audio endpoint (lines 43-106) converted to queue-based
- **Uncommitted changes:** All work is uncommitted
- **Backend status:** Functional but untested
- **Frontend status:** Not started

### Immediate Next Steps (Priority Order)

1. **Modify Remaining Upload Endpoints** (30 minutes)
   - [ ] `upload_audio_url` endpoint (line 109+)
   - [ ] `upload_youtube` endpoint
   - Both should follow same pattern as `upload_audio`

2. **Test Backend** (1 hour)
   - [ ] Start backend: `./be_start`
   - [ ] Test WebSocket connection: `ws://localhost:8000/queue/ws`
   - [ ] Test file upload endpoint
   - [ ] Verify worker processes queue
   - [ ] Test pause/resume/cancel/retry

3. **Frontend WebSocket Hook** (1 hour)
   - [ ] Create `frontend/src/hooks/useWebSocket.js`
   - [ ] Connect to `ws://localhost:8000/queue/ws`
   - [ ] Handle reconnection
   - [ ] Return queue items state

4. **Frontend Status Bar** (2 hours)
   - [ ] Create `frontend/src/components/QueueStatusBar.js`
   - [ ] Bottom-fixed bar, expandable
   - [ ] Show pending/processing/failed items
   - [ ] Cancel/retry/remove buttons

5. **Frontend Integration** (1 hour)
   - [ ] Update App.js to include status bar
   - [ ] Listen for completed items, refresh conversation list
   - [ ] Update UploadForm.js for non-blocking uploads

6. **Testing & Polish** (2 hours)
   - [ ] End-to-end test: upload 3 files
   - [ ] Test pause/resume
   - [ ] Test cancellation
   - [ ] Test page refresh (persistence)
   - [ ] Test computer restart

---

## Files Modified This Session

### Created (7 files):
1. `backend/models.py` - Added TranscriptionQueue model
2. `backend/schemas.py` - Added queue schemas
3. `backend/websocket_manager.py` - NEW FILE (157 lines)
4. `backend/routers/queue.py` - NEW FILE (272 lines)
5. `backend/queue_worker.py` - NEW FILE (357 lines)
6. `backend/services/queue_service.py` - NEW FILE (228 lines)
7. `backend/migrations/versions/0a62efa8a0b6_add_transcription_queue_table.py` - NEW FILE

### Modified (2 files):
1. `backend/main.py` - Import queue router, start worker
2. `backend/routers/conversations.py` - upload_audio endpoint

### Database:
- Table `transcription_queue` created in `transcriber-main.db`

---

## Testing Commands

### Start Services:
```bash
# Backend
./be_start

# Frontend (separate terminal)
cd frontend
npm start
```

### Test WebSocket:
```bash
# Using wscat
wscat -c ws://localhost:8000/queue/ws

# Should receive initial_state message with queue items
```

### Test Upload:
```bash
curl -X POST \
  http://localhost:8000/conversations/upload_audio \
  -F "file=@test.mp3" \
  -F "language=en"

# Should return:
# {
#   "queue_id": 1,
#   "position": 1,
#   "message": "File added to queue at position 1"
# }
```

### Check Queue:
```bash
curl http://localhost:8000/queue/

curl http://localhost:8000/queue/status
```

### Control Queue:
```bash
# Pause
curl -X POST http://localhost:8000/queue/pause

# Resume
curl -X POST http://localhost:8000/queue/resume

# Cancel item
curl -X POST http://localhost:8000/queue/1/cancel

# Retry failed item
curl -X POST http://localhost:8000/queue/1/retry
```

---

## Known Issues & Considerations

### Issue 1: Download Functions Need Extraction
**Problem:** Worker tries to import `_download_audio_from_url` and `_download_audio_from_youtube` from conversations router
**Location:** `backend/queue_worker.py` line 273-274
**Status:** Not yet implemented
**Fix Needed:** These functions need to be made public or moved to conversation_service

### Issue 2: Alembic Migration Not Used
**Problem:** Created Alembic migration but used `create_all()` instead
**Status:** Works fine, migration file exists but unused
**Impact:** None - table created successfully
**Future:** Can use Alembic for future schema changes

### Issue 3: No Frontend Yet
**Problem:** Backend complete but no UI to test with
**Status:** Expected - frontend is next phase
**Timeline:** 5-6 hours of work remaining

### Issue 4: No Error Recovery for Worker Crash
**Problem:** If worker crashes, it stops forever
**Status:** Basic crash logging exists
**Enhancement:** Could add auto-restart logic or systemd service

---

## Architecture Patterns Established

### 1. Queue Item Lifecycle
```
pending → downloading → transcribing → diarizing → title_generating → completed → [auto-deleted after 5s]
                ↓                                                              ↓
            cancelled                                                       failed
```

### 2. WebSocket Message Format
```json
{
  "type": "queue_update",
  "data": {
    "id": 1,
    "status": "transcribing",
    "current_stage": "Transcribing audio...",
    "progress_percent": 40,
    "error_message": null,
    "conversation_id": null
  }
}
```

### 3. Worker Processing Pattern
```python
async def _process_item(queue_item_id):
    # 1. Mark started
    # 2. Download (if URL/YouTube)
    # 3. Check cancelled
    # 4. Process transcription
    # 5. Check cancelled
    # 6. Generate title
    # 7. Mark completed
    # 8. Broadcast completion
    # 9. Sleep 5 seconds
    # 10. Auto-delete
```

---

## Dependencies

### Backend (Already Installed):
- FastAPI (WebSocket support)
- SQLAlchemy (ORM)
- Pydantic (validation)
- asyncio (built-in)

### Frontend (To Install):
None - will use native WebSocket API

---

## Performance Considerations

### Serial Processing
- **Benefit:** Predictable GPU usage, no contention
- **Drawback:** Slower total throughput
- **Acceptable:** User requirement specifies serial

### WebSocket Overhead
- **Connections:** Minimal (typically 1-3 per user)
- **Message size:** Small (~200 bytes per update)
- **Frequency:** Low (updates only at stage boundaries)

### Database Writes
- **Frequency:** 6-7 writes per file (each stage + completion)
- **Impact:** Negligible for SQLite
- **Optimization:** Could batch updates if needed

---

## Security Considerations

### WebSocket Authentication
**Current:** No authentication
**Risk:** Anyone can connect and see queue
**Mitigation:** Acceptable for single-user local deployment
**Future:** Add token-based auth if needed

### File Upload Validation
**Current:** Basic filename validation
**Risk:** Malicious files
**Mitigation:** WhisperX handles various formats safely
**Future:** Add file type validation

---

## Deployment Notes

### Running in Production

**Start Command:**
```bash
cd backend
source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000
```

**Auto-Start (systemd):**
Could create service file at `/etc/systemd/system/transcriber.service`

**Environment:**
- Requires CUDA/GPU for WhisperX
- Requires .env file with HF_TOKEN and OPENAI_API_KEY

### Monitoring

**Check Worker Status:**
```bash
curl http://localhost:8000/queue/status
```

**Check WebSocket Connections:**
```python
from backend.websocket_manager import websocket_manager
print(f"Active connections: {websocket_manager.get_connection_count()}")
```

**Database Queue:**
```bash
sqlite3 transcriber-main.db "SELECT id, status, original_filename, progress_percent FROM transcription_queue;"
```

---

## Next Developer: Start Here

### If Continuing Backend:

1. **Finish Upload Endpoints** (File: `backend/routers/conversations.py`)
   - Modify `upload_audio_url` (starting line 109)
   - Modify `upload_youtube` (find with grep)
   - Pattern to follow: Lines 43-106 (upload_audio)

2. **Test Backend Thoroughly**
   - Use curl commands above
   - Test WebSocket with wscat
   - Upload test files

3. **Fix Download Functions**
   - Extract `_download_audio_from_url` and `_download_audio_from_youtube`
   - Move to conversation_service or make public
   - Update queue_worker.py imports

### If Starting Frontend:

1. **Read Frontend Plan** in session handoff
2. **Create WebSocket Hook First**
3. **Test Connection Before Building UI**
4. **Build Status Bar Component**
5. **Integrate with App.js**

---

**Session End:** 2025-11-10 22:30 UTC
**Total Backend Progress:** ~80%
**Estimated Remaining:** 6-8 hours (2h backend, 6h frontend)
