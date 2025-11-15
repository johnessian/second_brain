# AI/ML Pipeline

**Last Updated:** 2025-10-30

---

## Table of Contents

- [Overview](#overview)
- [Pipeline Stages](#pipeline-stages)
- [WhisperX Integration](#whisperx-integration)
- [OpenAI Integration](#openai-integration)
- [Processing Flow Diagram](#processing-flow-diagram)
- [Performance Considerations](#performance-considerations)
- [Troubleshooting](#troubleshooting)

---

## Overview

The AI/ML pipeline transforms audio/video files into structured, searchable transcripts with speaker attribution and intelligent summaries. The pipeline leverages two main AI technologies:

1. **WhisperX** - Local ML inference for transcription and speaker diarization
2. **OpenAI API** - Cloud service for title generation and summarization

### Key Features

- **Speech Recognition** - State-of-the-art accuracy with Whisper
- **Speaker Diarization** - Automatic "who said what" attribution
- **Multi-Language** - Support for English, Romanian, Czech
- **AI Summarization** - Intelligent conversation summaries
- **Title Generation** - Automatic descriptive titles

### Processing Time

- **Small files** (< 5 min): 30 seconds - 2 minutes
- **Medium files** (5-30 min): 2 - 10 minutes
- **Large files** (30+ min): 10+ minutes

*Times vary based on GPU/CPU performance*

---

## Pipeline Stages

### Complete Flow

```
┌──────────────────────────────────────────────────────────────┐
│                     Stage 1: Upload                          │
│                                                               │
│  User uploads file → Save to backend/uploads/                │
│  Sources: Local file, URL, YouTube                           │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│                  Stage 2: Database Record                    │
│                                                               │
│  Create Conversation record with:                            │
│  • title: "Untitled Conversation"                            │
│  • file_path: /path/to/audio.mp3                             │
│  • original_filename: audio.mp3                               │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│              Stage 3: Speech Recognition (WhisperX)          │
│                                                               │
│  Input: Audio file                                            │
│  Process: Whisper model transcribes audio                    │
│  Output: Segments with text + timestamps                     │
│                                                               │
│  Example Output:                                              │
│  [                                                            │
│    {"text": "Hello everyone", "start": 0.0, "end": 1.5},    │
│    {"text": "Welcome to the meeting", "start": 1.5, "end": 3.2}│
│  ]                                                            │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│          Stage 4: Speaker Diarization (Pyannote)             │
│                                                               │
│  Input: Audio file + Segments                                 │
│  Process: Pyannote assigns speaker labels                     │
│  Output: Segments with speaker attribution                    │
│                                                               │
│  Example Output:                                              │
│  [                                                            │
│    {"text": "Hello everyone", "speaker": "SPEAKER_00"},      │
│    {"text": "Welcome", "speaker": "SPEAKER_01"}              │
│  ]                                                            │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│                Stage 5: Database Storage                      │
│                                                               │
│  1. Create Speaker records (SPEAKER_00, SPEAKER_01, ...)     │
│  2. Create TranscriptSegment records for each segment        │
│  3. Link segments to speakers via speaker_id                 │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│            Stage 6: Title Generation (OpenAI)                │
│                                                               │
│  Input: Full transcript text                                  │
│  Process: GPT generates descriptive title                     │
│  Output: Updated Conversation.title                           │
│                                                               │
│  Example: "Team Meeting - Q4 Planning Discussion"            │
└─────────────────────────┬────────────────────────────────────┘
                          │
                          ▼
┌──────────────────────────────────────────────────────────────┐
│          Stage 7: Summarization (OpenAI, On-Demand)          │
│                                                               │
│  Trigger: User clicks "Generate Summary"                      │
│  Input: Full transcript text                                  │
│  Process: GPT generates intelligent summary                   │
│  Output: Updated Conversation.summary                         │
└──────────────────────────────────────────────────────────────┘
```

---

## WhisperX Integration

### What is WhisperX?

**WhisperX** is an enhanced version of OpenAI's Whisper that adds:
- ✅ **Word-level timestamps** (more precise than vanilla Whisper)
- ✅ **Speaker diarization** (who said what)
- ✅ **Better alignment** (improved accuracy)

**Repository:** https://github.com/m-bain/whisperx

### Model Architecture

WhisperX combines two models:

1. **Whisper** - Speech-to-text transcription
   - Model size: `large-v2` or `large-v3` (configurable)
   - Language: Auto-detect or forced ('en', 'ro', 'cs')
   - Parameters: ~1.5B parameters
   - GPU memory: ~3-6 GB VRAM

2. **Pyannote** - Speaker diarization
   - Model: `pyannote/speaker-diarization`
   - Requires: Hugging Face token (HF_TOKEN)
   - Purpose: Identify speakers and label segments

### Integration Code

**File:** `backend/transcription.py`

**Key Functions:**

```python
def load_models():
    """Load WhisperX models at startup"""
    global _whisper_model, _diarization_pipeline

    try:
        # Load Whisper model
        _whisper_model = whisperx.load_model(
            "large-v2",
            device="cuda" if torch.cuda.is_available() else "cpu",
            compute_type="float16" if torch.cuda.is_available() else "int8"
        )

        # Load diarization pipeline
        _diarization_pipeline = whisperx.DiarizationPipeline(
            use_auth_token=os.getenv("HF_TOKEN")
        )

        return True
    except Exception as e:
        logger.error(f"Failed to load models: {e}")
        return False

def transcribe_audio(audio_path: str, language: Optional[str] = None):
    """Transcribe audio file with speaker diarization"""

    # 1. Load audio
    audio = whisperx.load_audio(audio_path)

    # 2. Transcribe with Whisper
    result = _whisper_model.transcribe(
        audio,
        language=language  # or None for auto-detect
    )

    # 3. Align for word-level timestamps
    model_a, metadata = whisperx.load_align_model(
        language_code=result["language"],
        device="cuda" if torch.cuda.is_available() else "cpu"
    )
    result = whisperx.align(
        result["segments"],
        model_a,
        metadata,
        audio,
        device="cuda" if torch.cuda.is_available() else "cpu"
    )

    # 4. Diarize speakers
    diarize_segments = _diarization_pipeline(audio)
    result = whisperx.assign_word_speakers(diarize_segments, result)

    # 5. Return segments with speaker labels
    return {
        "language": result["language"],
        "segments": result["segments"]  # Each has: text, start, end, speaker
    }
```

### Model Loading

**When:** At application startup (`@app.on_event("startup")`)

**Why:** Models take 10-30 seconds to load, so preload to avoid delays on first transcription

**Fallback:** If loading fails at startup, models are loaded on-demand during first transcription

### Language Support

| Language | Code | Auto-Detect | Quality |
|----------|------|-------------|---------|
| English | `en` | Yes | Excellent |
| Romanian | `ro` | Yes | Very Good |
| Czech | `cs` | Yes | Good |
| Other | Various | Yes | Varies |

**Auto-Detection:**
- Set `language=None` to enable
- WhisperX detects language automatically
- Works well for single-language audio
- May struggle with code-switching

**Forced Language:**
- Set `language='en'` to force English
- Improves accuracy for known language
- Prevents misdetection

### Output Format

```python
{
    "language": "en",
    "segments": [
        {
            "text": "Hello everyone, welcome to the meeting.",
            "start": 0.0,
            "end": 3.2,
            "speaker": "SPEAKER_00",
            "words": [
                {"word": "Hello", "start": 0.0, "end": 0.5},
                {"word": "everyone", "start": 0.6, "end": 1.2},
                # ...
            ]
        },
        {
            "text": "Thanks for joining us today.",
            "start": 3.5,
            "end": 5.8,
            "speaker": "SPEAKER_01"
        }
    ]
}
```

### Performance Optimization

**GPU Acceleration (Recommended):**
```bash
# CUDA/cuDNN required
LD_LIBRARY_PATH=/path/to/cudnn/lib:$LD_LIBRARY_PATH
```

**Performance Comparison:**
- **GPU (CUDA):** 10-50x faster than CPU
- **CPU-only:** Slow but functional (good for development)

**Memory Requirements:**
- **GPU:** 4-6 GB VRAM (RTX 3060 or better recommended)
- **CPU:** 8-16 GB RAM

---

## OpenAI Integration

### What is OpenAI API?

**OpenAI API** provides access to GPT models for natural language processing tasks.

**Models Used:**
- **gpt-3.5-turbo** (default) - Fast and cost-effective
- **gpt-4** (optional) - Higher quality, more expensive

### Integration Code

**File:** `backend/summarization.py`

**Key Functions:**

```python
import openai
from .prompts import TITLE_GENERATION_PROMPT, SUMMARIZATION_PROMPT

openai.api_key = os.getenv("OPENAI_API_KEY")

def generate_title(transcript_text: str) -> str:
    """Generate conversation title from transcript"""

    response = openai.ChatCompletion.create(
        model=os.getenv("SUMMARY_MODEL", "gpt-3.5-turbo"),
        messages=[
            {"role": "system", "content": TITLE_GENERATION_PROMPT},
            {"role": "user", "content": f"Transcript:\n{transcript_text}"}
        ],
        max_tokens=50,
        temperature=0.7
    )

    return response.choices[0].message.content.strip()

def generate_summary(transcript_text: str) -> str:
    """Generate conversation summary"""

    max_tokens = int(os.getenv("MAX_SUMMARY_TOKENS", "500"))

    response = openai.ChatCompletion.create(
        model=os.getenv("SUMMARY_MODEL", "gpt-3.5-turbo"),
        messages=[
            {"role": "system", "content": SUMMARIZATION_PROMPT},
            {"role": "user", "content": f"Transcript:\n{transcript_text}"}
        ],
        max_tokens=max_tokens,
        temperature=0.5
    )

    return response.choices[0].message.content.strip()
```

### Prompts

**File:** `backend/prompts.py`

```python
TITLE_GENERATION_PROMPT = """
You are a helpful assistant that generates concise, descriptive titles
for conversation transcripts. The title should be 3-10 words and capture
the main topic or purpose of the conversation.

Examples:
- "Team Meeting - Q4 Planning"
- "Customer Support Call - Billing Issue"
- "Interview - Software Engineering Position"
"""

SUMMARIZATION_PROMPT = """
You are a helpful assistant that creates concise summaries of conversation
transcripts. Your summary should:
- Capture the main points and decisions
- Be 2-4 paragraphs
- Use bullet points for key takeaways
- Be objective and factual
"""
```

### When Summarization Happens

**Title Generation:**
- ✅ **Automatic** after transcription completes
- ⏱️ Takes 2-5 seconds
- 💰 Cost: ~$0.001 per title

**Summary Generation:**
- ❌ **On-demand** (user must click "Generate Summary")
- ⏱️ Takes 5-15 seconds
- 💰 Cost: ~$0.01-0.05 per summary (depends on length)

**Why On-Demand?**
- Saves OpenAI API costs
- Not all conversations need summaries
- User can regenerate if not satisfied

### Cost Estimation

**Pricing (GPT-3.5-turbo):**
- Input: $0.0005 / 1K tokens
- Output: $0.0015 / 1K tokens

**Typical Usage:**
- **Title**: ~500 input + 20 output tokens = $0.00028
- **Summary**: ~3000 input + 300 output tokens = $0.0020

**Monthly Estimate (100 conversations/month):**
- Titles: $0.03
- Summaries: $0.20
- **Total: ~$0.25/month**

---

## Processing Flow Diagram

### High-Level Flow

```
┌──────────┐
│  Upload  │
│  Audio   │
└─────┬────┘
      │
      ▼
┌──────────────────┐
│  Save to Disk    │◀─── backend/uploads/
│  Create DB Record│
└─────┬────────────┘
      │
      ▼
┌──────────────────────────┐
│    WhisperX Pipeline     │
│ ┌──────────────────────┐ │
│ │ 1. Load Audio        │ │
│ │ 2. Transcribe        │ │◀─── Whisper Model
│ │ 3. Align Timestamps  │ │
│ │ 4. Diarize Speakers  │ │◀─── Pyannote Model
│ └──────────────────────┘ │
└─────┬────────────────────┘
      │
      ▼
┌──────────────────┐
│  Process Segments│
│ ┌──────────────┐ │
│ │Create Speakers│ │──▶ DB: speakers table
│ │Create Segments│ │──▶ DB: transcript_segments
│ └──────────────┘ │
└─────┬────────────┘
      │
      ▼
┌──────────────────┐
│ OpenAI: Generate │
│     Title        │◀─── GPT-3.5-turbo
└─────┬────────────┘
      │
      ▼
┌──────────────────┐
│ Update DB Record │
│ (Set title)      │
└─────┬────────────┘
      │
      ▼
┌──────────────────┐
│ Return to User   │
└──────────────────┘

Later (on-demand):
      │
      ▼
┌──────────────────┐
│ OpenAI: Generate │
│    Summary       │◀─── GPT-3.5-turbo
└─────┬────────────┘
      │
      ▼
┌──────────────────┐
│ Update DB Record │
│ (Set summary)    │
└──────────────────┘
```

---

## Performance Considerations

### Bottlenecks

1. **Transcription** - Most time-consuming step (minutes)
2. **Diarization** - Adds 20-50% to transcription time
3. **Model Loading** - 10-30 seconds at startup
4. **API Calls** - Network latency (2-5 seconds per call)

### Optimization Strategies

**1. GPU Acceleration**
- Use CUDA-enabled GPU
- 10-50x faster than CPU
- Required for production use

**2. Model Caching**
- Keep models loaded in memory
- Already implemented via startup event
- Avoids reload time on each request

**3. Async Processing (Future)**
- Current: Synchronous (blocks until complete)
- Future: Background job queue (Celery + Redis)
- Benefit: User doesn't wait for transcription

**4. Batch Processing (Future)**
- Process multiple files concurrently
- Use process pool for CPU-bound tasks

### Resource Requirements

**Minimum:**
- CPU: 4 cores
- RAM: 16 GB
- Disk: 50 GB
- GPU: None (CPU fallback)

**Recommended:**
- CPU: 8+ cores
- RAM: 32 GB
- Disk: 200 GB
- GPU: 6+ GB VRAM (RTX 3060 or better)

**Optimal:**
- CPU: 16+ cores
- RAM: 64 GB
- Disk: 500 GB SSD
- GPU: 12+ GB VRAM (RTX 3080 or better)

---

## Troubleshooting

### Common Issues

#### 1. Models Fail to Load

**Symptoms:**
- "Failed to load models" in logs
- First transcription attempts fail

**Causes:**
- Missing HF_TOKEN environment variable
- Insufficient GPU memory
- CUDA/cuDNN not configured

**Solutions:**
```bash
# Check HF_TOKEN is set
echo $HF_TOKEN

# Check GPU availability
python -c "import torch; print(torch.cuda.is_available())"

# Set LD_LIBRARY_PATH for CUDA
export LD_LIBRARY_PATH=/path/to/cudnn/lib:$LD_LIBRARY_PATH
```

#### 2. Transcription is Very Slow

**Symptoms:**
- Takes 10+ minutes for 5-minute audio

**Causes:**
- Running on CPU instead of GPU
- Large model size
- Insufficient resources

**Solutions:**
- Verify GPU is being used
- Use smaller Whisper model (`medium` instead of `large-v2`)
- Add more RAM/VRAM

#### 3. Speaker Diarization Fails

**Symptoms:**
- All segments labeled "UNKNOWN" or single speaker

**Causes:**
- Missing or invalid HF_TOKEN
- Poor audio quality
- Single speaker audio

**Solutions:**
```bash
# Get HF token from https://huggingface.co/settings/tokens
# Add to .env:
HF_TOKEN=hf_xxxxxxxxxxxxxxxxxxxxx
```

#### 4. OpenAI API Errors

**Symptoms:**
- Title/summary generation fails
- "Authentication failed" errors

**Causes:**
- Missing or invalid OPENAI_API_KEY
- Rate limiting
- Insufficient credits

**Solutions:**
```bash
# Check API key
echo $OPENAI_API_KEY

# Test API connection
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY"
```

#### 5. Out of Memory Errors

**Symptoms:**
- Process crashes during transcription
- "CUDA out of memory" errors

**Causes:**
- GPU VRAM exhausted
- Large audio files
- Multiple concurrent transcriptions

**Solutions:**
- Use smaller model
- Process smaller chunks
- Reduce batch size
- Use CPU fallback

---

## Configuration Options

### Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `HF_TOKEN` | Required | Hugging Face token for Pyannote |
| `OPENAI_API_KEY` | Required | OpenAI API authentication |
| `SUMMARY_MODEL` | `gpt-3.5-turbo` | OpenAI model for summarization |
| `MAX_SUMMARY_TOKENS` | `500` | Maximum length of summaries |

### Model Selection

**WhisperX Model Sizes:**
- `tiny` - Fastest, lowest accuracy
- `base` - Fast, basic accuracy
- `small` - Balanced
- `medium` - Good accuracy, reasonable speed
- `large-v2` - Best accuracy (current default)
- `large-v3` - Latest, slight improvements

**Trade-offs:**
- Larger models = better accuracy + slower processing + more memory

### Compute Type

**GPU (CUDA):**
- `float16` - Fastest, requires modern GPU
- `int8` - Slower, works on older GPUs

**CPU:**
- `int8` - Only option for CPU
- ~10-50x slower than GPU

---

## Related Documentation

- [System Architecture](overview.md) - High-level system design
- [Data Models](data-models.md) - Database schema
- [API Reference](../api/README.md) - API endpoints
- [Troubleshooting Guide](../guides/troubleshooting.md) - Detailed troubleshooting

---

**Last Updated:** 2025-10-30
