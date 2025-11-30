# Model Benchmarking Guide

Phase 14: Model Benchmarking & Evaluation System

This guide covers the CLI-based benchmarking system for evaluating transcription and diarization models.

---

## Quick Start

```bash
# Activate virtual environment
cd /home/ionut/16-transcripter
source backend/venv/bin/activate

# Check for model updates
python backend/scripts/benchmark_models.py --check-updates

# Run quick benchmark (3-5 samples)
python backend/scripts/benchmark_models.py --run --quick

# Run full benchmark (10 samples)
python backend/scripts/benchmark_models.py --run

# View last results
python backend/scripts/benchmark_models.py --show-results
```

---

## CLI Reference

### Check for Updates

```bash
python backend/scripts/benchmark_models.py --check-updates
```

Checks HuggingFace and PyPI for new model versions. Shows available updates with migration type (SIMPLE or COMPLEX).

### Run Benchmark

```bash
# Standard run (10 samples)
python backend/scripts/benchmark_models.py --run

# Quick validation (3-5 samples)
python backend/scripts/benchmark_models.py --run --quick

# Extended (all samples)
python backend/scripts/benchmark_models.py --run --extended

# Custom sample count
python backend/scripts/benchmark_models.py --run --samples 15

# Test specific engines
python backend/scripts/benchmark_models.py --run --engines large-v3-turbo,pyannote-4.0

# Custom evaluator model
python backend/scripts/benchmark_models.py --run --evaluator-model gpt-4o-mini

# Custom output path
python backend/scripts/benchmark_models.py --run --output ./my_results.json
```

### Resume Interrupted Benchmark

```bash
python backend/scripts/benchmark_models.py --resume
```

Detects and resumes any interrupted benchmarks. State is saved after each sample, so minimal work is lost.

### View Results

```bash
# View last results
python backend/scripts/benchmark_models.py --show-results

# View specific results file
python backend/scripts/benchmark_models.py --show-results --output ./benchmark_results_2025-11-30.json
```

### Clean Up

```bash
python backend/scripts/benchmark_models.py --clean
```

Removes benchmark state files, results, and backups.

---

## Models Benchmarked

### Transcription Models

| Model | Description | Migration Type |
|-------|-------------|----------------|
| production (large-v2) | Current production model | Baseline |
| large-v3 | Standard v3 model | SIMPLE |
| large-v3-turbo | 6x faster, ~99% accuracy | SIMPLE |
| distil-large-v3 | Fastest option | SIMPLE |

### Diarization Models

| Model | Description | Migration Type |
|-------|-------------|----------------|
| pyannote 3.4.0 | Current production | Baseline |
| pyannote 4.0 + community-1 | +28% accuracy improvement | COMPLEX |

---

## Understanding Results

### Transcription Metrics

- **WER (Word Error Rate)**: Lower is better. Measures transcription accuracy.
- **GenAI Wins**: Number of comparisons won against production.
- **Speed**: Processing speed relative to baseline (e.g., 6.2x = 6.2 times faster).

### Diarization Metrics

- **Speaker Accuracy**: Percentage of samples with correct speaker count.
- **Boundary Score**: GenAI evaluation of boundary naturalness (1-10 scale).
- **GenAI Wins**: Number of comparisons won against production.

### Recommendations

After benchmarking, the system provides recommendations:

- **SIMPLE migrations**: Config-only changes. Can be applied with one click.
- **COMPLEX migrations**: Require code changes. A migration guide is provided.

---

## Migration Types

### Simple Migrations (One-Click)

For transcription model changes that only require updating `.env`:

```bash
# Before
WHISPER_MODEL_SIZE=large-v2

# After (auto-updated)
WHISPER_MODEL_SIZE=large-v3-turbo
```

The migrator:
1. Creates a backup of `.env`
2. Updates the config value
3. Verifies the change
4. Reports success or rolls back

### Complex Migrations (Manual)

For changes requiring code modifications (e.g., pyannote 4.0):

1. Benchmark results are displayed
2. A migration guide is generated
3. **No automatic changes are made**
4. See `docs/PYANNOTE_4_MIGRATION_NOTES.md` for full guide

---

## Configuration

### Environment Variables

Add to `backend/.env`:

```bash
# Benchmarking (Phase 14)
BENCHMARK_EVALUATOR_MODEL=gpt-4o        # GenAI model for evaluation
BENCHMARK_SAMPLE_SIZE=10                 # Default sample count
BENCHMARK_GENAI_EVALUATIONS=3            # Evaluations per comparison
BENCHMARK_AGREEMENT_THRESHOLD=0.6        # Required agreement ratio
```

### Default Values

| Setting | Default | Description |
|---------|---------|-------------|
| BENCHMARK_EVALUATOR_MODEL | gpt-4o | GenAI model for comparative evaluation |
| BENCHMARK_SAMPLE_SIZE | 10 | Default number of samples |
| BENCHMARK_GENAI_EVALUATIONS | 3 | Evaluations per comparison |
| BENCHMARK_AGREEMENT_THRESHOLD | 0.6 | Required agreement for reliable result |

