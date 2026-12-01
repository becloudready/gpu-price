import json

from scraper import merge  # noqa: F401  (import check)
from scraper.schema import Offer, canonical_model, collapse_regions, drop_fractional, in_bounds
from scraper.sources import gpuhunt, linode, lium, runcrate, shadeform, vultr

CSV_HEAD = "instance_name,location,price,cpu,memory,gpu_count,gpu_name,gpu_memory,spot,disk_size,gpu_vendor,flags,cpu_arch,provider_data\n"


def offer(**kw):
    base = dict(provider="p", instance_type="i", gpu_model="H100", gpu_count=1,
                price_per_gpu_hour_usd=2.0, instance_price_usd_per_hour=2.0, region="r", regions={"r": 2.0})
    base.update(kw)
    return Offer(**base)


def test_canonical_model():
    assert canonical_model("A100", 80) == "A100 80GB"
    assert canonical_model("A100_80G") == "A100 80GB"
    assert canonical_model("A100", 40) == "A100 40GB"
    assert canonical_model("NVIDIA_L40S") == "L40S"
    assert canonical_model("H100NVL") == "H100 NVL"


def test_bounds():
    assert in_bounds("H100", 2.5)
    assert not in_bounds("H100", 0.1)
    assert not in_bounds("H100", 25)


def test_gpuhunt_per_gpu_price_skips_spot_and_cpu():
    text = CSV_HEAD + (
        "p5.48xlarge,us-east-1,40.0,192,2048,8,H100,80,False,,nvidia,,x86,{}\n"
        "p5.48xlarge,eu-west-2,60.0,192,2048,8,H100,80,False,,nvidia,,x86,{}\n"
        "p5.48xlarge,us-west-2,10.0,192,2048,8,H100,80,True,,nvidia,,x86,{}\n"
        "t3.nano,us-east-1,0.01,2,0.5,0,,,False,,,,x86,{}\n"
        "v5p-8,us-east5,9.0,1,1,8,v5p-8,,False,,google,,x86,{}\n"
    )
    offers = collapse_regions(gpuhunt.parse("aws", text))
    assert len(offers) == 1
    o = offers[0]
    assert o.price_per_gpu_hour_usd == 5.0 and o.region == "us-east-1"
    assert o.regions == {"eu-west-2": 7.5, "us-east-1": 5.0}


def test_fractional_gpus_dropped():
    rows = [offer(gpu_model="A10", vram_gb=24), offer(gpu_model="A10", vram_gb=4, instance_type="slice")]
    assert [o.instance_type for o in drop_fractional(rows)] == ["i"]


def test_shadeform_cents_and_covered_provider_skipped():
    def t(cloud, price):
        return {"cloud": cloud, "shade_instance_type": "X", "hourly_price": price, "configuration": {
            "num_gpus": 8, "gpu_type": "H100", "vram_per_gpu_in_gb": 80, "vcpus": 8, "memory_in_gb": 8, "storage_in_gb": 1000},
            "availability": [{"region": "us", "available": True}]}
    offers = shadeform.parse({"instance_types": [t("crusoe", 1600), t("lambdalabs", 1600)]})
    assert [(o.provider, o.price_per_gpu_hour_usd) for o in offers] == [("crusoe", 2.0)]


def test_shadeform_keeps_out_of_stock_and_flags_availability():
    def t(cloud, slots):
        return {"cloud": cloud, "shade_instance_type": "X", "hourly_price": 1600, "configuration": {
            "num_gpus": 8, "gpu_type": "H100", "vram_per_gpu_in_gb": 80, "vcpus": 8, "memory_in_gb": 8, "storage_in_gb": 1000},
            "availability": [{"region": r, "available": a} for r, a in slots]}
    offers = shadeform.parse({"instance_types": [
        t("crusoe", [("us", True), ("eu", False)]),
        t("voltagepark", [("us", False)]),
    ]})
    by = {o.provider: o for o in offers}
    assert by["crusoe"].availability == "in_stock" and set(by["crusoe"].regions) == {"us"}
    assert by["voltagepark"].availability == "out_of_stock" and by["voltagepark"].price_per_gpu_hour_usd == 2.0


