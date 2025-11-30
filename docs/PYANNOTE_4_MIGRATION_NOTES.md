# Pyannote 4.0 Migration Notes

**Created:** 2025-11-30
**Status:** Research Complete - Ready for Sandbox Implementation
**Current Version:** pyannote.audio 3.4.0
**Target Version:** pyannote.audio 4.0.x with community-1 model

---

## Executive Summary

Pyannote 4.0 was released November 19, 2025 with the community-1 diarization model. It offers significant improvements (+28% accuracy vs 3.1) but has breaking API changes that require code modifications. This document captures all findings for the sandbox implementation and eventual production migration.

---

## Compatibility Check

| Requirement | Current State | Status |
|-------------|---------------|--------|
| Python >= 3.10 | Python 3.12.3 | ✅ Compatible |
| PyTorch | 2.8.0+cu128 | ✅ Compatible |
| HuggingFace Hub | Installed | ✅ Compatible |
| ffmpeg | Required for audio I/O | ⚠️ Verify installed |

---

## Breaking Changes from 3.4.0 to 4.0

### 1. Authentication Parameter Rename (CRITICAL)

```python
# Before (3.x)
from whisperx.diarize import DiarizationPipeline
pipeline = DiarizationPipeline(use_auth_token=HF_TOKEN, device=DEVICE)

# After (4.0)
from pyannote.audio import Pipeline
pipeline = Pipeline.from_pretrained(
    "pyannote/speaker-diarization-community-1",
    token=HF_TOKEN  # <-- RENAMED from use_auth_token
)
```

**Impact on our code:** `backend/transcription.py` line 75

### 2. Model Identifier Change

```python
# Before (3.x) - WhisperX default
model = "pyannote/speaker-diarization-3.1"

# After (4.0) - New community model
model = "pyannote/speaker-diarization-community-1"
```

### 3. Audio Backend Changes

- **Removed:** sox, soundfile backends
- **Required:** ffmpeg only
- Multi-channel audio no longer auto-downmixed to mono

```python
# Before (3.x) - Automatic handling
pipeline(audio_path)

# After (4.0) - May need explicit mono conversion
from pyannote.audio.core.io import Audio
audio = Audio(mono=True)  # Explicit mono mixing
```

### 4. Cache Directory Change

```python
# Before (3.x)
# Could use PYANNOTE_CACHE environment variable

# After (4.0)
# Uses huggingface_hub cache directory only
# ~/.cache/huggingface/hub/
```

### 5. Model Loading Syntax

```python
# Before (3.x) - Revision syntax
Pipeline.from_pretrained("pyannote/model@v1.0")

# After (4.0) - Keyword argument
Pipeline.from_pretrained("pyannote/model", revision="v1.0")
```

---

## New Features in 4.0

### 1. Exclusive Speaker Diarization (Important!)

This new feature simplifies reconciliation between diarization and transcription timestamps:

```python
output = pipeline("audio.wav")

# Traditional output (overlapping segments possible)
regular_diarization = output.speaker_diarization

# New: Exclusive mode (no overlaps, cleaner for transcription)
exclusive_diarization = output.exclusive_speaker_diarization
```

**Benefit for our use case:** The exclusive mode should produce cleaner speaker boundaries that align better with WhisperX transcription segments.

### 2. Improved Speaker Counting

- VBx clustering instead of agglomerative hierarchical clustering
- Better accuracy on speaker count detection
- Configurable bounds: `min_speakers`, `max_speakers`, `num_speakers`

### 3. Offline Usage

Pipelines can be cloned and used without internet connection:
```bash
git clone https://huggingface.co/pyannote/speaker-diarization-community-1
# Then load from local path
```

---

## WhisperX Compatibility Analysis

### Current Architecture

WhisperX has its own `DiarizationPipeline` wrapper:

```python
# whisperx/diarize.py
class DiarizationPipeline:
    def __init__(self, model_name=None, use_auth_token=None, device="cpu"):
        # Defaults to "pyannote/speaker-diarization-3.1"
        model_config = model_name or "pyannote/speaker-diarization-3.1"
        self.model = Pipeline.from_pretrained(
            model_config,
            use_auth_token=use_auth_token
        ).to(device)
```

### Sandbox Strategy

For benchmarking, we will **bypass WhisperX's DiarizationPipeline** and use pyannote 4.0 directly:

```python
# benchmarking/engines/pyannote4_engine.py
from pyannote.audio import Pipeline

class Pyannote4Engine(DiarizationEngine):
    def load_model(self):
        self._pipeline = Pipeline.from_pretrained(
            "pyannote/speaker-diarization-community-1",
            token=settings.HF_TOKEN  # Note: 'token' not 'use_auth_token'
        ).to(torch.device("cuda"))

    def diarize(self, audio_path, transcript_segments):
        output = self._pipeline(audio_path)
        # Use exclusive_speaker_diarization for cleaner boundaries
        diarization = output.exclusive_speaker_diarization
        # Convert to format compatible with whisperx.assign_word_speakers()
        return self._to_dataframe(diarization)
```

