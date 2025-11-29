"""
Conversation routes for audio transcription management.

Handles conversation CRUD, audio uploads (file/URL/YouTube),
transcription regeneration, and AI-powered title/summary generation.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import Optional
import logging
import os

from backend import schemas, google_drive, models
from backend.dependencies import get_db
from backend.services.conversation_service import ConversationService
from backend.services.file_service import FileService
from backend.config import settings
from backend.websocket_manager import websocket_manager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])

# Upload directory from settings
UPLOAD_DIRECTORY = settings.UPLOAD_DIRECTORY


@router.get("/", response_model=list[schemas.Conversation])
def get_conversations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """
    Retrieve a paginated list of conversations.

    Returns conversations ordered by creation date (newest first) with
    their associated speakers, segments, and tags.

    **Query Parameters:**
    - `skip`: Number of conversations to skip (default: 0)
    - `limit`: Maximum number of conversations to return (default: 100)

    **Response Example:**
    ```json
    [
        {
            "id": 1,
            "title": "Team Meeting Discussion",
            "summary": "Discussion about Q4 goals...",
            "original_filename": "meeting.mp3",
            "created_at": "2025-01-15T10:30:00",
            "speakers": [...],
            "transcript_segments": [...]
        }
    ]
    ```

    **curl Example:**
    ```bash
    curl "http://localhost:8000/conversations/?skip=0&limit=10"
    ```

    Status Codes:
        200: Success
    """
    service = ConversationService(db)
    return service.get_all(skip=skip, limit=limit)


@router.get("/{conversation_id}", response_model=schemas.Conversation)
def get_conversation_detail(conversation_id: int, db: Session = Depends(get_db)):
    """
    Retrieve full details for a specific conversation.

    Returns the conversation with all associated data including:
    - Speakers with their original and friendly names
    - All transcript segments with timestamps and text
    - Assigned tags

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation to retrieve

    **Response Example:**
    ```json
    {
        "id": 1,
        "title": "Team Meeting Discussion",
        "summary": "Discussion about Q4 goals...",
        "original_filename": "meeting.mp3",
        "file_path": "/uploads/meeting.mp3",
        "created_at": "2025-01-15T10:30:00",
        "speakers": [
            {"id": 1, "original_name": "SPEAKER_00", "friendly_name": "John"}
        ],
        "transcript_segments": [
            {"id": 1, "text": "Hello everyone", "start_time": 0.0, "end_time": 2.5}
        ],
        "tags": [{"id": 1, "name": "meetings"}]
    }
    ```

    **curl Example:**
    ```bash
    curl http://localhost:8000/conversations/1
    ```

    Status Codes:
        200: Success
        404: Conversation not found
    """
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")
    return conversation


@router.post("/upload_audio", response_model=schemas.QueueUploadResponse)
async def upload_audio(
    file: UploadFile = File(...),
    language: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Upload an audio file for transcription (queued).

    The file will be added to the transcription queue and processed in the background.
    Use WebSocket connection to /queue/ws for real-time progress updates.

    Args:
        file: The audio file to transcribe
        language: Optional language code to force transcription in a specific language.
                 If None, language will be auto-detected.
                 Supported codes: 'en' (English), 'ro' (Romanian), 'cs' (Czech)

    Returns:
        QueueUploadResponse with queue_id and position
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Validate language code if provided
    if language and language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    # Initialize services
    file_service = FileService(UPLOAD_DIRECTORY)
    from backend.services.queue_service import QueueService
    queue_service = QueueService(db)

    # Save uploaded file
    try:
        file_path = file_service.save_upload(file.filename, file.file)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not save file: {e}")
    finally:
        file.file.close()

    # Add to queue
    try:
        queue_item = queue_service.create_queue_item(
            upload_method='file',
            original_filename=file.filename,
            file_path=str(file_path.resolve()),
            language=language
        )

        # Broadcast new item to WebSocket clients immediately
        await websocket_manager.broadcast_queue_update({
            "id": queue_item.id,
            "conversation_id": None,
            "upload_method": queue_item.upload_method,
            "original_filename": queue_item.original_filename,
            "status": queue_item.status,
            "current_stage": queue_item.current_stage,
            "progress_percent": queue_item.progress_percent,
            "error_message": None,
            "created_at": queue_item.created_at.isoformat() if queue_item.created_at else None
        })

        # Calculate position in queue
        position = queue_service.get_pending_count()

        logger.info(f"File {file.filename} added to queue at position {position}")

        return schemas.QueueUploadResponse(
            queue_id=queue_item.id,
            position=position,
            message=f"File added to queue at position {position}"
        )

    except Exception as e:
        file_service.delete_file(str(file_path))
        raise HTTPException(status_code=500, detail=f"Failed to add to queue: {e}")


@router.post("/upload_audio_url", response_model=schemas.QueueUploadResponse)
async def upload_audio_url(
    audio_data: schemas.AudioUrlUpload,
    db: Session = Depends(get_db)
):
    """
    Upload an audio file from a URL for transcription (queued).

    The URL will be added to the transcription queue and processed in the background.
    Use WebSocket connection to /queue/ws for real-time progress updates.

    Args:
        audio_data: Contains the URL to download and optional language code
    """
    # Validate language code if provided
    if audio_data.language and audio_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    # Initialize queue service
    from backend.services.queue_service import QueueService
    queue_service = QueueService(db)

    # Extract filename from URL for display purposes
    from urllib.parse import urlparse
    import os
    parsed_url = urlparse(audio_data.url)
    filename = os.path.basename(parsed_url.path) or "audio_from_url"

    # Add to queue
    try:
        queue_item = queue_service.create_queue_item(
            upload_method='url',
            original_filename=filename,
            source_url=audio_data.url,
            language=audio_data.language
        )

        # Broadcast new item to WebSocket clients immediately
        await websocket_manager.broadcast_queue_update({
            "id": queue_item.id,
            "conversation_id": None,
            "upload_method": queue_item.upload_method,
            "original_filename": queue_item.original_filename,
            "status": queue_item.status,
            "current_stage": queue_item.current_stage,
            "progress_percent": queue_item.progress_percent,
            "error_message": None,
            "created_at": queue_item.created_at.isoformat() if queue_item.created_at else None
        })

        # Calculate position in queue
        position = queue_service.get_pending_count()

        logger.info(f"URL {audio_data.url} added to queue at position {position}")

        return schemas.QueueUploadResponse(
            queue_id=queue_item.id,
            position=position,
            message=f"URL added to queue at position {position}"
        )

    except Exception as e:
        logger.error(f"Failed to add URL to queue: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to add to queue: {e}")


@router.post("/upload_youtube", response_model=schemas.QueueUploadResponse)
async def upload_youtube_url(
    youtube_data: schemas.YouTubeUrlUpload,
    db: Session = Depends(get_db)
):
    """
    Upload a YouTube video URL for transcription (queued).

    The YouTube URL will be added to the transcription queue and processed in the background.
    Use WebSocket connection to /queue/ws for real-time progress updates.

    Args:
        youtube_data: Contains the YouTube URL to download and optional language code
    """
    # Validate language code if provided
    if youtube_data.language and youtube_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    # Initialize queue service
    from backend.services.queue_service import QueueService
    queue_service = QueueService(db)

    # Extract video ID from YouTube URL for display purposes
    import re
    video_id_match = re.search(r'(?:v=|\/)([0-9A-Za-z_-]{11}).*', youtube_data.url)
    filename = f"youtube_{video_id_match.group(1)}" if video_id_match else "youtube_video"

    # Add to queue
    try:
        queue_item = queue_service.create_queue_item(
            upload_method='youtube',
            original_filename=filename,
            source_url=youtube_data.url,
            language=youtube_data.language
        )

        # Broadcast new item to WebSocket clients immediately
        await websocket_manager.broadcast_queue_update({
            "id": queue_item.id,
            "conversation_id": None,
            "upload_method": queue_item.upload_method,
            "original_filename": queue_item.original_filename,
            "status": queue_item.status,
            "current_stage": queue_item.current_stage,
            "progress_percent": queue_item.progress_percent,
            "error_message": None,
            "created_at": queue_item.created_at.isoformat() if queue_item.created_at else None
        })

        # Calculate position in queue
        position = queue_service.get_pending_count()

        logger.info(f"YouTube URL {youtube_data.url} added to queue at position {position}")

        return schemas.QueueUploadResponse(
            queue_id=queue_item.id,
            position=position,
            message=f"YouTube video added to queue at position {position}"
        )

    except Exception as e:
        logger.error(f"Failed to add YouTube URL to queue: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to add to queue: {e}")


@router.post("/{conversation_id}/regenerate", response_model=schemas.Conversation)
def regenerate_transcription(
    conversation_id: int,
    language: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Regenerate the transcription for an existing conversation.
    This will delete all existing segments and speakers and create new ones.
    """
    # Validate language code if provided
    if language and language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    conversation_service = ConversationService(db)
    conversation = conversation_service.regenerate_transcription(conversation_id, language)

    if not conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found or regeneration failed")

    return conversation


