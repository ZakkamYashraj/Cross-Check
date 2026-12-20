import re

"""Deterministic fact-check. All numbers come from the tables, never from an LLM."""
from .data import CITY_STATE, latest_year, load_breakdown, lookup, normalise_place

METRIC_LABEL = {"accidents": "road accidents", "killed": "road deaths", "injured": "people injured"}


def _pick_source(by_source: dict, years: list[int]):
    """Best single source that covers every requested year."""
    ok = [(s, d) for s, d in by_source.items() if all(y in d for y in years)]
    if not ok:
        return None, None
    ok.sort(key=lambda sd: len(sd[1]), reverse=True)
    return ok[0]


def _pct(a: float, b: float) -> float:
    return (b - a) / a * 100 if a else 0.0


def _result(verdict, headline, claim, **kw):
    return {"verdict": verdict, "headline": headline, "claim": claim,
            "numbers": kw.get("numbers", []), "source": kw.get("source"),
            "quotable": kw.get("quotable"), "caveats": kw.get("caveats", [])}


DIM_LABEL = {
    "road_user": "road user", "violation": "traffic violation", "weather": "weather",
    "traffic_control": "traffic control", "junction": "junction type", "place": "location",
    "cause": "cause",
}


DIM_COVERAGE = {
    "road_user": "Road-user tables exist for states, UTs and all-India only, not for cities.",
    "violation": "Violation tables exist for states, UTs and all-India only, not for cities.",
    "weather": "Weather tables exist for states, UTs and all-India only, not for cities.",
    "traffic_control": "Traffic-control tables exist for states, UTs and all-India only, not for cities.",
    "junction": "Junction-type tables exist for about 50 big cities only.",
    "place": "Deaths-by-place tables exist for states, UTs and 53 cities.",
    "cause": "Cause tables exist for all-India only.",
}


def _context(place, dim, cat, metric):
    """When a city has no breakdown, show the state (or all-India) figure, clearly labelled."""
    parent = "All India" if dim == "cause" else CITY_STATE.get(place)
    if not parent or parent == place:
        return []
    sub = load_breakdown()
    sub = sub[(sub.place == parent) & (sub.dimension == dim)]
    if sub.empty:
        return []
    metric = metric if metric in ("accidents", "killed") and not sub[metric].isna().all() else (
        "accidents" if not sub["accidents"].isna().all() else "killed")
    year = int(sub.year.max())
    sub = sub[sub.year == year]
    totals = sub.groupby("category")[metric].sum().sort_values(ascending=False)
    total = float(totals.sum())
    if total == 0:
        return []
    what = "deaths" if metric == "killed" else "accidents"
    top = ", ".join(f"{k} {v / total * 100:.1f}%" for k, v in totals.head(3).items())
    out = []
    if cat in totals.index:
        out.append(f"For context only (not a check of {place}): in {parent}, {cat} was "
                   f"{totals[cat] / total * 100:.1f}% of {what} in {year}.")
    out.append(f"Largest categories in {parent}, {year}: {top}.")
    return out


def _share_tolerance(claimed: float):
    return 0.6, 2.0  # percentage points: 'supported' within rounding, 'partly' within 2 points


def _grade(claimed, actual, claim, headline_ok, numbers, source, quotable, caveats):
    gap = abs(claimed - actual)
    ok, near = _share_tolerance(claimed)
    if gap <= ok:
        v, h = "supported", f"Supported: {headline_ok} is {actual:.1f}% (claim: {claimed:g}%)"
    elif gap <= near:
        v, h = "partly_supported", f"Close: {headline_ok} is {actual:.1f}%, claim says {claimed:g}%"
    else:
        v, h = "not_supported", f"Not supported: {headline_ok} is {actual:.1f}%, claim says {claimed:g}%"
    return _result(v, h, claim, numbers=numbers, source=source, quotable=quotable, caveats=caveats)


