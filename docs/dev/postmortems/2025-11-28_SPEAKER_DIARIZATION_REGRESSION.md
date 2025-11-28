# Postmortem: Speaker Diarization Regression

**Date**: 2025-11-28
**Severity**: High (Feature completely broken)
**Duration**: ~6 hours (from upgrade to fix)
**Impact**: All new transcriptions had all speakers labeled as "UNKNOWN"

## Summary

After dependency upgrades in Session 5, the speaker diarization feature stopped working. All segments in new transcriptions were assigned to a single speaker named "UNKNOWN" instead of being properly diarized into multiple speakers (SPEAKER_00, SPEAKER_01, etc.).

## Timeline

| Time | Event |
|------|-------|
| Session 5 | Ran `pip install --upgrade` including pyannote.audio 3.3.2 → 3.4.0 |
| Session 5 | WhisperX also upgraded to 3.7.4 (unnoticed breaking change) |
| Nov 28 19:53 | Conversation 35 transcribed - all 754 segments assigned to "UNKNOWN" |
| Session 6 | User reported symptom: "speaker diarization is broken" |
| Session 6 | Root cause identified: whisperx 3.7.4 module structure change |
| Session 6 | Fix implemented and verified |
| Session 6 | Conversation 35 regenerated - proper speaker distribution restored |

## Root Cause Analysis

### Technical Root Cause

**WhisperX 3.7.4 changed its module exports.** The `DiarizationPipeline` class was no longer exported at the package level.

| Import Path | WhisperX < 3.7.4 | WhisperX 3.7.4+ |
|-------------|------------------|-----------------|
| `whisperx.DiarizationPipeline` | Works | `AttributeError` |
| `from whisperx.diarize import DiarizationPipeline` | Works | Works |

### Code Path

1. `transcription.py:45` called `whisperx.DiarizationPipeline(...)`
2. This raised `AttributeError: module 'whisperx' has no attribute 'DiarizationPipeline'`
3. Exception caught silently at line 47-49, `_diarize_model` stayed `None`
4. Diarization skipped at line 124, segments got no speaker labels
5. `conversation_service.py:132` defaulted all segments to `"UNKNOWN"`

### Contributing Factors

1. **Silent failure**: The exception was caught and logged, but the function continued without diarization
2. **No test coverage**: No automated test verified DiarizationPipeline could be loaded
3. **Dependency upgrade without testing**: `pip install --upgrade` was run without running the full test suite afterward
4. **Missing import change documentation**: WhisperX changelog didn't clearly document this breaking change

## Resolution

### Immediate Fix

Changed the import in `transcription.py` from:
```python
_diarize_model = whisperx.DiarizationPipeline(use_auth_token=hf_token, device=DEVICE)
```

To:
```python
from whisperx.diarize import DiarizationPipeline
_diarize_model = DiarizationPipeline(use_auth_token=hf_token, device=DEVICE)
```

### Verification

1. Test written first (TDD approach) that fails when import is wrong
2. Fix implemented
3. Tests pass
4. Conversation 35 regenerated: 754 segments properly distributed across 3 speakers

## Forward-Looking Action Points

### 1. Mandatory Test Coverage for Critical Dependencies

**Action**: Add regression tests for all external library imports used in critical paths.

**File**: `backend/tests/test_integration/test_transcription_diarization.py`

Tests added:
- `test_diarization_pipeline_importable_from_whisperx` - Verifies correct import path
- `test_transcription_module_loads_diarization_correctly` - Verifies our code can load it
- `test_load_models_sets_diarize_model_when_hf_token_present` - Verifies model loads
- `test_diarization_returns_speaker_labels_not_unknown` - Verifies output format

### 2. Dependency Upgrade Procedure

**Action**: Create a checklist for dependency upgrades.

Before upgrading:
- [ ] Document current versions
- [ ] Check changelogs for breaking changes
- [ ] Run full test suite

After upgrading:
- [ ] Run full test suite
- [ ] Verify critical features manually (transcription, diarization, summarization)
- [ ] Document any issues encountered

### 3. Better Error Visibility

**Action**: Consider failing fast or warning loudly when diarization model fails to load.

Current behavior: Silent failure with log message only
Proposed: Log a WARNING that's visible in the API response or a dedicated health check

### 4. Pin Critical Dependencies

**Action**: Consider pinning whisperx to known-working versions, or at minimum document compatible version ranges.

```
# requirements.txt
whisperx>=3.7.4  # Tested with lazy import from whisperx.diarize
pyannote.audio>=3.4.0  # Requires pyannote.core 5.x
```

## Lessons Learned

1. **Test your imports**: Just because a library is installed doesn't mean the expected API surface is available. Test import paths explicitly.

2. **Silent failures are dangerous**: Catching exceptions and continuing can mask critical failures. Consider whether "graceful degradation" is actually desired.

3. **Upgrade with caution**: Even "maintenance" releases can have unexpected side effects through transitive dependencies.

4. **TDD catches regressions**: Writing the failing test first proved the fix was correct - the test passed only after the fix was applied.

## Related Issues

- [WhisperX Issue #1195](https://github.com/m-bain/whisperX/issues/1195) - Type mismatch in `assign_word_speakers`
- Pyannote.audio 3.4.0 pins pyannote.core to 5.0.0

## References

- Session 5 Handoff: `docs/dev/active/SESSION_5_HANDOFF.md`
- Test file: `backend/tests/test_integration/test_transcription_diarization.py`
- Fixed file: `backend/transcription.py:45-47`