def test_linode_and_vultr():
    lin = linode.parse({"data": [{"id": "g", "label": "RTX4000 Ada x2 Small", "class": "gpu", "gpus": 2,
                                  "price": {"hourly": 1.0}, "vcpus": 8, "memory": 32768, "disk": 1048576}]})
    assert lin[0].price_per_gpu_hour_usd == 0.5 and lin[0].gpu_model == "RTX 4000 Ada" and lin[0].vram_gb == 20
    plans = {"plans": [
        {"id": "a", "hourly_cost": 0.06, "gpu_count": "1/8", "gpu_type": "NVIDIA_A16", "gpu_vram_gb": 2, "vcpu_count": 2, "ram": 8192, "disk": 50},
        {"id": "b", "hourly_cost": 3.0, "gpu_count": 2, "gpu_type": "NVIDIA_L40S", "gpu_vram_gb": 96, "vcpu_count": 32, "ram": 375000, "disk": 1000},
    ]}
    v = vultr.parse(plans)
    assert len(v) == 1 and v[0].price_per_gpu_hour_usd == 1.5 and v[0].vram_gb == 48


def test_lium_skips_spot_and_normalizes_names():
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
    assert [r.gpu_model for r in rows] == ["H100", "A100 80GB", "B300", "A6000"]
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
        g("GAUDI2", "—", 1.56, 2),          # no canonical name
    ]})
    assert [(o.gpu_model, o.price_per_gpu_hour_usd, o.vram_gb) for o in offers] == [
        ("H200", 5.13, 141.0), ("A100 80GB", 1.73, 80.0), ("A100 40GB", 1.99, 40.0)]
    assert all(o.provider == "runcrate" and o.gpu_count == 1 and o.availability == "in_stock" for o in offers)


def test_run_job_failure_keeps_previous(tmp_path, monkeypatch):
    from scraper import run_all
    prev = tmp_path / "prev"; prev.mkdir()
    (prev / "boom.json").write_text(json.dumps({"last_success": "T", "rows": [{"x": 1}]}))
    def fail(raw): raise RuntimeError("down")
    monkeypatch.setattr(run_all, "JOBS", {"boom": (fail, 1)})
    monkeypatch.setattr("sys.argv", ["x", "--out-dir", str(tmp_path / "d"), "--raw-dir", str(tmp_path / "r"), "--previous-dir", str(prev), "--strict"])
    assert run_all.main() == 1
    res = json.loads((tmp_path / "d" / "jobs" / "boom.json").read_text())
    assert res["stale"] and res["last_success"] == "T" and res["rows"] == [{"x": 1}] and "down" in res["error"]


# ---- daily post ----
import re
from pathlib import Path

from scraper import daily_post as dp

DAYS = ["2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"]


def series(*points, base=None):
    """Eight daily prices: constant `base`, then {day_index: price} overrides that persist."""
    out, cur = [], base
    ov = dict(points)
    for i in range(8):
        cur = ov.get(i, cur)
        out.append(cur)
    return out


def daily_data(spec, notes=None):
    """spec: {(gpu, provider): [8 prices]} -> trends-shaped dict."""
    rows = [{"dt": d, "p": p, "g": g, "t": "on_demand", "min": v[i], "med": v[i], "n": 1}
            for (g, p), v in spec.items() for i, d in enumerate(DAYS)]
    return {"rows": rows, "notes": notes or [], "days": DAYS}


def market(extra=None, h100=None):
    spec = {}
    for g, base in (("H100", 3.0), ("H200", 4.0), ("B200", 8.0), ("B300", 9.0), ("A100 80GB", 1.5)):
        for k, p in enumerate(["a", "b", "c", "d", "e", "aws"]):
            spec[(g, p)] = series(base=base + k * 0.1 * (5 if p == "aws" else 1))
    spec.update(extra or {})
    return spec


def test_daily_median_change_and_move_date_like_for_like():
    data = daily_data(market({("B200", "a"): series((3, 9.0), base=8.0)}))
    # a provider that only appears on the last day must not move the like-for-like change
    data["rows"].append({"dt": "2026-12-01", "p": "new", "g": "B200", "t": "on_demand", "min": 1.0, "med": 1.0, "n": 1})
    b200 = dp.analyse(data)["gpus"]["B200"]
    assert b200["providers"] == 7 and b200["common"] == 6
    ev = b200["events"]
    assert len(ev) == 1 and ev[0]["provider"] == "a" and ev[0]["date"] == "2026-11-27"
    assert (ev[0]["from"], ev[0]["to"]) == (8.0, 9.0)
    assert b200["change_pct"] is not None and b200["change_pct"] > 0


