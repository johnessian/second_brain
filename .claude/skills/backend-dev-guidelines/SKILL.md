---
name: backend-dev-guidelines
description: FastAPI/Python backend development guide for building clean, maintainable APIs. Use when creating routes, services, database models, or working with FastAPI APIs, SQLAlchemy ORM, Pydantic validation, dependency injection, or async patterns. Covers layered architecture (routers → services → repositories), error handling, testing strategies, and organizing FastAPI applications.
---

# Backend Development Guidelines (FastAPI/Python)

## Purpose

Establish consistency and best practices for FastAPI/Python applications using modern patterns with SQLAlchemy ORM and Pydantic validation.

## When to Use This Skill

Automatically activates when working on:
- Creating or modifying FastAPI routes, endpoints, APIs
- Building services and business logic
- Database operations with SQLAlchemy
- Schema validation with Pydantic
- Error handling and logging
- Configuration management
- Backend testing and refactoring
- Async/await patterns

---

## Quick Start

### New Backend Feature Checklist

- [ ] **Router**: APIRouter for route organization
- [ ] **Service**: Business logic (class or function-based)
- [ ] **Pydantic Schema**: Request/response validation
- [ ] **Error Handling**: HTTPException with proper status codes
- [ ] **Logging**: Structured logging
- [ ] **Tests**: Unit + integration tests
- [ ] **Dependencies**: Use FastAPI Depends() for injection

### Maintaining Modular Structure

This project uses a clean modular architecture:

- [x] Routers organized by domain (conversations, speakers, segments, tags, queue, health)
- [x] Service layer for business logic
- [x] Repository layer for complex queries
- [x] Centralized configuration management (config.py)
- [x] Error handling middleware
- [x] Background worker system (queue_worker.py)
- [x] WebSocket support (websocket_manager.py)

---

## Architecture Overview

### Layered Architecture for FastAPI

```
HTTP Request
    ↓
APIRouter (routing definitions)
    ↓
Route Handler (parameter extraction, validation)
    ↓
Service Layer (business logic)
    ↓
Repository Layer (complex data access)
    ↓
Database (SQLAlchemy ORM)
```

**Key Principle:** Each layer has ONE responsibility.

---

## Current Directory Structure

### This Project's Structure (Modular)

```
backend/
├── main.py                 # FastAPI app init (~70 lines)
├── database.py             # Database connection
├── dependencies.py         # Shared dependencies
├── config.py               # Configuration management
├── models.py               # SQLAlchemy models (single file)
├── schemas.py              # Pydantic models (single file)
├── routers/
│   ├── __init__.py
│   ├── conversations.py    # Conversation endpoints
│   ├── speakers.py         # Speaker management
│   ├── segments.py         # Segment operations
│   ├── tags.py             # Tag management
│   ├── queue.py            # Queue management (NEW)
│   └── health.py           # Health checks (NEW)
├── services/
│   ├── __init__.py
│   ├── conversation_service.py
│   ├── speaker_service.py
│   ├── segment_service.py
│   ├── tag_service.py
│   ├── file_service.py
│   └── queue_service.py    # Queue business logic (NEW)
├── repositories/           # Optional: complex queries
│   └── __init__.py
├── middleware/
│   ├── __init__.py
│   └── error_handler.py
├── utils/
│   ├── __init__.py
│   ├── exceptions.py
│   └── download.py         # URL download utility (NEW)
├── tests/
│   ├── conftest.py
│   ├── test_baseline.py
│   ├── test_services/
│   └── test_integration/
├── migrations/             # Alembic
├── transcription.py        # WhisperX integration
├── summarization.py        # OpenAI integration
├── google_drive.py         # Google Drive API
├── prompts.py              # LLM prompt templates
├── queue_worker.py         # Background transcription worker (NEW)
├── websocket_manager.py    # WebSocket support (NEW)
├── .env
└── requirements.txt
```

**Note:** Models and schemas are kept in single files (models.py, schemas.py) rather than split by domain, which is perfectly fine for projects of this size.

---

## Core Patterns

