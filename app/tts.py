"""
Text-to-speech using edge-tts, which is a free, keyless wrapper around the
same voices used by Microsoft Edge's "Read aloud" feature. It needs an
internet connection but no API key and no billing.

The ESP32 firmware plays raw PCM16/16kHz/mono directly over I2S (see
audio_manager.cpp / speech_manager.cpp), so we convert edge-tts's MP3 output
to that exact format with ffmpeg before saving it.
"""
import asyncio
import subprocess
import uuid
from pathlib import Path

import edge_tts

from . import config


def _mp3_to_pcm16(mp3_path: Path, pcm_path: Path) -> None:
    """Convert mp3 -> raw PCM16LE, 16kHz, mono using ffmpeg (must be on PATH)."""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(mp3_path),
        "-f", "s16le",
        "-acodec", "pcm_s16le",
        "-ar", str(config.AUDIO_SAMPLE_RATE),
        "-ac", str(config.AUDIO_CHANNELS),
        str(pcm_path),
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.decode(errors='ignore')}")


async def _synthesize_mp3(text: str, out_path: Path) -> None:
    communicate = edge_tts.Communicate(text, config.TTS_VOICE)
    await communicate.save(str(out_path))


def synthesize_to_pcm(text: str) -> str:
    """
    Synthesize `text` to speech and return a filename (relative to
    AUDIO_CACHE_DIR) containing raw PCM16/16kHz/mono audio, ready to be
    streamed straight into the ESP32's I2S speaker.
    """
    cache_dir = Path(config.AUDIO_CACHE_DIR)
    file_id = uuid.uuid4().hex
    mp3_path = cache_dir / f"{file_id}.mp3"
    pcm_path = cache_dir / f"{file_id}.pcm"

    asyncio.run(_synthesize_mp3(text, mp3_path))
    _mp3_to_pcm16(mp3_path, pcm_path)
    mp3_path.unlink(missing_ok=True)  # keep only the format the firmware needs

    return pcm_path.name
