# OpenAI Models Supported - Cost Tracking Reference

**Last Updated**: 2025-11-16
**Purpose**: Complete reference of all OpenAI models supported for cost calculation in the metrics service

---

## Overview

The transcription system supports automatic cost tracking for **all OpenAI API models** (27+ models total) across multiple generations and use cases. Costs are calculated automatically based on token usage and 2025 pricing rates.

---

## Supported Model Families

### 1. GPT-5 Family (Latest Flagship - 2025)

**Models**: `gpt-5`, `gpt-5-mini`, `gpt-5-nano`

| Model | Input Cost | Output Cost | Context Window | Use Case |
|-------|------------|-------------|----------------|----------|
| `gpt-5` | $1.25/1M | $10.00/1M | 256K tokens | Flagship multimodal (text, image, audio, video) |
| `gpt-5-mini` | $0.25/1M | $2.00/1M | 256K tokens | Cost-effective variant |
| `gpt-5-nano` | $0.05/1M | $0.40/1M | 256K tokens | Ultra-low-cost variant |

**Example Cost** (10K input, 500 output):
- gpt-5: $0.0125 + $0.005 = **$0.0175**
- gpt-5-mini: $0.0025 + $0.001 = **$0.0035**
- gpt-5-nano: $0.0005 + $0.0002 = **$0.0007**

---

### 2. GPT-4.1 Family (Million-Token Context)

**Models**: `gpt-4.1`, `gpt-4.1-mini`, `gpt-4.1-nano`

| Model | Input Cost | Output Cost | Context Window | Use Case |
|-------|------------|-------------|----------------|----------|
| `gpt-4.1` | $2.00/1M | $8.00/1M | 1M tokens | Million-token context window |
| `gpt-4.1-mini` | $0.50/1M | $2.00/1M | 1M tokens | Cost-effective variant (estimated) |
| `gpt-4.1-nano` | $0.10/1M | $0.40/1M | 1M tokens | Ultra-low-cost variant |

**Example Cost** (10K input, 500 output):
- gpt-4.1: $0.02 + $0.004 = **$0.024**
- gpt-4.1-mini: $0.005 + $0.001 = **$0.006**
- gpt-4.1-nano: $0.001 + $0.0002 = **$0.0012**

**Special Feature**: 75% discount for cached inputs (not currently tracked)

---

### 3. GPT-4o Family (Omni Models - Multimodal)

**Models**: `gpt-4o`, `gpt-4o-mini`

| Model | Input Cost | Output Cost | Input (Cached) | Use Case |
|-------|------------|-------------|----------------|----------|
| `gpt-4o` | $5.00/1M | $20.00/1M | $2.50/1M | Vision-enabled, faster than GPT-4 |
| `gpt-4o-mini` | $0.60/1M | $2.40/1M | $0.30/1M | Cost-effective omni model |

**Example Cost** (10K input, 500 output):
- gpt-4o: $0.05 + $0.01 = **$0.06**
- gpt-4o-mini: $0.006 + $0.0012 = **$0.0072**

**Note**: Currently using your `.env` configuration: `SUMMARY_MODEL=o1`

---

### 4. GPT-4 Family (Classic)

**Models**: `gpt-4`, `gpt-4-turbo`, `gpt-4-turbo-preview`, `gpt-4-32k`

| Model | Input Cost | Output Cost | Context Window | Use Case |
|-------|------------|-------------|----------------|----------|
| `gpt-4` | $30.00/1M | $60.00/1M | 8K tokens | Original GPT-4 |
| `gpt-4-turbo` | $10.00/1M | $30.00/1M | 128K tokens | Faster, cheaper GPT-4 variant |
| `gpt-4-turbo-preview` | $10.00/1M | $30.00/1M | 128K tokens | Preview version |
| `gpt-4-32k` | $60.00/1M | $120.00/1M | 32K tokens | Extended context (legacy) |

