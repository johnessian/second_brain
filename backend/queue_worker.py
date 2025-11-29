"""
Background worker for processing transcription queue.

Processes queue items serially (one at a time) through all transcription stages,
broadcasting real-time updates via WebSocket.
"""
import asyncio
import logging
from typing import Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import ObjectDeletedError
from sqlalchemy.exc import InvalidRequestError

from backend.database import SessionLocal
from backend.models import TranscriptionQueue, Conversation
from backend.websocket_manager import websocket_manager
from backend import transcription
from backend.services.conversation_service import ConversationService
from backend.services.file_service import FileService
from backend.config import settings

logger = logging.getLogger(__name__)


class QueueItemDeletedError(Exception):
    """Raised when queue item is deleted during processing."""
    def __init__(self, item_id):
        self.item_id = item_id
        super().__init__(f"Queue item {item_id} was deleted")


class TranscriptionWorker:
    """
    Background worker that processes the transcription queue serially.

    Handles:
    - Queue processing (one item at a time)
    - Stage-by-stage transcription
    - Real-time status updates via WebSocket
    - Pause/resume functionality
    - Cancellation support
    - Error handling and retries
    """

    def __init__(self):
        """Initialize the transcription worker."""
        self.is_running = False
        self.is_paused = False
        self.current_task_id: Optional[int] = None
        self._worker_task: Optional[asyncio.Task] = None
        logger.info("TranscriptionWorker initialized")

    async def start(self):
        """
        Start the worker loop with crash recovery.

        This coroutine runs indefinitely, processing queue items as they arrive.
        If the worker crashes, it will automatically restart after a brief pause.
        """
        if self.is_running:
            logger.warning("Worker is already running")
            return

        self.is_running = True
        logger.info("TranscriptionWorker started")

        # Reset orphaned items on startup
        await self._reset_orphaned_items()

        # Outer loop for crash recovery
        while self.is_running:
            try:
                # Inner loop for normal processing
                while self.is_running:
                    # Check if paused
                    if self.is_paused:
                        await asyncio.sleep(settings.WORKER_PAUSE_CHECK_INTERVAL)
                        continue

                    # Get next pending queue item
                    db = SessionLocal()
                    try:
                        next_item = db.query(TranscriptionQueue).filter(
                            TranscriptionQueue.status == 'pending'
                        ).order_by(TranscriptionQueue.created_at).first()

                        if next_item:
                            self.current_task_id = next_item.id
                            logger.info(f"Processing queue item {next_item.id}: {next_item.original_filename}")
                            await self._process_item(next_item.id)
                            self.current_task_id = None
                        else:
                            # No items in queue, wait before checking again
                            await asyncio.sleep(settings.QUEUE_POLL_INTERVAL)

                    finally:
                        db.close()

            except Exception as e:
                logger.error(f"Worker loop crashed: {e}", exc_info=True)
                self.current_task_id = None
                # Brief pause before restarting (configurable)
                await asyncio.sleep(settings.WORKER_CRASH_RECOVERY_DELAY)
                logger.info("Restarting worker loop after crash...")
                # Loop continues, worker stays running

        logger.info("Worker stopped")

    async def _reset_orphaned_items(self):
        """Reset items stuck in processing states from previous worker crash."""
        db = SessionLocal()
        try:
            orphaned = db.query(TranscriptionQueue).filter(
                TranscriptionQueue.status.in_([
                    'downloading', 'transcribing', 'aligning',
                    'diarizing', 'title_generating'
                ])
            ).all()

            if orphaned:
                for item in orphaned:
                    logger.warning(f"Resetting orphaned queue item {item.id} from status '{item.status}'")
                    item.status = 'pending'
                    item.current_stage = None
                    item.progress_percent = 0
                    item.started_at = None
                    item.error_message = None

                db.commit()
                logger.info(f"Reset {len(orphaned)} orphaned items to pending")

        except Exception as e:
            logger.error(f"Error resetting orphaned items: {e}")
            db.rollback()
        finally:
            db.close()

    async def stop(self):
        """Stop the worker gracefully."""
        logger.info("Stopping TranscriptionWorker...")
        self.is_running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        logger.info("TranscriptionWorker stopped")

    def pause(self):
        """Pause queue processing (current item completes first)."""
        self.is_paused = True
        logger.info("TranscriptionWorker paused")

    def resume(self):
        """Resume queue processing."""
        self.is_paused = False
        logger.info("TranscriptionWorker resumed")

    async def _process_item(self, queue_item_id: int):
        """
        Process a single queue item through all stages.

        Args:
            queue_item_id: ID of the TranscriptionQueue item to process
        """
        db = SessionLocal()
        try:
            item = db.query(TranscriptionQueue).filter(
                TranscriptionQueue.id == queue_item_id
            ).first()

            if not item:
                logger.error(f"Queue item {queue_item_id} not found")
                return

            # Check if cancelled/marked for deletion before starting
            if item.status == 'cancelled' or item.marked_for_deletion:
                logger.info(f"Queue item {queue_item_id} was cancelled before processing")
                db.delete(item)
                db.commit()
                await websocket_manager.broadcast_queue_update({
                    "id": item.id,
                    "status": "removed",
                    "current_stage": None,
                    "progress_percent": 0,
                    "error_message": None,
                    "conversation_id": None
                })
                return

            # Mark as started
            item.started_at = datetime.now(timezone.utc)
            db.commit()

            # Stage 1: Download file (if URL or YouTube)
            if item.upload_method in ['url', 'youtube']:
                if await self._check_cancelled(item, db):
                    return
                await self._download_file(item, db)

            # Stage 2: Create conversation and process transcription
            if await self._check_cancelled(item, db):
                return
            conversation = await self._process_transcription(item, db)

            # Stage 3: Generate title
            if await self._check_cancelled(item, db):
                return
            await self._generate_title(item, conversation, db)

            # Mark as completed
            item.status = 'completed'
            item.current_stage = 'Completed'
            item.progress_percent = 100
            item.completed_at = datetime.now(timezone.utc)
            item.conversation_id = conversation.id
            db.commit()

            # Broadcast completion
            await websocket_manager.broadcast_queue_update({
                "id": item.id,
                "status": "completed",
                "current_stage": "Completed",
                "progress_percent": 100,
                "error_message": None,
                "conversation_id": conversation.id
            })

            logger.info(f"Queue item {queue_item_id} completed successfully")

            # Auto-remove completed item after configurable delay
            await asyncio.sleep(settings.QUEUE_ITEM_AUTO_REMOVE_DELAY)

            # Check if still exists before deleting
            db.refresh(item)
            db.delete(item)
            db.commit()

            # Broadcast removal
            await websocket_manager.broadcast_queue_update({
                "id": item.id,
                "status": "removed",
                "current_stage": None,
                "progress_percent": 0,
                "error_message": None,
                "conversation_id": conversation.id
            })

        except QueueItemDeletedError:
            logger.info(f"Queue item {queue_item_id} was cancelled during processing")
            # This is expected, don't mark as failed
            return

        except ObjectDeletedError:
            logger.warning(f"Queue item {queue_item_id} was deleted externally")
            db.rollback()
            return

        except Exception as e:
            logger.error(f"Error processing queue item {queue_item_id}: {e}", exc_info=True)

            # Create new session for error handling (old one might be broken)
            db.close()
            db = SessionLocal()

            try:
                item = db.query(TranscriptionQueue).filter(
                    TranscriptionQueue.id == queue_item_id
                ).first()

                if item:
                    item.status = 'failed'
                    item.current_stage = 'Failed'
                    item.error_message = str(e)
                    item.completed_at = datetime.now(timezone.utc)
                    db.commit()

                    await websocket_manager.broadcast_queue_update({
                        "id": item.id,
                        "status": "failed",
                        "current_stage": "Failed",
                        "progress_percent": item.progress_percent,
                        "error_message": str(e),
                        "conversation_id": item.conversation_id
                    })
                else:
                    logger.info(f"Queue item {queue_item_id} no longer exists, skipping failure update")

            except Exception as inner_e:
                logger.error(f"Failed to mark item as failed: {inner_e}")
                db.rollback()

        finally:
            db.close()

    async def _check_cancelled(self, item: TranscriptionQueue, db: Session) -> bool:
        """
        Check if item has been cancelled and handle deletion.

        Args:
            item: Queue item to check
            db: Database session

        Returns:
            True if cancelled, False otherwise
        """
        try:
            db.refresh(item)

            if item.status == 'cancelled' or item.marked_for_deletion:
                logger.info(f"Queue item {item.id} cancelled during processing, auto-deleting")

                # Auto-delete cancelled items
                db.delete(item)
                db.commit()

                # Broadcast removal
                await websocket_manager.broadcast_queue_update({
                    "id": item.id,
                    "status": "removed",
                    "current_stage": None,
                    "progress_percent": 0,
                    "error_message": None,
                    "conversation_id": item.conversation_id
                })

                return True

        except ObjectDeletedError:
            logger.info(f"Queue item {item.id} was already deleted")
            db.rollback()
            return True

        return False

    async def _update_status(self, item: TranscriptionQueue, status: str, stage: str,
                           progress: int, db: Session, error: Optional[str] = None):
        """
        Update queue item status and broadcast via WebSocket.

        Args:
            item: Queue item to update
            status: New status value
            stage: Human-readable stage description
            progress: Progress percentage (0-100)
            db: Database session
            error: Optional error message
        """
        try:
            # Check if item still exists
            db.refresh(item)

            # Check if cancelled
            if item.status == 'cancelled' or item.marked_for_deletion:
                logger.info(f"Queue item {item.id} was cancelled, stopping updates")
                raise QueueItemDeletedError(item.id)

            item.status = status
            item.current_stage = stage
            item.progress_percent = progress
            if error:
                item.error_message = error
            db.commit()

            # Broadcast update with all fields to prevent partial updates
            await websocket_manager.broadcast_queue_update({
                "id": item.id,
                "status": status,
                "current_stage": stage,
                "progress_percent": progress,
                "error_message": error,
                "conversation_id": item.conversation_id,
                "original_filename": item.original_filename,
                "upload_method": item.upload_method,
                "created_at": item.created_at.isoformat() if item.created_at else None
            })

            logger.debug(f"Queue item {item.id}: {status} - {stage} ({progress}%)")

        except ObjectDeletedError:
            logger.info(f"Queue item {item.id} was deleted, stopping updates")
            db.rollback()
            raise QueueItemDeletedError(item.id)

        except QueueItemDeletedError:
            raise  # Re-raise

        except Exception as e:
            logger.error(f"Error updating status for item {item.id}: {e}")
            db.rollback()
            raise

    async def _download_file(self, item: TranscriptionQueue, db: Session):
        """
        Download file from URL or YouTube.

        Args:
            item: Queue item with source_url
            db: Database session
        """
        await self._update_status(item, 'downloading', 'Downloading file...', 10, db)

        # Import download utilities
        from backend.utils.download import download_audio_from_url, download_audio_from_youtube

        try:
            if item.upload_method == 'url':
                file_path = await download_audio_from_url(item.source_url)
            else:  # youtube
                file_path = await download_audio_from_youtube(item.source_url)

            item.file_path = file_path
            db.commit()

            await self._update_status(item, 'downloading', 'Download complete', 30, db)

        except Exception as e:
            logger.error(f"Download failed for queue item {item.id}: {e}")
            raise

    async def _process_transcription(self, item: TranscriptionQueue, db: Session) -> Conversation:
        """
        Process transcription: transcribe audio, save segments and speakers.

        Args:
            item: Queue item with file_path
            db: Database session

        Returns:
            Created Conversation object
        """
        # Stage: Transcribing
        await self._update_status(item, 'transcribing', 'Transcribing audio...', 40, db)

        service = ConversationService(db)

        # Create conversation
        conversation = service.create_conversation(
            title=f"Processing: {item.original_filename}",
            original_filename=item.original_filename,
            file_path=item.file_path
        )

        # Stage: Diarizing (included in process_transcription)
        await self._update_status(item, 'diarizing', 'Speaker diarization...', 60, db)

        # Process transcription in thread pool (blocking call)
        loop = asyncio.get_event_loop()
        success = await loop.run_in_executor(
            None,
            service.process_transcription,
            conversation,
            item.language
        )

        if not success:
            raise Exception("Failed to process transcription")

        # Stage: Saving complete
        await self._update_status(item, 'diarizing', 'Saving complete', 80, db)

        return conversation

    async def _generate_title(self, item: TranscriptionQueue, conversation: Conversation, db: Session):
        """
        Generate AI title for conversation.

        Args:
            item: Queue item
            conversation: Conversation object
            db: Database session
        """
        await self._update_status(item, 'title_generating', 'Generating title...', 90, db)

        service = ConversationService(db)

        try:
            # Generate title in thread pool (OpenAI API call)
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                service.generate_title,
                conversation
            )
        except Exception as e:
            logger.warning(f"Title generation failed for queue item {item.id}: {e}")
            # Don't fail the whole job if title generation fails


# Global worker instance
transcription_worker = TranscriptionWorker()