### 1. Route Handlers with APIRouter

**Current Pattern (monolithic):**
```python
# In main.py
@app.get("/conversations/{conversation_id}")
def get_conversation_detail(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(models.Conversation).filter(
        models.Conversation.id == conversation_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Not found")
    return conversation
```

**Recommended Pattern (modular with service):**
```python
# routers/conversations.py
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from ..dependencies import get_db
from ..schemas.conversation import Conversation
from ..services.conversation_service import ConversationService

router = APIRouter(
    prefix="/conversations",
    tags=["conversations"]
)

@router.get("/{conversation_id}", response_model=Conversation)
async def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    """Get conversation details with speakers and segments."""
    service = ConversationService(db)
    conversation = await service.get_by_id(conversation_id)

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found"
        )

    return conversation
```

---

### 2. Service Layer

**Extract business logic:**

```python
# services/conversation_service.py
from sqlalchemy.orm import Session
from typing import Optional, List
import logging

from ..models import Conversation, Speaker, TranscriptSegment
from ..schemas.conversation import ConversationCreate

logger = logging.getLogger(__name__)

class ConversationService:
    """Business logic for conversation management."""

    def __init__(self, db: Session):
        self.db = db

    async def get_by_id(self, conversation_id: int) -> Optional[Conversation]:
        """Retrieve conversation with related data."""
        return self.db.query(Conversation).filter(
            Conversation.id == conversation_id
        ).first()

    async def get_all(
        self,
        skip: int = 0,
        limit: int = 100
    ) -> List[Conversation]:
        """List all conversations with pagination."""
        return self.db.query(Conversation).order_by(
            Conversation.created_at.desc()
        ).offset(skip).limit(limit).all()

    async def create_from_audio(
        self,
        audio_path: str,
        language: Optional[str] = None
    ) -> Conversation:
        """Create conversation from audio file."""
        logger.info(f"Creating conversation from: {audio_path}")

        conversation = Conversation(
            audio_file=audio_path,
            title="Processing..."
        )

        self.db.add(conversation)
        self.db.commit()
        self.db.refresh(conversation)

        return conversation

    async def delete(self, conversation_id: int) -> bool:
        """Delete conversation and cleanup files."""
        conversation = await self.get_by_id(conversation_id)

        if not conversation:
            return False

        # Cleanup audio file
        import os
        if conversation.audio_file and os.path.exists(conversation.audio_file):
            os.remove(conversation.audio_file)

        self.db.delete(conversation)
        self.db.commit()

        return True
```

---

### 3. Repository Pattern (Optional for Complex Queries)

```python
# repositories/conversation_repository.py
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import List, Optional

from ..models import Conversation, Tag

class ConversationRepository:
    """Database access for complex conversation queries."""

    def __init__(self, db: Session):
        self.db = db

    def get_with_relations(
        self,
        conversation_id: int
    ) -> Optional[Conversation]:
        """Get conversation with eager-loaded relations."""
        return self.db.query(Conversation).options(
            joinedload(Conversation.speakers),
            joinedload(Conversation.transcript_segments),
            joinedload(Conversation.tags)
        ).filter(Conversation.id == conversation_id).first()

    def get_by_tag(
        self,
        tag_id: int,
        skip: int = 0,
        limit: int = 100
    ) -> List[Conversation]:
        """Get conversations filtered by tag."""
        return self.db.query(Conversation).join(
            Conversation.tags
        ).filter(Tag.id == tag_id).offset(skip).limit(limit).all()

    def search_by_text(self, search_query: str) -> List[Conversation]:
        """Full-text search in transcripts."""
        # Implementation depends on database
        # SQLite FTS5 or PostgreSQL to_tsvector
        pass
```

---

### 4. Pydantic Schemas

**Organize by domain:**

