import json
import runpy
from pathlib import Path

import duckdb
import pytest

from profiler.__main__ import show_matches, show_profile
from profiler.ai import check, question, question_for_many, read_answer
from profiler.match import match, name_score, value_score, words
from profiler.profile import profile
from profiler.safe import rounded, safe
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
    key, matches, scores = saved("answer_key/nyc_trips.json"), saved("results/nyc/first_rules_matches.json"), saved("results/nyc/first_rules_scores.json")
    for way in ("names", "profile"):
        again = match(left, right, use_profile=way == "profile")
        assert again == matches[way]
        assert score(again, key) == scores[way]


def test_exam_marks_can_be_reproduced():
    exam = runpy.run_path(str(ROOT / "scripts/exam.py"))
    assert exam["mark"]() == saved("results/scores.json")
    assert exam["everything"]() == saved("results/matches.json")


def test_questions_are_the_ones_this_code_writes():
    """What AI was asked is on file, and it still matches the code that hides real values."""
    exam = runpy.run_path(str(ROOT / "scripts/exam.py"))
    taxi, app, city, companies = exam["tables"]()
    for name, use_profile in (("names", False), ("profile", True)):
        asked = (ROOT / f"results/nyc/questions/{name}.txt").read_text(encoding="utf-8")
        # The first table has 5 airport fees, all zero. AI was still shown their range back then. Now it needs 100 values.
        asked = asked.replace('"middle_90_percent": [0, 0], "typical": 0, "zero": "under 0.1%"', '"zero": "under 0.1%"', 1)
        assert asked == question(taxi, app, use_profile)
        assert (ROOT / f"results/made_up/questions/{name}.txt").read_text(encoding="utf-8") == question_for_many(city, list(companies.values()), use_profile)


def test_answer_key_names_real_fields():
    left, right = saved("results/nyc/yellow_taxi.json"), saved("results/nyc/uber_lyft_via.json")
    key = saved("answer_key/nyc_trips.json")["fields"]
    assert list(key) == [c["name"] for c in left["columns"]]
    partners = [t["partner"] for t in key.values() if t["partner"]]
    assert set(partners) <= {c["name"] for c in right["columns"]}
    assert len(partners) == len(set(partners))



# What AI is allowed to see


def test_ai_never_sees_the_extremes_or_exact_dates(rides):
    shown = json.dumps(safe(rides))
    assert "900000" not in shown and "900,000" not in shown  # The largest value
    assert "2008" not in shown  # The one stray date
    assert "2021-01-01" not in shown  # Months only
    assert "Lopez" not in shown


def test_rare_categories_are_hidden():
    column = {"name": "city", "kind": "text", "missing": 0, "distinct": 2, "blank": 0, "shortest": 1, "longest": 9,
              "values": [{"value": "Common", "rows": 995}, {"value": "OnlyMe", "rows": 5}], "shapes": []}
    shown = safe({"table": "t", "rows": 1000, "columns": [column], "conditions": [], "order": []})
    assert shown["fields"][0]["common_values"] == {"Common": "99.5%"}
    assert shown["fields"][0]["rare_values_hidden"] == 1
    assert "OnlyMe" not in json.dumps(shown)


def test_a_small_table_gives_nobody_away(tmp_path):
    """In a table of six people, one person is already 17% of the rows."""
    path = tmp_path / "staff.csv"
    path.write_text("name,salary,city,joined,bonus\nAna Lopez,51000,Reno,2019-03-04,100\nBo Chen,62000,Reno,2020-07-01,200\nCy Park,58000,Elko,2021-01-15,300\n"
                    "Di Rao,240000,Reno,2015-05-05,0\nEd Oh,49000,Elko,2022-02-02,400\nFi Ng,52000,Reno,2018-08-08,500\n")
    p = profile(path)
    shown = question(p, p, True)
    for secret in ("Lopez", "Rao", "Reno", "240000", "240,000", "49000", "2015", "2022"):
        assert secret not in shown
    assert '"different_values": "about 6"' in shown


def test_reads_dates_before_1970(tmp_path):
    path = tmp_path / "born.csv"
    path.write_text("born\n" + "\n".join(f"19{50 + i % 10}-06-15" for i in range(200)) + "\n")
    assert safe(profile(path))["fields"][0]["middle_90_percent"] == ["1950-06", "1959-06"]


def test_a_group_is_named_from_ten_rows(tmp_path):
    path = tmp_path / "shops.csv"
    path.write_text("shop,size\n" + "Main Street,1\n" * 90 + "Harbor,2\n" * 10 + "Tiny,3\n" * 9)
    shop, size = safe(profile(path))["fields"]
    assert list(shop["common_values"]) == ["Main Street", "Harbor"]
    assert shop["rare_values_hidden"] == 1
    assert size["middle_90_percent"] == [1, 3]


def test_numbers_are_rounded_to_two_digits():
    assert [rounded(x) for x in (0, 13.77, 0.4671, 1369769, -8.449)] == [0, 14, 0.47, 1400000, -8.4]


def test_names_only_question_holds_nothing_else(rides):
    names, full = question(rides, rides, False), question(rides, rides, True)
    assert "middle_90_percent" not in names and "%" not in names.split("FIRST TABLE")[1]
    assert "middle_90_percent" in full


# Checking what AI says


def reply(p, **changes):
    rows = [{"field": c["name"], "meaning": "m", "partner": None, "confidence": 50, "reason": "r", "caution": None} for c in p["columns"]]
    for r in rows:
        r.update(changes.get(r["field"], {}))
    return rows


