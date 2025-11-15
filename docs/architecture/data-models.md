# Data Models

**Last Updated:** 2025-10-30

---

## Table of Contents

- [Overview](#overview)
- [Entity Relationship Diagram](#entity-relationship-diagram)
- [Models](#models)
  - [Conversation](#conversation)
  - [Speaker](#speaker)
  - [TranscriptSegment](#transcriptsegment)
  - [Tag](#tag)
- [Relationships](#relationships)
- [Constraints and Indexes](#constraints-and-indexes)
- [Migration History](#migration-history)

---

## Overview

The application uses **SQLAlchemy ORM** with **SQLite** database (PostgreSQL compatible). The data model consists of 4 main entities:

1. **Conversation** - Represents a transcribed audio/video recording
2. **Speaker** - Represents an identified speaker in a conversation
3. **TranscriptSegment** - Represents a single utterance/segment of text
4. **Tag** - Hierarchical categorization system for conversations

**Key Design Decisions:**
- **Cascade deletes**: Deleting a conversation removes all related speakers and segments
- **Hierarchical tags**: Self-referential structure for infinite nesting
- **Speaker diarization**: Separate original_name (AI-generated) from friendly_name (user-defined)
- **Many-to-many tags**: Conversations can have multiple tags, tags can be on multiple conversations

---

## Entity Relationship Diagram

### Textual Representation

```
┌─────────────────────────┐
│     Conversation        │
├─────────────────────────┤
│ id (PK)                 │
│ title                   │
│ summary                 │
│ original_filename       │
│ file_path               │
│ created_at              │
│ updated_at              │
└──────────┬──────────────┘
           │
           │ 1:N (cascade delete)
           │
     ┌─────┴─────┐
     │           │
     ▼           ▼
┌────────────┐  ┌─────────────────────┐
│  Speaker   │  │ TranscriptSegment   │
├────────────┤  ├─────────────────────┤
│ id (PK)    │  │ id (PK)             │
│ original_  │  │ text                │
│   name     │  │ start_time          │
│ friendly_  │  │ end_time            │
│   name     │  │ speaker_id (FK) ────┼─▶ Speaker
│ conversation│  │ conversation_id (FK)│
│   _id (FK) │  └─────────────────────┘
└────────────┘


┌─────────────────────────┐
│     Conversation        │
└──────────┬──────────────┘
           │
           │ M:N (via conversation_tag)
           │
           ▼
┌─────────────────────────┐
│ conversation_tag        │
│ (Association Table)     │
├─────────────────────────┤
│ conversation_id (FK,PK) │
│ tag_id (FK,PK)          │
└──────────┬──────────────┘
           │
           │ M:N
           │
           ▼
     ┌─────────────┐
     │     Tag     │
     ├─────────────┤
     │ id (PK)     │
     │ name        │
     │ parent_id   │◀───┐ Self-referential
     │   (FK)      │    │ (hierarchical)
     │ is_special  │    │
     └─────────────┘────┘
```

### Visual ERD

For a visual diagram, see: [diagrams/data-model-erd.png](diagrams/data-model-erd.png) (to be created)

**Tool Recommendations:**
- draw.io
- dbdiagram.io
- Lucidchart
- Mermaid (code-based)

---

## Models

### Conversation

**Purpose:** Represents a transcribed audio/video recording

**SQLAlchemy Model:** `models.Conversation`

**Database Table:** `conversations`

#### Fields

| Column | Type | Nullable | Default | Description |
|--------|------|----------|---------|-------------|
| `id` | Integer | No | Auto | Primary key |
| `title` | String | Yes | NULL | Conversation title (AI-generated or user-defined) |
| `summary` | Text | Yes | NULL | AI-generated summary (on-demand) |
| `original_filename` | String | Yes | NULL | Original uploaded file name |
| `file_path` | String | Yes | NULL | Absolute path to audio file on disk |
| `created_at` | DateTime | No | `func.now()` | Timestamp when created |
| `updated_at` | DateTime | Yes | NULL | Timestamp when last updated (auto-updated) |

#### Relationships

- `speakers` → One-to-Many to Speaker (cascade delete-orphan)
- `transcript_segments` → One-to-Many to TranscriptSegment (cascade delete-orphan)
- `tags` → Many-to-Many to Tag (via `conversation_tag` association table)

#### Indexes

- `id` (primary key, auto-indexed)
- `title` (indexed for search)

#### Example Record

```python
conversation = Conversation(
    id=1,
    title="Team Meeting - Q4 Planning",
    summary="Discussion about Q4 goals and resource allocation...",
    original_filename="meeting_2025-10-30.mp3",
    file_path="/home/ionut/16-transcripter/backend/uploads/meeting_2025-10-30.mp3",
    created_at=datetime(2025, 10, 30, 14, 30, 0),
    updated_at=datetime(2025, 10, 30, 14, 35, 0)
)
```

#### Lifecycle

1. **Created** when audio file uploaded (title = "Untitled Conversation")
2. **Updated** after transcription completes
3. **Title generated** by OpenAI after transcription
4. **Summary generated** on-demand when user requests
5. **Deleted** removes all related speakers and segments (cascade)

---

### Speaker

**Purpose:** Represents an identified speaker in a conversation

**SQLAlchemy Model:** `models.Speaker`

**Database Table:** `speakers`

#### Fields

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | Integer | No | Primary key |
| `original_name` | String | No | AI-generated speaker label (e.g., "SPEAKER_00") |
| `friendly_name` | String | Yes | User-defined display name (e.g., "John Doe") |
| `conversation_id` | Integer | No | Foreign key to Conversation |

#### Relationships

- `conversation` → Many-to-One to Conversation
- `segments` → One-to-Many to TranscriptSegment

#### Indexes

- `id` (primary key)
- `original_name` (indexed)
- `friendly_name` (indexed)

#### Constraints

- `conversation_id` → Foreign key to `conversations.id`

#### Example Records

```python
# Before user renames
speaker1 = Speaker(
    id=1,
    original_name="SPEAKER_00",
    friendly_name="SPEAKER_00",  # Initially same as original
    conversation_id=1
)

# After user renames
speaker1.friendly_name = "Alice Smith"

# Another speaker
speaker2 = Speaker(
    id=2,
    original_name="SPEAKER_01",
    friendly_name="Bob Johnson",
    conversation_id=1
)
```

#### Lifecycle

1. **Created** during transcription when diarization identifies speakers
2. **Updated** when user renames via API
3. **Merged** when user combines two speakers (source speaker deleted, segments reassigned)
4. **Deleted** removes speaker and optionally its segments

#### Notes

- `original_name` never changes (preserves diarization output)
- `friendly_name` is what's displayed in UI
- Initially `friendly_name` = `original_name`
- Speaker names are scoped to conversation (SPEAKER_00 in conversation A is different from SPEAKER_00 in conversation B)

---

### TranscriptSegment

**Purpose:** Represents a single utterance/segment of transcribed text

**SQLAlchemy Model:** `models.TranscriptSegment`

**Database Table:** `transcript_segments`

#### Fields

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | Integer | No | Primary key |
| `text` | Text | No | Transcribed text content |
| `start_time` | String | Yes | Segment start time in seconds (e.g., "12.34") |
| `end_time` | String | Yes | Segment end time in seconds (e.g., "15.67") |
| `speaker_id` | Integer | Yes | Foreign key to Speaker |
| `conversation_id` | Integer | No | Foreign key to Conversation |

#### Relationships

- `speaker` → Many-to-One to Speaker
- `conversation` → Many-to-One to Conversation

#### Constraints

- `speaker_id` → Foreign key to `speakers.id`
- `conversation_id` → Foreign key to `conversations.id`

#### Example Record

```python
segment = TranscriptSegment(
    id=1,
    text="Welcome everyone to today's meeting.",
    start_time="0.0",
    end_time="3.2",
    speaker_id=1,  # Alice Smith
    conversation_id=1
)
```

#### Lifecycle

1. **Created** during transcription
2. **Updated** rarely (text usually immutable)
3. **Reassigned** when user changes speaker attribution
4. **Deleted** when user removes segment from transcript

#### Notes

- `start_time` and `end_time` stored as strings for flexibility (could be float)
- Times are in seconds from start of audio
- Segments are ordered by `start_time` when displayed
- A conversation with no speakers will have segments with `speaker_id = NULL`

---

### Tag

**Purpose:** Hierarchical categorization system for organizing conversations

**SQLAlchemy Model:** `models.Tag`

**Database Table:** `tags`

#### Fields

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | Integer | No | Primary key |
| `name` | String(64) | No | Tag name (max 64 characters) |
| `parent_id` | Integer | Yes | Foreign key to parent Tag (NULL = root level) |
| `is_special` | Boolean | No | Marks special system tags (default: False) |

#### Relationships

- `parent` → Self-referential Many-to-One (hierarchical structure)
- `children` → Self-referential One-to-Many (backref)
- `conversations` → Many-to-Many to Conversation (via `conversation_tag`)

#### Indexes

- `id` (primary key)

#### Constraints

- **Unique constraint:** `(parent_id, name)` - Same name allowed under different parents
- **Foreign key:** `parent_id` → `tags.id` with CASCADE delete
- **Check:** Name cannot be empty

#### Special Tags

| Name | parent_id | is_special | Description |
|------|-----------|------------|-------------|
| "Root" | NULL | True | Top-level parent, cannot be modified or deleted |
| "Uncategorized" | (Root ID) | True | Default tag, cannot be modified or deleted |

#### Example Hierarchy

```
Root (id=1, parent_id=NULL, is_special=True)
├── Uncategorized (id=2, parent_id=1, is_special=True)
├── Work (id=3, parent_id=1, is_special=False)
│   ├── Meetings (id=4, parent_id=3)
│   └── 1-on-1s (id=5, parent_id=3)
└── Personal (id=6, parent_id=1, is_special=False)
    ├── Family (id=7, parent_id=6)
    └── Friends (id=8, parent_id=6)
```

#### SQLAlchemy Representation

```python
root = Tag(id=1, name="Root", parent_id=None, is_special=True)
uncategorized = Tag(id=2, name="Uncategorized", parent_id=1, is_special=True)
work = Tag(id=3, name="Work", parent_id=1, is_special=False)
meetings = Tag(id=4, name="Meetings", parent_id=3, is_special=False)
```

#### Lifecycle

1. **Initialized** on first app startup (Root and Uncategorized created)
2. **Created** by user via API
3. **Updated** by user (rename or change parent)
4. **Deleted** only if no children and no conversations assigned
5. **Special tags** cannot be modified or deleted

#### Rules

- ✅ Can create tags at any level
- ✅ Can move tags to different parents
- ✅ Same name allowed under different parents (e.g., "Meetings" under "Work" and under "Personal")
- ❌ Cannot have duplicate names under same parent
- ❌ Cannot delete tags with children
- ❌ Cannot delete tags assigned to conversations
- ❌ Cannot modify special tags (Root, Uncategorized)

---

## Relationships

### Conversation ↔ Speaker (One-to-Many)

**Type:** One Conversation has many Speakers

**Cascade:** `all, delete-orphan` - Deleting conversation removes all speakers

**SQLAlchemy:**
```python
class Conversation:
    speakers = relationship("Speaker", back_populates="conversation", cascade="all, delete-orphan")

class Speaker:
    conversation = relationship("Conversation", back_populates="speakers")
    conversation_id = Column(Integer, ForeignKey('conversations.id'))
```

**Usage:**
```python
conversation = session.query(Conversation).get(1)
speakers = conversation.speakers  # List of Speaker objects

speaker = session.query(Speaker).get(1)
conversation = speaker.conversation  # Conversation object
```

---

### Conversation ↔ TranscriptSegment (One-to-Many)

**Type:** One Conversation has many TranscriptSegments

**Cascade:** `all, delete-orphan` - Deleting conversation removes all segments

**SQLAlchemy:**
```python
class Conversation:
    transcript_segments = relationship("TranscriptSegment", back_populates="conversation", cascade="all, delete-orphan")

class TranscriptSegment:
    conversation = relationship("Conversation", back_populates="transcript_segments")
    conversation_id = Column(Integer, ForeignKey('conversations.id'))
```

---

### Speaker ↔ TranscriptSegment (One-to-Many)

**Type:** One Speaker has many TranscriptSegments

**Cascade:** None (deleting speaker doesn't auto-delete segments)

**SQLAlchemy:**
```python
class Speaker:
    segments = relationship("TranscriptSegment", back_populates="speaker")

class TranscriptSegment:
    speaker = relationship("Speaker", back_populates="segments")
    speaker_id = Column(Integer, ForeignKey('speakers.id'))
```

**Usage:**
```python
speaker = session.query(Speaker).get(1)
segments = speaker.segments  # All segments by this speaker

segment = session.query(TranscriptSegment).get(1)
speaker = segment.speaker  # Speaker who said this
```

---

### Conversation ↔ Tag (Many-to-Many)

**Type:** Many Conversations can have many Tags

**Association Table:** `conversation_tag`

**SQLAlchemy:**
```python
conversation_tag_association = Table(
    'conversation_tag',
    Base.metadata,
    Column('conversation_id', Integer, ForeignKey('conversations.id'), primary_key=True),
    Column('tag_id', Integer, ForeignKey('tags.id'), primary_key=True)
)

class Conversation:
    tags = relationship("Tag", secondary=conversation_tag_association, back_populates="conversations")

class Tag:
    conversations = relationship("Conversation", secondary=conversation_tag_association, back_populates="tags")
```

**Usage:**
```python
# Get all tags for a conversation
conversation = session.query(Conversation).get(1)
tags = conversation.tags  # List of Tag objects

# Get all conversations with a specific tag
tag = session.query(Tag).filter_by(name="Meetings").first()
conversations = tag.conversations  # List of Conversation objects

# Assign tag to conversation
conversation.tags.append(tag)
session.commit()

# Remove tag from conversation
conversation.tags.remove(tag)
session.commit()
```

---

### Tag ↔ Tag (Self-Referential, Hierarchical)

**Type:** One Tag can have one parent Tag and many child Tags

**Cascade:** `all, delete` - Deleting parent deletes children

**SQLAlchemy:**
```python
class Tag:
    parent_id = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=True)
    parent = relationship("Tag", remote_side=[id], backref="children", cascade="all,delete")
```

**Usage:**
```python
# Get parent
tag = session.query(Tag).filter_by(name="Meetings").first()
parent = tag.parent  # "Work" tag

# Get children
work_tag = session.query(Tag).filter_by(name="Work").first()
children = work_tag.children  # ["Meetings", "1-on-1s"]

# Create child tag
new_tag = Tag(name="Interviews", parent_id=work_tag.id)
session.add(new_tag)
session.commit()
```

---

## Constraints and Indexes

### Primary Keys

- All tables have auto-incrementing integer primary keys (`id`)

### Foreign Keys

| Child Table | Column | References | On Delete |
|-------------|--------|------------|-----------|
| `speakers` | `conversation_id` | `conversations.id` | CASCADE |
| `transcript_segments` | `conversation_id` | `conversations.id` | CASCADE |
| `transcript_segments` | `speaker_id` | `speakers.id` | SET NULL |
| `tags` | `parent_id` | `tags.id` | CASCADE |
| `conversation_tag` | `conversation_id` | `conversations.id` | CASCADE |
| `conversation_tag` | `tag_id` | `tags.id` | CASCADE |

### Unique Constraints

- `tags`: Unique on `(parent_id, name)` - Prevents duplicate tag names under same parent

### Indexes

**Automatically indexed (primary/foreign keys):**
- All `id` columns
- All foreign key columns

**Explicitly indexed:**
- `conversations.title` - For searching
- `speakers.original_name` - For lookup
- `speakers.friendly_name` - For display/search

### Null Constraints

**NOT NULL columns:**
- All `id` columns (primary keys)
- `transcript_segments.text`
- `tags.name`
- `tags.is_special`
- All foreign keys except: `speaker_id` (segments can have no speaker)

---

## Migration History

### Initial Schema (v1)

```bash
alembic revision --autogenerate -m "Initial schema"
```

**Tables created:**
- conversations
- speakers
- transcript_segments
- tags (with hierarchical structure)
- conversation_tag (association table)

### Tag System Addition (v2)

```bash
alembic revision --autogenerate -m "Add tags table and relationships"
```

**Changes:**
- Added `tags` table
- Added `conversation_tag` association table
- Added unique constraint on `(parent_id, name)`

**Note:** Actual migration history available in `backend/migrations/versions/`

---

## Database Queries

### Common Queries

**Get conversation with all related data:**
```python
from sqlalchemy.orm import joinedload

conversation = session.query(Conversation).options(
    joinedload(Conversation.speakers),
    joinedload(Conversation.transcript_segments),
    joinedload(Conversation.tags)
).filter(Conversation.id == conversation_id).first()
```

**Get all segments for a conversation, ordered by time:**
```python
segments = session.query(TranscriptSegment).filter(
    TranscriptSegment.conversation_id == conversation_id
).order_by(TranscriptSegment.start_time).all()
```

**Get all conversations with a specific tag:**
```python
tag = session.query(Tag).filter(Tag.name == "Meetings").first()
conversations = tag.conversations
```

**Get tag hierarchy:**
```python
def get_tag_tree(tag):
    return {
        "id": tag.id,
        "name": tag.name,
        "children": [get_tag_tree(child) for child in tag.children]
    }

root = session.query(Tag).filter(Tag.name == "Root").first()
tag_tree = get_tag_tree(root)
```

---

## Best Practices

### Working with SQLAlchemy

1. **Always use sessions properly:**
   ```python
   def get_db():
       db = SessionLocal()
       try:
           yield db
       finally:
           db.close()
   ```

2. **Use relationships for navigation:**
   ```python
   # Good
   conversation.speakers

   # Avoid
   session.query(Speaker).filter(Speaker.conversation_id == conversation.id).all()
   ```

3. **Eager load relationships when needed:**
   ```python
   conversation = session.query(Conversation).options(
       joinedload(Conversation.speakers)
   ).get(conversation_id)
   ```

4. **Use cascade for cleanup:**
   ```python
   # Deleting conversation automatically deletes speakers and segments
   session.delete(conversation)
   session.commit()
   ```

### Data Integrity

1. **Validate before delete:**
   ```python
   # Don't delete tags with children
   if tag.children:
       raise HTTPException(400, "Cannot delete tag with children")
   ```

2. **Check special tags:**
   ```python
   if tag.is_special:
       raise HTTPException(400, "Cannot modify special tag")
   ```

3. **Handle orphaned segments:**
   ```python
   # When deleting speaker, decide what to do with segments
   # Option 1: Delete segments
   # Option 2: Reassign to another speaker
   # Option 3: Set speaker_id to NULL
   ```

---

## Related Documentation

- [System Architecture](overview.md) - High-level system design
- [AI/ML Pipeline](ai-ml-pipeline.md) - How data flows through processing
- [API Reference](../api/README.md) - API endpoints for data access
- [Database Schema Reference](../reference/database-schema.md) - Complete SQL schema

---

**Last Updated:** 2025-10-30
