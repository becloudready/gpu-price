"""TEMPLATE for a new provider. Copy to <name>.py, rename, register in registry.py. Not imported by anything.

Document here, in plain words: the feed URL, whether the price is per GPU or per instance (and how you checked),
how spot / reserved / out-of-stock rows are treated. See CONTRIBUTING.md.
"""

from __future__ import annotations

from gpuprice import http
from gpuprice.schema import Offer, canonical_model, is_gpu_name
from gpuprice.sources import _html as h  # for LayoutChanged (and HTML helpers if you parse a page)

URL = "https://example.com/api/prices.json"
DEPLOY_URL = "https://example.com/deploy"


def parse(payload: dict) -> list[Offer]:
    """Pure function: payload in, offers out. No network, so it can be tested with a saved sample."""
    items = payload.get("gpus")
    if not isinstance(items, list):
        raise h.LayoutChanged("feed has no 'gpus' list")  # fail loudly instead of publishing nothing
    offers = []
    for it in items:
        raw_name = (it.get("gpu") or "").strip()
        count, price = it.get("gpu_count"), it.get("usd_per_gpu_hour")
        if not is_gpu_name(raw_name) or not isinstance(count, int) or count < 1:
            continue
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price <= 0:
            continue  # unpriced, "contact sales": skip, never guess
        vram = it.get("vram_gb")
        offers.append(Offer(
            provider="example",                       # lowercase, same as the file name
            instance_type=str(it["id"]),              # provider's SKU id, unique per provider/model/count/pricing
            # Clean provider noise first ("H100 80G" -> "H100") so canonical_model can match; see CONTRIBUTING.md section 5.
            gpu_model=canonical_model(raw_name, vram),
            gpu_count=count,
            price_per_gpu_hour_usd=round(price, 4),   # USD for ONE GPU for ONE hour
            instance_price_usd_per_hour=round(price * count, 4),
            vram_gb=float(vram) if vram else None,
            deploy_url=DEPLOY_URL,
            source="example-json",
            pricing="spot" if it.get("spot") else "on_demand",
            availability="in_stock" if it.get("in_stock") else "out_of_stock",
        ))
    return offers


def fetch(raw) -> list[Offer]:
    resp = http.get(URL)
    raw("example.json", resp.content)  # keep the raw response for re-parsing
    return parse(resp.json())
