"""
Speaker routes for managing speakers in conversations.

Handles speaker renaming, deletion, and merging operations.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import logging

from backend import schemas
from backend.dependencies import get_db
from backend.services.speaker_service import SpeakerService
from backend.services.conversation_service import ConversationService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["speakers"])


@router.put("/{conversation_id}/speakers", response_model=schemas.Conversation)
def rename_speaker(
    conversation_id: int,
    speaker_rename: schemas.SpeakerRenameRequest,
    db: Session = Depends(get_db)
):
    """Rename a speaker's friendly name in a conversation."""
    speaker_service = SpeakerService(db)
    conversation_service = ConversationService(db)

    speaker = speaker_service.rename_speaker(
        conversation_id,
        speaker_rename.original_name,
        speaker_rename.friendly_name
    )

    if not speaker:
        raise HTTPException(
            status_code=404,
            detail=f"Speaker '{speaker_rename.original_name}' not found in conversation {conversation_id}"
        )

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation


@router.delete("/{conversation_id}/speakers/{speaker_id}", response_model=schemas.Conversation)
def delete_speaker(
    conversation_id: int,
    speaker_id: int,
    db: Session = Depends(get_db)
):
    """Delete a speaker and their segments from a conversation."""
    speaker_service = SpeakerService(db)
    conversation_service = ConversationService(db)

    if not speaker_service.delete_speaker(conversation_id, speaker_id):
        raise HTTPException(status_code=404, detail=f"Speaker {speaker_id} not found in conversation {conversation_id}")

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation


@router.post("/{conversation_id}/speakers/{source_speaker_id}/merge", response_model=schemas.Conversation)
def merge_speakers(
    conversation_id: int,
    source_speaker_id: int,
    target_speaker_data: schemas.SpeakerMergeRequest,
    db: Session = Depends(get_db)
):
    """Merge one speaker into another, reassigning all segments."""
    speaker_service = SpeakerService(db)
    conversation_service = ConversationService(db)

    if not speaker_service.merge_speakers(conversation_id, source_speaker_id, target_speaker_data.target_speaker_id):
        raise HTTPException(status_code=404, detail="One or both speakers not found")

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation
