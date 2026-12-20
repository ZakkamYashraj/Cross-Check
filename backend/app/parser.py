"""Turn highlighted text (a sentence or a whole paragraph) into structured claims.

The LLM ONLY parses. It never produces numbers or verdicts.
If no API key is set (or the call fails, e.g. no signal on a train),
a rule-based parser takes over so the tool keeps working offline.
"""
import hashlib
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from pathlib import Path

from .data import ALIASES, known_places, normalise_place

METRIC_WORDS = {
    "killed": ["death", "died", "dead", "killed", "fatal", "fatalit", "toll", "lives"],
    "injured": ["injur", "hurt", "wounded"],
    "accidents": ["accident", "crash", "collision", "mishap", "cases"],
}
MAX_CLAIMS = 25  # a long paste should not flood the panel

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
    return re.sub(r"\s{2,}", " ", re.sub(r"[‘“\"'][^’”\"']{8,}[’”\"']", " ", text))


PUBLICATIONS = r"times of india|hindustan times|indian express|the hindu|deccan chronicle|dt next|india today|news18|ndtv|the new indian express|press trust of india|pti"
NEGATION = re.compile(r"\b(?:did not|didn't|does not|doesn't|has not|hasn't|have not|haven't|was not|wasn't|were not|weren't|not|no longer|never)\b")
QUALIFIERS = [("at_least", r"\b(?:over|more than|above|at least|upwards of|exceeding|in excess of)\s+$"),
              ("at_most", r"\b(?:nearly|almost|close to|under|less than|below|fewer than|up to)\s+$")]
STOP_NAMES = {"The", "In", "On", "At", "As", "A", "An", "According", "Road", "Police", "Data", "This", "That",
              "These", "Speaking", "Contrary", "Over", "Nearly", "About", "Around", "Unlike", "Also", "However",
              "Officials", "Traffic", "Accidents", "Deaths", "January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December", "Sunday", "Monday", "Saturday",
              "NCRB", "MoRTH", "National", "Ministry", "Bureau", "Crime", "Records", "Record", "Union", "State"}


def _normalise_numbers(text: str) -> str:
    """'1.51 lakh' -> '1,51,000', '2 crore' -> '2,00,00,000', '1.2 thousand' -> '1,200';
    '2019-20' -> '2019'; drop Rs amounts and phone numbers so they are never read as claims."""
    def lakh(m):
        try:
            n = round(float(m.group(1)) * {"lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7,
                                             "thousand": 1e3, "million": 1e6}[m.group(2).lower()])
        except (OverflowError, ValueError):
            return " "
        return f"{n:,}" if n < 10 ** 12 else " "
    text = re.sub(r"\d{13,}", " ", text)  # absurdly long numbers: never a real figure, and slow to parse
    text = re.sub(r"(?:\brs\.?|\binr\b|₹)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakh|crore)s?)?", " ", text, flags=re.I)
    text = re.sub(r"\b0\d{2,4}[-\s]\d{6,8}\b", " ", text)                                   # landlines
    text = re.sub(r"\b(?:helpline|toll[- ]free|call|dial|ph(?:one)?\.?|tel\.?)\s*(?:no\.?|number)?\s*:?\s*[\d-]{3,}",
                  " ", text, flags=re.I)
    text = re.sub(r"\b(?:G\.?\s?O\.?(?:\s*\(\w+\))?\s*(?:No\.?|Ms\.?)?|No\.|Ref\.?)\s*\d+", " ", text, flags=re.I)
    text = re.sub(r"\b\d+(?:\.\d+)?\s*(?:lakh|crore)s?\s+(?:rupees|compensation)", " ", text, flags=re.I)
    text = re.sub(r"(\d{1,9}(?:\.\d{1,4})?)\s*(lakhs?|crores?|thousand|million)\b", lakh, text, flags=re.I)
    text = re.sub(r"\b(?:\+91[\s-]?)?[6-9]\d{9}\b", " ", text)          # phone numbers
    text = re.sub(r"\b(19[89]\d|20[0-3]\d)\s*[-–/]\s*(\d{2})\b", r"\1", text)  # 2019-20 -> 2019
    text = re.sub(r"\b(?:section|sec\.?)\s+\d+\w*", " ", text, flags=re.I)
    return text


def _unknown_place(text: str, known: str | None):
    """A capitalised place-like name we have no data for (a street, suburb or unknown town)."""
    if known:
        return None
    clean = re.sub(PUBLICATIONS, " ", text, flags=re.I)
    m = re.search(r"\b(?:[Ii]n|[Oo]n|[Aa]t|[Nn]ear|[Aa]long|[Ff]rom)\s+(?:neighbouring\s+|nearby\s+)?"
                  r"((?:[A-Z][A-Za-z]{1,30})(?:\s+[A-Z][A-Za-z]{1,30}){0,2})", clean)
    if not m:
        m = re.search(r"\b([A-Z][A-Za-z]{2,30}(?:\s+[A-Z][A-Za-z]{2,30})?)\s+(?:district|taluk|zone|police|flyover|"
                      r"junction|bridge|high road|road|salai|nagar|bypass)\b", clean)
    if not m:
        m = re.match(r"\s*((?:[A-Z][a-z]+)(?:\s+[A-Z][a-z]+){0,2})\s+(?:saw|recorded|reported|had|registered|witnessed)\b", clean)
    if not m:
        return None
    words = [w for w in m.group(1).split() if w not in STOP_NAMES]
    name = " ".join(words)
    if not name or normalise_place(name):
        return None
    return name


def _split_clauses(text: str) -> list[str]:
    text = _strip_titles(_normalise_numbers(text))
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip())
    out = []
    for s in sentences:
        parts = re.split(r"\s+followed by\s+|;\s+|,?\s+while\s+|,?\s+and\s+(?=[A-Z])|"
                         r",?\s+(?:compared (?:with|to)|as against|against|versus|vs\.?|(?:down|up) from)\s+(?!(?:19[89]\d|20[0-3]\d)\b)(?=\d)|"
                         r",?\s+and\s+(?=[\d,]{3,}\s+in\s+(?:19[89]\d|20[0-3]\d)\b)", s)
        for i, part in enumerate(parts):
            if part.strip():
                out.append(("\u2063" if i else "") + part.strip())  # invisible mark: same sentence as previous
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
    text = text.lstrip("\u2063")
    t = re.sub(PUBLICATIONS, lambda m: " " * len(m.group()), text.lower())  # "Times of India" is not a place
    names = {p.lower(): p for p in known_places()}
    for a, canon in ALIASES.items():
        names[a] = canon
    hits = []  # (position, -length, place)
    for key, canon in names.items():
        for m in re.finditer(rf"\b{re.escape(key)}\b", t):
            hits.append((m.start(), -len(key), canon))
    # drop matches inside a longer match (e.g. 'india' inside 'all india')
    hits = [h for h in hits if not any(o != h and o[0] <= h[0] < o[0] - o[1] and -o[1] > -h[1] for o in hits)]
    numpos = re.search(r"\b\d{1,3}(?:,\d{2,3})+\b|\b(?!19[89]\d\b|20[0-3]\d\b)\d{2,}\b(?!\s+(?:major\s+|metropolitan\s+)?cities)", t)
    if hits and numpos:
        place = min(hits, key=lambda h: (abs(h[0] - numpos.start()), h[1]))[2]  # the place nearest the figure
    else:
        place = min(hits)[2] if hits else None

    metric = _metric_near_number(t)

    years = [int(y) for y in re.findall(r"\b(19[89]\d|20[0-3]\d)\b", t)]
    direction = "none"
    up = any(w in t for w in UP)
    down = any(w in t for w in DOWN)
    up = up or bool(re.search(r"\bup\s+(?:by\s+)?\d", t))
    down = down or bool(re.search(r"\bdown\s+(?:by\s+)?\d", t))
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
    # rate claims ("81 accidents per lakh population", "18 deaths per 100 accidents")
    rate = re.search(r"(\d{1,6}(?:\.\d{1,3})?)\s{0,3}(?:\w{1,20}\s{1,3}){0,2}per\s+(lakh|1,00,000|100,000|100|thousand|1,000)\b", t)
    claimed_rate = rate_kind = None
    if rate:
        claimed_rate = float(rate.group(1))
        rate_kind = "per_lakh" if rate.group(2) in ("lakh", "1,00,000", "100,000") else "other"
        number = None
    qualifier = None
    if number is not None:
        m_num = re.search(rf"\b{number:,}\b|\b{number}\b".replace(",", ",?"), t)
        if m_num:
            before = t[max(0, m_num.start() - 25):m_num.start()]
            for q, pat in QUALIFIERS:
                if re.search(pat, before):
                    qualifier = q
    negated = bool(NEGATION.search(t))
    relative_year = bool(re.search(r"\b(?:last|this|past|previous|current) year\b|\blast \d+ (?:months|years)\b", t))
    pct = re.search(r"(\d+(?:\.\d+)?)\s*(?:per\s*cent|percent|%)", t)
    claimed_percent = float(pct.group(1)) if pct else None
    if "respectively" in t and len(re.findall(r"\d+(?:\.\d+)?\s*(?:per\s*cent|percent|%)", t)) > 1:
        claimed_percent = None  # "9.5 and 8.5 per cent respectively": can't tell whose is whose, check the counts
    dimension = category = None
    for pattern, dim, cat in CATEGORY_PATTERNS:
        if re.search(pattern, t):
            dimension, category = dim, cat
            break
    superlative = any(w in t for w in SUPERLATIVES)
    year = compare = None
    if direction != "none" and len(years) >= 2:
        m_cmp = re.search(r"\b(?:compared (?:with|to)|from|since|over|than in|against)\s+(?:the\s+)?(?:year\s+)?(19[89]\d|20[0-3]\d)\b", t)
        compare = int(m_cmp.group(1)) if m_cmp else min(years)
        others = [y for y in years if y != compare]
        year = max(others) if others else max(years)
    elif len(years) >= 2 and number is not None:
        # several years: use the one written closest to the claimed figure
        npos = re.search(rf"{number:,}|{number}".replace(",", ",?"), t)
        ypos = [(m.start(), int(m.group())) for m in re.finditer(r"\b(?:19[89]\d|20[0-3]\d)\b", t)]
        year = min(ypos, key=lambda p: abs(p[0] - (npos.start() if npos else 0)))[1] if ypos else years[0]
    elif years:
        year = years[0]
    claimed_range = None
    rng = re.search(r"\bbetween\s+([\d,]{2,})\s+and\s+([\d,]{2,})|\b([\d,]{3,})\s*(?:to|-|–)\s*([\d,]{3,})\b", t)
    if rng:
        lo, hi = [int(x.replace(",", "")) for x in (rng.group(1) or rng.group(3), rng.group(2) or rng.group(4))]
        if lo < hi and not (1900 <= lo <= 2100 and 1900 <= hi <= 2100):
            claimed_range = (lo, hi)
            number = None
    ranking = None
    if re.search(r"\b(?:highest|most|maximum|largest|topped|tops|top|first|number one|no\.? ?1)\b", t) and \
            re.search(r"\b(?:among|in the country|in india|of all|nationally|ranked|ranks|state|states|cities|city)\b", t):
        ranking = "top"
    elif re.search(r"\b(?:lowest|least|fewest|minimum)\b", t):
        ranking = "bottom"
    return dict(clause=text, place=place, metric=metric, year=year, compare_year=compare,
                direction=direction, claimed_number=number, claimed_percent=claimed_percent,
                dimension=dimension, category=category, superlative=superlative,
                parent_hint=_parent_hint(t), qualifier=qualifier, negated=negated,
                claimed_rate=claimed_rate, rate_kind=rate_kind, relative_year=relative_year,
                unknown_place=_unknown_place(text, place), claimed_range=claimed_range, ranking=ranking,
                names_ncrb="ncrb" in t or "crime records" in t)


