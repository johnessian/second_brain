# HybridRAG Migration Plan - Existing Conversations to Vector Embeddings

**Version**: 1.0
**Created**: 2025-11-16
**Status**: Ready for implementation

---

## Executive Summary

This document outlines the strategy for migrating existing conversations (created before HybridRAG was enabled) to the new vector embedding infrastructure. The migration ensures all historical conversations become searchable via semantic search.

**Key Characteristics**:
- ✅ **Idempotent**: Safe to run multiple times
- ✅ **Resumable**: Can continue after interruption
- ✅ **Non-destructive**: Doesn't modify existing data
- ✅ **Progress tracking**: Real-time status updates
- ✅ **Error handling**: Continues on individual failures

---

## Problem Statement

### Current State (Legacy Mode)

```
conversations table:
├── id, title, original_filename, file_path
├── created_at, summary
└── relationships: speakers, transcript_segments, tags

✗ No embeddings
✗ No semantic search
✗ Search limited to text matching
```

### Desired State (HybridRAG Mode)

```
conversations table (unchanged)
├── id, title, original_filename, file_path
├── created_at, summary
└── relationships: speakers, transcript_segments, tags

✓ conversation_embeddings table (NEW)
  ├── conversation_id, embedding (384-dim vector)
  └── embedding_model, created_at

✓ segment_embeddings table (NEW)
  ├── segment_id, embedding (384-dim vector)
  └── embedding_model, created_at

✓ Semantic search enabled
✓ All conversations searchable
```

---

## Migration Requirements

### Functional Requirements

1. **FR1**: Generate conversation-level embeddings for all existing conversations
2. **FR2**: Generate segment-level embeddings for all transcript segments
3. **FR3**: PII sanitization applied to all embeddings
4. **FR4**: Progress tracking with percentage complete
5. **FR5**: Error recovery and retry logic
6. **FR6**: Migration status persisted across restarts

### Non-Functional Requirements

1. **NFR1**: Migration completes in reasonable time (target: < 1 hour per 1000 conversations)
2. **NFR2**: System remains operational during migration (no downtime)
3. **NFR3**: Can be interrupted and resumed without data corruption
4. **NFR4**: Detailed logging for troubleshooting
5. **NFR5**: Rollback capability if needed

---

## Migration Strategies

### Strategy 1: Batch Endpoint Migration (RECOMMENDED)

**Description**: Use existing `/conversations/batch-embed` endpoint with progress tracking.

**Advantages**:
- ✅ Reuses existing, tested code
- ✅ Respects rate limiting
- ✅ No new code required (endpoint exists)
- ✅ Can be triggered via API or CLI

**Disadvantages**:
- ⚠️ Subject to rate limiting (20 req/60s per client)
- ⚠️ No built-in progress tracking (yet)

**Implementation**:
```bash
# Simple approach
curl -X POST http://localhost:8000/conversations/batch-embed

# With progress tracking (after enhancement)
python migrate_embeddings.py --progress
```

### Strategy 2: Database Migration Script (ALTERNATIVE)

**Description**: Standalone script that directly accesses database and embedding service.

**Advantages**:
- ✅ Not subject to rate limiting
- ✅ Direct database access (faster)
- ✅ Can run offline
- ✅ Custom progress tracking

**Disadvantages**:
- ⚠️ Bypasses API layer (no validation)
- ⚠️ Direct database coupling
- ⚠️ More code to maintain

**Implementation**:
```python
# scripts/migrate_embeddings.py
from backend.database import SessionLocal
from backend.models import Conversation, ConversationEmbedding
from backend.services import embedding_service
```

### Strategy 3: Lazy Migration (FALLBACK)

**Description**: Generate embeddings on-demand when conversation is first accessed in HybridRAG mode.

**Advantages**:
- ✅ Zero migration time upfront
- ✅ Spreads load over time
- ✅ No interruption

**Disadvantages**:
- ⚠️ Inconsistent search results (some conversations not yet embedded)
- ⚠️ Slower first access
- ⚠️ Complex tracking logic

---

## Recommended Approach: Enhanced Batch Migration

### Phase 1: Enhance Batch Endpoint

Add progress tracking and status persistence to existing endpoint.

**Enhancements**:
1. Migration status tracking in database
2. Progress percentage calculation
3. Estimated time remaining
4. Detailed error reporting
5. Resume from checkpoint

### Phase 2: Create Migration CLI Command

```bash
# Run migration
python -m backend.cli.migrate_embeddings

# Options
--batch-size 50          # Process 50 conversations at a time
--checkpoint-interval 10  # Save progress every 10 conversations
--skip-errors            # Continue on individual failures
--dry-run                # Preview what would be migrated
--reset                  # Start fresh (clear existing embeddings)
```

### Phase 3: Add Admin UI Trigger

Simple button in admin interface to trigger migration with progress bar.

