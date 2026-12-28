"""Mark a set of matches against the answer key."""

from __future__ import annotations


def mark(found: dict, truth: dict) -> str:
    if truth["partner"] is None:
        return "right" if found["partner"] is None else "false match"
    if found["partner"] == truth["partner"]:
        return "right"
    return "missed" if found["partner"] is None else "wrong match"


def score(matches: list[dict], key: dict) -> dict:
    truth = key["fields"]
    assert [m["field"] for m in matches] == list(truth), "The answer key must cover exactly the same fields."
    marks = {m["field"]: mark(m, truth[m["field"]]) for m in matches}
    count = lambda kind: sum(1 for v in marks.values() if v == kind)

    # A trap is a pair with the right partner that still isn't safe to combine as it is.
    traps = [m for m in matches if truth[m["field"]]["verdict"] == "careful" and m["partner"]]
    warned = [m["field"] for m in matches if m["warning"]]
    return {
        "fields": len(matches),
        "right": count("right"),
        "partners_in_key": sum(1 for t in truth.values() if t["partner"]),
        "partners_found": sum(1 for f, v in marks.items() if v == "right" and truth[f]["partner"]),
        "missed": count("missed"),
        "wrong_match": count("wrong match"),
        "false_match": count("false match"),
        "traps_in_key": sum(1 for t in truth.values() if t["verdict"] == "careful"),
        "traps_warned": sum(1 for m in traps if m["warning"]),
        "traps_fallen_for": [m["field"] for m in traps if not m["warning"]],
        "false_warnings": [f for f in warned if truth[f]["verdict"] != "careful"],
        "marks": marks,
    }
