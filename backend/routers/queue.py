"""
Queue management router.

Provides endpoints for:
- WebSocket connection for real-time queue updates
- Queue management (list, cancel, pause, resume, retry)
"""
import uuid
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.orm import Session
from typing import List

from backend import schemas
from backend.dependencies import get_db
from backend.models import TranscriptionQueue
from backend.websocket_manager import websocket_manager
from backend.services.queue_service import QueueService
from backend.queue_worker import transcription_worker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/queue", tags=["queue"])

# Queue state constants
PROCESSING_STATES = ['downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating']
TERMINAL_STATES = ['completed', 'failed', 'cancelled']
DELETABLE_STATES = ['pending', 'failed', 'cancelled']


@router.websocket("/ws")
async def websocket_queue_endpoint(websocket: WebSocket, db: Session = Depends(get_db)):
    """
    WebSocket endpoint for real-time queue updates.

    Clients connect to this endpoint to receive:
    - Initial queue state on connection
    - Real-time updates as queue items progress
    - Status changes (pending → processing → completed/failed)
    """
    client_id = str(uuid.uuid4())
    await websocket_manager.connect(websocket, client_id)

    try:
        # Send initial queue state
        queue_items = db.query(TranscriptionQueue).filter(
            TranscriptionQueue.status.in_(['pending', 'downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating', 'failed'])
        ).order_by(TranscriptionQueue.created_at).all()

        # Convert to dict for JSON serialization
        queue_data = [
            {
                "id": item.id,
                "conversation_id": item.conversation_id,
                "upload_method": item.upload_method,
                "original_filename": item.original_filename,
                "status": item.status,
                "current_stage": item.current_stage,
                "progress_percent": item.progress_percent,
                "error_message": item.error_message,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in queue_items
        ]

        await websocket_manager.send_initial_state(websocket, queue_data)

        # Keep connection alive and listen for messages
        while True:
            # Wait for any message from client (for keep-alive)
            data = await websocket.receive_text()
            logger.debug(f"Received from {client_id}: {data}")

            # Echo back or ignore (keep-alive mechanism)
            if data == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info(f"Client {client_id} disconnected normally")
        websocket_manager.disconnect(client_id)
    except Exception as e:
        logger.error(f"WebSocket error for {client_id}: {e}")
        websocket_manager.disconnect(client_id)


@router.get("/", response_model=List[schemas.QueueItemResponse])
def get_queue(db: Session = Depends(get_db)):
    """
    Get all queue items (excluding completed ones that have been auto-removed).

    Returns:
        List of queue items with their current status
    """
    queue_items = db.query(TranscriptionQueue).filter(
        TranscriptionQueue.status != 'completed'
    ).order_by(TranscriptionQueue.created_at).all()

    return queue_items


@router.get("/status")
def get_queue_status(db: Session = Depends(get_db)):
    """
    Get summary of queue status.

    Returns:
        Dictionary with counts by status and current processing item
    """
    from sqlalchemy import func

    # Count by status
    status_counts = db.query(
        TranscriptionQueue.status,
        func.count(TranscriptionQueue.id)
    ).group_by(TranscriptionQueue.status).all()

    # Get currently processing item
    processing_item = db.query(TranscriptionQueue).filter(
        TranscriptionQueue.status.in_(['downloading', 'transcribing', 'aligning', 'diarizing', 'title_generating'])
    ).first()

    return {
        "status_counts": {status: count for status, count in status_counts},
        "current_item": {
            "id": processing_item.id,
            "filename": processing_item.original_filename,
            "status": processing_item.status,
            "progress": processing_item.progress_percent
        } if processing_item else None,
        "active_connections": websocket_manager.get_connection_count()
    }


@router.post("/{queue_id}/cancel")
async def cancel_queue_item(queue_id: int, db: Session = Depends(get_db)):
    """
    Cancel a queue item.

    If the item is currently processing, it will be marked for cancellation
    and stopped at the next stage boundary.

    Args:
        queue_id: ID of the queue item to cancel

    Returns:
        Success message
    """
    queue_item = db.query(TranscriptionQueue).filter(TranscriptionQueue.id == queue_id).first()

    if not queue_item:
        return {"success": False, "message": "Queue item not found"}

    if queue_item.status in TERMINAL_STATES:
        return {"success": False, "message": f"Cannot cancel item with status: {queue_item.status}"}

    # Mark as cancelled AND for deletion
    queue_item.status = 'cancelled'
    queue_item.current_stage = 'Cancelled by user'
    queue_item.marked_for_deletion = True
    db.commit()

    # Broadcast update
    await websocket_manager.broadcast_queue_update({
        "id": queue_item.id,
        "status": "cancelled",
        "current_stage": "Cancelled by user",
        "progress_percent": queue_item.progress_percent,
        "error_message": None,
        "conversation_id": queue_item.conversation_id
    })

    logger.info(f"Queue item {queue_id} cancelled and marked for deletion")
    return {"success": True, "message": "Queue item cancelled"}


@router.delete("/{queue_id}")
async def remove_queue_item(queue_id: int, db: Session = Depends(get_db)):
    """
    Remove a queue item immediately.

    Can only remove items with status 'pending', 'failed', or 'cancelled'.
    Active processing items must be cancelled first.

    Args:
        queue_id: ID of the queue item to remove

    Returns:
        Success message
    """
    queue_item = db.query(TranscriptionQueue).filter(TranscriptionQueue.id == queue_id).first()

    if not queue_item:
        return {"success": False, "message": "Queue item not found"}

    # Enhanced status check
    if queue_item.status in PROCESSING_STATES:
        return {"success": False, "message": "Cannot delete item currently being processed. Cancel it first."}

    if queue_item.status not in DELETABLE_STATES:
        return {"success": False, "message": f"Cannot remove item with status: {queue_item.status}"}

    # Delete from database
    db.delete(queue_item)
    db.commit()

    # Broadcast removal
    await websocket_manager.broadcast_queue_update({
        "id": queue_item.id,
        "status": "removed",
        "current_stage": None,
        "progress_percent": 0,
        "error_message": None,
        "conversation_id": None
    })

    logger.info(f"Queue item {queue_id} removed")
    return {"success": True, "message": "Queue item removed"}


@router.post("/pause")
def pause_queue():
    """
    Pause queue processing.

    Currently processing item will complete, then queue will pause.

    Returns:
        Success message
    """
    transcription_worker.pause()
    logger.info("Queue paused by user")
    return {"success": True, "message": "Queue paused", "is_paused": True}


@router.post("/resume")
def resume_queue():
    """
    Resume queue processing.

    Returns:
        Success message
    """
    transcription_worker.resume()
    logger.info("Queue resumed by user")
    return {"success": True, "message": "Queue resumed", "is_paused": False}


@router.post("/{queue_id}/retry")
async def retry_queue_item(queue_id: int, db: Session = Depends(get_db)):
    """
    Retry a failed queue item.

    Resets the item to 'pending' status so it will be processed again.

    Args:
        queue_id: ID of the queue item to retry

    Returns:
        Success message
    """
    service = QueueService(db)
    success = service.retry_failed_item(queue_id)

    if not success:
        queue_item = service.get_queue_item(queue_id)
        if not queue_item:
            return {"success": False, "message": "Queue item not found"}
        return {"success": False, "message": f"Cannot retry item with status: {queue_item.status}"}

    # Broadcast update
    queue_item = service.get_queue_item(queue_id)
    await websocket_manager.broadcast_queue_update({
        "id": queue_item.id,
        "status": "pending",
        "current_stage": None,
        "progress_percent": 0,
        "error_message": None,
        "conversation_id": None
    })

    logger.info(f"Queue item {queue_id} queued for retry")
    return {"success": True, "message": "Queue item queued for retry"}
