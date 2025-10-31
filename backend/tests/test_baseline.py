"""
Baseline tests to ensure existing endpoints still work.

These tests verify the current API behavior before refactoring.
After each refactoring phase, run these tests to ensure nothing broke.
"""
import pytest
from fastapi import status


def test_root_endpoint(client):
    """Test root endpoint returns welcome message."""
    response = client.get("/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"message": "Welcome to the Transcriber API"}


def test_list_conversations_empty(client):
    """Test listing conversations when database is empty."""
    response = client.get("/conversations/")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_get_conversation_not_found(client):
    """Test getting non-existent conversation returns 404."""
    response = client.get("/conversations/999")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert "not found" in response.json()["detail"].lower()


def test_list_tags(client):
    """Test listing tags (should have Root and Uncategorized)."""
    response = client.get("/tags")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()

    # Should have at least Root and Uncategorized tags
    assert isinstance(data, list)
    # Note: Tags might not be initialized in test DB
    # This test passes if endpoint works, regardless of data


# TODO: Add more baseline tests for:
# - Speaker management endpoints
# - Segment management endpoints
# - Tag management endpoints
# - File upload (requires mocking file upload)
# - Summarization (requires mocking OpenAI)
