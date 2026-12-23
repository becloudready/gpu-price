"""Civo public pricing page (no auth, HTML): on-demand GPU sizes.

Rows: "<n> x NVIDIA <model> [- <vram>GB]", RAM, vCPU, storage and "NVMe" (two cells until Dec 2026, then one
"200GB NVMe" cell; both are accepted), transfer ("FREE"),
then the on-demand $/hr for the whole instance, then commitment prices (ignored). Rows
without an on-demand price are skipped. The commitment tables repeat sizes; first wins.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.civo.com/pricing"
_ROW = re.compile(r"^(\d+) x NVIDIA (.+?)(?: - (\d+)GB.*)?$")


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    offers, seen = [], set()
    for i, tok in enumerate(t):
        m = _ROW.match(tok)
        if not m:
            continue
        count, raw_model, vram = int(m.group(1)), m.group(2), float(m.group(3)) if m.group(3) else None
        window = t[i:i + 14]
        k = next((j for j, x in enumerate(window) if x == "NVMe" or x.endswith(" NVMe")), None)
        if k is None:
            continue
        price = h.money(window[k + 2]) if len(window) > k + 2 else None   # after the transfer cell
        if not price or window[k + 3 if len(window) > k + 3 else k] != "per hour":
            continue
        model, vram = h.model_and_vram(raw_model, vram)
        key = (count, model, vram)
        if key in seen:
            continue
        seen.add(key)
        storage_gb = h.gb(window[k - 1] if window[k] == "NVMe" else window[k])
        offers.append(Offer(
            provider="civo", instance_type=tok, gpu_model=model, gpu_count=count,
            price_per_gpu_hour_usd=round(price / count, 4), instance_price_usd_per_hour=round(price, 2),
            vram_gb=vram, vcpus=h.num(window[2]), system_ram_gb=h.gb(window[1]),
            local_storage_tb=round(storage_gb / 1000, 3) if storage_gb else None,
            deploy_url=URL, source="civo-html"))
    if not offers:
        raise h.LayoutChanged("no '<n> x NVIDIA ...' rows with an on-demand price")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("civo.html", resp.content)
    return parse(h.decode(resp))
