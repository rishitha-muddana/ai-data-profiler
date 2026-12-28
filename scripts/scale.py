"""See how the profiler copes as a table grows: time, memory and the size of the profile.

  python scripts/scale.py data/raw/fhvhv_tripdata_2021-01.parquet 1 4 12

This reads the same month 1, 4 and 12 times over, so it tests size and nothing else.
To profile different months together, give the profiler a pattern instead:

  python -m profiler profile "data/raw/fhvhv_tripdata_2021-*.parquet"
"""

import json
import multiprocessing as mp
import os
import resource
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


def measure(source: str, times: int, out) -> None:
    from profiler.profile import profile

    with tempfile.TemporaryDirectory() as folder:
        for i in range(times):
            os.symlink(Path(source).resolve(), Path(folder) / f"part-{i:03}.parquet")
        started = time.time()
        p = profile(f"{folder}/part-*.parquet", "Trips")
        seconds = time.time() - started
    memory = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    size = len(json.dumps(p, separators=(",", ":")))
    out.put({"copies": times, "rows": p["rows"], "file_mb": round(os.path.getsize(source) * times / 1e6), "seconds": round(seconds, 1),
             "memory_mb": round(memory), "profile_kb": round(size / 1000, 1)})


if __name__ == "__main__":
    source, sizes = sys.argv[1], [int(n) for n in sys.argv[2:]] or [1]
    results = []
    for n in sizes:
        spawn = mp.get_context("spawn")
        queue = spawn.Queue()
        child = spawn.Process(target=measure, args=(source, n, queue))
        child.start()
        results.append(queue.get())
        child.join()
        print(results[-1], flush=True)
        Path("results/scale.json").write_text(
            json.dumps({"processor_cores": os.cpu_count(), "runs": results}, indent=1) + "\n", encoding="utf-8"
        )
