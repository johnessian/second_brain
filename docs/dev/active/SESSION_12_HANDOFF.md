# Session 12 Handoff: Phase 15 - Enhanced Diarization Implementation Plan COMPLETE

**Date:** 2025-12-28
**Session Focus:** Create comprehensive implementation plan for Option C (Hybrid) with enhanced diarization
**Git Status:** UNCOMMITTED CHANGES (SESSION_11 files still pending)
**Next Action:** BEGIN IMPLEMENTATION of Phase 15

---

## SESSION SUMMARY

### What Was Accomplished
1. **User answered all clarifying questions** about audio characteristics
2. **Database analysis** of 34 conversations to find phantom speaker patterns
3. **Architecture recommendation report** created with Option C (Hybrid)
4. **Detailed implementation plan** created (~22-24 hours estimated)
5. **User approved all decisions** - ready to implement

---

## USER'S AUDIO CHARACTERISTICS (Critical Context)

| Question | Answer |
|----------|--------|
| **Audio length** | 30 min to 3 hours |
| **Speaker count** | 2 to 8 speakers |
| **Audio quality** | Zoom calls + in-person meeting rooms with echo |
| **Overlapping speech** | Happens frequently |
| **Phantom speaker frequency** | 1 in 4-5 conversations (20-25%) |
| **Zoom pattern** | 2 real → 3-4 detected (50-50 chance) |
| **In-person pattern** | 3 real → 5-7 detected (always has issues) |
| **Short utterances** | Frequently assigned to phantom speakers |
| **Mid-sentence splits** | Yes, happens (e.g., "Hello! How are you? Fine" all to one speaker) |
| **Primary language** | English (occasionally Czech) |
| **Priority #1** | Too many phantom speakers to merge |
| **Priority #2** | Wrong speaker labels on segments |
| **Priority #3** | Transcription text errors |
| **Processing constraint** | Real-time or close to real-time (no overnight) |
| **Hardware** | RTX 4090 Laptop - 16GB VRAM |
| **pyannote config tried** | None - never experimented with parameters |

---

## DATABASE ANALYSIS FINDINGS

### Conversation Statistics
- **Total conversations:** 34
- **Total segments:** 18,435
- **Average segment duration:** 4.42 seconds
- **Speaker range:** 1-12 per conversation

### Phantom Speaker Patterns Identified
1. **UNKNOWN speaker:** Appears in 8 conversations with short utterances ("Yeah", "OK", "Hmm")
2. **High speaker counts (8-12):** Often legitimate Q&A sessions, not phantom
3. **1:1 conversations:** Clean speaker separation works well
4. **Phantom indicators:** Speakers with <20 segments in long conversations

### Key Insight
Real phantom speaker issues are in **mid-sized meetings** (3-5 expected speakers), not the Q&A sessions. User's 50-50 experience on Zoom calls confirmed by data patterns.

---

## APPROVED ARCHITECTURE: OPTION C (HYBRID)

### Data Flow
```
Audio File
    ↓
┌─────────────────────────────────────────┐
│ AudioTypeDetector.analyze()             │
│ - Estimate noise level                  │
│ - Detect reverb amount                  │
│ - Output: (audio_type, confidence)      │
└─────────────────────────────────────────┘
    ↓
confidence >= 70%? ──yes──> Proceed automatically
    ↓ no
Create PendingDiarizationSettings (persistent notification)
    ↓
User provides settings via WebSocket notification
    ↓
┌─────────────────────────────────────────┐
│ WhisperX (large-v3-turbo)               │
│ - Transcription                         │
│ - Word-level alignment via wav2vec2     │
│ Output: words[] with timestamps         │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│ pyannote 4.0 (direct pipeline)          │
│ - min_speakers / max_speakers hints     │
│ - Clustering threshold by audio type    │
│ Output: speaker segments                │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│ whisperx.assign_word_speakers()         │
│ - Maps words to speaker segments        │
└─────────────────────────────────────────┘
    ↓
Store conversation + speaker embeddings
```

---

## APPROVED IMPLEMENTATION DECISIONS

| Decision | User's Choice |
|----------|---------------|
| **Reprocess features** | BOTH Re-diarize AND Full Reprocess |
| **Audio type detection** | Auto-detect based on noise level |
| **Auto-proceed threshold** | >= 70% confidence |
| **Low confidence behavior** | Pause with persistent notification (survives restart) |
| **Speaker matching threshold** | 0.7 similarity (configurable) |
| **Notifications** | WebSocket (real-time) |
| **Queue priority** | Single queue with priority field (new uploads = high, reprocess = low) |
| **Batch reprocess filters** | All conversations, date range, or keywords |
| **Audio file check** | Only reprocess if audio file exists |
| **Confidence display** | Green (0.8+), Yellow (0.5-0.8), Red (<0.5) - configurable |
| **Settings storage** | JSON config file (settings page noted for future) |

