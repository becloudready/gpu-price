"""Thunder Compute public pricing page (no auth, HTML): the "GPU instance prices" table.

Only Thunder's own table is parsed. The hero comparison ("Lambda $3.79, Runpod $4.39, ...")
lists competitors' marketing numbers and is deliberately ignored. Prices are per GPU-hour
for a 1-GPU instance; vCPUs are the included amount.
"""

from __future__ import annotations

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.thundercompute.com/pricing"


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    start = h.find(t, "GPU instance prices")
    end = next((i for i in range(start, len(t)) if t[i] == "Extra vCPU"), len(t))
    offers = []
    for i in range(start, end - 6):
        if h.gb(t[i + 1]) is None or h.money(t[i + 5]) is None or t[i + 6] != "/hr":
            continue
        name, price = t[i], h.money(t[i + 5])
        model, vram = h.model_and_vram(name, h.gb(t[i + 1]))
        offers.append(Offer(
            provider="thundercompute", instance_type=f"{name} x1", gpu_model=model, gpu_count=1,
            price_per_gpu_hour_usd=price, instance_price_usd_per_hour=price,
            vram_gb=vram, vcpus=h.num(t[i + 2]), deploy_url=URL, source="thundercompute-html"))
    if not offers:
        raise h.LayoutChanged("no rows in the 'GPU instance prices' table")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("thundercompute.html", resp.content)
    return parse(h.decode(resp))
