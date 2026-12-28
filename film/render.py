"""Make the film.

  python film/render.py            the whole film, into site/public/film/
  python film/render.py 3 14 29    only the pictures at those seconds, into film/out/

Needs FFmpeg, Google Chrome or Chromium, and: pip install playwright numpy duckdb
"""

import json
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
OUT, SITE = HERE / "out", ROOT / "site/public/film"
CUES = json.loads((HERE / "timeline.json").read_text())
FPS = 30


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def content() -> dict:
    """Every number and quote in the film, taken from the project's results."""
    totals = {way: run["total"] for way, run in read("results/scores.json")["made_up"].items()}
    ways = [totals[w] for w in ("rules_profile", "ai_names_1", "ai_profile_1")]
    cash = next(t for t in read("results/nyc/tips.json") if t["paid"] == "Cash")
    taxi, app = read("results/nyc/yellow_taxi.json"), read("results/nyc/uber_lyft_via.json")
    comet = read("results/matches.json")["Comet Rides"]["ways"]["ai_profile"]["matches"]
    missing = next(c for c in taxi["columns"] if c["name"] == "passenger_count")["missing"] / taxi["rows"]
    distance = next(c for c in taxi["columns"] if c["name"] == "trip_distance")["quantiles"]
    size = max(len(json.dumps(p, separators=(",", ":"))) for p in (taxi, app)) / 1000
    return {
        "cash": 100 * cash["zero_tips"] / cash["trips"],
        "million": round((taxi["rows"] + app["rows"]) / 1e6),
        "kb": round(size),
        "fields": [["fare_amount", "base_passenger_fare"], ["trip_distance", "trip_miles"], ["tip_amount", "tips"], ["tolls_amount", "tolls"], ["PULocationID", "PULocationID"]],
        "facts": [
            ["What’s missing", f"Passenger counts, on {missing:.0%} of taxi trips"],
            ["What’s typical", f"Half of taxi trips are under {distance[3]:.1f} miles"],
            ["What’s odd", "Tips are zero whenever riders pay cash"],
        ],
        "quote": "“" + next(m for m in comet if m["field"] == "tip")["warning"] + "”",
        "outOf": ways[0]["fields"], "traps": ways[0]["traps_in_key"],
        "right": [w["right"] for w in ways], "caught": [w["traps_warned"] for w in ways],
        "rows": sample(),
    }


def sample() -> str:
    """The first taxi trips, to show scrolling past. Uses the raw file if it's here, and saved lines if not."""
    saved, raw = HERE / "rows.txt", ROOT / "data/raw/yellow_tripdata_2021-01.parquet"
    if not saved.exists():
        import duckdb

        trips = duckdb.execute(
            f"""SELECT tpep_pickup_datetime, tpep_dropoff_datetime, trip_distance, PULocationID, DOLocationID, payment_type,
                       fare_amount, tip_amount, tolls_amount, total_amount FROM '{raw}' LIMIT 60"""
        ).fetchall()
        saved.write_text("".join(
            f"{start:%Y-%m-%d %H:%M:%S}  {end:%H:%M:%S} {miles:6.2f} {a:4} {b:4}  {paid} {fare:7.2f} {tip:6.2f} {tolls:5.2f} {all_:7.2f}\n"
            for start, end, miles, a, b, paid, fare, tip, tolls, all_ in trips
        ))
    half = saved.read_text().splitlines()
    return "\n".join(f"  {a}      {b}" for a, b in zip(half, half[7:] + half[:7]))


def shoot(job) -> str:
    """Draw frames first to last and send them straight to FFmpeg."""
    from playwright.sync_api import sync_playwright

    first, last, target, data = job
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox", "--allow-file-access-from-files"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto((HERE / "film.html").resolve().as_uri())
        page.evaluate("([d, c]) => setup(d, c)", [data, CUES])
        if target.suffix == ".png":
            page.evaluate("t => draw(t)", first / FPS)
            page.screenshot(path=str(target))
        else:
            part = target.with_suffix(".part.mp4")
            encoder = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-color_range", "tv", str(part)], stdin=subprocess.PIPE)
            for f in range(first, last):
                page.evaluate("t => draw(t)", f / FPS)
                encoder.stdin.write(page.screenshot(type="jpeg", quality=92))
            encoder.stdin.close()
            if encoder.wait():
                raise SystemExit("FFmpeg failed")
            part.rename(target)
        browser.close()
    return str(target)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    data = content()
    if sys.argv[1:]:
        for s in sys.argv[1:]:
            print(shoot((round(float(s) * FPS), 0, OUT / f"at-{s}.png", data)))
        return
    SITE.mkdir(parents=True, exist_ok=True)
    edges = [round(s * FPS) for s in CUES["scenes"]]
    jobs = [(a, b, OUT / f"scene-{i}.mp4", data) for i, (a, b) in enumerate(zip(edges, edges[1:]))]
    with ProcessPoolExecutor(2) as pool:
        parts = list(pool.map(shoot, jobs))
    (OUT / "parts.txt").write_text("".join(f"file '{Path(p).name}'\n" for p in parts))
    subprocess.run([sys.executable, str(HERE / "score.py"), str(OUT / "score.wav")], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", str(OUT / "parts.txt"), "-i", str(OUT / "score.wav"), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(SITE / "ai-data-profiler.mp4")], check=True)
    print(SITE / "ai-data-profiler.mp4")


if __name__ == "__main__":
    main()
