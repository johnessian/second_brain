# ADR-002: WhisperX for Transcription

**Date:** 2025-01-23
**Status:** Accepted
**Deciders:** Development Team

## Context

The application needs speech-to-text capability with:
- High accuracy across multiple languages (English, Romanian, Czech)
- Speaker diarization (who said what)
- Word-level timestamps for precise navigation
- Local execution (no cloud API costs)

## Decision

Use WhisperX with faster-whisper backend for transcription and Pyannote for speaker diarization.

## Rationale

### Why WhisperX

1. **Word-Level Alignment**: Unlike base Whisper, WhisperX provides accurate word-level timestamps using phoneme-based forced alignment.

2. **Speaker Diarization Integration**: Seamless integration with Pyannote for speaker identification, matching speakers to transcript segments.

3. **Performance**:
   - Uses faster-whisper (CTranslate2) backend
   - 4x faster than original Whisper
   - INT8 quantization reduces memory usage

4. **Model Quality**:
   - large-v2/v3 models provide state-of-the-art accuracy
   - Supports 99+ languages
   - Handles accents and noise well

5. **Local Execution**:
   - Runs entirely on local GPU (RTX 4090 Laptop)
   - No API costs
   - No data leaves the machine

### Current Configuration

```
WhisperX: 3.7.4
Whisper Model: large-v3-turbo (6x faster than large-v2)
Pyannote: 3.4.0
Compute Type: int8 (reduced VRAM)
Device: CUDA
```

### Trade-offs Accepted

- **GPU Required**: CPU-only is too slow for practical use
- **Memory Usage**: Large models require ~6-10GB VRAM
- **Startup Time**: Model loading takes 10-30 seconds

## Alternatives Considered

### OpenAI Whisper API
- **Pros**: No GPU required, always up-to-date
- **Cons**: Per-minute costs, requires internet, data leaves machine
- **Verdict**: Conflicts with self-hosted, privacy-focused design

### Google Speech-to-Text
- **Pros**: Good accuracy, streaming support
- **Cons**: Cloud-only, costs, limited diarization
- **Verdict**: Not suitable for local deployment

### Vosk
- **Pros**: Lightweight, fast, offline
- **Cons**: Lower accuracy, limited languages
- **Verdict**: Quality not sufficient for professional use

### Assembly AI
- **Pros**: Good diarization, good API
- **Cons**: Cloud-only, subscription costs
- **Verdict**: Conflicts with self-hosted design

## Consequences

### Positive
- High-quality transcriptions
- Precise word-level timestamps
- Speaker identification works well
- No recurring costs
- Privacy preserved (local processing)

### Negative
- Requires NVIDIA GPU with CUDA
- First-time model download (~3GB)
- GPU memory limitations affect batch sizes
- Updates require manual package upgrades

## Model Upgrade Path

Phase 14 will implement a model benchmarking system to:
1. Detect new model releases
2. Benchmark against current model
3. Validate quality before switching
4. Support A/B testing

Current model evolution:
- large-v2 (baseline)
- large-v3 (mixed results, some hallucination issues)
- large-v3-turbo (current: 6x faster, ~99% accuracy of v2)

## References

- [WhisperX GitHub](https://github.com/m-bain/whisperX)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- [Pyannote](https://github.com/pyannote/pyannote-audio)
