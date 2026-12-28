import json
from pathlib import Path

import duckdb
import pytest

from profiler.match import match, name_score, value_score, words
from profiler.profile import profile
from profiler.score import mark, score

ROOT = Path(__file__).parent.parent


def column(p, name):
    return next(c for c in p["columns"] if c["name"] == name)


def rules(p, name=None):
    return {f["rule"] for f in p["findings"] if f["column"] == name}


@pytest.fixture(scope="module", params=["parquet", "csv"])
def rides(request, tmp_path_factory):
    """1,000 made-up rides with known problems planted in them."""
    path = tmp_path_factory.mktemp("rides") / f"rides.{request.param}"
    duckdb.execute(f"""
        COPY (
          SELECT
            'rider ' || i || ' Lopez'                                             AS rider_name,
            CASE WHEN i % 4 = 0 THEN 2 ELSE 1 END                                 AS pay_type,
            CASE WHEN i % 4 = 0 THEN 0.0 ELSE 1.5 + i % 7 END                     AS tip,
            CASE WHEN i = 5 THEN 900000.0 ELSE 1.0 + i % 10 END                   AS miles,
            CASE WHEN i % 10 = 0 THEN NULL ELSE 1 + i % 3 END                     AS riders,
            CASE WHEN i % 2 = 0 THEN ' ' ELSE 'N' END                             AS flag,
            CASE WHEN i = 7 THEN TIMESTAMP '2008-12-31 23:00:00'
                 ELSE TIMESTAMP '2021-01-01' + INTERVAL (i) MINUTE END            AS started,
            CASE WHEN i = 9 THEN TIMESTAMP '2021-01-01'
                 ELSE TIMESTAMP '2021-01-01' + INTERVAL (i + 12) MINUTE END       AS ended
          FROM (SELECT unnest(range(1, 1000)) AS i UNION ALL SELECT 1)
        ) TO '{path}' {"(HEADER, QUOTE '\"', FORCE_QUOTE (flag))" if request.param == "csv" else ""}
    """)
    return profile(path)


def test_counts(rides):
    assert rides["rows"] == 1000
    assert column(rides, "riders")["missing"] == 99
    assert column(rides, "tip")["zeros"] == 249
    assert column(rides, "miles")["max"] == 900000
    assert column(rides, "pay_type")["values"] == [{"value": 1, "rows": 751}, {"value": 2, "rows": 249}]


def test_finds_planted_problems(rides):
    assert rides["duplicate_rows"] == 1
    assert "duplicates" in rules(rides)
    assert "missing" in rules(rides, "riders")
    assert "extreme" in rules(rides, "miles")
    assert "hidden blanks" in rules(rides, "flag")
    assert "stray dates" in rules(rides, "started")
    assert {"first": "started", "second": "ended", "rows_out_of_order": 1} in rides["order"]


def test_finds_the_tip_pattern(rides):
    tip = [c for c in rides["conditions"] if c["column"] == "tip"]
    assert [(c["when"], c["is"], c["empty_share"], c["empty_share_elsewhere"]) for c in tip] == [("pay_type", 2, 1.0, 0.0)]


def test_quiet_columns_stay_quiet(rides):
    assert rules(rides, "pay_type") == set()
    assert rules(rides, "rider_name") == set()


def test_profile_never_holds_names(rides):
    assert "Lopez" not in json.dumps(rides)
    assert "values" not in column(rides, "rider_name")


def test_splits_names_into_words():
    assert words("tpep_pickup_datetime") == ["tpep", "pickup", "datetime"]
    assert words("PULocationID") == ["pu", "location", "id"]
    assert words("tips") == ["tips"]
    assert words("tips", improved=True) == ["tip"]


def test_name_score_runs_from_0_to_1():
    assert name_score("airport_fee", "airport_fee") == 1
    assert name_score("abc", "xyz") == 0


def test_different_kinds_never_match():
    time = {"name": "a", "kind": "time", "missing": 0, "distinct": 5}
    text = {"name": "a", "kind": "text", "missing": 0, "distinct": 5}
    assert value_score(time, text, 10, 10) == 0


def test_each_field_is_used_once(rides):
    partners = [m["partner"] for m in match(rides, rides, use_profile=True) if m["partner"]]
    assert len(partners) == len(set(partners)) == len(rides["columns"])


def test_marks():
    has, none = {"partner": "x"}, {"partner": None}
    assert mark({"partner": "x"}, has) == "right"
    assert mark({"partner": "y"}, has) == "wrong match"
    assert mark({"partner": None}, has) == "missed"
    assert mark({"partner": None}, none) == "right"
    assert mark({"partner": "y"}, none) == "false match"


def saved(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_published_results_can_be_reproduced():
    """The numbers on the site come from this code, not from typing them in."""
    left, right = saved("results/nyc/yellow_taxi.json"), saved("results/nyc/uber_lyft_via.json")
    key, matches, scores = saved("answer_key/nyc_trips.json"), saved("results/nyc/matches.json"), saved("results/nyc/scores.json")
    for way in ("names", "profile"):
        again = match(left, right, use_profile=way == "profile")
        assert again == matches[way]
        assert score(again, key) == scores[way]


def test_answer_key_names_real_fields():
    left, right = saved("results/nyc/yellow_taxi.json"), saved("results/nyc/uber_lyft_via.json")
    key = saved("answer_key/nyc_trips.json")["fields"]
    assert list(key) == [c["name"] for c in left["columns"]]
    partners = [t["partner"] for t in key.values() if t["partner"]]
    assert set(partners) <= {c["name"] for c in right["columns"]}
    assert len(partners) == len(set(partners))