---

## File Locations

| Directory | Purpose |
|-----------|---------|
| `benchmarking/data/` | Downloaded datasets (VoxPopuli, etc.) |
| `benchmarking/state/` | Saved benchmark state (for resume) |
| `benchmarking/results/` | Results JSON files |
| `benchmarking/backups/` | `.env` backups during migration |

---

## GenAI Evaluation

The system uses GPT-4o (configurable) for comparative evaluation:

### Transcription Evaluation

Compares two transcriptions and determines:
- Which makes more grammatical sense
- Which appears more accurate and natural
- Which has fewer hallucinations

### Diarization Evaluation

Evaluates speaker boundary quality:
- Naturalness of speaker turn boundaries
- Accuracy of speaker count detection
- Flow of conversation

### Reliability

- Each comparison runs **3 evaluations** (configurable)
- Requires **>60% agreement** for reliable result
- Results marked as "inconclusive" if agreement below threshold

---

## Example Output

```
╭─────────────────────────────────────────────────────────────────────╮
│                    MODEL BENCHMARK RESULTS                           │
╰─────────────────────────────────────────────────────────────────────╯

                     TRANSCRIPTION MODELS
╭────────────────────────┬──────────┬───────────┬─────────┬─────────╮
│ Model                  │ Avg WER  │ GenAI Win │ Speed   │ Samples │
├────────────────────────┼──────────┼───────────┼─────────┼─────────┤
│ production (current)   │ 12.3%    │ 3/10      │ 1.0x    │ 10      │
│ whisper-large-v3       │ 11.8%    │ 4/10      │ 1.0x    │ 10      │
│ whisper-large-v3-turbo │ 12.1%    │ 5/10      │ 6.2x ⚡ │ 10      │
│ whisper-distil-large   │ 13.2%    │ 2/10      │ 6.5x ⚡ │ 10      │
╰────────────────────────┴──────────┴───────────┴─────────┴─────────╯

                     📊 RECOMMENDATIONS
╭─────────────────────────────────────────────────────────────────────╮
│ TRANSCRIPTION                                                        │
├─────────────────────────────────────────────────────────────────────┤
│ Recommended: Migrate to whisper-large-v3-turbo                       │
│ Migration Type: SIMPLE (config change only)                          │
│ Speed: 6.2x faster                                                   │
│                                                                      │
│ → Would you like to migrate now? [y/N]:                              │
╰─────────────────────────────────────────────────────────────────────╯
```

---

## Troubleshooting

### "No samples available for benchmarking"

Ensure:
1. Database has existing conversations
2. Database location is correct in `.env`
3. Conversations have named speakers (for diarization ground truth)

### "Failed to load engine"

Ensure:
1. HF_TOKEN is configured for pyannote models
2. CUDA drivers are properly installed
3. Sufficient GPU memory available

### "All evaluations failed"

Ensure:
1. OPENAI_API_KEY is configured
2. Network connectivity to OpenAI API
3. API quota not exceeded

### Resume not working

State files may be corrupted. Run `--clean` and start fresh:

```bash
python backend/scripts/benchmark_models.py --clean
python backend/scripts/benchmark_models.py --run
```

---

## Architecture

### Package Structure

```
backend/benchmarking/
├── __init__.py                 # Package exports
├── model_detector.py           # Check for model updates
├── corpus_manager.py           # Manage benchmark samples
├── state_manager.py            # Save/resume state
├── transcription_benchmark.py  # WER + benchmark runner
├── diarization_benchmark.py    # Speaker count + benchmark runner
├── genai_evaluator.py          # GPT-4o comparative evaluation
├── results_reporter.py         # Rich console output
├── migrator.py                 # Simple + complex migrations
│
├── engines/
│   ├── base.py                 # Abstract base classes
│   ├── production_*.py         # Production wrappers
│   ├── whisper_*.py            # Sandboxed Whisper engines
│   └── pyannote4_engine.py     # Sandboxed pyannote 4.0
│
└── prompts/
    ├── transcription_compare.txt
    └── diarization_evaluate.txt
```

### Sandboxed Engines

Each candidate engine:
- Loads its **own model** (separate from production)
- **Unloads** after benchmark to free VRAM
- Is easily **removable** (just delete the file)
- Is easily **portable** to production

---

## Related Documentation

- [PYANNOTE_4_MIGRATION_NOTES.md](./PYANNOTE_4_MIGRATION_NOTES.md) - Detailed pyannote 4.0 migration guide
- [CLAUDE.md](../CLAUDE.md) - Project overview and development guide
- [Phase 14 Plan](/home/ionut/.claude/plans/glowing-singing-tulip.md) - Full implementation plan

---

**Last Updated:** 2025-11-30 (Phase 14 Week 4)
