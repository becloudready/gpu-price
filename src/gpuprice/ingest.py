"""Ingest pipeline: fetch every job independently, check, write to the lake, build latest/."""

from __future__ import annotations

import json
import subprocess
import time
import traceback
import uuid
from datetime import datetime, timezone

from gpuprice import lake, quality, registry
from gpuprice.schema import collapse_regions, in_bounds
from gpuprice.storage import Store

HISTORY_DAYS = 14


def _git_sha() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip() or None
    except Exception:
        return None


def _rowcount_history(store: Store, job: str, before: str) -> list[int]:
    """Valid-row counts for `job` from prior run manifests (latest manifest per day)."""
    per_day: dict[str, dict] = {}
    for key in store.list("runs/"):
        dt = key.split("/")[1].removeprefix("dt=")
        if dt < before:
            per_day[dt] = key  # keys are sorted, so the last manifest of a day wins
    out = []
    for dt in sorted(per_day)[-HISTORY_DAYS:]:
        m = json.loads(store.get(per_day[dt]))
        j = m["jobs"].get(job)
        if j and j["status"] in ("ok", "warn"):
            out.append(j["rows"])
    return out


def _prev_rows(store: Store, job: str, before: str) -> list[dict] | None:
    dates = lake.previous_offer_dates(store.list("offers/"), job, before)
    if not dates:
        return None
    blob = store.get(lake.offers_key(dates[0], job))
    return lake.read_parquet(blob) if blob else None


def run_job(job: registry.Job, store: Store, *, dt: str, run_id: str, now: str) -> dict:
    t0 = time.monotonic()
    result = {"status": "failed", "rows": 0, "quarantined": 0, "findings": [], "error": None, "used_fallback": False, "tier": job.tier}

    def raw(filename: str, data: bytes) -> None:
        store.put(f"raw/dt={dt}/job={job.name}/{filename}", data)

    try:
        try:
            offers = job.fetch(raw)
        except Exception as e:
            if not job.fallback:
                raise
            print(f"WARN  {job.name}: primary failed ({type(e).__name__}: {e}); using fallback")
            result["used_fallback"], result["primary_error"] = True, f"{type(e).__name__}: {e}"
            offers = job.fallback(raw)

        rows = [o.to_dict() for o in collapse_regions(offers)]
        valid, bad = quality.split_invalid(rows)
        in_b = [r for r in valid if in_bounds(r["gpu_model"], r["price_per_gpu_hour_usd"])]
        out_b = [r for r in valid if r not in in_b]
        quarantined = bad + out_b

        recs = [lake.to_record(r, dt=dt, run_id=run_id, observed_at=now, job=job.name) for r in in_b]
        findings = quality.run_checks(
            in_b, quarantined, min_rows=job.min_rows,
            prev_rows=_prev_rows(store, job.name, dt),
            rowcount_history=_rowcount_history(store, job.name, dt))
        result.update(rows=len(in_b), quarantined=len(quarantined), findings=[x.to_dict() for x in findings],
                      status=quality.status_of(findings))
        if quarantined:
            store.put(f"quarantine/dt={dt}/job={job.name}.json", json.dumps(quarantined, indent=1, default=str).encode())
        if result["status"] != "failed":
            store.put(lake.offers_key(dt, job.name), lake.write_parquet(recs))
    except Exception as e:
        traceback.print_exc()
        result["error"] = f"{type(e).__name__}: {e}"
    result["seconds"] = round(time.monotonic() - t0, 1)
    return result


def build_latest(store: Store, jobs: dict[str, dict], dt: str, now: str) -> dict:
    """Website-facing snapshot. Failed jobs carry their last good rows forward, flagged stale."""
    rows, meta_jobs = [], []
    for name, res in sorted(jobs.items()):
        use_dt, stale = dt, False
        if res["status"] == "failed":
            dates = lake.previous_offer_dates(store.list("offers/"), name, dt)
            use_dt, stale = (dates[0] if dates else None), True
        blob = store.get(lake.offers_key(use_dt, name)) if use_dt else None
        recs = lake.read_parquet(blob) if blob else []
        for r in recs:
            r["regions"] = json.loads(r.pop("regions_json") or "{}")
            r["region_count"] = len(r["regions"])
            r["stale"] = stale
        rows += recs
        meta_jobs.append({"job": name, "status": res["status"], "rows": len(recs), "stale": stale,
                          "data_date": use_dt, "error": res["error"]})
    rows.sort(key=lambda r: (r["provider"], r["gpu_model"], r["price_per_gpu_hour_usd"]))
    on_demand = [r for r in rows if r["pricing"] == "on_demand"]
    alt = [r for r in rows if r["pricing"] != "on_demand"]
    meta = {"generated_at_utc": now, "dt": dt, "rows": len(on_demand), "alt_pricing_rows": len(alt),
            "providers": sorted({r["provider"] for r in on_demand}),
            "stale_jobs": [j["job"] for j in meta_jobs if j["stale"]], "jobs": meta_jobs}
    dump = lambda o: json.dumps(o, ensure_ascii=False, default=str).encode()
    store.put("latest/all.json", dump(on_demand))
    store.put("latest/alt_pricing.json", dump(alt))
    store.put("latest/meta.json", json.dumps(meta, indent=2).encode())
    return meta