@router.post("/{conversation_id}/summarize", response_model=schemas.SummarizeResponse)
def summarize_conversation(
    conversation_id: int,
    request: schemas.SummarizeRequest = schemas.SummarizeRequest(),
    db: Session = Depends(get_db)
):
    """
    Generate summary for a conversation with optional model override.

    Args:
        conversation_id: ID of the conversation to summarize
        request: Optional model and max_tokens overrides

    Returns:
        SummarizeResponse with summary, model_used, and cost_usd
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Cannot summarize conversation with no transcript segments.")

    summary, cost, model_used = conversation_service.generate_summary(
        conversation,
        model=request.model,
        max_tokens=request.max_tokens
    )
    if not summary:
        raise HTTPException(status_code=500, detail="Summary generation failed")

    return schemas.SummarizeResponse(
        summary=summary,
        model_used=model_used,
        cost_usd=cost
    )


@router.post("/{conversation_id}/regenerate_title", response_model=schemas.RegenerateTitleResponse)
def regenerate_title(
    conversation_id: int,
    request: schemas.RegenerateTitleRequest = schemas.RegenerateTitleRequest(),
    db: Session = Depends(get_db)
):
    """
    Regenerate the title for a conversation based on its transcript with optional model override.

    Args:
        conversation_id: The ID of the conversation to regenerate the title for
        request: Optional model override

    Returns:
        RegenerateTitleResponse with title, model_used, and cost_usd
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments.")

    title, cost, model_used = conversation_service.generate_title(
        conversation,
        model=request.model
    )
    if not title:
        raise HTTPException(status_code=500, detail="Title generation failed")

    return schemas.RegenerateTitleResponse(
        title=title,
        model_used=model_used,
        cost_usd=cost
    )


