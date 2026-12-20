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
        quote = f"In {place}, {cat.lower()} accounted for {share:.1f}% of road {what} in {year} ({int(val):,} of {int(total):,}; {src})."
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
    quote = f"{place} had {int(a):,} of {int(b):,} {label} in {parent} in {y}, a {share:.1f}% share ({src})."
    return _grade(pct, share, claim, f"{place}'s share of {label}", nums, src, quote, [])


def check(claim: dict) -> dict:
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
        text = f"{place}: {label} went from {int(a):,} in {y0} to {int(b):,} in {year} ({change:+.1f}%), per {src}."
        tp = claim.get("trend_percent")
        if tp is not None and went == direction:
            gap = abs(abs(change) - tp)
            if gap <= 1:
                v, h = "supported", f"Supported: {label} changed {change:+.1f}% (claim: {tp:g}%)"
            elif gap <= 3:
                v, h = "partly_supported", f"Right direction, but the change was {change:+.1f}% (claim: {tp:g}%)"
            else:
                v, h = "not_supported", f"Right direction, wrong size: {change:+.1f}% (claim: {tp:g}%)"
        elif went == direction and abs(change) >= 1:
            v, h = "supported", f"Supported: {label} did {direction} ({change:+.1f}%)"
        elif abs(change) < 1:
            v, h = "partly_supported", f"Roughly flat ({change:+.1f}%), not a clear {direction}"
        else:
            v, h = "not_supported", f"Not supported: {label} actually went {'up' if b > a else 'down'} ({change:+.1f}%)"
        cav = _cross_source(by_source, src, [y0, year])
        return _result(v, h, claim, numbers=nums, source=src, quotable=text, caveats=cav)

    # --- single-year number ------------------------------------------------
    src, d = _pick_source(by_source, [year])
    if not src:
        have = {s: sorted(v) for s, v in by_source.items()}
        return _result("not_covered", f"No {label} figure for {place} in {year}.", claim,
                       caveats=[f"Years available: {have}"])
    if claimed:
        # Several official sources can cover the same year: judge the claim against the closest one.
        cands = [(s, dd) for s, dd in by_source.items() if year in dd]
        src, d = min(cands, key=lambda sd: abs(sd[1][year] - claimed))
    val = d[year]
    nums = [{"year": year, "value": int(val)}]
    text = f"{place} recorded {int(val):,} {label} in {year} (source: {src})."
    cav = _cross_source(by_source, src, [year])
    if claimed:
        gap = abs(claimed - val) / val * 100 if val else 100
        if gap <= 2:
            v, h = "supported", f"Supported: {int(val):,} matches the claimed {int(claimed):,}"
        elif gap <= 10:
            v, h = "partly_supported", f"Close, but data says {int(val):,} (claim: {int(claimed):,}, {gap:.0f}% off)"
        else:
            v, h = "not_supported", f"Not supported: data says {int(val):,}, claim says {int(claimed):,}"
        return _result(v, h, claim, numbers=nums, source=src, quotable=text, caveats=cav)
    return _result("info", f"{int(val):,} {label} in {place}, {year}", claim, numbers=nums, source=src,
                   quotable=text, caveats=cav)


def _cross_source(by_source, chosen, years):
    notes = []
    for s, d in by_source.items():
        if s == chosen or not all(y in d for y in years):
            continue
        notes.append(f"{s} reports " + ", ".join(f"{y}: {int(d[y]):,}" for y in years)
                     + ". Official sources count slightly differently or were revised later.")
    return notes
