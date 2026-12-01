"""CloudGPU public JSON feed (no auth): https://cloudgpu.app/gpu-prices.json

Feed idea and field list from CloudGPU's PR #7 on the original repo (cloudgpuapp); the parsing rules below are ours.

Semantics (confirmed against https://cloudgpu.app/pricing, "billed card by card", not yet by the vendor):
`usd_per_hour` is the price of ONE GPU even when `gpu_count` > 1 (2x B200 CC is 13.30 against 13.07 for one B200,
and an 8x row at 8.97 would be below any market price if it were a node total). So price_per_gpu = usd_per_hour
and the instance price is that times `gpu_count`. If the vendor says otherwise, change `_PRICE_IS_PER_GPU`.

Rules: names ending in "Spot" are spot offers (the feed has no field for it); " CC" (confidential-compute variants)
is dropped from the model name; a trailing memory suffix such as "80G" is dropped only for non-RTX cards whose
remaining name is canonical, so modified cards like "RTX 4090 48G" never merge into the stock card.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer, canonical_model, is_gpu_name, _MODELS
from gpuprice.sources import _html as h

URL = "https://cloudgpu.app/gpu-prices.json"
DEPLOY_URL = "https://cloudgpu.app/deploy"
_PRICE_IS_PER_GPU = True
_KNOWN = set(_MODELS.values())
_SPOT = re.compile(r"\s+spot$", re.I)
_CC = re.compile(r"\s+CC\b", re.I)
_MEM = re.compile(r"\s+\d+\s?G(B)?$", re.I)


def _model(raw: str, vram) -> tuple[str, bool]:
    spot = bool(_SPOT.search(raw))
    name = re.sub(r"^nvidia\s+", "", _CC.sub("", _SPOT.sub("", raw)).strip(), flags=re.I)
    if name.upper() == "RTX PRO 6000 96G":  # 96 GB is the stock card, not a variant
        return "RTX PRO 6000", spot
    if not name.upper().startswith("RTX"):
        stripped = _MEM.sub("", name)
        if stripped != name:
            model = canonical_model(stripped, vram)
            if model in _KNOWN or re.fullmatch(r"(A100|V100) \d+GB", model):
                return model, spot
    return canonical_model(name, vram), spot


def parse(payload: dict) -> list[Offer]:
    if payload.get("currency") not in (None, "USD"):
        raise h.LayoutChanged(f"unexpected currency {payload.get('currency')!r}")
    items = payload.get("gpus")
    if not isinstance(items, list):
        raise h.LayoutChanged("feed has no 'gpus' list")
    deploy_url = payload.get("deploy_page") or DEPLOY_URL
    offers = []
    for it in items:
        raw = (it.get("gpu") or "").strip()
        count, price = it.get("gpu_count"), it.get("usd_per_hour")
        if not is_gpu_name(raw) or not isinstance(count, int) or count < 1:
            continue
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price <= 0:
            continue
        vram = it.get("vram_gb")
        model, spot = _model(raw, vram)
        per_gpu = price if _PRICE_IS_PER_GPU else price / count
        stock = it.get("in_stock")
        offers.append(Offer(
            provider="cloudgpu", instance_type=str(it.get("id") or raw), gpu_model=model, gpu_count=count,
            price_per_gpu_hour_usd=round(per_gpu, 4), instance_price_usd_per_hour=round(per_gpu * count, 4),
            vram_gb=float(vram) if vram else None, deploy_url=deploy_url, source="cloudgpu-json",
            pricing="spot" if spot else "on_demand",
            availability="in_stock" if stock is True else "out_of_stock" if stock is False else None,
        ))
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("cloudgpu.json", resp.content)
    return parse(resp.json())
