from app.parser import _heuristic, _heuristic_one
from app.verdict import check


def run(text):
    return check(_heuristic_one(text))


def test_trend_has_two_numbers():
    r = run("Road deaths in Tamil Nadu rose in 2019 compared to 2018")
    assert r["verdict"] in {"supported", "not_supported"}
    assert len(r["numbers"]) == 2


def test_number_match_chennai_2019():
    assert run("Chennai recorded 1,252 road deaths in 2019")["verdict"] == "supported"


def test_not_covered_without_year():
    assert run("Accidents in Chennai are rising this year")["verdict"] == "not_covered"


def test_unknown_place():
    assert run("Accidents on OMR doubled in 2019")["verdict"] == "not_covered"


ARTICLE = (
    "According to the National Crime Record Bureau's 'Accidental Deaths and Suicides in India 2019' report, "
    "a total of 69,064 traffic accidents were registered in 53 cities during 2019. Chennai accounted for 10.2 per "
    "cent (6,871 out of 67,228 cases) of total road accidents reported in the cities followed by Delhi with 5,349 "
    "cases and Bengaluru with 4,684 cases."
)


def test_paragraph_is_split_and_title_ignored():
    claims = _heuristic(ARTICLE)
    results = {c["place"]: check(c) for c in claims}
    assert results["All 53 cities"]["verdict"] == "partly_supported"  # 69,064 vs 67,228
    assert results["Chennai"]["verdict"] == "supported"
    assert results["Delhi"]["verdict"] == "supported"
    assert results["Bengaluru"]["verdict"] == "supported"
    assert all(c["metric"] == "accidents" for c in claims)


def test_percentage_of_cities_is_checked():
    claims = _heuristic(ARTICLE)
    chennai = [c for c in claims if c["place"] == "Chennai"][0]
    r = check(chennai)
    assert r["verdict"] == "supported"  # 6,871 / 67,228 = 10.2%
    assert "10.2%" in r["headline"]


def test_breakdown_share_and_superlative():
    r = check(_heuristic_one("Over-speeding caused 71 per cent of road accidents in India in 2019"))
    assert r["verdict"] in {"supported", "partly_supported", "not_supported"}
    assert r["numbers"][0]["year"].startswith("Over-speeding")
    r2 = check(_heuristic_one("Over-speeding is the leading cause of accidents in India in 2019"))
    assert r2["verdict"] == "supported"
    r3 = check(_heuristic_one("Most road accident deaths in Tamil Nadu in 2019 were drunk driving"))
    assert r3["verdict"] == "not_supported"


EXPERT = (
    "As many as 514 persons riding two-wheeler were killed in road accidents in the city while 222 and 101 "
    "persons were killed in the accidents involving truck and bus respectively. Road safety expert N Sumana said "
    "accidents could be brought down by the strict enforcement of the traffic rules"
)


def test_opinion_sentence_is_not_a_claim():
    from app.parser import parse_claims
    claims, _, _ = parse_claims(EXPERT, "Chennai")
    assert all("Sumana" not in c["clause"] for c in claims)


def test_city_count_claim_without_city_data_is_not_covered():
    from app.parser import parse_claims
    claims, _, _ = parse_claims(EXPERT, "Chennai")
    r = check(claims[0])
    assert r["verdict"] == "not_covered"      # no road-user table for cities
    assert "Chennai" in r["headline"]


def test_no_place_never_falls_back_to_india():
    r = check(_heuristic_one("Two-wheeler riders made up 37 per cent of deaths in 2019"))
    assert r["verdict"] == "not_covered"


CHENNAI_CAUSES = (
    "The city also topped road accidents caused due to speeding with 3,043 accidents and 668 fatalities. "
    "The weather condition, including poor visibility, accounts for the second-highest cause of accidents in the city "
    "with 1,315 cases and 104 deaths while the physical fatigue of drivers led to 937 accidents and 216 fatalities."
)


def test_missing_city_breakdown_gives_state_context_and_splits_while():
    from app.parser import parse_claims
    claims, _, _ = parse_claims(CHENNAI_CAUSES, "Chennai")
    assert len(claims) == 3
    results = [check(c) for c in claims]
    assert all(r["verdict"] == "not_covered" for r in results)
    assert any("Tamil Nadu" in line for line in results[0]["caveats"])      # state context for speeding
    assert any("All India" in line for line in results[2]["caveats"])        # national context for fatigue


