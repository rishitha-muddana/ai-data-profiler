"""Turn a table of any size into a short summary, called a profile.

Everything is counted by DuckDB inside the file, so the rows never have to fit
in memory. The profile holds counts and statistics, never rows.
"""

from __future__ import annotations

from decimal import Decimal
from math import floor, isfinite, log10
from pathlib import Path

import duckdb

QUANTILES = [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]
FEW_VALUES = 20  # A column with this many different values or fewer is treated as a set of categories.


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def kind_of(sql_type: str) -> str:
    """Group the many database types into the four that matter here."""
    t = sql_type.upper()
    if t.endswith("]"):  # A list, such as BIGINT[]
        return "other"
    if t.startswith(("TIMESTAMP", "DATE")):
        return "time"
    if t.startswith(("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UTINYINT", "USMALLINT",
                     "UINTEGER", "UBIGINT", "FLOAT", "DOUBLE", "DECIMAL", "REAL")):
        return "number"
    if t.startswith(("VARCHAR", "BOOLEAN", "UUID", "ENUM")):
        return "text"
    return "other"


def can_be_endless(sql_type: str) -> bool:
    """These types can hold infinity, and the first two "nan". Neither is a real value."""
    t = sql_type.upper()
    return t in ("FLOAT", "DOUBLE") or t.startswith(("TIMESTAMP", "DATE")) and not t.endswith("]")


def is_empty(name: str, kind: str) -> str:
    """SQL that is true when a cell holds nothing useful: missing, zero, or only spaces."""
    c = quote(name)
    if kind == "number":
        return f"({c} IS NULL OR {c} = 0)"
    if kind == "text":
        return f"({c} IS NULL OR trim({c}::VARCHAR) = '')"
    return f"({c} IS NULL)"


def _measures(name: str, kind: str, sql_type: str) -> dict[str, str]:
    raw = c = quote(name)
    if can_be_endless(sql_type):
        c = f"(CASE WHEN isfinite({raw}) THEN {raw} END)"
    m = {"missing": f"count(*) FILTER ({c} IS NULL)", "distinct": f"approx_count_distinct({c})"}
    if can_be_endless(sql_type):
        m["not_numbers"] = f"count(*) FILTER (NOT isfinite({raw}))"
    if kind == "number":
        m |= {
            "min": f"min({c})::DOUBLE", "max": f"max({c})::DOUBLE",
            "average": f"avg({c})::DOUBLE", "total": f"sum({c})::DOUBLE",
            "quantiles": f"approx_quantile({c}::DOUBLE, {QUANTILES})",
            "zeros": f"count(*) FILTER ({c} = 0)", "negatives": f"count(*) FILTER ({c} < 0)",
        }
    elif kind == "time":
        m |= {
            "min": f"min({c})::VARCHAR", "max": f"max({c})::VARCHAR",
            "quantiles": f"approx_quantile(epoch({c}::TIMESTAMP), {QUANTILES})",
        }
    elif kind == "text":
        m |= {
            "blank": f"count(*) FILTER (trim({c}::VARCHAR) = '')",
            "shortest": f"min(length({c}::VARCHAR))", "longest": f"max(length({c}::VARCHAR))",
        }
    return m


def _tidy(value):
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        # Four decimals, but more for a tiny number, or 0.00002 would turn into 0.
        tiny = isfinite(value) and 0 < abs(value) < 0.01
        return round(value, 3 - floor(log10(abs(value))) if tiny else 4)
    if isinstance(value, (list, tuple)):
        return [_tidy(v) for v in value]
    return value


def _source(path: str, options: dict[str, str]) -> str:
    """SQL that reads one file, or many files matched by a pattern such as trips-*.parquet.

    Files in a set are lined up by column name, because fields get added or moved over the years.
    """
    text = "'" + path.replace("'", "''") + "'"
    reader = "read_parquet" if path.lower().endswith((".parquet", ".pq")) else "read_csv"
    extra = "".join(f", {name} = {value}" for name, value in options.items())
    return f"{reader}({text}, union_by_name = true{extra})"


def profile(path: str | Path, name: str | None = None) -> dict:
    """Profile a CSV or Parquet file, or a whole set of them.

    DuckDB guesses what each column of a CSV file holds from its first 20,000 rows, and expects
    UTF-8. So a word far down, or a file saved by Excel, can stop it halfway. Then it starts over.
    """
    options: dict[str, str] = {}
    while True:
        try:
            return _profile(Path(path), name, options)
        except duckdb.ConversionException:
            if "sample_size" in options:
                raise
            options["sample_size"] = "-1"  # Look at every row before deciding
        except duckdb.InvalidInputException as error:
            if "encoding" in options or "utf-8" not in str(error).lower():
                raise
            options["encoding"] = "'latin-1'"


