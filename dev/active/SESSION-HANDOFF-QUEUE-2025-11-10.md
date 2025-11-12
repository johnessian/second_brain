# Session Handoff: Queue Implementation

**Date:** 2025-11-10 22:30 UTC
**Focus:** Queue-based upload system with real-time WebSocket updates
**Status:** Backend 80% complete, Frontend not started

---

## What Was Accomplished

### Backend Infrastructure (Phases 1-3) ✅

1. **Database Layer**
   - Created TranscriptionQueue model with full status tracking
   - Created Pydantic schemas for API operations
   - Database table created and verified in SQLite

2. **WebSocket System**
   - QueueWebSocketManager for connection management
   - WebSocket endpoint at `/queue/ws`
   - Broadcast pattern for real-time updates
   - Initial state sent on connection

3. **Background Worker**
   - TranscriptionWorker with serial processing
   - Stage-by-stage progress (download → transcribe → diarize → title)
   - Pause/resume/cancel support
   - Auto-remove completed items after 5 seconds
   - Runs as asyncio task started on FastAPI startup

4. **Queue Management API**
   - QueueService for CRUD operations
   - 8 management endpoints (list, status, cancel, remove, pause, resume, retry)
   - WebSocket broadcasting on state changes

5. **Upload Endpoint Conversion**
   - ✅ `upload_audio` - Converted to queue-based
   - ⏳ `upload_audio_url` - Needs conversion
   - ⏳ `upload_youtube` - Needs conversion

---

## Immediate Next Steps

### 1. Complete Backend (Est: 30 minutes)

**File:** `backend/routers/conversations.py`

**Task:** Modify remaining upload endpoints to match upload_audio pattern

**Reference Code (lines 43-106):**
```python
@router.post("/upload_audio", response_model=schemas.QueueUploadResponse)
def upload_audio(
    file: UploadFile = File(...),
    language: Optional[str] = None,
    db: Session = Depends(get_db)
):
    # ... save file ...
    queue_item = queue_service.create_queue_item(
        upload_method='file',
        original_filename=file.filename,
        file_path=str(file_path.resolve()),
        language=language
    )
    position = queue_service.get_pending_count()
    return schemas.QueueUploadResponse(
        queue_id=queue_item.id,
        position=position,
        message=f"File added to queue at position {position}"
    )
```

**Apply to:**
- `upload_audio_url` (line 109+) - Set upload_method='url', source_url=url
- `upload_youtube` - Set upload_method='youtube', source_url=url

### 2. Fix Download Functions

**Problem:** Worker imports internal functions from router
**Location:** `backend/queue_worker.py` lines 273-274

**Options:**
a) Make functions public (remove `_` prefix)
b) Move to conversation_service
c) Import and use directly (current approach)

**Recommended:** Option C - just import them, they work fine

### 3. Test Backend

```bash
# Start backend
./be_start

# Test WebSocket
wscat -c ws://localhost:8000/queue/ws

# Test upload
curl -X POST http://localhost:8000/conversations/upload_audio \
  -F "file=@test.mp3" -F "language=en"

# Check queue
curl http://localhost:8000/queue/

# Watch logs for worker processing
```

---

## Frontend Implementation Plan

### Phase 5: WebSocket Hook (1 hour)

**Create:** `frontend/src/hooks/useWebSocket.js`

```javascript
export function useWebSocket() {
  const [queueItems, setQueueItems] = useState([]);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8000/queue/ws');

    ws.onopen = () => setIsConnected(true);

    ws.onmessage = (event) => {
      const message = JSON.parse(event.data);

      if (message.type === 'initial_state') {
        setQueueItems(message.data);
      } else if (message.type === 'queue_update') {
        updateQueueItem(message.data);
      }
    };

    // Send ping every 30s to keep alive
    const interval = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send('ping');
      }
    }, 30000);

    return () => {
      clearInterval(interval);
      ws.close();
    };
  }, []);

  const updateQueueItem = (data) => {
    if (data.status === 'removed') {
      setQueueItems(prev => prev.filter(item => item.id !== data.id));
    } else {
      setQueueItems(prev => {
        const existing = prev.find(item => item.id === data.id);
        if (existing) {
          return prev.map(item =>
            item.id === data.id ? { ...item, ...data } : item
          );
        } else {
          return [...prev, data];
        }
      });
    }
  };

  return { queueItems, isConnected };
}
```

