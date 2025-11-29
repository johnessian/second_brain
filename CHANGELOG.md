# Changelog

All notable changes to the Transcriber application are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [Phase 13] - 2025-11-29

### Phase 13: Technical Debt Sprint

A comprehensive 6-week sprint addressing technical debt, modernizing architecture, and establishing production-ready infrastructure.

### Added

#### Architecture & Infrastructure
- **Repository Pattern** - Clean data access layer with BaseRepository and specialized repositories for Conversation, Speaker, Segment, and Tag entities
- **Event Bus System** - Domain event publishing/subscribing for loose coupling between services (15 event types)
- **Docker Support** - Production-ready Dockerfile for backend and frontend, docker-compose.yml with GPU passthrough
- **CI/CD Pipeline** - GitHub Actions workflow for testing, linting, security scanning, and Docker builds
- **Architecture Decision Records** - 5 ADRs documenting key architectural choices

#### Testing
- **Error Path Tests** - 56 tests covering OpenAI API, WhisperX, and database failure scenarios
- **OWASP Security Tests** - 30 tests for SQL injection, XSS, CSRF, path traversal prevention
- **Performance Benchmarks** - 22 tests with pytest-benchmark for API and database operations
- **Concurrency Tests** - 12 tests for race conditions and connection pool behavior

#### Documentation
- **Comprehensive Endpoint Docs** - All API endpoints documented with curl examples and response formats
- **Deployment Guide** - Complete deployment documentation including Docker, reverse proxy, SSL, monitoring
- **CHANGELOG** - This file documenting all changes

#### Frontend
- **Error Boundary Component** - Catches JavaScript errors and displays fallback UI

### Changed

#### AI Models (Week 2)
- **WhisperX** upgraded from 3.3.1 to 3.7.4
- **Whisper Model** changed from large-v2 to large-v3-turbo (6x faster transcription)
- **Pyannote Audio** upgraded from 3.3.2 to 3.4.0 (eliminates deprecation warnings)
- **Model Version Logging** added at startup

#### Configuration (Week 3)
- All `os.getenv()` calls migrated to centralized `backend/config.py`
- Type-safe configuration with Pydantic Settings validation
- Feature flags converted to boolean types
- Hardcoded values extracted to configuration

#### Code Quality (Week 1)
- Deprecated `datetime.utcnow()` replaced with `datetime.now(timezone.utc)`
- Database session management improved with proper rollback/finally blocks
- Duplicate `get_db()` function removed (kept only in dependencies.py)

### Fixed

#### Security (Week 1)
- **cryptography** updated to 46.0.3 (CVE fixes)
- **certifi** updated to 2025.11.12
- **idna** updated to 3.11
- Database connection leaks prevented with proper session cleanup

#### Dependencies
- All dependencies pinned with tested version numbers
- Pyannote version mismatch resolved (eliminates 11 deprecation warnings)

### Security

- OWASP Top 10 coverage with dedicated security tests
- SQL injection prevention verified across all endpoints
- XSS prevention at API level (JSON responses)
- Path traversal protection documented
- Input validation for all user-provided data

### Performance

- Transcription: ~6x faster with large-v3-turbo model
- VRAM usage: Reduced from ~10GB to ~6GB
- API endpoints benchmarked with pytest-benchmark
- Database query performance tested

### Documentation

- `docs/DEPLOYMENT.md` - Complete deployment guide
- `docs/adr/` - Architecture Decision Records
  - ADR-001: SQLite Database Choice
  - ADR-002: WhisperX for Transcription
  - ADR-003: Sentence Transformers for Embeddings
  - ADR-004: Repository Pattern Architecture
  - ADR-005: In-Memory Queue vs Celery
- `CLAUDE.md` - Updated with Phase 13 changes

---

## [Pre-Phase 13] - Prior to 2025-11-29

### Completed Phases

| Phase | Description |
|-------|-------------|
| Phase 0 | Project initialization |
| Phase 1-4 | Core transcription features |
| Phase 5 | Tag management system |
| Phase 6 | HybridRAG semantic search |
| Phase 7 | Queue-based processing |
| Phase 8 | Metrics and observability |
| Phase 12 | Additional features |

### Features Established

- Audio transcription with WhisperX
- Speaker diarization with Pyannote
- AI-powered title and summary generation with OpenAI
- Hierarchical tag system
- WebSocket-based queue progress updates
- Google Drive export (SRT format)
- Health check endpoints (liveness/readiness)
- Metrics collection and display

---

## Future Releases

### Planned: Phase 14 - Model Benchmarking & Evaluation

- Model detection system for HuggingFace
- Automated benchmarking framework
- WER (Word Error Rate) calculation
- Comparison dashboard
- A/B testing for model upgrades

### Planned: Phase 9 - Advanced Error Handling

- OpenAI retry queue
- Protocol versioning
- Hijack detection
- Enhanced input validation

---

## Upgrade Notes

### Upgrading to Phase 13

1. **Update Dependencies**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

2. **Update Environment Variables**
   ```bash
   # Add new variable (optional)
   WHISPER_MODEL_SIZE=large-v3-turbo
   ```

3. **Clear Model Cache** (if upgrading models)
   ```bash
   rm -rf ~/.cache/huggingface/hub/models--*whisper*
   ```

4. **Run Tests**
   ```bash
   cd backend
   python -m pytest tests/ -v
   ```

### Docker Deployment (New)

```bash
# Copy environment example
cp .env.docker.example .env

# Edit with your API keys
nano .env

# Build and run
docker-compose up -d
```

---

## Contributors

- Development Team
- Claude Code (AI-assisted development)
