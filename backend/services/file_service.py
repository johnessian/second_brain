"""
File service for handling file uploads and downloads.

Handles all file operations including saving uploads, deleting files,
and managing the upload directory.
"""
from pathlib import Path
from typing import Optional
import shutil
import os
import logging

logger = logging.getLogger(__name__)


class FileService:
    """Handles file operations for uploads and downloads."""

    def __init__(self, upload_directory: Path):
        """
        Initialize FileService with upload directory.

        Args:
            upload_directory: Path to directory for storing uploaded files
        """
        self.upload_directory = upload_directory
        self.upload_directory.mkdir(parents=True, exist_ok=True)

    def save_upload(self, filename: str, file_content) -> Path:
        """
        Save uploaded file with unique filename.

        Handles duplicate filenames by appending a counter.

        Args:
            filename: Original filename
            file_content: File object to save (must have read() method)

        Returns:
            Path to saved file

        Raises:
            Exception: If file save fails
        """
        # Sanitize filename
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
            # Clean up partial file if save failed
            if file_location.exists():
                file_location.unlink()
            logger.error(f"Failed to save file: {e}")
            raise

    def delete_file(self, file_path: str) -> bool:
        """
        Delete a file if it exists.

        Args:
            file_path: Path to file to delete

        Returns:
            True if file was deleted, False otherwise
        """
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Deleted file: {file_path}")
                return True
        except Exception as e:
            logger.error(f"Error deleting file {file_path}: {e}")
        return False

    def file_exists(self, file_path: str) -> bool:
        """
        Check if a file exists.

        Args:
            file_path: Path to file to check

        Returns:
            True if file exists, False otherwise
        """
        return file_path and os.path.exists(file_path)
