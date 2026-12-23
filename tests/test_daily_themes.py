import json
from pathlib import Path

import pytest

from test_daily_post import DAYS, daily_data, market, series

from gpuprice import daily_copy as dc
from gpuprice import daily_post as dp
from gpuprice import daily_themes as th

TODAY = "2026-12-01"


def rich(extra=None):
    """The synthetic market plus a second, dearer hyperscaler."""
    spec = market(extra)
    for g in ("H100", "H200", "B200"):
        spec[(g, "gcp")] = series(base=12.0)
    return daily_data(spec)


def moving():
    """The synthetic market plus three providers that changed price inside the week."""
    return rich({("B200", "a"): series((3, 9.0), base=8.0), ("H100", "b"): series((4, 3.3), base=3.1),
                 ("H200", "c"): series((5, 3.6), base=4.2)})


def test_chips_rotate_daily_and_ignore_market_moves():
    assert {th.pick_chip(rich(), f"2026-12-0{d}") for d in (1, 2, 3)} == set(th.CHIPS)
    big = rich({("H100", p): series((7, 6.0), base=3.0) for p in "abcd"})   # median jumps today
    assert th.pick_chip(big, TODAY) in th.CHIPS                              # no longer replaces the post
    assert th.build(big, "H100", TODAY, Path("/tmp/unused-gpup-test"), renderer="matplotlib")["style"] in dc.STYLES


def test_a_missing_reading_does_not_draw_as_a_price_change():
    data = rich()
    data["rows"] = [r for r in data["rows"] if not (r["g"] == "H100" and r["p"] == "gcp" and r["dt"] == DAYS[4])]
    h100 = next(s for s in th.trend_series(data, TODAY) if s["chip"] == "H100")
    assert DAYS[4] not in [d for d, _ in h100["points"]]
    assert len({v for _, v in h100["points"]}) == 1 and th.change_word(h100["pct"]) == "no change"


def test_premium_wording():
    assert th.premium(2.06) == "about twice as much"
    assert th.premium(1.6) == "60% more"


def test_every_style_leads_with_its_own_chart():
    data = moving()
    a = dp.analyse(data)
    slides = th.slides_for(a, data, "H100")
    assert [x["key"] for x in slides] == ["range", "ranking", "big-names", "month", "movers", "trend"]
    keys = {x["key"] for x in slides}
    for style in dc.STYLES:
        picked = dc.order_slides(slides, style)
        assert 2 <= len(picked) <= dc.MAX_IMAGES and picked[0]["key"] == dc.STYLE_SLIDES[style][0]
        assert dc.style_for("2026-12-01", keys)[0] in dc.STYLES


def test_style_and_wording_rotate_and_are_stable_per_day():
    days = [f"2026-12-{d:02d}" for d in range(1, 22)]
    assert {dc.style_for(d)[0] for d in days[:7]} == set(dc.STYLES)               # seven days, seven styles
    assert len({dc.style_for(d) for d in days}) == 21                              # 21 days, 21 distinct style/wording pairs
    assert dc.style_for(days[0]) == dc.style_for(days[0])                          # a rerun gives the same post
    assert dc.style_for(days[0])[1] != dc.style_for("2026-12-08")[1]               # same style next cycle, new wording
    assert all(dc.style_for(d, {"range"})[0] in ("question", "month", "poll") for d in days)                  # style needing a missing chart falls back


def test_posts_differ_day_to_day_in_text_and_lead_chart():
    data = moving()
    a = dp.analyse(data)
    ctx = th.copy_context(a, data, "H100", TODAY)
    keys = {x["key"] for x in th.slides_for(a, data, "H100")}
    days = [f"2026-12-{d:02d}" for d in range(1, 22)]
    posts, leads = [], []
    for d in days:
        style, variant = dc.style_for(d, keys)
        posts.append(dc.compose(style, variant, ctx))
        leads.append(dc.STYLE_SLIDES[style][0])
        assert len(posts[-1]) <= dc.LONG_LIMIT and "http" not in posts[-1]
    assert len(set(posts)) == len(days)                                   # no two days identical
    assert len({p.split("\n")[0] for p in posts}) >= 18                  # nor the opening line
    assert len(set(leads)) >= 6                                           # lead chart varies
    assert 8 <= sum("?" in p.split("\n\n")[-2] for p in posts) < len(posts)   # a question closes most days, not all


