"""
Custom exception classes for domain-specific errors.

These exceptions provide consistent error handling across the application
and map to appropriate HTTP status codes.
"""
from fastapi import HTTPException, status


class ConversationNotFoundError(HTTPException):
    """Raised when a conversation is not found in the database."""

    def __init__(self, conversation_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation {conversation_id} not found"
        )


class SpeakerNotFoundError(HTTPException):
    """Raised when a speaker is not found in the database."""

    def __init__(self, speaker_id: int, conversation_id: int = None):
        detail = f"Speaker {speaker_id} not found"
        if conversation_id:
            detail += f" in conversation {conversation_id}"
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail
        )


class SegmentNotFoundError(HTTPException):
    """Raised when a transcript segment is not found in the database."""

    def __init__(self, segment_id: int, conversation_id: int = None):
        detail = f"Segment {segment_id} not found"
        if conversation_id:
            detail += f" in conversation {conversation_id}"
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail
        )


class TagNotFoundError(HTTPException):
    """Raised when a tag is not found in the database."""

    def __init__(self, tag_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tag {tag_id} not found"
        )


class TranscriptionError(HTTPException):
    """Raised when transcription processing fails."""

    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transcription failed: {message}"
        )


class TagValidationError(HTTPException):
    """Raised when tag validation fails (e.g., duplicate names, invalid hierarchy)."""

    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tag validation error: {message}"
        )


class FileOperationError(HTTPException):
    """Raised when file operations fail (upload, download, delete)."""

    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"File operation failed: {message}"
        )


class InvalidLanguageError(HTTPException):
    """Raised when an unsupported language code is provided."""

    def __init__(self, language: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported language code: '{language}'. Supported codes: 'en', 'ro', 'cs'"
        )
