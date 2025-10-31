from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import os
import shutil
from pathlib import Path
import logging
from dotenv import load_dotenv
from typing import Optional, List
import aiohttp
import asyncio
import uuid
import yt_dlp

# Load environment variables from .env file
load_dotenv()

from . import models, database, schemas
from . import transcription
from . import summarization
from . import google_drive
from .config import settings
from .dependencies import get_db
from .services.conversation_service import ConversationService
from .services.speaker_service import SpeakerService
from .services.segment_service import SegmentService
from .services.tag_service import TagService
from .services.file_service import FileService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Use settings for upload directory
UPLOAD_DIRECTORY = settings.UPLOAD_DIRECTORY
UPLOAD_DIRECTORY.mkdir(parents=True, exist_ok=True)

models.Base.metadata.create_all(bind=database.engine)

app = FastAPI(
    title="Transcriber API",
    description="API for managing audio transcriptions, summaries, and searches.",
    version="0.1.0",
)

# --- CORS Configuration ---
# Use settings for CORS origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def startup_event():
    logger.info("Attempting to preload transcription models...")
    if not transcription.load_models():
        logger.warning("Transcription models failed to load at startup. Transcription might not work.")
    else:
        logger.info("Transcription models loaded successfully.")


@app.get("/")
def read_root():
    return {"message": "Welcome to the Transcriber API"}

@app.get("/conversations/", response_model=list[schemas.Conversation])
def get_conversations(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Retrieve a list of conversations."""
    service = ConversationService(db)
    return service.get_all(skip=skip, limit=limit)

@app.get("/conversations/{conversation_id}", response_model=schemas.Conversation)
def get_conversation_detail(conversation_id: int, db: Session = Depends(get_db)):
    """Retrieve details for a specific conversation, including speakers and segments."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")
    return conversation

def get_transcript_text(db_conversation):
    """Helper function to get full transcript text from a conversation."""
    transcript_text = ""
    for segment in db_conversation.transcript_segments:
        speaker_name = "Unknown"
        if segment.speaker:
            speaker_name = segment.speaker.friendly_name or segment.speaker.original_name
        transcript_text += f"{speaker_name}: {segment.text}\n"
    return transcript_text

@app.post("/conversations/upload_audio", response_model=schemas.Conversation)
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


@app.post("/conversations/upload_audio_url", response_model=schemas.Conversation)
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


@app.post("/conversations/upload_youtube", response_model=schemas.Conversation)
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


@app.post("/conversations/{conversation_id}/regenerate", response_model=schemas.Conversation)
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


@app.put("/conversations/{conversation_id}/speakers", response_model=schemas.Speaker)
def rename_speaker(
    conversation_id: int,
    speaker_rename: schemas.SpeakerRenameRequest,
    db: Session = Depends(get_db)
):
    """Rename a speaker's friendly name in a conversation."""
    speaker_service = SpeakerService(db)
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

    return speaker


@app.post("/conversations/{conversation_id}/summarize", response_model=schemas.Conversation)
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


@app.post("/conversations/{conversation_id}/regenerate_title", response_model=schemas.Conversation)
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


@app.post("/conversations/{conversation_id}/regenerate_summary", response_model=schemas.Conversation)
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


# --- Tag Management ---
@app.get("/tags", response_model=List[schemas.Tag])
def get_tags(db: Session = Depends(get_db)):
    """Return all tags with their data, including parent_id for tree construction."""
    return db.query(models.Tag).all()

@app.post("/tags/", response_model=schemas.Tag)
def create_tag(tag: schemas.TagCreate, db: Session = Depends(get_db)):
    # Validate name: alphanumeric, dashes, underscores, no spaces
    import re
    if not re.match(r'^[A-Za-z0-9_-]+$', tag.name):
        raise HTTPException(status_code=400, detail="Tag names must be alphanumeric, dashes or underscores, with no spaces.")
    # Prevent creating Root or Uncategorized from API
    if tag.name in ["Root", "Uncategorized"]:
        raise HTTPException(status_code=400, detail="Cannot create special tags via API.")
    # Find parent (default to Root if not specified)
    if tag.parent_id is None:
        root = db.query(models.Tag).filter(models.Tag.name == "Root", models.Tag.parent_id == None).first()
        if not root:
            raise HTTPException(status_code=500, detail="Root tag missing.")
        tag.parent_id = root.id
    db_tag = models.Tag(name=tag.name, parent_id=tag.parent_id)
    db.add(db_tag)
    try:
        db.commit()
        db.refresh(db_tag)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tag with this name already exists at this level.")
    return db_tag

