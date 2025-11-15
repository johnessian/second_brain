# Backend Modular Refactoring Plan

**Date:** 2025-10-30
**Status:** Draft
**Project:** 16-transcripter
**Scope:** Transform monolithic main.py (1,274 lines) into modular layered architecture

---

## Executive Summary

This refactoring plan transforms the current monolithic FastAPI backend structure into a clean, maintainable modular architecture following the patterns from `backend-dev-guidelines`. The plan prioritizes **backward compatibility** and **zero downtime** through incremental phases with comprehensive testing at each step.

**Key Metrics:**
- Current: 1,274 lines in single file (main.py)
- Target: ~150 lines in main.py, logic distributed across 15+ focused modules
- Estimated effort: 16-24 hours over 4-6 phases
- Risk level: Low (with proper testing)

---

## Current State Analysis

### File Structure

```
backend/
├── main.py              # 1,274 lines - ALL routes and business logic
├── models.py            # 66 lines - SQLAlchemy models (GOOD)
├── schemas.py           # 159 lines - Pydantic schemas (GOOD, needs split)
├── database.py          # 25 lines - DB setup (GOOD)
├── transcription.py     # 178 lines - WhisperX integration (GOOD)
├── summarization.py     # 178 lines - OpenAI integration (GOOD)
├── google_drive.py      # Google Drive API (GOOD)
├── prompts.py           # Prompt templates (GOOD)
└── migrations/          # Alembic migrations (GOOD)
```

### API Endpoint Inventory

**Total: 24 endpoints across 6 domains**

#### Conversation Management (7 endpoints)
- `GET /conversations/` - List conversations
- `GET /conversations/{id}` - Get conversation detail
- `POST /conversations/upload_audio` - Upload audio file
- `POST /conversations/upload_audio_url` - Upload from URL
- `POST /conversations/upload_youtube` - Upload YouTube video
- `POST /conversations/{id}/regenerate` - Regenerate transcription
- `DELETE /conversations/{id}` - Delete conversation

#### Speaker Management (3 endpoints)
- `POST /conversations/{id}/rename_speaker` - Rename speaker (deprecated)
- `PUT /conversations/{id}/speakers` - Rename speaker (current)
- `DELETE /conversations/{id}/speakers/{speaker_id}` - Delete speaker
- `POST /conversations/{id}/speakers/{source_id}/merge` - Merge speakers

#### Segment Management (2 endpoints)
- `POST /conversations/{id}/segments/{segment_id}/reassign` - Reassign segment
- `DELETE /conversations/{id}/segments/{segment_id}` - Delete segment

#### Summarization (3 endpoints)
- `POST /conversations/{id}/summarize` - Generate summary
- `POST /conversations/{id}/regenerate_title` - Regenerate title
- `POST /conversations/{id}/regenerate_summary` - Regenerate summary

#### Tag Management (6 endpoints)
- `GET /tags` - Get all tags
- `POST /tags/` - Create tag
- `PATCH /tags/{id}` - Update tag
- `DELETE /tags/{id}` - Delete tag
- `GET /conversations/{id}/tags` - Get conversation tags
- `POST /conversations/{id}/tags` - Assign tags
- `DELETE /conversations/{id}/tags/{tag_id}` - Remove tag
- `GET /tags/{id}/conversations` - Get conversations by tag

#### Google Drive (1 endpoint)
- `POST /conversations/{id}/save-to-gdrive` - Save to Google Drive

---

## Identified Issues and Technical Debt

### Critical Issues (Must Fix)

1. **Massive Route Handler (1,274 lines)**
   - Violates Single Responsibility Principle
   - Difficult to maintain and test
   - High risk for merge conflicts
   - Code duplication across handlers

2. **Business Logic in Route Handlers**
   - Direct database queries in endpoints (lines 76, 82, etc.)
   - Complex transcription logic mixed with HTTP handling (lines 158-242)
   - Title/summary generation embedded in upload flow
   - No separation of concerns

3. **Code Duplication**
   - Transcription processing duplicated 3x (upload_audio, upload_audio_url, upload_youtube)
   - Speaker creation logic repeated (lines 170-195, 306-318, 438-448)
   - Title generation duplicated (lines 214-227, 332-345, 463-476)
   - Transaction handling patterns repeated

4. **Error Handling Inconsistencies**
   - Some endpoints rollback on error, others don't
   - Inconsistent error messages
   - No centralized exception handling
   - Mix of logging approaches

5. **Testing Challenges**
   - Cannot test business logic without HTTP layer
   - No unit tests for individual operations
   - Difficult to mock dependencies

### Major Issues (Should Fix)

6. **Tight Coupling**
   - Route handlers directly import transcription/summarization modules
   - Hard to replace implementations
   - Difficult to add features like queuing or async processing

7. **Schema Organization**
   - All schemas in single 159-line file
   - Mixed concerns (Tag, Speaker, Conversation, etc.)

8. **Configuration Management**
   - Environment variables accessed directly throughout
   - No centralized configuration
   - Hard to test with different configs

9. **Transaction Management**
   - Manual commit/rollback scattered throughout
   - Inconsistent flush() usage
   - No context managers for DB operations

### Minor Issues (Nice to Have)

10. **Missing Abstractions**
    - No repository layer for complex queries
    - Could benefit from query builders
    - No caching strategy

11. **Async/Sync Mix**
    - Some endpoints async (upload_audio_url, upload_youtube)
    - Others sync (upload_audio)
    - Inconsistent patterns

12. **Documentation**
    - Limited docstrings
    - No API documentation generation
    - Missing type hints in places

---

## Proposed Target Architecture

### Directory Structure

```
backend/
├── main.py                          # ~150 lines - App init, middleware, router registration
├── config.py                        # NEW - Centralized configuration
├── dependencies.py                  # NEW - FastAPI dependencies
├── database.py                      # Existing - DB setup
│
├── models/                          # NEW - Split models by domain
│   ├── __init__.py
│   ├── conversation.py
│   ├── speaker.py
│   ├── tag.py
│   └── segment.py
│
├── schemas/                         # REFACTORED - Split by domain
│   ├── __init__.py
│   ├── conversation.py
│   ├── speaker.py
│   ├── tag.py
│   ├── segment.py
│   └── common.py
│
├── routers/                         # NEW - Route definitions
│   ├── __init__.py
│   ├── conversations.py             # Conversation CRUD + upload endpoints
│   ├── speakers.py                  # Speaker management
│   ├── segments.py                  # Segment operations
│   ├── tags.py                      # Tag management
│   └── google_drive.py              # Google Drive integration
│
├── services/                        # NEW - Business logic
│   ├── __init__.py
│   ├── conversation_service.py      # Conversation operations
│   ├── speaker_service.py           # Speaker operations
│   ├── segment_service.py           # Segment operations
│   ├── tag_service.py               # Tag operations
│   ├── transcription_service.py     # Wraps transcription.py
│   ├── summarization_service.py     # Wraps summarization.py
│   └── file_service.py              # File upload/download/cleanup
│
├── repositories/                    # NEW (Optional) - Complex queries
│   ├── __init__.py
│   └── conversation_repository.py
│
├── utils/                           # NEW - Utilities
│   ├── __init__.py
│   ├── exceptions.py                # Custom exceptions
│   ├── logger.py                    # Logging configuration
│   └── helpers.py                   # Shared helpers
│
├── middleware/                      # NEW - Middleware
│   ├── __init__.py
│   └── error_handler.py
│
├── tests/                           # NEW - Comprehensive tests
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_routers/
│   │   ├── test_conversations.py
│   │   ├── test_speakers.py
│   │   └── test_tags.py
│   └── test_services/
│       ├── test_conversation_service.py
│       └── test_speaker_service.py
│
├── transcription.py                 # KEEP AS-IS
├── summarization.py                 # KEEP AS-IS
├── google_drive.py                  # KEEP AS-IS
├── prompts.py                       # KEEP AS-IS
└── migrations/                      # KEEP AS-IS
```

