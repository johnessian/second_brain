"""
Conversation routes for audio transcription management.

Handles conversation CRUD, audio uploads (file/URL/YouTube),
transcription regeneration, and AI-powered title/summary generation.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import Optional
import logging

from backend import schemas, google_drive
from backend.dependencies import get_db
from backend.services.conversation_service import ConversationService
from backend.services.file_service import FileService
from backend.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/conversations", tags=["conversations"])

# Upload directory from settings
UPLOAD_DIRECTORY = settings.UPLOAD_DIRECTORY


@router.get("/", response_model=list[schemas.Conversation])
def get_conversations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Retrieve a list of conversations."""
    service = ConversationService(db)
    return service.get_all(skip=skip, limit=limit)


@router.get("/{conversation_id}", response_model=schemas.Conversation)
def get_conversation_detail(conversation_id: int, db: Session = Depends(get_db)):
    """Retrieve details for a specific conversation, including speakers and segments."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")
    return conversation


@router.post("/upload_audio", response_model=schemas.Conversation)
def upload_audio(
    file: UploadFile = File(...),
    language: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Upload an audio file for transcription.

    Args:
        file: The audio file to transcribe
        language: Optional language code to force transcription in a specific language.
                 If None, language will be auto-detected.
                 Supported codes: 'en' (English), 'ro' (Romanian), 'cs' (Czech)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    # Validate language code if provided
    if language and language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    # Initialize services
    file_service = FileService(UPLOAD_DIRECTORY)
    conversation_service = ConversationService(db)

    # Save uploaded file
    try:
        file_path = file_service.save_upload(file.filename, file.file)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not save file: {e}")
    finally:
        file.file.close()

    # Create conversation record
    try:
        conversation = conversation_service.create_conversation(
            title="Untitled Conversation",
            original_filename=file.filename,
            file_path=str(file_path.resolve())
        )
    except Exception as e:
        file_service.delete_file(str(file_path))
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

    # Process transcription
    try:
        if not conversation_service.process_transcription(conversation, language):
            logger.warning(f"Transcription produced no segments for conversation {conversation.id}")

        # Generate title
        conversation_service.generate_title(conversation)

    except Exception as e:
        logger.error(f"Error during transcription: {e}", exc_info=True)
        # Continue - conversation is created, transcription can be retried

    return conversation


@router.post("/upload_audio_url", response_model=schemas.Conversation)
async def upload_audio_url(
    audio_data: schemas.AudioUrlUpload,
    db: Session = Depends(get_db)
):
    """
    Upload an audio file from a URL for transcription.

    Args:
        audio_data: Contains the URL to download and optional language code
    """
    # Validate language code if provided
    if audio_data.language and audio_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    conversation_service = ConversationService(db)

    try:
        conversation = await conversation_service.download_from_url(
            audio_data.url,
            UPLOAD_DIRECTORY,
            audio_data.language
        )

        if not conversation:
            raise HTTPException(status_code=500, detail="Failed to process audio from URL")

        return conversation

    except Exception as e:
        logger.error(f"Error processing URL audio: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload_youtube", response_model=schemas.Conversation)
async def upload_youtube_url(
    youtube_data: schemas.YouTubeUrlUpload,
    db: Session = Depends(get_db)
):
    """
    Upload a YouTube video URL for transcription.

    Args:
        youtube_data: Contains the YouTube URL to download and optional language code
    """
    # Validate language code if provided
    if youtube_data.language and youtube_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(status_code=400, detail="Unsupported language code. Use 'en', 'ro', or 'cs'.")

    conversation_service = ConversationService(db)

    try:
        import yt_dlp
        conversation = await conversation_service.download_from_youtube(
            youtube_data.url,
            UPLOAD_DIRECTORY,
            youtube_data.language
        )

        if not conversation:
            raise HTTPException(status_code=500, detail="Failed to process YouTube video")

        return conversation

    except yt_dlp.utils.DownloadError as e:
        logger.error(f"Error downloading YouTube video: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail=f"Failed to download YouTube video: {str(e)}")
    except Exception as e:
        logger.error(f"Error processing YouTube video: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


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


@router.post("/{conversation_id}/summarize", response_model=schemas.Conversation)
def summarize_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Generate summary for a conversation."""
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Cannot summarize conversation with no transcript segments.")

    summary = conversation_service.generate_summary(conversation)
    if not summary:
        raise HTTPException(status_code=500, detail="Summary generation failed")

    return conversation


@router.post("/{conversation_id}/regenerate_title", response_model=schemas.Conversation)
def regenerate_title(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """
    Regenerate the title for a conversation based on its transcript.

    Args:
        conversation_id: The ID of the conversation to regenerate the title for
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments.")

    title = conversation_service.generate_title(conversation)
    if not title:
        raise HTTPException(status_code=500, detail="Title generation failed")

    return conversation


@router.post("/{conversation_id}/regenerate_summary", response_model=schemas.Conversation)
def regenerate_summary(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """
    Regenerate the summary for a conversation based on its transcript.

    Args:
        conversation_id: The ID of the conversation to regenerate the summary for
    """
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments")

    summary = conversation_service.generate_summary(conversation)
    if not summary:
        raise HTTPException(status_code=500, detail="Failed to generate a new summary")

    return conversation


@router.delete("/{conversation_id}", response_model=schemas.DeleteResponse)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a conversation and its associated data (speakers, transcript segments, and audio file).

    Args:
        conversation_id: The ID of the conversation to delete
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
