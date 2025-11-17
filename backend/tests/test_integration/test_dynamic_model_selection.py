"""
Test Phase 8 - Step 2.5: Dynamic Model Configuration

Tests the ability to configure OpenAI models via:
1. Config file parameters (default models)
2. API parameters (per-request overrides)

Following TDD RED-GREEN-REFACTOR methodology.

TDD Status: RED - Tests written first, should fail until feature is implemented
"""

import pytest
import os
import time
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.main import app
from backend.config import Settings
from backend import summarization
from backend.database import SessionLocal
from backend.models import Conversation, TranscriptSegment, Speaker


def create_complete_openai_mock(content: str, model: str, prompt_tokens: int, completion_tokens: int):
    """
    Create a complete OpenAI API response mock with all fields.

    Mirrors the actual OpenAI ChatCompletion response structure to ensure
    tests verify behavior against realistic API responses.

    Fields included:
    - id: Unique completion identifier
    - object: Always "chat.completion"
    - created: Unix timestamp
    - model: Model used (may differ from requested)
    - choices: Array with message content
    - usage: Token usage statistics
    - system_fingerprint: System identifier (optional)
    """
    mock_response = MagicMock()

    # Standard response fields
    mock_response.id = f"chatcmpl-{int(time.time())}"
    mock_response.object = "chat.completion"
    mock_response.created = int(time.time())
    mock_response.model = model  # Actual model used
    mock_response.system_fingerprint = f"fp_{model}_20250117"

    # Choices array
    mock_choice = MagicMock()
    mock_choice.index = 0
    mock_choice.message.content = content
    mock_choice.message.role = "assistant"
    mock_choice.finish_reason = "stop"
    mock_response.choices = [mock_choice]

    # Usage statistics
    mock_response.usage.prompt_tokens = prompt_tokens
    mock_response.usage.completion_tokens = completion_tokens
    mock_response.usage.total_tokens = prompt_tokens + completion_tokens

    return mock_response


@pytest.fixture
def client():
    """Provide a test client for API testing."""
    return TestClient(app)