### Architectural Layers

```
┌─────────────────────────────────────────────┐
│         HTTP Request (Frontend)              │
└─────────────────────┬───────────────────────┘
                      │
┌─────────────────────▼───────────────────────┐
│  Routers (conversations.py, speakers.py)     │
│  - Route definitions                         │
│  - Request/response validation               │
│  - Thin layer (~10-20 lines per endpoint)    │
└─────────────────────┬───────────────────────┘
                      │
┌─────────────────────▼───────────────────────┐
│  Services (conversation_service.py)          │
│  - Business logic                            │
│  - Orchestration                             │
│  - Transaction management                    │
│  - Error handling                            │
└─────────────────────┬───────────────────────┘
                      │
┌─────────────────────▼───────────────────────┐
│  External Services (transcription.py)        │
│  - WhisperX integration                      │
│  - OpenAI summarization                      │
│  - Google Drive API                          │
└─────────────────────┬───────────────────────┘
                      │
┌─────────────────────▼───────────────────────┐
│  Database (SQLAlchemy ORM)                   │
│  - Models                                    │
│  - Queries                                   │
└─────────────────────────────────────────────┘
```

---

## Refactoring Plan - Detailed Phases

### Phase 0: Preparation (2 hours)

**Goal:** Set up infrastructure for safe refactoring

**Tasks:**

1. **Create backup and feature branch**
   ```bash
   git checkout -b refactor/modular-architecture
   git tag pre-refactor-backup
   ```

2. **Set up test infrastructure**
   - Create `backend/tests/` directory
   - Install pytest, pytest-asyncio
   - Create `conftest.py` with test database fixture
   - Write baseline integration tests for ALL existing endpoints

3. **Create directory structure**
   ```bash
   mkdir -p backend/{routers,services,repositories,schemas,utils,middleware,tests}
   touch backend/{routers,services,repositories,schemas,utils,middleware,tests}/__init__.py
   ```

4. **Create configuration module**
   - Extract all environment variable access to `config.py`
   - Use Pydantic BaseSettings
   - Keep backward compatibility

**Acceptance Criteria:**
- ✅ All existing tests pass
- ✅ Application runs without changes
- ✅ Git branch created with backup tag

**Rollback Strategy:**
- `git reset --hard pre-refactor-backup`

---

### Phase 1: Extract Configuration & Dependencies (2 hours)

**Goal:** Centralize configuration and create dependency injection infrastructure

#### Step 1.1: Create config.py

**File:** `backend/config.py`

```python
from pydantic_settings import BaseSettings
from typing import Optional
from pathlib import Path

class Settings(BaseSettings):
    """Application configuration from environment variables."""

    # Database
    DATABASE_URL: str

    # API Keys
    HF_TOKEN: str
    OPENAI_API_KEY: str

    # OpenAI Configuration
    SUMMARY_MODEL: str = "gpt-3.5-turbo"
    MAX_SUMMARY_TOKENS: int = 150

    # WhisperX Configuration
    WHISPER_MODEL_SIZE: str = "base"
    COMPUTE_TYPE: str = "int8"
    WHISPER_BATCH_SIZE: int = 16

    # Google Drive
    GOOGLE_CREDENTIALS_FILE: Optional[str] = None

    # Application
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    UPLOAD_DIRECTORY: Path = Path(__file__).parent / "uploads"

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost"]

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
```

#### Step 1.2: Create dependencies.py

**File:** `backend/dependencies.py`

```python
from sqlalchemy.orm import Session
from typing import Generator
from .database import SessionLocal
from .config import settings

def get_db() -> Generator[Session, None, None]:
    """Database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_settings():
    """Configuration dependency."""
    return settings
```

#### Step 1.3: Update main.py to use new config

**Changes to main.py:**
```python
from .config import settings
from .dependencies import get_db

# Replace direct get_db definition
# Remove: def get_db(): ...

# Update CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Update UPLOAD_DIRECTORY
UPLOAD_DIRECTORY = settings.UPLOAD_DIRECTORY
```

**Testing:**
```bash
# Run all existing endpoints
pytest backend/tests/ -v
# Manual smoke test
curl http://localhost:8000/conversations/
```

**Acceptance Criteria:**
- ✅ All environment variables centralized
- ✅ All tests pass
- ✅ Application behaves identically
- ✅ No changes to API responses

**Rollback Strategy:**
- Revert `main.py` changes
- Delete `config.py` and `dependencies.py`

---

### Phase 2: Extract and Organize Schemas (2 hours)

**Goal:** Split monolithic schemas.py into domain-specific modules

#### Step 2.1: Create schema modules

**File:** `backend/schemas/common.py`
```python
from pydantic import BaseModel

class DeleteResponse(BaseModel):
    """Response model for delete operations"""
    success: bool
    message: str
```

**File:** `backend/schemas/speaker.py`
```python
from pydantic import BaseModel
from typing import Optional

class SpeakerBase(BaseModel):
    original_name: str
    friendly_name: Optional[str] = None

class SpeakerCreate(SpeakerBase):
    pass

class Speaker(SpeakerBase):
    id: int
    conversation_id: int

    class Config:
        from_attributes = True

class SpeakerRenameRequest(BaseModel):
    original_name: str
    friendly_name: str

class SpeakerMergeRequest(BaseModel):
    target_speaker_id: int
```

**File:** `backend/schemas/segment.py`
```python
from pydantic import BaseModel

class TranscriptSegmentBase(BaseModel):
    text: str
    start_time: str
    end_time: str

class TranscriptSegmentCreate(TranscriptSegmentBase):
    speaker_original_name: str

class TranscriptSegment(TranscriptSegmentBase):
    id: int
    speaker_id: int
    conversation_id: int

    class Config:
        from_attributes = True

class SegmentReassign(BaseModel):
    """Schema for reassigning a transcript segment to a different speaker"""
    speaker_id: int
```

**File:** `backend/schemas/tag.py`
```python
from pydantic import BaseModel
from typing import Optional

class TagBase(BaseModel):
    name: str

class TagCreate(TagBase):
    name: str
    parent_id: Optional[int] = None

    class Config:
        from_attributes = True

class TagUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None

    class Config:
        from_attributes = True

class Tag(TagBase):
    id: int
    parent_id: Optional[int] = None
    is_special: bool

    class Config:
        from_attributes = True

class TagAssignment(BaseModel):
    tag_ids: list[int]

class TagAssignmentRequest(BaseModel):
    tag_names: list[str]

class TagAssignmentResponse(BaseModel):
    conversation_id: int
    tags: list[Tag]
```