@app.patch("/tags/{tag_id}", response_model=schemas.Tag)
def update_tag(tag_id: int, tag: schemas.TagUpdate, db: Session = Depends(get_db)):
    db_tag = db.query(models.Tag).get(tag_id)
    if not db_tag:
        raise HTTPException(status_code=404, detail="Tag not found.")
    if db_tag.is_special:
        raise HTTPException(status_code=400, detail="Cannot modify special tags.")
    if tag.name:
        import re
        if not re.match(r'^[A-Za-z0-9_-]+$', tag.name):
            raise HTTPException(status_code=400, detail="Tag names must be alphanumeric, dashes or underscores, with no spaces.")
        db_tag.name = tag.name
    if tag.parent_id is not None:
        db_tag.parent_id = tag.parent_id
    try:
        db.commit()
        db.refresh(db_tag)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tag with this name already exists at this level.")
    return db_tag

@app.delete("/tags/{tag_id}")
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    db_tag = db.query(models.Tag).get(tag_id)
    if not db_tag:
        raise HTTPException(status_code=404, detail="Tag not found.")
    if db_tag.is_special:
        raise HTTPException(status_code=400, detail="Cannot delete special tags.")
    if db_tag.children:
        raise HTTPException(status_code=400, detail="Cannot delete tag with children. Move or delete children first.")
    if db_tag.conversations:
        raise HTTPException(status_code=400, detail="Cannot delete tag assigned to conversations. Remove from all conversations first.")
    db.delete(db_tag)
    db.commit()
    return {"detail": "Tag deleted."}