```python
# schemas/conversation.py
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional, List

class SpeakerBase(BaseModel):
    original_name: str
    friendly_name: Optional[str] = None

class Speaker(SpeakerBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

class TranscriptSegmentBase(BaseModel):
    start: float
    end: float
    text: str

class TranscriptSegment(TranscriptSegmentBase):
    id: int
    speaker_id: Optional[int] = None
    speaker: Optional[Speaker] = None
    model_config = ConfigDict(from_attributes=True)

class ConversationBase(BaseModel):
    title: Optional[str] = None

class ConversationCreate(ConversationBase):
    pass

class ConversationUpdate(BaseModel):
    title: Optional[str] = None

class Conversation(ConversationBase):
    id: int
    created_at: datetime
    audio_file: Optional[str] = None
    summary: Optional[str] = None
    speakers: List[Speaker] = []
    transcript_segments: List[TranscriptSegment] = []

    model_config = ConfigDict(from_attributes=True)
```

**Key**: Use `ConfigDict(from_attributes=True)` (Pydantic v2) instead of `orm_mode = True` (v1).

---

### 5. Dependency Injection

```python
# dependencies.py
from sqlalchemy.orm import Session
from typing import Generator
import logging

from .database import SessionLocal
from .config import settings

logger = logging.getLogger(__name__)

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

# Example: Conditional dependency
async def require_feature_enabled():
    """Ensure feature is enabled."""
    from fastapi import HTTPException, status
    if not settings.FEATURE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Feature not available"
        )
```

---

### 6. Error Handling

```python
# utils/exceptions.py
from fastapi import HTTPException, status

class ConversationNotFoundError(HTTPException):
    def __init__(self, conversation_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found"
        )

class TranscriptionError(HTTPException):
    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transcription failed: {message}"
        )

# middleware/error_handler.py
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

# In main.py:
app.add_exception_handler(Exception, global_exception_handler)
```

---

### 7. Configuration Management

```python
# config.py
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """Application configuration from environment variables."""

    # Database
    DATABASE_URL: str

    # API Keys
    HF_TOKEN: str
    OPENAI_API_KEY: str

    # OpenAI Configuration
    SUMMARY_MODEL: str = "gpt-3.5-turbo"
    MAX_SUMMARY_TOKENS: int = 500

    # Google Drive
    GOOGLE_DRIVE_ENABLED: bool = False
    GOOGLE_CREDENTIALS_FILE: Optional[str] = None

    # Application
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
```

---

### 8. Async/Await Patterns

**Use async for I/O-bound operations:**

```python
# For HTTP calls
import aiohttp

@router.post("/conversations/upload_audio_url")
async def upload_from_url(url: str, db: Session = Depends(get_db)):
    """Download audio from URL asynchronously."""
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            if response.status != 200:
                raise HTTPException(400, "Failed to download")

            content = await response.read()

            # Save file and continue...

# For CPU-bound operations (transcription)
import asyncio
from concurrent.futures import ProcessPoolExecutor

async def transcribe_audio_async(audio_path: str):
    """Run CPU-intensive transcription in process pool."""
    loop = asyncio.get_event_loop()

    with ProcessPoolExecutor() as pool:
        result = await loop.run_in_executor(
            pool,
            transcription.transcribe_audio,  # Sync function
            audio_path
        )

    return result
```

---

## Testing

### Unit Tests

```python
# tests/test_conversation_service.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.models import Base, Conversation
from backend.services.conversation_service import ConversationService

@pytest.fixture
def db_session():
    """In-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    Session = sessionmaker(bind=engine)
    session = Session()

    yield session

    session.close()

@pytest.mark.asyncio
async def test_create_conversation(db_session):
    """Test conversation creation."""
    service = ConversationService(db_session)

    conversation = await service.create_from_audio("/path/to/audio.mp3")

    assert conversation.id is not None
    assert conversation.audio_file == "/path/to/audio.mp3"
```

### Integration Tests

```python
# tests/test_conversations_api.py
from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

def test_get_conversations():
    """Test listing conversations."""
    response = client.get("/conversations/")

    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_get_conversation_not_found():
    """Test 404 for missing conversation."""
    response = client.get("/conversations/99999")

    assert response.status_code == 404
```

---

## Migration Strategy

### Phase 1: Extract Routers