**File:** `backend/schemas/conversation.py`
```python
from pydantic import BaseModel
import datetime
from typing import Optional, List
from .speaker import Speaker
from .segment import TranscriptSegment
from .tag import Tag

class ConversationBase(BaseModel):
    title: Optional[str] = None
    original_filename: Optional[str] = None
    file_path: Optional[str] = None

class ConversationCreate(ConversationBase):
    pass

class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None

class Conversation(ConversationBase):
    id: int
    summary: Optional[str] = None
    created_at: datetime.datetime
    speakers: List[Speaker] = []
    transcript_segments: List[TranscriptSegment] = []
    tags: List[Tag] = []

    class Config:
        from_attributes = True

class ConversationWithTags(ConversationBase):
    id: int
    tags: list[Tag]

    class Config:
        from_attributes = True

class ConversationUploadResponse(BaseModel):
    id: int
    title: Optional[str] = None
    original_filename: Optional[str]
    file_path: Optional[str]

    class Config:
        from_attributes = True

class AudioUrlUpload(BaseModel):
    url: str
    language: Optional[str] = None

class YouTubeUrlUpload(BaseModel):
    url: str
    language: Optional[str] = None

class SaveToGoogleDriveRequest(BaseModel):
    """Request model for saving transcript to Google Drive"""
    date: str  # Format: YYYY-MM-DD
    time: str  # Format: HH:MM

class SaveToGoogleDriveResponse(BaseModel):
    """Response model for Google Drive save operation"""
    success: bool
    message: str
    file_id: Optional[str] = None
    web_link: Optional[str] = None
```

**File:** `backend/schemas/__init__.py`
```python
# Re-export all schemas for backward compatibility
from .common import *
from .speaker import *
from .segment import *
from .tag import *
from .conversation import *
```

#### Step 2.2: Update imports in main.py

**Changes:**
```python
# Before:
from . import models, database, schemas

# After:
from . import models, database
from . import schemas  # This still works due to __init__.py re-exports
# OR explicitly:
from .schemas import (
    Conversation, ConversationCreate, Speaker, Tag,
    SpeakerRenameRequest, DeleteResponse, etc.
)
```

**Testing:**
```bash
pytest backend/tests/ -v
# Verify all Pydantic validation still works
```

**Acceptance Criteria:**
- ✅ All schemas moved to domain modules
- ✅ Backward compatibility maintained via __init__.py
- ✅ All imports work
- ✅ All tests pass

**Rollback Strategy:**
- Revert main.py imports
- Delete schemas/ directory
- Restore original schemas.py

---

### Phase 3: Create Service Layer (6 hours)

**Goal:** Extract business logic from route handlers into service classes

This is the most critical phase. We'll create services incrementally, testing each one.

#### Step 3.1: Create File Service (1 hour)

**File:** `backend/services/file_service.py`

```python
from pathlib import Path
from typing import Optional
import shutil
import os
import logging

logger = logging.getLogger(__name__)

class FileService:
    """Handles file operations for uploads and downloads."""

    def __init__(self, upload_directory: Path):
        self.upload_directory = upload_directory
        self.upload_directory.mkdir(parents=True, exist_ok=True)

    def save_upload(self, filename: str, file_content) -> Path:
        """
        Save uploaded file with unique filename.

        Args:
            filename: Original filename
            file_content: File object to save

        Returns:
            Path to saved file
        """
        safe_filename = filename.replace(" ", "_")
        file_location = self.upload_directory / safe_filename

        # Handle duplicate filenames
        if file_location.exists():
            counter = 1
            base, ext = os.path.splitext(safe_filename)
            while file_location.exists():
                safe_filename = f"{base}_{counter}{ext}"
                file_location = self.upload_directory / safe_filename
                counter += 1

        try:
            with file_location.open("wb") as buffer:
                shutil.copyfileobj(file_content, buffer)
            logger.info(f"Saved file: {file_location}")
            return file_location
        except Exception as e:
            if file_location.exists():
                file_location.unlink()
            logger.error(f"Failed to save file: {e}")
            raise

    def delete_file(self, file_path: str) -> bool:
        """Delete a file if it exists."""
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Deleted file: {file_path}")
                return True
        except Exception as e:
            logger.error(f"Error deleting file {file_path}: {e}")
        return False
```

#### Step 3.2: Create Speaker Service (1 hour)

**File:** `backend/services/speaker_service.py`

```python
from sqlalchemy.orm import Session
from typing import Optional
import logging
from ..models import Speaker, TranscriptSegment

logger = logging.getLogger(__name__)

class SpeakerService:
    """Business logic for speaker management."""

    def __init__(self, db: Session):
        self.db = db

    def rename_speaker(
        self,
        conversation_id: int,
        original_name: str,
        friendly_name: str
    ) -> Optional[Speaker]:
        """
        Rename a speaker's friendly name.

        Args:
            conversation_id: ID of the conversation
            original_name: Original speaker name from diarization
            friendly_name: New friendly name

        Returns:
            Updated Speaker object or None if not found
        """
        speaker = self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id,
            Speaker.original_name == original_name
        ).first()

        if not speaker:
            return None

        speaker.friendly_name = friendly_name
        self.db.commit()
        self.db.refresh(speaker)

        logger.info(f"Renamed speaker '{original_name}' to '{friendly_name}' in conversation {conversation_id}")
        return speaker

    def delete_speaker(
        self,
        conversation_id: int,
        speaker_id: int
    ) -> bool:
        """
        Delete a speaker and all their segments.

        Args:
            conversation_id: ID of the conversation
            speaker_id: ID of the speaker to delete

        Returns:
            True if deleted, False if not found
        """
        speaker = self.db.query(Speaker).filter(
            Speaker.id == speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not speaker:
            return False

        # Delete all segments
        self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == speaker_id
        ).delete()

        # Delete speaker
        self.db.delete(speaker)
        self.db.commit()

        logger.info(f"Deleted speaker {speaker_id} and their segments from conversation {conversation_id}")
        return True

    def merge_speakers(
        self,
        conversation_id: int,
        source_speaker_id: int,
        target_speaker_id: int
    ) -> bool:
        """
        Merge source speaker into target speaker.

        All segments from source speaker are reassigned to target speaker,
        then source speaker is deleted.

        Args:
            conversation_id: ID of the conversation
            source_speaker_id: Speaker to merge from (will be deleted)
            target_speaker_id: Speaker to merge into (will remain)

        Returns:
            True if successful, False if speakers not found
        """
        source = self.db.query(Speaker).filter(
            Speaker.id == source_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        target = self.db.query(Speaker).filter(
            Speaker.id == target_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not source or not target:
            return False

        # Reassign all segments
        updated_count = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.speaker_id == source_speaker_id,
            TranscriptSegment.conversation_id == conversation_id
        ).update(
            {"speaker_id": target_speaker_id},
            synchronize_session=False
        )

        # Delete source speaker
        self.db.delete(source)
        self.db.commit()

        logger.info(f"Merged speaker {source_speaker_id} into {target_speaker_id} ({updated_count} segments)")
        return True

    def get_or_create_speaker(
        self,
        conversation_id: int,
        speaker_name: str,
        cache: dict
    ) -> Speaker:
        """
        Get existing speaker or create new one.
        Uses cache to avoid duplicate queries.

        Args:
            conversation_id: ID of the conversation
            speaker_name: Original speaker name
            cache: Dictionary to cache speakers by name

        Returns:
            Speaker object
        """
        if speaker_name in cache:
            return cache[speaker_name]

        existing = self.db.query(Speaker).filter(
            Speaker.conversation_id == conversation_id,
            Speaker.original_name == speaker_name
        ).first()

        if existing:
            cache[speaker_name] = existing
            return existing

        new_speaker = Speaker(
            original_name=speaker_name,
            friendly_name=speaker_name,
            conversation_id=conversation_id
        )
        self.db.add(new_speaker)
        cache[speaker_name] = new_speaker

        return new_speaker
```

