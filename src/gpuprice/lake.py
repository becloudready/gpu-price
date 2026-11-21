"""Lake layout and Parquet/JSON IO.

  raw/dt=D/job=J/<file>                 untouched upstream responses
  offers/dt=D/job=J.parquet             validated observations (one file per job per day)
  quarantine/dt=D/job=J.json            rows that failed bounds checks
  runs/dt=D/<run_id>.json               run manifest: per-job status, counts, findings
  latest/{all.json,alt_pricing.json,meta.json}   website-facing snapshot (stale carry-forward)

An observation is what a source said on a given day. A failed job leaves a gap in
offers/ (the truth); only latest/ carries stale rows forward, flagged as stale.
"""

from __future__ import annotations

import io
import json
import re

import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA_VERSION = 1

ARROW_SCHEMA = pa.schema([
    ("dt", pa.string()), ("run_id", pa.string()), ("observed_at", pa.string()), ("job", pa.string()),
    ("sku_key", pa.string()), ("provider", pa.string()), ("instance_type", pa.string()),
    ("gpu_model", pa.string()), ("gpu_count", pa.int32()),
    ("price_per_gpu_hour_usd", pa.float64()), ("instance_price_usd_per_hour", pa.float64()),
    ("pricing", pa.string()), ("currency", pa.string()), ("availability", pa.string()),
    ("region", pa.string()), ("regions_json", pa.string()),
    ("vram_gb", pa.float64()), ("vcpus", pa.float64()), ("system_ram_gb", pa.float64()),
    ("local_storage_tb", pa.float64()), ("deploy_url", pa.string()), ("source", pa.string()),
    ("schema_version", pa.int32()),
])


def sku_key(o: dict) -> str:
    """Stable identity of an offer across days (region excluded: regions are collapsed)."""
    return "|".join(str(o.get(k)) for k in ("provider", "instance_type", "gpu_model", "gpu_count", "pricing"))


def to_record(o: dict, *, dt: str, run_id: str, observed_at: str, job: str) -> dict:
    return {
        "dt": dt, "run_id": run_id, "observed_at": observed_at, "job": job, "sku_key": sku_key(o),
        "provider": o["provider"], "instance_type": o["instance_type"], "gpu_model": o["gpu_model"],
        "gpu_count": int(o["gpu_count"]),
        "price_per_gpu_hour_usd": float(o["price_per_gpu_hour_usd"]),
        "instance_price_usd_per_hour": float(o["instance_price_usd_per_hour"]),
        "pricing": o.get("pricing") or "on_demand", "currency": o.get("currency") or "USD",
        "availability": o.get("availability"), "region": o.get("region"),
        "regions_json": json.dumps(o.get("regions") or {}, sort_keys=True),
        "vram_gb": o.get("vram_gb"), "vcpus": o.get("vcpus"), "system_ram_gb": o.get("system_ram_gb"),
        "local_storage_tb": o.get("local_storage_tb"), "deploy_url": o.get("deploy_url"),
        "source": o.get("source") or "", "schema_version": SCHEMA_VERSION,
    }


def write_parquet(records: list[dict]) -> bytes:
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(records, schema=ARROW_SCHEMA), buf, compression="zstd")
    return buf.getvalue()


def read_parquet(data: bytes) -> list[dict]:
    return pq.read_table(io.BytesIO(data)).to_pylist()


def offers_key(dt: str, job: str) -> str:
    return f"offers/dt={dt}/job={job}.parquet"


def previous_offer_dates(keys: list[str], job: str, before: str) -> list[str]:
    """Dates (descending) that have an offers partition for `job`, strictly before `before`."""
    pat = re.compile(rf"^offers/dt=(\d{{4}}-\d{{2}}-\d{{2}})/job={re.escape(job)}\.parquet$")
    return sorted((m.group(1) for k in keys if (m := pat.match(k)) and m.group(1) < before), reverse=True)
