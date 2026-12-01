"""Koyeb public pricing page (no auth, HTML): GPU instance types.

Rows: "[<n>x ]<model>", "$<price> /hr" (whole instance), "vCPU", n, "RAM", "<n>GB", "Disk", "<n>GB".
The page does not state GPU memory, so it is only set where the SKU fixes it (see
_html.KNOWN_VRAM_GB). Plain "A100" is left without a memory variant rather than guessed.
"""

from __future__ import annotations

import re

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.koyeb.com/pricing"
_BADGES = {"Popular", "New", "Best value", "Recommended"}
_NAME = re.compile(r"^(?:(\d+)x )?([A-Za-z0-9][A-Za-z0-9 \-]*)$")


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    offers, seen = [], set()
    for i in range(len(t) - 8):
        if not (t[i + 1].endswith("/hr") and t[i + 2] == "vCPU" and t[i + 4] == "RAM" and t[i + 6] == "Disk"):
            continue
        label = t[i - 1] if t[i] in _BADGES and i else t[i]     # "Popular" badge sits between name and price
        m, price = _NAME.match(label), h.money(t[i + 1])
        if not m or not price:
            continue
        count, name = int(m.group(1) or 1), m.group(2)
        if (count, name) in seen:
            continue
        seen.add((count, name))
        model, vram = h.model_and_vram(name)
        disk = h.gb(t[i + 7])
        offers.append(Offer(
            provider="koyeb", instance_type=label, gpu_model=model, gpu_count=count,
            price_per_gpu_hour_usd=round(price / count, 4), instance_price_usd_per_hour=round(price, 2),
            vram_gb=vram, vcpus=h.num(t[i + 3]), system_ram_gb=h.gb(t[i + 5]),
            local_storage_tb=round(disk / 1000, 3) if disk else None, deploy_url=URL, source="koyeb-html"))
    if not offers:
        raise h.LayoutChanged("no '<gpu> | $x /hr | vCPU | n | RAM | ...' rows")
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("koyeb.html", resp.content)
    return parse(h.decode(resp))