---

## Implementation Plan

### Step 1: Database Schema Addition

Add migration tracking table:

```sql
CREATE TABLE embedding_migration_status (
    id INTEGER PRIMARY KEY,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    total_conversations INTEGER,
    processed_conversations INTEGER,
    failed_conversations INTEGER,
    last_conversation_id INTEGER,
    status VARCHAR(20), -- 'pending', 'in_progress', 'completed', 'failed'
    error_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**Alembic Migration**:
```python
# migrations/versions/xxx_add_migration_status.py
def upgrade():
    op.create_table(
        'embedding_migration_status',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('started_at', sa.DateTime()),
        sa.Column('completed_at', sa.DateTime()),
        sa.Column('total_conversations', sa.Integer()),
        sa.Column('processed_conversations', sa.Integer(), default=0),
        sa.Column('failed_conversations', sa.Integer(), default=0),
        sa.Column('last_conversation_id', sa.Integer()),
        sa.Column('status', sa.String(20)),
        sa.Column('error_message', sa.Text()),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now())
    )

def downgrade():
    op.drop_table('embedding_migration_status')
```

### Step 2: Enhanced Batch Endpoint

```python
# routers/conversations.py
@router.post("/batch-embed-with-progress", status_code=200)
async def batch_embed_with_progress(
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Batch embedding with progress tracking.

    Starts background task and returns immediately with migration ID.
    Progress can be tracked via GET /migrations/{migration_id}/status
    """
    # Check if migration already in progress
    active_migration = db.query(MigrationStatus).filter(
        MigrationStatus.status == 'in_progress'
    ).first()

    if active_migration:
        return {
            "message": "Migration already in progress",
            "migration_id": active_migration.id,
            "progress": active_migration.processed_conversations / active_migration.total_conversations
        }

    # Create new migration record
    total = db.query(Conversation).count()
    migration = MigrationStatus(
        total_conversations=total,
        status='pending'
    )
    db.add(migration)
    db.commit()
    db.refresh(migration)

    # Start background task
    background_tasks.add_task(
        run_migration,
        migration_id=migration.id,
        batch_size=50
    )

    return {
        "message": "Migration started",
        "migration_id": migration.id,
        "total_conversations": total
    }

@router.get("/migrations/{migration_id}/status")
def get_migration_status(migration_id: int, db: Session = Depends(get_db)):
    """Get migration progress."""
    migration = db.query(MigrationStatus).filter(
        MigrationStatus.id == migration_id
    ).first()

    if not migration:
        raise HTTPException(404, "Migration not found")

    progress = 0.0
    if migration.total_conversations > 0:
        progress = migration.processed_conversations / migration.total_conversations

    eta_seconds = None
    if migration.started_at and progress > 0:
        elapsed = (datetime.utcnow() - migration.started_at).total_seconds()
        total_estimated = elapsed / progress
        eta_seconds = total_estimated - elapsed

    return {
        "migration_id": migration.id,
        "status": migration.status,
        "total_conversations": migration.total_conversations,
        "processed": migration.processed_conversations,
        "failed": migration.failed_conversations,
        "progress_percent": round(progress * 100, 2),
        "eta_seconds": eta_seconds,
        "started_at": migration.started_at,
        "completed_at": migration.completed_at,
        "error_message": migration.error_message
    }
```

### Step 3: Background Migration Worker

```python
# services/migration_service.py
import logging
from sqlalchemy.orm import Session
from typing import Optional

from backend.models import Conversation, MigrationStatus
from backend.services import embedding_service
from backend.database import SessionLocal

logger = logging.getLogger(__name__)

class MigrationService:
    """Handle embedding migration for existing conversations."""

    def __init__(self, migration_id: int, batch_size: int = 50):
        self.migration_id = migration_id
        self.batch_size = batch_size

    def run(self):
        """Execute migration with checkpointing."""
        db = SessionLocal()
        try:
            migration = db.query(MigrationStatus).filter(
                MigrationStatus.id == self.migration_id
            ).first()

            if not migration:
                logger.error(f"Migration {self.migration_id} not found")
                return

            # Update status
            migration.status = 'in_progress'
            migration.started_at = datetime.utcnow()
            db.commit()

            # Get conversations to process
            query = db.query(Conversation)

            # Resume from checkpoint if exists
            if migration.last_conversation_id:
                query = query.filter(Conversation.id > migration.last_conversation_id)

            conversations = query.order_by(Conversation.id).all()

            for conversation in conversations:
                try:
                    self._process_conversation(db, conversation, migration)
                except Exception as e:
                    logger.error(f"Failed to embed conversation {conversation.id}: {e}")
                    migration.failed_conversations += 1
                    db.commit()

            # Mark complete
            migration.status = 'completed'
            migration.completed_at = datetime.utcnow()
            db.commit()

            logger.info(f"Migration complete: {migration.processed_conversations}/{migration.total_conversations}")

        except Exception as e:
            logger.error(f"Migration failed: {e}", exc_info=True)
            migration.status = 'failed'
            migration.error_message = str(e)
            db.commit()
        finally:
            db.close()

    def _process_conversation(
        self,
        db: Session,
        conversation: Conversation,
        migration: MigrationStatus
    ):
        """Process single conversation."""
        # Skip if already has embedding
        existing = db.query(ConversationEmbedding).filter(
            ConversationEmbedding.conversation_id == conversation.id
        ).first()

        if existing:
            logger.debug(f"Conversation {conversation.id} already has embedding, skipping")
            migration.processed_conversations += 1
            migration.last_conversation_id = conversation.id
            db.commit()
            return

        # Generate conversation embedding
        transcript_text = self._get_transcript_text(conversation)
        if transcript_text.strip():
            conv_embedding = embedding_service.embed_text(transcript_text)
            if conv_embedding:
                embedding_service.save_conversation_embedding(
                    db=db,
                    conversation_id=conversation.id,
                    embedding=conv_embedding,
                    model_name="all-MiniLM-L6-v2"
                )

        # Generate segment embeddings
        for segment in conversation.transcript_segments:
            # Skip if already has embedding
            existing_seg = db.query(SegmentEmbedding).filter(
                SegmentEmbedding.segment_id == segment.id
            ).first()

            if existing_seg:
                continue

            if segment.text and segment.text.strip():
                seg_embedding = embedding_service.embed_text(segment.text)
                if seg_embedding:
                    embedding_service.save_segment_embedding(
                        db=db,
                        segment_id=segment.id,
                        embedding=seg_embedding,
                        model_name="all-MiniLM-L6-v2"
                    )

        # Update progress
        migration.processed_conversations += 1
        migration.last_conversation_id = conversation.id

        # Checkpoint every batch
        if migration.processed_conversations % self.batch_size == 0:
            db.commit()
            logger.info(f"Checkpoint: {migration.processed_conversations}/{migration.total_conversations}")

    def _get_transcript_text(self, conversation: Conversation) -> str:
        """Extract full transcript text."""
        segments = sorted(conversation.transcript_segments, key=lambda s: s.start_time)
        text = " ".join(segment.text for segment in segments if segment.text)
        return text


def run_migration(migration_id: int, batch_size: int = 50):
    """Entry point for background task."""
    service = MigrationService(migration_id, batch_size)
    service.run()
```

### Step 4: CLI Command

```python
# cli/migrate_embeddings.py
import click
import logging
from backend.database import SessionLocal
from backend.models import MigrationStatus
from backend.services.migration_service import run_migration

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@click.command()
@click.option('--batch-size', default=50, help='Conversations per batch')
@click.option('--dry-run', is_flag=True, help='Preview without executing')
@click.option('--reset', is_flag=True, help='Clear existing embeddings and restart')
def migrate_embeddings(batch_size, dry_run, reset):
    """Migrate existing conversations to HybridRAG embeddings."""
    db = SessionLocal()

    try:
        # Count conversations
        from backend.models import Conversation
        total = db.query(Conversation).count()

        if total == 0:
            click.echo("No conversations to migrate.")
            return

        click.echo(f"Found {total} conversations")

        if dry_run:
            click.echo("[DRY RUN] Would create embeddings for all conversations")
            return

        if reset:
            click.confirm("This will DELETE all existing embeddings. Continue?", abort=True)
            # Clear embeddings
            from backend.models import ConversationEmbedding, SegmentEmbedding
            db.query(ConversationEmbedding).delete()
            db.query(SegmentEmbedding).delete()
            db.commit()
            click.echo("Existing embeddings cleared")

        # Create migration record
        migration = MigrationStatus(
            total_conversations=total,
            status='pending'
        )
        db.add(migration)
        db.commit()
        db.refresh(migration)

        click.echo(f"Starting migration (ID: {migration.id})")

        # Run migration
        run_migration(migration.id, batch_size)

        # Get final status
        db.refresh(migration)

        click.echo(f"\nMigration complete!")
        click.echo(f"  Status: {migration.status}")
        click.echo(f"  Processed: {migration.processed_conversations}/{migration.total_conversations}")
        click.echo(f"  Failed: {migration.failed_conversations}")

        if migration.error_message:
            click.echo(f"  Error: {migration.error_message}", err=True)

    finally:
        db.close()

if __name__ == '__main__':
    migrate_embeddings()
```

---

## Execution Workflow

### Scenario A: Fresh Start

```bash
# 1. Enable HybridRAG mode
export HYBRIDRAG_ENABLED=true

# 2. Run migration
python -m backend.cli.migrate_embeddings

# 3. Verify
curl http://localhost:8000/search?q=test
```

### Scenario B: Via API

```bash
# 1. Start migration
curl -X POST http://localhost:8000/conversations/batch-embed-with-progress

# Response: {"migration_id": 1, "total_conversations": 100}

# 2. Check progress
curl http://localhost:8000/migrations/1/status

# Response:
# {
#   "migration_id": 1,
#   "status": "in_progress",
#   "progress_percent": 45.5,
#   "processed": 45,
#   "total_conversations": 100,
#   "eta_seconds": 120
# }
```

### Scenario C: Resumable Migration

```bash
# Migration interrupted at 50%
# Restart continues from checkpoint

python -m backend.cli.migrate_embeddings
# Output: "Resuming from conversation ID 50"
```

---

## Testing Strategy

### Unit Tests

```python
def test_migration_service_skips_existing_embeddings():
    """Migration should be idempotent."""
    # Create conversation with embedding
    # Run migration
    # Verify embedding not duplicated
    pass

def test_migration_service_handles_errors():
    """Individual failures shouldn't stop migration."""
    # Create conversation with invalid data
    # Run migration
    # Verify continues to next conversation
    pass

def test_migration_checkpoint_resumable():
    """Migration should resume from last checkpoint."""
    # Start migration
    # Interrupt midway
    # Resume
    # Verify no duplicates, continues from checkpoint
    pass
```

### Integration Tests

```python
def test_full_migration_workflow():
    """End-to-end migration test."""
    # Create 10 conversations without embeddings
    # Run migration
    # Verify all have embeddings
    # Verify searchable
    pass
```

---

## Rollback Plan

### If Migration Fails

```sql
-- Rollback Step 1: Delete all embeddings
DELETE FROM segment_embeddings;
DELETE FROM conversation_embeddings;

-- Rollback Step 2: Reset migration status
DELETE FROM embedding_migration_status;

-- Rollback Step 3: Verify
SELECT COUNT(*) FROM conversation_embeddings; -- Should be 0
SELECT COUNT(*) FROM segment_embeddings; -- Should be 0
```

### If Embeddings Corrupted

```python
# Re-migrate specific conversation
curl -X POST http://localhost:8000/conversations/123/embed
```

---

## Performance Estimates

### Hardware Assumptions
- CPU: 4 cores
- GPU: None (CPU embedding generation)
- Model: all-MiniLM-L6-v2
- Embedding time: ~50ms per text

### Estimates

| Conversations | Segments | Total Time | Rate |
|--------------|----------|-----------|------|
| 100 | 1,000 | ~2 min | 50/min |
| 1,000 | 10,000 | ~20 min | 50/min |
| 10,000 | 100,000 | ~3.5 hours | 47/min |

**Bottlenecks**:
- Embedding generation (CPU-bound)
- Database commits (I/O)
- PII sanitization (regex)

**Optimizations**:
- Batch database commits
- Parallel embedding generation (if GPU available)
- Pre-compile PII regexes

---

## Monitoring

### Metrics to Track

1. **Progress**: Conversations processed / Total
2. **Rate**: Conversations per minute
3. **Errors**: Failed conversation count
4. **ETA**: Estimated time remaining
5. **Resource usage**: CPU, Memory, Disk I/O

### Logging

```python
logger.info(f"Migration {migration_id} started: {total} conversations")
logger.info(f"Checkpoint: {processed}/{total} ({progress}%)")
logger.error(f"Failed conversation {conv_id}: {error}")
logger.info(f"Migration complete: {processed}/{total}, {failed} failed")
```

---

## FAQ

### Q: Can I use the system during migration?
**A**: Yes! Migration runs in background. New conversations will auto-embed, existing ones will gradually become searchable.

### Q: What if migration is interrupted?
**A**: Safe to restart. Migration resumes from last checkpoint. Already-embedded conversations are skipped.

### Q: How do I know when migration is complete?
**A**: Check `/migrations/{id}/status` endpoint. Status will be "completed" when done.

### Q: Can I run migration multiple times?
**A**: Yes! Migration is idempotent. Already-embedded conversations are skipped.

### Q: What if some conversations fail?
**A**: Migration continues. Failed conversations are logged and counted. You can retry specific conversations later.

### Q: Does this affect legacy mode?
**A**: No! If `HYBRIDRAG_ENABLED=false`, embeddings exist but aren't used. System works normally.

---

## Next Steps

1. **Implement Step 1**: Add migration status table (Alembic migration)
2. **Implement Step 2**: Enhance batch endpoint with progress tracking
3. **Implement Step 3**: Create migration service
4. **Implement Step 4**: Create CLI command
5. **Test**: Run migration on sample data
6. **Document**: Update user documentation
7. **Deploy**: Roll out to production

---

**Status**: Ready for Implementation
**Estimated Development Time**: 2-3 days
**Estimated Migration Time (per 1000 conversations)**: ~20 minutes
