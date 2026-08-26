from collections import defaultdict, deque

from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path

from . import config, stt, llm, tts, actions

app = FastAPI(title="RevuCare Backend", version="1.0")

# Very small in-memory conversation memory, keyed by conversation_id.
# Fine for a single-user desktop companion; swap for Redis/a DB if you need
# it to survive restarts or serve many devices at real scale.
_history: dict[str, deque] = defaultdict(lambda: deque(maxlen=8))


def _check_auth(x_device_secret: str | None) -> None:
    if config.DEVICE_SHARED_SECRET and x_device_secret != config.DEVICE_SHARED_SECRET:
        raise HTTPException(status_code=401, detail="bad device secret")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/converse")
async def converse(
    request: Request,
    device_id: str,
    conversation_id: str,
    x_sample_rate: int | None = Header(default=config.AUDIO_SAMPLE_RATE),
    x_bits_per_sample: int | None = Header(default=16),
    x_device_secret: str | None = Header(default=None),
):
    """
    Matches config.h's BACKEND_CONVERSE_PATH.

    Expects: raw PCM16 mono audio in the request body (Content-Type:
    application/octet-stream), device_id + conversation_id as query params —
    exactly what speech_manager.cpp sends.

    Returns JSON: {"ok", "text", "emotion", "action", "query"/"audio_url"} —
    matching what SpeechManager::recordAndSend() parses.

    NOTE on the firmware: recordAndSend() currently opens the connection
    with sendRequest("POST"), writes the audio via the raw client socket,
    then calls http.GET() to "finalize" — that GET is a *second*, empty
    request and won't carry your response back reliably with HTTPClient.
    Simplest fix: after streaming the body, call http.POST("") is not right
    either (body already sent). Cleanest fix is to switch to
    http.sendRequest("POST", buf, len) with the *whole* recording buffered
    first, since AUDIO_MAX_RECORD_MS caps it at 8s (~256KB) which fits in
    RAM as a static buffer. I've written this endpoint as a single
    POST-in / JSON-out call for that reason — see README for the small
    firmware patch.
    """
    _check_auth(x_device_secret)

    pcm_bytes = await request.body()
    if not pcm_bytes:
        raise HTTPException(status_code=400, detail="empty audio body")

    # 1) Speech -> text (free, local, faster-whisper)
    user_text = stt.transcribe_pcm16(pcm_bytes)

    # 2) Text -> structured reply (free-tier Groq LLM)
    history = list(_history[conversation_id])
    reply = llm.get_reply(user_text, history=history)
    _history[conversation_id].append({"role": "user", "content": user_text})
    _history[conversation_id].append({"role": "assistant", "content": reply["text"]})

    response = {
        "ok": True,
        "text": reply["text"],
        "emotion": reply["emotion"],
        "action": reply["action"],
    }

    if reply["action"] == "youtube_play":
        response["query"] = actions.resolve_youtube_query(reply["action_param"])
    elif reply["action"] == "set_reminder":
        response["query"] = str(
            actions.apply_reminder_instruction(device_id, reply["action_param"])
        )
    else:
        # Default: synthesize speech (free, edge-tts) and hand back a URL
        # the firmware fetches raw PCM from and plays over I2S.
        filename = tts.synthesize_to_pcm(reply["text"])
        response["audio_url"] = f"{config.PUBLIC_BASE_URL}/audio/{filename}"

    return JSONResponse(response)


@app.get("/audio/{filename}")
def get_audio(filename: str):
    path = Path(config.AUDIO_CACHE_DIR) / filename
    if not path.exists() or path.suffix != ".pcm":
        raise HTTPException(status_code=404, detail="not found")
    # Raw PCM16 — the firmware reads this straight into playChunk(), no
    # decoding needed on-device.
    return FileResponse(path, media_type="application/octet-stream")
