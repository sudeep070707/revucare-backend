"""
LLM brain for Revu, using Groq's free API tier (Llama 3.1 models).

Groq is used instead of OpenAI because it has a genuinely free tier with no
credit card required (https://console.groq.com/keys) and very low latency,
which matters for a voice assistant. Swap GROQ_MODEL / the client below if
you'd rather point this at Google Gemini's free tier or a local Ollama model
— the JSON contract below (text/emotion/action/action_param) is all that
the firmware and the rest of this backend actually depend on.
"""
import json
from groq import Groq

from . import config

_client = None

SYSTEM_PROMPT = """You are Revu, a small AI desktop companion robot with an
animated OLED face. You are warm, a little playful, and concise — you are
spoken aloud through a tiny speaker, so keep replies to 1-3 short sentences
unless asked for more detail.

You must reply with ONLY a single JSON object, no other text, matching:
{
  "text": "<what Revu should say out loud>",
  "emotion": "<one of: happy, excited, sad, confused, surprised, angry, sleepy, love, thinking, error, neutral>",
  "action": "<one of: speak, youtube_play, set_reminder, none>",
  "action_param": "<extra data the action needs, or empty string>"
}

Rules for "action":
- "speak": the normal case — you're just replying out loud.
- "youtube_play": the user asked to play a song/video. Put the search query in action_param.
- "set_reminder": the user asked to change/set/snooze the water reminder. Put a short instruction in action_param (e.g. "every 60 minutes", "off", "snooze").
- "none": no side effect needed beyond the spoken text.

Pick "emotion" based on the conversational tone of your own reply, not just the user's mood.
"""


def _get_client() -> Groq:
    global _client
    if _client is None:
        if not config.GROQ_API_KEY:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Get a free key at "
                "https://console.groq.com/keys and put it in your .env file."
            )
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


def _fallback_response(user_text: str) -> dict:
    return {
        "text": "Sorry, I'm having trouble thinking right now. Can you try again?",
        "emotion": "error",
        "action": "speak",
        "action_param": "",
    }


def get_reply(user_text: str, history: list[dict] | None = None) -> dict:
    """
    Send the user's transcribed text (plus optional short history) to the LLM
    and get back a structured Revu response dict.

    history: list of {"role": "user"|"assistant", "content": str}, oldest first.
    """
    if not user_text.strip():
        return {
            "text": "I didn't quite catch that — could you say it again?",
            "emotion": "confused",
            "action": "speak",
            "action_param": "",
        }

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-8:])  # keep the payload small
    messages.append({"role": "user", "content": user_text})

    try:
        client = _get_client()
        completion = client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=messages,
            temperature=0.7,
            max_tokens=300,
            response_format={"type": "json_object"},
        )
        raw = completion.choices[0].message.content
        data = json.loads(raw)

        return {
            "text": str(data.get("text", "")).strip() or "Okay.",
            "emotion": str(data.get("emotion", "neutral")).strip().lower(),
            "action": str(data.get("action", "speak")).strip().lower(),
            "action_param": str(data.get("action_param", "")).strip(),
        }
    except Exception:
        return _fallback_response(user_text)
