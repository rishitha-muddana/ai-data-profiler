"""Match fields between two tables using simple rules. No AI.

This reads two profiles and nothing else. It never opens the data, and it never
reads the answer key.

There are two versions, so you can see what the profile adds:
  names    compares field names only
  profile  compares names and what the profile says about the values
"""

from __future__ import annotations

import math
import re
from difflib import SequenceMatcher

# Chosen before seeing any scores and left alone since. results/scores.json shows
# what every other threshold would have done.
THRESHOLD = 0.5
NAME_WEIGHT = 0.5

# Added after the first score, and before the made-up companies existed. See "improved" below.
UNITS = {1.609344: "kilometers and miles", 60: "seconds and minutes, or minutes and hours", 100: "cents and dollars", 1000: "meters and kilometers"}


def words(name: str, improved: bool = False) -> list[str]:
    """tpep_pickup_datetime -> [tpep, pickup, datetime], PULocationID -> [pu, location, id]

    improved=True also turns "tips" into "tip".
    """
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", name)
    found = [w for w in re.split(r"[^a-z0-9]+", name.lower()) if w]
    return [w[:-1] if improved and len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found]


def name_score(a: str, b: str, improved: bool = False) -> float:
    """Half for sharing whole words, half for sharing letters in the same order."""
    list_a, list_b = words(a, improved), words(b, improved)
    wa, wb = set(list_a), set(list_b)
    shared = len(wa & wb) / len(wa | wb) if wa | wb else 0.0
    letters = SequenceMatcher(None, " ".join(list_a), " ".join(list_b), autojunk=False).ratio()
    return (shared + letters) / 2


def _close(x: float, y: float) -> float:
    """1 when two numbers are equal, falling to 0 as they move apart."""
    biggest = max(abs(x), abs(y))
    return 1.0 if biggest == 0 else max(0.0, 1 - abs(x - y) / biggest)


def value_score(a: dict, b: dict, rows_a: int, rows_b: int) -> float | None:
    """How alike two columns look, from their statistics. None when there's nothing to compare."""
    if a["kind"] != b["kind"]:
        return 0.0
    if a["missing"] == rows_a or b["missing"] == rows_b:
        return None
    parts = [
        1 - abs(a["missing"] / rows_a - b["missing"] / rows_b),
        # Counts of different values are compared by size (10, 100, 1,000) because the tables differ in length.
        max(0.0, 1 - abs(math.log10(max(a["distinct"], 1)) - math.log10(max(b["distinct"], 1))) / 3),
    ]
    if a["kind"] == "number":
        qa, qb = a["quantiles"], b["quantiles"]
        parts.append(sum(_close(x, y) for x, y in zip(qa, qb)) / len(qa))
        parts.append(1 - abs(a["zeros"] / rows_a - b["zeros"] / rows_b))
    elif a["kind"] == "time":
        (a1, a2), (b1, b2) = (a["quantiles"][0], a["quantiles"][-1]), (b["quantiles"][0], b["quantiles"][-1])
        overlap, span = min(a2, b2) - max(a1, b1), max(a2, b2) - min(a1, b1)
        parts.append(max(0.0, overlap / span) if span else 1.0)
    elif a["kind"] == "text":
        parts.append(_overlap(a.get("shapes"), b.get("shapes"), "shape"))
        if "values" in a and "values" in b:
            parts.append(_overlap(a["values"], b["values"], "value"))
    return sum(parts) / len(parts)


def _overlap(a: list | None, b: list | None, key: str) -> float:
    """The share of rows the two lists have in common."""
    if not a or not b:
        return 0.0
    ta, tb = sum(x["rows"] for x in a), sum(x["rows"] for x in b)
    fa, fb = {x[key]: x["rows"] / ta for x in a}, {x[key]: x["rows"] / tb for x in b}
    return sum(min(fa[k], fb[k]) for k in fa.keys() & fb.keys())


def score_pair(a: dict, b: dict, left: dict, right: dict, use_profile: bool, improved: bool = False) -> dict:
    by_name = name_score(a["name"], b["name"], improved)
    if not use_profile:
        return {"score": round(by_name, 4), "name": round(by_name, 4), "values": None}
    by_values = value_score(a, b, left["rows"], right["rows"])
    if by_values == 0.0 and a["kind"] != b["kind"]:
        total = 0.0
    elif by_values is None:
        total = by_name
    else:
        total = NAME_WEIGHT * by_name + (1 - NAME_WEIGHT) * by_values
    return {"score": round(total, 4), "name": round(by_name, 4), "values": None if by_values is None else round(by_values, 4)}


def match(left: dict, right: dict, use_profile: bool, threshold: float = THRESHOLD, improved: bool = False) -> list[dict]:
    """Pair up fields, strongest first. Each field is used at most once.

    improved=True is a stronger version: it knows "tip" and "tips" are the same word,
    and it warns when two matched fields look like the same thing in different units.
    """
    pairs = [
        (score_pair(a, b, left, right, use_profile, improved), a["name"], b["name"])
        for a in left["columns"] for b in right["columns"]
    ]
    pairs.sort(key=lambda p: (-p[0]["score"], p[1], p[2]))
    chosen, used = {}, set()
    for scores, a, b in pairs:
        if scores["score"] < threshold:
            break
        if a not in chosen and b not in used:
            chosen[a] = {"partner": b, **scores}
            used.add(b)
    out = []
    for column in left["columns"]:
        name = column["name"]
        found = chosen.get(name)
        if found:
            warning = _warning(name, found["partner"], left, right, improved) if use_profile else None
            out.append({"field": name, **found, "warning": warning})
        else:
            best = next(p for p in pairs if p[1] == name)
            # "taken" means the closest field scored high enough, but a stronger match already had it.
            out.append({"field": name, "partner": None, **best[0], "closest": best[2], "taken": best[0]["score"] >= threshold, "warning": None})
    return out


def _warning(a: str, b: str, left: dict, right: dict, improved: bool) -> str | None:
    """Warn when one side of a match behaves oddly and the other doesn't."""
    ca = next(c for c in left["columns"] if c["name"] == a)
    cb = next(c for c in right["columns"] if c["name"] == b)
    for column, table in ((ca, left), (cb, right)):
        if column["missing"] >= table["rows"] * 0.95:
            return f"{column['name']} is almost entirely missing in {table['table']}, so the values can't be compared."
    if improved and ca["kind"] == "number":
        # Every quarter of the values has to be off by the same amount, not only the middle.
        for size, units in UNITS.items():
            for low, high in ((ca, cb), (cb, ca)):
                ratios = [high["quantiles"][i] / low["quantiles"][i] for i in (2, 3, 4, 5) if low["quantiles"][i]]
                if len(ratios) == 4 and all(abs(r / size - 1) < 0.08 for r in ratios):
                    return f"{high['name']} is about {size:g} times {low['name']}. They may use different units, such as {units}."
    odd_a = [c for c in left["conditions"] if c["column"] == a]
    odd_b = [c for c in right["conditions"] if c["column"] == b]
    if bool(odd_a) != bool(odd_b):
        odd, table = (odd_a[0], left) if odd_a else (odd_b[0], right)
        value = int(odd["is"]) if isinstance(odd["is"], float) and odd["is"] == int(odd["is"]) else odd["is"]
        return f"In {table['table']}, {odd['column']} is almost always empty when {odd['when']} is {value}. The other file has no such pattern."
    return None
