from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, DateTime, Table, Boolean, UniqueConstraint, JSON, Float, Numeric
from sqlalchemy.orm import relationship
from typing import Optional
import datetime
from sqlalchemy.sql import func
from .database import Base

# Association table for many-to-many relationship between Conversations and Tags
conversation_tag_association = Table(
    'conversation_tag',
    Base.metadata,
    Column('conversation_id', Integer, ForeignKey('conversations.id'), primary_key=True),
    Column('tag_id', Integer, ForeignKey('tags.id'), primary_key=True)
)

class Conversation(Base):
    __tablename__ = 'conversations'
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    summary = Column(Text, nullable=True)
    original_filename = Column(String, nullable=True) # Store the name of the uploaded file
    file_path = Column(String, nullable=True) # Store path to audio or original transcript file
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    speakers = relationship("Speaker", back_populates="conversation", cascade="all, delete-orphan")
    transcript_segments = relationship("TranscriptSegment", back_populates="conversation", cascade="all, delete-orphan")
    tags = relationship("Tag", secondary=conversation_tag_association, back_populates="conversations")
    embeddings = relationship("ConversationEmbedding", back_populates="conversation", cascade="all, delete-orphan")

    def get_latest_embedding(self, model_name: Optional[str] = None) -> Optional["ConversationEmbedding"]:
        """
        Get the most recent embedding for this conversation.

        Args:
            model_name: Optional filter by embedding model name

        Returns:
            Latest ConversationEmbedding or None if no embeddings exist
        """
        if not self.embeddings:
            return None

        filtered = self.embeddings
        if model_name:
            filtered = [e for e in self.embeddings if e.embedding_model == model_name]
            if not filtered:
                return None

        return max(filtered, key=lambda e: e.created_at)

    def has_embedding(self, model_name: Optional[str] = None) -> bool:
        """
        Check if conversation has an embedding.

        Args:
            model_name: Optional filter by embedding model name

        Returns:
            True if conversation has at least one embedding (optionally matching model_name)
        """
        if model_name:
            return any(e.embedding_model == model_name for e in self.embeddings)
        return len(self.embeddings) > 0

class Speaker(Base):
    __tablename__ = 'speakers'
    id = Column(Integer, primary_key=True, index=True)
    # Original name identified by diarization (e.g., SPEAKER_00)
    original_name = Column(String, index=True)
    # User-defined friendly name (e.g., "John Doe")
    friendly_name = Column(String, index=True)
    conversation_id = Column(Integer, ForeignKey('conversations.id'))

    conversation = relationship("Conversation", back_populates="speakers")
    segments = relationship("TranscriptSegment", back_populates="speaker")

class TranscriptSegment(Base):
    __tablename__ = 'transcript_segments'
    id = Column(Integer, primary_key=True, index=True)
    text = Column(Text, nullable=False)
    start_time = Column(String) # Store as string or float? String for flexibility initially.
    end_time = Column(String)
    speaker_id = Column(Integer, ForeignKey('speakers.id'))
    conversation_id = Column(Integer, ForeignKey('conversations.id'))

    speaker = relationship("Speaker", back_populates="segments")
    conversation = relationship("Conversation", back_populates="transcript_segments")
    embeddings = relationship("SegmentEmbedding", back_populates="segment", cascade="all, delete-orphan")

    def get_latest_embedding(self, model_name: Optional[str] = None) -> Optional["SegmentEmbedding"]:
        """
        Get the most recent embedding for this segment.

        Args:
            model_name: Optional filter by embedding model name

        Returns:
            Latest SegmentEmbedding or None if no embeddings exist
        """
        if not self.embeddings:
            return None

        filtered = self.embeddings
        if model_name:
            filtered = [e for e in self.embeddings if e.embedding_model == model_name]
            if not filtered:
                return None

        return max(filtered, key=lambda e: e.created_at)

    def has_embedding(self, model_name: Optional[str] = None) -> bool:
        """
        Check if segment has an embedding.

        Args:
            model_name: Optional filter by embedding model name

        Returns:
            True if segment has at least one embedding (optionally matching model_name)
        """
        if model_name:
            return any(e.embedding_model == model_name for e in self.embeddings)
        return len(self.embeddings) > 0

class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(64), nullable=False)
    parent_id = Column(Integer, ForeignKey("tags.id", ondelete="CASCADE"), nullable=True)
    is_special = Column(Boolean, default=False, nullable=False)

    parent = relationship("Tag", remote_side=[id], backref="children", cascade="all,delete")

    __table_args__ = (
        UniqueConstraint('parent_id', 'name', name='uq_tag_parent_name'),
    )
    conversations = relationship("Conversation", secondary=conversation_tag_association, back_populates="tags")

class TranscriptionQueue(Base):
    __tablename__ = 'transcription_queue'

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey('conversations.id'), nullable=True, index=True)

    # Upload information
    upload_method = Column(String, nullable=False)  # 'file', 'url', 'youtube'
    original_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=True)  # Set after file is saved/downloaded
    source_url = Column(String, nullable=True)  # For URL and YouTube uploads
    language = Column(String, nullable=True)  # Forced language (en, ro, cs) or None for auto-detect

    # Queue status tracking
    status = Column(String, default='pending', nullable=False, index=True)
    # Status values: pending, downloading, transcribing, aligning, diarizing, title_generating, completed, failed, cancelled
    current_stage = Column(String, nullable=True)  # Human-readable stage description
    progress_percent = Column(Integer, default=0)  # 0-100
    error_message = Column(Text, nullable=True)
    marked_for_deletion = Column(Boolean, default=False, nullable=False)  # Flag for graceful cancellation

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationship to conversation (set when conversation is created)
    conversation = relationship("Conversation", backref="queue_entries")


