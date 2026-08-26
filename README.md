# RevuCare Backend

A from-scratch backend for the Revu Bot ESP32 firmware (`revu_bot.ino` +
`speech_manager.cpp`), built entirely on free services:

| Stage | Tool | Cost |
|---|---|---|
| Speech-to-text | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Free, runs locally, no API key |
| LLM brain | [Groq](https://console.groq.com/keys) (Llama 3.1 8B) | Free tier, no credit card |
| Text-to-speech | [edge-tts](https://github.com/rany2/edge-tts) | Free, uses Microsoft Edge's voices |
| Public URL for the ESP32 | [ngrok](https://ngrok.com/) free tier | Free |

## 1. Install

```bash
cd revucare-backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

You also need **ffmpeg** on your system PATH (used to convert TTS output to
the raw PCM the ESP32 expects):

```bash
# macOS
brew install ffmpeg
# Ubuntu/Debian
sudo apt install ffmpeg
# Windows: download from ffmpeg.org and add to PATH
```

## 2. Get a free Groq API key

1. Go to https://console.groq.com/keys → sign up (no card required) → create a key.
2. Copy `.env.example` to `.env` and paste the key into `GROQ_API_KEY`.

The first `faster-whisper` transcription will download the model weights
automatically (~150MB for `base`) — no key needed there.

## 3. Run it

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Check it's alive: `curl http://localhost:8000/health` → `{"ok": true}`.

## 4. Expose it to your ESP32 (free tunnel)

The ESP32 can't reach `localhost`, so during development tunnel it with ngrok
(free tier):

```bash
ngrok http 8000
```

Copy the `https://xxxx.ngrok-free.app` URL it gives you into:
- `.env` → `PUBLIC_BASE_URL` (so generated audio URLs are reachable), and
- `config.h` → `BACKEND_HOST` in the firmware.

Restart the backend after changing `.env`.

## 5. Firmware note — please patch `speech_manager.cpp`

Right now `recordAndSend()` does something that won't work reliably with
`HTTPClient`: it opens the request with `sendRequest("POST")`, streams the
mic audio directly into the raw socket, and then calls a **second**,
separate `http.GET()` hoping to get the reply. `HTTPClient` doesn't support
that two-phase pattern — the `GET()` opens a brand-new request with no body.

This backend expects one clean request in, one JSON reply out. Since
`AUDIO_MAX_RECORD_MS` already caps a recording at 8s (~256KB at 16kHz/16-bit
mono), the simplest fix is to record into a buffer first, then send it in a
single call:

```cpp
// Record into a buffer first (256KB fits fine without PSRAM headroom to spare,
// so consider PSRAM or a shorter AUDIO_MAX_RECORD_MS if RAM is tight).
static uint8_t recordBuf[AUDIO_MAX_RECORD_MS / 1000 * I2S_MIC_SAMPLE_RATE * 2];
size_t totalBytes = 0;
unsigned long startTime = millis();
while (isButtonCurrentlyHeld() && (millis() - startTime) < AUDIO_MAX_RECORD_MS) {
  int16_t buf[AUDIO_CHUNK_SAMPLES];
  size_t samplesRead = audio->readMicChunk(buf, AUDIO_CHUNK_SAMPLES);
  size_t bytes = samplesRead * sizeof(int16_t);
  if (totalBytes + bytes <= sizeof(recordBuf)) {
    memcpy(recordBuf + totalBytes, buf, bytes);
    totalBytes += bytes;
  }
}

http.addHeader("Content-Type", "application/octet-stream");
http.addHeader("X-Sample-Rate", String(I2S_MIC_SAMPLE_RATE));
http.addHeader("X-Bits-Per-Sample", "16");
int httpCode = http.POST(recordBuf, totalBytes);  // single call, body + response
if (httpCode == HTTP_CODE_OK) {
  String payload = http.getString();
  // ...parse JSON exactly as before...
}
```

This also fixes the currently-unused `stream` variable warning and removes
the need for the awkward comment about "two-phase upload/poll" in the
original code.

## API contract

### `POST /api/converse?device_id=...&conversation_id=...`
- Body: raw PCM16, mono, 16kHz (`application/octet-stream`)
- Optional header `X-Device-Secret` if you set `DEVICE_SHARED_SECRET`
- Response:
```json
{
  "ok": true,
  "text": "Sure, I'll remind you to drink water every hour!",
  "emotion": "happy",
  "action": "speak",
  "audio_url": "https://xxxx.ngrok-free.app/audio/ab12cd34.pcm"
}
```
  - `action: "youtube_play"` → `query` is a YouTube search URL instead of `audio_url`
  - `action: "set_reminder"` → `query` is the updated reminder settings; backend also applies them server-side (wire this to `PreferencesStore`/`ReminderManager` if you want the device to sync back)

### `GET /audio/{filename}`
Returns raw PCM16/16kHz/mono — read this straight into `playChunk()`, no
decoding needed on-device (matches `speech_manager.cpp::playResponseAudio`).

## Swapping pieces later
- **STT**: swap `app/stt.py` for OpenAI Whisper API, Google STT, etc. if you
  want cloud-hosted instead of local.
- **LLM**: swap `app/llm.py`'s client for Google Gemini's free tier or a
  local Ollama model — just keep the same JSON contract.
- **TTS**: swap `app/tts.py` for Coqui TTS (fully offline) if you'd rather
  not depend on Microsoft's edge-tts endpoint.
- **Reminders/YouTube**: `app/actions.py` has stubs — plug in the YouTube
  Data API (free quota) or your own reminders DB.
