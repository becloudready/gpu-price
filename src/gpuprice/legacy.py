"""Import historical snapshots written by the old public pipeline (history/<date>/all.json).

Legacy rows become observations under job=legacy with run_id=legacy. Rows missing the
fields the current contract requires (very old scraper formats) are skipped and counted.
"""

from __future__ import annotations

import json
from typing import Callable

from gpuprice import lake, quality
from gpuprice.storage import Store


def import_day(store: Store, dt: str, loader: Callable[[str], bytes | None]) -> dict:
    blob = loader(dt)
    if blob is None:
        return {"dt": dt, "status": "missing"}
    data = json.loads(blob)
    rows = data if isinstance(data, list) else data.get("rows", [])
    for r in rows:
        r.setdefault("pricing", "on_demand")
        if isinstance(r.get("gpu_count"), float):
            r["gpu_count"] = int(r["gpu_count"])
    if rows and not any("gpu_model" in r for r in rows):
        # v0 scrape format (product names, mixed per-GPU/per-instance prices, no gpu_count for most
        # rows, LLM and storage products mixed in). Not convertible without guessing, so keep the
        # bytes untouched outside offers/ where no query will pick them up.
        store.put(f"archive/legacy_v0/dt={dt}/all.json", blob)
        return {"dt": dt, "status": "archived_v0", "rows": 0, "skipped": len(rows)}
    good, bad = quality.split_invalid(rows)
    recs = [lake.to_record(r, dt=dt, run_id="legacy", observed_at=f"{dt}T03:17:00+00:00", job="legacy") for r in good]
    if recs:
        store.put(lake.offers_key(dt, "legacy"), lake.write_parquet(recs))
    return {"dt": dt, "status": "imported" if recs else "empty", "rows": len(recs), "skipped": len(bad)}
