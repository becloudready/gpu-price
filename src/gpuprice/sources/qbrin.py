"""Qbrin Cloud public pricing page (no auth, HTML): indicative per-GPU-hour rates, Saver and Reliable tiers.

The "Rate card" table lists GPU, memory, Saver, Reliable, then a hyperscaler reference ("Not published", or
"AWS $x · Azure $y" on the H100 row) that is ignored. Prices are per ONE GPU-hour, billed per minute, in USD
(the page also has an EUR, GBP and INR toggle; USD is the default text).
Saver is interruptible capacity ("Spot GPU capacity" on the page), so it is pricing="spot". Reliable is the
non-interruptible tier, so pricing="on_demand". The page calls every rate "Indicative" and says exact prices are
shown in the console before launch, and it has a waitlist button: treat these as published list estimates.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://qbrin.cloud/pricing"
TIERS = (("Saver", "spot"), ("Reliable", "on_demand"))


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    start = h.find(t, "H100 reference rates")
    offers, seen = [], set()
    for i in range(start + 1, len(t) - 4):
        if not re.fullmatch(r"\d+ ?GB", t[i + 1]) or h.money(t[i + 2]) is None or h.money(t[i + 3]) is None:
            continue
        name, vram = t[i], h.num(t[i + 1])
        if name in seen:
            continue
        seen.add(name)
        model, vram = h.model_and_vram(name, vram)
        for (tier, pricing), price in zip(TIERS, (h.money(t[i + 2]), h.money(t[i + 3]))):
            if price:
                offers.append(Offer(
                    provider="qbrin", instance_type=f"{name} {tier} x1", gpu_model=model, gpu_count=1,
                    price_per_gpu_hour_usd=price, instance_price_usd_per_hour=price, vram_gb=vram,
                    deploy_url=URL, source="qbrin-html", pricing=pricing))
    if not offers:
        raise h.LayoutChanged("no GPU rows after 'H100 reference rates'")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("qbrin.html", resp.content)
    return parse(h.decode(resp))