def test_daily_flat_wording_and_event_sentence():
    data = daily_data(market({("B200", "a"): series((3, 9.0), base=8.0)}))
    a = dp.analyse(data)
    assert "stayed at" in dp.gpu_post(a["gpus"]["H100"])
    b200 = dp.gpu_post(a["gpus"]["B200"])
    assert re.search(r"B200: the median across 6 providers (rose|stayed|was little)", b200)
    assert "Nov 27" in b200 and "$8.00 to $9.00" in b200 and "Cheapest:" in b200 and "AWS is at" in b200


def test_daily_dynamic_pricing_provider_is_not_named():
    notes = [{"provider": "a", "dt": "2026-11-10", "note": "Verda uses dynamic pricing, treat as a source break"}]
    data = daily_data(market({("H100", "a"): series((2, 4.0), (5, 3.0), base=3.0)}), notes)
    h100 = dp.analyse(data)["gpus"]["H100"]
    assert h100["events"] == [] or all(e["dynamic"] for e in h100["events"])
    assert dp.named_events(h100) == []


def test_daily_provider_with_source_break_in_window_is_excluded():
    notes = [{"provider": "a", "dt": "2026-11-27", "note": "Source switched"}]
    data = daily_data(market({("H100", "a"): series((4, 9.0), base=3.0)}), notes)
    a = dp.analyse(data)
    assert a["broken"] == ["a"] and a["gpus"]["H100"]["common"] == 5 and a["gpus"]["H100"]["events"] == []


def test_daily_broad_repricer_gets_one_post_and_thread_shape():
    spec = market({("H100", "a"): series((6, 4.5), base=3.0), ("H200", "a"): series((6, 6.0), base=4.0),
                   ("B200", "a"): series((6, 12.0), base=8.0), ("A100 80GB", "a"): series((6, 2.5), base=1.5)})
    a = dp.analyse(daily_data(spec))
    assert list(dp.broad_providers(a)) == ["a"]
    posts = dp.build_thread(a)
    assert 5 <= len(posts) <= 7 and sum("listed on-demand prices changed on 4 GPUs" in p for p in posts) == 1
    assert dp.check_thread(posts) is None
    assert all(len(p) <= 280 for p in posts)
    assert all("http" not in p and "becloudready" not in p for p in posts[:-1]) and "https://gpuprice.becloudready.com" in posts[-1]
    assert posts[0].startswith("GPU prices this week:") and "Key moves:" in posts[0]


def test_daily_quiet_week_still_has_five_posts_and_flat_headline():
    a = dp.analyse(daily_data(market()))
    posts = dp.build_thread(a)
    assert len(posts) == 5 and dp.check_thread(posts) is None
    assert dp.headline(a) == "GPU prices this week: H100 and B200 flat"
    assert "No provider changed a flagship GPU price" in posts[0]


def test_daily_sanity_failures(tmp_path):
    a = dp.analyse(daily_data(market()))
    assert dp.sanity(a, "2026-12-01") is None
    assert "stale" in dp.sanity(a, "2026-12-05")
    spec = {k: v for k, v in market().items() if k[0] != "H100"}
    assert dp.sanity(dp.analyse(daily_data(spec)), "2026-12-01")
    res = dp.build(daily_data(spec), "2026-12-01", "https://x", tmp_path)
    assert res["ok"] is False and res["thread"] is None and res["image_url"] is None
    assert json.loads((tmp_path / "latest.json").read_text())["ok"] is False and not list(tmp_path.glob("*.png"))


def test_daily_big_moves_are_warned():
    spec = market({("B200", "a"): series((6, 16.0), base=8.0)})
    w = dp.warnings(dp.analyse(daily_data(spec)))
    assert len(w) == 1 and "B200" in w[0] and "check the provider's page" in w[0]


def test_daily_provider_names_match_dashboard_except_short_forms():
    ts = (Path(__file__).parent.parent / "nextjs-dashboard/src/lib/pricing.ts").read_text()
    block = re.search(r"PROVIDER_NAMES: Record<string, string> = \{(.*?)\};", ts, re.S).group(1)
    dash = dict(re.findall(r'(\w+): "([^"]+)"', block))
    assert dp.PROVIDER_NAMES == dash
    assert {k: v for k, v in dp.NAMES.items() if k in dash and k not in dp.SHORT} == {k: v for k, v in dash.items() if k not in dp.SHORT}
