"""
Queue service for managing transcription queue operations.

Handles CRUD operations on TranscriptionQueue model.
"""
import logging
from typing import List, Optional
from sqlalchemy.orm import Session

from backend.models import TranscriptionQueue
from backend import schemas

logger = logging.getLogger(__name__)


class QueueService:
    """Service for managing transcription queue."""

    def __init__(self, db: Session):
        """
        Initialize queue service.

        Args:
            db: Database session
        """
        self.db = db

    def create_queue_item(
        self,
        upload_method: str,
        original_filename: str,
        file_path: Optional[str] = None,
        source_url: Optional[str] = None,
        language: Optional[str] = None
    ) -> TranscriptionQueue:
        """
        Create a new queue item.

        Args:
            upload_method: Type of upload ('file', 'url', 'youtube')
            original_filename: Name of the file
            file_path: Path to saved file (for direct uploads)
            source_url: Source URL (for url/youtube uploads)
            language: Forced language or None for auto-detect

        Returns:
            Created TranscriptionQueue object
        """
        queue_item = TranscriptionQueue(
            upload_method=upload_method,
            original_filename=original_filename,
            file_path=file_path,
            source_url=source_url,
            language=language,
            status='pending',
            progress_percent=0
        )

        self.db.add(queue_item)
        self.db.commit()
        self.db.refresh(queue_item)

        logger.info(f"Created queue item {queue_item.id}: {original_filename}")

        return queue_item

    def get_queue_items(
        self,
        include_completed: bool = False
    ) -> List[TranscriptionQueue]:
        """
        Get all queue items.

        Args:
            include_completed: Include completed items (default: False)

        Returns:
            List of TranscriptionQueue objects
        """
        query = self.db.query(TranscriptionQueue)

        if not include_completed:
            query = query.filter(TranscriptionQueue.status != 'completed')

        return query.order_by(TranscriptionQueue.created_at).all()

    def get_queue_item(self, queue_id: int) -> Optional[TranscriptionQueue]:
        """
        Get a specific queue item by ID.

        Args:
            queue_id: Queue item ID

        Returns:
            TranscriptionQueue object or None if not found
        """
        return self.db.query(TranscriptionQueue).filter(
            TranscriptionQueue.id == queue_id
        ).first()

    def get_pending_count(self) -> int:
        """
        Get count of pending queue items.

        Returns:
            Number of pending items
        """
        return self.db.query(TranscriptionQueue).filter(
            TranscriptionQueue.status == 'pending'
        ).count()

    def get_processing_item(self) -> Optional[TranscriptionQueue]:
        """
        Get the currently processing queue item.

        Returns:
            TranscriptionQueue object or None if nothing processing
        """
        return self.db.query(TranscriptionQueue).filter(
            TranscriptionQueue.status.in_([
                'downloading', 'transcribing', 'aligning',
                'diarizing', 'title_generating'
            ])
        ).first()

    def cancel_item(self, queue_id: int) -> bool:
        """
        Cancel a queue item.

        Args:
            queue_id: Queue item ID

        Returns:
            True if cancelled, False if not found or cannot cancel
        """
        item = self.get_queue_item(queue_id)

        if not item:
            logger.warning(f"Queue item {queue_id} not found")
            return False

        if item.status in ['completed', 'failed', 'cancelled']:
            logger.warning(f"Cannot cancel queue item {queue_id} with status {item.status}")
            return False

        item.status = 'cancelled'
        item.current_stage = 'Cancelled by user'
        self.db.commit()

        logger.info(f"Cancelled queue item {queue_id}")
        return True

    def remove_item(self, queue_id: int) -> bool:
        """
        Remove a queue item (pending, failed, or cancelled only).

        Args:
            queue_id: Queue item ID

        Returns:
            True if removed, False if not found or cannot remove
        """
        item = self.get_queue_item(queue_id)

        if not item:
            logger.warning(f"Queue item {queue_id} not found")
            return False

        if item.status not in ['pending', 'failed', 'cancelled']:
            logger.warning(f"Cannot remove queue item {queue_id} with status {item.status}")
            return False

        self.db.delete(item)
        self.db.commit()

        logger.info(f"Removed queue item {queue_id}")
        return True

    def retry_failed_item(self, queue_id: int) -> bool:
        """
        Retry a failed queue item.

        Args:
            queue_id: Queue item ID

        Returns:
            True if reset to pending, False if not found or not failed
        """
        item = self.get_queue_item(queue_id)

        if not item:
            logger.warning(f"Queue item {queue_id} not found")
            return False

        if item.status != 'failed':
            logger.warning(f"Cannot retry queue item {queue_id} with status {item.status}")
            return False

        # Reset to pending
        item.status = 'pending'
        item.current_stage = None
        item.progress_percent = 0
        item.error_message = None
        item.started_at = None
        item.completed_at = None

        self.db.commit()

        logger.info(f"Reset queue item {queue_id} to pending for retry")
        return True

    def clear_completed(self):
        """Remove all completed queue items."""
        deleted_count = self.db.query(TranscriptionQueue).filter(
            TranscriptionQueue.status == 'completed'
        ).delete()

        self.db.commit()

        logger.info(f"Cleared {deleted_count} completed queue items")
        return deleted_count
