"""Hardware submissions. All data here is synthetic: real vendor prices never go in git."""

from datetime import date

import pytest

from gpuprice import hardware as hw

VENDOR = {"vendor_name": "Example Vendor", "status": "final", "publish_consent": "yes", "valid_from": "2026-01-01"}
ROW = {"product": "HGX X 8-GPU", "category": "gpu_server", "gpu": "H100", "gpus_per_unit": 8, "cpu": "2x CPU",
       "ram": "2TB / 3TB", "price_unit": "system", "price_type": "guide", "price_low": "1,000", "price_high": 2000,
       "currency": "usd", "condition": "New"}
TODAY = date(2026, 1, 10)


def test_valid_range_is_publishable_and_normalised():
    res = hw.build(VENDOR, [ROW], TODAY)
    o = res["offers"][0]
    assert res["errors"] == [] and res["publishable"]
    assert (o["price_low"], o["price_high"], o["currency"], o["condition"]) == (1000.0, 2000.0, "USD", "new")
    assert res["vendor"]["valid_until"] == "2026-01-31"


@pytest.mark.parametrize("change, message", [
    ({"price_low": 3000}, "price_low is above price_high"),
    ({"price_high": None}, "required"),
    ({"currency": None}, "currency is required"),
    ({"price_type": "on_request"}, "must have no price"),
    ({"price_unit": "pallet"}, "price_unit must be one of"),
])
def test_bad_rows_block_publishing(change, message):
    res = hw.build(VENDOR, [{**ROW, **change}], TODAY)
    assert not res["publishable"] and any(message in e for e in res["errors"])


def test_price_on_request_keeps_the_row_and_extra_columns():
    row = {**ROW, "price_type": "on_request", "price_low": None, "price_high": None, "cooling": "liquid"}
    res = hw.build(VENDOR, [row], TODAY)
    assert res["publishable"] and res["offers"][0]["price_low"] is None
    assert res["offers"][0]["extra"] == {"cooling": "liquid"}


def test_draft_without_consent_or_expired_is_not_publishable():
    res = hw.build({**VENDOR, "status": "draft", "publish_consent": "no"}, [ROW], date(2026, 3, 1))
    assert res["errors"] == [] and not res["publishable"]
    assert res["blockers"] == ["submission is a draft", "no publish consent", "expired on 2026-01-31"]


def test_template_round_trip(tmp_path):
    pytest.importorskip("openpyxl")
    path = tmp_path / "s.xlsx"
    hw.write_template(path, VENDOR, [ROW])
    assert hw.build(*hw.read_xlsx(path), today=TODAY)["publishable"]


def test_public_view_drops_private_fields():
    row = {**ROW, "notes": "secret note", "margin": "20%"}
    out = hw.public_view(hw.build({**VENDOR, "contact_email": "a@example.com"}, [row], TODAY))
    assert "contact_email" not in out["vendor"]
    assert not {"notes", "extra"} & set(out["offers"][0])


def test_public_view_refuses_unpublishable():
    with pytest.raises(ValueError, match="draft"):
        hw.public_view(hw.build({**VENDOR, "status": "draft"}, [ROW], TODAY))
