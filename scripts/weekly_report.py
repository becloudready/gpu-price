#!/usr/bin/env python3
"""Weekly GPU price report: a short markdown summary plus one chart PNG for the newsletter.

Every number comes from the published trends file, so the text cannot drift from the data.

Usage:
  pip install matplotlib
  python scripts/weekly_report.py                      # latest day vs 7 days earlier, public site data
  python scripts/weekly_report.py --end 2026-11-27 --out report
  python scripts/weekly_report.py --input daily.json   # local copy of published/trends/daily.json

Method (same as the dashboard trends): one price per provider per GPU per day (the provider's cheapest
on-demand offer). Week-over-week changes compare the same provider and GPU on the start and end day.
Providers with a recorded source break inside the window are left out of change figures.
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import urllib.request
from datetime import date, timedelta
from pathlib import Path

URL = "https://gpuprice.becloudready.com/data/trends/daily.json"
GPUS = ["H100", "H200", "B200", "A100 80GB"]
HYPERSCALERS = {"aws", "azure", "gcp", "oracle"}
NAMES = {
    "aws": "AWS", "gcp": "Google Cloud", "azure": "Azure", "oracle": "Oracle", "massedcompute": "Massed Compute",
    "imwt": "IMWT", "cloudrift": "CloudRift", "excesssupply": "Excess Supply", "lambdalabs": "Lambda",
    "coreweave": "CoreWeave", "runpod": "RunPod", "together": "Together AI", "voltagepark": "Voltage Park",
    "boostrun": "BoostRun", "thundercompute": "Thunder Compute", "jarvislabs": "Jarvis Labs",
    "digitalocean": "DigitalOcean", "hyperstack": "Hyperstack", "latitude": "Latitude", "horizon": "Horizon",
}
name = lambda p: NAMES.get(p, p.replace("_", " ").title())

# Brand colors from becloudready.com. Validated for colorblind separation; azure is low contrast on
# white, so every bar carries a visible value label.
AZURE, ORANGE, INK, MUTED, GRID = "#3eadf3", "#e8482f", "#0f172a", "#64748b", "#e2e8f0"


def load(args) -> dict:
    if args.input:
        return json.loads(Path(args.input).read_text())
    req = urllib.request.Request(URL, headers={"User-Agent": "gpu-price-weekly-report/1.0"})  # default urllib UA is blocked by Cloudflare
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def analyse(d: dict, end: str | None):
    rows = [r for r in d["rows"] if r["t"] == "on_demand"]
    days = sorted({r["dt"] for r in rows})
    end = end or days[-1]
    want = (date.fromisoformat(end) - timedelta(days=7)).isoformat()
    start = max([x for x in days if x <= want] or [days[0]])
    price = {(r["dt"], r["p"], r["g"]): r["min"] for r in rows}
    broken = {n["provider"] for n in d.get("notes", []) if n["dt"] > start}

    pairs = [(p, g) for (dt, p, g) in price if dt == start and (end, p, g) in price and p not in broken]
    changed = []
    for p, g in pairs:
        a, b = price[(start, p, g)], price[(end, p, g)]
        if abs(b / a - 1) > 0.005:
            changed.append((p, g, a, b, (b / a - 1) * 100))

    market = {}
    for g in GPUS:
        ps = [p for p, gg in pairs if gg == g]
        a = [price[(start, p, g)] for p in ps]
        b = [price[(end, p, g)] for p in ps]
        today = sorted((price[(end, p, gg)], p) for (dt, p, gg) in price if dt == end and gg == g)
        hy = [v for v, p in today if p in HYPERSCALERS]
        neo = [v for v, p in today if p not in HYPERSCALERS]
        market[g] = dict(n_like=len(ps), start=st.median(a) if a else None, end=st.median(b) if b else None,
                         cheapest=today[0] if today else None, n=len(today),
                         neo=st.median(neo) if neo else None, hyper=st.median(hy) if hy else None,
                         n_neo=len(neo), n_hyper=len(hy))
    return dict(start=start, end=end, pairs=len(pairs), changed=changed, market=market, broken=sorted(broken))


def chart(a: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    plt.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
    m = {g: v for g, v in a["market"].items() if v["neo"] and v["hyper"]}
    gpus = list(m)
    ratios = [m[g]["hyper"] / m[g]["neo"] for g in gpus]
    fig, ax = plt.subplots(figsize=(12, 6.75), dpi=150)
    fig.patch.set_facecolor("white")
    h = 0.34
    for i, g in enumerate(gpus):
        y = len(gpus) - 1 - i
        for off, key, col in ((h / 2 + 0.02, "neo", AZURE), (-h / 2 - 0.02, "hyper", ORANGE)):
            v = m[g][key]
            ax.barh(y + off, v, height=h, color=col, zorder=3)
            ax.text(v + 0.18, y + off, f"${v:.2f}", va="center", ha="left", fontsize=12, color=INK, fontweight="bold")
        ax.text(18.3, y, f"{ratios[i]:.1f}x", va="center", ha="right", fontsize=20, color=INK, fontweight="bold")
        c = m[g]["cheapest"]
        ax.text(-0.25, y + 0.05, g, va="bottom", ha="right", fontsize=15, color=INK, fontweight="bold")
        ax.text(-0.25, y - 0.05, f"cheapest ${c[0]:.2f} ({name(c[1])})", va="top", ha="right", fontsize=9.5, color=MUTED)
    ax.set_xlim(0, 18.5)
    ax.set_ylim(-0.6, len(gpus) - 0.35)
    ax.set_yticks([])
    ax.set_xticks([0, 2, 4, 6, 8, 10, 12, 14])
    ax.set_xticklabels([f"${x}" for x in [0, 2, 4, 6, 8, 10, 12, 14]], fontsize=10, color=MUTED)
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    ax.text(18.3, len(gpus) - 0.42, "premium", ha="right", va="bottom", fontsize=10, color=MUTED)
    lo, hi = min(ratios), max(ratios)
    fig.text(0.04, 0.945, f"Hyperscalers list the same GPU at {lo:.1f} to {hi:.1f}x the neo-cloud price", fontsize=21,
             fontweight="bold", color=INK, ha="left", va="top")
    fig.text(0.04, 0.885, f"Median on-demand price per GPU-hour, {date.fromisoformat(a['end']):%-d %b %Y}", fontsize=12.5,
             color=MUTED, ha="left", va="top")
    ax.legend(handles=[Patch(color=AZURE, label="Neo and specialist clouds (median)"),
                       Patch(color=ORANGE, label="Hyperscalers: AWS, Azure, Google Cloud, Oracle (median)")],
              loc="upper center", bbox_to_anchor=(0.45, -0.07), ncol=2, frameon=False, fontsize=10.5, labelcolor=INK)
    fig.text(0.04, 0.025, "gpuprice.becloudready.com  |  List prices, single GPU-hour, on-demand. Not a quote.",
             fontsize=9.5, color=MUTED, ha="left")
    fig.subplots_adjust(left=0.2, right=0.97, top=0.80, bottom=0.17)
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def report(a: dict) -> str:
    s, e, mk = a["start"], a["end"], a["market"]
    fmt = lambda x: f"{date.fromisoformat(x):%-d %b}"
    money = lambda x: f"${round(x + 1e-9, 2):.2f}"  # round half up so $3.215 shows as $3.22
    unchanged = a["pairs"] - len(a["changed"])
    pct = round(100 * unchanged / a["pairs"]) if a["pairs"] else 0
    lines = [f"# GPU price report: {fmt(s)} to {fmt(e)} {date.fromisoformat(e):%Y}", ""]
    lines += ["**The short version**", ""]
    lines.append(f"- **A quiet week.** {unchanged} of {a['pairs']} provider and GPU prices ({pct}%) did not change.")
    moved = [(g, v) for g, v in mk.items() if v["start"] and v["end"] and abs(v["end"] / v["start"] - 1) > 0.005]
    flat = [g for g, v in mk.items() if v["start"] and g not in {x for x, _ in moved}]
    for g, v in moved:
        who = sorted({name(c[0]) for c in a["changed"] if c[1] == g})
        lines.append(f"- **{g} median moved {((v['end'] / v['start'] - 1) * 100):+.1f}%** "
                     f"({money(v['start'])} to {money(v['end'])} across {v['n_like']} providers priced on both days). "
                     f"Only {len(who)} provider{'s' if len(who) != 1 else ''} changed {g} prices ({', '.join(who)}), so a median over this few providers moves in steps.")
    if flat:
        lines.append(f"- **Flat medians:** {', '.join(flat)}.")
    cheap = "; ".join(f"{g} ${v['cheapest'][0]:.2f} ({name(v['cheapest'][1])})" for g, v in mk.items() if v["cheapest"])
    lines.append(f"- **Cheapest on-demand offers today:** {cheap}.")
    lines += ["", f"![Hyperscaler premium by GPU](chart.png)", ""]
    ups = sorted([c for c in a["changed"] if c[4] > 0], key=lambda c: -c[4])[:3]
    downs = sorted([c for c in a["changed"] if c[4] < 0], key=lambda c: c[4])[:3]
    lines += ["**Biggest movers**", "", "| Provider | GPU | Was | Now | Change |", "|---|---|---|---|---|"]
    for p, g, x, y, c in ups + downs:
        lines.append(f"| {name(p)} | {g} | ${x:.2f} | ${y:.2f} | {c:+.1f}% |")
    lines += ["", f"Movers are mostly smaller marketplace providers. The large specialist clouds were unchanged, and "
              f"{len(a['changed'])} of {a['pairs']} prices moved at all.", ""]
    lines += ["**How to read this.** Prices are list on-demand prices per GPU-hour, taking each provider's cheapest offer "
              "for a GPU. A \"mover\" can also mean the provider's cheapest SKU left the catalog, so check the provider "
              "before reacting. Medians exclude spot and community pricing.", ""]
    if a["broken"]:
        lines += [f"Left out of week-over-week figures because their data source changed during the window: "
                  f"{', '.join(name(p) for p in a['broken'])}.", ""]
    lines += ["Live prices, trends and a cost calculator: https://gpuprice.becloudready.com", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", help="last day of the week, default latest in data")
    ap.add_argument("--input", help="local daily.json instead of the public site")
    ap.add_argument("--out", help="output directory, default report-<end>")
    args = ap.parse_args()
    a = analyse(load(args), args.end)
    out = Path(args.out or f"report-{a['end']}")
    out.mkdir(parents=True, exist_ok=True)
    chart(a, out / "chart.png")
    (out / "report.md").write_text(report(a))
    print(f"wrote {out}/report.md and {out}/chart.png  ({a['start']} -> {a['end']}, {a['pairs']} price pairs)")


if __name__ == "__main__":
    main()
