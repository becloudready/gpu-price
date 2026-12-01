"""RunPod public GraphQL (no auth): per-GPU prices for the secure and community clouds.

Prices are per GPU-hour and scale linearly with GPU count, so one row per GPU type is
emitted (gpu_count=1). A price of 0 or a cloud flag of false means that tier is not
offered for the GPU. MIG slices and the "unknown" placeholder are dropped.

pricing: secure cloud -> "on_demand", community cloud -> "community", spot -> "spot".
Stock status (Low/Medium/High) is only published for the cheapest tier, so it is attached
to the row whose price equals that tier's price.
"""

from __future__ import annotations

import re

import requests

from gpuprice import http
from gpuprice.schema import Offer, canonical_model

URL = "https://api.runpod.io/graphql"
DEPLOY_URL = "https://www.runpod.io/console/deploy"
QUERY = """{ gpuTypes { id displayName memoryInGb secureCloud communityCloud
  securePrice communityPrice secureSpotPrice communitySpotPrice
  lowestPrice(input: {gpuCount: 1}) { uninterruptablePrice stockStatus } } }"""

_STRIP = re.compile(
    r"\b(NVIDIA|AMD Instinct|Tesla|GeForce|Generation|Blackwell|Server Edition|Workstation Edition|"
    r"OAM|PCIe|PCIE|SXM\d*|HBM\d+|AC|\d+GB)\b", re.I)


def model_name(gpu_id: str, vram_gb: float | None) -> str:
    cleaned = gpu_id.replace("-", " ")
    wk = "workstation" in cleaned.lower() and "max" not in cleaned.lower()
    cleaned = re.sub(r"\s+", " ", _STRIP.sub(" ", cleaned)).strip()
    cleaned = re.sub(r"^RTX (A\d{4})$", r"\1", cleaned)
    if cleaned == "MI350":
        cleaned = "MI350X"
    if wk:
        cleaned += " WK"
    return canonical_model(cleaned, vram_gb)


def parse(payload: dict) -> list[Offer]:
    offers = []
    for g in payload["data"]["gpuTypes"]:
        gid = g["id"]
        if gid == "unknown" or "MIG" in gid or not g.get("memoryInGb"):
            continue
        vram = float(g["memoryInGb"])
        model = model_name(gid, vram)
        low = g.get("lowestPrice") or {}
        stock = {"low": "in_stock", "medium": "in_stock", "high": "in_stock"}.get((low.get("stockStatus") or "").lower())
        tiers = [
            ("secure", g.get("secureCloud"), g.get("securePrice"), "on_demand"),
            ("community", g.get("communityCloud"), g.get("communityPrice"), "community"),
            ("secure-spot", g.get("secureCloud"), g.get("secureSpotPrice"), "spot"),
            ("community-spot", g.get("communityCloud"), g.get("communitySpotPrice"), "spot"),
        ]
        for tier, offered, price, pricing in tiers:
            if not offered or not price or price <= 0:
                continue
            offers.append(Offer(
                provider="runpod",
                instance_type=f"{gid} ({tier})",
                gpu_model=model,
                gpu_count=1,
                price_per_gpu_hour_usd=round(price, 4),
                instance_price_usd_per_hour=round(price, 4),
                vram_gb=vram,
                deploy_url=DEPLOY_URL,
                source="runpod-graphql",
                availability=stock if low.get("uninterruptablePrice") == price else None,
                pricing=pricing,
            ))
    return offers


def fetch(raw) -> list[Offer]:
    # POST, so it cannot use http.get; same retry/UA conventions.
    resp = requests.post(URL, json={"query": QUERY}, headers={"User-Agent": http.USER_AGENT}, timeout=60)
    resp.raise_for_status()
    raw("runpod.json", resp.content)
    payload = resp.json()
    if payload.get("errors"):
        raise RuntimeError(f"RunPod GraphQL errors: {payload['errors'][:1]}")
    return parse(payload)
