"""Pipeline behaviour with injected failures: the gates must hold and the lake must stay honest."""

import json

import pytest

from gpuprice import ingest as ing, lake, quality, registry
from gpuprice.schema import Offer
from gpuprice.storage import LocalStore


def offer(i=0, price=2.0, **kw):
    base = dict(provider="p", instance_type=f"inst-{i}", gpu_model="H100", gpu_count=1, price_per_gpu_hour_usd=price,
                instance_price_usd_per_hour=price, region="r", regions={"r": price}, vram_gb=80)
    base.update(kw)
    return Offer(**base)


def use_jobs(monkeypatch, **fetchers):
    jobs = {n: registry.Job(n, f, 3, "direct_api") for n, f in fetchers.items()}
    monkeypatch.setattr(registry, "build", lambda: jobs)


def latest(store):
    return json.loads(store.get("latest/all.json"))


def test_happy_path_writes_partition_manifest_and_latest(tmp_path, monkeypatch):
    use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(5)])
    store = LocalStore(tmp_path)
    m = ing.ingest(store, dt="2026-01-01")
    assert m["summary"] == {"ok": 1, "warn": 0, "failed": 0}
    assert len(lake.read_parquet(store.get(lake.offers_key("2026-01-01", "a")))) == 5
    assert len(latest(store)) == 5 and json.loads(store.get("latest/meta.json"))["stale_jobs"] == []


def test_failed_job_leaves_gap_and_latest_carries_forward_stale(tmp_path, monkeypatch):
    store = LocalStore(tmp_path)
    use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(5)])
    ing.ingest(store, dt="2026-01-01")

    def boom(raw): raise RuntimeError("upstream down")
    use_jobs(monkeypatch, a=boom)
    m = ing.ingest(store, dt="2026-01-02")
    assert m["jobs"]["a"]["status"] == "failed" and "upstream down" in m["jobs"]["a"]["error"]
    assert store.get(lake.offers_key("2026-01-02", "a")) is None          # honest gap, nothing fabricated
    rows = latest(store)
    assert len(rows) == 5 and all(r["stale"] for r in rows)                 # carried forward, flagged
    meta = json.loads(store.get("latest/meta.json"))
    assert meta["stale_jobs"] == ["a"] and meta["jobs"][0]["data_date"] == "2026-01-01"


def test_too_few_rows_fails_and_blocks_write(tmp_path, monkeypatch):
    use_jobs(monkeypatch, a=lambda raw: [offer(0)])
    store = LocalStore(tmp_path)
    m = ing.ingest(store, dt="2026-01-01")
    assert m["jobs"]["a"]["status"] == "failed"
    assert any(f["check"] == "min_rows" for f in m["jobs"]["a"]["findings"])
    assert store.get(lake.offers_key("2026-01-01", "a")) is None


def test_rowcount_drop_vs_trailing_median_fails(tmp_path, monkeypatch):
    store = LocalStore(tmp_path)
    for d in ("2026-01-01", "2026-01-02", "2026-01-03"):
        use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(20)])
        ing.ingest(store, dt=d)
    use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(8)])      # 8 < 70% of 20
    m = ing.ingest(store, dt="2026-01-04")
    assert m["jobs"]["a"]["status"] == "failed"
    assert any(f["check"] == "rowcount_drop" for f in m["jobs"]["a"]["findings"])


def test_systematic_price_shift_fails_single_jump_only_warns(tmp_path, monkeypatch):
    store = LocalStore(tmp_path)
    use_jobs(monkeypatch, a=lambda raw: [offer(i, 2.0) for i in range(30)])
    ing.ingest(store, dt="2026-01-01")
    # unit bug: every price x100
    use_jobs(monkeypatch, a=lambda raw: [offer(i, 4.0) for i in range(30)])
    assert ing.ingest(store, dt="2026-01-02")["jobs"]["a"]["status"] == "failed"
    # a single SKU repricing is real market movement: warn, still published
    use_jobs(monkeypatch, a=lambda raw: [offer(i, 2.0 if i else 5.0) for i in range(30)])
    m = ing.ingest(store, dt="2026-01-03")
    assert m["jobs"]["a"]["status"] == "warn" and store.get(lake.offers_key("2026-01-03", "a"))


def test_out_of_bounds_rows_are_quarantined_not_published(tmp_path, monkeypatch):
    rows = [offer(i) for i in range(30)] + [offer(99, 0.01)]               # H100 at $0.01 is implausible
    use_jobs(monkeypatch, a=lambda raw: rows)
    store = LocalStore(tmp_path)
    m = ing.ingest(store, dt="2026-01-01")
    assert m["jobs"]["a"]["quarantined"] == 1 and m["jobs"]["a"]["status"] == "warn"
    assert len(lake.read_parquet(store.get(lake.offers_key("2026-01-01", "a")))) == 30
    assert json.loads(store.get("quarantine/dt=2026-01-01/job=a.json"))[0]["instance_type"] == "inst-99"


def test_primary_failure_uses_fallback_and_records_it(tmp_path, monkeypatch):
    def primary(raw): raise RuntimeError("endpoint changed")
    monkeypatch.setattr(registry, "build", lambda: {"a": registry.Job("a", primary, 3, "direct_api", fallback=lambda raw: [offer(i) for i in range(5)])})
    m = ing.ingest(LocalStore(tmp_path), dt="2026-01-01")
    assert m["jobs"]["a"]["status"] == "ok" and m["jobs"]["a"]["used_fallback"] and "endpoint changed" in m["jobs"]["a"]["primary_error"]