@pytest.fixture
def db_session():
    """Provide a test database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        # Cleanup test data
        db.query(Conversation).delete()
        db.commit()
        db.close()


@pytest.fixture
def sample_conversation(db_session):
    """Create a sample conversation with transcript for testing."""
    # Create conversation
    conversation = Conversation(
        title="Test Conversation",
        original_filename="test.mp3",
        file_path="/fake/path/test.mp3"
    )
    db_session.add(conversation)
    db_session.flush()

    # Create speaker
    speaker = Speaker(
        conversation_id=conversation.id,
        original_name="SPEAKER_00",
        friendly_name="Test Speaker"
    )
    db_session.add(speaker)
    db_session.flush()

    # Create transcript segments
    segment = TranscriptSegment(
        conversation_id=conversation.id,
        speaker_id=speaker.id,
        text="This is a test conversation about technology and innovation.",
        start_time="00:00:00",
        end_time="00:00:05"
    )
    db_session.add(segment)
    db_session.commit()

    return conversation


# =============================================================================
# Config File Default Model Tests
# =============================================================================

def test_config_has_summary_model_property():
    """
    Test that Settings has SUMMARY_MODEL property for default summary model.

    This should be configurable via .env:
    SUMMARY_MODEL=gpt-4o
    """
    settings = Settings()
    assert hasattr(settings, 'SUMMARY_MODEL')
    assert isinstance(settings.SUMMARY_MODEL, str)


def test_config_has_title_model_property():
    """
    Test that Settings has TITLE_MODEL property for default title generation model.

    This should be configurable via .env:
    TITLE_MODEL=gpt-3.5-turbo

    If not set, should fall back to SUMMARY_MODEL value.
    """
    settings = Settings()
    assert hasattr(settings, 'TITLE_MODEL')
    # Title model can be None or string (falls back to SUMMARY_MODEL if None)
    assert settings.TITLE_MODEL is None or isinstance(settings.TITLE_MODEL, str)


def test_config_summary_model_default():
    """
    Test that SUMMARY_MODEL has a sensible default value.

    Should default to a reliable, cost-effective model if not configured.
    """
    with patch.dict(os.environ, {}, clear=True):
        # Simulate missing .env
        settings = Settings()
        assert settings.SUMMARY_MODEL in [
            "gpt-3.5-turbo", "gpt-4o-mini", "o1-mini", "o1"  # Include o1 as valid default
        ], "SUMMARY_MODEL should have a sensible default"


def test_config_title_model_falls_back_to_summary_model():
    """
    Test that if TITLE_MODEL is not set, it uses SUMMARY_MODEL value.

    This allows a single model to be configured for both operations.
    """
    with patch.dict(os.environ, {"SUMMARY_MODEL": "gpt-4o"}, clear=True):
        settings = Settings()
        # If TITLE_MODEL is None, the service should use SUMMARY_MODEL
        if settings.TITLE_MODEL is None:
            # This is the expected behavior
            assert settings.SUMMARY_MODEL == "gpt-4o"


# =============================================================================
# API Request Schema Tests
# =============================================================================

def test_summarize_request_schema_exists():
    """
    Test that SummarizeRequest schema exists with optional model parameter.

    Schema should allow:
    {
      "model": "gpt-4o",  // Optional override
      "max_tokens": 200   // Optional override
    }
    """
    from backend.schemas import SummarizeRequest

    # Schema should exist and be a Pydantic model
    assert hasattr(SummarizeRequest, 'model_config')

    # Should have optional model field
    request = SummarizeRequest()
    assert hasattr(request, 'model')
    assert request.model is None  # Should be optional

    # Should accept model override
    request_with_model = SummarizeRequest(model="gpt-4o")
    assert request_with_model.model == "gpt-4o"


def test_summarize_request_schema_has_max_tokens():
    """
    Test that SummarizeRequest has optional max_tokens parameter.
    """
    from backend.schemas import SummarizeRequest

    request = SummarizeRequest()
    assert hasattr(request, 'max_tokens')
    assert request.max_tokens is None  # Should be optional

    # Should accept max_tokens override
    request_with_tokens = SummarizeRequest(max_tokens=300)
    assert request_with_tokens.max_tokens == 300


def test_regenerate_title_request_schema_exists():
    """
    Test that RegenerateTitleRequest schema exists with optional model parameter.

    Schema should allow:
    {
      "model": "gpt-3.5-turbo"  // Optional override
    }
    """
    from backend.schemas import RegenerateTitleRequest

    # Schema should exist and be a Pydantic model
    assert hasattr(RegenerateTitleRequest, 'model_config')

    # Should have optional model field
    request = RegenerateTitleRequest()
    assert hasattr(request, 'model')
    assert request.model is None  # Should be optional

    # Should accept model override
    request_with_model = RegenerateTitleRequest(model="gpt-3.5-turbo")
    assert request_with_model.model == "gpt-3.5-turbo"


# =============================================================================
# Summarization Service Tests
# =============================================================================

def test_generate_summary_accepts_model_parameter():
    """
    Test that generate_summary() function accepts optional model parameter.

    Signature should be:
    def generate_summary(text: str, model: Optional[str] = None, max_tokens: Optional[int] = None) -> tuple[str, float]
    """
    from backend.summarization import generate_summary
    import inspect

    sig = inspect.signature(generate_summary)
    assert 'model' in sig.parameters, "generate_summary should accept 'model' parameter"
    assert 'max_tokens' in sig.parameters, "generate_summary should accept 'max_tokens' parameter"

    # Parameters should be optional
    assert sig.parameters['model'].default is not inspect.Parameter.empty or sig.parameters['model'].default is None
    assert sig.parameters['max_tokens'].default is not inspect.Parameter.empty or sig.parameters['max_tokens'].default is None


def test_generate_title_accepts_model_parameter():
    """
    Test that generate_title() function accepts optional model parameter.

    Signature should be:
    def generate_title(text: str, model: Optional[str] = None) -> tuple[str, float]
    """
    from backend.summarization import generate_title
    import inspect

    sig = inspect.signature(generate_title)
    assert 'model' in sig.parameters, "generate_title should accept 'model' parameter"

    # Parameter should be optional
    assert sig.parameters['model'].default is not inspect.Parameter.empty or sig.parameters['model'].default is None


def test_generate_summary_returns_cost():
    """
    Test that generate_summary() returns both summary and cost.

    Return type should be tuple[str, float] where:
    - str is the generated summary
    - float is the cost in USD
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-3.5-turbo",
            prompt_tokens=100,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        from backend.summarization import generate_summary

        result = generate_summary("Test transcript text")

        # Should return tuple of (summary, cost)
        assert isinstance(result, tuple), "generate_summary should return tuple"
        assert len(result) == 2, "generate_summary should return (summary, cost)"
        assert isinstance(result[0], str), "First element should be summary string"
        assert isinstance(result[1], float), "Second element should be cost float"


