# ADR-004: Repository Pattern Architecture

**Date:** 2025-01-23
**Status:** Accepted
**Deciders:** Development Team

## Context

The codebase grew organically with direct SQLAlchemy queries scattered across services. This led to:
- Duplicate query logic
- Difficult testing (mocking SQLAlchemy sessions)
- Tight coupling between services and database
- No clear separation of concerns

## Decision

Implement the Repository Pattern to abstract data access, with a clear layered architecture:

```
Routers → Services → Repositories → SQLAlchemy ORM → Database
```

## Rationale

### Why Repository Pattern

1. **Single Responsibility**:
   - Repositories handle ONLY data access
   - Services handle ONLY business logic
   - Clear separation of concerns

2. **Testability**:
   - Repositories can be mocked in service tests
   - Services can be tested without database
   - Integration tests use real repositories

3. **Reduced Duplication**:
   - Common queries centralized
   - Consistent error handling
   - Reusable across services

4. **Maintainability**:
   - Database changes isolated to repositories
   - Query optimization in one place
   - Easier to reason about code

### Implementation

#### Base Repository
```python
class BaseRepository(ABC, Generic[T]):
    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def get_by_id(self, id: int) -> Optional[T]: pass

    @abstractmethod
    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]: pass

    @abstractmethod
    def create(self, entity: T) -> T: pass

    @abstractmethod
    def update(self, entity: T) -> T: pass

    @abstractmethod
    def delete(self, id: int) -> bool: pass
```

#### Service with Dependency Injection
```python
class ConversationService:
    def __init__(
        self,
        db: Session,
        conversation_repo: Optional[ConversationRepository] = None
    ):
        self.db = db
        self.conversation_repo = conversation_repo or ConversationRepository(db)
```

### Repositories Created

1. **ConversationRepository**: Conversation CRUD, queries with eager loading
2. **SpeakerRepository**: Speaker management within conversations
3. **SegmentRepository**: Transcript segment operations
4. **TagRepository**: Tag hierarchy and assignments

## Alternatives Considered

### Active Record Pattern
- **Pros**: Simpler, models contain query logic
- **Cons**: Tight coupling, harder to test, less flexible
- **Verdict**: Not suitable for complex domain logic

### Query Objects
- **Pros**: Very flexible, composable queries
- **Cons**: More complex, requires more code
- **Verdict**: Overkill for current complexity

### Direct SQLAlchemy in Services
- **Pros**: Less code, no abstraction overhead
- **Cons**: What we had before - led to problems
- **Verdict**: Already tried, problems documented

## Consequences

### Positive
- Clean architecture with clear boundaries
- Easy to write unit tests for services
- Consistent data access patterns
- Easier onboarding for new developers
- Better separation of concerns

### Negative
- More files and code
- Additional abstraction layer
- Must maintain both service and repository tests
- Some boilerplate for simple CRUD

## Testing Strategy

```python
# Service unit tests (mocked repository)
def test_get_conversation(self):
    mock_repo = MagicMock(spec=ConversationRepository)
    mock_repo.get_by_id.return_value = Conversation(id=1, title="Test")

    service = ConversationService(db=mock_db, conversation_repo=mock_repo)
    result = service.get_by_id(1)

    assert result.title == "Test"
    mock_repo.get_by_id.assert_called_once_with(1)

# Repository integration tests (real database)
def test_repository_get_by_id(self, test_db):
    repo = ConversationRepository(test_db)
    # ... test with real database
```

## File Structure

```
backend/
├── repositories/
│   ├── __init__.py
│   ├── base.py
│   ├── conversation_repository.py
│   ├── speaker_repository.py
│   ├── segment_repository.py
│   └── tag_repository.py
├── services/
│   ├── conversation_service.py  # Uses ConversationRepository
│   ├── speaker_service.py       # Uses SpeakerRepository
│   └── ...
└── tests/
    ├── test_services/           # Unit tests with mocked repos
    └── test_integration/        # Integration tests with real repos
```

## References

- [Repository Pattern - Martin Fowler](https://martinfowler.com/eaaCatalog/repository.html)
- [SQLAlchemy with Repository Pattern](https://www.cosmicpython.com/book/chapter_02_repository.html)