def _parent_hint(t: str):
    if re.search(r"\bcities\b", t):
        return "All 53 cities"
    if re.search(r"\bindia\b|\bcountry\b|\bnation", t):
        return "All India"
    return None


def _heuristic(text: str) -> list[dict]:
    claims, ctx_year, ctx_metric = [], None, None
    local = False  # once the text says "the city", later clauses are about that city too
    ctx_place = None
    seen = set()
    low = text.lower()
    cites_ncrb = "ncrb" in low or "crime records" in low          # applies to the whole paragraph
    about_cities = bool(re.search(r"\bcities\b", low))
    clauses = _split_clauses(text)
    # A year written at the END of a sentence applies to every part of it:
    # "Delhi (1,400 deaths) followed by Chennai (1,252 deaths) ... during 2019."
    sent_year, later_year = None, [None] * len(clauses)
    for i in range(len(clauses) - 1, -1, -1):
        ys = re.findall(r"\b(?:19[89]\d|20[0-3]\d)\b", clauses[i])
        if ys:
            sent_year = int(ys[0])
        later_year[i] = sent_year
        if not clauses[i].startswith("\u2063"):
            sent_year = None  # sentence boundary: stop the backward fill here
    for i, clause in enumerate(clauses):
        same_sentence = clause.startswith("\u2063")
        c = _heuristic_one(clause)
        if c["year"] is None and later_year[i]:
            c["year"] = later_year[i]
        if c["place"] is None and same_sentence and ctx_place and not c["unknown_place"]:
            c["place"] = ctx_place
        ctx_place = c["place"] or (ctx_place if same_sentence else None)
        cites_ncrb = cites_ncrb or c["names_ncrb"]
        about_cities = about_cities or c["parent_hint"] == "All 53 cities" or "cities" in clause.lower()
        c["names_ncrb"], c["about_cities"] = cites_ncrb, about_cities
        local = local or bool(re.search(r"\b(?:the|this|our) city\b", clause.lower()))
        c["local"] = local
        if c["year"] is None:
            c["year"] = ctx_year
        if c["metric"] is None:
            c["metric"] = ctx_metric
        ctx_year = c["year"] or ctx_year
        ctx_metric = c["metric"] or ctx_metric
        # keep only clauses that actually say something checkable
        checkable = (c["claimed_number"] or c["claimed_percent"] or c["dimension"] or c["claimed_rate"]
                     or c["claimed_range"] or (c["ranking"] and c["place"])
                     or (c["place"] and c["direction"] != "none")
                     or (c["unknown_place"] and (c["direction"] != "none" or c["relative_year"] or c["metric"])))
        key = (c["place"], c["metric"], c["year"], c["claimed_number"], c["claimed_percent"], c["category"])
        if checkable and key not in seen:
            seen.add(key)
            claims.append(c)
        if len(claims) >= MAX_CLAIMS:
            break
    return claims


