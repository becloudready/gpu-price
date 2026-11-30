import json

from scraper import merge  # noqa: F401  (import check)
from scraper.schema import Offer, canonical_model, collapse_regions, drop_fractional, in_bounds
from scraper.sources import gpuhunt, linode, shadeform, vultr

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


# ---- weekly post ----
import re
from pathlib import Path

from scraper import weekly_post as wp


def wrow(provider, gpu, price, **kw):
    r = dict(provider=provider, gpu_model=gpu, price_per_gpu_hour_usd=price, pricing="on_demand", availability=None)
    r.update(kw)
    return r


def full_snapshot(h100_prices):
    rows = [wrow(p, "H100", v) for p, v in h100_prices.items()]
    for gpu, price in (("H200", 4.0), ("B200", 7.0), ("A100 80GB", 1.5)):
        rows += [wrow(p, gpu, price) for p in "abc"]
    return rows


def test_weekly_excludes_out_of_stock_and_non_on_demand():
    rows = [wrow("a", "H100", 2.0, availability="out_of_stock"), wrow("a", "H100", 2.5),
            wrow("b", "H100", 1.0, pricing="spot"), wrow("c", "H100", 0), wrow("d", "H100", 3.0, availability="in_stock")]
    h100 = wp.analyse(rows, None)[0]
    assert (h100["cheapest_price"], h100["cheapest_provider"], h100["providers"]) == (2.5, "A", 2)  # unknown id: capitalised, like the dashboard


def test_weekly_change_is_like_for_like():
    prev = [wrow(p, "H100", 2.0) for p in "abc"]
    cur = [wrow(p, "H100", 3.0) for p in "abc"] + [wrow("new", "H100", 0.5)]  # new provider must not move the change
    h100 = wp.analyse(cur, prev)[0]
    assert h100["change_pct"] == 50.0 and h100["common_providers"] == 3
    assert wp.analyse(cur[:2], prev)[0]["change_pct"] is None  # fewer than 3 providers in common


def test_weekly_sanity_failure_writes_ok_false(tmp_path):
    res = wp.build([wrow("a", "H100", 2.0)], None, "2026-11-30", "https://x", tmp_path)
    assert res["ok"] is False and res["thread"] is None and res["image_url"] is None
    assert not list(tmp_path.glob("*.png"))
    assert json.loads((tmp_path / "latest.json").read_text())["ok"] is False
    assert wp.sanity(wp.analyse(full_snapshot({"a": 25.0, "b": 25.0, "c": 25.0}), None))  # H100 out of range


def test_weekly_post1_fits_and_has_no_url():
    prev = full_snapshot({p: 3.0 for p in "abc"})
    cur = full_snapshot({"a": 3.3, "b": 3.3, "c": 3.3})
    gpus = wp.analyse(cur, prev)
    for g in gpus:
        g["cheapest_provider"] = "A Very Long Provider Name Inc"  # force trimming
    post1, post2 = wp.build_thread(gpus)
    assert len(post1) <= 280
    assert not re.search(r"https?://|\b[a-z0-9-]+\.(com|org|io|ai|net|dev)\b", post1, re.I)
    assert post1.startswith("GPU prices this week") and "gpuprice.becloudready.com" in post2


def test_weekly_provider_names_match_dashboard():
    ts = (Path(__file__).parent.parent / "nextjs-dashboard/src/lib/pricing.ts").read_text()
    block = re.search(r"PROVIDER_NAMES: Record<string, string> = \{(.*?)\};", ts, re.S).group(1)
    assert dict(re.findall(r'(\w+): "([^"]+)"', block)) == wp.PROVIDER_NAMES
