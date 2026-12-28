"""The test: simple rules against AI, on the real trips and on ten made-up companies.

  python scripts/exam.py questions   write the questions for AI, and the rules' own answers
  python scripts/exam.py mark        mark every answer against the keys

AI answers are saved in results/*/answers as one JSON file per run. docs/TEST.md says how they were collected.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from profiler.ai import check, question, question_for_many  # noqa: E402
from profiler.match import match  # noqa: E402
from profiler.profile import profile  # noqa: E402
from profiler.score import score  # noqa: E402

NYC, MADE_UP = ROOT / "results/nyc", ROOT / "results/made_up"
KEYS = ROOT / "answer_key"
COMPANIES = ["Amber Cabs", "Blue Line", "Comet Rides", "Dovetail", "Evergreen", "Foxglove", "Granite", "Harbor", "Ivory", "Juniper"]
RULES = {"rules_names": False, "rules_profile": True}


def slug(company: str) -> str:
    return company.lower().replace(" ", "_")


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, indent=1, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def tables():
    taxi, app = read(NYC / "yellow_taxi.json"), read(NYC / "uber_lyft_via.json")
    city = read(MADE_UP / "profiles/city.json")
    return taxi, app, city, {c: read(MADE_UP / f"profiles/{slug(c)}.json") for c in COMPANIES}


def questions() -> None:
    write(MADE_UP / "profiles/city.json", profile(ROOT / "data/made_up/city.parquet", "City ride log"))
    for c in COMPANIES:
        write(MADE_UP / f"profiles/{slug(c)}.json", profile(ROOT / f"data/made_up/{slug(c)}.parquet", c))
    taxi, app, city, companies = tables()
    for name, use_profile in (("names", False), ("profile", True)):
        write(NYC / f"questions/{name}.txt", question(taxi, app, use_profile))
        write(MADE_UP / f"questions/{name}.txt", question_for_many(city, list(companies.values()), use_profile))


def total(scores: list[dict]) -> dict:
    """Add up the scores of several companies."""
    adding = ["fields", "right", "partners_in_key", "partners_found", "missed", "wrong_match", "false_match", "traps_in_key", "traps_warned"]
    return {k: sum(s[k] for s in scores) for k in adding} | {"false_warnings": sum(len(s["false_warnings"]) for s in scores)}


def runs(folder: Path) -> dict[str, dict]:
    return {p.stem: read(p) for p in sorted((folder / "answers").glob("*.json"))}


def everything() -> dict:
    """Every set of matches, with its marks and the right answers. The site reads this."""
    taxi, app, city, companies = tables()
    sets = [("New York trips", taxi, app, read(KEYS / "nyc_trips.json"), {r: a["matches"] for r, a in runs(NYC).items()})]
    answers = runs(MADE_UP)
    for c in COMPANIES:
        sets.append((c, city, companies[c], read(KEYS / f"made_up/{slug(c)}.json"), {r: a[c] for r, a in answers.items()}))
    out = {}
    for name, left, right, key, ai in sets:
        found = {way: match(left, right, p, improved=True) for way, p in RULES.items()}
        found |= {f"ai_{way}": check(ai[f"{way}_1"], left, right) for way in ("names", "profile")}
        out[name] = {
            "left": left["table"], "right": right["table"],
            "truth": key["fields"],
            "ways": {way: {"marks": score(m, key)["marks"], "right": score(m, key)["right"],
                           "matches": [{k: x.get(k) for k in ("field", "partner", "score", "meaning", "reason", "warning")} for x in m]}
                     for way, m in found.items()},
        }
    return out


def mark() -> dict:
    taxi, app, city, companies = tables()
    key = read(KEYS / "nyc_trips.json")
    keys = {c: read(KEYS / f"made_up/{slug(c)}.json") for c in COMPANIES}

    nyc = {way: score(match(taxi, app, p, improved=True), key) for way, p in RULES.items()}
    for run, answer in runs(NYC).items():
        nyc[f"ai_{run}"] = score(check(answer["matches"], taxi, app), key)

    made_up = {}
    for way, use_profile in RULES.items():
        each = {c: score(match(city, companies[c], use_profile, improved=True), keys[c]) for c in COMPANIES}
        made_up[way] = {"total": total(list(each.values())), "companies": each}
    for run, answer in runs(MADE_UP).items():
        each = {c: score(check(answer[c], city, companies[c]), keys[c]) for c in COMPANIES}
        made_up[f"ai_{run}"] = {"total": total(list(each.values())), "companies": each}
    return {"nyc": nyc, "made_up": made_up}


def show(result: dict) -> None:
    head = f"{'':<18}{'right':>10}{'pairs':>10}{'wrong':>8}{'made up':>9}{'traps':>10}{'false warnings':>16}"
    for title, rows in (("Real trips", result["nyc"]), ("Ten made-up companies", {k: v["total"] for k, v in result["made_up"].items()})):
        print(f"\n{title}\n{head}")
        for way, s in rows.items():
            false = s["false_warnings"] if isinstance(s["false_warnings"], int) else len(s["false_warnings"])
            print(f"{way:<18}{s['right']:>4} of {s['fields']:<3}{s['partners_found']:>4} of {s['partners_in_key']:<3}{s['wrong_match']:>8}{s['false_match']:>9}"
                  f"{s['traps_warned']:>5} of {s['traps_in_key']:<2}{false:>16}")


if __name__ == "__main__":
    if sys.argv[1:] == ["questions"]:
        questions()
    elif sys.argv[1:] == ["mark"]:
        result = mark()
        write(ROOT / "results/scores.json", result)
        write(ROOT / "results/matches.json", everything())
        show(result)
    else:
        sys.exit(__doc__)
