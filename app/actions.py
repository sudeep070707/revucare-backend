"""
Side effects triggered by the LLM's "action" field. Kept intentionally
simple/free — swap these for real integrations (YouTube Data API, a proper
reminders DB, etc.) as needed.
"""


def resolve_youtube_query(query: str) -> str:
    """
    No YouTube API key required: we just hand the ESP32 (or a browser you
    control) a search URL. If you later want the device to *auto-play* the
    top result, plug in the free-tier YouTube Data API here and return a
    direct video URL/ID instead.
    """
    from urllib.parse import quote_plus
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"


# In-memory per-device reminder settings (swap for a real DB / the device's
# own PreferencesStore if you want this to survive backend restarts).
_reminder_settings: dict[str, dict] = {}


def apply_reminder_instruction(device_id: str, instruction: str) -> dict:
    settings = _reminder_settings.setdefault(
        device_id, {"enabled": True, "interval_min": 90}
    )
    instruction = instruction.lower()
    if "off" in instruction or "stop" in instruction or "disable" in instruction:
        settings["enabled"] = False
    elif "on" in instruction or "enable" in instruction:
        settings["enabled"] = True
    else:
        import re
        match = re.search(r"(\d+)", instruction)
        if match:
            settings["interval_min"] = int(match.group(1))
    return settings