#### Step 3.3: Create Segment Service (30 min)

**File:** `backend/services/segment_service.py`

```python
from sqlalchemy.orm import Session
from typing import Optional
import logging
from ..models import TranscriptSegment, Speaker

logger = logging.getLogger(__name__)

class SegmentService:
    """Business logic for transcript segment operations."""

    def __init__(self, db: Session):
        self.db = db

    def reassign_segment(
        self,
        conversation_id: int,
        segment_id: int,
        new_speaker_id: int
    ) -> Optional[TranscriptSegment]:
        """
        Reassign a segment to a different speaker.

        Args:
            conversation_id: ID of the conversation
            segment_id: ID of the segment to reassign
            new_speaker_id: ID of the target speaker

        Returns:
            Updated segment or None if not found
        """
        # Verify segment exists
        segment = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment_id,
            TranscriptSegment.conversation_id == conversation_id
        ).first()

        if not segment:
            return None

        # Verify target speaker exists
        speaker = self.db.query(Speaker).filter(
            Speaker.id == new_speaker_id,
            Speaker.conversation_id == conversation_id
        ).first()

        if not speaker:
            return None

        segment.speaker_id = new_speaker_id
        self.db.commit()
        self.db.refresh(segment)

        logger.info(f"Reassigned segment {segment_id} to speaker {new_speaker_id}")
        return segment

    def delete_segment(
        self,
        conversation_id: int,
        segment_id: int
    ) -> bool:
        """
        Delete a transcript segment.

        Args:
            conversation_id: ID of the conversation
            segment_id: ID of the segment to delete

        Returns:
            True if deleted, False if not found
        """
        segment = self.db.query(TranscriptSegment).filter(
            TranscriptSegment.id == segment_id,
            TranscriptSegment.conversation_id == conversation_id
        ).first()

        if not segment:
            return False

        self.db.delete(segment)
        self.db.commit()

        logger.info(f"Deleted segment {segment_id} from conversation {conversation_id}")
        return True
```

#### Step 3.4: Create Conversation Service (2.5 hours)

**File:** `backend/services/conversation_service.py`

```python
from sqlalchemy.orm import Session
from typing import Optional, List
from pathlib import Path
import logging
import aiohttp
import uuid
import yt_dlp

from ..models import Conversation, Speaker, TranscriptSegment
from ..schemas.conversation import ConversationCreate
from .. import transcription, summarization
from .speaker_service import SpeakerService

logger = logging.getLogger(__name__)

class ConversationService:
    """Business logic for conversation management."""

    def __init__(self, db: Session):
        self.db = db
        self.speaker_service = SpeakerService(db)

    def get_by_id(self, conversation_id: int) -> Optional[Conversation]:
        """Get conversation with all relationships."""
        return self.db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()

    def get_all(self, skip: int = 0, limit: int = 100) -> List[Conversation]:
        """List all conversations with pagination."""
        return self.db.query(Conversation).order_by(
            Conversation.created_at.desc()
        ).offset(skip).limit(limit).all()

    def create_conversation(
        self,
        title: str,
        original_filename: str,
        file_path: str
    ) -> Conversation:
        """Create a new conversation record."""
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

        return True

    def generate_title(self, conversation: Conversation) -> Optional[str]:
        """Generate AI title for conversation."""
        transcript_text = self._get_transcript_text(conversation)

        try:
            title = summarization.generate_title(transcript_text)
            if title and title.strip():
                conversation.title = title
                self.db.commit()
                self.db.refresh(conversation)
                logger.info(f"Generated title for conversation {conversation.id}: {title}")
                return title
        except Exception as e:
            logger.error(f"Error generating title: {e}", exc_info=True)

        return None

    def generate_summary(self, conversation: Conversation) -> Optional[str]:
        """Generate AI summary for conversation."""
        if not conversation.transcript_segments:
            logger.warning(f"Cannot summarize conversation {conversation.id} - no segments")
            return None

        transcript_text = self._get_transcript_text(conversation)

        try:
            summary = summarization.generate_summary(transcript_text)
            if summary:
                conversation.summary = summary
                self.db.commit()
                self.db.refresh(conversation)
                logger.info(f"Generated summary for conversation {conversation.id}")
                return summary
        except Exception as e:
            logger.error(f"Error generating summary: {e}", exc_info=True)

        return None

    def regenerate_transcription(
        self,
        conversation_id: int,
        language: Optional[str] = None
    ) -> Optional[Conversation]:
        """Regenerate transcription for existing conversation."""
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
        """Download audio from URL and transcribe."""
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
        """Download YouTube video audio and transcribe."""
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
        """Delete conversation and associated file."""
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

    def _get_transcript_text(self, conversation: Conversation) -> str:
        """Helper to format transcript text."""
        text = ""
        for segment in conversation.transcript_segments:
            speaker_name = "Unknown"
            if segment.speaker:
                speaker_name = segment.speaker.friendly_name or segment.speaker.original_name
            text += f"{speaker_name}: {segment.text}\n"
        return text
```

#### Step 3.5: Create Tag Service (1 hour)

**File:** `backend/services/tag_service.py`