def check_share(claim: dict) -> dict:
    """Claims about a share: '30% of deaths were pedestrians', 'Chennai is 10.2% of city accidents'."""
    place = normalise_place(claim.get("place"))
    dim, cat = claim.get("dimension"), claim.get("category")
    metric = claim.get("metric")
    year = claim.get("year")
    pct = claim.get("claimed_percent")
    claim = {**claim, "place": place}

    # ---- A. share of a breakdown (by cause, road user, junction...) -------------------------
    if dim == "violation" and claim.get("names_ncrb") and cat in ("Over-speeding", "Drunk driving / drugs"):
        dim, cat = "cause", {"Over-speeding": "Over-speeding",
                             "Drunk driving / drugs": "Driving under influence of drugs / alcohol"}[cat]
        claim = {**claim, "dimension": dim, "category": cat}
    if dim:
        bd = load_breakdown()
        about_a_city = claim.get("local") or bool(re.search(r"\b(?:the|this|our) city\b", str(claim.get("clause") or "").lower()))
        if not place and not about_a_city and (claim.get("parent_hint") == "All India" or dim == "cause"):
            place = "All India"
        if not place:
            return _result("not_covered", "No place recognised, so the claim cannot be checked.", claim,
                           caveats=["Name the place in the text, or set your default place in the panel."])
        assumed = [f"Place not named in the text; assumed {place} (your default place)."] if claim.get("place_assumed") else []
        sub = bd[(bd.place == place) & (bd.dimension == dim)]
        if sub.empty:
            return _result("not_covered", f"No breakdown by {DIM_LABEL.get(dim, dim)} for {place} in our data.",
                           claim, caveats=assumed + [DIM_COVERAGE.get(dim, "")] + _context(place, dim, cat, metric))
        if metric not in ("accidents", "killed"):
            metric = "killed" if sub["accidents"].isna().all() else "accidents"
        if sub[metric].isna().all():
            metric = "killed" if metric == "accidents" else "accidents"
        yrs = sorted(sub.year.unique())
        year = year if year in yrs else (None if year else yrs[-1])
        if year is None:
            return _result("not_covered", f"No {DIM_LABEL[dim]} breakdown for {place} in the year asked.", claim,
                           caveats=[f"Years available: {[int(y) for y in yrs]}"])
        sub = sub[sub.year == year]
        src = sub.source.iloc[0]
        totals = sub.groupby("category")[metric].sum().sort_values(ascending=False)
        total = float(totals.sum())
        if total == 0 or cat not in totals.index:
            return _result("not_covered", f"No {cat} figures for {place}, {year}.", claim)
        val = float(totals[cat])
        share = val / total * 100
        what = "deaths" if metric == "killed" else "accidents"
        rank = list(totals.index).index(cat) + 1
        top = ", ".join(f"{k} {v / total * 100:.1f}%" for k, v in totals.head(3).items())
        nums = [{"year": f"{cat} ({year})", "value": int(val)}, {"year": "All categories", "value": int(total)}]
        quote = (f"In {_where(place)}, {_plain(cat)} accounted for {share:.1f}% of road {what} in {year} "
                 f"({int(val):,} of {int(total):,}), according to {_src(src)}.")
        cav = assumed + [f"Largest categories: {top}."]
        if dim == "place":
            cav.append("'Other' covers most deaths, so place-based shares are small by construction.")
        head = f"{cat}: {share:.1f}% of {what} in {place}, {year}"
        count = claim.get("claimed_number")
        if count and pct is None and not claim.get("superlative"):
            gap = abs(count - val) / val * 100 if val else 100
            if gap <= 2:
                v, h = "supported", f"Supported: {cat} {what} in {place} were {int(val):,} (claim: {int(count):,})"
            elif gap <= 10:
                v, h = "partly_supported", f"Close: data says {int(val):,} {cat} {what}, claim says {int(count):,}"
            else:
                v, h = "not_supported", f"Not supported: data says {int(val):,} {cat} {what}, claim says {int(count):,}"
            return _result(v, h, claim, numbers=nums, source=src, quotable=quote, caveats=cav)
        if pct is not None:
            return _grade(pct, share, claim, head.split(":")[0] + f" share of {what}", nums, src, quote, cav)
        if claim.get("superlative"):
            if rank == 1:
                v, h = "supported", f"Supported: {cat} is the largest category ({share:.1f}% of {what})"
            else:
                lead = totals.index[0]
                v, h = "not_supported", f"Not supported: {cat} ranks #{rank} ({share:.1f}%); {lead} leads"
            return _result(v, h, claim, numbers=nums, source=src, quotable=quote, caveats=cav)
        return _result("info", head, claim, numbers=nums, source=src, quotable=quote, caveats=cav)

    # ---- B. a place's share of a bigger total ('Chennai is 10.2% of city accidents') --------
    parent = claim.get("parent_hint")
    if not place or not parent:
        return _result("not_covered", "A percentage was claimed but not what it is a share of.", claim,
                       caveats=["Say what the percentage is of (for example 'of all road accidents in India')."])
    if metric not in METRIC_LABEL:
        return _result("not_covered", "Could not tell what is being counted (accidents, deaths or injuries).", claim)
    mine, big = lookup(place, metric), lookup(parent, metric)
    cands = []
    for src, d in mine.items():
        base = src.replace(" (city)", "").replace(" (state)", "").replace(" (union territory)", "")
        for src2, d2 in big.items():
            if src2.startswith(base) or src == src2:
                for y in d:
                    if y in d2 and (year is None or y == year):
                        cands.append((y, src, d[y], d2[y]))
    if not cands:
        return _result("not_covered", f"No source gives both {place} and {parent} for this measure/year.", claim)
    y, src, a, b = sorted(cands, reverse=True)[0]
    share = a / b * 100
    label = METRIC_LABEL[metric]
    nums = [{"year": f"{place} ({y})", "value": int(a)}, {"year": f"{parent} ({y})", "value": int(b)}]
    quote = f"{place} had {int(a):,} of the {int(b):,} {label} in {_where(parent)} in {y}, a {share:.1f}% share, according to {_src(src)}."
    return _grade(pct, share, claim, f"{place}'s share of {label}", nums, src, quote, [])


