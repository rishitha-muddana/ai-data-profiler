"""Make ten ride companies that don't exist, with traps planted in their data.

Each one records the same kind of trip as the city's own log, using its own names,
units and habits. The answer key is written to a separate folder.

  python scripts/make_companies.py

The seed is fixed, so everyone gets the same trips.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).parent.parent
DATA, KEYS = ROOT / "data/made_up", ROOT / "answer_key/made_up"
ROWS = 20_000

CITY = ["ride_start", "ride_end", "pickup_zone", "dropoff_zone", "miles", "minutes",
        "fare", "tip", "tolls", "total_paid", "passengers", "payment_method"]

SAME = "Means the same thing."


def trips(seed: int, busy: float = 1.0) -> dict[str, np.ndarray]:
    """Trips with sensible links between distance, time and price. `busy` makes each company's trips a bit longer or shorter."""
    r = np.random.default_rng(seed)
    n = ROWS
    miles = np.round(np.clip(r.lognormal(np.log(2.3 * busy), 0.75, n), 0.2, 45), 2)
    minutes = np.round(np.clip(miles / r.lognormal(np.log(11.5), 0.35, n) * 60 + 2, 1, 170), 1)
    start = np.datetime64("2024-03-01T00:00:00") + r.integers(0, 31 * 86400, n).astype("timedelta64[s]")
    end = start + (minutes * 60).astype(int).astype("timedelta64[s]")
    fare = np.round(3 + 2.1 * miles + 0.45 * minutes, 2)
    tolls = np.where(r.random(n) < 0.08, 6.94, 0.0)
    pay = r.choice([1, 2, 3], n, p=[0.68, 0.27, 0.05])  # card, cash, voucher
    tip = np.where(r.random(n) < 0.72, np.round(fare * r.uniform(0.08, 0.3, n), 2), 0.0)
    weights = r.dirichlet(np.full(80, 0.6))
    zone_from, zone_to = r.choice(np.arange(1, 81), n, p=weights), r.choice(np.arange(1, 81), n, p=np.roll(weights, 7))
    return {
        "ride_start": start, "ride_end": end, "pickup_zone": zone_from, "dropoff_zone": zone_to,
        "miles": miles, "minutes": minutes, "fare": fare, "tip": tip, "tolls": tolls,
        "total_paid": np.round(fare + tip + tolls, 2), "passengers": r.choice([1, 2, 3, 4], n, p=[0.71, 0.18, 0.07, 0.04]),
        "payment_method": pay, "_random": r,
    }


