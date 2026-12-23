"""HTML pricing-page parsers against fixtures captured from the live pages on 2026-11-20.

Fixtures are the pages' visible text, one element per line, so the tests exercise the same
token logic as production. Expected values are the prices the pages showed that day.
"""

from pathlib import Path

import pytest

from gpuprice import registry
from gpuprice.sources import _html as h
from gpuprice.sources import civo, coreweave, jarvislabs, koyeb, qbrin, spheron, thundercompute, together

FIX = Path(__file__).parent / "fixtures"
page = lambda n: (FIX / f"{n}.html").read_text()


def by(offers, **kw):
    return [o for o in offers if all(getattr(o, k) == v for k, v in kw.items())]


def one(offers, **kw):
    r = by(offers, **kw)
    assert len(r) == 1, f"{kw}: {len(r)} matches"
    return r[0]


def test_coreweave_per_gpu_from_instance_price_and_spot():
    o = coreweave.parse(page("coreweave"))
    h100 = one(o, gpu_model="H100", pricing="on_demand")
    assert h100.gpu_count == 8 and h100.price_per_gpu_hour_usd == pytest.approx(49.24 / 8, abs=1e-3)
    assert h100.instance_price_usd_per_hour == 49.24 and h100.vram_gb == 80 and h100.vcpus == 128 and h100.system_ram_gb == 2048
    assert one(o, gpu_model="H100", pricing="spot").instance_price_usd_per_hour == 19.71
    assert one(o, gpu_model="GH200", pricing="on_demand").gpu_count == 1
    assert one(o, gpu_model="GB200", pricing="on_demand").price_per_gpu_hour_usd == 10.5      # rack-scale, 4 GPUs/instance


def test_coreweave_skips_contact_sales_and_duplicate_cards():
    o = coreweave.parse(page("coreweave"))
    assert not by(o, gpu_model="GB300")                                    # "Contact sales", no price
    assert len({(x.instance_type, x.pricing) for x in o}) == len(o)        # page renders each card twice


def test_together_uses_gpu_clusters_not_dedicated_inference():
    o = together.parse(page("together"))
    h100 = one(o, gpu_model="H100", pricing="on_demand")
    assert h100.price_per_gpu_hour_usd == 3.99 and h100.gpu_count == 8 and h100.instance_price_usd_per_hour == 31.92
    assert one(o, gpu_model="H100", pricing="spot").price_per_gpu_hour_usd == 1.99
    assert 5.49 not in {x.price_per_gpu_hour_usd for x in o}               # the inference product's price
    assert not by(o, gpu_model="GB200")                                    # NVL72 rows have no price


def test_jarvislabs_on_demand_and_spot_single_gpu():
    o = jarvislabs.parse(page("jarvislabs"))
    h100 = one(o, gpu_model="H100", pricing="on_demand")
    assert (h100.price_per_gpu_hour_usd, h100.vram_gb, h100.vcpus, h100.system_ram_gb, h100.gpu_count) == (3.49, 80, 16, 200, 1)
    assert one(o, gpu_model="H100", pricing="spot").price_per_gpu_hour_usd == 1.54
    assert one(o, gpu_model="A100 80GB", pricing="on_demand").price_per_gpu_hour_usd == 1.49
    assert len({(x.instance_type, x.pricing) for x in o}) == len(o)        # mobile cards not double counted


def test_civo_per_gpu_from_instance_price_and_commitments_ignored():
    o = civo.parse(page("civo"))
    h8 = one(o, gpu_model="H100", gpu_count=8)
    assert h8.instance_price_usd_per_hour == 23.92 and h8.price_per_gpu_hour_usd == 2.99 and h8.vram_gb == 80
    assert one(o, gpu_model="H100", gpu_count=1).price_per_gpu_hour_usd == 2.99
    assert one(o, gpu_model="B300").vram_gb == 288                          # from SKU table, page omits it
    assert min(x.price_per_gpu_hour_usd for x in by(o, gpu_model="H100")) == 2.99   # not a discounted commitment rate


def test_civo_storage_and_nvme_in_one_cell_since_dec_2026():
    """Regression: Civo merged "200GB" + "NVMe" into "200GB NVMe", so no row matched and the job failed for days."""
    o = civo.parse(page("civo_2026-12"))
    assert len(o) == 20
    h8 = one(o, gpu_model="H100", gpu_count=8)
    assert h8.instance_price_usd_per_hour == 23.92 and h8.price_per_gpu_hour_usd == 2.99 and h8.local_storage_tb == 1.5
    assert one(o, gpu_model="L40S", gpu_count=1).price_per_gpu_hour_usd == 1.29
    assert min(x.price_per_gpu_hour_usd for x in by(o, gpu_model="L40S")) == 1.29    # not the 36-month commitment ($0.89)


