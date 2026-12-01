"""Tests for sources contributed by Lium (surcyf123) and Runcrate (heydryft)."""
from gpuprice.sources import lium, runcrate


def test_lium_keeps_spot_flagged_and_normalizes_names():
    node = {"gpu_count": 8, "price_per_gpu_hour": 2.0, "price_per_node_hour": 16.0, "available_gpu_count": 8,
            "gpu_memory_gb": 80, "cpu_count": 128, "ram_gb": 2015, "disk_gb": 7000, "tier": "secure",
            "country_code": "US", "rent_url": "https://lium.io/browse-pods/x"}
    rows = lium.parse({"nodes": [
        {**node, "gpu_model": "H100 80GB HBM3"},
        {**node, "gpu_model": "A100-SXM4-80GB"},
        {**node, "gpu_model": "B300 SXM6 PC", "gpu_memory_gb": 268},
        {**node, "gpu_model": "RTX A6000", "gpu_memory_gb": 48},
        {**node, "gpu_model": "RTX 4090", "tier": "spot"},
    ]})
    assert [r.gpu_model for r in rows] == ["H100", "A100 80GB", "B300", "A6000", "RTX 4090"]
    assert [r.pricing for r in rows] == ["on_demand"] * 4 + ["spot"]
    assert rows[0].instance_price_usd_per_hour == 16.0 and rows[0].region == "us" and rows[0].availability == "in_stock"
def test_runcrate_per_gpu_price_skips_unavailable_and_unknown_types():
    def g(t, vram, price, n):
        return {"gpu_type": t, "name": t, "vram": vram, "min_price_hr": price, "available_options": n}
    offers = runcrate.parse({"gpus": [
        g("H200", "141GB", 5.13, 16),
        g("A100_80G", "80GB", 1.73, 15),
        g("A100", "40GB", 1.99, 8),
        g("MI350X", "288GB", 5.72, 0),      # priced but no live offers
        g("H200_nvl", "141GB", 4.67, 4),    # no canonical name
        g("SOMENEWCHIP", "—", 1.56, 2),     # no canonical name
    ]})
    assert [(o.gpu_model, o.price_per_gpu_hour_usd, o.vram_gb) for o in offers] == [
        ("H200", 5.13, 141.0), ("A100 80GB", 1.73, 80.0), ("A100 40GB", 1.99, 40.0), ("H200 NVL", 4.67, 141.0)]
    assert all(o.provider == "runcrate" and o.gpu_count == 1 and o.availability == "in_stock" for o in offers)


# ---- CloudGPU (feed shape from cloudgpuapp's PR #7; parsing rules are ours) ----
import json
from pathlib import Path

import pytest

from gpuprice.schema import in_bounds
from gpuprice.sources import cloudgpu
from gpuprice.sources import _html as h


def _cg(id, gpu, vram, count, price, stock=True):
    return {"id": id, "gpu": gpu, "vram_gb": vram, "gpu_count": count, "usd_per_hour": price, "in_stock": stock}


def test_cloudgpu_spot_cc_names_and_per_gpu_price():
    rows = {o.instance_type: o for o in cloudgpu.parse({"currency": "USD", "gpus": [
        _cg("h100-80g", "H100 80G", 80, 1, 7.15),
        _cg("h100-80g-spot", "H100 80G Spot", 80, 1, 3.30),
        _cg("b200-192g", "B200 192G", 192, 8, 8.97, False),
        _cg("b200-cc-180g", "B200 CC 180G", 180, 2, 13.30),
        _cg("a100-80g", "A100 80G", 80, 1, 1.59),
        _cg("a100-40g", "A100 40G", 40, 1, 0.79),
        _cg("rtx-4090", "RTX 4090", 24, 1, 0.39),
        _cg("rtx-4090-48g", "RTX 4090 48G", 48, 1, 0.69),
        _cg("bad", "RTX 5090", 32, 1, None),
        _cg("zero", "RTX 5090", 32, 0, 0.69),
    ]})}
    assert set(rows) == {"h100-80g", "h100-80g-spot", "b200-192g", "b200-cc-180g", "a100-80g", "a100-40g", "rtx-4090", "rtx-4090-48g"}
    assert (rows["h100-80g"].gpu_model, rows["h100-80g"].pricing) == ("H100", "on_demand")
    assert (rows["h100-80g-spot"].gpu_model, rows["h100-80g-spot"].pricing) == ("H100", "spot")
    b = rows["b200-192g"]
    assert b.gpu_model == "B200" and b.gpu_count == 8 and b.price_per_gpu_hour_usd == 8.97
    assert b.instance_price_usd_per_hour == 71.76 and b.availability == "out_of_stock"
    assert rows["b200-cc-180g"].gpu_model == "B200"
    assert rows["a100-80g"].gpu_model == "A100 80GB" and rows["a100-40g"].gpu_model == "A100 40GB"
    assert rows["rtx-4090"].gpu_model == "RTX 4090" and rows["rtx-4090-48g"].gpu_model == "RTX 4090 48G"


def test_cloudgpu_rejects_unexpected_shape():
    with pytest.raises(h.LayoutChanged):
        cloudgpu.parse({"currency": "USD"})
    with pytest.raises(h.LayoutChanged):
        cloudgpu.parse({"currency": "CNY", "gpus": []})


def test_cloudgpu_live_snapshot_is_sane():
    offers = cloudgpu.parse(json.loads((Path(__file__).parent / "fixtures" / "cloudgpu.json").read_text()))
    assert len(offers) >= 45
    assert all(in_bounds(o.gpu_model, o.price_per_gpu_hour_usd) for o in offers)
    od = {(o.gpu_model): o.price_per_gpu_hour_usd for o in offers if o.pricing == "on_demand"}
    assert not any("Spot" in o.gpu_model or " CC" in o.gpu_model for o in offers)
    assert {o.gpu_model for o in offers} >= {"H100", "H200", "B200", "B300", "GB300", "A100 80GB", "RTX PRO 6000", "RTX PRO 5000 72G"}
    assert od["H100"] == 7.15 and min(o.price_per_gpu_hour_usd for o in offers if o.gpu_model == "B200") == 8.97
