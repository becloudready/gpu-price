"""Keeps the contributor template honest: it must produce rows the quality gates accept."""
from gpuprice import quality
from gpuprice.sources import _template


def test_template_output_passes_the_row_contract():
    offers = _template.parse({"gpus": [
        {"id": "a", "gpu": "H100", "gpu_count": 8, "usd_per_gpu_hour": 2.5, "vram_gb": 80, "in_stock": True},
        {"id": "b", "gpu": "H100", "gpu_count": 1, "usd_per_gpu_hour": 1.9, "vram_gb": 80, "spot": True},
        {"id": "c", "gpu": "H100", "gpu_count": 1, "usd_per_gpu_hour": None},
    ]})
    rows = [o.to_dict() for o in offers]
    good, bad = quality.split_invalid(rows)
    assert len(good) == 2 and not bad
    assert good[0]["instance_price_usd_per_hour"] == good[0]["price_per_gpu_hour_usd"] * good[0]["gpu_count"]
    assert {r["pricing"] for r in good} == {"on_demand", "spot"}