def _profile(path: Path, name: str | None, options: dict[str, str]) -> dict:
    con = duckdb.connect()
    con.execute(f"CREATE VIEW original AS SELECT * FROM {_source(str(path), options)}")
    columns = [(row[0], row[1], kind_of(row[1])) for row in con.execute("DESCRIBE original").fetchall()]
    # Some programs write "nan" where a number is missing. It isn't a value, so it counts as missing.
    clean = ", ".join(f"CASE WHEN isfinite({quote(c)}) THEN {quote(c)} END AS {quote(c)}" for c, sql_type, _ in columns if can_be_endless(sql_type))
    con.execute(f"CREATE VIEW t AS SELECT * {f'REPLACE ({clean})' if clean else ''} FROM original")

    # One pass over the file measures every column at once.
    keys, sql = [], ["count(*)"]
    for col, sql_type, kind in columns:
        for key, expression in _measures(col, kind, sql_type).items():
            keys.append((col, key))
            sql.append(expression)
    row = con.execute(f"SELECT {', '.join(sql)} FROM original").fetchone()
    rows = row[0]

    result = {col: {"name": col, "type": sql_type, "kind": kind} for col, sql_type, kind in columns}
    for (col, key), value in zip(keys, row[1:]):
        result[col][key] = _tidy(value)
    for info in result.values():  # The quick count is an estimate, so it can come out above the number of values
        info["distinct"] = min(info["distinct"], rows - info["missing"])

    for col, _, kind in columns:
        info, c = result[col], quote(col)
        if info["distinct"] <= FEW_VALUES and kind in ("number", "text"):
            info["values"] = [
                {"value": _tidy(v), "rows": n}
                for v, n in con.execute(
                    f"SELECT {c}, count(*) FROM t WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1"
                ).fetchall()
            ]
            info["distinct"] = len(info["values"])
        if kind == "text":
            # "B02682" becomes "A99999", so the shape shows without the value. This covers every alphabet.
            shape = f"regexp_replace(regexp_replace({c}::VARCHAR, '[\\p{{L}}\\p{{M}}]', 'A', 'g'), '\\p{{N}}', '9', 'g')"
            info["shapes"] = [
                {"shape": s, "rows": n}
                for s, n in con.execute(
                    f"SELECT {shape}, count(*) FROM t WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 5"
                ).fetchall()
            ]

    every = ", ".join(quote(c) for c, _, _ in columns)
    distinct_rows = con.execute(f"SELECT count(DISTINCT hash({every})) FROM t").fetchone()[0]

    out = {
        "table": name or path.stem,
        "file": path.name,
        "rows": rows,
        "duplicate_rows": rows - distinct_rows,
        "columns": list(result.values()),
        "conditions": _conditions(con, columns, result, rows),
        "order": _order(con, columns),
    }
    out["findings"] = _findings(out)
    return out


def _conditions(con, columns, info, rows) -> list[dict]:
    """Find columns that go empty whenever another column has one particular value.

    This is what exposes the tip trap: tips are zero whenever payment_type is 2.
    """
    found = []
    groups = [c for c, _, k in columns if k in ("number", "text") and 2 <= info[c]["distinct"] <= FEW_VALUES]
    for group in groups:
        others = [(c, k) for c, _, k in columns if c != group and k != "other"]
        counts = ", ".join(f"count(*) FILTER {is_empty(c, k)}" for c, k in others)
        table = con.execute(
            f"SELECT {quote(group)}, count(*), {counts} FROM t WHERE {quote(group)} IS NOT NULL GROUP BY 1"
        ).fetchall()
        everywhere = sum(r[1] for r in table)
        for value, n, *empties in table:
            if n < rows * 0.01 or everywhere == n:
                continue
            for i, (col, _) in enumerate(others):
                here = empties[i] / n
                elsewhere = (sum(r[2 + i] for r in table) - empties[i]) / (everywhere - n)
                if here >= 0.98 and here - elsewhere >= 0.5:
                    found.append({
                        "column": col, "when": group, "is": _tidy(value), "rows": n,
                        "empty_share": round(here, 6), "empty_share_elsewhere": round(elsewhere, 6),
                    })
    return sorted(found, key=lambda f: (-(f["empty_share"] - f["empty_share_elsewhere"]) * f["rows"], f["column"], f["when"]))