@router.post("/{conversation_id}/regenerate_summary", response_model=schemas.SummarizeResponse)
def regenerate_summary(
    conversation_id: int,
    request: schemas.SummarizeRequest = schemas.SummarizeRequest(),
    db: Session = Depends(get_db)
):
    """
    Regenerate the summary for a conversation based on its transcript with optional model override.

    Args:
        conversation_id: The ID of the conversation to regenerate the summary for
        request: Optional model and max_tokens overrides

    Returns:
        SummarizeResponse with summary, model_used, and cost_usd
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments")

    summary, cost, model_used = conversation_service.generate_summary(
        conversation,
        model=request.model,
        max_tokens=request.max_tokens
    )
    if not summary:
        raise HTTPException(status_code=500, detail="Failed to generate a new summary")

    return schemas.SummarizeResponse(
        summary=summary,
        model_used=model_used,
        cost_usd=cost
    )


@router.delete("/{conversation_id}", response_model=schemas.DeleteResponse)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a conversation and all associated data.

    This permanently removes:
    - The conversation record
    - All speakers in the conversation
    - All transcript segments
    - The uploaded audio file from disk
    - Any assigned tags (tag itself remains, just the association)
    - Embeddings (if HybridRAG mode is enabled)

    **Warning:** This action cannot be undone.

    **Path Parameters:**
    - `conversation_id`: The ID of the conversation to delete

    **Response Example:**
    ```json
    {
        "success": true,
        "message": "Conversation 1 deleted successfully"
    }
    ```

    **curl Example:**
    ```bash
    curl -X DELETE http://localhost:8000/conversations/1
    ```

    Status Codes:
        200: Successfully deleted
        404: Conversation not found
    """
    conversation_service = ConversationService(db)

    if not conversation_service.delete_conversation(conversation_id):
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {"success": True, "message": f"Conversation {conversation_id} deleted successfully"}


@router.post("/{conversation_id}/save-to-gdrive", response_model=schemas.SaveToGoogleDriveResponse)
def save_to_google_drive(
    conversation_id: int,
    request_data: schemas.SaveToGoogleDriveRequest,
    db: Session = Depends(get_db)
):
    """
    Save conversation transcript to Google Drive in SRT format.

    Args:
        conversation_id: The ID of the conversation
        request_data: Date and time for the filename (YYYY-MM-DD and HH:MM)

    Returns:
        SaveToGoogleDriveResponse with success status, message, and optional file_id/web_link
    """
    conversation_service = ConversationService(db)

    try:
        # Generate SRT transcript using service
        srt_content, filename = conversation_service.generate_srt_transcript(
            conversation_id,
            request_data.date,
            request_data.time
        )

        # Upload to Google Drive
        result = google_drive.upload_to_drive(filename, srt_content, mime_type='text/plain')

        if result['success']:
            logger.info(f"Successfully saved conversation {conversation_id} to Google Drive")
            return schemas.SaveToGoogleDriveResponse(
                success=True,
                message=f"Successfully saved transcript to Google Drive as {filename}",
                file_id=result.get('file_id'),
                web_link=result.get('web_link')
            )
        else:
            error_message = result.get('error', 'Unknown error')
            logger.error(f"Failed to save conversation {conversation_id} to Google Drive: {error_message}")
            return schemas.SaveToGoogleDriveResponse(
                success=False,
                message=f"Failed to save to Google Drive: {error_message}"
            )

    except ValueError as e:
        # Handle conversation not found or no segments errors
        logger.warning(f"Validation error for conversation {conversation_id}: {e}")
        raise HTTPException(status_code=404 if "not found" in str(e) else 400, detail=str(e))
    except Exception as e:
        logger.error(f"Error saving conversation {conversation_id} to Google Drive: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save to Google Drive: {str(e)}")


