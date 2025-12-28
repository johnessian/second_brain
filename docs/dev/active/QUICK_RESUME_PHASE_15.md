# Quick Resume: Phase 15 - Enhanced Diarization

**Date:** 2025-12-28
**Status:** READY TO IMPLEMENT

## TL;DR

User approved comprehensive implementation plan for:
- **Auto-detect audio type** (Zoom vs in-person) based on noise level
- **pyannote 4.0 direct integration** with min/max speaker hints
- **Both Re-diarize AND Full Reprocess** features
- **Persistent notifications** for low-confidence auto-detection
- **Speaker matching** to preserve friendly_names on re-diarization

## First Things to Do

```bash
# 1. Commit Session 11 changes (benchmark fixes)
cd /home/ionut/16-transcripter
git add backend/benchmarking/ backend/scripts/benchmark_models.py
git add docs/dev/active/SESSION_11_HANDOFF.md docs/dev/active/SESSION_12_HANDOFF.md
git commit -m "feat: Phase 14.5 complete + Phase 15 planning"

# 2. Create feature branch
git checkout -b phase-15-enhanced-diarization

# 3. Start implementation with database migration
```

## Key Decisions Made

| Item | Decision |
|------|----------|
| Architecture | Option C: WhisperX + pyannote 4.0 direct |
| Auto-detect threshold | 70% confidence |
| Speaker matching | 0.7 cosine similarity |
| Notifications | WebSocket (real-time) |
| Queue priority | New uploads first |
| Features | Both Re-diarize + Full Reprocess |

## Full Details

See: `docs/dev/active/SESSION_12_HANDOFF.md`

## User's Priority

1. Fix phantom speakers (most painful)
2. Fix wrong speaker labels
3. Improve transcription accuracy (least painful)