def test_reads_a_reply_with_words_around_it(rides):
    text = "Here you go:\n```json\n" + json.dumps({"matches": reply(rides, tip={"partner": "tip", "caution": "c"})}) + "\n```"
    tip = next(m for m in read_answer(text, rides, rides) if m["field"] == "tip")
    assert (tip["partner"], tip["score"], tip["warning"]) == ("tip", 0.5, "c")


@pytest.mark.parametrize("bad", [{"tip": {"partner": "invented"}}, {"tip": {"partner": "miles"}, "miles": {"partner": "miles"}}])
def test_refuses_invented_or_repeated_partners(rides, bad):
    with pytest.raises(ValueError):
        check(reply(rides, **bad), rides, rides)


def test_refuses_a_reply_that_skips_a_field(rides):
    with pytest.raises(ValueError):
        check(reply(rides)[1:], rides, rides)


def test_odd_files_still_get_a_profile(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("a,b\n")
    p = profile(empty)
    assert p["rows"] == 0
    assert [f["text"] for f in p["findings"]] == ["There are no rows."]
    show_profile(p)
    show_matches("m", match(p, p, use_profile=True))
    question(p, p, True)

    lists = tmp_path / "lists.parquet"
    duckdb.execute(f"COPY (SELECT i AS id, [i, i + 1] AS pair, {{'a': i}} AS both, TIME '10:00' AS at FROM range(200) t(i)) TO '{lists}'")
    p = profile(lists)
    assert [c["kind"] for c in p["columns"]] == ["number", "other", "other", "other"]
    show_profile(p)
    question(p, p, True)


def test_not_a_number_counts_as_missing(tmp_path):
    path = tmp_path / "weather.csv"
    path.write_text("day,temp\n1,20.5\n2,nan\n3,NaN\n4,21.0\n5,19.5\n6,inf\n")
    p = profile(path)
    temp = column(p, "temp")
    assert (temp["missing"], temp["max"], temp["not_numbers"]) == (3, 21.0, 3)
    assert "not a number" in rules(p, "temp")
    json.dumps(p, allow_nan=False)
    question(p, p, True)


def test_warns_about_different_units():
    def table(name, size):
        number = {"name": name, "kind": "number", "missing": 0, "distinct": 900, "zeros": 0, "quantiles": [size * x for x in (1, 2, 4, 8, 16, 32, 64)]}
        return {"table": name, "rows": 1000, "columns": [number], "conditions": []}

    found = match(table("ride_minutes", 1), table("ride_time", 60), use_profile=True, threshold=0, improved=True)
    assert "60 times" in found[0]["warning"]
    assert match(table("ride_minutes", 1), table("ride_time", 1), use_profile=True, threshold=0, improved=True)[0]["warning"] is None


def test_many_files_are_read_as_one(tmp_path):
    duckdb.execute(f"COPY (SELECT 1 AS a, 2 AS b) TO '{tmp_path}/part-1.parquet'")
    duckdb.execute(f"COPY (SELECT 5 AS c, 3 AS a) TO '{tmp_path}/part-2.parquet'")  # Different order, one new field, one missing.
    p = profile(f"{tmp_path}/part-*.parquet")
    assert p["rows"] == 2
    assert {c["name"]: c["missing"] for c in p["columns"]} == {"a": 0, "b": 1, "c": 1}


def csv(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "table.csv"
    path.write_bytes(text.encode(encoding))
    return profile(path)


def test_hides_names_in_every_alphabet(tmp_path):
    people = ["李小龙", "Иван Петров", "José Núñez", "अमित"]
    p = csv(tmp_path, "id,customer\n" + "".join(f"{i},{people[i % 5] if i % 5 < 4 else f'Person{i}'}\n" for i in range(300)))
    text = question(p, p, True)
    for name in people + ["Иван", "é", "ú", "ñ"]:
        assert name not in text
    assert "AAAA AAAAAA" in text  # The shape is still there


def test_reads_on_when_a_word_turns_up_late(tmp_path):
    p = csv(tmp_path, "id,code\n" + "".join(f"{i},{i}\n" for i in range(30_000)) + "30000,unknown\n")
    assert p["rows"] == 30_001
    assert column(p, "code")["kind"] == "text"


def test_reads_files_that_are_not_utf_8(tmp_path):
    p = csv(tmp_path, "name,city\nJosé,São Paulo\nAna,Lima\n", "latin-1")
    assert p["rows"] == 2
    assert {v["value"] for v in column(p, "city")["values"]} == {"São Paulo", "Lima"}


def test_tiny_numbers_are_not_zero(tmp_path):
    p = csv(tmp_path, "id,rate\n" + "".join(f"{i},{0.00001 if i % 2 else 0.00002}\n" for i in range(200)))
    rate = next(f for f in safe(p)["fields"] if f["name"] == "rate")
    assert rate["common_values"] == {"1e-05": "50.0%", "2e-05": "50.0%"}
    assert rate["middle_90_percent"] == [0.00001, 0.00002]


def test_never_counts_more_values_than_rows(tmp_path):
    p = csv(tmp_path, "id\n" + "".join(f"{i}\n" for i in range(300)))
    assert column(p, "id")["distinct"] <= 300


def test_an_endless_date_counts_as_missing(tmp_path):
    path = tmp_path / "table.parquet"
    duckdb.execute(f"COPY (SELECT CASE WHEN i = 3 THEN 'infinity'::DATE ELSE DATE '2026-01-01' + i::INT END AS due FROM range(200) r(i)) TO '{path}'")
    p = profile(path)
    assert column(p, "due")["missing"] == 1
    assert "not a date" in rules(p, "due")
    safe(p)


def test_refuses_a_reply_with_parts_missing(rides):
    with pytest.raises(ValueError, match="missing or in the wrong form"):
        read_answer('{"answer": []}', rides, rides)
