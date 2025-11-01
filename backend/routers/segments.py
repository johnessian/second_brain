"""
Segment routes for managing transcript segments.

Handles segment reassignment to different speakers and deletion.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import logging

from backend import schemas
from backend.dependencies import get_db
from backend.services.segment_service import SegmentService
from backend.services.conversation_service import ConversationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["segments"])


@router.post("/{conversation_id}/segments/{segment_id}/reassign", response_model=schemas.Conversation)
def reassign_segment(
    conversation_id: int,
    segment_id: int,
    reassign_data: schemas.SegmentReassign,
    db: Session = Depends(get_db)
):
    """
    Reassign a transcript segment to a different speaker.

    Args:
        conversation_id: The ID of the conversation
        segment_id: The ID of the segment to reassign
        reassign_data: Data containing the new speaker ID
    """
    segment_service = SegmentService(db)
    conversation_service = ConversationService(db)

    segment = segment_service.reassign_segment(conversation_id, segment_id, reassign_data.speaker_id)
    if not segment:
        raise HTTPException(status_code=404, detail="Segment or speaker not found")

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation


@router.delete("/{conversation_id}/segments/{segment_id}", response_model=schemas.Conversation)
def delete_segment(
    conversation_id: int,
    segment_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a transcript segment from a conversation.

    Args:
        conversation_id: The ID of the conversation
        segment_id: The ID of the segment to delete
    """
    segment_service = SegmentService(db)
    conversation_service = ConversationService(db)

    if not segment_service.delete_segment(conversation_id, segment_id):
        raise HTTPException(status_code=404, detail="Segment not found")

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation
