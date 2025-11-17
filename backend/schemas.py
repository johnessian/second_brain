from pydantic import BaseModel, ConfigDict
import datetime
from typing import Optional, List

# --- Tag Schemas ---
class TagBase(BaseModel):
    name: str

class TagCreate(TagBase):
    name: str
    parent_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

class TagUpdate(BaseModel):
    name: Optional[str] = None
    parent_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

class Tag(TagBase):
    id: int
    parent_id: Optional[int] = None
    is_special: bool

    model_config = ConfigDict(from_attributes=True)

# --- Speaker Schemas ---
class SpeakerBase(BaseModel):
    original_name: str
    friendly_name: Optional[str] = None

class SpeakerCreate(SpeakerBase):
    pass

class Speaker(SpeakerBase):
    id: int
    conversation_id: int

    model_config = ConfigDict(from_attributes=True)

# --- Transcript Segment Schemas ---
class TranscriptSegmentBase(BaseModel):
    text: str
    start_time: str
    end_time: str

class TranscriptSegmentCreate(TranscriptSegmentBase):
    speaker_original_name: str # Use original name during creation before speaker linking

class TranscriptSegment(TranscriptSegmentBase):
    id: int
    speaker_id: int
    conversation_id: int

    model_config = ConfigDict(from_attributes=True)

# --- Segment Reassignment Schema ---
class SegmentReassign(BaseModel):
    """Schema for reassigning a transcript segment to a different speaker"""
    speaker_id: int

# --- Tag assignment schemas
class TagAssignment(BaseModel):
    tag_ids: list[int]

class TagAssignmentRequest(BaseModel):
    tag_names: list[str]  # for dynamic assignment/creation from UI

class TagAssignmentResponse(BaseModel):
    conversation_id: int
    tags: list[Tag]

# --- Conversation Schemas ---
class ConversationBase(BaseModel):
    title: Optional[str] = None
    original_filename: Optional[str] = None
    file_path: Optional[str] = None

class ConversationCreate(ConversationBase):
    # Used when creating initially, maybe just from filename
    pass

class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    summary: Optional[str] = None
    # Add fields for updating tags, speakers etc. later

class Conversation(ConversationBase):
    id: int
    summary: Optional[str] = None
    created_at: datetime.datetime
    speakers: List[Speaker] = []
    transcript_segments: List[TranscriptSegment] = []
    tags: List[Tag] = []

    model_config = ConfigDict(from_attributes=True)

class ConversationWithTags(ConversationBase):
    id: int
    tags: list[Tag]
    model_config = ConfigDict(from_attributes=True)

# Specific response for upload
class ConversationUploadResponse(BaseModel):
    id: int
    title: Optional[str] = None
    original_filename: Optional[str]
    file_path: Optional[str]

    model_config = ConfigDict(from_attributes=True)

# Speaker renaming request
class SpeakerRenameRequest(BaseModel):
    original_name: str
    friendly_name: str

# Speaker merge request
class SpeakerMergeRequest(BaseModel):
    target_speaker_id: int

# Audio URL Upload schema
class AudioUrlUpload(BaseModel):
    url: str
    language: Optional[str] = None

# YouTube URL Upload schema
class YouTubeUrlUpload(BaseModel):
    url: str
    language: Optional[str] = None

# Delete Response schema
class DeleteResponse(BaseModel):
    """Response model for delete operations"""
    success: bool
    message: str

# Google Drive Save Request schema
class SaveToGoogleDriveRequest(BaseModel):
    """Request model for saving transcript to Google Drive"""
    date: str  # Format: YYYY-MM-DD
    time: str  # Format: HH:MM

# Google Drive Save Response schema
class SaveToGoogleDriveResponse(BaseModel):
    """Response model for Google Drive save operation"""
    success: bool
    message: str
    file_id: Optional[str] = None
    web_link: Optional[str] = None

# --- Transcription Queue Schemas ---
class QueueItemBase(BaseModel):
    """Base schema for queue items"""
    upload_method: str  # 'file', 'url', 'youtube'
    original_filename: str
    language: Optional[str] = None

class QueueItemCreate(QueueItemBase):
    """Schema for creating a new queue item"""
    file_path: Optional[str] = None
    source_url: Optional[str] = None

class QueueItemResponse(QueueItemBase):
    """Schema for queue item responses to frontend"""
    id: int
    conversation_id: Optional[int] = None
    file_path: Optional[str] = None
    source_url: Optional[str] = None
    status: str
    current_stage: Optional[str] = None
    progress_percent: int
    error_message: Optional[str] = None
    created_at: datetime.datetime
    started_at: Optional[datetime.datetime] = None
    completed_at: Optional[datetime.datetime] = None

    model_config = ConfigDict(from_attributes=True)

class QueueItemUpdate(BaseModel):
    """Schema for updating queue item status"""
    status: Optional[str] = None
    current_stage: Optional[str] = None
    progress_percent: Optional[int] = None
    error_message: Optional[str] = None
    conversation_id: Optional[int] = None
    started_at: Optional[datetime.datetime] = None
    completed_at: Optional[datetime.datetime] = None

class QueueStatusUpdate(BaseModel):
    """Schema for WebSocket status broadcasts"""
    id: int
    status: str
    current_stage: Optional[str] = None
    progress_percent: int
    error_message: Optional[str] = None
    conversation_id: Optional[int] = None

class QueueUploadResponse(BaseModel):
    """Response after successfully queuing an upload"""
    queue_id: int
    position: int
    message: str

# --- Search Schemas (Phase 5) ---
class ConversationSearchResult(BaseModel):
    """Search result for a conversation"""
    conversation_id: int
    similarity: float
    title: Optional[str] = None
    original_filename: Optional[str] = None
    created_at: datetime.datetime

    model_config = ConfigDict(from_attributes=True)

class SegmentSearchResult(BaseModel):
    """Search result for a transcript segment"""
    segment_id: int
    conversation_id: int
    similarity: float
    text: str
    start_time: str
    end_time: str
    speaker_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class SearchResponse(BaseModel):
    """Response for search endpoint"""
    results: List[ConversationSearchResult | SegmentSearchResult]
    query: str
    search_type: str
    limit: int
    threshold: float

# --- Dynamic Model Configuration Schemas (Phase 8 - Step 2.5) ---
class SummarizeRequest(BaseModel):
    """Request schema for summarizing conversations with optional model override"""
    model: Optional[str] = None  # Override default SUMMARY_MODEL
    max_tokens: Optional[int] = None  # Override default MAX_SUMMARY_TOKENS

    model_config = ConfigDict(from_attributes=True)

class RegenerateTitleRequest(BaseModel):
    """Request schema for regenerating conversation titles with optional model override"""
    model: Optional[str] = None  # Override default TITLE_MODEL or SUMMARY_MODEL

    model_config = ConfigDict(from_attributes=True)

class SummarizeResponse(BaseModel):
    """Response schema for summarize endpoint with cost tracking"""
    summary: str
    model_used: str
    cost_usd: float

class RegenerateTitleResponse(BaseModel):
    """Response schema for regenerate title endpoint with cost tracking"""
    title: str
    model_used: str
    cost_usd: float