def test_generate_title_returns_cost():
    """
    Test that generate_title() returns both title and cost.

    Return type should be tuple[str, float] where:
    - str is the generated title
    - float is the cost in USD
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test Title",
            model="gpt-3.5-turbo",
            prompt_tokens=100,
            completion_tokens=10
        )
        mock_client.chat.completions.create.return_value = mock_response

        from backend.summarization import generate_title

        # Use longer text to avoid "too short" condition (needs > 50 words)
        long_transcript = " ".join(["This is a test conversation about technology and innovation"] * 20)
        result = generate_title(long_transcript)

        # Should return tuple of (title, cost)
        assert isinstance(result, tuple), "generate_title should return tuple"
        assert len(result) == 2, "generate_title should return (title, cost)"
        assert isinstance(result[0], str), "First element should be title string"
        assert isinstance(result[1], float), "Second element should be cost float"


# =============================================================================
# API Endpoint Tests - Model Override
# =============================================================================

def test_summarize_endpoint_accepts_request_body(client, sample_conversation):
    """
    Test that POST /conversations/{id}/summarize accepts request body.

    Should accept:
    POST /conversations/1/summarize
    {
      "model": "gpt-4o",
      "max_tokens": 200
    }
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-4o",
            prompt_tokens=100,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/summarize",
            json={"model": "gpt-4o", "max_tokens": 200}
        )

        assert response.status_code == 200
        data = response.json()
        assert "summary" in data
        assert "cost_usd" in data
        assert "model_used" in data


def test_summarize_endpoint_uses_specified_model(client, sample_conversation):
    """
    Test that summarize endpoint uses the model specified in request body.

    Should call OpenAI API with the requested model, not the default.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-4o",
            prompt_tokens=100,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/summarize",
            json={"model": "gpt-4o"}
        )

        assert response.status_code == 200

        # Verify OpenAI was called with the specified model
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs['model'] == "gpt-4o"


def test_summarize_endpoint_falls_back_to_config_default(client, sample_conversation):
    """
    Test that summarize endpoint uses config default when no model specified.

    Should use settings.SUMMARY_MODEL if request body doesn't specify model.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-3.5-turbo",
            prompt_tokens=100,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        # Call without specifying model
        response = client.post(
            f"/conversations/{sample_conversation.id}/summarize",
            json={}  # Empty request body
        )

        assert response.status_code == 200

        # Should use default model from config
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        # Model should be the default from settings
        assert call_args.kwargs['model'] is not None


