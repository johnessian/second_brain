# ADR-001: SQLite as Primary Database

**Date:** 2025-01-23
**Status:** Accepted
**Deciders:** Development Team

## Context

The transcription application needs a database to store conversations, speakers, transcript segments, tags, and embeddings. The application is designed for local/self-hosted deployment on a single machine.

## Decision

Use SQLite as the primary database instead of PostgreSQL or other client-server databases.

## Rationale

### Why SQLite

1. **Zero Configuration**: SQLite requires no separate server process, no installation, and no configuration. The database is a single file.

2. **Self-Hosted Simplicity**: For a local transcription tool, adding PostgreSQL would require users to:
   - Install and configure PostgreSQL
   - Manage database users and permissions
   - Handle connection pooling
   - Maintain backup procedures for a separate service

3. **Performance**: For our use case (single-user, local deployment):
   - SQLite handles thousands of transactions per second
   - Read-heavy workloads (browsing transcripts) perform excellently
   - Write concurrency is limited but acceptable for single-user scenarios

4. **Portability**: The entire database is a single file that can be:
   - Easily backed up (just copy the file)
   - Moved between machines
   - Included in version control if needed

5. **Embedding Storage**: SQLite handles BLOB storage efficiently for vector embeddings, with no additional vector database required.

### Trade-offs Accepted

- **No concurrent writes**: SQLite uses file-level locking. Multiple simultaneous transcription jobs could block. Mitigated by queue-based processing.
- **No network access**: Database is local only. Not an issue for self-hosted design.
- **Limited to ~281 TB**: Theoretical maximum size. Not a practical concern.

## Alternatives Considered

### PostgreSQL
- **Pros**: Better concurrency, network access, advanced features
- **Cons**: Requires separate installation, configuration, and maintenance
- **Verdict**: Overkill for single-user local deployment

### MongoDB
- **Pros**: Flexible schema, good for documents
- **Cons**: Requires separate server, different query paradigm
- **Verdict**: Not suitable for relational data like speaker-segment relationships

## Consequences

### Positive
- Zero-dependency database setup
- Simple backup (copy file)
- Works offline
- Fast development iteration

### Negative
- Cannot scale to multiple concurrent users
- No built-in replication
- Must use queue for concurrent transcription jobs

## Migration Path

If multi-user or network access becomes required:
1. SQLAlchemy ORM abstracts database differences
2. Alembic migrations are database-agnostic
3. PostgreSQL can be added with `DATABASE_URL` change
4. No code changes required in services/repositories

## References

- [SQLite When To Use](https://www.sqlite.org/whentouse.html)
- [SQLAlchemy Database URLs](https://docs.sqlalchemy.org/en/20/core/engines.html)