SOURCE_PRIORITY = ["MoRTH 2023 report", "MoRTH (earlier reports)", "NCRB 2019", "NCRB 2017-2019",
                   "Tamil Nadu series"]


def _priority(src: str) -> int:
    for i, p in enumerate(SOURCE_PRIORITY):
        if src.startswith(p):
            return i
    return len(SOURCE_PRIORITY)


PLAIN_CATEGORY = {
    "Pedestrian": "pedestrians", "Two-wheeler": "two-wheeler riders", "Bicycle": "cyclists",
    "Car, taxi, van or LMV": "car, taxi and van occupants", "Truck or lorry": "truck and lorry occupants",
    "Bus": "bus occupants", "Auto-rickshaw": "auto-rickshaw occupants",
    "Weather: poor visibility": "poor visibility", "Poor Visibility Due to Weather": "poor visibility",
    "Driving under influence of drugs / alcohol": "drunk or drugged driving", "Drunk driving / drugs": "drunk or drugged driving",
    "Near homes": "places near homes", "Near school / college": "places near schools and colleges",
    "At pedestrian crossing": "pedestrian crossings", "Uncontrolled": "uncontrolled junctions",
    "Traffic light": "junctions with traffic lights", "Rainy": "rainy weather", "Foggy / misty": "fog or mist",
}


def _plain(cat: str) -> str:
    if cat in PLAIN_CATEGORY:
        return PLAIN_CATEGORY[cat]
    if cat in ("T-Junction", "Y-Junction"):
        return cat.replace("Junction", "junctions")
    if cat.endswith("Junction"):
        return cat.replace(" Junction", " junctions").replace("Round about", "roundabout").replace("Four arm", "four-arm")
    return cat[0].lower() + cat[1:]


