"""Together AI public pricing page (no auth, HTML): the "GPU Clusters" table.

Columns: Preemptible, On-Demand (pay as you go), then reserved tiers; "Checking..." cells are
live capacity probes and are ignored, "-" means not offered. The earlier "Dedicated Inference"
table is a different (inference) product with higher prices and is deliberately not used.
Rows are HGX nodes, so gpu_count is 8; NVL72 racks are 72 GPUs.
"""

from __future__ import annotations

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.together.ai/pricing"
_NODE_GPUS = {"HGX": 8, "NVL72": 72}


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    start = h.find(t, "Preemptible")
    end = next((i for i in range(start, len(t)) if t[i].startswith("Capacity is checked live")), len(t))
    offers, i = [], start
    while i < end - 1:
        if t[i] == "NVIDIA" and t[i + 1].split()[0] in ("HGX", "GB200", "GB300"):
            name = t[i + 1]
            j = i + 2
            cells = []
            while j < end and t[j] != "Request Capacity":
                if t[j] != "Checking…" and t[j] != "NVIDIA":
                    cells.append(t[j])
                j += 1
            kind = "NVL72" if "NVL72" in name else "HGX"
            count = _NODE_GPUS[kind]
            model, vram = h.model_and_vram(name)
            for pricing, cell in (("spot", cells[0] if cells else None), ("on_demand", cells[1] if len(cells) > 1 else None)):
                price = h.money(cell)
                if price:
                    offers.append(Offer(
                        provider="together", instance_type=f"{name} cluster", gpu_model=model, gpu_count=count,
                        price_per_gpu_hour_usd=price, instance_price_usd_per_hour=round(price * count, 2),
                        vram_gb=vram, deploy_url=URL, source="together-html", pricing=pricing))
            i = j
        else:
            i += 1
    if not offers:
        raise h.LayoutChanged("GPU Clusters table parsed to zero priced rows")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("together.html", resp.content)
    return parse(h.decode(resp))