---

## IMPLEMENTATION PLAN OVERVIEW

### Phase 1: Database Schema (1h)
New columns on `conversations`:
- `audio_type` (String)
- `expected_speakers` (Integer)
- `diarization_confidence` (Float)
- `detected_speakers` (Integer)
- `audio_type_confidence` (Float)
- `can_reprocess` (Boolean)

New table: `pending_diarization_settings`
- Stores items waiting for user input
- Survives backend restart (persistent notifications)

### Phase 2: Configuration System (30m)
New file: `backend/diarization_config.json`
```json
{
  "audio_detection": {
    "noise_threshold_low": 0.02,
    "noise_threshold_high": 0.08,
    "auto_proceed_confidence": 0.70
  },
  "diarization": {
    "clustering_thresholds": {
      "zoom": 0.5,
      "in_person": 0.7,
      "unknown": 0.55
    },
    "min_segment_duration": 0.5,
    "speaker_matching_threshold": 0.7
  },
  "confidence_display": {
    "good_threshold": 0.8,
    "warning_threshold": 0.5
  }
}
```

### Phase 3: Audio Type Detector (2h)
New file: `backend/audio_analyzer.py`
- Uses librosa for audio analysis
- Estimates noise floor from quiet sections
- Estimates reverb from transient decay
- Returns (audio_type, confidence) tuple

### Phase 4: Transcription Engine Updates (3h)
File: `backend/transcription.py`
- Load pyannote 4.0 directly (not through WhisperX)
- Add min_speakers/max_speakers parameters
- Apply clustering thresholds by audio type
- Calculate and return diarization confidence score

### Phase 5: Speaker Matching Algorithm (2h)
For re-diarization:
- Extract speaker embeddings from pyannote
- Store embeddings in database
- On re-diarize: match new speakers to old by cosine similarity
- Preserve friendly_names from matched speakers
- Allow new speakers if no match found

### Phase 6: Queue Worker Updates (2h)
File: `backend/queue_worker.py`
- Run AudioTypeDetector before diarization
- If confidence >= 70%: proceed automatically
- If confidence < 70%: create PendingDiarizationSettings, wait
- Support priority field (new uploads = 1, reprocess = 2)
- Process priority=1 items before priority=2

### Phase 7: API Endpoints (4h)
New endpoints:
- `GET /conversations/{id}/can-reprocess` - Check audio file exists
- `POST /conversations/{id}/re-diarize` - Diarization only (preserve transcription)
- `POST /conversations/{id}/reprocess` - Full reprocess (everything new)
- `POST /conversations/batch-reprocess` - Queue multiple for reprocessing
- `GET /pending-settings` - Get pending diarization settings
- `POST /pending-settings/{id}/resolve` - User provides settings

### Phase 8: Frontend Updates (5.5h)
New components:
- `PendingSettingsNotification.js` - Persistent notification bar
- `DiarizationSettingsModal.js` - Audio type + speaker count selection
- `ReprocessButton.js` - Per-conversation reprocess controls
- `DiarizationConfidenceBadge.js` - Green/yellow/red indicator
- `BatchReprocessPage.js` - Batch reprocess UI with filters

### Phase 9: Tests (3h)
- Unit tests for AudioTypeDetector
- Unit tests for speaker matching
- Integration tests for re-diarize flow
- Integration tests for batch reprocess
- WebSocket notification tests

**Total Estimated Effort:** 22-24 hours

---

## TECHNICAL DECISIONS (For Implementation)

### Re-Diarize vs Full Reprocess

| Feature | Re-Diarize | Full Reprocess |
|---------|------------|----------------|
| Transcription | Keep existing | Redo with latest Whisper |
| Word alignment | Keep existing | Redo with latest wav2vec2 |
| Diarization | Redo with new settings | Redo with new settings |
| Title | Keep existing | Regenerate |
| Summary | Keep existing | Regenerate |
| Speaker friendly_names | Preserve via matching | Preserve via matching |
| Use case | Fix phantom speakers | Benefit from model upgrades |
| Speed | Faster | Slower |

### Speaker Matching Flow
```
Old Conversation:
  SPEAKER_00 (friendly: "John") → embedding_0
  SPEAKER_01 (friendly: "Jane") → embedding_1
  SPEAKER_02 (no friendly name) → embedding_2

Re-diarize produces:
  NEW_SPEAKER_00 → new_embedding_0
  NEW_SPEAKER_01 → new_embedding_1

Matching (threshold 0.7):
  cosine(new_embedding_0, embedding_1) = 0.85 → Match! NEW_00 = "Jane"
  cosine(new_embedding_1, embedding_0) = 0.78 → Match! NEW_01 = "John"

Result:
  SPEAKER_00 (friendly: "Jane") ← was SPEAKER_01
  SPEAKER_01 (friendly: "John") ← was SPEAKER_00
  (SPEAKER_02 with no match disappears - it was a phantom)
```