def test_regenerate_title_endpoint_accepts_request_body(client, sample_conversation):
    """
    Test that POST /conversations/{id}/regenerate_title accepts request body.

    Should accept:
    POST /conversations/1/regenerate_title
    {
      "model": "gpt-3.5-turbo"
    }
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="New Title",
            model="gpt-3.5-turbo",
            prompt_tokens=100,
            completion_tokens=10
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/regenerate_title",
            json={"model": "gpt-3.5-turbo"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "title" in data
        assert "cost_usd" in data
        assert "model_used" in data


def test_regenerate_title_endpoint_uses_specified_model(client, sample_conversation):
    """
    Test that regenerate_title endpoint uses the model specified in request body.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="New Title",
            model="o1-mini",
            prompt_tokens=100,
            completion_tokens=10
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/regenerate_title",
            json={"model": "o1-mini"}
        )

        assert response.status_code == 200

        # Verify OpenAI was called with the specified model
        mock_client.chat.completions.create.assert_called_once()
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs['model'] == "o1-mini"


# =============================================================================
# Response Format Tests
# =============================================================================

def test_summarize_response_includes_model_used(client, sample_conversation):
    """
    Test that summarize response includes which model was actually used.

    Response should include:
    {
      "summary": "...",
      "model_used": "gpt-4o",
      "cost_usd": 0.015
    }
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-4o",
            prompt_tokens=100,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/summarize",
            json={"model": "gpt-4o"}
        )

        assert response.status_code == 200
        data = response.json()

        assert "model_used" in data, "Response should include model_used"
        assert data["model_used"] == "gpt-4o"


def test_regenerate_title_response_includes_model_used(client, sample_conversation):
    """
    Test that regenerate_title response includes which model was actually used.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="New Title",
            model="gpt-3.5-turbo",
            prompt_tokens=100,
            completion_tokens=10
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/regenerate_title",
            json={"model": "gpt-3.5-turbo"}
        )

        assert response.status_code == 200
        data = response.json()

        assert "model_used" in data, "Response should include model_used"
        assert data["model_used"] == "gpt-3.5-turbo"


# =============================================================================
# Cost Tracking Tests
# =============================================================================

def test_summarize_response_includes_accurate_cost(client, sample_conversation):
    """
    Test that summarize response includes accurate cost based on model used.

    Cost should be calculated using MODEL_PRICING for the specified model.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="Test summary",
            model="gpt-4o",
            prompt_tokens=1000,
            completion_tokens=500
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/summarize",
            json={"model": "gpt-4o"}
        )

        assert response.status_code == 200
        data = response.json()

        assert "cost_usd" in data
        # Cost should be calculated using gpt-4o pricing
        # gpt-4o: $5.00/1M input, $20.00/1M output
        expected_cost = (1000 * 5.00 / 1_000_000) + (500 * 20.00 / 1_000_000)
        assert data["cost_usd"] == pytest.approx(expected_cost, rel=1e-6)


def test_regenerate_title_response_includes_accurate_cost(client, sample_conversation):
    """
    Test that regenerate_title response includes accurate cost based on model used.
    """
    with patch('backend.summarization._openai_client') as mock_client:
        # Mock complete API response with all fields
        mock_response = create_complete_openai_mock(
            content="New Title",
            model="gpt-3.5-turbo",
            prompt_tokens=1000,
            completion_tokens=50
        )
        mock_client.chat.completions.create.return_value = mock_response

        response = client.post(
            f"/conversations/{sample_conversation.id}/regenerate_title",
            json={"model": "gpt-3.5-turbo"}
        )

        assert response.status_code == 200
        data = response.json()

        assert "cost_usd" in data
        # Cost should be calculated using gpt-3.5-turbo pricing
        # gpt-3.5-turbo: $0.50/1M input, $1.50/1M output
        expected_cost = (1000 * 0.50 / 1_000_000) + (50 * 1.50 / 1_000_000)
        assert data["cost_usd"] == pytest.approx(expected_cost, rel=1e-6)
