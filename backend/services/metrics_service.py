"""
Metrics Service - Phase 8: Monitoring & Observability

Provides metrics collection, cost calculation, and analytics for the transcription system.

Features:
- Event recording (embeddings, searches, errors)
- API usage and cost tracking
- Error logging with stack traces
- Aggregated metrics and analytics
- Dynamic model pricing with family inference
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.models import MetricEvent, ApiUsage, ErrorLog

logger = logging.getLogger(__name__)


# =============================================================================
# Model Pricing (2025 rates - per million tokens)
# Updated: 2025-11-16 with comprehensive model list
# Source: OpenAI API Pricing (https://openai.com/api/pricing/)
# =============================================================================

MODEL_PRICING = {
    # -------------------------------------------------------------------------
    # GPT-5 Family (Flagship - Latest Generation)
    # Context: Up to 256K tokens, multimodal (text, image, audio, video)
    # -------------------------------------------------------------------------
    "gpt-5": {
        "input": 1.25 / 1_000_000,   # $1.25 per 1M tokens
        "output": 10.00 / 1_000_000, # $10.00 per 1M tokens
    },
    "gpt-5-mini": {
        "input": 0.25 / 1_000_000,   # $0.25 per 1M tokens
        "output": 2.00 / 1_000_000,  # $2.00 per 1M tokens
    },
    "gpt-5-nano": {
        "input": 0.05 / 1_000_000,   # $0.05 per 1M tokens
        "output": 0.40 / 1_000_000,  # $0.40 per 1M tokens
    },

    # -------------------------------------------------------------------------
    # GPT-4.1 Family (Million-Token Context)
    # Context: 1M tokens input, 32K tokens output
    # -------------------------------------------------------------------------
    "gpt-4.1": {
        "input": 2.00 / 1_000_000,   # $2.00 per 1M tokens
        "output": 8.00 / 1_000_000,  # $8.00 per 1M tokens
    },
    "gpt-4.1-mini": {
        "input": 0.50 / 1_000_000,   # $0.50 per 1M tokens (estimated)
        "output": 2.00 / 1_000_000,  # $2.00 per 1M tokens (estimated)
    },
    "gpt-4.1-nano": {
        "input": 0.10 / 1_000_000,   # $0.10 per 1M tokens
        "output": 0.40 / 1_000_000,  # $0.40 per 1M tokens
    },

    # -------------------------------------------------------------------------
    # GPT-4o Family (Omni Models)
    # Multimodal with vision, faster than GPT-4
    # -------------------------------------------------------------------------
    "gpt-4o": {
        "input": 5.00 / 1_000_000,   # $5.00 per 1M tokens ($2.50 cached)
        "output": 20.00 / 1_000_000, # $20.00 per 1M tokens
    },
    "gpt-4o-mini": {
        "input": 0.60 / 1_000_000,   # $0.60 per 1M tokens ($0.30 cached)
        "output": 2.40 / 1_000_000,  # $2.40 per 1M tokens
    },

    # -------------------------------------------------------------------------
    # GPT-4 Family (Classic)
    # Original GPT-4 models
    # -------------------------------------------------------------------------
    "gpt-4": {
        "input": 30.00 / 1_000_000,  # $30 per 1M tokens
        "output": 60.00 / 1_000_000, # $60 per 1M tokens
    },
    "gpt-4-turbo": {
        "input": 10.00 / 1_000_000,  # $10 per 1M tokens
        "output": 30.00 / 1_000_000, # $30 per 1M tokens
    },
    "gpt-4-turbo-preview": {
        "input": 10.00 / 1_000_000,  # $10 per 1M tokens
        "output": 30.00 / 1_000_000, # $30 per 1M tokens
    },
    "gpt-4-32k": {
        "input": 60.00 / 1_000_000,  # $60 per 1M tokens
        "output": 120.00 / 1_000_000,# $120 per 1M tokens
    },

    # -------------------------------------------------------------------------
    # GPT-3.5 Family
    # Legacy models, still cost-effective for simple tasks
    # -------------------------------------------------------------------------
    "gpt-3.5-turbo": {
        "input": 0.50 / 1_000_000,   # $0.50 per 1M tokens
        "output": 1.50 / 1_000_000,  # $1.50 per 1M tokens
    },
    "gpt-3.5-turbo-16k": {
        "input": 3.00 / 1_000_000,   # $3.00 per 1M tokens
        "output": 4.00 / 1_000_000,  # $4.00 per 1M tokens
    },

    # -------------------------------------------------------------------------
    # o-Series (Reasoning Models)
    # Optimized for deep reasoning with extended "thinking" time
    # -------------------------------------------------------------------------
    "o1": {
        "input": 15.00 / 1_000_000,  # $15 per 1M tokens
        "output": 60.00 / 1_000_000, # $60 per 1M tokens
    },
    "o1-preview": {
        "input": 15.00 / 1_000_000,  # $15 per 1M tokens
        "output": 60.00 / 1_000_000, # $60 per 1M tokens
    },
    "o1-mini": {
        "input": 3.00 / 1_000_000,   # $3 per 1M tokens
        "output": 12.00 / 1_000_000, # $12 per 1M tokens
    },
    "o3": {
        "input": 15.00 / 1_000_000,  # $15 per 1M tokens (estimated, superseded by GPT-5)
        "output": 60.00 / 1_000_000, # $60 per 1M tokens (estimated)
    },
    "o3-mini": {
        "input": 3.00 / 1_000_000,   # $3 per 1M tokens (estimated)
        "output": 12.00 / 1_000_000, # $12 per 1M tokens (estimated)
    },
    "o4-mini": {
        "input": 2.00 / 1_000_000,   # $2 per 1M tokens (estimated)
        "output": 8.00 / 1_000_000,  # $8 per 1M tokens (estimated)
    },

    # -------------------------------------------------------------------------
    # Embedding Models
    # For vector embeddings (not chat completion)
    # Note: These use total tokens, not input/output distinction
    # -------------------------------------------------------------------------
    "text-embedding-3-small": {
        "input": 0.02 / 1_000_000,   # $0.02 per 1M tokens
        "output": 0.0,                # Embeddings don't have output cost
    },
    "text-embedding-3-large": {
        "input": 0.13 / 1_000_000,   # $0.13 per 1M tokens
        "output": 0.0,                # Embeddings don't have output cost
    },
    "text-embedding-ada-002": {
        "input": 0.10 / 1_000_000,   # $0.10 per 1M tokens (legacy model)
        "output": 0.0,                # Embeddings don't have output cost
    },
}


def _get_family_pricing(model: str) -> Dict[str, float]:
    """
    Infer pricing from model family for unknown models.

    This allows new models (e.g., "o5", "gpt-6") to use pricing from their family
    based on model name patterns.

    Model Family Priority (most specific first):
    1. GPT-5 family (gpt-5*)
    2. GPT-4.1 family (gpt-4.1*)
    3. GPT-4o family (gpt-4o*)
    4. GPT-4 family (gpt-4*)
    5. GPT-3.5 family (gpt-3.5*)
    6. o-series (o1, o3, o4, o5, etc.)
    7. Embedding models (text-embedding*)
    8. Default fallback -> gpt-3.5-turbo

    Args:
        model: Model name

    Returns:
        Dict with 'input' and 'output' pricing per token
    """
    model_lower = model.lower()

    # GPT-5 family (latest flagship)
    if model_lower.startswith("gpt-5"):
        if "nano" in model_lower:
            return MODEL_PRICING["gpt-5-nano"]
        elif "mini" in model_lower:
            return MODEL_PRICING["gpt-5-mini"]
        else:
            return MODEL_PRICING["gpt-5"]

    # GPT-4.1 family (million-token context)
    elif model_lower.startswith("gpt-4.1"):
        if "nano" in model_lower:
            return MODEL_PRICING["gpt-4.1-nano"]
        elif "mini" in model_lower:
            return MODEL_PRICING["gpt-4.1-mini"]
        else:
            return MODEL_PRICING["gpt-4.1"]

    # GPT-4o family (omni models)
    elif model_lower.startswith("gpt-4o"):
        if "mini" in model_lower:
            return MODEL_PRICING["gpt-4o-mini"]
        else:
            return MODEL_PRICING["gpt-4o"]

    # GPT-4 family (classic)
    elif model_lower.startswith("gpt-4"):
        if "turbo" in model_lower:
            return MODEL_PRICING["gpt-4-turbo"]
        elif "32k" in model_lower:
            return MODEL_PRICING["gpt-4-32k"]
        else:
            return MODEL_PRICING["gpt-4"]

    # GPT-3.5 family
    elif model_lower.startswith("gpt-3.5"):
        if "16k" in model_lower:
            return MODEL_PRICING["gpt-3.5-turbo-16k"]
        else:
            return MODEL_PRICING["gpt-3.5-turbo"]

    # o-series reasoning models (o1, o3, o4, o5, etc.)
    elif model_lower.startswith("o"):
        # Check for mini variants first
        if "mini" in model_lower:
            # Try specific mini model, fallback to o1-mini
            if model_lower.startswith("o1"):
                return MODEL_PRICING["o1-mini"]
            elif model_lower.startswith("o3"):
                return MODEL_PRICING["o3-mini"]
            elif model_lower.startswith("o4"):
                return MODEL_PRICING["o4-mini"]
            else:
                # Generic o-mini -> use o1-mini pricing
                return MODEL_PRICING["o1-mini"]
        else:
            # Standard o-series models -> use o1 pricing
            return MODEL_PRICING["o1"]

    # Embedding models
    elif "embedding" in model_lower:
        if "large" in model_lower:
            return MODEL_PRICING["text-embedding-3-large"]
        elif "small" in model_lower or "3" in model_lower:
            return MODEL_PRICING["text-embedding-3-small"]
        else:
            # Legacy embedding model
            return MODEL_PRICING["text-embedding-ada-002"]

    # Default fallback (conservative pricing)
    else:
        logger.warning(
            f"Unknown model family for '{model}', using gpt-3.5-turbo pricing as fallback"
        )
        return MODEL_PRICING["gpt-3.5-turbo"]


def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """
    Calculate OpenAI API cost in USD using 2025 pricing.

    Supports dynamic model pricing with family inference:
    - Exact model match (e.g., "gpt-4o")
    - Model family inference (e.g., "o5" -> o1-preview pricing)
    - Fallback to gpt-3.5-turbo for unknown models

    Args:
        model: Model name (e.g., "gpt-4o", "o1-preview", "o5")
        input_tokens: Number of input/prompt tokens
        output_tokens: Number of output/completion tokens

    Returns:
        Total cost in USD (float)
    """
    # Try exact model match first
    if model in MODEL_PRICING:
        pricing = MODEL_PRICING[model]
    else:
        # Infer from model family
        pricing = _get_family_pricing(model)
        logger.info(f"Model '{model}' not in pricing table, using family pricing")

    input_cost = input_tokens * pricing["input"]
    output_cost = output_tokens * pricing["output"]

    return input_cost + output_cost


# =============================================================================
# Metrics Service
# =============================================================================

class MetricsService:
    """
    Service for collecting and analyzing metrics.

    Provides methods for:
    - Recording metric events (embeddings, searches, etc.)
    - Tracking API usage and costs
    - Logging errors with stack traces
    - Aggregating metrics for analytics
    """

    def __init__(self, db: Session):
        """
        Initialize metrics service.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    # =========================================================================
    # Recording Methods
    # =========================================================================

    def record_event(
        self,
        event_type: str,
        event_name: str,
        value: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MetricEvent:
        """
        Record a metric event.

        Args:
            event_type: Type of event (embedding, search, error, api_call, latency)
            event_name: Specific event name (e.g., "text_embedded", "search_executed")
            value: Optional numeric value (latency, count, etc.)
            metadata: Optional additional data as JSON

        Returns:
            Created MetricEvent instance
        """
        event = MetricEvent(
            event_type=event_type,
            event_name=event_name,
            value=value,
            event_metadata=metadata
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        return event

    def record_latency(self, operation: str, duration_ms: float) -> MetricEvent:
        """
        Record operation latency.

        Args:
            operation: Operation name (e.g., "embedding_generation", "search_query")
            duration_ms: Duration in milliseconds

        Returns:
            Created MetricEvent instance
        """
        return self.record_event(
            event_type="latency",
            event_name=operation,
            value=duration_ms
        )

    def record_api_usage(
        self,
        service: str,
        endpoint: str,
        tokens: int,
        cost: float,
        metadata: Optional[Dict[str, Any]] = None
    ) -> ApiUsage:
        """
        Record API usage and cost.

        Args:
            service: Service name (e.g., "openai", "hf")
            endpoint: API endpoint (e.g., "chat/gpt-4o")
            tokens: Total tokens used
            cost: Cost in USD
            metadata: Optional request metadata

        Returns:
            Created ApiUsage instance
        """
        usage = ApiUsage(
            service=service,
            endpoint=endpoint,
            tokens_used=tokens,
            cost_usd=cost,
            request_metadata=metadata
        )

        self.db.add(usage)
        self.db.commit()
        self.db.refresh(usage)

        return usage

    def record_error(
        self,
        endpoint: str,
        error_type: str,
        error_message: str,
        status_code: int,
        stack_trace: Optional[str] = None,
        request_data: Optional[Dict[str, Any]] = None,
        error_fingerprint: Optional[str] = None
    ) -> ErrorLog:
        """
        Record error with stack trace.

        Args:
            endpoint: API endpoint where error occurred
            error_type: Exception class name
            error_message: Error message
            status_code: HTTP status code (400, 404, 500, etc.)
            stack_trace: Full traceback (optional, for 5xx errors)
            request_data: Sanitized request data (optional)
            error_fingerprint: MD5 hash for deduplication (optional)

        Returns:
            Created ErrorLog instance
        """
        error_log = ErrorLog(
            endpoint=endpoint,
            error_type=error_type,
            error_message=error_message,
            status_code=status_code,
            stack_trace=stack_trace,
            request_data=request_data,
            error_fingerprint=error_fingerprint
        )

        self.db.add(error_log)
        # Note: Caller is responsible for commit() in background tasks
        # self.db.commit()  # Removed - handled by exception handlers
        # self.db.refresh(error_log)  # Removed - not needed in background

        return error_log

    def get_error_fingerprint(
        self,
        error_type: str,
        endpoint: str,
        stack_trace: Optional[str] = None
    ) -> str:
        """
        Generate fingerprint for error deduplication.

        Uses MD5 hash of:
        - Error type
        - Endpoint
        - First 3 stack frames (if available)

        This groups errors with same root cause while ignoring line number variations.

        Args:
            error_type: Exception class name
            endpoint: API endpoint
            stack_trace: Full stack trace (optional)

        Returns:
            32-character MD5 hex digest

        Example:
            >>> get_error_fingerprint("ValueError", "/api/search", stack_trace)
            "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6"
        """
        import hashlib

        # Use first 3 stack frames for fingerprinting (ignore line numbers)
        if stack_trace:
            lines = stack_trace.split('\n')[:6]  # First 3 frames ≈ 6 lines
            signature = f"{error_type}:{endpoint}:{''.join(lines)}"
        else:
            signature = f"{error_type}:{endpoint}"

        return hashlib.md5(signature.encode()).hexdigest()

    def should_log_error(
        self,
        fingerprint: str,
        window_seconds: int = 300
    ) -> bool:
        """
        Check if error should be logged (rate limiting via deduplication).

        Only logs first occurrence of each error pattern within time window.
        Prevents database bloat and alert fatigue from repeated errors.

        Args:
            fingerprint: Error fingerprint from get_error_fingerprint()
            window_seconds: Time window in seconds (default: 5 minutes)

        Returns:
            True if error should be logged, False if duplicate within window

        Example:
            >>> should_log_error("a1b2c3...", window_seconds=300)
            True  # First occurrence
            >>> should_log_error("a1b2c3...", window_seconds=300)  # 1 minute later
            False  # Duplicate within 5-minute window
        """
        from datetime import datetime, timedelta

        cutoff_time = datetime.utcnow() - timedelta(seconds=window_seconds)

        recent_error = self.db.query(ErrorLog).filter(
            ErrorLog.error_fingerprint == fingerprint,
            ErrorLog.created_at >= cutoff_time
        ).first()

        return recent_error is None

    # =========================================================================
    # Aggregation Methods
    # =========================================================================

    def get_summary(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get overall system metrics summary.

        Args:
            since: Start time (optional)
            until: End time (optional)

        Returns:
            Dict with summary metrics
        """
        # Build query filters
        event_query = self.db.query(MetricEvent)
        api_query = self.db.query(ApiUsage)
        error_query = self.db.query(ErrorLog)

        if since:
            event_query = event_query.filter(MetricEvent.created_at >= since)
            api_query = api_query.filter(ApiUsage.created_at >= since)
            error_query = error_query.filter(ErrorLog.created_at >= since)

        if until:
            event_query = event_query.filter(MetricEvent.created_at <= until)
            api_query = api_query.filter(ApiUsage.created_at <= until)
            error_query = error_query.filter(ErrorLog.created_at <= until)

        # Count totals
        total_events = event_query.count()
        total_api_usage = api_query.count()
        total_errors = error_query.count()

        # Sum total cost
        total_cost = api_query.with_entities(
            func.sum(ApiUsage.cost_usd)
        ).scalar() or 0.0

        return {
            "total_events": total_events,
            "total_api_usage": total_api_usage,
            "total_errors": total_errors,
            "total_cost_usd": float(total_cost)
        }

    def get_embedding_metrics(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get embedding-specific metrics.

        Args:
            since: Start time (optional)
            until: End time (optional)

        Returns:
            Dict with embedding metrics
        """
        query = self.db.query(MetricEvent).filter(
            MetricEvent.event_type == "embedding"
        )

        if since:
            query = query.filter(MetricEvent.created_at >= since)
        if until:
            query = query.filter(MetricEvent.created_at <= until)

        events = query.all()

        total_embeddings = len(events)

        # Calculate average generation time
        times = [e.value for e in events if e.value is not None]
        avg_time = sum(times) / len(times) if times else 0.0

        # Count PII detections
        pii_count = sum(
            1 for e in events
            if e.event_metadata and e.event_metadata.get("pii_detected")
        )

        return {
            "total_embeddings": total_embeddings,
            "average_generation_time_ms": avg_time,
            "pii_detections": pii_count
        }

    def get_search_metrics(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get search-specific metrics.

        Args:
            since: Start time (optional)
            until: End time (optional)

        Returns:
            Dict with search metrics
        """
        query = self.db.query(MetricEvent).filter(
            MetricEvent.event_type == "search"
        )

        if since:
            query = query.filter(MetricEvent.created_at >= since)
        if until:
            query = query.filter(MetricEvent.created_at <= until)

        events = query.all()

        total_searches = len(events)

        # Calculate average latency
        latencies = [e.value for e in events if e.value is not None]
        avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

        return {
            "total_searches": total_searches,
            "average_latency_ms": avg_latency
        }

    def get_cost_metrics(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get cost metrics grouped by service.

        Args:
            since: Start time (optional)
            until: End time (optional)

        Returns:
            Dict with cost metrics
        """
        query = self.db.query(ApiUsage)

        if since:
            query = query.filter(ApiUsage.created_at >= since)
        if until:
            query = query.filter(ApiUsage.created_at <= until)

        usage_records = query.all()

        total_cost = sum(float(u.cost_usd) for u in usage_records)

        # Group by service
        costs_by_service = {}
        for record in usage_records:
            if record.service not in costs_by_service:
                costs_by_service[record.service] = {
                    "total_cost_usd": 0.0,
                    "total_tokens": 0,
                    "total_requests": 0
                }

            costs_by_service[record.service]["total_cost_usd"] += float(record.cost_usd)
            costs_by_service[record.service]["total_tokens"] += record.tokens_used or 0
            costs_by_service[record.service]["total_requests"] += 1

        return {
            "total_cost_usd": total_cost,
            "costs_by_service": costs_by_service
        }

    def get_error_metrics(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get error metrics.

        Args:
            since: Start time (optional)
            until: End time (optional)

        Returns:
            Dict with error metrics
        """
        query = self.db.query(ErrorLog)

        if since:
            query = query.filter(ErrorLog.created_at >= since)
        if until:
            query = query.filter(ErrorLog.created_at <= until)

        error_logs = query.all()

        total_errors = len(error_logs)

        # Group by error type
        errors_by_type = {}
        for error in error_logs:
            error_type = error.error_type or "Unknown"
            errors_by_type[error_type] = errors_by_type.get(error_type, 0) + 1

        return {
            "total_errors": total_errors,
            "errors_by_type": errors_by_type
        }
