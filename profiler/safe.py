"""Cut a profile down to what's safe to show an AI model.

A profile holds no rows, but it can still hold real values: the highest salary, the
one customer from a small town, an exact date. This keeps the shape of the data and
drops anything that could point to one record.

  - no lowest or highest values, only the range that covers the middle 90%
  - numbers rounded to two digits, dates to the month
  - a category is only named if at least 1% of rows have it, and at least 10 rows
  - no range at all for a column with fewer than 100 values, because it would be close to the lowest and highest
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import floor, log10

COMMON = 0.01
ENOUGH_ROWS = 10  # In a table of six people, one person is already 17% of the rows.
ENOUGH_FOR_A_RANGE = 100


def rounded(x: float) -> float:
    if x == 0:
        return 0
    value = round(x, 1 - floor(log10(abs(x))))
    return int(value) if value == int(value) else value


def moment(seconds: float) -> datetime:
    """Windows can't turn a time before 1970, such as a birthday, into a date by itself."""
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)


def common(n: int, rows: int) -> bool:
    """True when so many rows share something that it can't point to one of them."""
    return n >= rows * COMMON and n >= ENOUGH_ROWS


def share(n: int, rows: int) -> str:
    part = n / rows if rows else 0
    if n == 0 or n == rows:
        return f"{part:.0%}"
    if part < 0.001:
        return "under 0.1%"
    if part > 0.999:
        return "over 99.9%"
    return f"{part:.1%}"


def safe(profile: dict) -> dict:
    """The version of a profile that an AI model is given."""
    rows = profile["rows"]
    return {
        "table": profile["table"],
        "rows": rounded(rows),
        "fields": [_field(c, rows) for c in profile["columns"]],
        "patterns": _patterns(profile),
    }


def _field(c: dict, rows: int) -> dict:
    out = {"name": c["name"], "kind": c["kind"], "missing": share(c["missing"], rows)}
    if c["missing"] == rows:
        return out
    if c.get("blank"):
        out["just_spaces"] = share(c["blank"], rows)
    has_range = rows - c["missing"] >= ENOUGH_FOR_A_RANGE
    if c["kind"] == "number":
        q = c["quantiles"]
        if has_range:
            out["middle_90_percent"] = [rounded(q[1]), rounded(q[5])]
            out["typical"] = rounded(q[3])
        out["zero"] = share(c["zeros"], rows)
        if c["negatives"]:
            out["below_zero"] = share(c["negatives"], rows)
    elif c["kind"] == "time" and has_range:
        q = c["quantiles"]
        out["middle_90_percent"] = [moment(q[i]).strftime("%Y-%m") for i in (1, 5)]
    if "values" in c:
        named = [v for v in c["values"] if common(v["rows"], rows)]
        if named or rows >= ENOUGH_FOR_A_RANGE:
            out["common_values"] = {_plain(v["value"]): share(v["rows"], rows) for v in named}
        if len(named) < len(c["values"]):
            out["rare_values_hidden"] = len(c["values"]) - len(named)
    else:
        out["different_values"] = f"about {rounded(c['distinct']):,}"
    if c["kind"] == "text" and "values" not in c:
        out["shapes"] = {s["shape"]: share(s["rows"], rows) for s in c["shapes"] if common(s["rows"], rows)}
    return out


def _plain(value) -> str:
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "(spaces)" if str(value).strip() == "" else str(value)


def _patterns(p: dict) -> list[str]:
    rows, out = p["rows"], []
    for f in p["conditions"]:
        if not common(f["rows"], rows):
            continue
        out.append(
            f"{f['column']} is missing, zero or blank on {share(round(f['empty_share'] * f['rows']), f['rows'])} of rows where "
            f"{f['when']} is {_plain(f['is'])}, and on {f['empty_share_elsewhere']:.1%} of other rows."
        )
    for o in p["order"]:
        text = f"{o['first']} comes before {o['second']}"
        out.append(text + (f", except on {share(o['rows_out_of_order'], rows)} of rows." if o["rows_out_of_order"] else " on every row."))
    return out
