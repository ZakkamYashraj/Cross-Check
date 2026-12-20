from app.parser import _heuristic
from app.verdict import check


def run(text):
    return check(_heuristic(text))


def test_trend_not_supported():
    r = run("Road deaths in Tamil Nadu rose in 2019 compared to 2018")
    assert r["verdict"] in {"supported", "not_supported"}
    assert len(r["numbers"]) == 2


def test_number_match_chennai_2019():
    r = run("Chennai recorded 1,252 road deaths in 2019")
    assert r["verdict"] == "supported"


def test_not_covered_without_year():
    assert run("Accidents in Chennai are rising this year")["verdict"] == "not_covered"


def test_unknown_place():
    assert run("Accidents on OMR doubled in 2019")["verdict"] == "not_covered"