**Example Cost** (10K input, 500 output):
- gpt-4: $0.30 + $0.03 = **$0.33** (most expensive)
- gpt-4-turbo: $0.10 + $0.015 = **$0.115**
- gpt-4-32k: $0.60 + $0.06 = **$0.66** (very expensive)

---

### 5. GPT-3.5 Family (Legacy - Cost-Effective)

**Models**: `gpt-3.5-turbo`, `gpt-3.5-turbo-16k`

| Model | Input Cost | Output Cost | Context Window | Use Case |
|-------|------------|-------------|----------------|----------|
| `gpt-3.5-turbo` | $0.50/1M | $1.50/1M | 16K tokens | Cost-effective for simple tasks |
| `gpt-3.5-turbo-16k` | $3.00/1M | $4.00/1M | 16K tokens | Extended context variant |

**Example Cost** (10K input, 500 output):
- gpt-3.5-turbo: $0.005 + $0.00075 = **$0.00575**
- gpt-3.5-turbo-16k: $0.03 + $0.002 = **$0.032**

**Note**: Default fallback for unknown models

---

### 6. o-Series (Reasoning Models)

**Models**: `o1`, `o1-preview`, `o1-mini`, `o3`, `o3-mini`, `o4-mini`

| Model | Input Cost | Output Cost | Use Case |
|-------|------------|-------------|----------|
| `o1` | $15.00/1M | $60.00/1M | Advanced reasoning (current default) |
| `o1-preview` | $15.00/1M | $60.00/1M | Preview reasoning model |
| `o1-mini` | $3.00/1M | $12.00/1M | Cost-effective reasoning |
| `o3` | $15.00/1M | $60.00/1M | Reasoning (superseded by GPT-5) |
| `o3-mini` | $3.00/1M | $12.00/1M | Cost-effective reasoning |
| `o4-mini` | $2.00/1M | $8.00/1M | Efficient reasoning variant |

**Example Cost** (10K input, 500 output):
- o1/o1-preview/o3: $0.15 + $0.03 = **$0.18** ← **YOUR CURRENT MODEL**
- o1-mini/o3-mini: $0.03 + $0.006 = **$0.036**
- o4-mini: $0.02 + $0.004 = **$0.024**

**Special Feature**: Extended "thinking" time for complex reasoning tasks

---

### 7. Embedding Models (Vector Embeddings)

**Models**: `text-embedding-3-small`, `text-embedding-3-large`, `text-embedding-ada-002`

| Model | Cost | Dimensions | Use Case |
|-------|------|------------|----------|
| `text-embedding-3-small` | $0.02/1M | 1536 | Fast, efficient embeddings |
| `text-embedding-3-large` | $0.13/1M | 3072 | High-quality embeddings |
| `text-embedding-ada-002` | $0.10/1M | 1536 | Legacy embedding model |

**Note**: Embedding costs are based on total tokens (no input/output distinction)

**Example Cost** (10K tokens):
- text-embedding-3-small: $0.0002 (cheapest)
- text-embedding-ada-002: $0.001
- text-embedding-3-large: $0.0013

**Currently Using**: sentence-transformers/all-MiniLM-L6-v2 (local, free)

---

## Model Family Inference

The system automatically infers pricing for **future models** based on naming patterns:

### Automatic Model Detection

```python
# Example: New models automatically get correct pricing

"o5" → Uses o1 pricing ($15/$60 per 1M)
"o5-mini" → Uses o1-mini pricing ($3/$12 per 1M)
"gpt-5-custom" → Uses gpt-5 pricing ($1.25/$10 per 1M)
"gpt-4.2" → Uses gpt-4 pricing ($30/$60 per 1M)
"future-model-xyz" → Falls back to gpt-3.5-turbo (conservative)
```

### Inference Rules

1. **Exact Match**: Tries exact model name first
2. **Family Match**: Matches model family (gpt-5*, gpt-4.1*, o*, etc.)
3. **Variant Detection**: Detects mini/nano/turbo/32k variants
4. **Conservative Fallback**: Unknown models use gpt-3.5-turbo pricing

