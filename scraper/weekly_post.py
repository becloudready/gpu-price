#!/usr/bin/env python3
"""Build the weekly "GPU prices this week" chart and X thread text from the nightly snapshots.

Usage (from repo root):
  python -m scraper.weekly_post --current https://gpuprice.becloudready.com/data/latest/all.json \
      --previous https://gpuprice.becloudready.com/data/history/<7 days ago>/all.json \
      --out-dir weekly [--public-base URL] [--date YYYY-MM-DD]

--current/--previous take a local path or an http(s) URL.

Writes <out-dir>/<date>.png and <out-dir>/latest.json. If the sanity check fails, latest.json has
ok=false and a reason, and no image or thread is produced, so the poster stays silent.

Numbers: each provider contributes its cheapest in-stock on-demand price per GPU. The week-over-week
change is computed only over providers present in BOTH snapshots (at least 3), so a provider whose feed
appeared, disappeared or switched source never shows up as a price move.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

GPUS = ["H100", "H200", "B200", "B300", "A100 80GB", "GH200"]
MIN_COMMON = 3
MIN_GPUS = 4
H100_RANGE = (0.50, 20.0)
POST1_LIMIT = 280
# Public host for the PNG and latest.json: the weekly-charts branch of this (public) repo.
DEFAULT_PUBLIC_BASE = "https://raw.githubusercontent.com/becloudready/gpu-price/weekly-charts"

# Keep in sync with PROVIDER_NAMES in nextjs-dashboard/src/lib/pricing.ts (a test enforces it).
PROVIDER_NAMES = {
    "aws": "AWS",
    "azure": "Microsoft Azure",
    "gcp": "Google Cloud",
    "oracle": "Oracle Cloud",
    "runpod": "RunPod",
    "lambdalabs": "Lambda",
    "nebius": "Nebius",
    "verda": "Verda",
    "cloudrift": "CloudRift",
    "crusoe": "Crusoe",
    "denvr": "Denvr Dataworks",
    "massedcompute": "Massed Compute",
    "paperspace": "Paperspace",
    "hyperstack": "Hyperstack",
    "scaleway": "Scaleway",
    "linode": "Linode (Akamai)",
    "vultr": "Vultr",
    "boostrun": "BoostRun",
    "excesssupply": "Excess Supply",
}

NAVY, AZURE, ORANGE, GREY, MUTED = "#0B1B33", "#0078D4", "#D2401E", "#9AA4B2", "#5B6B7C"


def provider_name(pid: str) -> str:
    return PROVIDER_NAMES.get(pid, pid[:1].upper() + pid[1:])


def per_provider_cheapest(rows: list[dict]) -> dict[str, dict[str, tuple[float, str]]]:
    """{gpu: {provider: (price, provider)}} using only in-stock on-demand rows with a positive price."""
    out: dict[str, dict[str, float]] = {}
    for r in rows:
        gpu = r.get("gpu_model")
        price = r.get("price_per_gpu_hour_usd")
        if gpu not in GPUS or r.get("pricing") != "on_demand" or r.get("availability") == "out_of_stock":
            continue
        if not isinstance(price, (int, float)) or price <= 0:
            continue
        p = r["provider"]
        cur = out.setdefault(gpu, {})
        if p not in cur or price < cur[p]:
            cur[p] = float(price)
    return out


def analyse(current: list[dict], previous: list[dict] | None) -> list[dict]:
    cur = per_provider_cheapest(current)
    prev = per_provider_cheapest(previous or [])
    gpus = []
    for gpu in GPUS:
        offers = cur.get(gpu)
        if not offers:
            continue
        cheapest_p, cheapest = min(offers.items(), key=lambda kv: (kv[1], kv[0]))
        common = sorted(set(offers) & set(prev.get(gpu, {})))
        change = None
        if len(common) >= MIN_COMMON:
            a = statistics.median(prev[gpu][p] for p in common)
            b = statistics.median(offers[p] for p in common)
            change = round((b / a - 1) * 100, 1)
        gpus.append({
            "gpu": gpu,
            "cheapest_price": round(cheapest, 2),
            "cheapest_provider": provider_name(cheapest_p),
            "median_price": round(statistics.median(offers.values()), 2),
            "providers": len(offers),
            "common_providers": len(common),
            "change_pct": change,
        })
    return gpus


def sanity(gpus: list[dict]) -> str | None:
    if len(gpus) < MIN_GPUS:
        return f"only {len(gpus)} of {len(GPUS)} GPUs have offers (need {MIN_GPUS})"
    h100 = next((g for g in gpus if g["gpu"] == "H100"), None)
    if not h100:
        return "no H100 offers"
    lo, hi = H100_RANGE
    if not lo <= h100["cheapest_price"] <= hi:
        return f"H100 cheapest ${h100['cheapest_price']:.2f} outside ${lo:.2f} to ${hi:.2f}"
    return None


def money(x: float) -> str:
    return f"${x:.2f}"


def pct(x: float) -> str:
    return "flat" if round(x, 1) == 0 else f"{x:+.1f}%"


def build_thread(gpus: list[dict]) -> list[str]:
    movers = sorted((g for g in gpus if g["change_pct"] is not None and round(g["change_pct"], 1) != 0),
                    key=lambda g: -abs(g["change_pct"]))[:2]
    cheap = [f"{g['gpu']} {money(g['cheapest_price'])} {g['cheapest_provider']}" for g in gpus]
    mover_lines = [f"{g['gpu']} {money(g['median_price'])} {pct(g['change_pct'])}" for g in movers]

    def render(c: list[str], m: list[str]) -> str:
        text = "GPU prices this week (on-demand, $/GPU-hr)\n\nCheapest:\n" + "\n".join(c)
        if m:
            text += "\n\nMedian across providers, vs last week:\n" + "\n".join(m)
        return text

    while len(render(cheap, mover_lines)) > POST1_LIMIT and mover_lines:
        mover_lines.pop()
    while len(render(cheap, mover_lines)) > POST1_LIMIT and len(cheap) > 1:
        cheap.pop()
    post1 = render(cheap, mover_lines)
    post2 = ("Daily on-demand prices for 30+ GPUs across neoclouds and hyperscalers, updated every day:\n"
             "https://gpuprice.becloudready.com")
    return [post1, post2]


def draw_chart(gpus: list[dict], date: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Patch

    plt.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor="white")

    fig.text(0.05, 0.93, "GPU prices this week", fontsize=34, fontweight="bold", color=NAVY, va="top")
    fig.text(0.05, 0.855, f"Median on-demand price per GPU-hour across providers, week ending {date}",
             fontsize=15, color=MUTED, va="top")

    ax = fig.add_axes([0.14, 0.17, 0.43, 0.6], facecolor="white")
    n = len(gpus)
    top = max(g["median_price"] for g in gpus)
    ys = list(range(n - 1, -1, -1))

    def colour(ch):
        if ch is None or round(ch, 1) == 0:
            return GREY
        return ORANGE if ch > 0 else AZURE

    for y, g in zip(ys, gpus):
        ax.barh(y, g["median_price"], height=0.56, color=colour(g["change_pct"]), zorder=3)
        label = money(g["median_price"])
        ch = g["change_pct"]
        label += "   " + (pct(ch) if ch is not None else "n/a")
        ax.text(g["median_price"] + top * 0.02, y, label, va="center", ha="left", fontsize=15,
                fontweight="bold", color=NAVY)
    ax.set_yticks(ys)
    ax.set_yticklabels([g["gpu"] for g in gpus], fontsize=17, fontweight="bold", color=NAVY)
    ax.set_xlim(0, top * 1.55)
    ax.set_ylim(-0.6, n - 0.4)
    ax.set_xticks([])
    ax.tick_params(length=0, pad=10)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.grid(False)
    fig.legend(handles=[Patch(color=ORANGE, label="Up vs last week"), Patch(color=AZURE, label="Down"),
                        Patch(color=GREY, label="Flat or not comparable")],
               loc="lower left", bbox_to_anchor=(0.1, 0.075), ncol=3, frameon=False, fontsize=12,
               labelcolor=MUTED)

    panel = FancyBboxPatch((0.62, 0.12), 0.33, 0.69, boxstyle="round,pad=0,rounding_size=0.02",
                           transform=fig.transFigure, facecolor=NAVY, edgecolor="none")
    fig.add_artist(panel)
    fig.text(0.64, 0.775, "CHEAPEST RIGHT NOW", fontsize=15, fontweight="bold", color="#8EC5F5", va="top")
    row_h = 0.595 / max(n, 6)
    for i, g in enumerate(gpus):
        y = 0.715 - i * row_h
        fig.text(0.64, y, g["gpu"], fontsize=18, fontweight="bold", color="white", va="top")
        fig.text(0.935, y, money(g["cheapest_price"]), fontsize=18, fontweight="bold", color="white",
                 va="top", ha="right")
        fig.text(0.64, y - 0.037, g["cheapest_provider"], fontsize=12.5, color=GREY, va="top")

    fig.text(0.05, 0.03, "Source: gpuprice.becloudready.com", fontsize=13, color=MUTED, va="bottom")
    fig.text(0.95, 0.03, "beCloudReady", fontsize=15, fontweight="bold", color=NAVY, va="bottom", ha="right")
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def load_rows(path: str | None) -> list[dict] | None:
    if not path:
        return None
    try:
        if path.startswith(("http://", "https://")):
            # Cloudflare blocks the default urllib User-Agent
            req = urllib.request.Request(path, headers={"User-Agent": "gpu-price-weekly-post/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
        else:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, list) else None


def build(current: list[dict], previous: list[dict] | None, date: str, public_base: str, out_dir: Path) -> dict:
    gpus = analyse(current, previous)
    reason = sanity(gpus)
    result = {"date": date, "ok": reason is None, "reason": reason, "gpus": gpus, "image_url": None, "thread": None}
    out_dir.mkdir(parents=True, exist_ok=True)
    if reason is None:
        draw_chart(gpus, date, out_dir / f"{date}.png")
        result["image_url"] = f"{public_base.rstrip('/')}/{date}.png"
        result["thread"] = build_thread(gpus)
    (out_dir / "latest.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--current", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--out-dir", default="weekly")
    ap.add_argument("--public-base", default=DEFAULT_PUBLIC_BASE)
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    args = ap.parse_args()

    current = load_rows(args.current)
    if current is None:
        raise SystemExit(f"cannot read current snapshot: {args.current}")
    previous = load_rows(args.previous)
    if args.previous and previous is None:
        print(f"WARN  previous snapshot {args.previous} missing or unreadable; no week-over-week change")
    res = build(current, previous, args.date, args.public_base, Path(args.out_dir))
    if res["ok"]:
        print(f"ok    {args.out_dir}/{args.date}.png and latest.json")
    else:
        print(f"FAIL  sanity check: {res['reason']}; wrote latest.json with ok=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