### Phase 6: Queue Status Bar (3 hours)

**Create:** `frontend/src/components/QueueStatusBar.js`

**Features:**
- Bottom-fixed bar (like VS Code status bar)
- Collapsed: Show "Processing 2 of 5" summary
- Expanded: Show all queue items with progress
- Buttons: Cancel, Retry (for failed), Remove, Pause/Resume

**Layout:**
```
┌─────────────────────────────────────────────────┐
│ ▲ Processing: 2 of 5  │  [Pause] [▼ Expand]   │  ← Collapsed
└─────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────┐
│ ▼ Queue (5 items)              [Pause] [▼]      │
├─────────────────────────────────────────────────┤
│ ● file1.mp3 - Transcribing... [████░░] 40%  [X]│
│ ○ file2.mp3 - Pending (2 in queue)          [X]│
│ ✓ file3.mp3 - Complete                          │
│ ✗ file4.mp3 - Failed: [Error]  [Retry]      [X]│
└─────────────────────────────────────────────────┘
                                                  ← Expanded
```

**CSS:**
```css
.queue-status-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: #f5f5f5;
  border-top: 1px solid #ddd;
  z-index: 1000;
}

.queue-status-bar.collapsed {
  height: 32px;
}

.queue-status-bar.expanded {
  max-height: 300px;
  overflow-y: auto;
}
```

### Phase 7: Integration (1 hour)

**Modify:** `frontend/src/App.js`

1. Add useWebSocket hook
2. Add QueueStatusBar component
3. Listen for completed items
4. Auto-refresh conversation list

```javascript
const { queueItems, isConnected } = useWebSocket();

useEffect(() => {
  const completedItems = queueItems.filter(
    item => item.status === 'completed' && !item.notified
  );

  if (completedItems.length > 0) {
    fetchConversations();
    // Mark as notified to prevent duplicate refreshes
  }
}, [queueItems]);

return (
  <div>
    {/* ... existing UI ... */}
    <QueueStatusBar items={queueItems} connected={isConnected} />
  </div>
);
```

**Modify:** `frontend/src/components/UploadForm.js`

1. Remove blocking upload
2. Show "Added to queue" message
3. Allow immediate next upload

```javascript
const handleSubmit = async (e) => {
  e.preventDefault();

  const response = await axios.post('/conversations/upload_audio', formData);
  const { queue_id, position } = response.data;

  console.log(`Added to queue at position ${position}`);
  setFile(null); // Clear form for next upload
};
```

---

## Key Files Reference

### Backend Files Created:
1. `backend/models.py` - TranscriptionQueue model (lines 67-93)
2. `backend/schemas.py` - Queue schemas (lines 152-203)
3. `backend/websocket_manager.py` - WebSocket manager (157 lines)
4. `backend/routers/queue.py` - Queue API (272 lines)
5. `backend/queue_worker.py` - Background worker (357 lines)
6. `backend/services/queue_service.py` - Queue CRUD (228 lines)

### Backend Files Modified:
1. `backend/main.py` - Import queue, start worker (lines 19, 54-67, 73)
2. `backend/routers/conversations.py` - upload_audio converted (lines 43-106)

### Frontend Files to Create:
1. `frontend/src/hooks/useWebSocket.js`
2. `frontend/src/components/QueueStatusBar.js`
3. `frontend/src/components/QueueStatusBar.css`

### Frontend Files to Modify:
1. `frontend/src/App.js`
2. `frontend/src/components/UploadForm.js`

---

## WebSocket Message Format

### Initial State (on connection):
```json
{
  "type": "initial_state",
  "data": [
    {
      "id": 1,
      "conversation_id": null,
      "upload_method": "file",
      "original_filename": "test.mp3",
      "status": "pending",
      "current_stage": null,
      "progress_percent": 0,
      "error_message": null,
      "created_at": "2025-11-10T22:00:00Z"
    }
  ]
}
```

