"""Verda (formerly DataCrunch) public instance-types API (no auth).

Prices are per instance per hour, with per-location on-demand and spot prices. CPU-only
node types (0 GPUs) are skipped. Confidential-computing variants (" CC") stay separate
SKUs through their instance_type but share the base GPU model name.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer, canonical_model

URL = "https://api.verda.com/v1/instance-types"


def _f(x):
    try:
        return float(x) if x not in (None, "") else None
    except (TypeError, ValueError):
        return None


def parse(payload: list[dict]) -> list[Offer]:
    offers = []
    for t in payload:
        count = int((t.get("gpu") or {}).get("number_of_gpus") or 0)
        if count < 1:
            continue
        total_vram = _f((t.get("gpu_memory") or {}).get("size_in_gigabytes"))
        vram = round(total_vram / count, 1) if total_vram else None
        base = re.sub(r"^RTX (A\d{4})$", r"\1", t["model"].replace("Tesla", "").replace(" CC", "").strip())
        model = canonical_model(base, vram)
        for pricing, key in (("on_demand", "price_per_hour"), ("spot", "spot_price")):
            per_loc = {}
            for loc in t.get("location_prices") or []:
                p = _f(loc.get(key))
                if p:
                    per_loc[loc["location_code"]] = round(p / count, 4)
            headline = _f(t.get(key))
            if not per_loc and headline:
                per_loc = {"": round(headline / count, 4)}
            if not per_loc:
                continue
            region = min(per_loc, key=per_loc.get)
            per_gpu = per_loc[region]
            offers.append(Offer(
                provider="verda",
                instance_type=t["instance_type"],
                gpu_model=model,
                gpu_count=count,
                price_per_gpu_hour_usd=per_gpu,
                instance_price_usd_per_hour=round(per_gpu * count, 4),
                region=region or None,
                regions={k: v for k, v in per_loc.items() if k},
                vram_gb=vram,
                vcpus=_f((t.get("cpu") or {}).get("number_of_cores")),
                system_ram_gb=_f((t.get("memory") or {}).get("size_in_gigabytes")),
                source="verda-api",
                pricing=pricing,
            ))
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("verda.json", resp.content)
    return parse(resp.json())