# ---------------------------------------------------------------------------
# Snowball twist: "slow internet only (2G)". The LLM is the ONLY step that needs
# the internet, so it is optional, time-boxed, cached, and kept small.
# ---------------------------------------------------------------------------
CACHE_FILE = Path(__file__).resolve().parents[1] / ".cache" / "claims.json"
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "4"))      # seconds; on 2G a slow call is worse than none
BACKOFF_SECONDS = 120                                   # after a slow/failed call, stay offline this long
_state = {"llm_down_until": 0.0}


def _cache_load() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _cache_save(key: str, claims: list[dict]) -> None:
    try:
        data = _cache_load()
        data[key] = claims
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(data), encoding="utf-8")
    except Exception:
        pass


def _places_in(text: str) -> list[str]:
    """Only the place names that actually appear in the text: keeps the request tiny."""
    t = text.lower()
    names = {p.lower(): p for p in known_places()} | {a: c for a, c in ALIASES.items()}
    return sorted({c for k, c in names.items() if re.search(rf"\b{re.escape(k)}\b", t)})


# Fastest first: "lite" models answer in about a second. Thinking is switched off below: parsing one
# sentence into JSON needs no reasoning, and thinking can take several seconds on its own.
GEMINI_MODELS = ["gemini-flash-lite-latest", "gemini-2.5-flash-lite", "gemini-flash-latest", "gemini-3.8-flash",
                 "gemini-3.7-flash", "gemini-2.5-flash"]
_gemini = {"model": None}  # the first model name that worked, remembered so later calls skip the probing


_POOL = ThreadPoolExecutor(max_workers=2)


def _short_error(exc: Exception) -> str:
    """A reason a journalist (and the developer) can read in the panel footer."""
    import httpx
    if isinstance(exc, (TimeoutError, FuturesTimeout, httpx.TimeoutException)):
        return f"timed out after {LLM_TIMEOUT:g} s"
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return {400: "rejected the request (400)", 401: "key not accepted (401)", 403: "key not allowed (403)",
                429: "free-tier limit reached (429)"}.get(code, f"error {code}")
    if isinstance(exc, httpx.ConnectError):
        return "no connection"
    if isinstance(exc, (ValueError, KeyError, IndexError)):
        return "unreadable answer"
    return type(exc).__name__


def _ask_anthropic(key: str, content: str) -> str:
    import anthropic

    client = anthropic.Anthropic(api_key=key, timeout=LLM_TIMEOUT, max_retries=0)
    msg = client.messages.create(
        model=os.getenv("CLAIM_MODEL", "claude-haiku-5-5"),
        max_tokens=700,
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
    )
    return msg.content[0].text


