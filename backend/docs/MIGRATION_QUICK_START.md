# HybridRAG Migration - Quick Start (CORRECTED)

**Database**: `/home/ionut/16-transcripter/transcriber-main.db`
**Current State**: 29 conversations, 13,636 segments, **0 embeddings**
**Status**: 🚨 **MIGRATION REQUIRED**

---

## Actual Database State (Verified 2025-11-16)

```
✅ Database: /home/ionut/16-transcripter/transcriber-main.db
✅ Size: 1.50 MB
✅ Conversations: 29
✅ Segments: 13,636
✅ Speakers: 99
✅ Tags: 3

❌ Conversation Embeddings: 0 (NEED MIGRATION!)
❌ Segment Embeddings: 0 (NEED MIGRATION!)
```

**Sample Conversations** (from running UI):
- "Resignation, Micro-Retirement, and a Manager's Philosophy"
- "Pure Storage Roadmap: SaaS, AI, and Workflow Automation"
- "Onboarding: Configuring Docker, Helm, and JFrog for Development"
- "Building Data Observability and Quality in Calibra"
- ... and 25 more

---

## Migration Required!

Your 29 existing conversations are **NOT** searchable via semantic search yet.

**Estimated time**: ~11.4 minutes of CPU embedding generation

---

## How to Migrate (Simple Method)

### Step 1: Enable HybridRAG Mode

```bash
# In backend/.env, ensure:
HYBRIDRAG_ENABLED=true

# Or export environment variable:
export HYBRIDRAG_ENABLED=true
```

### Step 2: Start Server

```bash
# Make sure server is running
./be_start

# Or with --new flag:
./start --new
```

### Step 3: Trigger Migration

```bash
# Run batch embedding endpoint
curl -X POST http://localhost:8000/conversations/batch-embed

# Watch the logs for progress
# You should see output like:
# INFO:backend.services.conversation_service:Generated embeddings for conversation 1
# INFO:backend.services.conversation_service:Generated embeddings for conversation 2
# ...
```

### Step 4: Verify Migration

```bash
# Check migration status
python backend/scripts/verify_database.py

# Should show:
# ✅ Conversation embeddings: 29
# ✅ Segment embeddings: 13,636
```

### Step 5: Test Semantic Search

```bash
# Search for a topic from your conversations
curl "http://localhost:8000/search?q=Pure%20Storage&limit=5"

# Example query based on your actual conversations:
curl "http://localhost:8000/search?q=data%20quality&type=conversations"
curl "http://localhost:8000/search?q=onboarding&type=conversations"
curl "http://localhost:8000/search?q=interview&type=conversations"
```

---

## Expected Migration Output

```
Processing conversation 1/29: Resignation, Micro-Retirement...
  ✓ Generated conversation embedding
  ✓ Generated 487 segment embeddings

Processing conversation 2/29: Pure Storage Roadmap...
  ✓ Generated conversation embedding
  ✓ Generated 523 segment embeddings

...

Migration complete!
  - Processed: 29/29 conversations
  - Failed: 0
  - Total segments embedded: 13,636
```

---

## What Gets Migrated

### For Each Conversation

1. **Conversation-level embedding**
   - Full transcript text concatenated
   - PII sanitized (emails, phones, credit cards, SSNs)
   - Embedded using all-MiniLM-L6-v2 (384 dimensions)

2. **Segment-level embeddings**
   - Each transcript segment embedded individually
   - PII sanitized per segment
   - Enables fine-grained semantic search

### Database Changes

```sql
-- BEFORE Migration
SELECT COUNT(*) FROM conversation_embeddings;
-- Result: 0

SELECT COUNT(*) FROM segment_embeddings;
-- Result: 0

-- AFTER Migration
SELECT COUNT(*) FROM conversation_embeddings;
-- Result: 29

SELECT COUNT(*) FROM segment_embeddings;
-- Result: 13,636
```

---

## Troubleshooting

### Problem: "Search endpoint not available"

**Cause**: HybridRAG mode not enabled

**Solution**:
```bash
# Check .env file
cat backend/.env | grep HYBRIDRAG_ENABLED

# Should show:
# HYBRIDRAG_ENABLED=true

# If not, add it and restart server
```

### Problem: "Migration taking too long"

**Expected**: ~11 minutes for your data (29 conversations, 13,636 segments)

**Normal behavior**:
- Embedding generation is CPU-intensive
- ~50ms per text segment
- Progress logged in server output

### Problem: "Some conversations not searchable"

**Solution**: Check individual conversation embedding status

```bash
# Re-embed specific conversation
curl -X POST http://localhost:8000/conversations/1/embed

# Verify
python backend/scripts/verify_database.py
```

---

## Performance Benchmarks

Based on your actual data:

| Metric | Value |
|--------|-------|
| Conversations | 29 |
| Segments | 13,636 |
| Average segments/conversation | ~470 |
| Estimated embedding time | ~11.4 min |
| Embedding model | all-MiniLM-L6-v2 |
| Embedding dimensions | 384 |

---

## After Migration

### Search Examples (Using Your Actual Topics)

```bash
# Find conversations about data quality
curl "http://localhost:8000/search?q=data%20quality%20observability"

# Find discussions about hiring
curl "http://localhost:8000/search?q=interview%20hiring%20candidate"

# Find technical discussions
curl "http://localhost:8000/search?q=kubernetes%20docker%20deployment"

# Find career-related conversations
curl "http://localhost:8000/search?q=manager%20director%20promotion"
```

### Response Format

```json
{
  "results": [
    {
      "conversation_id": 25,
      "similarity": 0.87,
      "title": "Building Data Observability and Quality in Calibra",
      "original_filename": "calibra_discussion.mp3",
      "created_at": "2025-11-10T19:22:38"
    }
  ],
  "query": "data quality observability",
  "search_type": "conversations",
  "limit": 10,
  "threshold": 0.0
}
```

---

## Migration is Idempotent

**Safe to run multiple times!**

- Already-embedded conversations are skipped
- Only new conversations get embedded
- No duplicate embeddings created
- Can safely retry if interrupted

---

## Files Created

### Utilities
- `scripts/verify_database.py` - Always finds correct database, reports state

### Documentation
- `docs/MIGRATION_PLAN.md` - Comprehensive technical specification (500+ lines)
- `docs/MIGRATION_QUICK_START.md` - This file (quick start)
- `docs/RETROSPECTIVE_DATABASE_LOCATION_ERROR.md` - Lessons learned

### Database Model
- `models.py` - `EmbeddingMigrationStatus` (for future enhanced migration)

---

## Next Steps

1. **Enable HybridRAG mode** - Update `.env` or export variable
2. **Run migration** - `curl -X POST http://localhost:8000/conversations/batch-embed`
3. **Verify** - `python backend/scripts/verify_database.py`
4. **Test search** - Try searching for topics from your conversations
5. **Enjoy semantic search!** - All 29 conversations now searchable

---

## Important Notes

### Database Location
**Correct path**: `/home/ionut/16-transcripter/transcriber-main.db` (project root)
**NOT**: `backend/transcriber-main.db` ❌

Always verify with:
```bash
cat backend/.env | grep DATABASE_URL
# Shows: sqlite:////home/ionut/16-transcripter/transcriber-main.db
```

### Migration is NOT Optional
You have real conversations that need embeddings. This is not a future consideration—it needs to happen now for HybridRAG to work.

---

**Ready to migrate!** Follow the 5 steps above to enable semantic search on your 29 existing conversations.