```python
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from typing import Optional, List
import logging
import re

from ..models import Tag, Conversation

logger = logging.getLogger(__name__)

class TagService:
    """Business logic for tag management."""

    def __init__(self, db: Session):
        self.db = db

    def get_all(self) -> List[Tag]:
        """Get all tags."""
        return self.db.query(Tag).all()

    def get_by_id(self, tag_id: int) -> Optional[Tag]:
        """Get tag by ID."""
        return self.db.query(Tag).get(tag_id)

    def create_tag(
        self,
        name: str,
        parent_id: Optional[int] = None
    ) -> Optional[Tag]:
        """
        Create a new tag.

        Args:
            name: Tag name (alphanumeric, dashes, underscores)
            parent_id: Optional parent tag ID

        Returns:
            Created tag or None if validation fails
        """
        # Validate name
        if not re.match(r'^[A-Za-z0-9_-]+$', name):
            logger.warning(f"Invalid tag name: {name}")
            return None

        # Prevent creating special tags
        if name in ["Root", "Uncategorized"]:
            logger.warning(f"Cannot create special tag: {name}")
            return None

        # Default to Root if no parent specified
        if parent_id is None:
            root = self.db.query(Tag).filter(
                Tag.name == "Root",
                Tag.parent_id == None
            ).first()
            if root:
                parent_id = root.id

        tag = Tag(name=name, parent_id=parent_id)
        self.db.add(tag)

        try:
            self.db.commit()
            self.db.refresh(tag)
            logger.info(f"Created tag: {name} (ID: {tag.id})")
            return tag
        except IntegrityError:
            self.db.rollback()
            logger.warning(f"Tag already exists: {name}")
            return None

    def update_tag(
        self,
        tag_id: int,
        name: Optional[str] = None,
        parent_id: Optional[int] = None
    ) -> Optional[Tag]:
        """Update tag name or parent."""
        tag = self.get_by_id(tag_id)

        if not tag:
            return None

        if tag.is_special:
            logger.warning(f"Cannot modify special tag: {tag.name}")
            return None

        if name:
            if not re.match(r'^[A-Za-z0-9_-]+$', name):
                logger.warning(f"Invalid tag name: {name}")
                return None
            tag.name = name

        if parent_id is not None:
            tag.parent_id = parent_id

        try:
            self.db.commit()
            self.db.refresh(tag)
            logger.info(f"Updated tag {tag_id}")
            return tag
        except IntegrityError:
            self.db.rollback()
            logger.warning(f"Tag name already exists at this level")
            return None

    def delete_tag(self, tag_id: int) -> bool:
        """Delete tag if it has no children or conversations."""
        tag = self.get_by_id(tag_id)

        if not tag:
            return False

        if tag.is_special:
            logger.warning(f"Cannot delete special tag: {tag.name}")
            return False

        if tag.children:
            logger.warning(f"Cannot delete tag with children: {tag.name}")
            return False

        if tag.conversations:
            logger.warning(f"Cannot delete tag with conversations: {tag.name}")
            return False

        self.db.delete(tag)
        self.db.commit()

        logger.info(f"Deleted tag {tag_id}")
        return True

    def assign_tags_to_conversation(
        self,
        conversation_id: int,
        tag_names: List[str]
    ) -> Optional[List[Tag]]:
        """
        Assign tags to conversation by name.
        Creates tags if they don't exist.
        """
        conversation = self.db.query(Conversation).get(conversation_id)

        if not conversation:
            return None

        # Get Root tag
        root = self.db.query(Tag).filter(
            Tag.name == "Root",
            Tag.parent_id == None
        ).first()

        if not root:
            logger.error("Root tag not found")
            return None

        # Find or create tags
        tags = []
        for name in tag_names:
            if name in ["Root", "Uncategorized"]:
                continue

            tag = self.db.query(Tag).filter(Tag.name == name).first()

            if not tag:
                tag = Tag(name=name, parent_id=root.id)
                self.db.add(tag)
                try:
                    self.db.commit()
                    self.db.refresh(tag)
                except IntegrityError:
                    self.db.rollback()
                    tag = self.db.query(Tag).filter(
                        Tag.name == name,
                        Tag.parent_id == root.id
                    ).first()

            tags.append(tag)

        # Remove Uncategorized if present
        uncategorized = self.db.query(Tag).filter(
            Tag.name == "Uncategorized"
        ).first()

        if uncategorized and uncategorized in conversation.tags:
            conversation.tags.remove(uncategorized)

        # Assign tags
        conversation.tags = tags if tags else [uncategorized]
        self.db.commit()
        self.db.refresh(conversation)

        logger.info(f"Assigned {len(tags)} tags to conversation {conversation_id}")
        return [t for t in conversation.tags if t.name != "Uncategorized"]

    def remove_tag_from_conversation(
        self,
        conversation_id: int,
        tag_id: int
    ) -> Optional[List[Tag]]:
        """Remove tag from conversation."""
        conversation = self.db.query(Conversation).get(conversation_id)
        tag = self.get_by_id(tag_id)

        if not conversation or not tag:
            return None

        if tag in conversation.tags:
            conversation.tags.remove(tag)

        # Always keep at least one tag
        if not conversation.tags:
            uncategorized = self.db.query(Tag).filter(
                Tag.name == "Uncategorized"
            ).first()
            if uncategorized:
                conversation.tags.append(uncategorized)

        self.db.commit()
        self.db.refresh(conversation)

        logger.info(f"Removed tag {tag_id} from conversation {conversation_id}")
        return [t for t in conversation.tags if t.name != "Uncategorized"]

    def get_conversations_by_tag(self, tag_id: int) -> Optional[List[Conversation]]:
        """Get all conversations with a specific tag."""
        tag = self.get_by_id(tag_id)

        if not tag:
            return None

        return tag.conversations
```

**Testing after Phase 3:**
```bash
# Create unit tests for each service
pytest backend/tests/test_services/ -v

# Run integration tests
pytest backend/tests/test_routers/ -v

# Manual smoke tests
curl http://localhost:8000/conversations/
```

**Acceptance Criteria:**
- ✅ All services created and tested
- ✅ Business logic extracted from route handlers
- ✅ Services can be tested independently
- ✅ All existing tests still pass

**Rollback Strategy:**
- Delete `backend/services/` directory
- Revert any main.py changes

---

### Phase 4: Create Routers (4 hours)

**Goal:** Extract route definitions from main.py into domain-specific routers

#### Step 4.1: Create Conversations Router (2 hours)

**File:** `backend/routers/conversations.py`

