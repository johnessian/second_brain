"""
Conversation service for managing conversation CRUD and transcription.

Handles conversation creation, transcription processing, title/summary generation,
and integration with audio download sources (URL, YouTube).
"""
from sqlalchemy.orm import Session
from typing import Optional, List
from pathlib import Path
import logging
import aiohttp
import uuid
import yt_dlp
import os

from backend.models import Conversation, Speaker, TranscriptSegment
from backend import transcription, summarization
from backend.services.speaker_service import SpeakerService
from backend.services import embedding_service

logger = logging.getLogger(__name__)


class ConversationService:
    """Business logic for conversation management."""

    def __init__(self, db: Session):
        """
        Initialize ConversationService with database session.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db
        self.speaker_service = SpeakerService(db)

    def get_by_id(self, conversation_id: int) -> Optional[Conversation]:
        """
        Get conversation with all relationships.

        Args:
            conversation_id: ID of the conversation

        Returns:
            Conversation object or None if not found
        """
        return self.db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[Conversation]:
        """
        List all conversations with pagination.

        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of Conversation objects
        """
        return self.db.query(Conversation).order_by(
            Conversation.created_at.desc()
        ).offset(skip).limit(limit).all()

    def create_conversation(
        self,
        title: str,
        original_filename: str,
        file_path: str
    ) -> Conversation:
        """
        Create a new conversation record.

        Args:
            title: Conversation title
            original_filename: Original filename of uploaded audio
            file_path: Path to saved audio file

        Returns:
            Created Conversation object
        """
        conversation = Conversation(
            title=title,
            original_filename=original_filename,
            file_path=file_path
        )
        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)

        logger.info(f"Created conversation {conversation.id}")
        return conversation

    def process_transcription(
        self,
        conversation: Conversation,
        language: Optional[str] = None
    ) -> bool:
        """
        Process transcription for a conversation.

        Args:
            conversation: Conversation object with file_path set
            language: Optional language code (en, ro, cs)

        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Starting transcription for conversation {conversation.id}")

        # Ensure models are loaded
        if transcription._whisper_model is None:
            if not transcription.load_models():
                logger.error("Failed to load transcription models")
                return False

        # Transcribe
        result = transcription.transcribe_audio(
            conversation.file_path,
            language=language
        )

        if not result or not result.get("segments"):
            logger.error(f"Transcription produced no segments for conversation {conversation.id}")
            return False

        # Process segments
        speakers_cache = {}

        for segment_data in result["segments"]:
            speaker_name = segment_data.get("speaker", "UNKNOWN")

            # Get or create speaker
            speaker = self.speaker_service.get_or_create_speaker(
                conversation.id,
                speaker_name,
                speakers_cache
            )

            # Create segment
            segment = TranscriptSegment(
                text=segment_data.get("text", "").strip(),
                start_time=str(segment_data.get("start", "0.0")),
                end_time=str(segment_data.get("end", "0.0")),
                conversation_id=conversation.id,
                speaker=speaker
            )
            self.db.add(segment)

        self.db.commit()
        logger.info(f"Saved {len(result['segments'])} segments for conversation {conversation.id}")

        # Auto-embed in HybridRAG mode (Phase 6)
        if os.getenv("HYBRIDRAG_ENABLED", "false").lower() in ("true", "1", "yes"):
            try:
                self._generate_embeddings(conversation)
                logger.info(f"Generated embeddings for conversation {conversation.id}")
            except Exception as e:
                logger.error(f"Failed to generate embeddings for conversation {conversation.id}: {str(e)}")
                # Don't fail transcription if embedding fails
                pass

        return True

    def generate_title(
        self,
        conversation: Conversation,
        model: Optional[str] = None
    ) -> tuple[Optional[str], float, Optional[str]]:
        """
        Generate AI title for conversation.

        Args:
            conversation: Conversation object
            model: Optional model override (uses settings.TITLE_MODEL or settings.SUMMARY_MODEL if None)

        Returns:
            Tuple of (title, cost_usd, model_used)
        """
        transcript_text = self._get_transcript_text(conversation)

        try:
            title, cost = summarization.generate_title(transcript_text, model=model)
            if title and title.strip():
                conversation.title = title
                self.db.commit()
                self.db.refresh(conversation)
                # Determine which model was actually used
                from backend.config import settings
                used_model = model or settings.TITLE_MODEL or settings.SUMMARY_MODEL
                logger.info(f"Generated title for conversation {conversation.id}: {title} (cost: ${cost:.6f}, model: {used_model})")
                return title, cost, used_model
        except Exception as e:
            logger.error(f"Error generating title: {e}", exc_info=True)

        return None, 0.0, None

    def generate_summary(
        self,
        conversation: Conversation,
        model: Optional[str] = None,
        max_tokens: Optional[int] = None
    ) -> tuple[Optional[str], float, Optional[str]]:
        """
        Generate AI summary for conversation.

        Args:
            conversation: Conversation object
            model: Optional model override (uses settings.SUMMARY_MODEL if None)
            max_tokens: Optional max_tokens override (uses settings.MAX_SUMMARY_TOKENS if None)

        Returns:
            Tuple of (summary, cost_usd, model_used)
        """
        if not conversation.transcript_segments:
            logger.warning(f"Cannot summarize conversation {conversation.id} - no segments")
            return None, 0.0, None

        transcript_text = self._get_transcript_text(conversation)

        try:
            summary, cost = summarization.generate_summary(transcript_text, model=model, max_tokens=max_tokens)
            if summary:
                conversation.summary = summary
                self.db.commit()
                self.db.refresh(conversation)
                # Determine which model was actually used
                from backend.config import settings
                used_model = model or settings.SUMMARY_MODEL
                logger.info(f"Generated summary for conversation {conversation.id} (cost: ${cost:.6f}, model: {used_model})")
                return summary, cost, used_model
        except Exception as e:
            logger.error(f"Error generating summary: {e}", exc_info=True)

        return None, 0.0, None

    def regenerate_transcription(
        self,
        conversation_id: int,
        language: Optional[str] = None
    ) -> Optional[Conversation]:
        """
        Regenerate transcription for existing conversation.

        Args:
            conversation_id: ID of the conversation
            language: Optional language code

        Returns:
            Updated Conversation object or None if failed
        """
        conversation = self.get_by_id(conversation_id)

        if not conversation:
            return None

        file_path = Path(conversation.file_path)
        if not file_path.exists():
            logger.error(f"Audio file not found: {file_path}")
            return None

        try:
            # Delete existing segments and speakers
            self.db.query(TranscriptSegment).filter(
                TranscriptSegment.conversation_id == conversation_id
            ).delete(synchronize_session=False)

            self.db.query(Speaker).filter(
                Speaker.conversation_id == conversation_id
            ).delete(synchronize_session=False)

            self.db.flush()

            # Process new transcription
            if not self.process_transcription(conversation, language):
                self.db.rollback()
                return None

            # Generate new title
            self.generate_title(conversation)

            self.db.refresh(conversation)
            return conversation

        except Exception as e:
            self.db.rollback()
            logger.error(f"Error regenerating transcription: {e}", exc_info=True)
            return None

    async def download_from_url(
        self,
        url: str,
        upload_directory: Path,
        language: Optional[str] = None
    ) -> Optional[Conversation]:
        """
        Download audio from URL and transcribe.

        Args:
            url: URL to download audio from
            upload_directory: Directory to save audio file
            language: Optional language code

        Returns:
            Created Conversation object or None if failed
        """
        filename = f"url_download_{uuid.uuid4()}.mp3"
        file_location = upload_directory / filename

        try:
            # Download
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status != 200:
                        logger.error(f"Failed to download from URL: HTTP {response.status}")
                        return None

                    with open(file_location, 'wb') as f:
                        while True:
                            chunk = await response.content.read(1024)
                            if not chunk:
                                break
                            f.write(chunk)

            # Create conversation
            conversation = self.create_conversation(
                title="Untitled URL Audio",
                original_filename=f"URL: {url[:50]}...",
                file_path=str(file_location)
            )

            # Process transcription
            if not self.process_transcription(conversation, language):
                self.db.delete(conversation)
                self.db.commit()
                if file_location.exists():
                    file_location.unlink()
                return None

            # Generate title
            self.generate_title(conversation)

            return conversation

        except Exception as e:
            logger.error(f"Error downloading from URL: {e}", exc_info=True)
            if file_location.exists():
                file_location.unlink()
            return None

    async def download_from_youtube(
        self,
        url: str,
        upload_directory: Path,
        language: Optional[str] = None
    ) -> Optional[Conversation]:
        """
        Download YouTube video audio and transcribe.

        Args:
            url: YouTube video URL
            upload_directory: Directory to save audio file
            language: Optional language code

        Returns:
            Created Conversation object or None if failed
        """
        filename = f"youtube_{uuid.uuid4()}.mp3"
        file_location = upload_directory / filename

        try:
            # Get video info
            with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
                info = ydl.extract_info(url, download=False)
                video_title = info.get('title', 'YouTube Video')

            # Download audio
            ydl_opts = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': str(file_location).replace('.mp3', ''),
                'quiet': True,
                'no_warnings': True,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            file_location = Path(str(file_location).replace('.mp3', '') + '.mp3')

            if not file_location.exists():
                logger.error("YouTube download failed")
                return None

            # Create conversation
            conversation = self.create_conversation(
                title=f"YouTube: {video_title[:50]}",
                original_filename=f"YouTube: {video_title[:50]}",
                file_path=str(file_location)
            )

            # Process transcription
            if not self.process_transcription(conversation, language):
                self.db.delete(conversation)
                self.db.commit()
                if file_location.exists():
                    file_location.unlink()
                return None

            # Generate title
            self.generate_title(conversation)

            return conversation

        except Exception as e:
            logger.error(f"Error downloading from YouTube: {e}", exc_info=True)
            if file_location.exists():
                file_location.unlink()
            return None

    def delete_conversation(self, conversation_id: int) -> bool:
        """
        Delete conversation and associated file.

        Args:
            conversation_id: ID of the conversation to delete

        Returns:
            True if deleted, False if not found
        """
        conversation = self.get_by_id(conversation_id)

        if not conversation:
            return False

        # Get file path before deleting
        file_path = conversation.file_path

        # Delete from database (cascades to segments and speakers)
        self.db.delete(conversation)
        self.db.commit()

        # Delete file
        if file_path and Path(file_path).exists():
            try:
                Path(file_path).unlink()
                logger.info(f"Deleted audio file: {file_path}")
            except Exception as e:
                logger.error(f"Error deleting file: {e}")

        logger.info(f"Deleted conversation {conversation_id}")
        return True

    def generate_srt_transcript(
        self,
        conversation_id: int,
        date: str,
        time: str
    ) -> tuple[str, str]:
        """
        Generate SRT-formatted transcript for Google Drive export.

        Args:
            conversation_id: ID of the conversation
            date: Date string in YYYY-MM-DD format
            time: Time string in HH:MM format

        Returns:
            Tuple of (srt_content, filename)

        Raises:
            ValueError: If conversation not found or has no segments
        """
        conversation = self.get_by_id(conversation_id)

        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        if not conversation.transcript_segments:
            raise ValueError("Conversation has no transcript segments")

        # Helper to format time for SRT
        def format_srt_time(seconds: str) -> str:
            total_seconds = float(seconds)
            hours = int(total_seconds // 3600)
            minutes = int((total_seconds % 3600) // 60)
            secs = int(total_seconds % 60)
            millis = int((total_seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        # Helper to get speaker name
        def get_speaker_name(speaker) -> str:
            if not speaker:
                return "Unknown"
            return speaker.friendly_name or speaker.original_name

        # Generate SRT content
        sorted_segments = sorted(
            conversation.transcript_segments,
            key=lambda seg: float(seg.start_time)
        )

        srt_lines = []
        for index, segment in enumerate(sorted_segments, 1):
            start_time = format_srt_time(segment.start_time)
            end_time = format_srt_time(segment.end_time)
            speaker_name = get_speaker_name(segment.speaker)

            srt_lines.append(f"{index}")
            srt_lines.append(f"{start_time} --> {end_time}")
            srt_lines.append(f"{speaker_name}: {segment.text}")
            srt_lines.append("")  # Blank line between entries

        srt_content = "\n".join(srt_lines)

        # Sanitize conversation title for filename
        title = conversation.title or "Untitled"
        sanitized_title = title.replace(" ", "_").replace("/", "_").replace("\\", "_")
        # Remove any other problematic characters
        sanitized_title = "".join(c for c in sanitized_title if c.isalnum() or c in "_.:-")
        sanitized_title = sanitized_title[:100]  # Limit length

        # Generate filename: YYYY-MM-DD_HH:MM_Title.srt.txt
        filename = f"{date}_{time}_{sanitized_title}.srt.txt"

        logger.info(f"Generated SRT transcript for conversation {conversation_id}: {filename}")
        return srt_content, filename

    def _get_transcript_text(self, conversation: Conversation) -> str:
        """
        Helper to format transcript text.

        Args:
            conversation: Conversation object

        Returns:
            Formatted transcript text with speaker names
        """
        text = ""
        for segment in conversation.transcript_segments:
            speaker_name = "Unknown"
            if segment.speaker:
                speaker_name = segment.speaker.friendly_name or segment.speaker.original_name
            text += f"{speaker_name}: {segment.text}\n"
        return text

    def _generate_embeddings(self, conversation: Conversation) -> None:
        """
        Generate embeddings for conversation and all its segments.

        Phase 6: Auto-embedding support.
        This is called automatically after successful transcription in HybridRAG mode.

        Args:
            conversation: Conversation object with transcript segments

        Raises:
            Exception: If embedding generation fails
        """
        logger.info(f"Generating embeddings for conversation {conversation.id}")

        # Generate conversation-level embedding from full transcript
        transcript_text = self._get_transcript_text(conversation)
        if transcript_text.strip():
            conversation_embedding = embedding_service.embed_text(transcript_text)
            if conversation_embedding:
                embedding_service.save_conversation_embedding(
                    db=self.db,
                    conversation_id=conversation.id,
                    embedding=conversation_embedding,
                    model_name="all-MiniLM-L6-v2"
                )
                logger.debug(f"Created conversation embedding for conversation {conversation.id}")

        # Generate segment-level embeddings
        for segment in conversation.transcript_segments:
            if segment.text and segment.text.strip():
                segment_embedding = embedding_service.embed_text(segment.text)
                if segment_embedding:
                    embedding_service.save_segment_embedding(
                        db=self.db,
                        segment_id=segment.id,
                        embedding=segment_embedding,
                        model_name="all-MiniLM-L6-v2"
                    )
                    logger.debug(f"Created segment embedding for segment {segment.id}")

        self.db.commit()
        logger.info(f"Successfully generated embeddings for conversation {conversation.id}")