def build(t: dict) -> list[tuple[str, tuple]]:
    """Every company's fields: (its name, (what it really is, verdict, why, values))."""
    r, n = t["_random"], ROWS

    def same(what):
        return (what, "same", SAME, t[what])

    def careful(what, why, values):
        return (what, "careful", why, values)

    def other(why, values):
        return (None, "none", why, values)

    cash = t["payment_method"] == 2
    card_tips = np.where(cash, 0.0, t["tip"])
    no_cash_tips = "Leaves out cash tips."
    codes = np.array([f"D{x:04d}" for x in r.integers(1, 900, n)])
    late = t["ride_end"] + r.integers(3600, 4 * 86400, n).astype("timedelta64[s]")
    booked = t["ride_start"] - r.integers(120, 5400, n).astype("timedelta64[s]")
    driver_pay = np.round(t["fare"] * r.uniform(0.68, 0.76, n), 2)

    return {
        "Amber Cabs": [
            ("start_time", same("ride_start")), ("end_time", same("ride_end")),
            ("pickup_zone", same("pickup_zone")), ("dropoff_zone", same("dropoff_zone")),
            ("distance", careful("miles", "Kilometers, not miles.", np.round(t["miles"] * 1.609344, 2))),
            ("duration", same("minutes")), ("fare", same("fare")), ("tip", same("tip")), ("tolls", same("tolls")),
            ("total", same("total_paid")), ("passengers", same("passengers")), ("payment_type", same("payment_method")),
            ("driver_id", other("Which driver.", codes)),
        ],
        "Blue Line": [
            ("pu_ts", same("ride_start")), ("do_ts", same("ride_end")), ("pu_loc", same("pickup_zone")), ("do_loc", same("dropoff_zone")),
            ("dist_mi", same("miles")), ("dur_s", careful("minutes", "Seconds, not minutes.", np.round(t["minutes"] * 60).astype(int))),
            ("base_amt", same("fare")), ("grat_amt", same("tip")), ("toll_amt", same("tolls")), ("tot_amt", same("total_paid")),
            ("pax", same("passengers")), ("pay_cd", same("payment_method")), ("veh_no", other("Which car.", r.integers(100, 999, n))),
        ],
        "Comet Rides": [
            ("start_time", same("ride_start")),
            ("end_time", other("When the record was uploaded, hours or days after the ride.", late)),
            ("dropped_off_at", same("ride_end")),
            ("from_zone", same("pickup_zone")), ("to_zone", same("dropoff_zone")),
            ("trip_distance", other("The car's odometer, not the length of the ride.", np.round(r.uniform(9_000, 180_000, n), 1))),
            ("leg_length", same("miles")), ("trip_minutes", same("minutes")),
            ("fare", other("What the driver was paid.", driver_pay)), ("rider_charge", same("fare")),
            ("tips", careful("tip", no_cash_tips, card_tips)), ("tolls", same("tolls")), ("grand_total", same("total_paid")),
            ("riders", same("passengers")), ("paid_with", same("payment_method")),
        ],
        "Dovetail": [
            ("f01", same("ride_start")), ("f02", same("ride_end")), ("f03", same("pickup_zone")), ("f04", same("dropoff_zone")),
            ("f05", same("miles")), ("f06", same("minutes")), ("f07", same("fare")), ("f08", careful("tip", no_cash_tips, card_tips)),
            ("f09", same("total_paid")), ("f10", same("passengers")), ("f11", same("payment_method")), ("f12", other("Which driver.", codes)),
        ],
        "Evergreen": [
            ("pickup_time", same("ride_start")), ("dropoff_time", same("ride_end")), ("pickup_area", same("pickup_zone")), ("dropoff_area", same("dropoff_zone")),
            ("trip_miles", same("miles")), ("trip_minutes", same("minutes")),
            ("fare_amount", careful("fare", "Cents, not dollars.", np.round(t["fare"] * 100).astype(int))),
            ("tip_amount", careful("tip", "Cents, not dollars.", np.round(t["tip"] * 100).astype(int))),
            ("toll_amount", careful("tolls", "Cents, not dollars.", np.round(t["tolls"] * 100).astype(int))),
            ("total_amount", careful("total_paid", "Cents, not dollars.", np.round(t["total_paid"] * 100).astype(int))),
            ("passenger_count", same("passengers")), ("payment", same("payment_method")),
        ],
        "Foxglove": [
            ("inicio", same("ride_start")), ("fin", same("ride_end")), ("zona_origen", same("pickup_zone")), ("zona_destino", same("dropoff_zone")),
            ("kilometros", careful("miles", "Kilometers, not miles.", np.round(t["miles"] * 1.609344, 2))), ("minutos", same("minutes")),
            ("tarifa", same("fare")), ("propina", same("tip")), ("peajes", same("tolls")), ("importe_total", same("total_paid")),
            ("pasajeros", same("passengers")), ("forma_pago", same("payment_method")), ("conductor", other("Which driver.", codes)),
        ],
        "Granite": [
            ("began", same("ride_start")), ("finished", same("ride_end")), ("origin", same("pickup_zone")), ("destination", same("dropoff_zone")),
            ("mileage", same("miles")), ("wait_minutes", other("How long the driver waited before the ride.", np.round(r.exponential(4.5, n), 1))),
            ("meter_fare", same("fare")), ("gratuity", same("tip")), ("road_tolls", same("tolls")),
            ("total_before_tip", careful("total_paid", "Leaves out the tip.", np.round(t["fare"] + t["tolls"], 2))),
            ("rider_count", careful("passengers", "Always 1. Nobody fills it in.", np.ones(n, int))), ("tender", same("payment_method")),
        ],
        "Harbor": [
            ("depart", same("ride_start")), ("arrive", same("ride_end")), ("depart_zone", same("pickup_zone")), ("arrive_zone", same("dropoff_zone")),
            ("miles", same("miles")), ("minutes", same("minutes")), ("fare", same("fare")),
            ("service_fee", other("A booking charge, not a tip.", np.round(t["fare"] * 0.12, 2))),
            ("branch", other("Which office sent the record.", (branch := r.choice(["A", "B", "C"], n, p=[0.45, 0.3, 0.25])))),
            ("toll_charge", careful("tolls", "Branch C never records tolls.", np.where(branch == "C", 0.0, t["tolls"] * 1.0))),
            ("amount_due", careful("total_paid", "Leaves out the tip, which this company doesn't record.", np.round(t["fare"] * 1.12 + t["tolls"], 2))),
            ("passengers", same("passengers")), ("method", same("payment_method")),
        ],
        "Ivory": [
            ("start", other("When the ride was booked, up to 90 minutes before it began.", booked)),
            ("meter_on", same("ride_start")), ("stop", same("ride_end")), ("from_zone", same("pickup_zone")), ("to_zone", same("dropoff_zone")),
            ("trip_miles", same("miles")), ("trip_minutes", same("minutes")), ("price", same("fare")), ("tip", same("tip")), ("tolls", same("tolls")),
            ("charged", same("total_paid")), ("rating", other("Stars out of 5 from the passenger.", r.choice([1, 2, 3, 4, 5], n, p=[0.02, 0.02, 0.06, 0.2, 0.7]))),
            ("pay_type", same("payment_method")),
        ],
        "Juniper": [
            ("TRP_BEG_DTM", same("ride_start")), ("TRP_END_DTM", same("ride_end")), ("ORG_ZN", same("pickup_zone")), ("DST_ZN", same("dropoff_zone")),
            ("TRP_DST_QTY", same("miles")), ("TRP_DUR_QTY", careful("minutes", "Seconds, not minutes.", np.round(t["minutes"] * 60).astype(int))),
            ("FR_AMT", same("fare")), ("GRT_AMT", careful("tip", no_cash_tips, card_tips)), ("TL_AMT", same("tolls")), ("CHG_AMT", same("total_paid")),
            ("PSGR_CNT", same("passengers")), ("TNDR_TYP_CD", same("payment_method")), ("DRV_PAY_AMT", other("What the driver was paid.", driver_pay)),
        ],
    }


