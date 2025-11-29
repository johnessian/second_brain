# ADR-005: In-Memory Queue vs Celery

**Date:** 2025-01-23
**Status:** Accepted
**Deciders:** Development Team

## Context

Transcription is a long-running process (1-30 minutes depending on audio length). The application needs:
- Background processing of transcription jobs
- Progress tracking and status updates
- Queue management (pending, processing, completed, failed)
- Real-time updates to frontend

## Decision

Implement a simple in-memory queue with a dedicated worker thread instead of using Celery or other distributed task queues.

## Rationale

### Why In-Memory Queue

1. **Simplicity**:
   - No Redis/RabbitMQ infrastructure required
   - Single process, single machine deployment
   - Easy to debug and understand

2. **Sufficient for Use Case**:
   - Single user, local deployment
   - One transcription at a time (GPU is the bottleneck anyway)
   - No need for distributed processing

3. **Real-Time Updates**:
   - Direct WebSocket integration
   - No pub/sub infrastructure needed
   - Immediate progress updates

4. **Zero Dependencies**:
   - No Redis installation
   - No message broker configuration
   - Works out of the box

### Implementation Details

```python
# Queue Worker (backend/queue_worker.py)
class QueueWorker:
    def __init__(self):
        self.running = False
        self.current_item = None

    def process_queue(self):
        while self.running:
            item = get_next_pending_item()
            if item:
                self.process_item(item)
            else:
                time.sleep(2)  # Poll interval

# Queue Model (in database)
class TranscriptionQueueItem:
    id: int
    status: str  # pending, processing, completed, failed
    progress_percent: int
    current_stage: str
    error_message: Optional[str]
```

### Trade-offs Accepted

- **No Persistence on Restart**: In-flight jobs lost if app crashes (mitigated by database status tracking)
- **Single Worker**: Only one job at a time (acceptable due to GPU constraint)
- **No Distribution**: Cannot scale across machines (not needed for self-hosted)

## Alternatives Considered

### Celery with Redis
- **Pros**: Production-proven, distributed, persistent, monitoring
- **Cons**: Requires Redis, complex configuration, overkill for single-user
- **Verdict**: Too much infrastructure for local deployment

### Celery with RabbitMQ
- **Pros**: More features than Redis backend
- **Cons**: Even more infrastructure complexity
- **Verdict**: Way overkill

### Dramatiq
- **Pros**: Simpler than Celery, modern API
- **Cons**: Still requires Redis
- **Verdict**: Still too much infrastructure

### Python Threading + Queue
- **Pros**: Built-in, no dependencies, in-memory
- **Cons**: Lost on crash, no persistence
- **Verdict**: Acceptable trade-off

### Huey (Lightweight Task Queue)
- **Pros**: Simpler than Celery, SQLite support
- **Cons**: Additional dependency, learning curve
- **Verdict**: Could consider if needs grow

## Consequences

### Positive
- Zero external dependencies
- Simple deployment
- Easy debugging
- Fast development iteration
- Works offline

### Negative
- In-flight jobs lost on crash (can be re-queued manually)
- Cannot distribute across machines
- No built-in retry mechanisms (implemented manually)

## Recovery Strategy

If the application crashes during transcription:
1. Queue items in "processing" state remain in database
2. On restart, worker can re-process stuck items
3. Or user can manually retry

## WebSocket Integration

The queue worker broadcasts progress updates via WebSocket:

```python
async def update_progress(self, item, progress, stage):
    await websocket_manager.broadcast_queue_update({
        "id": item.id,
        "status": item.status,
        "progress_percent": progress,
        "current_stage": stage
    })
```

## Future Considerations

If multi-user or distributed processing becomes needed:
1. Add Redis support
2. Consider Celery or Dramatiq
3. Implement proper job persistence
4. Add retry mechanisms

For current single-user, local deployment: in-memory queue is the right choice.

## References

- [Python Queue Module](https://docs.python.org/3/library/queue.html)
- [Celery Documentation](https://docs.celeryq.dev/)
- [Why Not Celery](https://steveklabnik.com/writing/just-use-postgres) (general principle)
