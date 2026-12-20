"""Deterministic fact-check. All numbers come from the tables, never from an LLM."""
from .data import latest_year, lookup, normalise_place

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


def check(claim: dict) -> dict:
    place = normalise_place(claim.get("place"))
    metric = claim.get("metric")
    year, cmp_year = claim.get("year"), claim.get("compare_year")
    direction = claim.get("direction") or "none"
    claimed = claim.get("claimed_number")
    claim = {**claim, "place": place}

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
        if went == direction and abs(change) >= 1:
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
