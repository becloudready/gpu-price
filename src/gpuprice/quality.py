"""Data quality checks. Pure functions: rows in, findings out, no IO.

A `fail` finding blocks the job's rows from entering the lake for the day (the job is
marked failed and latest/ carries its last good rows forward as stale). A `warn` is
published but recorded in the run manifest so it can be reviewed and trended.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field, asdict

from gpuprice import schema

# Tunables. Kept in one place so they are reviewed together, not scattered.
MAX_QUARANTINE_FAIL = 0.10      # >10% of a job's rows out of bounds: the parser is probably wrong
MIN_HISTORY_DAYS = 3            # days of history before row-count checks apply
ROWCOUNT_FAIL_BELOW = 0.70      # valid rows < 70% of trailing median
ROWCOUNT_WARN_ABOVE = 1.60
PRICE_JUMP = 0.40               # per-SKU day-over-day change counted as a jump
PRICE_JUMP_MIN_MATCHED = 20     # need this many matched SKUs to judge a systematic shift
PRICE_JUMP_FAIL_SHARE = 0.25    # >25% of matched SKUs jumping: unit/currency/parser bug
CONSISTENCY_TOL = 0.02
VRAM_NULL_WARN = 0.30

_KNOWN_MODELS = set(schema._MODELS.values()) | {
    f"{m} {v}GB" for m, vs in schema._VRAM_VARIANTS.items() for v in vs}


@dataclass
class Finding:
    severity: str            # "warn" | "fail"
    check: str
    message: str
    detail: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _valid_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def split_invalid(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Separate rows that violate the basic contract (these are quarantined)."""
    good, bad = [], []
    for r in rows:
        ok = (r.get("provider") and r.get("gpu_model") and r.get("instance_type")
              and isinstance(r.get("gpu_count"), int) and r["gpu_count"] >= 1
              and _valid_number(r.get("price_per_gpu_hour_usd")) and r["price_per_gpu_hour_usd"] > 0
              and _valid_number(r.get("instance_price_usd_per_hour")))
        (good if ok else bad).append(r)
    return good, bad


def run_checks(rows: list[dict], quarantined: list[dict], *, min_rows: int,
               prev_rows: list[dict] | None, rowcount_history: list[int]) -> list[Finding]:
    from gpuprice.lake import sku_key
    f: list[Finding] = []
    n = len(rows)

    if n < min_rows:
        f.append(Finding("fail", "min_rows", f"only {n} valid rows, expected >= {min_rows}", {"rows": n, "min_rows": min_rows}))

    total = n + len(quarantined)
    if quarantined:
        share = len(quarantined) / total
        f.append(Finding("fail" if share > MAX_QUARANTINE_FAIL else "warn", "quarantine",
                         f"{len(quarantined)} of {total} rows quarantined ({share:.0%})", {"count": len(quarantined)}))

    keys = [sku_key(r) for r in rows]
    dups = sorted({k for k in keys if keys.count(k) > 1})
    if dups:
        f.append(Finding("fail", "duplicate_sku", f"{len(dups)} duplicate SKU keys", {"examples": dups[:5]}))

    incons = [r for r in rows if abs(r["price_per_gpu_hour_usd"] * r["gpu_count"] - r["instance_price_usd_per_hour"])
              > CONSISTENCY_TOL * max(1.0, r["instance_price_usd_per_hour"])]
    if incons:
        f.append(Finding("fail" if len(incons) / max(n, 1) > 0.05 else "warn", "price_consistency",
                         f"{len(incons)} rows where per-GPU price x count != instance price",
                         {"examples": [sku_key(r) for r in incons[:5]]}))

    unknown = sorted({r["gpu_model"] for r in rows} - _KNOWN_MODELS)
    if unknown:
        f.append(Finding("warn", "unknown_model", f"{len(unknown)} GPU model names not in the canonical table", {"models": unknown[:20]}))

    if n:
        null_vram = sum(1 for r in rows if not r.get("vram_gb")) / n
        if null_vram > VRAM_NULL_WARN:
            f.append(Finding("warn", "null_rate_vram", f"{null_vram:.0%} of rows have no vram_gb", {}))

    hist = [h for h in rowcount_history if h]
    if len(hist) >= MIN_HISTORY_DAYS:
        med = statistics.median(hist)
        if n < ROWCOUNT_FAIL_BELOW * med:
            f.append(Finding("fail", "rowcount_drop", f"{n} rows vs trailing median {med:.0f} (<{ROWCOUNT_FAIL_BELOW:.0%})",
                             {"rows": n, "median": med}))
        elif n > ROWCOUNT_WARN_ABOVE * med:
            f.append(Finding("warn", "rowcount_spike", f"{n} rows vs trailing median {med:.0f}", {"rows": n, "median": med}))

    if prev_rows:
        prev = {r["sku_key"]: r["price_per_gpu_hour_usd"] for r in prev_rows}
        jumps, matched = [], 0
        for r, k in zip(rows, keys):
            p = prev.get(k)
            if p:
                matched += 1
                ch = r["price_per_gpu_hour_usd"] / p - 1
                if abs(ch) > PRICE_JUMP:
                    jumps.append((k, round(p, 4), r["price_per_gpu_hour_usd"]))
        if matched >= PRICE_JUMP_MIN_MATCHED and len(jumps) / matched > PRICE_JUMP_FAIL_SHARE:
            f.append(Finding("fail", "price_shift", f"{len(jumps)} of {matched} matched SKUs moved >{PRICE_JUMP:.0%} vs previous day",
                             {"examples": jumps[:5]}))
        elif jumps:
            f.append(Finding("warn", "price_jump", f"{len(jumps)} SKUs moved >{PRICE_JUMP:.0%} vs previous day",
                             {"examples": jumps[:10]}))
    return f


def status_of(findings: list[Finding]) -> str:
    if any(x.severity == "fail" for x in findings):
        return "failed"
    return "warn" if findings else "ok"