def test_koyeb_badge_not_mistaken_for_gpu_name():
    o = koyeb.parse(page("koyeb"))
    assert not by(o, gpu_model="Popular") and all("Popular" not in x.instance_type for x in o)
    h100 = one(o, gpu_model="H100", gpu_count=1)
    assert h100.price_per_gpu_hour_usd == 2.5 and h100.vram_gb == 80
    assert one(o, gpu_model="H100", gpu_count=8).instance_price_usd_per_hour == 20.0
    assert one(o, gpu_model="A100", gpu_count=1, instance_type="A100").price_per_gpu_hour_usd == 1.6   # was hidden behind the badge


def test_thunder_ignores_competitor_comparison():
    o = thundercompute.parse(page("thundercompute"))
    assert one(o, gpu_model="H100").price_per_gpu_hour_usd == 3.2
    assert {x.price_per_gpu_hour_usd for x in o} == {0.35, 0.79, 1.09, 3.2}   # competitors' $3.79, $4.39 etc. absent
    assert one(o, gpu_model="A100 80GB").vram_gb == 80


def test_spheron_cheapest_live_rate_spot_stale_and_unpriced_rows():
    o = spheron.parse(page("spheron"))
    h100 = one(o, gpu_model="H100", pricing="on_demand")
    assert (h100.price_per_gpu_hour_usd, h100.vram_gb, h100.vcpus, h100.system_ram_gb, h100.gpu_count) == (2.85, 80, 60, 360, 1)
    assert one(o, gpu_model="H100", pricing="spot").price_per_gpu_hour_usd == 1.88
    assert one(o, gpu_model="A100 80GB", pricing="on_demand").price_per_gpu_hour_usd == 1.49
    gh = one(o, gpu_model="GH200")                                        # "Last known" price: kept, flagged, no spot
    assert gh.availability == "out_of_stock" and not by(o, gpu_model="GH200", pricing="spot")
    assert not by(o, gpu_model="GB200") and not by(o, gpu_model="Vera Rubin")   # "Reserve" rows are unpriced
    assert 4.39 not in {x.price_per_gpu_hour_usd for x in o}              # Runpod column of the comparison table


def test_qbrin_saver_is_spot_reliable_is_on_demand_and_references_ignored():
    o = qbrin.parse(page("qbrin"))
    assert len(o) == 12 and len({(x.instance_type, x.pricing) for x in o}) == 12
    h100 = one(o, gpu_model="H100", pricing="on_demand")
    assert (h100.price_per_gpu_hour_usd, h100.vram_gb, h100.gpu_count) == (3.29, 80, 1)
    assert one(o, gpu_model="H100", pricing="spot").price_per_gpu_hour_usd == 2.49
    assert one(o, gpu_model="B200", pricing="on_demand").vram_gb == 180
    assert not ({6.88, 12.29, 29.0, 19.0} & {x.price_per_gpu_hour_usd for x in o})   # AWS/Azure references, fixed-price jobs


@pytest.mark.parametrize("mod,name", [(coreweave, "coreweave"), (together, "together"), (jarvislabs, "jarvislabs"),
                                      (civo, "civo"), (koyeb, "koyeb"), (thundercompute, "thundercompute"), (spheron, "spheron"), (qbrin, "qbrin")])
def test_layout_change_fails_loudly(mod, name):
    redesigned = "<html><body><span>Totally different page</span><span>$1.00</span></body></html>"
    with pytest.raises(h.LayoutChanged):
        mod.parse(redesigned)


def test_jobs_registered_with_html_tier_and_not_double_sourced():
    jobs = registry.build()
    for n in ("coreweave", "together", "jarvislabs", "civo", "koyeb", "thundercompute", "qbrin"):
        assert jobs[n].tier == "html" and jobs[n].min_rows >= 3
    assert jobs["spheron"].tier == "aggregator" and jobs["spheron"].min_rows >= 3
    from gpuprice.sources import shadeform
    assert {"coreweave", "together", "civo"} <= shadeform._COVERED


def test_fetch_decodes_utf8_even_when_server_sends_no_charset(monkeypatch):
    """Regression: requests decodes charset-less HTML as Latin-1; '48 GB' (NBSP) became '48Â GB'."""
    html = page("thundercompute").replace("48 GB", "48 GB").encode("utf-8")

    class R:
        content = html
        text = html.decode("latin-1")            # what requests would have returned
    monkeypatch.setattr(thundercompute.http, "get", lambda url: R())
    assert one(thundercompute.fetch(lambda *a: None), gpu_model="A6000").vram_gb == 48


def test_tokens_normalise_nbsp_inside_a_token():
    assert h.tokens("<span>48 GB</span>") == ["48 GB"]
