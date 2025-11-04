"""
Integration tests for health check endpoints.

Tests the liveness and readiness probes used for monitoring
and orchestration (Docker, Kubernetes, etc.).
"""
import pytest


class TestHealthEndpoints:
    """Test health check endpoints"""

    def test_health_endpoint_returns_healthy(self, client):
        """
        Test that /health endpoint returns healthy status.

        This is a liveness probe - should always succeed if app is running.
        """
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert data["service"] == "transcriber-api"

    def test_readiness_endpoint_checks_database(self, test_db, client):
        """
        Test that /health/ready endpoint checks database connection.

        This is a readiness probe - should succeed when dependencies are ready.
        """
        response = client.get("/health/ready")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert "components" in data
        assert "database" in data["components"]
        assert data["components"]["database"]["status"] == "healthy"

    def test_readiness_endpoint_reports_component_status(self, test_db, client):
        """
        Test that /health/ready endpoint includes detailed component status.
        """
        response = client.get("/health/ready")

        assert response.status_code == 200
        data = response.json()

        # Should include database status
        assert "database" in data["components"]
        db_status = data["components"]["database"]
        assert "status" in db_status
        assert "message" in db_status

        # Should include transcription model status
        assert "transcription_models" in data["components"]
        model_status = data["components"]["transcription_models"]
        assert "status" in model_status
        assert "message" in model_status
        # Status can be "healthy" (loaded) or "warning" (not loaded yet)
        assert model_status["status"] in ["healthy", "warning"]
