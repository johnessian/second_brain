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

    # Get the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Check if the audio file still exists
    file_path = Path(db_conversation.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Original audio file not found")

    try:
        # Delete existing segments and speakers (using cascade)
        db.query(models.TranscriptSegment).filter(
            models.TranscriptSegment.conversation_id == conversation_id
        ).delete(synchronize_session=False)
        
        db.query(models.Speaker).filter(
            models.Speaker.conversation_id == conversation_id
        ).delete(synchronize_session=False)

        db.flush()  # Ensure deletes are processed

        # Start transcription
        logger.info(f"Starting transcription regeneration for conversation {conversation_id}")
        transcription_result = transcription.transcribe_audio(str(file_path), language=language)

        if not transcription_result or not transcription_result.get("segments"):
            raise HTTPException(status_code=500, detail="Transcription regeneration failed - no segments produced")

        # Process speakers and segments
        speakers = {}  # Keep track of speakers we've seen
        for segment in transcription_result["segments"]:
            # Create or get speaker
            speaker_name = segment.get("speaker", "UNKNOWN")
            if speaker_name not in speakers:
                db_speaker = models.Speaker(
                    original_name=speaker_name,
                    conversation_id=conversation_id
                )
                db.add(db_speaker)
                db.flush()  # Get the ID without committing
                speakers[speaker_name] = db_speaker

            # Create segment
            db_segment = models.TranscriptSegment(
                text=segment["text"],
                start_time=str(segment["start"]),
                end_time=str(segment["end"]),
                speaker_id=speakers[speaker_name].id,
                conversation_id=conversation_id
            )
            db.add(db_segment)

        # Commit all changes
        db.commit()
        
        # Refresh to get the updated state with all relationships
        db.refresh(db_conversation)
        
        # Generate a title for the conversation
        try:
            transcript_text = get_transcript_text(db_conversation)
            title = summarization.generate_title(transcript_text)
            if title and title.strip() != "":
                db_conversation.title = title
                db.commit()
                db.refresh(db_conversation)
                logger.info(f"Title generated for conversation ID {db_conversation.id}: {title}")
            else:
                logger.warning(f"Generated title was empty for conversation {conversation_id}")
        except Exception as e:
            logger.error(f"Error generating title for conversation {db_conversation.id}: {e}", exc_info=True)
            # Continue even if title generation fails
        
        logger.info(f"Successfully regenerated conversation {conversation_id}")
        return db_conversation

    except Exception as e:
        db.rollback()
        logger.error(f"Error during transcription regeneration: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/conversations/{conversation_id}/rename_speaker", response_model=schemas.Conversation)
def rename_speaker(
    conversation_id: int,
    speaker_rename: schemas.SpeakerRenameRequest,
    db: Session = Depends(get_db)
):
    """Rename a speaker in a conversation."""
    # Fetch the conversation first
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Find the speaker by original name
    db_speaker = db.query(models.Speaker).filter(
        models.Speaker.conversation_id == conversation_id,
        models.Speaker.original_name == speaker_rename.original_name
    ).first()

    if not db_speaker:
        raise HTTPException(
            status_code=404,
            detail=f"Speaker '{speaker_rename.original_name}' not found in conversation {conversation_id}"
        )

    # Update the speaker's friendly name
    db_speaker.friendly_name = speaker_rename.friendly_name

    try:
        db.commit()
        db.refresh(db_conversation)  # Refresh to get updated relationships
        logger.info(f"Renamed speaker '{speaker_rename.original_name}' to '{speaker_rename.friendly_name}' in conversation {conversation_id}")
        return db_conversation
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to rename speaker in conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Database error while renaming speaker")


@app.put("/conversations/{conversation_id}/speakers", response_model=schemas.Speaker)
def rename_speaker(
    conversation_id: int,
    speaker_rename: schemas.SpeakerRenameRequest,
    db: Session = Depends(get_db)
):
    # Find the speaker within the specific conversation by original name
    speaker_to_update = db.query(models.Speaker).filter(
        models.Speaker.conversation_id == conversation_id,
        models.Speaker.original_name == speaker_rename.original_name
    ).first()

    if not speaker_to_update:
        raise HTTPException(
            status_code=404,
            detail=f"Speaker '{speaker_rename.original_name}' not found in conversation {conversation_id}"
        )

    # Update the friendly name
    speaker_to_update.friendly_name = speaker_rename.friendly_name
    try:
        db.commit()
        db.refresh(speaker_to_update)
        logger.info(f"Renamed speaker ID {speaker_to_update.id} to '{speaker_rename.friendly_name}' in conversation {conversation_id}")
        return speaker_to_update
    except Exception as e:
        db.rollback()
        logger.error(
            f"Failed to rename speaker {speaker_rename.original_name} in conversation {conversation_id}: {e}",
            exc_info=True
        )
        raise HTTPException(status_code=500, detail="Database error during speaker rename.")


@app.post("/conversations/{conversation_id}/summarize", response_model=schemas.Conversation)
def summarize_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    # Fetch the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Check if summarization is possible (API key available)
    if not summarization._openai_client:
         raise HTTPException(status_code=503, detail="Summarization service unavailable (OpenAI API key missing or client failed to initialize)")

    # Concatenate transcript segments
    # Query segments ordered by start time for better context
    segments = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.conversation_id == conversation_id
    ).order_by(models.TranscriptSegment.start_time).all()

    if not segments:
        raise HTTPException(status_code=400, detail="Cannot summarize conversation with no transcript segments.")

    # Format transcript text (simple concatenation, could include speaker names)
    full_text = "\n".join([f"{seg.speaker.friendly_name if seg.speaker else 'Unknown'}: {seg.text}" for seg in segments])

    # Generate summary
    logger.info(f"Generating summary for conversation ID: {conversation_id}")
    try:
        summary = summarization.generate_summary(full_text)
        if summary:
            # Update conversation record
            db_conversation.summary = summary
            db.commit()
            db.refresh(db_conversation)
            logger.info(f"Summary saved successfully for conversation ID: {conversation_id}")
            return db_conversation
        else:
            # Summarization function returned None (internal error in summarization module)
            raise HTTPException(status_code=500, detail="Summary generation failed internally.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error during summary generation or DB update for conversation {conversation_id}: {e}", exc_info=True)
        # Distinguish between OpenAI API error and other errors if possible
        # For now, general server error
        raise HTTPException(status_code=500, detail="An error occurred during summary generation.")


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
    # Get the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Make sure the conversation has transcript segments
    if not db_conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments.")
    
    try:
        # Get the full transcript text
        transcript_text = get_transcript_text(db_conversation)
        
        # Generate a new title
        new_title = summarization.generate_title(transcript_text)
        if not new_title or new_title.strip() == "":
            logger.warning(f"Generated title was empty for conversation {conversation_id}")
            new_title = f"Conversation {conversation_id}"  # Fallback title
        
        # Update the conversation title
        db_conversation.title = new_title
        db.commit()
        db.refresh(db_conversation)
        
        logger.info(f"Successfully regenerated title for conversation {conversation_id}: {new_title}")
        return db_conversation
    
    except Exception as e:
        logger.error(f"Error regenerating title for conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Title regeneration failed")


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
    # Get the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Make sure the conversation has transcript segments
    if not db_conversation.transcript_segments:
        raise HTTPException(status_code=400, detail="Conversation has no transcript segments")
    
    try:
        # Get the full transcript text
        transcript_text = get_transcript_text(db_conversation)
        
        # Generate a new summary
        new_summary = summarization.generate_summary(transcript_text)
        if not new_summary:
            raise HTTPException(status_code=500, detail="Failed to generate a new summary")
        
        # Update the conversation summary
        db_conversation.summary = new_summary
        db.commit()
        db.refresh(db_conversation)
        
        logger.info(f"Successfully regenerated summary for conversation {conversation_id}")
        return db_conversation
    
    except Exception as e:
        logger.error(f"Error regenerating summary for conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Summary regeneration failed")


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
    # Fetch the conversation first
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Find the speaker
    db_speaker = db.query(models.Speaker).filter(
        models.Speaker.id == speaker_id,
        models.Speaker.conversation_id == conversation_id
    ).first()

    if not db_speaker:
        raise HTTPException(status_code=404, detail=f"Speaker {speaker_id} not found in conversation {conversation_id}")

    try:
        # Delete all segments associated with this speaker
        db.query(models.TranscriptSegment).filter(
            models.TranscriptSegment.speaker_id == speaker_id
        ).delete()

        # Delete the speaker
        db.delete(db_speaker)
        db.commit()
        db.refresh(db_conversation)
        logger.info(f"Deleted speaker {speaker_id} and their segments from conversation {conversation_id}")
        return db_conversation
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to delete speaker {speaker_id} from conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Database error while deleting speaker")

