"""CoreWeave public pricing page (no auth, HTML).

Each instance card reads: name, "On-Demand Price:", $/hr for the whole instance, "Spot Price:",
$/hr or N/A, ..., then "<n> GPU Count", "<n> VRAM", "<n> vCPUs", "<n> Local Storage (TB)",
"<n> System RAM". Cards are rendered twice on the page; the first wins. Cards without a
published price ("Contact sales") are skipped.
"""

from __future__ import annotations

from gpuprice import http
from gpuprice.schema import Offer
from gpuprice.sources import _html as h

URL = "https://www.coreweave.com/pricing"
_LABELS = {"GPU Count": "count", "VRAM": "vram", "vCPUs": "vcpus", "Local Storage (TB)": "storage_tb", "System RAM": "ram"}


def parse(page: str) -> list[Offer]:
    t = h.tokens(page)
    anchors = [i for i, x in enumerate(t) if x == "On-Demand Price:"]
    if not anchors:
        raise h.LayoutChanged("no 'On-Demand Price:' cards found")
    offers, seen = [], set()
    for i in anchors:
        name = t[i - 1]
        if name in seen:
            continue
        seen.add(name)
        window = t[i:i + 40]
        j_spot = window.index("Spot Price:") if "Spot Price:" in window else None
        od = h.money(window[1]) if len(window) > 1 else None
        spot = h.money(window[j_spot + 1]) if j_spot is not None else None
        f = {key: h.num(window[k - 1]) for k, x in enumerate(window) if (key := _LABELS.get(x)) and k > 0}
        count = int(f["count"]) if f.get("count") else 0
        if not od or count < 1:
            continue
        model, vram = h.model_and_vram(name, f.get("vram"))
        for pricing, price in (("on_demand", od), ("spot", spot)):
            if not price:
                continue
            offers.append(Offer(
                provider="coreweave", instance_type=name, gpu_model=model, gpu_count=count,
                price_per_gpu_hour_usd=round(price / count, 4), instance_price_usd_per_hour=round(price, 2),
                vram_gb=vram, vcpus=f.get("vcpus"), system_ram_gb=f.get("ram"), local_storage_tb=f.get("storage_tb"),
                deploy_url=URL, source="coreweave-html", pricing=pricing))
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("coreweave.html", resp.content)
    return parse(h.decode(resp))