---

## Cost Comparison (Real-World Example)

**Scenario**: Summarizing a 10,000-word conversation (≈13,000 input tokens, 500 output tokens)

| Model | Input Cost | Output Cost | **Total** | Relative Cost |
|-------|------------|-------------|-----------|---------------|
| gpt-5-nano | $0.00065 | $0.0002 | **$0.00085** | 0.4% (cheapest) |
| gpt-4.1-nano | $0.0013 | $0.0002 | **$0.0015** | 0.8% |
| gpt-3.5-turbo | $0.0065 | $0.00075 | **$0.00725** | 4% |
| gpt-4o-mini | $0.0078 | $0.0012 | **$0.0090** | 5% |
| o1-mini | $0.039 | $0.006 | **$0.045** | 24% |
| gpt-4o | $0.065 | $0.01 | **$0.075** | 40% |
| gpt-4-turbo | $0.13 | $0.015 | **$0.145** | 77% |
| **o1 (current)** | **$0.195** | **$0.03** | **$0.225** | **120%** ← YOUR COST |
| gpt-4 | $0.39 | $0.03 | **$0.42** | 223% |
| gpt-4-32k | $0.78 | $0.06 | **$0.84** | 446% (most expensive) |

**Your Current Configuration**: Using `o1` at **$0.225 per summary** (mid-high cost, excellent reasoning)

---

## Configuration Options

### Current Setup

```bash
# From backend/.env
SUMMARY_MODEL=o1  # $15 input / $60 output per 1M tokens
```

### Cost Optimization Options

```bash
# Lower-cost alternatives for summaries:

# Option 1: Balanced cost/quality (recommended)
SUMMARY_MODEL=gpt-4.1  # $2 input / $8 output per 1M → $0.024/summary (89% savings)

# Option 2: Ultra-low-cost
SUMMARY_MODEL=gpt-5-nano  # $0.05 input / $0.40 output per 1M → $0.00085/summary (99.6% savings)

# Option 3: Best quality (more expensive)
SUMMARY_MODEL=gpt-5  # $1.25 input / $10 output per 1M → $0.0175/summary (92% savings)

# Option 4: Mini reasoning model
SUMMARY_MODEL=o1-mini  # $3 input / $12 output per 1M → $0.045/summary (80% savings)
```

---

## API Parameter Override (Phase 8 - Step 2.5)

**Coming Soon**: Per-request model selection

```python
# POST /conversations/123/summarize
{
  "model": "gpt-4.1",  # Override default from .env
  "max_tokens": 500     # Override token limit
}

# Response includes actual model used and cost
{
  "summary": "...",
  "model_used": "gpt-4.1",
  "cost_usd": 0.024,
  "tokens_used": {
    "input": 13000,
    "output": 500
  }
}
```

---

## Cost Tracking

All API usage is automatically tracked in the database:

```sql
SELECT
    service,
    endpoint,
    COUNT(*) as requests,
    SUM(tokens_used) as total_tokens,
    SUM(cost_usd) as total_cost
FROM api_usage
WHERE service = 'openai'
GROUP BY endpoint
ORDER BY total_cost DESC;
```

**Example Output**:
```
| endpoint           | requests | total_tokens | total_cost |
|--------------------|----------|--------------|------------|
| chat/o1            |     127  |    1,890,000 |   $28.35   |
| chat/gpt-3.5-turbo |      45  |      320,000 |    $0.48   |
```

---

## References

- **OpenAI Official Pricing**: https://openai.com/api/pricing/
- **Model Documentation**: https://platform.openai.com/docs/models
- **Metrics Service**: `backend/services/metrics_service.py`
- **Cost Calculation**: Line 264 in metrics_service.py

---

**Total Models Supported**: 27 models across 7 families
**Dynamic Pricing**: Automatic inference for future models
**Cost Tracking**: Real-time usage monitoring with USD calculation
