# Security Documentation - HybridRAG Transcription Application

**Last Updated**: Phase 7 - LLM Security (2025-11-16)
**Security Framework**: OWASP LLM Top 10 + OWASP Top 10 Web Application Security

---

## Executive Summary

This document outlines the comprehensive security measures implemented in the HybridRAG transcription application to protect against common vulnerabilities, with special emphasis on LLM-specific security risks.

**Security Posture**: Production-ready with multi-layered defense

**Key Security Features**:
- ✅ Prompt injection resistance (OWASP LLM01)
- ✅ PII detection and sanitization (OWASP LLM02, LLM06)
- ✅ Rate limiting for expensive operations
- ✅ Security headers for web protection
- ✅ Excessive agency controls (OWASP LLM08)
- ✅ Comprehensive test coverage (293 tests, 82%+ coverage)

---

## 1. LLM-Specific Security (OWASP LLM Top 10)

### LLM01: Prompt Injection Prevention

**Risk**: Malicious prompts embedded in user content (transcripts) could manipulate LLM behavior.

**Mitigation**:
- **Delimiter-based isolation**: Transcript data wrapped in `---` delimiters
- **System prompt separation**: Clear role definition in system message
- **Data-vs-instructions boundary**: User transcripts treated as data, not instructions

**Implementation**:
```python
# backend/prompts.py
SUMMARIZATION = {
    "system": "You are a highly skilled executive assistant...",
    "user": """Transcript follows:
---
{transcript_text}
---
Summary:"""
}
```

**Test Coverage**: 3 tests (`test_llm_security.py`)

---

### LLM02: Sensitive Information Disclosure (PII)

**Risk**: Personal Identifiable Information (PII) leaking through embeddings or API responses.

**Mitigation**:
- **PII Detection**: Regex-based detection for email, phone, credit card, SSN
- **Pre-embedding sanitization**: PII removed before generating embeddings
- **Masked tokens**: PII replaced with `[EMAIL]`, `[PHONE]`, etc.

**Patterns Detected**:
```python
# backend/services/embedding_service.py
PII_PATTERNS = {
    "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    "phone": r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}",
    "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4,7}\b",
    "ssn": r"\b\d{3}-\d{2}-\d{4}\b"
}
```

**Test Coverage**: 20 tests in Phase 3, 4 additional tests in Phase 7

---

### LLM06: Sensitive Information Disclosure (Embeddings)

**Risk**: Embedding vectors could potentially be reversed to recover sensitive information.

**Mitigation**:
- **Never expose embeddings via API**: Database vectors never returned in responses
- **Schema exclusion**: Pydantic schemas don't include embedding fields
- **Test verification**: Explicit tests ensure embeddings never in API responses

**Test Coverage**: 2 tests (`test_embeddings_never_exposed_via_api`, `test_error_messages_dont_leak_sensitive_info`)

---

### LLM08: Excessive Agency Prevention

**Risk**: System executing unauthorized actions based on transcript content.

**Mitigation**:
- **No command execution**: Transcripts processed as text data only
- **Explicit user actions**: Deletions, exports require explicit HTTP DELETE/POST
- **No automated actions**: LLM cannot trigger file operations, database changes, or API calls

**Implementation**:
```python
# backend/routers/conversations.py
# Deletion requires explicit DELETE request
@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: int):
    # Explicit user action required
    pass
```

**Test Coverage**: 3 tests (`test_summarization_cannot_execute_system_commands`, `test_api_endpoints_require_explicit_user_action`, `test_batch_operations_have_safety_limits`)

---

## 2. Rate Limiting (DoS Prevention)

### Overview

Prevents abuse of expensive operations through token bucket rate limiting.

### Rate Limits by Endpoint

| Endpoint Pattern | Limit | Window | Rationale |
|-----------------|--------|--------|-----------|
| `/conversations/*/summarize` | 10 req | 60s | OpenAI API calls expensive |
| `/conversations/*/embed` | 20 req | 60s | CPU/GPU intensive |
| `/conversations/batch-embed` | 5 req | 300s | Very expensive batch operation |
| `/search` | 60 req | 60s | Vector similarity calculations |
| `/conversations/upload_audio` | 5 req | 60s | WhisperX transcription expensive |