def _ask_gemini(key: str, content: str, deadline: float) -> str:
    """Google Gemini (free tier) over plain HTTPS, same time box as the Anthropic path."""
    import httpx

    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": content}]}],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 700, "responseMimeType": "application/json",
                             "thinkingConfig": {"thinkingBudget": 0}},
    }
    names = [os.getenv("GEMINI_MODEL")] if os.getenv("GEMINI_MODEL") else []
    names += [_gemini["model"]] if _gemini["model"] else GEMINI_MODELS
    for name in names:
        left = deadline - time.time()
        if left <= 0.2:
            break
        res = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json=body, timeout=left,
        )
        if res.status_code == 404:
            continue  # model name not available on this key: try the next one
        if res.status_code == 400 and "thinkingConfig" in body["generationConfig"]:
            body["generationConfig"].pop("thinkingConfig")  # a model that can't switch thinking off: retry plainly
            left = deadline - time.time()
            if left <= 0.2:
                break
            res = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=body, timeout=left,
            )
        res.raise_for_status()
        _gemini["model"] = name
        return res.json()["candidates"][0]["content"]["parts"][0]["text"]
    raise RuntimeError("no Gemini model name was found for this key (all 404)")


def _llm(text: str) -> tuple[list[dict] | None, dict]:
    """Returns (claims or None, network info). Uses Anthropic if its key is set, else Gemini."""
    info = {"bytes_sent": 0, "bytes_received": 0, "ms": 0}
    a_key, g_key = os.getenv("ANTHROPIC_API_KEY"), os.getenv("GEMINI_API_KEY")
    if not (a_key or g_key):
        return None, info
    if time.time() < _state["llm_down_until"]:
        info["error"] = f"paused for 2 min after: {_state.get('last_error', 'a failed call')}"
        return None, info
    content = f"Places: {', '.join(_places_in(text)) or 'none'}\n\nText: {text}"
    info["bytes_sent"] = len((SYSTEM + content).encode("utf-8")) + 200  # + request overhead
    info["provider"] = "anthropic" if a_key else "gemini"
    start = time.time()
    try:
        # Hard wall-clock limit: HTTP timeouts apply per step (connect, read...), so on a weak link a call can
        # run several times longer. The thread gives up after LLM_TIMEOUT no matter what.
        call = (lambda: _ask_anthropic(a_key, content)) if a_key else (lambda: _ask_gemini(g_key, content, start + LLM_TIMEOUT))
        future = _POOL.submit(call)
        try:
            raw = future.result(timeout=LLM_TIMEOUT)
        except FuturesTimeout:
            raise TimeoutError(f"no answer within {LLM_TIMEOUT:g} s")
        info["bytes_received"] = len(raw.encode("utf-8")) + 300
        info["ms"] = int((time.time() - start) * 1000)
        data = json.loads(raw[raw.index("["): raw.rindex("]") + 1])
        keys = ("clause", "place", "metric", "year", "compare_year", "direction", "claimed_number",
                "claimed_percent", "superlative", "dimension", "category")
        out = []
        for c in data:
            item = {k: c.get(k) for k in keys} | {"direction": c.get("direction") or "none"}
            item["parent_hint"] = _parent_hint(str(item.get("clause") or "").lower())
            out.append(item)
        return out, info
    except Exception as exc:
        info["ms"] = int((time.time() - start) * 1000)
        info["error"] = _short_error(exc)
        _state["llm_down_until"] = time.time() + BACKOFF_SECONDS  # slow or offline: stop trying for a while
        _state["last_error"] = info["error"]
        return None, info


def _apply_default_place(claims: list[dict], default_place: str | None) -> list[dict]:
    for c in claims:
        if not c.get("place") and c.get("parent_hint") == "All India":
            c["place"] = "All India"
    if not default_place:
        return claims
    for c in claims:
        if not c.get("place") and c.get("parent_hint") == "All India":
            c["place"] = "All India"  # "the country's roads": national, never the beat
        if not c.get("place") and not c.get("unknown_place"):
            c["place"] = default_place
            c["place_assumed"] = True
    return claims


def parse_claims(text: str, default_place: str | None = None, mode: str = "auto") -> tuple[list[dict], str, dict]:
    """Returns (claims, parser_used, network).

    mode="low_bandwidth": never touch the internet; rules parser on this machine.
    mode="auto"/"full":   cache first, then the LLM within LLM_TIMEOUT, else rules.
    """
    net = {"bytes_sent": 0, "bytes_received": 0, "ms": 0}
    default_place = (normalise_place(default_place) or (default_place or "").strip() or None) if default_place else None
    if mode != "low_bandwidth" and text.strip():
        key = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()
        cached = _cache_load().get(key)
        if cached:
            return _apply_default_place([dict(c) for c in cached], default_place), "cache", net
        claims, net = _llm(text)
        if claims:
            _cache_save(key, claims)
            return _apply_default_place([dict(c) for c in claims], default_place), "llm", net
    return _apply_default_place(_heuristic(text), default_place), "rules", net