# ============================================================================
# Embedding Endpoints (Phase 6 - HybridRAG Mode Only)
# ============================================================================

@router.post("/{conversation_id}/embed", status_code=201)
def generate_embeddings(conversation_id: int, db: Session = Depends(get_db)):
    """
    Generate embeddings for a conversation and its segments.

    **Phase 6: Auto-Embedding**
    **HybridRAG Mode Only**: This endpoint is only available when HYBRIDRAG_ENABLED=true.

    Generates or re-generates vector embeddings for:
    - The full conversation transcript
    - Individual transcript segments

    This is useful for:
    - Re-embedding after editing conversation text
    - Generating embeddings for old conversations
    - Updating embeddings with a new model

    Args:
        conversation_id: ID of the conversation to embed

    Returns:
        Success message with embedding count

    Raises:
        HTTPException 404: If HybridRAG mode is disabled or conversation not found
        HTTPException 500: If embedding generation fails
    """
    # Feature flag check (uses centralized config for type-safe boolean)
    if not settings.HYBRIDRAG_ENABLED:
        raise HTTPException(
            status_code=404,
            detail="Embedding endpoint not available. Enable HybridRAG mode to use this feature."
        )

    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Check if conversation has segments
    if not conversation.transcript_segments:
        raise HTTPException(
            status_code=400,
            detail=f"Conversation {conversation_id} has no transcript segments"
        )

    try:
        # Generate embeddings
        service._generate_embeddings(conversation)

        segment_count = len(conversation.transcript_segments)
        return {
            "success": True,
            "message": f"Generated embeddings for conversation and {segment_count} segments",
            "conversation_id": conversation_id,
            "segment_count": segment_count
        }
    except Exception as e:
        logger.error(f"Failed to generate embeddings for conversation {conversation_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate embeddings: {str(e)}"
        )


@router.post("/batch-embed", status_code=200)
def batch_generate_embeddings(db: Session = Depends(get_db)):
    """
    Generate embeddings for all conversations that don't have them.

    **Phase 6: Auto-Embedding**
    **HybridRAG Mode Only**: This endpoint is only available when HYBRIDRAG_ENABLED=true.

    Processes all conversations in the database and generates embeddings for those
    that are missing them. Useful for:
    - Migrating existing conversations to HybridRAG mode
    - Recovering from embedding generation failures
    - Bulk re-embedding with updated models

    Returns:
        Summary of batch embedding operation

    Raises:
        HTTPException 404: If HybridRAG mode is disabled
        HTTPException 500: If batch operation fails
    """
    # Feature flag check (uses centralized config for type-safe boolean)
    if not settings.HYBRIDRAG_ENABLED:
        raise HTTPException(
            status_code=404,
            detail="Embedding endpoint not available. Enable HybridRAG mode to use this feature."
        )

    service = ConversationService(db)

    try:
        # Get all conversations
        all_conversations = db.query(models.Conversation).all()
        total_count = len(all_conversations)
        processed_count = 0
        skipped_count = 0
        error_count = 0

        for conversation in all_conversations:
            # Skip if no segments
            if not conversation.transcript_segments:
                skipped_count += 1
                continue

            try:
                # Generate embeddings
                service._generate_embeddings(conversation)
                processed_count += 1
                logger.info(f"Batch embed: processed conversation {conversation.id}")
            except Exception as e:
                error_count += 1
                logger.error(f"Batch embed: failed for conversation {conversation.id}: {str(e)}")
                continue

        return {
            "success": True,
            "message": f"Batch embedding complete",
            "total_conversations": total_count,
            "processed": processed_count,
            "skipped": skipped_count,
            "errors": error_count
        }
    except Exception as e:
        logger.error(f"Batch embedding failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Batch embedding failed: {str(e)}"
        )