class ConversationEmbedding(Base):
    """
    Store conversation-level embeddings for semantic search.

    Embeddings are vector representations of entire conversations,
    used for high-level semantic search and conversation similarity.
    """
    __tablename__ = "conversation_embeddings"

    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    embedding = Column(JSON, nullable=False)  # Stored as JSON array of floats
    embedding_model = Column(String, nullable=False)  # e.g., "all-MiniLM-L6-v2"
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationship
    conversation = relationship("Conversation", back_populates="embeddings")


class SegmentEmbedding(Base):
    """
    Store segment-level embeddings for fine-grained semantic search.

    Embeddings are vector representations of individual transcript segments,
    enabling precise semantic search within conversations.
    """
    __tablename__ = "segment_embeddings"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("transcript_segments.id", ondelete="CASCADE"), nullable=False, index=True)
    embedding = Column(JSON, nullable=False)  # Stored as JSON array of floats
    embedding_model = Column(String, nullable=False)  # e.g., "all-MiniLM-L6-v2"
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationship
    segment = relationship("TranscriptSegment", back_populates="embeddings")


class EmbeddingMigrationStatus(Base):
    """
    Track embedding migration progress for existing conversations.

    Used when migrating legacy conversations (created before HybridRAG) to
    the new embedding infrastructure. Provides progress tracking, checkpointing,
    and resumable migration.

    Phase 7: Migration support for legacy conversations to HybridRAG.
    """
    __tablename__ = "embedding_migration_status"

    id = Column(Integer, primary_key=True, index=True)
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    total_conversations = Column(Integer, nullable=False)
    processed_conversations = Column(Integer, default=0, nullable=False)
    failed_conversations = Column(Integer, default=0, nullable=False)
    last_conversation_id = Column(Integer)  # Checkpoint for resumable migration
    status = Column(String(20), nullable=False, default="pending")  # pending, in_progress, completed, failed
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<EmbeddingMigrationStatus(id={self.id}, status={self.status}, progress={self.processed_conversations}/{self.total_conversations})>"

    def get_progress_percent(self) -> float:
        """Calculate migration progress percentage."""
        if self.total_conversations == 0:
            return 0.0
        return (self.processed_conversations / self.total_conversations) * 100


class MetricEvent(Base):
    """
    Store metric events for monitoring and observability.

    Generic event storage for tracking system metrics including:
    - Embedding generation performance
    - Search query latency
    - Error rates
    - API usage

    Phase 8: Monitoring & Observability
    """
    __tablename__ = "metric_events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # embedding, search, error, api_call
    event_name = Column(String(100), nullable=False)  # Specific event name
    value = Column(Float, nullable=True)  # Numeric value (latency, count, etc.)
    event_metadata = Column(JSON, nullable=True)  # Flexible additional data
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    def __repr__(self):
        return f"<MetricEvent(id={self.id}, type={self.event_type}, name={self.event_name}, value={self.value})>"


class ApiUsage(Base):
    """
    Track API usage and costs for external services.

    Records API calls to:
    - OpenAI (GPT models for summarization, title generation)
    - HuggingFace (if applicable)

    Enables cost tracking and optimization.

    Phase 8: Monitoring & Observability
    """
    __tablename__ = "api_usage"

    id = Column(Integer, primary_key=True, index=True)
    service = Column(String(50), nullable=False, index=True)  # openai, hf
    endpoint = Column(String(100), nullable=True)  # API endpoint
    tokens_used = Column(Integer, nullable=True)  # For OpenAI
    cost_usd = Column(Numeric(precision=10, scale=6), nullable=True)  # Estimated cost in USD
    request_metadata = Column(JSON, nullable=True)  # Request details
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    def __repr__(self):
        return f"<ApiUsage(id={self.id}, service={self.service}, tokens={self.tokens_used}, cost=${self.cost_usd})>"


class ErrorLog(Base):
    """
    Store error logs with full stack traces for debugging.

    Captures:
    - API endpoint where error occurred
    - Exception type and message
    - HTTP status code
    - Full stack trace
    - Sanitized request data (PII removed)
    - Error fingerprint for deduplication

    Phase 8: Monitoring & Observability
    Phase 12: Added status_code and error_fingerprint for improved error tracking
    """
    __tablename__ = "error_logs"

    id = Column(Integer, primary_key=True, index=True)
    endpoint = Column(String(200), nullable=True)  # API endpoint
    error_type = Column(String(100), nullable=True, index=True)  # Exception class name
    error_message = Column(Text, nullable=True)  # Error message
    status_code = Column(Integer, nullable=True, index=True)  # HTTP status code (400, 404, 500, etc.)
    stack_trace = Column(Text, nullable=True)  # Full traceback
    request_data = Column(JSON, nullable=True)  # Sanitized request data
    error_fingerprint = Column(String(32), nullable=True, index=True)  # MD5 hash for deduplication
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    def __repr__(self):
        return f"<ErrorLog(id={self.id}, type={self.error_type}, status={self.status_code}, endpoint={self.endpoint})>"
