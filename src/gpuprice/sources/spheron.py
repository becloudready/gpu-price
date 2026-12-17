"""Spheron public pricing page (no auth, HTML): marketplace snapshot, cheapest live rate per GPU model.

Spheron aggregates inventory from several upstream providers, so each row is the CHEAPEST live
per-GPU rate for that model, not a fixed list price (hence tier "aggregator"). Row tokens:
rank, model, architecture, "N GB", RAM, "GB RAM", "N vCPUs", NVMe, "GB NVMe", "$on-demand", "/hr",
then optionally "Spot", "$spot", "-N%" or "Last known", date; then "View". Prices are per GPU.
Rows with "Last known" have no live capacity: kept as out_of_stock. "Reserve" rows are unpriced.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.spheron.network/pricing"


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    start = h.find(t, "Live marketplace rates")
    offers, seen = [], set()
    for i in range(start, len(t) - 12):
        if not re.fullmatch(r"\d{2}", t[i]) or not re.fullmatch(r"\d+ ?GB", t[i + 3]):
            continue
        end = next((j for j in range(i + 4, min(i + 24, len(t))) if t[j].startswith("View ")), None)
        if end is None:
            continue
        row = t[i:end]
        name, vram = t[i + 1], h.num(t[i + 3])
        on_demand = next((h.money(x) for x in row if h.money(x)), None)
        if not on_demand or name in seen:
            continue                                   # "Reserve" rows are unpriced
        seen.add(name)
        stale = "Last known" in row
        spot = next((h.money(row[k + 1]) for k, x in enumerate(row) if x == "Spot" and k + 1 < len(row)), None)
        model, vram = h.model_and_vram(name, vram)
        vcpus = next((h.num(x) for x in row if re.fullmatch(r"\d+ vCPUs", x)), None)
        ram = next((h.num(x) for x in row if re.fullmatch(r"\d+ GB RAM", x)), None)
        for pricing, price in (("on_demand", on_demand), ("spot", None if stale else spot)):
            if price:
                offers.append(Offer(
                    provider="spheron", instance_type=f"{name} x1", gpu_model=model, gpu_count=1,
                    price_per_gpu_hour_usd=price, instance_price_usd_per_hour=price,
                    vram_gb=vram, vcpus=vcpus, system_ram_gb=ram, deploy_url=URL, source="spheron-html", pricing=pricing,
                    availability="out_of_stock" if stale else "in_stock"))
    if not offers:
        raise h.LayoutChanged("no priced rows after 'Live marketplace rates'")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("spheron.html", resp.content)
    return parse(h.decode(resp))
