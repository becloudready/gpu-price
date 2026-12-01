import json


from gpuprice.schema import Offer, canonical_model, collapse_regions, drop_fractional, in_bounds
from gpuprice.sources import gpuhunt, linode, shadeform, vultr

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



def test_runpod_tiers_flags_and_model_names():
    from gpuprice.sources import runpod
    def g(id_, mem, sec, com, sp=None, secure=True, community=True, stock=None, low=None):
        return {"id": id_, "displayName": id_, "memoryInGb": mem, "secureCloud": secure, "communityCloud": community,
                "securePrice": sec, "communityPrice": com, "secureSpotPrice": sp, "communitySpotPrice": None,
                "lowestPrice": {"uninterruptablePrice": low, "stockStatus": stock}}
    payload = {"data": {"gpuTypes": [
        g("NVIDIA H100 80GB HBM3", 80, 4.39, 2.69, stock="Low", low=2.69),
        g("NVIDIA A100-SXM4-40GB", 40, 0, 1.0),                      # secure price 0 = not offered
        g("AMD Instinct MI300X OAM", 192, 2.39, 0.5, community=False),  # community flag off, price is a placeholder
        g("NVIDIA B300 SXM6 AC MIG 1g.34gb", 34, 0.5, 0.5),           # MIG slice dropped
        g("unknown", 0, 0, 0),
        g("NVIDIA RTX PRO 6000 Blackwell Workstation Edition", 96, 2.79, 1.69),
    ]}}
    rows = {(o.gpu_model, o.pricing): o for o in runpod.parse(payload)}
    assert set(rows) == {("H100", "on_demand"), ("H100", "community"), ("A100 40GB", "community"),
                         ("MI300X", "on_demand"), ("RTX PRO 6000 WK", "on_demand"), ("RTX PRO 6000 WK", "community")}
    assert rows[("H100", "community")].availability == "in_stock"      # matches the cheapest tier price
    assert rows[("H100", "on_demand")].availability is None


def test_verda_per_location_spot_and_cpu_skipped():
    from gpuprice.sources import verda
    t = {"instance_type": "8B300.240V", "model": "B300", "gpu": {"number_of_gpus": 8}, "gpu_memory": {"size_in_gigabytes": 2304},
         "cpu": {"number_of_cores": 240}, "memory": {"size_in_gigabytes": 1800}, "price_per_hour": "80.0", "spot_price": "40.0",
         "location_prices": [{"location_code": "FIN-01", "price_per_hour": "80.0", "spot_price": "40.0"},
                             {"location_code": "FIN-02", "price_per_hour": "72.0", "spot_price": "36.0"}]}
    cpu = {"instance_type": "CPU.4V", "model": "CPU Node", "gpu": {"number_of_gpus": 0}, "price_per_hour": "0.05", "spot_price": None}
    offers = verda.parse([t, cpu])
    by = {o.pricing: o for o in offers}
    assert set(by) == {"on_demand", "spot"}
    assert by["on_demand"].price_per_gpu_hour_usd == 9.0 and by["on_demand"].region == "FIN-02" and by["on_demand"].vram_gb == 288
    assert by["spot"].price_per_gpu_hour_usd == 4.5


def test_collapse_keeps_pricing_tiers_separate():
    a = offer(pricing="on_demand"); b = offer(pricing="spot", price_per_gpu_hour_usd=1.0)
    assert len(collapse_regions([a, b])) == 2




def test_verda_a6000_name_matches_rest_of_dataset():
    from gpuprice.sources import verda
    t = {"instance_type": "1A6000.10V", "model": "RTX A6000", "gpu": {"number_of_gpus": 1}, "gpu_memory": {"size_in_gigabytes": 48},
         "price_per_hour": "0.5", "spot_price": None, "location_prices": []}
    assert verda.parse([t])[0].gpu_model == "A6000"


def test_aliases_added_from_unknown_model_warnings():
    for raw, want in [("RTX PRO 6000 Max Q", "RTX PRO 6000 Max-Q"), ("RTX5080", "RTX 5080"), ("RTX3080", "RTX 3080"),
                      ("H200 NVL", "H200 NVL"), ("A2000", "A2000"), ("GAUDI2", "Gaudi 2"), ("RTX 4000 SFF ADA", "RTX 4000 SFF Ada")]:
        assert canonical_model(raw) == want
