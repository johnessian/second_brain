"""
Performance benchmark tests - Phase 13 Week 5 Task 5.5

Tests performance of:
- API endpoint response times
- Database query performance
- Service layer operations
- Repository operations

Run with: pytest tests/test_performance/test_benchmarks.py --benchmark-only
"""
import pytest
from unittest.mock import MagicMock, patch


class TestAPIEndpointBenchmarks:
    """Benchmark API endpoint response times."""

    def test_health_endpoint_performance(self, benchmark, client):
        """Benchmark health check endpoint."""
        result = benchmark(lambda: client.get("/health"))
        assert result.status_code == 200

    def test_health_ready_endpoint_performance(self, benchmark, client):
        """Benchmark readiness endpoint."""
        result = benchmark(lambda: client.get("/health/ready"))
        assert result.status_code == 200

    def test_conversations_list_empty_performance(self, benchmark, client):
        """Benchmark empty conversations list."""
        result = benchmark(lambda: client.get("/conversations/"))
        assert result.status_code == 200

    def test_tags_list_empty_performance(self, benchmark, client):
        """Benchmark empty tags list."""
        result = benchmark(lambda: client.get("/tags/"))
        assert result.status_code == 200

    def test_conversation_not_found_performance(self, benchmark, client):
        """Benchmark 404 response time."""
        result = benchmark(lambda: client.get("/conversations/99999"))
        assert result.status_code == 404


class TestDatabaseQueryBenchmarks:
    """Benchmark database query performance."""

    def test_conversation_repository_get_all_empty(self, benchmark, test_db):
        """Benchmark getting all conversations when empty."""
        from backend.repositories.conversation_repository import ConversationRepository

        repo = ConversationRepository(test_db)
        result = benchmark(lambda: repo.get_all())
        assert result == []

    def test_conversation_repository_get_by_id_not_found(self, benchmark, test_db):
        """Benchmark getting non-existent conversation."""
        from backend.repositories.conversation_repository import ConversationRepository

        repo = ConversationRepository(test_db)
        result = benchmark(lambda: repo.get_by_id(99999))
        assert result is None

    def test_speaker_repository_get_all_empty(self, benchmark, test_db):
        """Benchmark getting all speakers when empty."""
        from backend.repositories.speaker_repository import SpeakerRepository

        repo = SpeakerRepository(test_db)
        result = benchmark(lambda: repo.get_all())
        assert result == []

    def test_tag_repository_get_all_empty(self, benchmark, test_db):
        """Benchmark getting all tags when empty."""
        from backend.repositories.tag_repository import TagRepository

        repo = TagRepository(test_db)
        result = benchmark(lambda: repo.get_all())
        assert result == []


class TestDatabaseWriteBenchmarks:
    """Benchmark database write operations."""

    def test_conversation_create_performance(self, benchmark, test_db):
        """Benchmark conversation creation."""
        from backend.models import Conversation
        from backend.repositories.conversation_repository import ConversationRepository

        repo = ConversationRepository(test_db)
        counter = [0]

        def create_conversation():
            counter[0] += 1
            conv = Conversation(
                title=f"Benchmark Test {counter[0]}",
                original_filename=f"test_{counter[0]}.mp3",
                file_path=f"/test/path_{counter[0]}.mp3"
            )
            test_db.add(conv)
            test_db.flush()
            return conv

        result = benchmark(create_conversation)
        assert result.id is not None

    def test_tag_create_performance(self, benchmark, test_db):
        """Benchmark tag creation."""
        from backend.models import Tag

        counter = [0]

        def create_tag():
            counter[0] += 1
            tag = Tag(name=f"benchmarktag{counter[0]}")
            test_db.add(tag)
            test_db.flush()
            return tag

        result = benchmark(create_tag)
        assert result.id is not None


