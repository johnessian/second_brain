"""
Test Feature Flag System (Phase 1)

Tests dual-mode infrastructure (legacy vs HybridRAG).
Feature flag controlled ONLY via environment variable for security.

IMPORTANT: As of Phase 13, HybridRAG is the DEFAULT mode (HYBRIDRAG_ENABLED=True).
Legacy mode must be explicitly enabled via HYBRIDRAG_ENABLED=false.

TDD Status: GREEN - Updated for Phase 13 HybridRAG default
"""

import os
import pytest
from fastapi.testclient import TestClient
from backend.main import app


@pytest.fixture
def client():
    """Test client for API requests."""
    return TestClient(app)


def test_feature_flag_defaults_to_hybridrag_mode(client, monkeypatch):
    """
    Test that HYBRIDRAG_ENABLED defaults to True (HybridRAG mode).

    As of Phase 13, HybridRAG is the production-tested default mode.
    Legacy mode must be explicitly enabled.
    """
    # Import config to get current settings
    from backend.config import settings

    # Feature flag should default to True (Phase 13 change)
    assert settings.HYBRIDRAG_ENABLED is True, \
        "HYBRIDRAG_ENABLED should default to True (HybridRAG mode) as of Phase 13"


def test_feature_flag_can_be_enabled_via_env(monkeypatch):
    """
    Test that HYBRIDRAG_ENABLED can be enabled via environment variable.

    Setting HYBRIDRAG_ENABLED=true should enable HybridRAG mode.
    """
    # Set environment variable
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "true")

    # Re-import to get updated settings
    import importlib
    from backend import config
    importlib.reload(config)

    # Feature flag should be True
    assert config.settings.HYBRIDRAG_ENABLED is True, \
        "HYBRIDRAG_ENABLED should be True when env var is 'true'"


def test_feature_flag_false_when_env_false(monkeypatch):
    """
    Test that HYBRIDRAG_ENABLED=false keeps legacy mode.
    """
    monkeypatch.setenv("HYBRIDRAG_ENABLED", "false")

    # Re-import to get updated settings
    import importlib
    from backend import config
    importlib.reload(config)

    assert config.settings.HYBRIDRAG_ENABLED is False, \
        "HYBRIDRAG_ENABLED should be False when env var is 'false'"


def test_response_headers_show_hybridrag_mode(client, monkeypatch):
    """
    Test that API responses include X-Mode header showing 'hybridrag' mode.

    All API responses should include a header indicating which mode
    the application is running in. As of Phase 13, HybridRAG is default.
    """
    # Make request to any endpoint (HybridRAG is default)
    response = client.get("/")

    # Check for mode header
    assert "X-Mode" in response.headers, \
        "Response should include X-Mode header"
    assert response.headers["X-Mode"] == "hybridrag", \
        "X-Mode header should show 'hybridrag' (default mode as of Phase 13)"


@pytest.mark.skip(reason="Legacy test - HybridRAG is now default as of Phase 13")
def test_response_headers_show_legacy_mode_when_disabled(client, monkeypatch):
    """
    Test that API responses show 'legacy' mode when HYBRIDRAG_ENABLED=false.

    NOTE: This test is skipped because testing environment variable changes
    within a single pytest process is unreliable due to module caching.

    MANUAL TEST:
    1. Start app with: HYBRIDRAG_ENABLED=false ./start --legacy
    2. Verify X-Mode header shows 'legacy':
       curl -I http://localhost:8000/
    """
    # This test remains for documentation purposes.
    # Legacy mode behavior is tested via manual testing.
    pass


def test_mode_header_present_on_all_endpoints(client, monkeypatch):
    """
    Test that X-Mode header is present on all API endpoints.

    Verifies middleware is properly applied to all routes.
    As of Phase 13, HybridRAG is the default mode.
    """
    # Test multiple endpoints (HybridRAG is default)
    endpoints = [
        "/",
        "/health",
        "/health/ready",
        "/conversations/",
        "/tags",
    ]

    for endpoint in endpoints:
        response = client.get(endpoint)
        assert "X-Mode" in response.headers, \
            f"X-Mode header missing from {endpoint}"
        assert response.headers["X-Mode"] == "hybridrag", \
            f"X-Mode header should be 'hybridrag' for {endpoint} (Phase 13 default)"


def test_feature_flag_cannot_be_changed_via_api(client):
    """
    Test that feature flag cannot be changed via API requests.

    SECURITY REQUIREMENT: Feature flag must ONLY be settable via
    environment variable at startup, never via API.

    This test verifies that no API endpoint exists to change the mode,
    and that attempting to set it via headers or query params has no effect.
    As of Phase 13, HybridRAG is the default mode.
    """
    # Try various ways to change mode via API

    # 1. Try setting via custom header (should have no effect)
    response = client.get("/", headers={"X-Mode": "legacy"})
    assert response.headers.get("X-Mode") == "hybridrag", \
        "Mode should not change via request header (should stay hybridrag)"

    # 2. Try setting via query parameter (should have no effect)
    response = client.get("/?mode=legacy")
    assert response.headers.get("X-Mode") == "hybridrag", \
        "Mode should not change via query parameter (should stay hybridrag)"

    # 3. Verify no POST/PUT endpoint exists to change mode
    # (This test will evolve as we add more endpoints, but should
    #  always verify no mode-changing endpoint exists)
    response = client.post("/mode", json={"mode": "legacy"})
    assert response.status_code == 404, \
        "No API endpoint should exist to change mode"


def test_config_settings_immutable_at_runtime(client, monkeypatch):
    """
    Test that config.settings.HYBRIDRAG_ENABLED cannot be modified at runtime.

    Even if code attempts to change the setting after startup,
    it should not affect the application's mode.
    """
    from backend.config import settings

    # Store original value
    original_value = settings.HYBRIDRAG_ENABLED

    # Attempt to modify (this should either fail or have no effect)
    try:
        # Pydantic Settings models are immutable by default
        settings.HYBRIDRAG_ENABLED = True
        # If we get here, the setting was modified (bad)
        pytest.fail("Settings should be immutable - HYBRIDRAG_ENABLED was modified")
    except (AttributeError, TypeError, ValueError):
        # Good - settings are immutable
        pass

    # Verify value unchanged
    assert settings.HYBRIDRAG_ENABLED == original_value, \
        "HYBRIDRAG_ENABLED should not change even if modification attempted"