def history_rows(store: Store, dt: str) -> list[dict]:
    """On-demand, non-stale rows observed on dt, in the website shape. Legacy-import rows are
    dropped when a real job also ran that day so nothing is counted twice."""
    keys = store.list(f"offers/dt={dt}/")
    if any("job=legacy" not in k for k in keys):
        keys = [k for k in keys if "job=legacy" not in k]
    rows = []
    for k in keys:
        for r in lake.read_parquet(store.get(k)):
            if r["pricing"] != "on_demand":
                continue
            r["regions"] = json.loads(r.pop("regions_json") or "{}")
            r["region_count"] = len(r["regions"])
            rows.append(r)
    rows.sort(key=lambda r: (r["provider"], r["gpu_model"], r["price_per_gpu_hour_usd"]))
    return rows


TREND_EXCLUDE = {("legacy", "runpod")}  # legacy RunPod came from gpuhunt and flips between community and secure tiers
TREND_NOTES = [
    {"provider": "runpod", "dt": "2026-11-21", "note": "History before this date is excluded: the old catalog mixed community and secure prices and flipped day to day."},
    {"provider": "verda", "dt": "2026-11-21", "note": "Source switched from the gpuhunt catalog to Verda's own API. Verda uses dynamic pricing, so treat the step as a source break, not a market move."},
]


def trend_rows(store: Store, dt: str) -> list[dict]:
    """Compact per (provider, gpu_model, tier) summary for one day: cheapest and median per-GPU price."""
    import statistics
    keys = store.list(f"offers/dt={dt}/")
    if any("job=legacy" not in k for k in keys):
        keys = [k for k in keys if "job=legacy" not in k]
    groups: dict[tuple, list[float]] = {}
    for k in keys:
        job = k.rsplit("job=", 1)[1].removesuffix(".parquet")
        for r in lake.read_parquet(store.get(k)):
            if (job, r["provider"]) in TREND_EXCLUDE:
                continue
            groups.setdefault((r["provider"], r["gpu_model"], r["pricing"]), []).append(r["price_per_gpu_hour_usd"])
    return [{"dt": dt, "p": p, "g": g, "t": t, "min": round(min(v), 4), "med": round(statistics.median(v), 4), "n": len(v)}
            for (p, g, t), v in sorted(groups.items())]


def rebuild_trends(store: Store) -> int:
    rows: list[dict] = []
    for k in store.list("published/trends/days/"):
        rows += json.loads(store.get(k))
    out = {"rows": rows, "notes": TREND_NOTES, "days": sorted({r["dt"] for r in rows})}
    store.put("published/trends/daily.json", json.dumps(out, separators=(",", ":")).encode())
    return len(rows)


def publish_history(store: Store, dt: str, *, rebuild: bool = True) -> int:
    """Write published/history/<dt>/all.json, the per-day file the dashboard's price-history chart reads."""
    rows = history_rows(store, dt)
    if rows:
        store.put(f"published/history/{dt}/all.json", json.dumps(rows, ensure_ascii=False, default=str).encode())
    tr = trend_rows(store, dt)
    if tr:
        store.put(f"published/trends/days/{dt}.json", json.dumps(tr, separators=(",", ":")).encode())
        if rebuild:
            rebuild_trends(store)
    return len(rows)


def ingest(store: Store, *, only: list[str] | None = None, dt: str | None = None) -> dict:
    now_dt = datetime.now(timezone.utc)
    dt = dt or now_dt.strftime("%Y-%m-%d")
    now = now_dt.isoformat(timespec="seconds")
    run_id = now_dt.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
    jobs = registry.build()
    if only:
        unknown = set(only) - set(jobs)
        if unknown:
            raise SystemExit(f"unknown jobs: {sorted(unknown)}; available: {sorted(jobs)}")
        jobs = {k: v for k, v in jobs.items() if k in only}

    results = {}
    for name, job in jobs.items():
        res = run_job(job, store, dt=dt, run_id=run_id, now=now)
        results[name] = res
        warns = [x["check"] for x in res["findings"] if x["severity"] == "warn"]
        fails = [x["check"] for x in res["findings"] if x["severity"] == "fail"]
        print(f"{res['status'].upper():6s} {name}: {res['rows']} rows, {res['quarantined']} quarantined"
              + (f", FAIL {fails}" if fails else "") + (f", warn {warns}" if warns else "")
              + (f", error: {res['error']}" if res["error"] else ""))

    manifest = {"run_id": run_id, "dt": dt, "started_at": now, "git_sha": _git_sha(), "schema_version": lake.SCHEMA_VERSION,
                "partial": bool(only), "jobs": results,
                "summary": {s: sum(1 for r in results.values() if r["status"] == s) for s in ("ok", "warn", "failed")}}
    store.put(f"runs/dt={dt}/{run_id}.json", json.dumps(manifest, indent=2).encode())
    if not only:
        meta = build_latest(store, results, dt, now)
        print(f"latest: {meta['rows']} on-demand rows, {meta['alt_pricing_rows']} alt-pricing, stale jobs: {meta['stale_jobs']}")
    publish_history(store, dt)  # also after --only runs: the day's file reflects all offers written so far
    return manifest
