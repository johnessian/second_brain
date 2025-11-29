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
    """
    Rename a speaker's friendly name in a conversation.

    Updates the `friendly_name` for a speaker identified by their `original_name`.
    The original_name (e.g., "SPEAKER_00") is assigned by the diarization system
    and cannot be changed. The friendly_name is user-editable.

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation

    **Request Body:**
    ```json
    {
        "original_name": "SPEAKER_00",
        "friendly_name": "John Smith"
    }
    ```

    **curl Example:**
    ```bash
    curl -X PUT http://localhost:8000/conversations/1/speakers \\
         -H "Content-Type: application/json" \\
         -d '{"original_name": "SPEAKER_00", "friendly_name": "John Smith"}'
    ```

    Status Codes:
        200: Speaker renamed successfully (returns full conversation)
        404: Speaker not found in conversation
    """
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
    """
    Delete a speaker and all their transcript segments.

    **Warning:** This permanently removes:
    - The speaker record
    - All transcript segments attributed to this speaker

    Use merge instead if you want to preserve the segments.

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation
    - `speaker_id`: The ID of the speaker to delete

    **curl Example:**
    ```bash
    curl -X DELETE http://localhost:8000/conversations/1/speakers/5
    ```

    Status Codes:
        200: Speaker deleted (returns updated conversation)
        404: Speaker not found in conversation
    """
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
    """
    Merge one speaker into another, reassigning all segments.

    Moves all transcript segments from the source speaker to the target speaker,
    then deletes the source speaker. Use this when the diarization incorrectly
    identified one person as two speakers.

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation
    - `source_speaker_id`: The speaker to merge (will be deleted)

    **Request Body:**
    ```json
    {
        "target_speaker_id": 3
    }
    ```

    **curl Example:**
    ```bash
    curl -X POST http://localhost:8000/conversations/1/speakers/5/merge \\
         -H "Content-Type: application/json" \\
         -d '{"target_speaker_id": 3}'
    ```

    Status Codes:
        200: Speakers merged (returns updated conversation)
        404: One or both speakers not found
    """
    speaker_service = SpeakerService(db)
    conversation_service = ConversationService(db)

    if not speaker_service.merge_speakers(conversation_id, source_speaker_id, target_speaker_data.target_speaker_id):
        raise HTTPException(status_code=404, detail="One or both speakers not found")

    conversation = conversation_service.get_by_id(conversation_id)
    return conversation
