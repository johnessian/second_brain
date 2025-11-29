"""
OpenAI API error path tests - Phase 13 Week 5 Task 5.1

Tests proper handling of:
- Rate limit errors (429)
- Timeout errors
- Invalid API key errors
- Network failures
"""
import pytest
from unittest.mock import patch, MagicMock
from openai import (
    OpenAIError,
    APIError,
    RateLimitError,
    AuthenticationError,
    APITimeoutError,
    APIConnectionError,
)

# Import the functions we're testing
from backend.summarization import generate_summary, generate_title


class TestOpenAIRateLimitErrors:
    """Test handling of rate limit (429) errors."""

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_rate_limit_error(self, mock_client):
        """Summary generation should gracefully handle rate limit errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = RateLimitError(
            message="Rate limit exceeded",
            response=MagicMock(status_code=429),
            body={"error": {"message": "Rate limit exceeded"}}
        )

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_rate_limit_error(self, mock_client):
        """Title generation should gracefully handle rate limit errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = RateLimitError(
            message="Rate limit exceeded",
            response=MagicMock(status_code=429),
            body={"error": {"message": "Rate limit exceeded"}}
        )

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAITimeoutErrors:
    """Test handling of API timeout errors."""

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_timeout_error(self, mock_client):
        """Summary generation should gracefully handle timeout errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APITimeoutError(
            request=MagicMock()
        )

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_timeout_error(self, mock_client):
        """Title generation should gracefully handle timeout errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APITimeoutError(
            request=MagicMock()
        )

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAIAuthenticationErrors:
    """Test handling of invalid API key errors."""

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_auth_error(self, mock_client):
        """Summary generation should gracefully handle authentication errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = AuthenticationError(
            message="Invalid API key",
            response=MagicMock(status_code=401),
            body={"error": {"message": "Invalid API key"}}
        )

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_auth_error(self, mock_client):
        """Title generation should gracefully handle authentication errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = AuthenticationError(
            message="Invalid API key",
            response=MagicMock(status_code=401),
            body={"error": {"message": "Invalid API key"}}
        )

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAINetworkErrors:
    """Test handling of network connection failures."""

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_connection_error(self, mock_client):
        """Summary generation should gracefully handle network connection errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APIConnectionError(
            request=MagicMock()
        )

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_connection_error(self, mock_client):
        """Title generation should gracefully handle network connection errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APIConnectionError(
            request=MagicMock()
        )

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAIGenericErrors:
    """Test handling of generic API errors."""

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_generic_api_error(self, mock_client):
        """Summary generation should gracefully handle generic API errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APIError(
            message="Internal server error",
            request=MagicMock(),
            body={"error": {"message": "Internal server error"}}
        )

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_generic_api_error(self, mock_client):
        """Title generation should gracefully handle generic API errors."""
        # Arrange
        mock_client.chat.completions.create.side_effect = APIError(
            message="Internal server error",
            request=MagicMock(),
            body={"error": {"message": "Internal server error"}}
        )

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_summary_handles_unexpected_exception(self, mock_client):
        """Summary generation should gracefully handle unexpected exceptions."""
        # Arrange
        mock_client.chat.completions.create.side_effect = Exception("Unexpected error")

        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_handles_unexpected_exception(self, mock_client):
        """Title generation should gracefully handle unexpected exceptions."""
        # Arrange
        mock_client.chat.completions.create.side_effect = Exception("Unexpected error")

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAIClientNotAvailable:
    """Test handling when OpenAI client is not available."""

    @patch('backend.summarization._openai_client', None)
    def test_generate_summary_without_client(self):
        """Summary generation should return None when client not available."""
        # Act
        result, cost = generate_summary("Test transcript text for summarization")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client', None)
    def test_generate_title_without_client(self):
        """Title generation should return None when client not available."""
        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0


class TestOpenAIEdgeCases:
    """Test edge cases for OpenAI API calls."""

    def test_generate_summary_with_empty_transcript(self):
        """Summary generation should return None for empty transcript."""
        # Act
        result, cost = generate_summary("")

        # Assert
        assert result is None
        assert cost == 0.0

    def test_generate_title_with_empty_transcript(self):
        """Title generation should return None for empty transcript."""
        # Act
        result, cost = generate_title("")

        # Assert
        assert result is None
        assert cost == 0.0

    def test_generate_title_with_short_transcript(self):
        """Title generation should return None for too-short transcript."""
        # Act - less than 10 words
        result, cost = generate_title("Hello world test")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_with_empty_response(self, mock_client):
        """Title generation should handle empty response from API."""
        # Arrange
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = ""
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 0
        mock_client.chat.completions.create.return_value = mock_response

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0

    @patch('backend.summarization._openai_client')
    def test_generate_title_with_whitespace_only_response(self, mock_client):
        """Title generation should handle whitespace-only response from API."""
        # Arrange
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "   \n\t  "
        mock_response.usage.prompt_tokens = 100
        mock_response.usage.completion_tokens = 5
        mock_client.chat.completions.create.return_value = mock_response

        # Act
        result, cost = generate_title("Test transcript text for title generation with enough words")

        # Assert
        assert result is None
        assert cost == 0.0
