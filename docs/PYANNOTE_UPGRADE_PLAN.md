# Fix: PyTorch 2.8 weights_only Compatibility

**Created:** 2026-01-10
**Status:** COMPLETED (2026-01-10)
**Issue:** PyTorch 2.8 `weights_only=True` default breaks pyannote model loading

## Summary

PyTorch 2.6+ changed `torch.load()` to use `weights_only=True` by default for security. This breaks pyannote-audio 3.x model loading because checkpoint files contain `omegaconf` objects not in the safe globals list.

## Why Upgrade to pyannote 4.x Wasn't Possible

The original plan was to upgrade to pyannote-audio 4.0.3 (designed for PyTorch 2.8+). However:

1. **whisperx 3.7.4 constrains pyannote-audio to <4.0.0**
2. PR #1242 in whisperx actually *restricted* the version (not enabled 4.0 support)
3. Installing pyannote-audio 4.0.3 first, then reinstalling whisperx, downgrades pyannote back to 3.4.0

Until whisperx adds pyannote 4.x support, the workaround solution is required.

## Solution Implemented

**torch.load monkey-patch** in `backend/transcription.py` and `backend/services/transcription/whisperx_3_7_engine.py`:

```python
# PyTorch 2.8+ defaults to weights_only=True for security, but pyannote-audio 3.4.0
# checkpoints contain omegaconf objects that aren't in the default safe globals list.
# Adding individual safe globals is insufficient (see github.com/m-bain/whisperX/issues/1304).
# This workaround disables strict loading for trusted pyannote model checkpoints.
_original_torch_load = torch.load
def _torch_load_trusted(*args, **kwargs):
    """Wrapper to load trusted model checkpoints with weights_only=False."""
    kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)
torch.load = _torch_load_trusted
```

### Why Not add_safe_globals?

Adding individual safe globals (ListConfig, DictConfig, ContainerMetadata, etc.) is a "whack-a-mole" problem - there are too many types in the checkpoints. The monkey-patch approach is cleaner and recommended by the whisperx community.

## Final State

| Component | Version | Notes |
|-----------|---------|-------|
| PyTorch | 2.8.0+cu128 | Has `weights_only=True` default |
| pyannote-audio | 3.4.0 | Constrained by whisperx |
| whisperx | 3.7.4 | From git main branch |
| Workaround | torch.load patch | In transcription.py |

## Verification

```bash
source backend/venv/bin/activate
python -c "from backend.transcription import load_models; print(load_models())"
# Output: True (both Whisper and Diarization models load successfully)
```

## Future Work

When whisperx adds pyannote-audio 4.x support:
1. Remove the torch.load monkey-patch from transcription.py and whisperx_3_7_engine.py
2. Update whisperx from git
3. Change `use_auth_token` to `token` in DiarizationPipeline calls

## References

- [m-bain/whisperX#1304](https://github.com/m-bain/whisperX/issues/1304) - weights_only error and solutions
- [m-bain/whisperX#1242](https://github.com/m-bain/whisperX/pull/1242) - PR that restricted pyannote version
- [pyannote/pyannote-audio#1908](https://github.com/pyannote/pyannote-audio/issues/1908) - PyTorch 2.6 compatibility
