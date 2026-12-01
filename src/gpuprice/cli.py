"""gpup: command line for ingestion, source checks and legacy import."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone

from gpuprice import ingest as ingest_mod, legacy, registry
from gpuprice.storage import from_env


def _daterange(a: str, b: str):
    d, end = date.fromisoformat(a), date.fromisoformat(b)
    while d <= end:
        yield d.isoformat()
        d += timedelta(days=1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gpup")
    ap.add_argument("--storage", choices=["local", "s3", "r2"], help="default: $GPUP_STORAGE or local")
    ap.add_argument("--local-dir", help="local lake directory (default: $GPUP_LOCAL_DIR or ./lake)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ingest", help="fetch all sources, run quality gates, write to the lake")
    p.add_argument("--only", nargs="+", help="run only these jobs (does not rebuild latest/)")
    p.add_argument("--date", help="partition date YYYY-MM-DD (default: today UTC)")
    p.add_argument("--strict", action="store_true", help="exit 1 if any job failed")

    sub.add_parser("jobs", help="list registered jobs")

    p = sub.add_parser("freshness", help="exit 1 if latest/meta.json is older than --max-age-hours or has stale jobs")
    p.add_argument("--max-age-hours", type=float, default=30)

    p = sub.add_parser("backfill-legacy", help="import old history/<date>/all.json snapshots")
    p.add_argument("--from-date", required=True)
    p.add_argument("--to-date", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--legacy-dir", help="local mirror, e.g. from `aws s3 sync s3://bucket/history ./legacy`")
    g.add_argument("--legacy-prefix", help="read from the configured store, e.g. history")

    p = sub.add_parser("publish-history", help="(re)build published/history/<date>/all.json for the dashboard")
    p.add_argument("--from-date", required=True)
    p.add_argument("--to-date", required=True)

    args = ap.parse_args(argv)

    if args.cmd == "jobs":
        for j in registry.build().values():
            print(f"{j.name:22s} tier={j.tier:10s} min_rows={j.min_rows:3d}" + ("  fallback=yes" if j.fallback else ""))
        return 0

    store = from_env(args.storage, args.local_dir)
    if args.cmd == "freshness":
        blob = store.get("latest/meta.json")
        if blob is None:
            print("FAIL: latest/meta.json missing")
            return 1
        meta = json.loads(blob)
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(meta["generated_at_utc"])).total_seconds() / 3600
        print(f"latest generated {age:.1f}h ago, {meta['rows']} rows, stale jobs: {meta['stale_jobs']}")
        return 1 if age > args.max_age_hours else 0
    if args.cmd == "ingest":
        m = ingest_mod.ingest(store, only=args.only, dt=args.date)
        print(json.dumps(m["summary"]))
        return 1 if args.strict and m["summary"]["failed"] else 0

    if args.cmd == "publish-history":
        total = days = 0
        for dt in _daterange(args.from_date, args.to_date):
            n = ingest_mod.publish_history(store, dt, rebuild=False)
            days += bool(n)
            total += n
        ingest_mod.rebuild_trends(store)
        print(json.dumps({"days_published": days, "rows": total}))
        return 0
    if args.cmd == "backfill-legacy":
        if args.legacy_dir:
            from pathlib import Path
            loader = lambda dt: (Path(args.legacy_dir) / dt / "all.json").read_bytes() if (Path(args.legacy_dir) / dt / "all.json").is_file() else None
        else:
            loader = lambda dt: store.get(f"{args.legacy_prefix.strip('/')}/{dt}/all.json")
        counts: dict[str, int] = {}
        rows = skipped = 0
        for dt in _daterange(args.from_date, args.to_date):
            r = legacy.import_day(store, dt, loader)
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            rows += r.get("rows", 0)
            skipped += r.get("skipped", 0) if r["status"] != "archived_v0" else 0
            if r["status"] != "missing":
                print(r)
        print(json.dumps({"days": counts, "rows_imported": rows, "rows_skipped_invalid": skipped}))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