def _where(place: str) -> str:
    return {"All India": "India", "All 53 cities": "India's 53 largest cities"}.get(place, place)


def _src(src: str) -> str:
    """'NCRB 2017-2019 (deaths by place, summed)' -> 'NCRB'; 'MoRTH 2023 report 2019-2023' -> 'MoRTH (2023 report)'."""
    if src.startswith("MoRTH 2023"):
        return "MoRTH (2023 report)"
    if src.startswith("MoRTH"):
        return "MoRTH"
    if src.startswith("NCRB"):
        return "NCRB"
    return src.split(" (")[0]


def _tolerance(claimed: float, val: float) -> float:
    """Allowed gap: rounding of the number as written (65,000 -> +-500), at least 0.1% of the true value."""
    n = int(round(claimed))
    zeros = len(str(n)) - len(str(n).rstrip("0")) if n else 0
    return max(10 ** zeros / 2, 0.001 * val, 0.5)


def _grade_count(claimed, val, qualifier):
    """'supported' | 'partly_supported' | 'not_supported' for a count, honouring over/nearly."""
    if qualifier == "at_least":
        if val >= claimed - _tolerance(claimed, val):
            return "supported" if val <= claimed * 1.25 else "partly_supported"
        return "not_supported"
    if qualifier == "at_most":
        if val <= claimed + _tolerance(claimed, val):
            return "supported" if val >= claimed * 0.85 else "partly_supported"
        return "not_supported"
    gap = abs(claimed - val)
    if gap <= _tolerance(claimed, val):
        return "supported"
    return "partly_supported" if gap <= 0.05 * val else "not_supported"


