import random
import json
import re
from pathlib import Path

from gpuprice import daily_post as dp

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
    ts = (Path(__file__).parent.parent / "dashboard/src/lib/names.ts").read_text()
    block = re.search(r"PROVIDER_NAMES: Record<string, string> = \{(.*?)\};", ts, re.S).group(1)
    dash = dict(re.findall(r'(\w+): "([^"]+)"', block))
    assert dp.PROVIDER_NAMES == dash
    assert {k: v for k, v in dp.NAMES.items() if k in dash and k not in dp.SHORT} == {k: v for k, v in dash.items() if k not in dp.SHORT}


def test_last_post_deep_links_to_lead_gpu_with_utm_and_fits_limit():
    spec = market({("B200", "a"): series((3, 9.0), base=8.0)})
    posts = dp.build_thread(dp.analyse(daily_data(spec)))
    last = posts[-1]
    assert "/gpu/" in last and "utm_source=x" in last and "utm_campaign=daily_thread" in last
    assert len(last) <= dp.POST_LIMIT and not any("http" in p for p in posts[:-1])
    assert dp.gpu_url("A100 80GB").startswith("https://gpuprice.becloudready.com/gpu/a100?")


def test_variation_delay_and_contribution_ask():
    import random
    from datetime import date, timedelta
    a = dp.analyse(daily_data(market({("B200", "a"): series((3, 9.0), base=8.0)})))
    firsts = {dp.build_thread(a, random.Random(f"thread-{i}"))[0].split("\n")[0] for i in range(30)}
    assert len(firsts) >= 4
    for i in range(20):
        posts = dp.build_thread(a, random.Random(i))
        assert dp.check_thread(posts) is None and dp.REPO in posts[-1] and dp.SITE in posts[-1]
    d0 = date(2026, 12, 1)
    ds = [dp.post_delay_minutes((d0 + timedelta(days=i)).isoformat()) for i in range(120)]
    assert all(0 <= x <= dp.DELAY_MAX for x in ds)
    assert all(15 <= abs(b - a_) <= 20 for a_, b in zip(ds, ds[1:]))


def test_daily_first_post_carries_the_post_date():
    a = dp.analyse(daily_data(market()))
    posts = dp.build_thread(a, random.Random("thread-2026-12-03"), "2026-12-03")
    assert posts[0].split("\n")[0].endswith("(Dec 3)") and dp.check_thread(posts) is None
    assert "(Dec 3)" not in dp.build_thread(a)[0]  # no day given, no date