```python
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from typing import Optional, List

from ..dependencies import get_db, get_settings
from ..schemas.conversation import (
    Conversation, AudioUrlUpload, YouTubeUrlUpload,
    SaveToGoogleDriveRequest, SaveToGoogleDriveResponse
)
from ..services.conversation_service import ConversationService
from ..services.file_service import FileService
from .. import google_drive

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"]
)

@router.get("/", response_model=List[Conversation])
def list_conversations(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Retrieve a list of conversations."""
    service = ConversationService(db)
    return service.get_all(skip=skip, limit=limit)

@router.get("/{conversation_id}", response_model=Conversation)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Retrieve details for a specific conversation."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found"
        )

    return conversation

@router.post("/upload_audio", response_model=Conversation)
def upload_audio(
    file: UploadFile = File(...),
    language: Optional[str] = None,
    db: Session = Depends(get_db),
    settings = Depends(get_settings)
):
    """
    Upload an audio file for transcription.

    Args:
        file: The audio file to transcribe
        language: Optional language code (en, ro, cs)
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No filename provided"
        )

    # Validate language
    if language and language not in ['en', 'ro', 'cs']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported language code. Use 'en', 'ro', or 'cs'."
        )

    # Save file
    file_service = FileService(settings.UPLOAD_DIRECTORY)
    try:
        file_path = file_service.save_upload(file.filename, file.file)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not save file: {e}"
        )
    finally:
        file.file.close()

    # Create conversation
    conversation_service = ConversationService(db)
    conversation = conversation_service.create_conversation(
        title="Untitled Conversation",
        original_filename=file.filename,
        file_path=str(file_path)
    )

    # Process transcription
    try:
        if not conversation_service.process_transcription(conversation, language):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Transcription failed"
            )

        # Generate title
        conversation_service.generate_title(conversation)

    except Exception as e:
        # Cleanup on failure
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

    return conversation

@router.post("/upload_audio_url", response_model=Conversation)
async def upload_audio_url(
    audio_data: AudioUrlUpload,
    db: Session = Depends(get_db),
    settings = Depends(get_settings)
):
    """Upload an audio file from a URL for transcription."""
    # Validate language
    if audio_data.language and audio_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported language code"
        )

    service = ConversationService(db)
    conversation = await service.download_from_url(
        audio_data.url,
        settings.UPLOAD_DIRECTORY,
        audio_data.language
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download and transcribe URL"
        )

    return conversation

@router.post("/upload_youtube", response_model=Conversation)
async def upload_youtube(
    youtube_data: YouTubeUrlUpload,
    db: Session = Depends(get_db),
    settings = Depends(get_settings)
):
    """Upload a YouTube video URL for transcription."""
    # Validate language
    if youtube_data.language and youtube_data.language not in ['en', 'ro', 'cs']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported language code"
        )

    service = ConversationService(db)
    conversation = await service.download_from_youtube(
        youtube_data.url,
        settings.UPLOAD_DIRECTORY,
        youtube_data.language
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download and transcribe YouTube video"
        )

    return conversation

@router.post("/{conversation_id}/regenerate", response_model=Conversation)
def regenerate_transcription(
    conversation_id: int,
    language: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Regenerate the transcription for an existing conversation."""
    # Validate language
    if language and language not in ['en', 'ro', 'cs']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported language code"
        )

    service = ConversationService(db)
    conversation = service.regenerate_transcription(conversation_id, language)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found or transcription failed"
        )

    return conversation

@router.post("/{conversation_id}/summarize", response_model=Conversation)
def summarize_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Generate summary for conversation."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    if not conversation.transcript_segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot summarize conversation with no segments"
        )

    summary = service.generate_summary(conversation)

    if not summary:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Summary generation failed"
        )

    return conversation

@router.post("/{conversation_id}/regenerate_title", response_model=Conversation)
def regenerate_title(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Regenerate the title for a conversation."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    if not conversation.transcript_segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate title for conversation with no segments"
        )

    title = service.generate_title(conversation)

    if not title:
        # Use fallback title
        conversation.title = f"Conversation {conversation_id}"
        db.commit()

    return conversation

@router.post("/{conversation_id}/regenerate_summary", response_model=Conversation)
def regenerate_summary(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Regenerate the summary for a conversation."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    if not conversation.transcript_segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot generate summary for conversation with no segments"
        )

    summary = service.generate_summary(conversation)

    if not summary:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Summary generation failed"
        )

    return conversation

@router.delete("/{conversation_id}", response_model=dict)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Delete a conversation and its associated data."""
    service = ConversationService(db)
    success = service.delete_conversation(conversation_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return {
        "success": True,
        "message": f"Conversation {conversation_id} deleted successfully"
    }

@router.post("/{conversation_id}/save-to-gdrive", response_model=SaveToGoogleDriveResponse)
def save_to_google_drive(
    conversation_id: int,
    request_data: SaveToGoogleDriveRequest,
    db: Session = Depends(get_db)
):
    """Save conversation transcript to Google Drive in SRT format."""
    service = ConversationService(db)
    conversation = service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    if not conversation.transcript_segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation has no transcript segments"
        )

    try:
        # Helper functions
        def format_srt_time(seconds):
            total_seconds = float(seconds)
            hours = int(total_seconds // 3600)
            minutes = int((total_seconds % 3600) // 60)
            secs = int(total_seconds % 60)
            millis = int((total_seconds % 1) * 1000)
            return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

        # Generate SRT content
        sorted_segments = sorted(
            conversation.transcript_segments,
            key=lambda seg: float(seg.start_time)
        )

        srt_lines = []
        for index, segment in enumerate(sorted_segments, 1):
            start_time = format_srt_time(segment.start_time)
            end_time = format_srt_time(segment.end_time)
            speaker_name = "Unknown"
            if segment.speaker:
                speaker_name = segment.speaker.friendly_name or segment.speaker.original_name

            srt_lines.append(f"{index}")
            srt_lines.append(f"{start_time} --> {end_time}")
            srt_lines.append(f"{speaker_name}: {segment.text}")
            srt_lines.append("")

        srt_content = "\n".join(srt_lines)

        # Sanitize title for filename
        title = conversation.title or "Untitled"
        sanitized_title = "".join(
            c for c in title.replace(" ", "_").replace("/", "_")
            if c.isalnum() or c in "_.:-"
        )[:100]

        # Generate filename
        filename = f"{request_data.date}_{request_data.time}_{sanitized_title}.srt.txt"

        # Upload to Google Drive
        result = google_drive.upload_to_drive(
            filename,
            srt_content,
            mime_type='text/plain'
        )

        return SaveToGoogleDriveResponse(
            success=result['success'],
            message=result.get('error', f"Successfully saved as {filename}") if not result['success'] else f"Successfully saved as {filename}",
            file_id=result.get('file_id'),
            web_link=result.get('web_link')
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save to Google Drive: {str(e)}"
        )
```

#### Step 4.2: Create Speakers Router (30 min)

**File:** `backend/routers/speakers.py`

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..dependencies import get_db
from ..schemas.speaker import Speaker, SpeakerRenameRequest, SpeakerMergeRequest
from ..schemas.conversation import Conversation
from ..services.speaker_service import SpeakerService
from ..services.conversation_service import ConversationService

router = APIRouter(
    prefix="/conversations",
    tags=["speakers"]
)

@router.put("/{conversation_id}/speakers", response_model=Speaker)
def rename_speaker(
    conversation_id: int,
    speaker_rename: SpeakerRenameRequest,
    db: Session = Depends(get_db)
):
    """Rename a speaker's friendly name."""
    service = SpeakerService(db)
    speaker = service.rename_speaker(
        conversation_id,
        speaker_rename.original_name,
        speaker_rename.friendly_name
    )

    if not speaker:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Speaker '{speaker_rename.original_name}' not found"
        )

    return speaker

@router.delete("/{conversation_id}/speakers/{speaker_id}", response_model=Conversation)
def delete_speaker(
    conversation_id: int,
    speaker_id: int,
    db: Session = Depends(get_db)
):
    """Delete a speaker and their segments."""
    speaker_service = SpeakerService(db)
    success = speaker_service.delete_speaker(conversation_id, speaker_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Speaker not found"
        )

    # Return updated conversation
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    return conversation

@router.post("/{conversation_id}/speakers/{source_speaker_id}/merge", response_model=Conversation)
def merge_speakers(
    conversation_id: int,
    source_speaker_id: int,
    target_speaker_data: SpeakerMergeRequest,
    db: Session = Depends(get_db)
):
    """Merge one speaker into another."""
    speaker_service = SpeakerService(db)
    success = speaker_service.merge_speakers(
        conversation_id,
        source_speaker_id,
        target_speaker_data.target_speaker_id
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both speakers not found"
        )

    # Return updated conversation
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    return conversation
```

#### Step 4.3: Create Segments Router (30 min)

**File:** `backend/routers/segments.py`

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..dependencies import get_db
from ..schemas.segment import SegmentReassign
from ..schemas.conversation import Conversation
from ..services.segment_service import SegmentService
from ..services.conversation_service import ConversationService

router = APIRouter(
    prefix="/conversations",
    tags=["segments"]
)

@router.post("/{conversation_id}/segments/{segment_id}/reassign", response_model=Conversation)
def reassign_segment(
    conversation_id: int,
    segment_id: int,
    reassign_data: SegmentReassign,
    db: Session = Depends(get_db)
):
    """Reassign a transcript segment to a different speaker."""
    service = SegmentService(db)
    segment = service.reassign_segment(
        conversation_id,
        segment_id,
        reassign_data.speaker_id
    )

    if not segment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Segment or target speaker not found"
        )

    # Return updated conversation
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    return conversation

@router.delete("/{conversation_id}/segments/{segment_id}", response_model=Conversation)
def delete_segment(
    conversation_id: int,
    segment_id: int,
    db: Session = Depends(get_db)
):
    """Delete a transcript segment."""
    service = SegmentService(db)
    success = service.delete_segment(conversation_id, segment_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Segment not found"
        )

    # Return updated conversation
    conversation_service = ConversationService(db)
    conversation = conversation_service.get_by_id(conversation_id)

    return conversation
```

#### Step 4.4: Create Tags Router (1 hour)

**File:** `backend/routers/tags.py`

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..dependencies import get_db
from ..schemas.tag import Tag, TagCreate, TagUpdate, TagAssignmentRequest, TagAssignmentResponse
from ..schemas.conversation import ConversationWithTags
from ..services.tag_service import TagService

router = APIRouter(
    prefix="/tags",
    tags=["tags"]
)

@router.get("/", response_model=List[Tag])
def get_tags(db: Session = Depends(get_db)):
    """Get all tags with their data."""
    service = TagService(db)
    return service.get_all()