def check(claim: dict) -> dict:
    if claim.get("unknown_place"):
        name = claim["unknown_place"]
        return _result("not_covered", f"No figures for '{name}'. The smallest areas covered are whole cities.", claim,
                       caveats=["Official tables cover India, states, UTs and about 50 big cities, not streets, "
                                "suburbs or smaller towns."])
    if claim.get("relative_year") and not claim.get("year"):
        return _result("not_covered", "The claim is about a recent period ('last year', 'this year'). "
                       "Our official data is not that recent.", claim,
                       caveats=["City figures end in 2019; state accident totals end in 2023."])
    if claim.get("claimed_rate") is not None:
        return check_rate(claim)
    # "accidents went up by 5 per cent" is a trend claim with a size, not a share.
    if (claim.get("claimed_percent") is not None and not claim.get("dimension")
            and claim.get("direction") in ("increase", "decrease")):
        return check(dict(claim, claimed_percent=None, trend_percent=claim["claimed_percent"]))
    if claim.get("dimension") or claim.get("claimed_percent") is not None:
        return check_share(claim)
    place = normalise_place(claim.get("place"))
    metric = claim.get("metric")
    year, cmp_year = claim.get("year"), claim.get("compare_year")
    direction = claim.get("direction") or "none"
    claimed = claim.get("claimed_number")
    claim = {**claim, "place": place}
    assumed_note = [f"Place not named in the text; assumed {place} (your default place)."] if claim.get("place_assumed") else []

    if not place:
        return _result("not_covered", "No place recognised",
                       claim, caveats=["Data covers states, UTs and about 50 big cities (not streets or localities)."])
    if metric not in METRIC_LABEL:
        return _result("not_covered", "Could not tell what is being counted (accidents, deaths or injuries)", claim)

    by_source = lookup(place, metric)
    if not by_source:
        return _result("not_covered", f"No {METRIC_LABEL[metric]} figures for {place}", claim)

    label = METRIC_LABEL[metric]
    last = max(max(d) for d in by_source.values())

    if year is None:
        return _result(
            "not_covered", f"No year given. Latest {label} figure for {place} is {last}.", claim,
            caveats=[f"Our data ends at {last}; 'this year' or recent-month claims cannot be checked."])

    # --- trend claim -------------------------------------------------------
    if direction in ("increase", "decrease"):
        y0 = cmp_year or year - 1
        src, d = _pick_source(by_source, [y0, year])
        if not src:
            have = {s: sorted(v) for s, v in by_source.items()}
            return _result("not_covered", f"No single source has {label} for {place} in both {y0} and {year}.",
                           claim, caveats=[f"Years available: {have}"])
        a, b = d[y0], d[year]
        change = _pct(a, b)
        went = "increase" if b > a else "decrease" if b < a else "none"
        nums = [{"year": y0, "value": int(a)}, {"year": year, "value": int(b)}]
        text = (f"In {_where(place)}, {label} went from {int(a):,} in {y0} to {int(b):,} in {year} "
                f"({change:+.1f}%), according to {_src(src)}.")
        tp = claim.get("trend_percent")
        if claim.get("negated"):
            # "did not rise": true if it fell or stayed flat
            if went != direction or abs(change) < 1:
                v, h = "supported", f"Supported: {label} did not {'rise' if direction == 'increase' else 'fall'} ({change:+.1f}%)"
            else:
                v, h = "not_supported", f"Not supported: {label} actually went {'up' if b > a else 'down'} ({change:+.1f}%)"
            cav = _cross_source(by_source, src, [y0, year])
            return _result(v, h, claim, numbers=nums, source=src, quotable=text, caveats=cav)
        if tp is not None and went == direction:
            gap = abs(abs(change) - tp)
            if gap <= max(0.5, 0.15 * tp):
                v, h = "supported", f"Supported: {label} changed {change:+.1f}% (claim: {tp:g}%)"
            elif gap <= max(2, 0.4 * tp):
                v, h = "partly_supported", f"Right direction, but the change was {change:+.1f}% (claim: {tp:g}%)"
            else:
                v, h = "not_supported", f"Right direction, wrong size: {change:+.1f}% (claim: {tp:g}%)"
        elif went == direction and abs(change) >= 1:
            v, h = "supported", f"Supported: {label} did {direction} ({change:+.1f}%)"
        elif abs(change) < 1 and went == direction:
            v, h = "partly_supported", f"Only a tiny {direction} ({change:+.1f}%), essentially flat"
        elif abs(change) < 1:
            v, h = "not_supported", f"Not supported: essentially flat and slightly the other way ({change:+.1f}%)"
        else:
            v, h = "not_supported", f"Not supported: {label} actually went {'up' if b > a else 'down'} ({change:+.1f}%)"
        cav = _cross_source(by_source, src, [y0, year])
        return _result(v, h, claim, numbers=nums, source=src, quotable=text, caveats=cav)

    # --- single-year number ------------------------------------------------
    cands = sorted([(s_, dd) for s_, dd in by_source.items() if year in dd], key=lambda sd: _priority(sd[0]))
    if not cands:
        have = ", ".join(f"{s_.split(' (')[0]}: {min(v)}-{max(v)}" for s_, v in by_source.items())
        return _result("not_covered", f"No {label} figure for {place} in {year}.", claim,
                       caveats=[f"Years we have for {place}: {have}."])
    if claim.get("names_ncrb"):
        cands.sort(key=lambda sd: (not sd[0].startswith("NCRB"), _priority(sd[0])))
    if claim.get("about_cities"):
        cands.sort(key=lambda sd: "(city)" not in sd[0])  # Delhi city, not Delhi UT, when the text is about cities
    src, d = cands[0]  # the main source: latest MoRTH revision first, or NCRB if the text cites NCRB
    val = d[year]
    nums = [{"year": year, "value": int(val)}]
    text = f"{_where(place)} recorded {int(val):,} {label} in {year}, according to {_src(src)}."
    cav = assumed_note + _cross_source(by_source, src, [year])
    if claimed and claim.get("negated"):
        return _result("not_covered", "The claim is phrased as a negative; check it by hand.", claim, numbers=nums,
                       source=src, quotable=text, caveats=cav)
    if claimed:
        grade = _grade_count(claimed, val, claim.get("qualifier"))
        q = {"at_least": "over ", "at_most": "nearly "}.get(claim.get("qualifier"), "")
        others = [(s_, dd[year]) for s_, dd in cands[1:] if _grade_count(claimed, dd[year], claim.get("qualifier")) == "supported"]
        if grade == "supported":
            v, h = "supported", f"Supported: {int(val):,} matches the claimed {q}{int(claimed):,}"
        elif others:
            s2, v2 = others[0]
            v, h = "partly_supported", (f"Depends on the source: {s2.split(' (')[0]} says {int(v2):,}, "
                                        f"but the main figure ({src.split(' (')[0]}) is {int(val):,}")
        elif grade == "partly_supported":
            v, h = "partly_supported", f"Close, but the figure is {int(val):,} (claim: {q}{int(claimed):,})"
        else:
            v, h = "not_supported", f"Not supported: the figure is {int(val):,}, the claim says {q}{int(claimed):,}"
        if v != "supported":
            for y2, v2 in sorted(d.items()):
                if y2 != year and abs(v2 - claimed) <= 0.002 * v2:
                    cav = [f"{int(claimed):,} is the {y2} figure, not {year}."] + cav
                    break
        return _result(v, h, claim, numbers=nums, source=src, quotable=text, caveats=cav)
    return _result("info", f"{int(val):,} {label} in {place}, {year}", claim, numbers=nums, source=src,
                   quotable=text, caveats=cav)


