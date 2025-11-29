# Phase 14: Model Benchmarking & Evaluation System

**Status:** PLANNING - NOT STARTED
**Created:** 2025-11-29
**Predecessor:** Phase 13 (Tech Debt Sprint)
**Priority:** After Phase 13 completion

---

## Overview

Create a proper system to detect new transcription models, benchmark them against current models, compare results, and confirm fitness for purpose before deployment.

---

## Current Situation (as of 2025-11-29)

### Current Model Configuration
- **Model in use:** `large-v2` (Whisper)
- **Hardware:** NVIDIA GeForce RTX 4090 Laptop GPU, CUDA 12.8
- **Framework:** WhisperX 3.7.4 with faster-whisper backend

### Available Model Options Researched

| Model | Accuracy | Speed | VRAM | WhisperX Compatible | Notes |
|-------|----------|-------|------|---------------------|-------|
| **large-v2** (current) | Baseline | 1x | ~10GB | ✅ Full | Current production model |
| **large-v3** | +10-20% WER* | 1x | ~10GB | ✅ Full | Mixed reviews - hallucination issues reported |
| **large-v3-turbo** | ~99% of v2 | 6x faster | ~6GB | ✅ Full | Best speed/accuracy balance |
| **distil-large-v3** | Within 1% of v3 | 6.3x faster | ~5GB | ⚠️ Partial | Relative timestamps only |
| **distil-large-v3.5** | Best short-form (7.08 WER) | 1.5x faster | ~5GB | ⚠️ Partial | Newest, limited testing |

*Official claim; real-world results vary significantly

### Key Research Findings

#### large-v3 Concerns
- OpenAI claims 10-20% WER reduction over v2
- Deepgram testing found 4x MORE errors in real-world scenarios due to hallucinations
- Community reports are inconsistent - some see improvements, others see regressions
- Sources:
  - https://huggingface.co/openai/whisper-large-v3
  - https://deepgram.com/learn/whisper-v3-results
  - https://community.openai.com/t/whisper-large-v3-model-vs-large-v2-model/535279

#### large-v3-turbo (Recommended for Testing)
- Released October 2024
- 6x faster than large-v3 with ~99% accuracy retention
- 809M params vs 1.55B for large models
- Full WhisperX compatibility including word-level alignment
- Model: `deepdml/faster-whisper-large-v3-turbo-ct2`
- Sources:
  - https://github.com/m-bain/whisperX/issues/898
  - https://medium.com/axinc-ai/whisper-large-v3-turbo-high-accuracy-and-fast-speech-recognition-model-be2f6af77bdc

#### distil-large-v3.5
- Newest distilled model (2024)
- 7.08 WER on short-form (better than turbo's 7.30)
- 1.5x faster than turbo
- **CAVEAT:** Only relative timestamps - breaks WhisperX alignment
- CTranslate2 version available: `distil-whisper/distil-large-v3.5-ct2`
- Source: https://huggingface.co/distil-whisper/distil-large-v3.5

#### Compatibility Warning
Distil models only record relative timestamps, which would break WhisperX's word-level alignment and speaker diarization features. Full Whisper models (large-v2, large-v3, large-v3-turbo) maintain full compatibility.

---

## Proposed System Requirements

### 1. Model Detection System
- Automatically check for new model releases on HuggingFace
- Monitor Systran/faster-whisper repository for new conversions
- Track model versions in database
- Alert on new model availability

### 2. Benchmarking Framework
- Standardized test audio corpus (various languages, speakers, audio quality)
- Automated WER (Word Error Rate) calculation
- Speaker diarization accuracy metrics
- Timestamp alignment accuracy
- Performance metrics (speed, VRAM usage, latency)

### 3. Comparison Dashboard
- Side-by-side transcription comparison
- Statistical significance testing
- Visual diff of transcriptions
- Performance charts

### 4. Fitness Validation
- Regression testing against known-good transcriptions
- Edge case testing (accents, background noise, multiple speakers)
- Production simulation with real workloads
- Rollback capability if new model underperforms

---

## Preliminary Task Outline

1. **Design benchmark corpus**
   - Select representative audio samples
   - Create ground truth transcriptions
   - Include edge cases

2. **Build benchmarking infrastructure**
   - Automated test runner
   - WER calculation
   - Performance profiling

3. **Create comparison tools**
   - Transcription diff viewer
   - Statistical analysis
   - Report generation

4. **Implement model management**
   - Model version tracking
   - A/B testing framework
   - Safe rollback mechanism

---

## Dependencies

- Phase 13 Week 2 complete (model version checker script created)
- `scripts/check_model_versions.py` provides foundation for model detection

---

## Open Questions (To Be Refined)

1. What constitutes "acceptable" WER difference for upgrade?
2. How many test samples are needed for statistical significance?
3. Should we include non-English language testing?
4. Integration with existing metrics system (Phase 8)?
5. Automated vs manual approval for model upgrades?

---

## References

- Model Version Checker: `backend/scripts/check_model_versions.py`
- Current Config: `backend/config.py` (WHISPER_MODEL_SIZE setting)
- WhisperX GitHub: https://github.com/m-bain/whisperX
- faster-whisper GitHub: https://github.com/SYSTRAN/faster-whisper
- Systran HuggingFace: https://huggingface.co/Systran

---

**Note:** This phase was added based on Session 7 research into model upgrade options. Full planning to occur after Phase 13 completion.