@router.post("/", response_model=Tag)
def create_tag(
    tag: TagCreate,
    db: Session = Depends(get_db)
):
    """Create a new tag."""
    service = TagService(db)
    created_tag = service.create_tag(tag.name, tag.parent_id)

    if not created_tag:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid tag name or tag already exists"
        )

    return created_tag

@router.patch("/{tag_id}", response_model=Tag)
def update_tag(
    tag_id: int,
    tag: TagUpdate,
    db: Session = Depends(get_db)
):
    """Update tag name or parent."""
    service = TagService(db)
    updated_tag = service.update_tag(tag_id, tag.name, tag.parent_id)

    if not updated_tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found or cannot be modified"
        )

    return updated_tag

@router.delete("/{tag_id}")
def delete_tag(
    tag_id: int,
    db: Session = Depends(get_db)
):
    """Delete a tag."""
    service = TagService(db)
    success = service.delete_tag(tag_id)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete tag (not found, is special, has children, or has conversations)"
        )

    return {"detail": "Tag deleted"}

@router.get("/{tag_id}/conversations", response_model=List[ConversationWithTags])
def get_conversations_by_tag(
    tag_id: int,
    db: Session = Depends(get_db)
):
    """Get all conversations with a specific tag."""
    service = TagService(db)
    conversations = service.get_conversations_by_tag(tag_id)

    if conversations is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found"
        )

    # Format response
    result = []
    for conv in conversations:
        tags = [t for t in conv.tags if t.name != "Uncategorized"]
        result.append(ConversationWithTags(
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

# Conversation-Tag endpoints
conversation_tags_router = APIRouter(
    prefix="/conversations",
    tags=["tags"]
)

@conversation_tags_router.get("/{conversation_id}/tags", response_model=List[Tag])
def get_conversation_tags(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Get tags for a conversation."""
    from ..models import Conversation

    conv = db.query(Conversation).get(conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return [t for t in conv.tags if t.name != "Uncategorized"]

@conversation_tags_router.post("/{conversation_id}/tags", response_model=TagAssignmentResponse)
def assign_tags_to_conversation(
    conversation_id: int,
    req: TagAssignmentRequest,
    db: Session = Depends(get_db)
):
    """Assign tags to a conversation."""
    service = TagService(db)
    tags = service.assign_tags_to_conversation(conversation_id, req.tag_names)

    if tags is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found"
        )

    return TagAssignmentResponse(
        conversation_id=conversation_id,
        tags=tags
    )

@conversation_tags_router.delete("/{conversation_id}/tags/{tag_id}", response_model=TagAssignmentResponse)
def remove_tag_from_conversation(
    conversation_id: int,
    tag_id: int,
    db: Session = Depends(get_db)
):
    """Remove a tag from a conversation."""
    service = TagService(db)
    tags = service.remove_tag_from_conversation(conversation_id, tag_id)

    if tags is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation or tag not found"
        )

    return TagAssignmentResponse(
        conversation_id=conversation_id,
        tags=tags
    )
```

#### Step 4.5: Update main.py to use routers

**File:** `backend/main.py` (NEW VERSION - ~150 lines)

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from . import models, database
from .config import settings
from . import transcription

# Import routers
from .routers import conversations, speakers, segments, tags

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables
models.Base.metadata.create_all(bind=database.engine)

# Initialize FastAPI app
app = FastAPI(
    title="Transcriber API",
    description="API for managing audio transcriptions, summaries, and searches.",
    version="0.1.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup event: preload models
@app.on_event("startup")
def startup_event():
    logger.info("Attempting to preload transcription models...")
    if not transcription.load_models():
        logger.warning("Transcription models failed to load at startup.")
    else:
        logger.info("Transcription models loaded successfully.")

# Root endpoint
@app.get("/")
def read_root():
    return {"message": "Welcome to the Transcriber API"}

# Include routers
app.include_router(conversations.router)
app.include_router(speakers.router)
app.include_router(segments.router)
app.include_router(tags.router)
app.include_router(tags.conversation_tags_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
```

**Testing after Phase 4:**
```bash
# Run all tests
pytest backend/tests/ -v

# Test each router individually
curl http://localhost:8000/conversations/
curl http://localhost:8000/tags/

# Frontend smoke test
npm start
# Verify all features work in UI
```

**Acceptance Criteria:**
- ✅ All routes moved to domain routers
- ✅ main.py reduced to ~150 lines
- ✅ All API endpoints work identically
- ✅ Frontend functions without changes
- ✅ All tests pass

**Rollback Strategy:**
- Delete `backend/routers/` directory
- Restore original main.py from backup

---

### Phase 5: Add Error Handling & Middleware (2 hours)

**Goal:** Centralize error handling and add middleware for consistency

#### Step 5.1: Create custom exceptions

**File:** `backend/utils/exceptions.py`

```python
from fastapi import HTTPException, status

class ConversationNotFoundError(HTTPException):
    def __init__(self, conversation_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found"
        )

class SpeakerNotFoundError(HTTPException):
    def __init__(self, speaker_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Speaker {speaker_id} not found"
        )

class TranscriptionError(HTTPException):
    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transcription failed: {message}"
        )

class TagValidationError(HTTPException):
    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tag validation error: {message}"
        )
```

#### Step 5.2: Create error handler middleware

**File:** `backend/middleware/error_handler.py`

```python
from fastapi import Request, status
from fastapi.responses import JSONResponse
import logging

logger = logging.getLogger(__name__)

async def global_exception_handler(request: Request, exc: Exception):
    """Catch unhandled exceptions."""
    logger.error(f"Unhandled error: {exc}", exc_info=True)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal server error"}
    )
```

#### Step 5.3: Update main.py to use middleware

```python
# In main.py
from .middleware.error_handler import global_exception_handler

app.add_exception_handler(Exception, global_exception_handler)
```

**Testing:**
```bash
# Test error handling
pytest backend/tests/test_error_handling.py -v

# Manual tests for various error cases
curl -X GET http://localhost:8000/conversations/99999  # Should return 404
```

**Acceptance Criteria:**
- ✅ Consistent error responses
- ✅ All errors logged properly
- ✅ No unhandled exceptions
- ✅ Tests pass

---

### Phase 6: Documentation & Cleanup (2 hours)

**Goal:** Add documentation, remove deprecated code, final cleanup

#### Step 6.1: Add comprehensive docstrings

- Add docstrings to all services
- Add docstrings to all route handlers
- Document complex business logic

#### Step 6.2: Remove deprecated endpoints

**Check for:**
- `POST /conversations/{id}/rename_speaker` (line 594) - deprecated, replaced by PUT

#### Step 6.3: Create API documentation

- Configure OpenAPI tags
- Add request/response examples
- Add endpoint descriptions

#### Step 6.4: Update CLAUDE.md

Update the architecture section to reflect new structure.

**Testing:**
```bash
# Final full test suite
pytest backend/tests/ -v --cov=backend

# Manual acceptance testing
# Run through all features in frontend
```

**Acceptance Criteria:**
- ✅ All code documented
- ✅ No deprecated endpoints
- ✅ API docs generated
- ✅ CLAUDE.md updated
- ✅ 100% test coverage on services

---

## Risk Assessment and Mitigation

### High Risk Items

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Breaking API contracts | Low | Critical | Comprehensive integration tests, manual smoke tests |
| Data loss during refactor | Very Low | Critical | No database schema changes, backup before starting |
| Import errors | Medium | High | Incremental testing, proper __init__.py files |
| Transaction handling bugs | Medium | High | Careful review of commit/rollback logic |

### Medium Risk Items

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Performance regression | Low | Medium | Benchmark critical endpoints before/after |
| Dependency injection issues | Low | Medium | Unit tests for each service |
| Missing error cases | Medium | Medium | Comprehensive error handling tests |

### Low Risk Items

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Inconsistent naming | Medium | Low | Follow naming conventions consistently |
| Documentation gaps | High | Low | Review all docstrings before completion |

---

## Testing Strategy

### Test Levels

```
┌───────────────────────────────────────┐
│  End-to-End Tests (Frontend)          │  ← Manual smoke tests
├───────────────────────────────────────┤
│  Integration Tests (API endpoints)     │  ← pytest with TestClient
├───────────────────────────────────────┤
│  Unit Tests (Services)                 │  ← pytest with mocked DB
├───────────────────────────────────────┤
│  Unit Tests (Utilities)                │  ← pytest
└───────────────────────────────────────┘
```

### Test Coverage Goals

- **Services**: 90%+ coverage
- **Routers**: 80%+ coverage
- **Critical paths**: 100% coverage
  - Upload and transcription flow
  - Speaker/segment operations
  - Tag assignment

### Test Checklist

**Before each phase:**
- [ ] All existing tests pass
- [ ] Create new tests for new modules
- [ ] Manual smoke test of affected endpoints

**After each phase:**
- [ ] All tests pass
- [ ] Code coverage maintained or improved
- [ ] Frontend still works
- [ ] No console errors

---

## Rollback Procedures

### Per-Phase Rollback

Each phase has specific rollback instructions. General process:

1. **Stop the application**
   ```bash
   # Kill backend server
   pkill -f uvicorn
   ```

2. **Revert code changes**
   ```bash
   git reset --hard HEAD~1  # Revert last commit
   # OR
   git revert <commit-hash>  # Safer for shared branches
   ```

3. **Delete new files/directories**
   ```bash
   # Example for Phase 3
   rm -rf backend/services/
   ```

4. **Restart application**
   ```bash
   ./be_start
   ```

5. **Verify functionality**
   ```bash
   curl http://localhost:8000/conversations/
   ```

### Emergency Full Rollback

If multiple phases fail:

```bash
# 1. Stop application
pkill -f uvicorn

# 2. Restore from backup tag
git reset --hard pre-refactor-backup

# 3. Clean up any created files
git clean -fdx backend/routers backend/services backend/repositories

# 4. Restart
./be_start
```

---

## Success Metrics

### Quantitative Metrics

| Metric | Before | Target | Measurement |
|--------|--------|--------|-------------|
| Lines in main.py | 1,274 | < 200 | `wc -l backend/main.py` |
| Number of modules | 6 | 20+ | `find backend -name "*.py" \| wc -l` |
| Test coverage | ~0% | 80%+ | `pytest --cov` |
| Avg endpoint LOC | ~50 | < 20 | Manual review |
| Code duplication | High | Low | Manual review |

### Qualitative Metrics

- [ ] New features can be added without touching main.py
- [ ] Services can be tested independently
- [ ] Error handling is consistent across endpoints
- [ ] Code is easier to navigate and understand
- [ ] New developers can find relevant code quickly

---

## Post-Refactoring Opportunities

After completing this refactoring, consider:

1. **Add Background Tasks**
   - Move transcription to background queue (Celery/RQ)
   - Add progress tracking

2. **Add Caching Layer**
   - Redis for frequently accessed conversations
   - Cache transcription results

3. **Improve Performance**
   - Database query optimization
   - Eager loading strategies
   - Connection pooling tuning

4. **Add Authentication**
   - User management
   - JWT tokens
   - Role-based access

5. **API Versioning**
   - Add /v1/ prefix
   - Prepare for future API changes

---

## Timeline and Effort Estimation

### Phase-by-Phase Breakdown

| Phase | Duration | Complexity | Can Skip? |
|-------|----------|------------|-----------|
| Phase 0: Preparation | 2 hours | Low | No |
| Phase 1: Config & Dependencies | 2 hours | Low | No |
| Phase 2: Organize Schemas | 2 hours | Low | Yes (keep monolithic) |
| Phase 3: Create Services | 6 hours | High | No |
| Phase 4: Create Routers | 4 hours | Medium | No |
| Phase 5: Error Handling | 2 hours | Low | Yes (add later) |
| Phase 6: Documentation | 2 hours | Low | Yes (add later) |
| **Total** | **20 hours** | | |

### Recommended Schedule

**Option 1: Full Refactor (Recommended)**
- Week 1: Phases 0-2 (6 hours)
- Week 2: Phase 3 (6 hours)
- Week 3: Phases 4-6 (8 hours)

**Option 2: Minimal Viable Refactor**
- Skip Phase 2 (keep schemas monolithic)
- Skip Phase 5 (add error handling later)
- Skip Phase 6 (add docs later)
- **Total: 12 hours** (Phases 0, 1, 3, 4)

**Option 3: Gradual Refactor**
- Phase 0-1: Week 1 (4 hours)
- Phase 3: Week 2-3 (6 hours, can do incrementally)
- Phase 4: Week 4 (4 hours)
- Phases 2, 5, 6: As time permits

---

## Appendix

### A. Code Metrics

**Current Complexity:**
```
backend/main.py:
  - Lines: 1,274
  - Functions: 24 (endpoints)
  - Cyclomatic Complexity: High
  - Maintainability Index: Low
```

**Target Complexity:**
```
backend/main.py: 150 lines
backend/routers/*.py: ~200-300 lines each
backend/services/*.py: ~200-300 lines each
```

### B. Import Graph

**Before:**
```
main.py
  ├── models
  ├── schemas
  ├── database
  ├── transcription
  └── summarization
```

**After:**
```
main.py
  ├── config
  ├── dependencies
  └── routers/
      ├── conversations → services/conversation_service
      ├── speakers → services/speaker_service
      ├── segments → services/segment_service
      └── tags → services/tag_service

services/
  ├── conversation_service → transcription, summarization
  ├── speaker_service → models
  ├── segment_service → models
  └── tag_service → models
```

### C. Quick Reference Commands

```bash
# Create backup
git tag pre-refactor-backup
git checkout -b refactor/modular-architecture

# Run tests
pytest backend/tests/ -v
pytest backend/tests/ -v --cov=backend

# Check imports
python -m backend.main  # Should not error

# Start server
./be_start

# Check endpoints
curl http://localhost:8000/conversations/
curl http://localhost:8000/docs  # OpenAPI docs

# Rollback
git reset --hard pre-refactor-backup
```

---

## Conclusion

This refactoring plan transforms the monolithic 1,274-line main.py into a clean, modular architecture following FastAPI and backend development best practices. The incremental approach with comprehensive testing at each phase ensures a **safe, low-risk transformation** while maintaining **100% backward compatibility** with the existing frontend.

**Key Benefits:**
- Improved maintainability and testability
- Clear separation of concerns
- Easier to onboard new developers
- Reduced risk of merge conflicts
- Foundation for future features (queuing, caching, auth)

**Recommended Next Steps:**
1. Review this plan with the team
2. Create feature branch and backup tag
3. Begin with Phase 0 (Preparation)
4. Execute phases incrementally, testing thoroughly
5. Celebrate successful refactoring! 🎉

---

**Document Version:** 1.0
**Author:** Claude Code
**Last Updated:** 2025-10-30
