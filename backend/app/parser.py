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
UP = ["rose", "rise", "risen", "increase", "went up", "jump", "surge", "spike", "higher", "grew"]
DOWN = ["fell", "fall", "drop", "decline", "decrease", "went down", "lower", "reduc", "fewer"]

# (regex, dimension, category) - first match wins, so specific phrases come first.
CATEGORY_PATTERNS = [
    (r"fatigue|drowsy|sleepy", "cause", "Driver fatigue"),
    (r"poor visibility|low visibility", "cause", "Weather: poor visibility"),
    (r"pedestrian crossing|zebra crossing", "place", "At pedestrian crossing"),
    (r"near (?:a |the )?(?:school|college)", "place", "Near school / college"),
    (r"near (?:a |the )?homes?|residential", "place", "Near homes"),
    (r"near (?:a |the )?(?:religious|temple|mosque|church)", "place", "Near religious place"),
    (r"t[- ]junction", "junction", "T-Junction"),
    (r"y[- ]junction", "junction", "Y-Junction"),
    (r"four[- ]arm", "junction", "Four arm Junction"),
    (r"round ?about", "junction", "Round about Junction"),
    (r"staggered", "junction", "Staggered Junction"),
    (r"over-?speed|speeding", "violation", "Over-speeding"),
    (r"drunk|drink|alcohol", "violation", "Drunk driving / drugs"),
    (r"wrong side", "violation", "Driving on wrong side"),
    (r"red[- ]light", "violation", "Jumping red light"),
    (r"mobile phone|using (?:a )?phone", "violation", "Using mobile phone"),
    (r"\brain|\brainy", "weather", "Rainy"),
    (r"\bfog|\bmist", "weather", "Foggy / misty"),
    (r"traffic light|traffic signal", "traffic_control", "Traffic light"),
    (r"uncontrolled", "traffic_control", "Uncontrolled"),
    (r"pedestrian", "road_user", "Pedestrian"),
    (r"two[- ]?wheeler|motorcycl|\bbikes?\b|scooter", "road_user", "Two-wheeler"),
    (r"cyclist|bicycle", "road_user", "Bicycle"),
    (r"auto[- ]?rickshaw", "road_user", "Auto-rickshaw"),
    (r"truck|lorry", "road_user", "Truck or lorry"),
    (r"\bbus(?:es)?\b", "road_user", "Bus"),
    (r"\bcars?\b|\btaxi", "road_user", "Car, taxi, van or LMV"),
]
SUPERLATIVES = ["most", "majority", "largest", "biggest", "highest share", "leading", "top cause", "main cause", "chief"]