def test_metric_follows_the_number():
    assert _heuristic_one("Road accidents in India killed 1,51,113 people in 2019")["metric"] == "killed"
    assert _heuristic_one("Speeding caused 3,043 accidents and 668 fatalities")["metric"] == "accidents"
    assert run("Road accidents in India killed 1,51,113 people in 2019")["verdict"] == "supported"


def test_percent_change_is_a_trend_claim():
    r = run("Road accidents in Tamil Nadu rose by 15 per cent in 2022 compared to 2021")
    assert len(r["numbers"]) == 2          # 55,682 -> 64,105 is +15.1%
    assert r["verdict"] == "supported"
    assert run("Road accidents in Tamil Nadu rose by 40 per cent in 2022 compared to 2021")["verdict"] == "not_supported"


def test_the_city_without_beat_is_never_all_india():
    from app.parser import parse_claims
    claims, _, _ = parse_claims(CHENNAI_CAUSES, None)
    assert all(check(c)["verdict"] == "not_covered" for c in claims)


def test_speak_falls_back_without_key(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    r = run("Chennai recorded 1,252 road deaths in 2019")
    res = TestClient(app).post("/speak", json={"result": r})
    assert res.status_code == 204
    assert res.headers["X-Voice"] == "browser"
    assert "Supported" in res.headers["X-Script"]


def test_speak_uses_elevenlabs_when_available(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as m
    monkeypatch.setattr(m, "synthesize", lambda text: b"ID3fake-mp3")
    res = TestClient(m.app).post("/speak", json={"result": run("Chennai recorded 1,252 road deaths in 2019")})
    assert res.status_code == 200 and res.headers["content-type"] == "audio/mpeg"


# ---- Snowball twist: slow internet only (2G) ----------------------------------------------

def test_low_bandwidth_mode_never_calls_the_internet(monkeypatch):
    import app.parser as P
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(P, "_llm", lambda text: (_ for _ in ()).throw(AssertionError("network used")))
    claims, used, net = P.parse_claims("Chennai recorded 1,252 road deaths in 2019", None, "low_bandwidth")
    assert used == "rules" and net["bytes_sent"] == 0
    assert check(claims[0])["verdict"] == "supported"


def test_slow_llm_falls_back_and_backs_off(monkeypatch):
    import app.parser as P
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(P, "CACHE_FILE", P.Path("/tmp/cc-test-cache.json"))
    P.CACHE_FILE.unlink(missing_ok=True)
    P._state["llm_down_until"] = 0
    calls = []

    class Boom:
        def __init__(self, **kw): calls.append(kw)
        @property
        def messages(self): raise TimeoutError("2G")

    import anthropic
    monkeypatch.setattr(anthropic, "Anthropic", Boom)
    claims, used, _ = P.parse_claims("Chennai recorded 1,252 road deaths in 2019")
    assert used == "rules" and check(claims[0])["verdict"] == "supported"
    assert calls[0]["timeout"] <= 5 and calls[0]["max_retries"] == 0
    P.parse_claims("Tamil Nadu had 57,228 road accidents in 2019")
    assert len(calls) == 1  # backed off: second claim did not wait on the network again
    P._state["llm_down_until"] = 0


def test_llm_result_is_cached(monkeypatch):
    import app.parser as P
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(P, "CACHE_FILE", P.Path("/tmp/cc-test-cache2.json"))
    P.CACHE_FILE.unlink(missing_ok=True)
    P._state["llm_down_until"] = 0
    n = {"calls": 0}
    fake = [{"clause": "x", "place": "Chennai", "metric": "killed", "year": 2019, "compare_year": None,
             "direction": "none", "claimed_number": 1252, "parent_hint": None}]

    def fake_llm(text):
        n["calls"] += 1
        return fake, {"bytes_sent": 900, "bytes_received": 300, "ms": 800}

    monkeypatch.setattr(P, "_llm", fake_llm)
    assert P.parse_claims("same text")[1] == "llm"
    claims, used, net = P.parse_claims("same text")
    assert used == "cache" and net["bytes_sent"] == 0 and n["calls"] == 1


def test_llm_request_only_lists_places_in_the_text():
    from app.parser import _places_in
    assert _places_in("Chennai and Delhi had crashes") == ["Chennai", "Delhi"]


def test_speak_in_low_bandwidth_mode_uses_offline_voice(monkeypatch):
    from fastapi.testclient import TestClient
    import app.main as m
    monkeypatch.setattr(m, "synthesize", lambda text: b"should-not-be-used")
    res = TestClient(m.app).post("/speak", json={"result": run("Chennai recorded 1,252 road deaths in 2019"),
                                                 "mode": "low_bandwidth"})
    assert res.status_code == 204


# ---- Findings from the journalist red-team (senior / mid-level / beginner) ----------------

def P(text, beat=None):
    from app.parser import parse_claims
    return [check(c) for c in parse_claims(text, beat, "low_bandwidth")[0]]


def test_negation_flips_trend_claims():
    assert P("Contrary to reports, road deaths in Tamil Nadu did not fall in 2019.")[0]["verdict"] == "not_supported"
    assert P("Road deaths in Tamil Nadu did not rise between 2018 and 2019.")[0]["verdict"] == "supported"


def test_lakh_and_crore():
    r = P("India recorded 1.51 lakh road deaths in 2019.")[0]
    assert r["verdict"] == "supported", r["headline"]


def test_publication_name_is_not_a_place():
    r = P("Speaking to The Times of India, officials said 1,252 people died in road accidents in Chennai in 2019.")[0]
    assert r["claim"]["place"] == "Chennai" and r["verdict"] == "supported"


def test_place_nearest_the_number():
    r = P("Unlike Coimbatore, Chennai recorded 1,252 road deaths in 2019.")[0]
    assert r["claim"]["place"] == "Chennai" and r["verdict"] == "supported"


def test_tamil_spellings():
    assert P("Kovai recorded 132 road deaths in 2019.", "Chennai")[0]["claim"]["place"] == "Coimbatore"


def test_street_is_not_checked_against_the_city():
    r = P("Anna Salai saw 50 accidents in 2019", "Chennai")[0]
    assert r["verdict"] == "not_covered" and "Anna Salai" in r["headline"]


def test_year_range_phone_and_rupees_ignored():
    r = P("In 2019-20, the city saw 1,252 road deaths.", "Chennai")
    assert r[0]["verdict"] == "supported"
    noise = P("Families got Rs 5,00,000 compensation; call 9840012345 for help.", "Chennai")
    assert noise == []


def test_no_cherry_picking_sources():
    r = P("India recorded 4,65,000 road accidents in 2019.")[0]
    assert r["verdict"] != "supported"
    r = P("Tamil Nadu recorded 57,228 road accidents in 2019.")[0]   # the figure MoRTH first published
    assert r["verdict"] == "supported" and any("revised" in c for c in r["caveats"])
    r = P("Tamil Nadu recorded 62,685 road accidents in 2019.")[0]   # the 2023-report revision
    assert r["verdict"] == "partly_supported" and "revised figure" in r["headline"]
    assert P("India recorded 4,49,002 road accidents in 2019.")[0]["verdict"] == "supported"


def test_wrong_year_figure_is_flagged():
    r = P("India recorded 1,51,417 road deaths in 2019.")[0]
    assert r["verdict"] != "supported"
    assert any("2018 figure" in c for c in r["caveats"])


def test_ncrb_breakdown_used_when_cited():
    r = P("Over-speeding caused 59.6% of road accidents in India in 2019, NCRB data show.")[0]
    assert r["verdict"] == "supported", r["headline"]


def test_rates_are_not_compared_with_counts():
    r = P("Tamil Nadu recorded 81 accidents per lakh population in 2019.")[0]
    assert r["verdict"] == "supported", r["headline"]
    r = P("The fatality rate in Tamil Nadu was 18 deaths per 100 accidents in 2019.")[0]
    assert r["verdict"] == "not_covered"


def test_country_is_national_not_the_beat():
    r = P("1,51,113 people died on the country's roads in 2019.", "Chennai")[0]
    assert r["claim"]["place"] == "All India" and r["verdict"] == "supported"


def test_compared_with_figures_are_checked_too():
    rs = P("Chennai recorded 1,252 road deaths in 2019, compared with 768 in Bengaluru.")
    assert [r["verdict"] for r in rs] == ["supported", "supported"]


def test_flat_but_opposite_trend_is_not_supported():
    assert P("Road deaths in Chennai rose in 2019 compared to 2018")[0]["verdict"] == "not_supported"


def test_qualifiers():
    assert P("Over 1.5 lakh people died in road accidents in India in 2019.")[0]["verdict"] == "supported"
    assert P("Nearly 2 lakh people died in road accidents in India in 2019.")[0]["verdict"] == "partly_supported"


def test_last_year_is_explained():
    r = P("The city saw 1,300 deaths last year", "Chennai")[0]
    assert r["verdict"] == "not_covered" and "recent" in r["headline"]


def test_long_paste_is_capped_and_deduplicated():
    rs = P(" ".join(["Chennai recorded 1,252 road deaths in 2019."] * 300))
    assert len(rs) == 1


def test_websites_cannot_call_the_backend_but_the_extension_can():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    body = {"text": "Chennai recorded 1,252 road deaths in 2019"}
    assert c.post("/check", json=body, headers={"Origin": "https://evil.example"}).status_code == 403
    ok = c.post("/check", json=body, headers={"Origin": "chrome-extension://" + "a" * 32})
    assert ok.status_code == 200
    assert c.post("/check", json={"text": "x" * 25_000}).status_code == 413


def test_speak_survives_bad_input():
    from fastapi.testclient import TestClient
    from app.main import app
    res = TestClient(app).post("/speak", json={"result": {"headline": 123, "quotable": "line\nbreak தமிழ்", "caveats": [1]},
                                               "mode": "low_bandwidth"})
    assert res.status_code == 204 and "\n" not in res.headers["X-Script"]



# ---- Findings from the second red-team round ---------------------------------------------

def test_compared_to_year_is_used():
    r = P("Tamil Nadu accidents increased by 35% in 2023 compared to 2020")[0]
    assert [n["year"] for n in r["numbers"]] == [2020, 2023] and r["verdict"] == "supported", r["headline"]
    assert [n["year"] for n in P("Chennai road deaths fell in 2019 compared to 2017")[0]["numbers"]] == [2017, 2019]


def test_over_means_over():
    assert P("Chennai had over 7000 accidents in 2019")[0]["verdict"] == "not_supported"
    assert P("Chennai had over 6,000 accidents in 2019")[0]["verdict"] == "supported"


def test_each_figure_gets_its_own_year():
    rs = P("Tamil Nadu recorded 10,525 deaths in 2019, down from 12,216 in 2018.")
    assert [r["verdict"] for r in rs] == ["supported", "supported"], [r["headline"] for r in rs]


def test_ranges():
    assert P("Tamil Nadu saw between 55,000 and 60,000 road accidents in 2019")[0]["verdict"] == "supported"
    assert P("India saw between 4,60,000 and 4,70,000 road accidents in 2019")[0]["verdict"] == "not_supported"


def test_neighbourhoods_and_roads_not_checked_against_city():
    for t in ["In Velachery, 45 people died in road accidents in 2019.",
              "On OMR, 120 people were killed in 2019.",
              "Tambaram police said 30 people died in 2019."]:
        assert P(t, "Chennai")[0]["verdict"] == "not_covered", t
    assert P("Chennai Police said 1,252 people died in road accidents in 2019.")[0]["verdict"] == "supported"


def test_words_ending_in_rs_are_not_rupees():
    assert P("Police told reporters 1,252 people died in Chennai in 2019.")[0]["verdict"] == "supported"


def test_landline_and_order_numbers_ignored():
    assert P("Helpline: 044-23452345. G.O. No. 1234 was issued.", "Chennai") == []


def test_huge_numbers_are_fast_and_safe():
    import time
    t0 = time.time()
    P("Chennai recorded " + "9" * 5000 + " road deaths in 2019.")
    P("1.5e400 lakh people died in India in 2019")
    assert time.time() - t0 < 2


def test_rankings():
    assert P("Chennai recorded the most road accidents among Indian cities in 2019")[0]["verdict"] == "supported"
    r = P("Coimbatore recorded the highest number of road accidents among cities in 2019")[0]
    assert r["verdict"] == "not_supported" and "Chennai" in r["headline"]


def test_indian_number_format_and_citation():
    r = P("India recorded 1.51 lakh road deaths in 2019.")[0]
    assert "1,51,113" in r["quotable"] and r["citation"] == "MoRTH, Road Accidents in India 2019"


def test_speak_missing_fields_do_not_crash():
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    assert c.post("/speak", json={"result": {}, "mode": "low_bandwidth"}).status_code == 204
    assert c.post("/speak", json={"result": {"headline": "x", "caveats": 5}, "mode": "low_bandwidth"}).status_code == 204


# ---- Findings from the judge agent ---------------------------------------------------------

def test_ranking_among_53_cities_does_not_crash():
    r = P("Chennai had the highest number of road accidents among 53 cities in 2019")[0]
    assert r["verdict"] == "supported" and r["claim"]["place"] == "Chennai", r["headline"]


def test_majority_means_more_than_half():
    r = P("The majority of road deaths in Tamil Nadu in 2019 were two-wheeler riders")[0]
    assert r["verdict"] == "partly_supported", r["headline"]


def test_gemini_path_parses_claims(monkeypatch):
    import httpx, json as _json
    import app.parser as Pm
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(Pm, "CACHE_FILE", Pm.Path("/tmp/cc-gem-cache.json"))
    Pm.CACHE_FILE.unlink(missing_ok=True)
    Pm._state["llm_down_until"] = 0
    Pm._gemini["model"] = None
    calls = []
    answer = [{"clause": "Chennai recorded 1,252 road deaths in 2019", "place": "Chennai", "metric": "killed",
               "year": 2019, "compare_year": None, "direction": "none", "claimed_number": 1252}]

    def fake_post(url, **kw):
        calls.append(url)
        if "gemini-flash-lite-latest" in url:
            return httpx.Response(404, request=httpx.Request("POST", url))
        body = {"candidates": [{"content": {"parts": [{"text": _json.dumps(answer)}]}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    claims, used, net = Pm.parse_claims("Chennai recorded 1,252 road deaths in 2019")
    assert used == "llm" and net["provider"] == "gemini" and check(claims[0])["verdict"] == "supported"
    assert len(calls) == 2 and Pm._gemini["model"] == "gemini-2.5-flash-lite"   # fell back past the 404, then remembered
    Pm._state["llm_down_until"] = 0


def test_year_at_end_of_sentence_applies_to_earlier_parts():
    t = ("However, the large number of fatal road accidents were reported in Delhi (1,400 deaths) followed by "
         "Chennai (1,252 deaths), accounting for 9.5 per cent and 8.5 per cent of total deaths due to road "
         "accidents in the cities respectively during 2019.")
    rs = P(t, "Chennai")
    assert rs and all(r["claim"]["year"] == 2019 for r in rs), [r["headline"] for r in rs]
    assert all(r["verdict"] in ("supported", "partly_supported") for r in rs), [r["headline"] for r in rs]


def test_llm_has_a_hard_wall_clock_limit(monkeypatch):
    import time as _t
    import app.parser as Pm
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(Pm, "LLM_TIMEOUT", 0.5)
    monkeypatch.setattr(Pm, "CACHE_FILE", Pm.Path("/tmp/cc-slow-cache.json"))
    Pm.CACHE_FILE.unlink(missing_ok=True)
    Pm._state["llm_down_until"] = 0
    monkeypatch.setattr(Pm, "_ask_gemini", lambda *a: _t.sleep(3) or "[]")
    t0 = _t.time()
    claims, used, net = Pm.parse_claims("Chennai recorded 1,252 road deaths in 2019")
    assert _t.time() - t0 < 1.5 and used == "rules" and "timed out" in net["error"]
    _, _, net2 = Pm.parse_claims("Tamil Nadu had 57,228 accidents in 2019")
    assert "paused" in net2["error"]
    Pm._state["llm_down_until"] = 0


def test_duplicate_alternative_figures_said_once():
    r = P("Delhi recorded 5,349 road accidents in 2019, according to NCRB data on cities.")[0]
    vals = [c for c in r["caveats"] if "5,610" in c]
    assert len(vals) <= 1, r["caveats"]


def test_trend_uses_first_published_figures_and_flags_causes():
    r = P("Road accidents in Tamil Nadu fell by 10% in 2020")[0]
    assert [n["value"] for n in r["numbers"]] == [57228, 45484], r["numbers"]
    assert not any("two agencies" in c for c in r["caveats"])
    r = P("Road deaths in Tamil Nadu dropped in 2020 due to lockdown")[0]
    assert any("not the reason" in c for c in r["caveats"])


def test_nearly_is_tight():
    assert P("Nearly 12,000 people were killed in road accidents in Tamil Nadu in 2019")[0]["verdict"] != "supported"


def test_locality_trend_is_not_covered_not_silent():
    r = P("Accidents on Anna Salai rose sharply last year", "Chennai")
    assert r and r[0]["verdict"] == "not_covered"
