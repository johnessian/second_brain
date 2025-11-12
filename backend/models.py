from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey, DateTime, Table, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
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
