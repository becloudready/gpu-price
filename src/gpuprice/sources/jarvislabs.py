"""Jarvis Labs public pricing page (no auth, HTML): per-instance on-demand and spot prices.

Rows: name, vram, "GB", vCPUs, RAM, "GB", $on-demand, -N%, $spot. The page default is the
1-GPU instance; the table is repeated as mobile cards, so parsing stops at the first repeat.
"""

from __future__ import annotations

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://jarvislabs.ai/pricing"


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    start = h.find(t, "On-demand / hr")
    offers, seen = [], set()
    for i in range(start, len(t) - 9):
        if not t[i].startswith("NVIDIA ") or t[i + 2] != "GB" or t[i + 5] != "GB":
            continue
        name = t[i]
        if name in seen:
            break
        seen.add(name)
        vram, vcpus, ram = h.num(t[i + 1]), h.num(t[i + 3]), h.num(t[i + 4])
        model, vram = h.model_and_vram(name, vram)
        for pricing, price in (("on_demand", h.money(t[i + 6])), ("spot", h.money(t[i + 8]))):
            if price:
                offers.append(Offer(
                    provider="jarvislabs", instance_type=f"{name} x1", gpu_model=model, gpu_count=1,
                    price_per_gpu_hour_usd=price, instance_price_usd_per_hour=price,
                    vram_gb=vram, vcpus=vcpus, system_ram_gb=ram, deploy_url=URL, source="jarvislabs-html", pricing=pricing))
    if not offers:
        raise h.LayoutChanged("no instance rows after 'On-demand / hr'")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("jarvislabs.html", resp.content)
    return parse(h.decode(resp))
