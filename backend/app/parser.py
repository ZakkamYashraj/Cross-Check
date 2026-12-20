"""Turn a highlighted sentence into a structured claim.

The LLM ONLY parses the claim. It never produces numbers or verdicts.
If no API key is set (or the call fails, e.g. no signal on a train),
a rule-based parser takes over so the tool keeps working offline.
"""
import json
import os
import re

from .data import ALIASES, known_places

METRIC_WORDS = {
    "killed": ["death", "died", "dead", "killed", "fatal", "fatalit", "toll", "lives"],
    "injured": ["injur", "hurt", "wounded"],
    "accidents": ["accident", "crash", "collision", "mishap", "road accidents"],
}
UP = ["rose", "rise", "risen", "increase", "went up", "up by", "jump", "surge", "spike", "higher", "grew", "more "]
DOWN = ["fell", "fall", "drop", "decline", "decrease", "went down", "down by", "lower", "reduc", "fewer", "less "]

SYSTEM = (
    "You extract a road-accident claim from a news sentence into JSON. "
    "Output ONLY JSON with keys: place (string or null), metric (accidents|killed|injured|null), "
    "year (int or null), compare_year (int or null), direction (increase|decrease|none), "
    "claimed_number (number or null). "
    "'this year'/'last month' etc. with no explicit year -> year null. "
    "Use ONLY place names from the provided list when possible. Never invent numbers."
)


def _heuristic(text: str) -> dict:
    t = text.lower()
    places = sorted(known_places(), key=len, reverse=True)
    names = {p.lower(): p for p in places}
    for a, canon in ALIASES.items():
        names.setdefault(a, canon)
    place = None
    for key in sorted(names, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", t):
            place = names[key]
            break
    # prefer a city/state over 'All India' when both appear
    metric = None
    for m, words in METRIC_WORDS.items():
        if any(w in t for w in words):
            metric = m
            break
    years = [int(y) for y in re.findall(r"\b(19[89]\d|20[0-3]\d)\b", t)]
    direction = "none"
    if any(w in t for w in UP):
        direction = "increase"
    if any(w in t for w in DOWN):
        direction = "decrease" if direction == "none" else "none"
    number = None
    for raw in re.findall(r"\b\d{1,3}(?:,\d{2,3})+\b|\b\d+\b", text):
        n = int(raw.replace(",", ""))
        if "," not in raw and 1900 <= n <= 2100:
            continue  # looks like a year
        if n >= 20:
            number = n
            break
    year = compare = None
    if len(years) >= 2:
        compare, year = sorted(years)[:2]
    elif len(years) == 1:
        year = years[0]
    return dict(place=place, metric=metric, year=year, compare_year=compare,
                direction=direction, claimed_number=number)


def _llm(text: str) -> dict | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=key, timeout=15)
        msg = client.messages.create(
            model=os.getenv("CLAIM_MODEL", "claude-haiku-5-5"),
            max_tokens=300,
            system=SYSTEM,
            messages=[{"role": "user", "content": f"Places: {', '.join(known_places())}\n\nSentence: {text}"}],
        )
        raw = msg.content[0].text
        raw = raw[raw.index("{"): raw.rindex("}") + 1]
        return json.loads(raw)
    except Exception:
        return None


def parse_claim(text: str) -> tuple[dict, str]:
    """Returns (claim, parser_used)."""
    claim = _llm(text)
    if claim:
        base = _heuristic(text)
        for k in ("place", "metric", "year", "compare_year", "direction", "claimed_number"):
            claim.setdefault(k, base[k])
        return claim, "llm"
    return _heuristic(text), "rules"
