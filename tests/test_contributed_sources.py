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
