"""
Speech-to-text using faster-whisper.
Runs fully locally on your machine/server — no API key, no cost.
First run downloads the model weights once (~150MB for 'base').
"""
import io
import wave
import numpy as np
from faster_whisper import WhisperModel

from . import config

_model = None


def _get_model() -> WhisperModel:
    global _model
    if _model is None:
        _model = WhisperModel(
            config.WHISPER_MODEL_SIZE,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
        )
    return _model


def pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = config.AUDIO_SAMPLE_RATE) -> bytes:
    """Wrap raw PCM16 mono bytes in a minimal WAV container in memory."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(config.AUDIO_CHANNELS)
        wf.setsampwidth(config.AUDIO_SAMPLE_WIDTH)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def transcribe_pcm16(pcm_bytes: bytes) -> str:
    """Transcribe raw PCM16/16kHz/mono audio bytes (as sent by the ESP32) to text."""
    if len(pcm_bytes) < 3200:  # <100ms of audio — not worth sending to whisper
        return ""

    wav_bytes = pcm16_to_wav_bytes(pcm_bytes)
    audio_np = (
        np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    )

    model = _get_model()
    segments, _info = model.transcribe(
        audio_np,
        language="en",
        vad_filter=True,
        beam_size=1,
    )
    text = " ".join(seg.text.strip() for seg in segments).strip()
    return text