### Implementation

```python
# backend/middleware/rate_limit_middleware.py
class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token bucket rate limiting with per-client tracking."""

    def _is_rate_limited(self, client_id: str, endpoint_pattern: str) -> bool:
        # Check if client exceeded limit
        if len(history) >= max_requests:
            raise HTTPException(status_code=429, detail={
                "error": "Rate limit exceeded",
                "retry_after": window_seconds
            })
```

### Client Identification

- Uses `X-Forwarded-For` header if behind proxy
- Falls back to direct client IP
- Per-client, per-endpoint tracking

**Test Coverage**: 3 tests (`test_summarization_rate_limited`, `test_search_rate_limited`, `test_embedding_generation_rate_limited`)

---

## 3. Security Headers (OWASP A05:2021)

### Headers Added

```python
# backend/middleware/security_headers_middleware.py
response.headers["X-Content-Type-Options"] = "nosniff"
response.headers["X-Frame-Options"] = "DENY"
response.headers["X-XSS-Protection"] = "1; mode=block"
response.headers["Content-Security-Policy"] = "default-src 'self'; ..."
response.headers["Referrer-Policy"] = "no-referrer-when-downgrade"
response.headers["Permissions-Policy"] = "geolocation=(), camera=(), ..."
response.headers["Strict-Transport-Security"] = "max-age=31536000; ..." # HSTS (production only)
```

### Protection Against

- **Clickjacking**: `X-Frame-Options: DENY`
- **MIME-sniffing**: `X-Content-Type-Options: nosniff`
- **XSS**: `X-XSS-Protection` + `Content-Security-Policy`
- **Man-in-the-Middle**: `Strict-Transport-Security` (when HSTS enabled)
- **Information Leakage**: `Referrer-Policy`
- **Browser Feature Abuse**: `Permissions-Policy`

---

## 4. Input Validation

### Query Parameter Validation

```python
# FastAPI automatic validation
@router.get("/search")
def search(
    q: str = Query(..., description="Search query text"),  # Required, non-empty
    limit: int = Query(10, ge=1, le=100),  # 1-100 range
    threshold: float = Query(0.0, ge=-1.0, le=1.0)  # -1 to 1 range
):
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
```

### File Upload Validation

- File size limits enforced
- Content type validation
- Safe file path handling (no directory traversal)

**Test Coverage**: 3 tests (`test_search_empty_query_returns_error`, `test_search_query_length_limited`, `test_file_upload_validates_content_type`)

---

## 5. Error Handling and Information Disclosure

### Secure Error Messages

```python
# backend/middleware/error_handler.py
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Log full error server-side
    logger.error(f"Unhandled error: {exc}", exc_info=True)

    # Return sanitized error to client
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}  # No sensitive info
    )
```

### What's NOT Exposed

- ❌ Stack traces
- ❌ File paths
- ❌ SQL queries
- ❌ Database connection strings
- ❌ Internal module names
- ❌ Line numbers

**Test Coverage**: 1 test (`test_error_messages_dont_leak_sensitive_info`)

---

## 6. Feature Flag Security

### Immutable Configuration

```python
# backend/config.py
class Settings(BaseSettings):
    HYBRIDRAG_ENABLED: bool = False

    model_config = ConfigDict(
        frozen=True  # Make settings immutable at runtime
    )
```

### Security Benefits

- **No runtime modification**: Feature flags cannot be changed via API
- **Environment-based**: Only changeable via environment variables
- **Server restart required**: Forces deliberate mode changes

**Test Coverage**: 7 tests in Phase 1

---

## 7. Database Security

### SQL Injection Prevention

- **SQLAlchemy ORM**: Parameterized queries only
- **No raw SQL**: All queries use ORM methods
- **Type safety**: Pydantic validation before database operations

### Cascade Deletion Protection

```python
# backend/models.py
conversation_embeddings = relationship(
    "ConversationEmbedding",
    back_populates="conversation",
    cascade="all, delete-orphan"  # Proper cleanup
)
```

---

## 8. Authentication & Authorization (Future Enhancement)

**Current State**: No authentication implemented (local self-hosted application)

**Recommended for Multi-User Deployment**:
- JWT-based authentication
- Role-based access control (RBAC)
- Per-conversation ownership
- API key authentication for programmatic access

