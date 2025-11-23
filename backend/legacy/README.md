# Legacy Mode Documentation

**Status:** Deprecated (available via `./start --legacy`)  
**Last Active as Default:** 2025-01-23  
**Replacement:** HybridRAG mode (now production default)

## What is Legacy Mode?

Legacy mode refers to the original transcription system **before** HybridRAG semantic search was introduced.

### Features in Legacy Mode
- ✅ Audio transcription with WhisperX
- ✅ Speaker diarization with pyannote
- ✅ SQLite database storage
- ❌ No semantic search
- ❌ No conversation embeddings
- ❌ No HybridRAG capabilities

### Features in HybridRAG Mode (Production Default)
- ✅ All legacy features
- ✅ Semantic search API (`/search`)
- ✅ Automatic conversation embeddings
- ✅ Vector similarity search
- ✅ Enhanced search capabilities

## How Legacy Mode Works

Legacy mode is controlled by the `HYBRIDRAG_ENABLED` environment variable:

```bash
# Legacy mode (deprecated)
export HYBRIDRAG_ENABLED=false
./start --legacy

# Production mode (default)
export HYBRIDRAG_ENABLED=true
./start
```

## Code Implementation

There are **NO separate legacy code files**. The legacy behavior is achieved by:

1. **Feature Flag:** `settings.HYBRIDRAG_ENABLED = False`
2. **Conditional Routing:** Search endpoints return 404 when flag is False
3. **Middleware:** Adds `X-Mode: legacy` header to responses

### Key Files with Conditional Behavior

- `backend/config.py` - Feature flag definition
- `backend/routers/search.py` - Search API (only available when enabled)
- `backend/services/conversation_service.py` - Auto-embedding (only when enabled)
- `backend/middleware/feature_flag_middleware.py` - Mode detection

## Migration to HybridRAG

**Date:** 2025-11-21  
**Status:** Production-tested and stable

HybridRAG was activated on 2025-11-21 and has been running successfully in production. As of Phase 13 (2025-01-23), it became the default mode.

## When to Use Legacy Mode

**⚠️  NOT RECOMMENDED** - Use only for:
- Debugging HybridRAG-specific issues
- Comparing behavior with old system
- Temporary fallback if HybridRAG encounters issues

For all production use cases, **use the default HybridRAG mode**.

## Future Removal

This legacy mode may be removed in a future cleanup sprint. The codebase is designed to support both modes simultaneously via feature flags, so removal would simply mean:

1. Remove `HYBRIDRAG_ENABLED` flag
2. Remove conditional logic from routers/services
3. Make search/embedding features always-on

**Estimated effort:** 2-3 hours

---

**Created:** 2025-01-23 (Phase 13)  
**Next Review:** Phase 13 completion
