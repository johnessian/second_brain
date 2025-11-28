"""
Tests for transcription diarization functionality.

These tests verify that the diarization pipeline is correctly configured
and can be loaded. This was added after a regression where whisperx 3.7.4
changed its module structure and stopped exporting DiarizationPipeline
at the package level, causing all speakers to be labeled as "UNKNOWN".

Postmortem Reference: Session 6 - Speaker Diarization Regression
"""

import pytest
from unittest.mock import patch, MagicMock


class TestDiarizationPipelineImport:
    """Tests that DiarizationPipeline can be imported and instantiated."""

    def test_diarization_pipeline_importable_from_whisperx(self):
        """
        Verify DiarizationPipeline is accessible through whisperx.

        This test catches regressions where whisperx module structure changes
        break our import path for DiarizationPipeline.
        """
        # This should NOT raise an ImportError or AttributeError
        from whisperx.diarize import DiarizationPipeline

        assert DiarizationPipeline is not None
        assert callable(DiarizationPipeline)

    def test_transcription_module_loads_diarization_correctly(self):
        """
        Verify our transcription module can load DiarizationPipeline.

        This is the actual regression test - our load_models() function
        must be able to instantiate DiarizationPipeline when HF_TOKEN is set.
        """
        # Mock the actual pipeline instantiation to avoid needing real HF token
        with patch('whisperx.diarize.DiarizationPipeline') as mock_pipeline:
            mock_pipeline.return_value = MagicMock()

            # Import after patching
            import importlib
            import backend.transcription as transcription_module

            # Reset the module state
            transcription_module._diarize_model = None
            transcription_module._whisper_model = MagicMock()  # Mock whisper as loaded

            # Patch environment to have HF_TOKEN
            with patch.dict('os.environ', {'HF_TOKEN': 'test_token'}):
                # Reload to pick up the patched environment
                importlib.reload(transcription_module)

                # Now call load_models
                transcription_module._whisper_model = MagicMock()  # Already "loaded"
                transcription_module.load_models()

            # DiarizationPipeline should have been called
            mock_pipeline.assert_called_once()

    def test_load_models_sets_diarize_model_when_hf_token_present(self):
        """
        Verify load_models() successfully sets _diarize_model when HF_TOKEN is present.

        This catches the regression where _diarize_model stayed None because
        the import of DiarizationPipeline failed silently.
        """
        with patch('whisperx.diarize.DiarizationPipeline') as mock_pipeline:
            mock_instance = MagicMock()
            mock_pipeline.return_value = mock_instance

            with patch('whisperx.load_model') as mock_whisper:
                mock_whisper.return_value = MagicMock()

                import importlib
                import backend.transcription as transcription_module

                # Reset module state
                transcription_module._diarize_model = None
                transcription_module._whisper_model = None

                # Patch HF_TOKEN
                with patch.object(transcription_module, 'HF_TOKEN', 'test_token'):
                    result = transcription_module.load_models()

                # The key assertion: _diarize_model should NOT be None
                assert transcription_module._diarize_model is not None, \
                    "DiarizationPipeline failed to load - check import path"


class TestDiarizationOutput:
    """Tests that diarization produces correct speaker labels."""

    def test_diarization_returns_speaker_labels_not_unknown(self):
        """
        Verify that diarization assigns real speaker labels, not just UNKNOWN.

        This is the symptom test - if all speakers are UNKNOWN, diarization failed.
        """
        # Create mock diarization output with proper speaker labels
        import pandas as pd
        mock_diarize_df = pd.DataFrame([
            {'start': 0.0, 'end': 5.0, 'speaker': 'SPEAKER_00'},
            {'start': 5.5, 'end': 10.0, 'speaker': 'SPEAKER_01'},
            {'start': 10.5, 'end': 15.0, 'speaker': 'SPEAKER_00'},
        ])

        # Mock transcript segments
        mock_transcript = {
            'segments': [
                {'start': 0.0, 'end': 5.0, 'text': 'Hello'},
                {'start': 5.5, 'end': 10.0, 'text': 'Hi there'},
                {'start': 10.5, 'end': 15.0, 'text': 'How are you?'},
            ]
        }

        # Use the real assign_word_speakers function
        from whisperx.diarize import assign_word_speakers

        result = assign_word_speakers(mock_diarize_df, mock_transcript)

        # Verify speakers are assigned and NOT all UNKNOWN
        speakers = [seg.get('speaker') for seg in result['segments']]

        assert all(s is not None for s in speakers), "Some segments have no speaker"
        assert not all(s == 'UNKNOWN' for s in speakers), \
            "All speakers are UNKNOWN - diarization not working"
        assert 'SPEAKER_00' in speakers, "Expected SPEAKER_00 in output"
        assert 'SPEAKER_01' in speakers, "Expected SPEAKER_01 in output"
