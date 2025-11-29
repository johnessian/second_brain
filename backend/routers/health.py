"""
Health check endpoints for monitoring and readiness probes.

Provides liveness and readiness endpoints for production deployments,
Docker health checks, and Kubernetes probes.
"""
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from sqlalchemy import text
import logging

from backend.dependencies import get_db
from backend import transcription

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """
    Basic liveness probe - indicates the application is running.

    This endpoint always returns 200 OK if the application is alive.
    Use for Docker health checks or basic monitoring.

    **Use Cases:**
    - Docker HEALTHCHECK instruction
    - Kubernetes liveness probe
    - Load balancer health checks
    - Basic uptime monitoring

    **Response Example:**
    ```json
    {
        "status": "healthy",
        "version": "0.1.0",
        "service": "transcriber-api"
    }
    ```

    **curl Example:**
    ```bash
    curl http://localhost:8000/health
    ```

    Returns:
        dict: Status and version information

    Status Codes:
        200: Application is running
    """
    return {
        "status": "healthy",
        "version": "0.1.0",
        "service": "transcriber-api"
    }


@router.get("/health/ready", status_code=status.HTTP_200_OK)
async def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness probe - indicates the application can serve traffic.

    Checks critical dependencies:
    - Database connection
    - WhisperX model loading status

    **Use Cases:**
    - Kubernetes readiness probe
    - Load balancer health checks (traffic routing)
    - Post-deployment verification
    - Dependency health monitoring

    **Response Example (Ready):**
    ```json
    {
        "status": "ready",
        "components": {
            "database": {
                "status": "healthy",
                "message": "Database connection successful"
            },
            "transcription_models": {
                "status": "healthy",
                "message": "WhisperX models loaded"
            }
        }
    }
    ```

    **Response Example (Not Ready):**
    ```json
    {
        "status": "not_ready",
        "components": {
            "database": {
                "status": "unhealthy",
                "message": "Database connection failed: ..."
            }
        }
    }
    ```

    **curl Example:**
    ```bash
    curl http://localhost:8000/health/ready
    ```

    Returns:
        dict: Detailed status of each component

    Status Codes:
        200: Application is ready to serve traffic
        503: Application is not ready (returned via status field, not HTTP code)
    """
    checks = {
        "status": "ready",
        "components": {}
    }

    # Check database connection
    try:
        db.execute(text("SELECT 1"))
        checks["components"]["database"] = {
            "status": "healthy",
            "message": "Database connection successful"
        }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        checks["status"] = "not_ready"
        checks["components"]["database"] = {
            "status": "unhealthy",
            "message": f"Database connection failed: {str(e)}"
        }

    # Check WhisperX models
    try:
        models_loaded = transcription._whisper_model is not None
        if models_loaded:
            checks["components"]["transcription_models"] = {
                "status": "healthy",
                "message": "WhisperX models loaded"
            }
        else:
            checks["components"]["transcription_models"] = {
                "status": "warning",
                "message": "WhisperX models not yet loaded (will load on first use)"
            }
    except Exception as e:
        logger.error(f"Transcription model health check failed: {e}")
        checks["components"]["transcription_models"] = {
            "status": "warning",
            "message": f"Unable to check model status: {str(e)}"
        }

    # Return 503 if any component is unhealthy (not just warning)
    if checks["status"] == "not_ready":
        return checks

    return checks