SYSTEM = (
    "You extract every checkable road-accident claim from news text into a JSON ARRAY. "
    "Each item has keys: clause (the exact words of that claim), place (string or null), "
    "metric (accidents|killed|injured|null), year (int or null), compare_year (int or null), "
    "direction (increase|decrease|none), claimed_number (number or null), "
    "claimed_percent (number or null: the % figure in the claim), superlative (true if it says most/majority/leading), "
    "dimension and category when the claim is about a share of a breakdown, else null. "
    "Dimensions and categories: road_user (Pedestrian, Two-wheeler, Bicycle, Auto-rickshaw, Truck or lorry, Bus, Car, taxi, van or LMV), "
    "violation (Over-speeding, Drunk driving / drugs, Driving on wrong side, Jumping red light, Using mobile phone), "
    "weather (Rainy, Foggy / misty), traffic_control (Traffic light, Uncontrolled), "
    "junction (T-Junction, Y-Junction, Four arm Junction, Round about Junction, Staggered Junction), "
    "place (Near school / college, Near homes, At pedestrian crossing, Near religious place). "
    "A claimed_number is a count, never a percentage. "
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
        for part in re.split(r"\s+followed by\s+|;\s+|,?\s+while\s+|,?\s+and\s+(?=[A-Z])", s):
            if part.strip():
                out.append(part.strip())
    return out


def _first_pos(t: str, words: list[str]):
    pos = [t.find(w) for w in words if w in t]
    return min(pos) if pos else None


def _metric_near_number(t: str):
    """Pick the metric word closest to the claimed count, so 'accidents killed 1,51,113 people' -> killed
    and '3,043 accidents and 668 fatalities' -> accidents. Falls back to the first metric word."""
    hits = []
    for m, words in METRIC_WORDS.items():
        for w in words:
            for mm in re.finditer(re.escape(w), t):
                hits.append((mm.start(), m))
    if not hits:
        return None
    plain = re.sub(r"\d+(?:\.\d+)?\s*(?:per\s*cent|percent|%)", lambda x: " " * len(x.group()), t)
    num = None
    for mm in re.finditer(r"\b\d{1,3}(?:,\d{2,3})+\b|\b\d+\b", plain):
        raw = mm.group()
        n = int(raw.replace(",", ""))
        if ("," in raw or not 1900 <= n <= 2100) and n >= 20:
            num = (mm.start(), mm.end())
            break
    if num is None:
        return min(hits)[1]
    def dist(h):
        pos = h[0]
        return pos - num[1] if pos >= num[1] else (num[0] - pos) * 1.5  # slight preference for words after the number
    return min(hits, key=dist)[1]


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

    metric = _metric_near_number(t)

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
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(?:per\s*cent|percent|%)", t)
    claimed_percent = float(pct.group(1)) if pct else None
    dimension = category = None
    for pattern, dim, cat in CATEGORY_PATTERNS:
        if re.search(pattern, t):
            dimension, category = dim, cat
            break
    superlative = any(w in t for w in SUPERLATIVES)
    year = compare = None
    if len(years) >= 2:
        compare, year = sorted(years)[:2]
    elif len(years) == 1:
        year = years[0]
    return dict(clause=text, place=place, metric=metric, year=year, compare_year=compare,
                direction=direction, claimed_number=number, claimed_percent=claimed_percent,
                dimension=dimension, category=category, superlative=superlative,
                parent_hint=_parent_hint(t))


def _parent_hint(t: str):
    if re.search(r"\bcities\b", t):
        return "All 53 cities"
    if re.search(r"\bindia\b|\bcountry\b|\bnation", t):
        return "All India"
    return None


def _heuristic(text: str) -> list[dict]:
    claims, ctx_year, ctx_metric = [], None, None
    local = False  # once the text says "the city", later clauses are about that city too
    for clause in _split_clauses(text):
        c = _heuristic_one(clause)
        local = local or bool(re.search(r"\b(?:the|this|our) city\b", clause.lower()))
        c["local"] = local
        if c["year"] is None:
            c["year"] = ctx_year
        if c["metric"] is None:
            c["metric"] = ctx_metric
        ctx_year = c["year"] or ctx_year
        ctx_metric = c["metric"] or ctx_metric
        # keep only clauses that actually say something checkable
        checkable = c["claimed_number"] or c["claimed_percent"] or c["dimension"] or (c["place"] and c["direction"] != "none")
        if checkable:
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
        keys = ("clause", "place", "metric", "year", "compare_year", "direction", "claimed_number",
                "claimed_percent", "superlative", "dimension", "category")
        out = []
        for c in data:
            item = {k: c.get(k) for k in keys} | {"direction": c.get("direction") or "none"}
            item["parent_hint"] = _parent_hint(str(item.get("clause") or "").lower())
            out.append(item)
        return out
    except Exception:
        return None


def _apply_default_place(claims: list[dict], default_place: str | None) -> list[dict]:
    if not default_place:
        return claims
    for c in claims:
        if not c.get("place"):
            c["place"] = default_place
            c["place_assumed"] = True
    return claims


def parse_claims(text: str, default_place: str | None = None) -> tuple[list[dict], str]:
    """Returns (claims, parser_used). default_place fills in claims that name no place."""
    claims = _llm(text)
    if claims:
        return _apply_default_place(claims, default_place), "llm"
    return _apply_default_place(_heuristic(text), default_place), "rules"