@app.post("/conversations/{conversation_id}/speakers/{source_speaker_id}/merge", response_model=schemas.Conversation)
def merge_speakers(
    conversation_id: int,
    source_speaker_id: int,
    target_speaker_data: schemas.SpeakerMergeRequest,
    db: Session = Depends(get_db)
):
    """Merge one speaker into another, reassigning all segments."""
    # Fetch the conversation with all relationships
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail=f"Conversation {conversation_id} not found")

    # Find both speakers
    source_speaker = db.query(models.Speaker).filter(
        models.Speaker.id == source_speaker_id,
        models.Speaker.conversation_id == conversation_id
    ).first()

    target_speaker = db.query(models.Speaker).filter(
        models.Speaker.id == target_speaker_data.target_speaker_id,
        models.Speaker.conversation_id == conversation_id
    ).first()

    if not source_speaker or not target_speaker:
        raise HTTPException(status_code=404, detail="One or both speakers not found")

    try:
        # First, update all segments from source speaker to target speaker
        updated = db.query(models.TranscriptSegment).filter(
            models.TranscriptSegment.speaker_id == source_speaker_id,
            models.TranscriptSegment.conversation_id == conversation_id
        ).update(
            {"speaker_id": target_speaker.id},
            synchronize_session=False
        )
        
        logger.info(f"Updated {updated} segments from speaker {source_speaker_id} to {target_speaker.id}")

        # Then delete the source speaker
        db.delete(source_speaker)
        
        # Commit the changes
        db.commit()
        
        # Explicitly refresh the conversation and its relationships
        db.refresh(db_conversation)
        for segment in db_conversation.transcript_segments:
            db.refresh(segment)
        for speaker in db_conversation.speakers:
            db.refresh(speaker)

        logger.info(f"Successfully merged speaker {source_speaker_id} into {target_speaker.id}")
        return db_conversation

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to merge speakers in conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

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
    # Verify the conversation exists
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Verify the segment exists and belongs to this conversation
    db_segment = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.id == segment_id,
        models.TranscriptSegment.conversation_id == conversation_id
    ).first()
    if not db_segment:
        raise HTTPException(status_code=404, detail="Segment not found")
    
    # Verify the target speaker exists and belongs to this conversation
    db_speaker = db.query(models.Speaker).filter(
        models.Speaker.id == reassign_data.speaker_id,
        models.Speaker.conversation_id == conversation_id
    ).first()
    if not db_speaker:
        raise HTTPException(status_code=404, detail="Target speaker not found")
    
    try:
        # Update the segment with the new speaker ID
        db_segment.speaker_id = reassign_data.speaker_id
        db.commit()
        db.refresh(db_conversation)
        
        logger.info(f"Reassigned segment {segment_id} to speaker {reassign_data.speaker_id} in conversation {conversation_id}")
        return db_conversation
    
    except Exception as e:
        db.rollback()
        logger.error(f"Error reassigning segment {segment_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to reassign segment")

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
    # Verify the conversation exists
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    # Verify the segment exists and belongs to this conversation
    db_segment = db.query(models.TranscriptSegment).filter(
        models.TranscriptSegment.id == segment_id,
        models.TranscriptSegment.conversation_id == conversation_id
    ).first()
    if not db_segment:
        raise HTTPException(status_code=404, detail="Segment not found")
    
    try:
        # Delete the segment
        db.delete(db_segment)
        db.commit()
        db.refresh(db_conversation)
        
        logger.info(f"Deleted segment {segment_id} from conversation {conversation_id}")
        return db_conversation
    
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting segment {segment_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete segment")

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
    # Get the conversation
    db_conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not db_conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    try:
        # Get the file path before deleting from DB
        file_path = db_conversation.file_path
        
        # Delete the conversation from the database
        # SQLAlchemy will cascade delete related speakers and transcript segments
        db.delete(db_conversation)
        db.commit()
        
        # Delete the audio file if it exists
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
                logger.info(f"Deleted audio file: {file_path}")
            except Exception as e:
                logger.error(f"Error deleting audio file {file_path}: {e}", exc_info=True)
                # Continue even if file deletion fails
        
        logger.info(f"Successfully deleted conversation {conversation_id}")
        return {"success": True, "message": f"Conversation {conversation_id} deleted successfully"}
    
    except Exception as e:
        db.rollback()
        logger.error(f"Error deleting conversation {conversation_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete conversation")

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
