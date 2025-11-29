# ADR-003: Sentence Transformers for Embeddings

**Date:** 2025-01-23
**Status:** Accepted
**Deciders:** Development Team

## Context

The HybridRAG feature requires vector embeddings for semantic search across conversations and segments. We need:
- High-quality semantic representations
- Local execution (consistent with self-hosted design)
- Reasonable performance on GPU
- Good multilingual support

## Decision

Use sentence-transformers library with `all-MiniLM-L6-v2` model for generating text embeddings.

## Rationale

### Why Sentence Transformers

1. **Quality**: Based on transformer architecture, produces semantically meaningful embeddings that capture context.

2. **Local Execution**:
   - Runs entirely on local hardware
   - No API costs
   - No data leaves machine

3. **Performance**:
   - all-MiniLM-L6-v2 is optimized for speed
   - ~80x faster than BERT-base
   - Produces 384-dimensional vectors

4. **Easy Integration**:
   - Simple Python API
   - Works with PyTorch (already installed for WhisperX)
   - No additional infrastructure needed

### Current Configuration

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('all-MiniLM-L6-v2')
embeddings = model.encode(texts)  # Returns 384-dim vectors
```

### Storage Strategy

Embeddings are stored in SQLite as BLOBs:
- ConversationEmbedding: Full transcript embedding
- SegmentEmbedding: Per-segment embeddings

This avoids the need for a separate vector database like Pinecone or Milvus.

### Trade-offs Accepted

- **Not the highest quality**: Larger models (e.g., all-mpnet-base-v2) produce better embeddings but are slower
- **English-optimized**: Multilingual models exist but were not chosen for simplicity
- **No approximate search**: SQLite doesn't support ANN (Approximate Nearest Neighbor)

## Alternatives Considered

### OpenAI Embeddings (text-embedding-ada-002)
- **Pros**: High quality, 1536 dimensions
- **Cons**: API costs, requires internet, data leaves machine
- **Verdict**: Conflicts with self-hosted design

### Pinecone/Milvus/Weaviate
- **Pros**: Optimized vector search, ANN algorithms
- **Cons**: Additional infrastructure, complexity
- **Verdict**: Overkill for current scale (<1000 conversations)

### Facebook FAISS
- **Pros**: Efficient similarity search, local
- **Cons**: Additional dependency, more complex setup
- **Verdict**: May consider for future if search becomes slow

## Consequences

### Positive
- Simple implementation
- No additional infrastructure
- Fast enough for current scale
- Privacy preserved

### Negative
- Linear search (O(n)) instead of ANN
- Limited to ~10k documents before performance degrades
- English-biased embeddings

## Performance Characteristics

Based on benchmarks:
- Embedding generation: ~100 segments/second on GPU
- Similarity search: <100ms for 10k documents
- Memory: ~500MB for model

## Future Considerations

If scale increases beyond 10k conversations:
1. Consider FAISS for ANN search
2. Evaluate larger embedding models
3. Consider pre-filtering by metadata before vector search

## References

- [Sentence Transformers](https://www.sbert.net/)
- [all-MiniLM-L6-v2 Model Card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
