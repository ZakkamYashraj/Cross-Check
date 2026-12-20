"""Read a verdict aloud with ElevenLabs text-to-speech.

Returns MP3 bytes, or None when there is no key or no connection, so the
extension can fall back to the browser's built-in voice and the demo never breaks.
"""
import hashlib
import os
import re
from pathlib import Path

import httpx

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"
DEFAULT_VOICE = "JBFqnCBsd6RMkjVDRZzSG"  # "George", a clear newsreader-style voice


def spoken_text(r: dict) -> str:
    """Short script for one verdict: verdict, headline, quotable line, and the most important caveat."""
    verdict = {
        "supported": "Supported.", "partly_supported": "Partly supported.", "not_supported": "Not supported.",
        "not_covered": "Not covered by the data.", "info": "Here is the data.",
    }.get(r.get("verdict"), "")
    headline = re.sub(r"^(Supported|Not supported|Partly supported|Close|Right direction[^:]*):\s*", "", r.get("headline", ""))
    parts = [verdict, headline.rstrip(".") + "."]
    if r.get("quotable"):
        parts.append(re.sub(r"\s*\([^()]*(?:\([^()]*\)[^()]*)*\)", "", r["quotable"]))  # drop bracketed source detail
    if r.get("source"):
        parts.append(f"Source: {r['source'].split(' (')[0]}.")
    caveats = [c for c in r.get("caveats") or [] if not c.startswith(("Place not named", "Largest categories"))]
    if caveats:
        parts.append("Note: " + caveats[0])
    text = " ".join(p for p in parts if p)
    return text.replace("%", " percent").replace("MoRTH", "Mort").replace("NCRB", "N C R B")[:900]


AUDIO_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "audio"
# 2G twist: 32 kbps mono MP3 is about a quarter of the default 128 kbps, and still clear for speech.
OUTPUT_FORMAT = os.getenv("ELEVENLABS_FORMAT", "mp3_22050_32")


def synthesize(text: str) -> bytes | None:
    key = os.getenv("ELEVENLABS_API_KEY")
    if not key or not text.strip():
        return None
    cached = AUDIO_CACHE / (hashlib.sha1(text.encode("utf-8")).hexdigest() + ".mp3")
    if cached.exists():
        return cached.read_bytes()  # replaying a verdict costs no internet at all
    voice = os.getenv("ELEVENLABS_VOICE_ID") or DEFAULT_VOICE
    try:
        res = httpx.post(
            API.format(voice=voice),
            params={"output_format": OUTPUT_FORMAT},
            headers={"xi-api-key": key, "Content-Type": "application/json"},
            json={"text": text, "model_id": os.getenv("ELEVENLABS_MODEL", "eleven_flash_v2_5")},
            timeout=float(os.getenv("VOICE_TIMEOUT", "8")),
        )
        if res.status_code == 200 and res.content:
            try:
                AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(res.content)
            except OSError:
                pass
            return res.content
    except httpx.HTTPError:
        pass
    return None