### Integration with WhisperX

WhisperX's `assign_word_speakers()` expects a pandas DataFrame with columns:
- `start`: Segment start time
- `end`: Segment end time
- `speaker`: Speaker label

Pyannote 4.0 output can be converted to this format:

```python
def _to_dataframe(self, diarization):
    """Convert pyannote Annotation to WhisperX-compatible DataFrame."""
    import pandas as pd

    records = []
    for segment, track, speaker in diarization.itertracks(yield_label=True):
        records.append({
            "start": segment.start,
            "end": segment.end,
            "speaker": speaker
        })
    return pd.DataFrame(records)
```

---

## Production Migration Steps (If Benchmark Proves Favorable)

### Step 1: Update Requirements

```txt
# requirements.txt
# Before
pyannote.audio==3.4.0

# After
pyannote.audio>=4.0.0
```

### Step 2: Update transcription.py

```python
# backend/transcription.py - Line 70-76

# Before (current production)
if _diarize_model is None and HF_TOKEN:
    logger.info("Loading Diarization model...")
    try:
        from whisperx.diarize import DiarizationPipeline
        _diarize_model = DiarizationPipeline(use_auth_token=HF_TOKEN, device=DEVICE)
        logger.info("Diarization model loaded successfully.")

# After (pyannote 4.0)
if _diarize_model is None and HF_TOKEN:
    logger.info("Loading Diarization model...")
    try:
        from pyannote.audio import Pipeline
        _diarize_model = Pipeline.from_pretrained(
            "pyannote/speaker-diarization-community-1",
            token=HF_TOKEN  # Changed from use_auth_token
        ).to(torch.device(DEVICE))
        logger.info("Diarization model loaded successfully.")
```

### Step 3: Update Diarization Call

```python
# backend/transcription.py - Line 145

# Before (using WhisperX wrapper)
diarize_segments = _diarize_model(audio)

# After (using pyannote 4.0 directly)
diarization_output = _diarize_model(audio)
# Use exclusive diarization for cleaner boundaries
diarize_segments = _convert_to_dataframe(diarization_output.exclusive_speaker_diarization)
```

### Step 4: Add Conversion Helper

```python
def _convert_to_dataframe(diarization):
    """Convert pyannote Annotation to DataFrame for assign_word_speakers()."""
    import pandas as pd
    records = []
    for segment, track, speaker in diarization.itertracks(yield_label=True):
        records.append({
            "start": segment.start,
            "end": segment.end,
            "speaker": speaker
        })
    return pd.DataFrame(records)
```

---

## Dependency Considerations

### torchcodec

Pyannote 4.0 may require torchcodec for some operations. Check if it's automatically installed:

```bash
pip show torchcodec
```

If not available and needed, install separately:
```bash
pip install torchcodec
```

### Coexistence with 3.4.0

**Question:** Can pyannote 4.0 coexist with 3.4.0 in the same environment?

**Answer:** No, only one version can be installed at a time. The sandbox will need to:
1. Install pyannote 4.0 temporarily for benchmarking
2. Or use a separate virtual environment
3. Or lazy-import with version checking

**Recommended approach for sandbox:** Install pyannote 4.0 in the main environment during benchmark. WhisperX's DiarizationPipeline should still work with pyannote 4.0 (it just wraps it), but we'll use pyannote directly for the benchmark to access new features.

---

## Performance Expectations

Based on pyannote's benchmarks:

| Metric | pyannote 3.1 | pyannote 4.0 community-1 |
|--------|--------------|-------------------------|
| DER (AMI) | Baseline | +28% improvement |
| Speaker count accuracy | ~50% on hard cases | ~70% on hard cases |
| Processing speed | 31s/hour | Similar (VBx may add slight overhead) |

---

## Testing Checklist for Sandbox

- [ ] pyannote.audio 4.0 installs without conflicts
- [ ] community-1 model downloads successfully
- [ ] Token authentication works with new `token=` parameter
- [ ] Audio processing works (check mono conversion)
- [ ] exclusive_speaker_diarization output available
- [ ] Output can be converted to WhisperX-compatible format
- [ ] assign_word_speakers() works with converted output
- [ ] Speaker count matches expected for test samples
- [ ] No memory leaks or VRAM issues

---

## References

- [pyannote 4.0 Release Blog](https://www.pyannote.ai/blog/community-1)
- [pyannote GitHub Changelog](https://github.com/pyannote/pyannote-audio/blob/develop/CHANGELOG.md)
- [community-1 HuggingFace Model](https://huggingface.co/pyannote/speaker-diarization-community-1)
- [WhisperX DiarizationPipeline](https://github.com/m-bain/whisperX/blob/main/whisperx/diarize.py)

---

**Last Updated:** 2025-11-30
**Author:** Phase 14 Planning