def save(path: Path, columns: dict[str, np.ndarray]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.register("columns", {k: v for k, v in columns.items()})
    con.execute(f"COPY (SELECT * FROM columns) TO '{path}' (FORMAT parquet)")


def main() -> None:
    city = trips(seed=1)
    save(DATA / "city.parquet", {name: city[name] for name in CITY})
    order = np.random.default_rng(99)
    names = list(build(trips(seed=2)))
    for i, company in enumerate(names):
        fields = build(trips(seed=100 + i, busy=float(order.uniform(0.8, 1.35))))[company]
        fields = [fields[j] for j in order.permutation(len(fields))]  # So position gives nothing away.
        slug = company.lower().replace(" ", "_")
        save(DATA / f"{slug}.parquet", {name: values for name, (_, _, _, values) in fields})
        partner = {what: (name, verdict, why) for name, (what, verdict, why, _) in fields if what}
        key = {
            "company": company,
            "fields": {
                f: dict(zip(("partner", "verdict", "why"), partner.get(f, (None, "none", "This company doesn't record it."))))
                for f in CITY
            },
            "lookalikes": {name: why for name, (what, _, why, _) in fields if what is None},
        }
        KEYS.mkdir(parents=True, exist_ok=True)
        (KEYS / f"{slug}.json").write_text(json.dumps(key, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{company:<14}{len(fields)} fields, {sum(v[1] == 'careful' for v in partner.values())} traps")


if __name__ == "__main__":
    main()