class TestServiceLayerBenchmarks:
    """Benchmark service layer operations."""

    def test_conversation_service_get_all(self, benchmark, test_db):
        """Benchmark ConversationService.get_all()."""
        from backend.services.conversation_service import ConversationService

        service = ConversationService(test_db)
        result = benchmark(lambda: service.get_all())
        assert isinstance(result, list)

    def test_tag_service_get_all(self, benchmark, test_db):
        """Benchmark TagService.get_all()."""
        from backend.services.tag_service import TagService

        service = TagService(test_db)
        result = benchmark(lambda: service.get_all())
        assert isinstance(result, list)

    def test_speaker_service_get_or_create_cached(self, benchmark, test_db):
        """Benchmark SpeakerService with cache hit."""
        from backend.services.speaker_service import SpeakerService
        from backend.models import Conversation, Speaker

        # Create a conversation
        conv = Conversation(
            title="Benchmark",
            original_filename="test.mp3",
            file_path="/test/path.mp3"
        )
        test_db.add(conv)
        test_db.commit()
        test_db.refresh(conv)

        service = SpeakerService(test_db)
        cache = {}

        # Pre-populate cache
        speaker = service.get_or_create_speaker(conv.id, "SPEAKER_01", cache)

        # Benchmark cache hit
        result = benchmark(lambda: service.get_or_create_speaker(conv.id, "SPEAKER_01", cache))
        assert result.original_name == "SPEAKER_01"


class TestEventBusBenchmarks:
    """Benchmark event bus operations."""

    def test_event_publish_no_handlers(self, benchmark):
        """Benchmark publishing event with no handlers."""
        from backend.events import event_bus, DomainEvent

        event = DomainEvent(
            event_type="test.benchmark",
            data={"key": "value"}
        )

        result = benchmark(lambda: event_bus.publish(event))
        # No handlers subscribed, so 0 handlers called
        assert result == 0

    def test_event_publish_with_handler(self, benchmark):
        """Benchmark publishing event with one handler."""
        from backend.events import EventBus, DomainEvent

        # Create a fresh event bus for this test
        bus = EventBus()
        handler_called = [0]

        @bus.subscribe("test.benchmark")
        def handler(event):
            handler_called[0] += 1

        event = DomainEvent(
            event_type="test.benchmark",
            data={"key": "value"}
        )

        result = benchmark(lambda: bus.publish(event))
        assert result == 1


class TestCostCalculationBenchmarks:
    """Benchmark cost calculation functions."""

    def test_calculate_cost_performance(self, benchmark):
        """Benchmark cost calculation function."""
        from backend.services.metrics_service import calculate_cost

        result = benchmark(lambda: calculate_cost("gpt-4", 1000, 500))
        assert isinstance(result, float)

    def test_calculate_cost_unknown_model(self, benchmark):
        """Benchmark cost calculation with fallback."""
        from backend.services.metrics_service import calculate_cost

        result = benchmark(lambda: calculate_cost("unknown-model", 1000, 500))
        assert isinstance(result, float)


class TestSummarizationMockBenchmarks:
    """Benchmark summarization functions (mocked)."""

    def test_generate_summary_empty_input(self, benchmark):
        """Benchmark generate_summary with empty input."""
        from backend.summarization import generate_summary

        result = benchmark(lambda: generate_summary(""))
        assert result == (None, 0.0)

    def test_generate_title_short_input(self, benchmark):
        """Benchmark generate_title with short input."""
        from backend.summarization import generate_title

        # Short input (less than 10 words)
        result = benchmark(lambda: generate_title("Hello world"))
        assert result == (None, 0.0)


class TestConfigurationBenchmarks:
    """Benchmark configuration access."""

    def test_settings_access_performance(self, benchmark):
        """Benchmark settings object attribute access."""
        from backend.config import settings

        result = benchmark(lambda: settings.DATABASE_URL)
        assert result is not None

    def test_multiple_settings_access(self, benchmark):
        """Benchmark accessing multiple settings."""
        from backend.config import settings

        def access_multiple():
            return (
                settings.DATABASE_URL,
                settings.OPENAI_API_KEY,
                settings.HF_TOKEN,
                settings.WHISPER_MODEL_SIZE,
            )

        result = benchmark(access_multiple)
        assert len(result) == 4