def test_one_failing_job_does_not_block_others(tmp_path, monkeypatch):
    def boom(raw): raise RuntimeError("x")
    use_jobs(monkeypatch, bad=boom, good=lambda raw: [offer(i, provider="g") for i in range(5)])
    m = ing.ingest(LocalStore(tmp_path), dt="2026-01-01")
    assert m["summary"] == {"ok": 1, "warn": 0, "failed": 1}


def test_only_flag_does_not_rebuild_latest(tmp_path, monkeypatch):
    use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(5)])
    store = LocalStore(tmp_path)
    ing.ingest(store, only=["a"], dt="2026-01-01")
    assert store.get("latest/all.json") is None


def test_spot_rows_never_reach_all_json(tmp_path, monkeypatch):
    rows = [offer(i) for i in range(5)] + [offer(i, 1.0, pricing="spot") for i in range(5)]
    use_jobs(monkeypatch, a=lambda raw: rows)
    store = LocalStore(tmp_path)
    ing.ingest(store, dt="2026-01-01")
    assert {r["pricing"] for r in latest(store)} == {"on_demand"}
    assert len(json.loads(store.get("latest/alt_pricing.json"))) == 5


def test_invalid_rows_split_out():
    good, bad = quality.split_invalid([
        {"provider": "p", "gpu_model": "H100", "instance_type": "i", "gpu_count": 1, "price_per_gpu_hour_usd": 2.0, "instance_price_usd_per_hour": 2.0},
        {"provider": "p", "gpu_model": "H100", "instance_type": "i", "gpu_count": 0, "price_per_gpu_hour_usd": 2.0, "instance_price_usd_per_hour": 2.0},
        {"provider": "p", "gpu_model": "H100", "instance_type": "i", "gpu_count": 1, "price_per_gpu_hour_usd": float("nan"), "instance_price_usd_per_hour": 2.0},
    ])
    assert len(good) == 1 and len(bad) == 2


def test_legacy_import(tmp_path):
    from gpuprice import legacy
    store = LocalStore(tmp_path / "lake")
    row = dict(provider="p", instance_type="i", gpu_model="H100", gpu_count=1, price_per_gpu_hour_usd=2.0, instance_price_usd_per_hour=2.0)
    old = {"provider": "p", "gpu_model": "H100", "price": "2.0"}                     # pre-contract format
    r = legacy.import_day(store, "2025-05-01", lambda dt: json.dumps([row, old]).encode())
    assert r == {"dt": "2025-05-01", "status": "imported", "rows": 1, "skipped": 1}
    assert legacy.import_day(store, "2025-05-02", lambda dt: None)["status"] == "missing"


def test_freshness_command(tmp_path, monkeypatch, capsys):
    from gpuprice import cli
    use_jobs(monkeypatch, a=lambda raw: [offer(i) for i in range(5)])
    assert cli.main(["--local-dir", str(tmp_path), "freshness"]) == 1           # nothing ingested yet
    cli.main(["--local-dir", str(tmp_path), "ingest"])
    assert cli.main(["--local-dir", str(tmp_path), "freshness"]) == 0
    assert cli.main(["--local-dir", str(tmp_path), "freshness", "--max-age-hours", "0"]) == 1


def test_legacy_v0_format_archived_not_imported(tmp_path):
    import json
    from gpuprice import legacy
    from gpuprice.storage import LocalStore
    store = LocalStore(tmp_path)
    old = json.dumps([{"provider": "lambda", "product": "NVIDIA H100 SXM", "gpu_count": None,
                       "price_per_hour_usd": 3.67}]).encode()
    r = legacy.import_day(store, "2026-02-05", lambda dt: old)
    assert r["status"] == "archived_v0"
    assert store.get("archive/legacy_v0/dt=2026-02-05/all.json") == old
    assert store.list("offers/") == []


def test_trends_exclude_legacy_runpod_and_prefer_live(tmp_path):
    from gpuprice import ingest, lake
    from gpuprice.storage import LocalStore
    store = LocalStore(tmp_path)
    def rec(provider, job, price):
        return lake.to_record({"provider": provider, "instance_type": "x", "gpu_model": "H100", "gpu_count": 1,
                               "price_per_gpu_hour_usd": price, "instance_price_usd_per_hour": price, "pricing": "on_demand",
                               "vram_gb": 80, "region": "r", "regions": {}}, dt="2026-11-01", run_id="r", observed_at="t", job=job)
    store.put(lake.offers_key("2026-11-01", "legacy"), lake.write_parquet([rec("runpod", "legacy", 0.34), rec("aws", "legacy", 6.88)]))
    rows = ingest.trend_rows(store, "2026-11-01")
    assert [(r["p"], r["min"]) for r in rows] == [("aws", 6.88)]
    store.put(lake.offers_key("2026-11-01", "gpuhunt-aws"), lake.write_parquet([rec("aws", "gpuhunt-aws", 7.0)]))
    assert [(r["p"], r["min"]) for r in ingest.trend_rows(store, "2026-11-01")] == [("aws", 7.0)]
