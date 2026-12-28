"""Count how often the tip is zero, by how the passenger paid. Used for the chart on the site."""

import json
import sys
from pathlib import Path

import duckdb

PAID = {0: "Not recorded", 1: "Card", 2: "Cash", 3: "No charge", 4: "Dispute"}  # From the city's field definitions.

taxi = sys.argv[1] if len(sys.argv) > 1 else "data/raw/yellow_tripdata_2021-01.parquet"
rows = duckdb.execute(
    """SELECT payment_type, count(*), count(*) FILTER (tip_amount = 0), avg(tip_amount)
       FROM read_parquet(?) GROUP BY 1 ORDER BY 2 DESC""", [taxi]
).fetchall()
out = [{"paid": PAID[p], "trips": n, "zero_tips": z, "average_tip": round(a, 4)} for p, n, z, a in rows]
Path("results/nyc/tips.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
for r in out:
    print(f"{r['paid']:<14}{r['trips']:>10,} trips   zero tip on {r['zero_tips'] / r['trips']:.2%}   average ${r['average_tip']:.2f}")
