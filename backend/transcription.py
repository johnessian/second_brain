import whisperx
import torch
import logging
from pathlib import Path
from typing import Optional, Dict, Any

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

from backend.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _get_package_version(package_name: str) -> str:
    """Get installed version of a Python package."""
    try:
        import importlib.metadata
        return importlib.metadata.version(package_name)
    except Exception:
        return "unknown"


def log_model_versions():
    """Log versions of all AI models and frameworks at startup."""
    separator = "=" * 60
    logger.info(separator)
    logger.info("MODEL VERSIONS")
    logger.info(separator)
    logger.info(f"WhisperX: {_get_package_version('whisperx')}")
    logger.info(f"Whisper Model: {settings.WHISPER_MODEL_SIZE}")
    logger.info(f"Pyannote Audio: {_get_package_version('pyannote.audio')}")
    logger.info(f"PyTorch: {torch.__version__}")
    logger.info(f"Device: {'cuda' if torch.cuda.is_available() else 'cpu'}")
    if torch.cuda.is_available():
        logger.info(f"CUDA Version: {torch.version.cuda}")
        logger.info(f"GPU: {torch.cuda.get_device_name(0)}")
    logger.info(f"Compute Type: {settings.COMPUTE_TYPE}")
    logger.info(separator)

# --- Configuration (from centralized config.py) ---
WHISPER_MODEL_SIZE = settings.WHISPER_MODEL_SIZE  # e.g., "tiny", "base", "small", "medium", "large-v2"
COMPUTE_TYPE = settings.COMPUTE_TYPE  # e.g., "float16", "int8"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
BATCH_SIZE = settings.WHISPER_BATCH_SIZE  # Reduce if OOM errors
HF_TOKEN = settings.HF_TOKEN  # Required for Pyannote speaker diarization

# --- Model Loading (Consider lazy loading or loading at app startup) ---
_whisper_model = None
_diarize_model = None

def load_models():
    """Loads the Whisper and Diarization models (if not already loaded)."""
    global _whisper_model, _diarize_model

    # Log model versions on first load
    if _whisper_model is None and _diarize_model is None:
        log_model_versions()

    if _whisper_model is None:
        logger.info(f"Loading Whisper model '{WHISPER_MODEL_SIZE}' on device '{DEVICE}'...")
        try:
            _whisper_model = whisperx.load_model(WHISPER_MODEL_SIZE, DEVICE, compute_type=COMPUTE_TYPE)
            logger.info("Whisper model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}", exc_info=True)
            # Decide how to handle failure - maybe raise exception or disable transcription
            _whisper_model = None # Ensure it's marked as not loaded
            return False

    if _diarize_model is None and HF_TOKEN:  # Only load diarization if token provided
        logger.info("Loading Diarization model...")
        try:
            # Lazy import: whisperx 3.7.4+ doesn't export DiarizationPipeline at package level
            from whisperx.diarize import DiarizationPipeline
            _diarize_model = DiarizationPipeline(use_auth_token=HF_TOKEN, device=DEVICE)
            logger.info("Diarization model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load Diarization model: {e}", exc_info=True)
            _diarize_model = None
            # Don't necessarily fail everything if diarization fails, transcription might still work
    elif _diarize_model is None:
        logger.warning("HF_TOKEN not found in environment variables. Skipping Diarization model loading.")

    return _whisper_model is not None