def check_rate(claim: dict) -> dict:
    """'81 accidents per lakh population': compare with the official per-lakh columns, never with counts."""
    place = normalise_place(claim.get("place"))
    claim = {**claim, "place": place}
    if claim.get("rate_kind") != "per_lakh":
        return _result("not_covered", "Rates such as 'per 100 accidents' are not checked yet.", claim)
    metric = "killed_per_lakh" if claim.get("metric") == "killed" else "accidents_per_lakh"
    what = "road deaths" if metric == "killed_per_lakh" else "road accidents"
    by_source = lookup(place, metric) if place else {}
    year = claim.get("year")
    if not by_source:
        return _result("not_covered", f"No per-lakh {what} rate for {place or 'this place'}.", claim,
                       caveats=["Per-lakh rates exist for states, UTs and all-India, 2017-2020."])
    src, d = next(iter(by_source.items()))
    if year not in d:
        return _result("not_covered", f"No per-lakh rate for {place} in {year}.", claim,
                       caveats=[f"Rates available for {min(d)}-{max(d)}."])
    val, cr = d[year], claim["claimed_rate"]
    gap = abs(val - cr)
    v = "supported" if gap <= 0.5 else "partly_supported" if gap <= 0.1 * val else "not_supported"
    head = {"supported": "Supported", "partly_supported": "Close", "not_supported": "Not supported"}[v]
    text = f"{_where(place)} had {val:g} {what} per lakh population in {year}, according to MoRTH."
    return _result(v, f"{head}: {val:g} {what} per lakh people (claim: {cr:g})", claim,
                   numbers=[{"year": f"{year} (per lakh)", "value": val}], source=src, quotable=text)


def _cross_source(by_source, chosen, years):
    notes = []
    for s, d in by_source.items():
        if s == chosen or not all(y in d for y in years):
            continue
        if all(abs(d[y] - by_source[chosen][y]) < 1 for y in years):
            continue  # same figure: nothing to warn about
        notes.append(f"{s} reports " + ", ".join(f"{y}: {int(d[y]):,}" for y in years)
                     + ". Official sources count slightly differently or were revised later.")
    return notes
