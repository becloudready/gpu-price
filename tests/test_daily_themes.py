import json

import pytest

from test_daily_post import DAYS, daily_data, market, series

from gpuprice import daily_post as dp
from gpuprice import daily_themes as th

TODAY = "2026-12-01"


def rich(extra=None):
    """The synthetic market plus a second, dearer hyperscaler."""
    spec = market(extra)
    for g in ("H100", "H200", "B200"):
        spec[(g, "gcp")] = series(base=12.0)
    return daily_data(spec)


def test_chips_rotate_daily_and_yield_to_a_market_move():
    assert {th.pick_chip(rich(), f"2026-12-0{d}") for d in (1, 2, 3)} == set(th.CHIPS)
    one = rich({("H100", "e"): series((7, 6.0), base=3.4)})  # one provider, median unchanged
    assert th.pick_chip(one, TODAY) != "weekly"
    today = rich({("H100", p): series((7, 6.0), base=3.0) for p in "abcd"})
    assert th.pick_chip(today, TODAY) == "weekly"
    earlier = rich({("H100", p): series((3, 6.0), base=3.0) for p in "abcd"})  # already old news
    assert th.pick_chip(earlier, TODAY) != "weekly"


def test_a_missing_reading_does_not_draw_as_a_price_change():
    data = rich()
    data["rows"] = [r for r in data["rows"] if not (r["g"] == "H100" and r["p"] == "gcp" and r["dt"] == DAYS[4])]
    h100 = next(s for s in th.trend_series(data, TODAY) if s["chip"] == "H100")
    assert DAYS[4] not in [d for d, _ in h100["points"]]
    assert len({v for _, v in h100["points"]}) == 1 and th.change_word(h100["pct"]) == "no change"


def test_premium_wording():
    assert th.premium(2.06) == "about twice as much"
    assert th.premium(1.6) == "60% more"


def test_line_chart_only_on_mondays_and_fridays(tmp_path):
    data = rich()  # data ends Tuesday Dec 1
    assert len(th.build(data, "H100", TODAY, tmp_path)["slides"]) == 3
    friday = th.build(data, "H100", "2026-12-04", tmp_path, end=TODAY)
    assert not friday["ok"]  # stale by then, so check the slide builder directly
    assert [s["key"] for s in th.slides_for(dp.analyse(data), data, "H100")][-1] == "trend"


def test_attach_adds_carousel_and_keeps_the_weekly_post(tmp_path):
    latest = tmp_path / "latest.json"
    base = {"ok": True, "date": TODAY, "data_date": TODAY, "thread": ["x"]}
    latest.write_text(json.dumps(base))
    th.attach(latest, rich(), "https://example.test/b")
    res = json.loads(latest.read_text())
    c = res["carousel"]
    assert res["thread"] == ["x"] and c["pdf_url"].startswith(f"https://example.test/b/carousel/{TODAY}/")
    assert len(c["x_thread"]) == len(c["slides"]) + 1 and c["thumbnail_url"] == c["slides"][0]["image_url"]
    assert (tmp_path / "carousel" / TODAY / c["pdf_url"].rsplit("/", 1)[1]).exists()

    latest.write_text(json.dumps(base | {"ok": False}))
    th.attach(latest, rich(), "https://example.test/b")
    assert json.loads(latest.read_text())["carousel"] is None


def test_every_chip_writes_slides_pdf_and_text(tmp_path):
    data = rich()
    for chip in th.CHIPS:
        res = th.build(data, chip, TODAY, tmp_path)
        assert res["ok"], res["reason"]
        assert len(res["slides"]) == 3 and (tmp_path / res["pdf"]).read_bytes().startswith(b"%PDF")
        for s in res["slides"]:
            assert (tmp_path / s["file"]).exists() and len(s["narrative"]) <= dp.POST_LIMIT
        assert all("http" not in p for p in res["x_thread"][:-1]) and dp.SITE in res["x_thread"][-1]
        assert all(len(p) <= dp.POST_LIMIT + 40 for p in res["x_thread"])  # X counts the link as 23
        assert json.loads((tmp_path / f"{chip.lower()}.json").read_text())["ok"]


def test_stale_data_draws_nothing(tmp_path):
    res = th.build(rich(), "H100", "2027-01-15", tmp_path)
    assert not res["ok"] and "stale" in res["reason"] and not list(tmp_path.glob("*.png"))


def test_posts_invite_suppliers_and_fit_the_limits(tmp_path):
    for chip, article in (("H100", "an"), ("H200", "an"), ("B200", "a")):
        res = th.build(rich(), chip, TODAY, tmp_path / chip)
        thread = res["x_thread"]
        assert f"rent {article} {chip}?" in thread[0]
        assert all(len(t) <= 280 and "becloudready" not in t for t in thread[:-1])
        assert len(thread[-1]) <= 280 and "https://gpuprice.becloudready.com/list-your-gpus?utm_source=x" in thread[-1]
        assert any(th.CAVEAT in t for t in thread)
        assert "Selling GPU inventory?" in res["linkedin_text"] and "/list-your-gpus?utm_source=linkedin" in res["linkedin_text"]


def test_every_slide_has_a_spec_for_the_node_renderer():
    data = rich()
    a = dp.analyse(data)
    for chip in th.CHIPS:
        slides = th.slides_for(a, data, chip)
        assert [s["spec"]["kind"] for s in slides] == ["bars", "bars", "month", "trend"]
        for s in slides:
            spec = s["spec"]
            assert spec["title"] and spec["sub"] and spec["footer"].startswith("Published prices, ")
            assert all(x in " ".join(spec["title"]) for x in spec["accents"])
            assert all(b["text"].startswith("$") and b["tone"] in ("low", "mid", "high") for b in spec.get("bars", []))
        assert all(len(x["points"]) > 1 for x in slides[-1]["spec"]["series"])


def test_falls_back_to_matplotlib_when_node_fails(tmp_path, monkeypatch):
    import shutil
    import subprocess

    ok = th.build(rich(), "H100", TODAY, tmp_path / "a")
    monkeypatch.setattr(shutil, "which", lambda _: "/usr/bin/node")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 5, "", "render failed"))
    res = th.build(rich(), "H100", TODAY, tmp_path / "b", renderer="auto")
    assert res["ok"] and res["renderer"] == "matplotlib"
    assert [p.name for p in sorted((tmp_path / "b").glob("*.png"))] == [p.name for p in sorted((tmp_path / "a").glob("*.png"))]
    assert (tmp_path / "b" / res["pdf"]).stat().st_size > 1000
    with pytest.raises(RuntimeError):
        th.build(rich(), "H100", TODAY, tmp_path / "c", renderer="node")
    assert ok["renderer"] == "matplotlib"