### Queue Update:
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

### Removal:
```json
{
  "type": "queue_update",
  "data": {
    "id": 1,
    "status": "removed",
    "current_stage": null,
    "progress_percent": 0,
    "error_message": null,
    "conversation_id": 5
  }
}
```

---

## API Endpoints Reference

### Queue Management:
- `WS /queue/ws` - WebSocket connection
- `GET /queue/` - List queue items
- `GET /queue/status` - Queue summary
- `POST /queue/{id}/cancel` - Cancel item
- `DELETE /queue/{id}` - Remove item (pending/failed/cancelled only)
- `POST /queue/pause` - Pause processing
- `POST /queue/resume` - Resume processing
- `POST /queue/{id}/retry` - Retry failed item

### Upload (Modified):
- `POST /conversations/upload_audio` - Returns QueueUploadResponse
- `POST /conversations/upload_audio_url` - TODO: Convert to queue
- `POST /conversations/upload_youtube` - TODO: Convert to queue

---

## Testing Strategy

### Backend Testing:
1. Start backend, verify worker starts in logs
2. Upload file, verify queue item created
3. Watch WebSocket messages
4. Verify file processes through stages
5. Verify conversation created
6. Verify queue item auto-deleted
7. Test pause/resume
8. Test cancellation
9. Test failed item retry

### Frontend Testing:
1. Connect to WebSocket, verify initial state
2. Upload file, verify added to status bar
3. Watch real-time progress updates
4. Verify conversation list auto-refreshes on completion
5. Test cancel button
6. Test retry on failed item
7. Test pause/resume
8. Test multiple uploads
9. Test page refresh (queue persists)

---

## Known Issues to Address

### Issue 1: Download Functions Import
**File:** `backend/queue_worker.py` line 273-274
**Status:** Will work but imports private functions
**Fix:** Make functions public or move to service

### Issue 2: No Reconnection Logic
**File:** Frontend WebSocket hook
**Status:** Connection lost on disconnect
**Fix:** Add reconnection with exponential backoff

### Issue 3: No Progress During Transcription
**File:** `backend/queue_worker.py`
**Status:** Progress jumps at stage boundaries
**Fix:** Acceptable - WhisperX doesn't provide callbacks

---

## Uncommitted Changes

**All work is uncommitted on master branch**

Files to commit:
- 6 new backend files
- 2 modified backend files
- 1 migration file (unused)
- Documentation files

**Recommended commit message:**
```
feat: Implement queue-based upload system with WebSocket updates (backend)

- Add TranscriptionQueue model and database table
- Create WebSocketManager for real-time updates
- Implement TranscriptionWorker for background processing
- Add queue management API (list, cancel, pause, resume, retry)
- Convert upload_audio endpoint to use queue
- Auto-remove completed items after 5 seconds
- Serial processing: one file at a time
- WebSocket endpoint at /queue/ws for real-time progress

Backend ~80% complete. Frontend implementation pending.

Related documentation:
- dev/active/QUEUE-IMPLEMENTATION-2025-11-10.md
```

---

## Estimated Time to Complete

- **Backend remaining:** 30-60 minutes (2 endpoints + testing)
- **Frontend:** 5-6 hours
  - WebSocket hook: 1 hour
  - Status bar component: 3 hours
  - Integration: 1 hour
  - Testing: 1 hour

**Total remaining:** 6-7 hours

---

## Success Criteria

✅ Backend Checklist:
- [ ] All 3 upload endpoints use queue
- [ ] Worker processes files serially
- [ ] WebSocket broadcasts updates
- [ ] Pause/resume works
- [ ] Cancel works
- [ ] Retry failed items works
- [ ] Queue persists after restart
- [ ] Auto-remove completed items

✅ Frontend Checklist:
- [ ] WebSocket connects and receives updates
- [ ] Status bar shows queue items
- [ ] Real-time progress displayed
- [ ] Conversation list auto-refreshes
- [ ] Can upload multiple files without waiting
- [ ] Can cancel/retry/pause from UI
- [ ] Queue survives page refresh

---

**End of Handoff**
**Next Session:** Continue with remaining backend endpoints, then move to frontend