### Queue Priority Implementation
```python
class TranscriptionQueue(Base):
    # ... existing fields ...
    priority = Column(Integer, default=1)  # 1=high (new), 2=low (reprocess)

# Worker query
pending = db.query(TranscriptionQueue).filter(
    TranscriptionQueue.status == 'pending'
).order_by(
    TranscriptionQueue.priority.asc(),  # Priority first
    TranscriptionQueue.created_at.asc()  # Then FIFO
).first()
```

---

## FILES TO CREATE (New)

| File | Purpose |
|------|---------|
| `backend/audio_analyzer.py` | AudioTypeDetector class |
| `backend/diarization_config.json` | Configurable thresholds |
| `backend/routers/pending_settings.py` | Pending settings endpoints |
| `frontend/src/components/PendingSettingsNotification.js` | Notification bar |
| `frontend/src/components/DiarizationSettingsModal.js` | Settings modal |
| `frontend/src/components/ReprocessButton.js` | Reprocess controls |
| `frontend/src/components/DiarizationConfidenceBadge.js` | Confidence indicator |
| `frontend/src/components/BatchReprocessPage.js` | Batch reprocess UI |

## FILES TO MODIFY (Existing)

| File | Changes |
|------|---------|
| `backend/models.py` | Add new columns + PendingDiarizationSettings table |
| `backend/schemas.py` | Add DiarizationSettings, BatchReprocessRequest schemas |
| `backend/config.py` | Load diarization_config.json |
| `backend/transcription.py` | pyannote 4.0 direct, speaker embeddings, confidence |
| `backend/queue_worker.py` | Auto-detect flow, priority handling |
| `backend/routers/conversations.py` | Add reprocess endpoints |
| `backend/websocket_manager.py` | Add pending settings broadcast |
| `backend/main.py` | Include pending_settings router |
| `frontend/src/App.js` | Add PendingSettingsNotification |
| `frontend/src/components/ConversationDetail.js` | Add ReprocessButton, ConfidenceBadge |

---

## NOTES FOR FUTURE

### Settings Page Candidates
When building the settings page, include:
- Diarization thresholds (noise_threshold_low/high)
- Auto-proceed confidence threshold (currently 70%)
- Speaker matching threshold (currently 0.7)
- Clustering thresholds per audio type
- Confidence display colors
- Default language
- Model selection

### Dependencies to Add
- `librosa` (likely already installed with whisperx)
- Verify scipy for cosine similarity

---

## QUICK START FOR NEXT SESSION

```bash
# 1. Check current git status
cd /home/ionut/16-transcripter
git status

# 2. Commit Session 11 changes if not done
git add backend/benchmarking/ backend/scripts/benchmark_models.py docs/dev/active/
git commit -m "fix: Phase 14.5 - pyannote 4.0 upgrade testing fixes"

# 3. Create feature branch for Phase 15
git checkout -b phase-15-enhanced-diarization

# 4. Start with database migration
# Create alembic migration for new columns + table
```

### Implementation Order
1. Database migration (safest to do first)
2. Configuration file
3. AudioTypeDetector class
4. Update transcription.py
5. Speaker matching algorithm
6. Queue worker updates
7. API endpoints
8. Frontend components
9. Tests

---

## CONTEXT FOR AI CONTINUATION

### Key Concepts to Remember
- **Option C (Hybrid)**: WhisperX for transcription/alignment, pyannote 4.0 direct for diarization
- **Auto-detect**: Analyze noise level to determine Zoom vs in-person
- **70% threshold**: Below this, pause and ask user
- **Persistent notifications**: Database-backed, survive restarts
- **Speaker matching**: 0.7 cosine similarity threshold, preserve friendly_names
- **Dual features**: Re-diarize (fast, diarization only) + Full Reprocess (everything)
- **Priority queue**: New uploads before reprocessing

### User's Pain Points (Remember These)
1. **Phantom speakers in Zoom calls** - 50% of the time, 2 real → 3-4 detected
2. **Phantom speakers in in-person** - Always an issue, 3 real → 5-7 detected
3. **Short utterances** - "Yeah", "OK" assigned to wrong/phantom speakers
4. **Mid-sentence splits** - Dialogue merged into one speaker's turn

### Key Files to Reference
- Current production: `backend/transcription.py`
- pyannote 4.0 direct example: `backend/benchmarking/engines/pyannote4_engine.py`
- Speaker matching model: pyannote's embedding model (comes with diarization pipeline)
- WebSocket infrastructure: `backend/websocket_manager.py`

---

**Last Updated:** 2025-12-28 (Session 12)
**Status:** IMPLEMENTATION PLAN APPROVED - Ready to begin Phase 15
**Uncommitted:** Session 11 files (benchmark fixes) + this handoff document