def _order(con, columns) -> list[dict]:
    """Find pairs of times where one nearly always comes first, and count the rows where it doesn't."""
    times = [c for c, _, k in columns if k == "time"]
    found = []
    for i, a in enumerate(times):
        for b in times[i + 1:]:
            before, after = con.execute(
                f"SELECT count(*) FILTER ({quote(a)} < {quote(b)}), count(*) FILTER ({quote(a)} > {quote(b)}) FROM t"
            ).fetchone()
            first, second, wrong, right = (a, b, after, before) if before >= after else (b, a, before, after)
            if right and wrong / (wrong + right) < 0.05:
                found.append({"first": first, "second": second, "rows_out_of_order": wrong})
    return found


def _many(n: int, one: str, more: str) -> str:
    """1 row is, 2 rows are"""
    return f"{n:,} {one if n == 1 else more}"


def _findings(p: dict) -> list[dict]:
    """Plain rules that point at things a person should look at. They say what, not why."""
    rows, out = p["rows"], []

    def add(column, rule, text, n=None):
        out.append({"column": column, "rule": rule, "text": text, **({"rows": n} if n is not None else {})})

    if not rows:
        add(None, "empty", "There are no rows.")
        return out
    if p["duplicate_rows"]:
        add(None, "duplicates", f"{_many(p['duplicate_rows'], 'row is an exact copy', 'rows are exact copies')} of another row.", p["duplicate_rows"])
    for c in p["columns"]:
        name, missing = c["name"], c["missing"]
        if missing == rows:
            add(name, "all missing", "Every value is missing.", missing)
        elif missing >= rows * 0.05:
            add(name, "missing", f"{_percent(missing / rows)} of values are missing.", missing)
        if c.get("not_numbers"):
            what = '"nan" or infinity instead of a number' if c["kind"] == "number" else "infinity instead of a date"
            add(name, "not a number" if c["kind"] == "number" else "not a date", f"{_many(c['not_numbers'], 'value says', 'values say')} {what}, so {'it counts' if c['not_numbers'] == 1 else 'they count'} as missing.", c["not_numbers"])
        if c.get("blank"):
            add(name, "hidden blanks", f"{_percent(c['blank'] / rows)} of values are just spaces, so they don't count as missing.", c["blank"])
        if c["kind"] == "number" and missing < rows:
            q = c["quantiles"]
            if q[6] > 0 and c["max"] > 100 * q[6]:
                add(name, "extreme", f"The largest value is {c['max']:,.2f}, but 99% are below {q[6]:,.2f}.")
            if 0 < c["negatives"] < rows * 0.05:
                add(name, "negatives", f"{_many(c['negatives'], 'value is', 'values are')} below zero.", c["negatives"])
        if c["kind"] == "time" and missing < rows:
            q = c["quantiles"]
            spread = q[6] - q[0]
            first, last = _epoch(c["min"]), _epoch(c["max"])
            if first < q[0] - spread or last > q[6] + spread:
                add(name, "stray dates", f"Dates run from {c['min'][:10]} to {c['max'][:10]}, far outside the usual range.")
    for o in p["order"]:
        if o["rows_out_of_order"]:
            add(o["second"], "out of order", f"{_many(o['rows_out_of_order'], 'row has', 'rows have')} {o['second']} before {o['first']}.", o["rows_out_of_order"])
    for f in p["conditions"]:
        add(f["column"], "empty when", f"Empty on {_percent(f['empty_share'])} of rows where {f['when']} is {_plain(f['is'])}, and {_percent(f['empty_share_elsewhere'])} elsewhere.", f["rows"])
    return out


def _epoch(text: str) -> float:
    return duckdb.execute("SELECT epoch(?::TIMESTAMP)", [text]).fetchone()[0]


def _percent(share: float) -> str:
    """Never round to 0% or 100% unless it's exactly that."""
    text = f"{share:.1%}"
    if text == "100.0%" and share < 1:
        return f"{share:.2%}" if share < 0.9999 else "over 99.99%"
    if text == "0.0%" and share > 0:
        return "under 0.1%"
    return text


def _plain(value) -> str:
    return str(int(value)) if isinstance(value, float) and value == int(value) else str(value)
