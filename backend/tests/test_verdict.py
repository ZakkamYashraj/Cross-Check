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
    claims, _ = parse_claims(EXPERT, "Chennai")
    assert all("Sumana" not in c["clause"] for c in claims)


def test_city_count_claim_without_city_data_is_not_covered():
    from app.parser import parse_claims
    claims, _ = parse_claims(EXPERT, "Chennai")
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
    claims, _ = parse_claims(CHENNAI_CAUSES, "Chennai")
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
    claims, _ = parse_claims(CHENNAI_CAUSES, None)
    assert all(check(c)["verdict"] == "not_covered" for c in claims)