def transcribe_audio(audio_file_path: str, language: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Transcribes the given audio file using WhisperX, performs alignment and diarization.

    Args:
        audio_file_path: Path to the audio file.
        language: Optional language code to force transcription in a specific language.
                 If None, language will be auto-detected.
                 Use ISO 639-1 codes: 'en' for English, 'ro' for Romanian, 'cs' for Czech.

    Returns:
        A dictionary containing transcription results ('segments', 'language_code')
        or None if transcription fails.
    """
    if not Path(audio_file_path).is_file():
        logger.error(f"Audio file not found: {audio_file_path}")
        return None

    if not load_models():
        logger.error("Required transcription models failed to load. Cannot transcribe.")
        return None

    if _whisper_model is None:
         logger.error("Whisper model is not loaded. Cannot transcribe.")
         return None

    try:
        logger.info(f"Loading audio file: {audio_file_path}")
        audio = whisperx.load_audio(audio_file_path)

        logger.info("Transcribing audio...")
        # 1. Transcribe with optional language forcing
        transcribe_options = {"batch_size": BATCH_SIZE}
        if language:
            logger.info(f"Forcing transcription in language: {language}")
            transcribe_options["language"] = language

        result = _whisper_model.transcribe(audio, **transcribe_options)
        language_code = language or result["language"]  # Use forced language if provided, otherwise detected
        logger.info(f"Transcription complete. Language: {language_code} ({'forced' if language else 'detected'})")

        # Check if transcription produced segments
        if not result.get("segments"):
            logger.warning("Transcription did not produce any segments.")
            return {"segments": [], "language_code": language_code}

        # 2. Align Whisper output
        logger.info("Aligning transcript...")
        model_a, metadata = whisperx.load_align_model(language_code=language_code, device=DEVICE)
        aligned_result = whisperx.align(result["segments"], model_a, metadata, audio, DEVICE, return_char_alignments=False)
        logger.info("Alignment complete.")
        del model_a # Free memory
        torch.cuda.empty_cache()

        # 3. Diarize if model is available
        if _diarize_model:
            logger.info("Performing speaker diarization...")
            try:
                diarize_segments = _diarize_model(audio)
                # whisperx.assign_word_speakers(diarize_segments, result)
                # Assign speaker labels to the aligned segments
                final_result = whisperx.assign_word_speakers(diarize_segments, aligned_result)
                logger.info("Diarization complete.")
            except Exception as e:
                logger.error(f"Diarization failed: {e}. Proceeding without speaker labels.", exc_info=True)
                final_result = aligned_result # Use aligned result without speaker info
        else:
            logger.info("Diarization model not loaded. Skipping speaker assignment.")
            final_result = aligned_result

        # Clean up result format if needed - WhisperX structure is usually good
        # Ensure segments is a list
        if "segments" not in final_result or not isinstance(final_result["segments"], list):
             final_result["segments"] = []

        return {
            "segments": final_result["segments"], # Contains text, start, end, and possibly speaker
            "language_code": language_code
        }

    except Exception as e:
        logger.error(f"Error during transcription process for {audio_file_path}: {e}", exc_info=True)
        return None
    finally:
        # Clean up GPU memory if possible
        if DEVICE == 'cuda':
            torch.cuda.empty_cache()

# Example Usage (for testing):
if __name__ == '__main__':
    # This requires a Hugging Face token with access to pyannote/speaker-diarization
    # Set HF_TOKEN environment variable: export HF_TOKEN='your_hf_token_here'
    # You also need ffmpeg installed: sudo apt update && sudo apt install ffmpeg

    print(f"PyTorch available: {torch.cuda.is_available()}")
    print(f"Device: {DEVICE}")

    # Create a dummy audio file path for testing structure (replace with real path)
    test_audio = "test.mp3" # Make sure this file exists or change path
    if not os.path.exists(test_audio):
         print(f"Test audio file '{test_audio}' not found. Skipping example transcription.")
    else:
        print(f"Attempting to load models...")
        if load_models():
            print("Models loaded (or attempted). Starting transcription...")
            transcription_result = transcribe_audio(test_audio)
            if transcription_result:
                print("\nTranscription Result:")
                print(f"Language: {transcription_result['language_code']}")
                print(f"Number of segments: {len(transcription_result['segments'])}")
                if transcription_result['segments']:
                    print("First segment:")
                    first_segment = transcription_result['segments'][0]
                    print(f"  Start: {first_segment.get('start')}")
                    print(f"  End: {first_segment.get('end')}")
                    print(f"  Text: {first_segment.get('text')}")
                    print(f"  Speaker: {first_segment.get('speaker')}") # Might be None if diarization failed/skipped
            else:
                print("Transcription failed.")
        else:
             print("Model loading failed. Cannot run transcription example.")
