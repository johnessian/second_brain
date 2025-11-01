"""
Unit tests for FileService.

Tests all file operations including:
- File upload with deduplication
- File deletion
- File existence checking
"""
import pytest
import tempfile
import shutil
from pathlib import Path
from io import BytesIO

from backend.services.file_service import FileService


class TestFileService:
    """Test suite for FileService."""

    @pytest.fixture
    def temp_dir(self):
        """Create a temporary directory for testing."""
        temp_path = Path(tempfile.mkdtemp())
        yield temp_path
        # Cleanup after test
        if temp_path.exists():
            shutil.rmtree(temp_path)

    @pytest.fixture
    def file_service(self, temp_dir):
        """Create FileService instance with temp directory."""
        return FileService(temp_dir)

    def test_init_creates_directory(self, temp_dir):
        """Test that FileService creates upload directory if it doesn't exist."""
        # Remove the directory
        shutil.rmtree(temp_dir)
        assert not temp_dir.exists()

        # Create service - should recreate directory
        service = FileService(temp_dir)
        assert temp_dir.exists()
        assert service.upload_directory == temp_dir

    def test_save_upload_simple(self, file_service, temp_dir):
        """Test saving a simple file."""
        filename = "test.txt"
        content = b"Hello, World!"
        file_obj = BytesIO(content)

        result_path = file_service.save_upload(filename, file_obj)

        assert result_path.exists()
        assert result_path.name == filename
        assert result_path.parent == temp_dir
        with result_path.open("rb") as f:
            assert f.read() == content

    def test_save_upload_sanitizes_filename(self, file_service, temp_dir):
        """Test that spaces in filename are replaced with underscores."""
        filename = "test file with spaces.txt"
        content = b"content"
        file_obj = BytesIO(content)

        result_path = file_service.save_upload(filename, file_obj)

        assert result_path.name == "test_file_with_spaces.txt"
        assert result_path.exists()

    def test_save_upload_handles_duplicates(self, file_service, temp_dir):
        """Test that duplicate filenames are handled with counter."""
        filename = "test.txt"
        content1 = b"First file"
        content2 = b"Second file"
        content3 = b"Third file"

        # Save first file
        path1 = file_service.save_upload(filename, BytesIO(content1))
        assert path1.name == "test.txt"

        # Save second file with same name
        path2 = file_service.save_upload(filename, BytesIO(content2))
        assert path2.name == "test_1.txt"

        # Save third file with same name
        path3 = file_service.save_upload(filename, BytesIO(content3))
        assert path3.name == "test_2.txt"

        # Verify all files exist with correct content
        assert path1.exists()
        assert path2.exists()
        assert path3.exists()
        with path1.open("rb") as f:
            assert f.read() == content1
        with path2.open("rb") as f:
            assert f.read() == content2
        with path3.open("rb") as f:
            assert f.read() == content3

    def test_save_upload_preserves_extension(self, file_service):
        """Test that file extension is preserved when handling duplicates."""
        filename = "document.pdf"

        path1 = file_service.save_upload(filename, BytesIO(b"content1"))
        path2 = file_service.save_upload(filename, BytesIO(b"content2"))

        assert path1.name == "document.pdf"
        assert path2.name == "document_1.pdf"

    def test_save_upload_raises_on_error(self, file_service):
        """Test that save_upload raises exception on failure."""
        filename = "test.txt"
        # Create a file object that will fail to read
        bad_file = BytesIO(b"content")
        bad_file.close()  # Close the file so read() fails

        with pytest.raises(ValueError):  # BytesIO raises ValueError when closed
            file_service.save_upload(filename, bad_file)

    def test_delete_file_existing(self, file_service, temp_dir):
        """Test deleting an existing file."""
        # Create a test file
        test_file = temp_dir / "test.txt"
        test_file.write_text("test content")
        assert test_file.exists()

        result = file_service.delete_file(str(test_file))

        assert result is True
        assert not test_file.exists()

    def test_delete_file_non_existing(self, file_service, temp_dir):
        """Test deleting a non-existing file returns False."""
        non_existing = temp_dir / "nonexistent.txt"
        assert not non_existing.exists()

        result = file_service.delete_file(str(non_existing))

        assert result is False

    def test_delete_file_none_path(self, file_service):
        """Test delete_file with None path returns False."""
        result = file_service.delete_file(None)
        assert result is False

    def test_delete_file_empty_path(self, file_service):
        """Test delete_file with empty string returns False."""
        result = file_service.delete_file("")
        assert result is False

    def test_file_exists_true(self, file_service, temp_dir):
        """Test file_exists returns True for existing file."""
        test_file = temp_dir / "test.txt"
        test_file.write_text("content")

        result = file_service.file_exists(str(test_file))

        assert result is True

    def test_file_exists_false(self, file_service, temp_dir):
        """Test file_exists returns False for non-existing file."""
        non_existing = temp_dir / "nonexistent.txt"

        result = file_service.file_exists(str(non_existing))

        assert result is False

    def test_file_exists_none_path(self, file_service):
        """Test file_exists with None path returns falsy value."""
        result = file_service.file_exists(None)
        assert not result

    def test_file_exists_empty_path(self, file_service):
        """Test file_exists with empty string returns falsy value."""
        result = file_service.file_exists("")
        assert not result

    def test_multiple_files_different_names(self, file_service, temp_dir):
        """Test saving multiple files with different names."""
        files = [
            ("file1.txt", b"content1"),
            ("file2.txt", b"content2"),
            ("file3.txt", b"content3"),
        ]

        paths = []
        for filename, content in files:
            path = file_service.save_upload(filename, BytesIO(content))
            paths.append(path)

        # Verify all files were saved
        assert len(paths) == 3
        for i, (path, (filename, content)) in enumerate(zip(paths, files)):
            assert path.exists()
            with path.open("rb") as f:
                assert f.read() == content