1. Create `routers/conversations.py`
2. Move conversation routes from main.py
3. Create router with `APIRouter(prefix="/conversations")`
4. Include router in main.py: `app.include_router(conversations.router)`

### Phase 2: Create Services

1. Create service classes in `services/`
2. Move business logic from route handlers
3. Update routes to use services

### Phase 3: Add Repositories (if needed)

1. Create repository classes for complex queries
2. Move database access from services
3. Keep services focused on business logic

### Phase 4: Organize Schemas

1. Split `schemas.py` into domain-specific files
2. Update imports throughout application

---

## Best Practices

### DO ✅

- **Use type hints** everywhere
- **Use Pydantic** for validation
- **Use Depends()** for dependency injection
- **Log important operations** with proper levels
- **Handle errors explicitly** with custom exceptions
- **Write tests** for services and endpoints
- **Use async/await** for I/O operations
- **Keep routers thin** - delegate to services
- **Check the latest documentation** when needed, for all frameworks and components, using MCP, if available

### DON'T ❌

- **Don't put everything in main.py**
- **Don't query database in route handlers**
- **Don't ignore errors**
- **Don't hardcode configuration**
- **Don't block async with sync I/O**
- **Don't skip validation**
- **Don't return raw SQLAlchemy models** - use Pydantic

---

## Common Patterns for This Codebase

### WhisperX Integration
- CPU-intensive - use ProcessPoolExecutor
- Model preloading at startup (already done)
- Located in `transcription.py`

### OpenAI Integration
- Async HTTP calls - use `aiohttp`
- Error handling for API failures
- Located in `summarization.py`

### Google Drive Integration
- OAuth flow
- Async file operations
- Located in `google_drive.py`

### Queue System (Background Processing)
- Background worker runs continuously (`queue_worker.py`)
- Items processed asynchronously with status updates
- Uses `marked_for_deletion` flag for graceful cancellation
- Crash recovery with outer loop pattern
- Orphan recovery on startup
- WebSocket broadcasts for real-time updates
- Located in `queue_worker.py`, `routers/queue.py`, `services/queue_service.py`

**Key Pattern - Worker Crash Recovery:**
```python
# Outer loop ensures worker never dies
while self.is_running:
    try:
        # Inner loop for normal processing
        while self.is_running:
            # Process queue items
            pass
    except Exception as e:
        logger.error(f"Worker crashed: {e}")
        await asyncio.sleep(5)  # Wait before restart
        logger.info("Restarting worker...")
```

### WebSocket Real-Time Updates
- Broadcast queue status changes to connected clients
- Connection management with `websocket_manager.py`
- Pattern: Fire-and-forget broadcasts (don't block on WebSocket failures)
- Located in `websocket_manager.py`

---

## Performance Tips

1. **Connection Pooling**: Already configured in `database.py`
2. **Eager Loading**: Use `joinedload()` for related data
3. **Async I/O**: Use for HTTP, file operations
4. **Background Tasks**: Use `BackgroundTasks` for long ops
5. **Caching**: Consider Redis for frequent queries

---

## Quick Reference

### Creating a New Endpoint

```python
# 1. Define schema
class ItemCreate(BaseModel):
    name: str
    description: Optional[str] = None

# 2. Create service method
class ItemService:
    def create(self, data: ItemCreate) -> Item:
        item = Item(**data.dict())
        self.db.add(item)
        self.db.commit()
        return item

# 3. Add route
@router.post("/items/", response_model=ItemResponse)
async def create_item(
    data: ItemCreate,
    db: Session = Depends(get_db)
):
    service = ItemService(db)
    return service.create(data)
```

### HTTP Status Codes

| Code | Use Case |
|------|----------|
| 200 | Success |
| 201 | Created |
| 204 | No Content (delete) |
| 400 | Bad Request |
| 404 | Not Found |
| 422 | Validation Error (automatic) |
| 500 | Server Error |

---

## Related Skills

- **skill-developer** - Meta-skill for creating skills
- **error-tracking** - Error monitoring patterns

---