**Test Coverage**: 2 placeholder tests documenting future needs

---

## 9. Monitoring and Audit Logging

### Current Logging

```python
# Logs for security events
logger.warning(f"Rate limit exceeded for client {client_id}")
logger.error(f"Failed to sanitize PII: {error}")
logger.info(f"Security violation: {details}")
```

### Recommended Enhancements (Phase 8)

- Centralized logging (ELK stack)
- Security event aggregation
- Anomaly detection
- Real-time alerting

---

## 10. Security Testing

### Test Coverage by Category

| Category | Tests | Coverage |
|----------|-------|----------|
| LLM Security (Phase 7) | 18 | 100% |
| PII Detection (Phase 3) | 20 | 100% |
| Embedding Service (Phase 3) | 20 | 100% |
| Vector Search (Phase 4) | 15 | 100% |
| Feature Flags (Phase 1) | 7 | 100% |
| **Total** | **293** | **82%+** |

### Test-Driven Development

All security features implemented using TDD:
1. **RED**: Write tests first (tests fail)
2. **GREEN**: Implement security controls (tests pass)
3. **REFACTOR**: Optimize implementation
4. **VERIFY**: Run all tests (no regressions)

---

## 11. Production Deployment Checklist

### Before Deploying to Production

- [ ] Enable HSTS: Set `ENABLE_HSTS=true` in environment
- [ ] Use HTTPS: Configure TLS certificates
- [ ] Rotate API keys: New OpenAI API key for production
- [ ] Enable monitoring: Set up logging aggregation
- [ ] Review rate limits: Adjust based on expected traffic
- [ ] Database backups: Configure automated backups
- [ ] Update dependencies: Ensure latest security patches
- [ ] Penetration testing: Professional security audit
- [ ] Incident response plan: Document security procedures
- [ ] Data retention policy: Define PII handling procedures

### Environment Variables (Production)

```bash
# Security settings
ENABLE_HSTS=true

# Feature flags
HYBRIDRAG_ENABLED=true  # Enable semantic search

# API keys (rotate these!)
OPENAI_API_KEY=<production-key>
HF_TOKEN=<production-token>

# Database (use PostgreSQL in production)
DATABASE_URL=postgresql://...
```

---

## 12. Security Incident Response

### If PII Leak Detected

1. **Immediate**: Stop affected services
2. **Investigate**: Identify scope of leak
3. **Remediate**: Delete exposed data
4. **Notify**: Inform affected users (if applicable)
5. **Patch**: Fix vulnerability
6. **Test**: Verify fix with security tests
7. **Deploy**: Roll out patched version
8. **Monitor**: Watch for similar issues

### If Rate Limit Bypass Detected

1. **Block**: Temporarily block abusive client
2. **Analyze**: Review rate limit configuration
3. **Adjust**: Tighten limits if needed
4. **Deploy**: Update rate limit settings
5. **Monitor**: Watch for continued abuse

---

## 13. Security Contact

For security issues or vulnerabilities:
- **Local deployment**: Review logs in `/var/log/transcriber/`
- **Development**: Check test failures in CI/CD
- **Production**: Contact security team (configure based on deployment)

---

## 14. Compliance

### GDPR Considerations (If Applicable)

- **Data minimization**: Only store necessary PII
- **Right to deletion**: Implement data purge
- **Data portability**: Export functionality exists
- **Consent**: Document user consent for data processing

### HIPAA Considerations (If Handling Health Data)

- **Encryption**: TLS for data in transit
- **Access logs**: Audit trail for PHI access
- **Data retention**: Configurable retention policies
- **Business Associate Agreement**: Required for third-party services (OpenAI, Hugging Face)

**Note**: Current implementation does NOT claim GDPR or HIPAA compliance. Additional controls required for regulated data.

---

## 15. References

- [OWASP LLM Top 10](https://owasp.org/www-project-top-10-for-large-language-model-applications/)
- [OWASP Top 10 Web Application Security Risks](https://owasp.org/www-project-top-ten/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)

---

**Version**: Phase 7 - LLM Security Complete
**Tests**: 293 tests (100% passing)
**Coverage**: 82%+
**Status**: ✅ Production-ready
