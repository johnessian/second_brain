# Mitigation Plan: PyTorch 2.8 weights_only Security Fix

**Created:** 2026-01-10
**Status:** IMPLEMENTED (monitoring for deprecation)
**Implementation Commit:** 83b2e12
**Reverted Commit:** d45177f (substandard monkey-patch approach)

---

## Exit Criteria (When to Remove This Workaround)

The `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD` workaround can be removed when:

1. **pyannote-audio >= 4.0.0** is installed
   - pyannote-audio 4.x has native PyTorch 2.6+ `weights_only=True` support
   - No longer uses omegaconf types that require unsafe pickle loading

2. **whisperx updates its constraint** to allow pyannote-audio >= 4.0.0
   - Currently whisperx 3.7.4 requires `pyannote-audio>=3.3.2,<4.0.0`
   - Monitor: https://github.com/m-bain/whisperX/issues/1304

### Automatic Detection

The module `backend/utils/safe_model_loading.py` includes automatic version detection:
- On import, it checks the installed pyannote-audio version
- If pyannote-audio >= 4.0.0 is detected, it emits a `DeprecationWarning`
- Logs a warning with specific removal instructions

### Manual Check

```python
from backend.utils.safe_model_loading import check_workaround_still_needed

status = check_workaround_still_needed()
print(f"Workaround needed: {status['needed']}")
print(f"Reason: {status['reason']}")
print(f"Action: {status['action']}")
```

### Removal Steps (When No Longer Needed)

1. Remove `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD` from environment/start scripts
2. Remove `from backend.utils.safe_model_loading import trusted_model_loading` imports
3. Remove `with trusted_model_loading(...)` context managers from model loading code
4. Update this document to mark as RESOLVED
5. Optionally remove `backend/utils/safe_model_loading.py` entirely

---

## Problem Statement

PyTorch 2.8 defaults `torch.load()` to `weights_only=True` for security. This breaks pyannote-audio 3.4.0 model loading because checkpoints contain `omegaconf` configuration objects.

### Previous Solution (Substandard)

The previous commit (d45177f) implemented a **global monkey-patch** of `torch.load`:

```python
_original_torch_load = torch.load
def _torch_load_trusted(*args, **kwargs):
    kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)
torch.load = _torch_load_trusted
```

### Security Issues with Previous Solution

1. **Global attack surface** - ALL torch.load calls become unsafe
2. **No scoping** - Affects entire application, not just model loading
3. **Silent intent override** - Explicit `weights_only=True` gets overwritten
4. **No audit trail** - No logging of unsafe loads
5. **Import order dependent** - Non-deterministic behavior

---

## New Solution: Scoped Safe Globals

### Approach

1. **Enumerate trusted types** - Identify specific omegaconf/pyannote types used in checkpoints
2. **Use `safe_globals` context manager** - Scoped, not global
3. **Create centralized loading module** - All model loading goes through one place
4. **Audit logging** - Log when relaxed security loading occurs
5. **Use PyPI versions** - No git+https:// dependencies

### Why This Is Better

| Aspect | Old (Monkey-Patch) | New (Scoped Safe Globals) |
|--------|-------------------|---------------------------|
| Scope | Global - all torch.load | Scoped - only model loading |
| Security | Disables for everything | Only allows specific types |
| Visibility | Hidden in code | Explicit, logged |
| Dependencies | git+https:// | Published PyPI versions |
| Intent | Silently overrides | Respects explicit params |

### Trusted Types Rationale

The following types are safe to allow because they are **data containers**, not executable code:

**OmegaConf Types** (configuration containers):
- `omegaconf.ListConfig` - List-like config container
- `omegaconf.DictConfig` - Dict-like config container
- `omegaconf.base.ContainerMetadata` - Internal metadata
- `omegaconf.nodes.ValueNode` - Base value node

**Standard Library Types** (may appear in checkpoints):
- `collections.OrderedDict` - Already in PyTorch defaults
- `typing.Any` - Type hint marker

**PyAnnote Types** (model specifications):
- `pyannote.audio.core.task.Specifications` - Model task specs

---

## Implementation Plan

### Step 1: Create safe_model_loading.py

Create `backend/utils/safe_model_loading.py`:
- Define `PYANNOTE_SAFE_GLOBALS` - enumerated list of trusted types
- Provide `load_pyannote_model()` context manager
- Include audit logging

### Step 2: Update transcription.py

- Remove monkey-patch
- Import and use `load_pyannote_model` context manager
- Wrap model loading calls

### Step 3: Update whisperx_3_7_engine.py

- Remove monkey-patch
- Use same loading pattern

### Step 4: Update requirements.txt

Change:
```
git+https://github.com/m-bain/whisperx.git
```
To:
```
whisperx==3.7.4
```

### Step 5: Testing

- Verify model loading works with scoped approach
- Verify non-model torch.load still uses weights_only=True

### Step 6: Git Cleanup

**Option 2 (chosen): Revert and re-apply**

1. Create revert commit that undoes ALL changes from d45177f
2. Create new commit with proper implementation

This preserves history and shows we identified and fixed a security issue.

---

## Files to Modify

| File | Action |
|------|--------|
| `backend/utils/safe_model_loading.py` | CREATE - new module |
| `backend/transcription.py` | MODIFY - use scoped loading |
| `backend/services/transcription/whisperx_3_7_engine.py` | MODIFY - use scoped loading |
| `backend/requirements.txt` | MODIFY - use PyPI version |
| `docs/PYANNOTE_UPGRADE_PLAN.md` | UPDATE - reflect new approach |

---

## Verification Checklist

- [ ] Model loading works (Whisper + Diarization)
- [ ] Non-model torch.load uses weights_only=True
- [ ] No global monkey-patching
- [ ] Audit logs show when safe_globals used
- [ ] requirements.txt uses only PyPI versions
- [ ] Previous commit fully reverted
- [ ] New commit applied cleanly

---

## References

- [PyTorch Serialization Docs](https://docs.pytorch.org/docs/stable/notes/serialization.html)
- [m-bain/whisperX#1304](https://github.com/m-bain/whisperX/issues/1304)
- [pyannote/pyannote-audio#1908](https://github.com/pyannote/pyannote-audio/issues/1908)
