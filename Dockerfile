FROM python:3.11-slim

# ffmpeg is required by app/tts.py to convert edge-tts mp3 -> raw PCM16
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV AUDIO_CACHE_DIR=/app/audio_cache
RUN mkdir -p /app/audio_cache

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
