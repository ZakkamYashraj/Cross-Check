"""Turn highlighted text (a sentence or a whole paragraph) into structured claims.

The LLM ONLY parses. It never produces numbers or verdicts.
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
    "accidents": ["accident", "crash", "collision", "mishap", "cases"],
}
UP = ["rose", "rise", "risen", "increase", "went up", "up by", "jump", "surge", "spike", "higher", "grew"]
DOWN = ["fell", "fall", "drop", "decline", "decrease", "went down", "down by", "lower", "reduc", "fewer"]

SYSTEM = (
    "You extract every checkable road-accident claim from news text into a JSON ARRAY. "
    "Each item has keys: clause (the exact words of that claim), place (string or null), "
    "metric (accidents|killed|injured|null), year (int or null), compare_year (int or null), "
    "direction (increase|decrease|none), claimed_number (number or null). "
    "Ignore names of reports and publications. Carry the year and metric from earlier in the "
    "text to later claims that omit them. Percentages are not claimed_number. "
    "Use ONLY place names from the provided list. Never invent numbers. Output ONLY the JSON array."
)


def _strip_titles(text: str) -> str:
    """Drop quoted titles like 'Accidental Deaths and Suicides in India 2019'."""
    return re.sub(r"[‘“\"'][^’”\"']{8,}[’”\"']", " ", text)


def _split_clauses(text: str) -> list[str]:
    text = _strip_titles(text)
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())
    out = []
    for s in sentences:
        for part in re.split(r"\s+followed by\s+|;\s+|,?\s+and\s+(?=[A-Z])", s):
            if part.strip():
                out.append(part.strip())
    return out


def _first_pos(t: str, words: list[str]):
    pos = [t.find(w) for w in words if w in t]
    return min(pos) if pos else None


def _heuristic_one(text: str) -> dict:
    t = text.lower()
    names = {p.lower(): p for p in known_places()}
    for a, canon in ALIASES.items():
        names[a] = canon
    best = None  # (position, -length, place)
    for key, canon in names.items():
        m = re.search(rf"\b{re.escape(key)}\b", t)
        if m:
            cand = (m.start(), -len(key), canon)
            if best is None or cand < best:
                best = cand
    place = best[2] if best else None

    metric, mpos = None, None
    for m, words in METRIC_WORDS.items():
        pos = _first_pos(t, words)
        if pos is not None and (mpos is None or pos < mpos):
            metric, mpos = m, pos

    years = [int(y) for y in re.findall(r"\b(19[89]\d|20[0-3]\d)\b", t)]
    direction = "none"
    up = any(w in t for w in UP)
    down = any(w in t for w in DOWN)
    if up != down:
        direction = "increase" if up else "decrease"

    number = None
    plain = re.sub(r"\d+(?:\.\d+)?\s*(?:per\s*cent|percent|%)", " ", t)  # drop percentages
    plain = re.sub(r"\b\d+\s+(?:major\s+|metropolitan\s+)?cities\b", " ", plain)  # '53 cities'
    for raw in re.findall(r"\b\d{1,3}(?:,\d{2,3})+\b|\b\d+\b", plain):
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
    return dict(clause=text, place=place, metric=metric, year=year, compare_year=compare,
                direction=direction, claimed_number=number)


def _heuristic(text: str) -> list[dict]:
    claims, ctx_year, ctx_metric = [], None, None
    for clause in _split_clauses(text):
        c = _heuristic_one(clause)
        if c["year"] is None:
            c["year"] = ctx_year
        if c["metric"] is None:
            c["metric"] = ctx_metric
        ctx_year = c["year"] or ctx_year
        ctx_metric = c["metric"] or ctx_metric
        # keep only clauses that actually say something checkable
        if c["place"] or c["claimed_number"] or c["direction"] != "none":
            claims.append(c)
    return claims


def _llm(text: str) -> list[dict] | None:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=key, timeout=20)
        msg = client.messages.create(
            model=os.getenv("CLAIM_MODEL", "claude-haiku-5-5"),
            max_tokens=1200,
            system=SYSTEM,
            messages=[{"role": "user", "content": f"Places: {', '.join(known_places())}\n\nText: {text}"}],
        )
        raw = msg.content[0].text
        data = json.loads(raw[raw.index("["): raw.rindex("]") + 1])
        keys = ("clause", "place", "metric", "year", "compare_year", "direction", "claimed_number")
        return [{k: c.get(k) for k in keys} | {"direction": c.get("direction") or "none"} for c in data]
    except Exception:
        return None


def parse_claims(text: str) -> tuple[list[dict], str]:
    """Returns (claims, parser_used)."""
    claims = _llm(text)
    if claims:
        return claims, "llm"
    return _heuristic(text), "rules"