# --- Tag Assignment Endpoints ---
@app.get("/conversations/{conversation_id}/tags", response_model=List[schemas.Tag])
def get_conversation_tags(conversation_id: int, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    # Exclude Uncategorized from normal UI
    return [t for t in conv.tags if t.name != "Uncategorized"]

@app.post("/conversations/{conversation_id}/tags", response_model=schemas.TagAssignmentResponse)
def assign_tags_to_conversation(conversation_id: int, req: schemas.TagAssignmentRequest, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    # Always ensure Root exists
    root = db.query(models.Tag).filter(models.Tag.name == "Root", models.Tag.parent_id == None).first()
    if not root:
        raise HTTPException(status_code=500, detail="Root tag missing.")
    # Find or create tags by name
    tags = []
    for name in req.tag_names:
        if name in ["Root", "Uncategorized"]:
            continue
        tag = db.query(models.Tag).filter(models.Tag.name == name).first()
        if not tag:
            tag = models.Tag(name=name, parent_id=root.id)
            db.add(tag)
            try:
                db.commit()
                db.refresh(tag)
            except IntegrityError:
                db.rollback()
                tag = db.query(models.Tag).filter(models.Tag.name == name, models.Tag.parent_id == root.id).first()
        tags.append(tag)
    # Remove Uncategorized if present
    uncategorized = db.query(models.Tag).filter(models.Tag.name == "Uncategorized").first()
    if uncategorized in conv.tags:
        conv.tags.remove(uncategorized)
    # Assign new tags
    conv.tags = tags if tags else [uncategorized]
    db.commit()
    db.refresh(conv)
    return schemas.TagAssignmentResponse(conversation_id=conv.id, tags=[t for t in conv.tags if t.name != "Uncategorized"])

@app.delete("/conversations/{conversation_id}/tags/{tag_id}", response_model=schemas.TagAssignmentResponse)
def remove_tag_from_conversation(conversation_id: int, tag_id: int, db: Session = Depends(get_db)):
    conv = db.query(models.Conversation).get(conversation_id)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    tag = db.query(models.Tag).get(tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found.")
    if tag in conv.tags:
        conv.tags.remove(tag)
    # Always keep at least one tag
    if not conv.tags:
        uncategorized = db.query(models.Tag).filter(models.Tag.name == "Uncategorized").first()
        conv.tags.append(uncategorized)
    db.commit()
    db.refresh(conv)
    return schemas.TagAssignmentResponse(conversation_id=conv.id, tags=[t for t in conv.tags if t.name != "Uncategorized"])

# --- Tag-Conversation Query ---
@app.get("/tags/{tag_id}/conversations", response_model=List[schemas.ConversationWithTags])
def get_conversations_by_tag(tag_id: int, db: Session = Depends(get_db)):
    tag = db.query(models.Tag).get(tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found.")
    conversations = tag.conversations
    # Only return tags for each conversation except Uncategorized
    result = []
    for conv in conversations:
        tags = [t for t in conv.tags if t.name != "Uncategorized"]
        result.append(schemas.ConversationWithTags(
            id=conv.id,
            title=conv.title,
            summary=conv.summary,
            original_filename=conv.original_filename,
            file_path=conv.file_path,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            tags=tags
        ))
    return result


@app.delete("/conversations/{conversation_id}/speakers/{speaker_id}", response_model=schemas.Conversation)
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

@app.post("/conversations/{conversation_id}/speakers/{source_speaker_id}/merge", response_model=schemas.Conversation)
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

@app.post("/conversations/{conversation_id}/segments/{segment_id}/reassign", response_model=schemas.Conversation)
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

@app.delete("/conversations/{conversation_id}/segments/{segment_id}", response_model=schemas.Conversation)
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

@app.delete("/conversations/{conversation_id}", response_model=schemas.DeleteResponse)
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

@app.post("/conversations/{conversation_id}/save-to-gdrive", response_model=schemas.SaveToGoogleDriveResponse)
def save_to_google_drive(
    conversation_id: int,
    request_data: schemas.SaveToGoogleDriveRequest,
    db: Session = Depends(get_db)
):
    """
    Save conversation transcript to Google Drive in SRT format.

    Args:
        conversation_id: The ID of the conversation
        request_data: Date and time for the filename
    """
    # Get the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if conversation has transcript segments
    if not db_conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments")

    try:
        # Helper to get speaker name
        def get_speaker_name(speaker_id):
            speaker = db.query(models.Speaker).filter(models.Speaker.id == speaker_id).first()
            return speaker.friendly_name or speaker.original_name if speaker else "Unknown"

        # Helper to format time for SRT
        def format_srt_time(seconds):
            total_seconds = float(seconds)
            hours = int(total_seconds // 3600)
            minutes = int((total_seconds % 3600) // 60)
            secs = int(total_seconds % 60)
            millis = int((total_seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        # Generate SRT content
        sorted_segments = sorted(
            db_conversation.transcript_segments,
            key=lambda seg: float(seg.start_time)
        )

        srt_lines = []
        for index, segment in enumerate(sorted_segments, 1):
            start_time = format_srt_time(segment.start_time)
            end_time = format_srt_time(segment.end_time)
            speaker_name = get_speaker_name(segment.speaker_id)

            srt_lines.append(f"{index}")
            srt_lines.append(f"{start_time} --> {end_time}")
            srt_lines.append(f"{speaker_name}: {segment.text}")
            srt_lines.append("")  # Blank line between entries

        srt_content = "\n".join(srt_lines)

        # Sanitize conversation title for filename
        title = db_conversation.title or "Untitled"
        sanitized_title = title.replace(" ", "_").replace("/", "_").replace("\\", "_")
        # Remove any other problematic characters
        sanitized_title = "".join(c for c in sanitized_title if c.isalnum() or c in "_.:-")
        sanitized_title = sanitized_title[:100]  # Limit length

        # Generate filename: YYYY-MM-DD_HH:MM_Title.srt.txt
        filename = f"{request_data.date}_{request_data.time}_{sanitized_title}.srt.txt"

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

    except Exception as e:
        logger.error(f"Error saving conversation {conversation_id} to Google Drive: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save to Google Drive: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