def test_attach_adds_carousel_and_keeps_the_weekly_post(tmp_path):
    latest = tmp_path / "latest.json"
    base = {"ok": True, "date": TODAY, "data_date": TODAY, "thread": ["x"]}
    latest.write_text(json.dumps(base))
    th.attach(latest, rich(), "https://example.test/b")
    res = json.loads(latest.read_text())
    c = res["carousel"]
    assert res["thread"] == ["x"] and c["pdf_url"].startswith(f"https://example.test/b/carousel/{TODAY}/")
    assert c["x_post"] and dp.SITE in c["x_reply"] and 2 <= len(c["slides"]) <= 3
    assert c["thumbnail_url"] == c["slides"][0]["image_url"]
    assert (tmp_path / "carousel" / TODAY / c["pdf_url"].rsplit("/", 1)[1]).exists()

    latest.write_text(json.dumps(base | {"ok": False}))
    th.attach(latest, rich(), "https://example.test/b")
    assert json.loads(latest.read_text())["carousel"] is None


def test_every_chip_writes_slides_pdf_and_text(tmp_path):
    data = rich()
    for chip in th.CHIPS:
        res = th.build(data, chip, TODAY, tmp_path)
        assert res["ok"], res["reason"]
        assert 2 <= len(res["slides"]) <= 3 and (tmp_path / res["pdf"]).read_bytes().startswith(b"%PDF")
        for s in res["slides"]:
            assert (tmp_path / s["file"]).exists() and len(s["narrative"]) <= dp.POST_LIMIT
        assert "http" not in res["x_post"] and dp.SITE in res["x_reply"] and len(res["x_post"]) <= dc.LONG_LIMIT
        assert json.loads((tmp_path / f"{chip.lower()}.json").read_text())["ok"]


def test_stale_data_draws_nothing(tmp_path):
    res = th.build(rich(), "H100", "2027-01-15", tmp_path)
    assert not res["ok"] and "stale" in res["reason"] and not list(tmp_path.glob("*.png"))


def test_posts_invite_suppliers_and_fit_the_limits(tmp_path):
    for chip in ("H100", "H200", "B200"):
        res = th.build(rich(), chip, TODAY, tmp_path / chip)
        post, reply = res["x_post"], res["x_reply"]
        assert chip in post and "becloudready" not in post and "http" not in post and len(post) <= dc.LONG_LIMIT
        assert "\n\n" in post and th.dc.TAIL in post                              # formatted: paragraphs, one caveat
        assert "Selling GPU inventory?" in reply and "/list-your-gpus?utm_source=x" in reply and dp.SITE in reply
        assert "Selling GPU inventory?" in res["linkedin_text"] and "/list-your-gpus?utm_source=linkedin" in res["linkedin_text"]
        assert len(reply) < 400 and res["style"] in dc.STYLES
        short = res["x_short"]
        assert len(short) <= 280 and short.split("\n")[0] == post.split("\n")[0] and "http" not in short


def test_every_slide_has_a_spec_for_the_node_renderer():
    data = rich()
    a = dp.analyse(data)
    for chip in th.CHIPS:
        slides = th.slides_for(a, data, chip)
        assert [s["spec"]["kind"] for s in slides] == ["bars", "hbars", "bars", "month", "trend"]  # no movers in a flat market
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


def test_shorten_keeps_headline_and_figures_and_drops_the_caveat():
    data = rich()
    a = dp.analyse(data)
    ctx = th.copy_context(a, data, "H100", TODAY)
    for style in dc.STYLES:
        for v in range(dc.VARIANTS):
            post = dc.compose(style, v, ctx)
            short = dc.shorten(post)
            assert len(short) <= 280 and short.startswith(post.split("\n")[0]) and dc.TAIL not in short
            assert ("$" in short or "%" in short or "no change" in short)                                        # at least some figures survive
