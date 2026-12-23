#!/usr/bin/env python3
"""Plain-language image set for the daily post, one chip a day, for readers who are not data people.

Usage (from repo root):
  python -m gpuprice.daily_themes --input https://gpuprice.becloudready.com/data/trends/daily.json --out-dir samples
  (add --chip H100|H200|B200 to force one; default is the rotation for --date)

Slides available: the price range, a ranking of the cheapest providers, big-name clouds against the rest, the cost
of a month and one line chart of several chips. daily_copy picks a style for the date (question, ranking, line, big
names, month), which decides the lead chart and the wording, so no two days look alike. Writes a PNG per slide, the same
slides as a PDF (LinkedIn document carousel) and <chip>.json with a narrative and alt text per slide, a LinkedIn
caption, and the X post: one long post with up to 3 images (x_post) and a reply carrying the links (x_reply). The sanity checks of daily_post apply.

The daily workflow runs it with --latest daily/latest.json after daily_post: the set is added as latest.json's
"carousel" field (null only when the day's data is not ok or the set fails its checks).
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from gpuprice import daily_copy as dc
from gpuprice import daily_post as dp

CHIPS = ["H100", "H200", "B200"]  # rotated daily
TREND_CHIPS = {"B200": "#FF4D8D", "H200": "#FFB020", "H100": "#22D3EE", "A100 80GB": "#8B5CF6"}  # colours on dark
TREND_DAYS = 56
MIN_TREND = 4  # providers listed at both ends before a trend line is drawn
HOURS = 730  # in a month
POLL_GPUS = 8  # the cluster size in the poll style
NIGHT, GREY = "#0B1020", "#CBD5E1"
CAVEAT = "Published list prices. Networking, storage, support and minimum order differ between companies."


def pick_chip(data: dict, day: str, end: str | None = None) -> str:
    """The chips in turn, by date. Market moves no longer replace the day's post (they tripped on 9 of 14 days and
    made every post the same weekly chart); they are the "moves" style and a line in the other styles."""
    return CHIPS[date.fromisoformat(day).toordinal() % len(CHIPS)]


# ---------------------------------------------------------------- numbers

def facts(a: dict, chip: str) -> dict:
    g = a["gpus"][chip]
    items = sorted(g["prices"].items(), key=lambda kv: (kv[1], kv[0]))
    big = {p: v for p, v in items if p in dp.HYPERSCALERS}
    other = [v for p, v in items if p not in dp.HYPERSCALERS]
    return {"chip": chip, "n": len(items), "low": items[0], "high": items[-1], "typical": g["median"], "big": big,
            "big_typical": statistics.median(big.values()) if len(big) >= 2 else None,
            "other_typical": statistics.median(other) if other else None}


def premium(ratio: float) -> str:
    return "about twice as much" if 1.9 <= ratio <= 2.15 else f"{(ratio - 1) * 100:.0f}% more"


def month(price: float) -> str:
    return f"${round(price * HOURS, -2):,.0f}"


def trend_series(data: dict, end: str) -> list[dict]:
    """Typical price per chip over time, at the providers listed on both the first and last day. A day on which one
    of them has no reading is left out: a missing reading is not a price change."""
    first = (date.fromisoformat(end) - timedelta(days=TREND_DAYS)).isoformat()
    broken = {n["provider"] for n in data.get("notes", []) if n["dt"] > first}
    out = []
    for chip in TREND_CHIPS:
        price = {(r["dt"], r["p"]): r["min"] for r in data["rows"]
                 if r["g"] == chip and r["t"] == "on_demand" and first <= r["dt"] <= end}
        days = sorted({d for d, _ in price})
        if len(days) < 2 or days[-1] != end:
            continue
        same = [p for p in {p for _, p in price} if (days[0], p) in price and (end, p) in price and p not in broken]
        if len(same) < MIN_TREND:
            continue
        points = [(d, statistics.median(price[(d, p)] for p in same)) for d in days
                  if all((d, p) in price for p in same)]
        out.append({"chip": chip, "n": len(same), "points": points,
                    "pct": (points[-1][1] / points[0][1] - 1) * 100})
    return out


def change_word(pct: float) -> str:
    return "no change" if abs(pct) < 1 else f"{'up' if pct > 0 else 'down'} {abs(pct):.0f}%"


def trend_headline(series: list[dict]) -> str:
    moved = [s for s in series if abs(s["pct"]) >= 1]
    if not moved:
        return "AI chip rental prices\nhave not moved"
    if len(moved) == 1:
        s = moved[0]
        return f"Only the {s['chip'].split()[0]} moved:\n{change_word(s['pct'])}"
    ups = sum(s["pct"] > 0 for s in moved)
    way = "up" if ups == len(moved) else "down" if ups == 0 else "on the move"
    return f"{len(moved)} of {len(series)} AI chips\nare {way}"


# ---------------------------------------------------------------- drawing

def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["text.parse_math"] = False  # two "$" in one label must not start math mode
    return plt


def _canvas(title: str, sub: str, end: str, bg: str = "white", ink: str = dp.INK, muted: str = dp.MUTED):
    fig = _plt().figure(figsize=(8, 10), dpi=135, facecolor=bg)
    fig.text(0.06, 0.955, title, fontsize=28, fontweight="bold", color=ink, va="top", linespacing=1.15)
    fig.text(0.06, 0.83, sub, fontsize=15, color=muted, va="top", linespacing=1.4)
    d = date.fromisoformat(end)
    fig.text(0.06, 0.03, "gpuprice.becloudready.com", fontsize=14, fontweight="bold", color=dp.ORANGE)
    fig.text(0.94, 0.03, f"Published prices, {d:%b} {d.day}", fontsize=12, color=muted, ha="right")
    return fig


def _big_bars(fig, items: list[tuple]) -> None:
    """A few wide bars with large figures: (label, value, colour)."""
    ax = fig.add_axes((0.06, 0.15, 0.88, 0.57))
    top = max(v for _, v, _ in items)
    for i, (_, v, colour) in enumerate(items):
        ax.bar(i, v, 0.66, color=colour)
        ax.text(i, v + top * 0.025, dp.money(v), ha="center", va="bottom", fontsize=25, fontweight="bold", color=dp.INK)
    ax.set_xticks(range(len(items)), [label for label, _, _ in items], fontsize=15, color=dp.INK, linespacing=1.4)
    ax.set_ylim(0, top * 1.15)
    ax.set_yticks([])
    ax.tick_params(length=0, pad=10)
    for spine in ax.spines.values():
        spine.set_visible(False)


def draw_trend(series: list[dict], end: str):
    """Glowing lines on a dark background. Height shows which chip costs more; labels give the change."""
    import matplotlib.dates as mdates
    import matplotlib.patheffects as pe

    first = date.fromisoformat(min(s["points"][0][0] for s in series))
    weeks = round((date.fromisoformat(end) - first).days / 7)
    fig = _canvas(trend_headline(series), f"Typical rental price, last {weeks} weeks\nHigher line = costs more", end,
                  bg=NIGHT, ink="white", muted="#94A3B8")
    ax = fig.add_axes((0.06, 0.13, 0.66, 0.6), facecolor=NIGHT)
    top = max(v for s in series for _, v in s["points"])
    for s in sorted(series, key=lambda s: -s["points"][-1][1]):
        colour = TREND_CHIPS[s["chip"]]
        x = [date.fromisoformat(d) for d, _ in s["points"]]
        y = [v for _, v in s["points"]]
        for width, alpha in ((18, 0.07), (11, 0.12), (7, 0.2)):  # glow
            ax.plot(x, y, color=colour, lw=width, alpha=alpha, solid_capstyle="round")
        ax.plot(x, y, color=colour, lw=4, solid_capstyle="round", path_effects=[pe.Normal()])
        ax.fill_between(x, y, color=colour, alpha=0.07)
        ax.scatter([x[-1]], [y[-1]], s=130, color=colour, edgecolor="white", linewidth=2, zorder=5, clip_on=False)
        for dy, text, size, weight in ((top * 0.012, s["chip"].split()[0], 21, "bold"),
                                       (-top * 0.034, change_word(s["pct"]), 13, "normal")):
            ax.annotate(text, (x[-1], y[-1] + dy), xytext=(16, 0), textcoords="offset points", fontsize=size,
                        fontweight=weight, color=colour, va="center", annotation_clip=False)
    ax.set_xlim(first, date.fromisoformat(end))
    ax.set_ylim(0, top * 1.1)
    ax.set_yticks([])
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.tick_params(length=0, labelsize=15, pad=10, colors="#94A3B8")
    for name, spine in ax.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color("#334155")
    return fig


# ---------------------------------------------------------------- slides
# A slide is {"key", "narrative", "alt", "draw": () -> figure}. Narratives carry no URL.

def slides_for(a: dict, data: dict, chip: str, with_trend: bool = True) -> list[dict]:
    if chip not in a["gpus"]:
        return []
    f, end = facts(a, chip), a["end"]
    (low_p, low), (high_p, high) = f["low"], f["high"]
    cheap, dear = dp.provider_name(low_p), dp.provider_name(high_p)

    def draw_range():
        fig = _canvas(f"Renting one {chip}:\n{dp.money(low)} to {dp.money(high)} an hour",
                      f"The same AI chip, priced by {f['n']} companies", end)
        _big_bars(fig, [(f"Cheapest\n{cheap}", low, dp.AZURE), ("Typical", f["typical"], GREY),
                        (f"Most expensive\n{dear}", high, dp.ORANGE)])
        return fig

    foot = f"Published prices, {date.fromisoformat(end):%b} {date.fromisoformat(end).day}"
    slides = [{"key": "range", "draw": draw_range,
               "spec": {"kind": "bars", "title": [f"Renting one {chip}:", f"{dp.money(low)} to {dp.money(high)} an hour"],
                        "accents": [chip], "sub": [f"The same AI chip, priced by {f['n']} companies"], "footer": foot,
                        "bars": [{"label": ["Cheapest", cheap], "value": low, "text": dp.money(low), "tone": "low"},
                                 {"label": ["Typical"], "value": f["typical"], "text": dp.money(f["typical"]), "tone": "mid"},
                                 {"label": ["Most expensive", dear], "value": high, "text": dp.money(high), "tone": "high"}]},
               "narrative": f"Renting one {chip} costs {dp.money(low)} an hour at {cheap} and {dp.money(high)} at "
                            f"{dear}. Typical across {f['n']} companies: {dp.money(f['typical'])}.",
               "alt": f"Three bars: cheapest {dp.money(low)}, typical {dp.money(f['typical'])}, most expensive "
                      f"{dp.money(high)} per hour for one {chip}."}]

    ranked = sorted(a["gpus"][chip]["prices"].items(), key=lambda kv: (kv[1], kv[0]))[:6]
    if len(ranked) >= 4:
        rank_names = [dp.provider_name(p) for p, _ in ranked]

        def draw_ranking():
            fig = _canvas(f"Cheapest {chip}\nright now", f"Price to rent one {chip} for an hour\nLowest {len(ranked)} of {f['n']} companies", end)
            ax = fig.add_axes((0.3, 0.15, 0.62, 0.57))
            top = ranked[-1][1]
            for i, (_, v) in enumerate(reversed(ranked)):
                ax.barh(i, v, 0.66, color=dp.AZURE if i == len(ranked) - 1 else GREY)
                ax.text(v + top * 0.02, i, dp.money(v), va="center", fontsize=22, fontweight="bold", color=dp.INK)
            ax.set_yticks(range(len(ranked)), list(reversed(rank_names)), fontsize=17, color=dp.INK)
            ax.set_xlim(0, top * 1.3)
            ax.set_xticks([])
            ax.tick_params(length=0, pad=10)
            for spine in ax.spines.values():
                spine.set_visible(False)
            return fig

        slides.append({"key": "ranking", "draw": draw_ranking,
                       "spec": {"kind": "hbars", "title": [f"Cheapest {chip}", "right now"], "accents": [chip],
                                "sub": [f"Price to rent one {chip} for an hour", f"Lowest {len(ranked)} of {f['n']} companies"], "footer": foot,
                                "bars": [{"label": n, "value": v, "text": dp.money(v), "tone": "low" if i == 0 else "mid"}
                                         for i, (n, (_, v)) in enumerate(zip(rank_names, ranked))]},
                       "narrative": f"Cheapest {chip} rentals: " + ", ".join(f"{n} {dp.money(v)}" for n, (_, v) in zip(rank_names[:3], ranked[:3]))
                                    + f" an hour. Typical across {f['n']} companies: {dp.money(f['typical'])}.",
                       "alt": f"Horizontal bars of the {len(ranked)} lowest hourly prices for one {chip}: "
                              + ", ".join(f"{n} {dp.money(v)}" for n, (_, v) in zip(rank_names, ranked)) + "."})

    big, other = f["big_typical"], f["other_typical"]
    if big and other and big / other >= 1.1:
        names = ", ".join(dp.provider_name(p) for p in f["big"])
        words = premium(big / other)

        def draw_big():
            fig = _canvas(f"Big-name clouds charge\n{words}",
                          f"Typical price to rent one {chip} for an hour\nBig names here: {names}", end)
            _big_bars(fig, [("Other\nGPU clouds", other, dp.AZURE), ("Big-name\nclouds", big, dp.ORANGE)])
            return fig

        slides.append({"key": "big-names", "draw": draw_big,
                       "spec": {"kind": "bars", "title": ["Big-name clouds charge", words], "accents": [words],
                                "sub": [f"Typical price to rent one {chip} for an hour", f"Big names here: {names}"], "footer": foot,
                                "bars": [{"label": ["Other", "GPU clouds"], "value": other, "text": dp.money(other), "tone": "low"},
                                         {"label": ["Big-name", "clouds"], "value": big, "text": dp.money(big), "tone": "high"}]},
                       "narrative": f"Big-name clouds ({names}) typically charge {dp.money(big)} an hour for one {chip}. "
                                    f"Other GPU clouds: {dp.money(other)}.",
                       "alt": f"Two bars: other GPU clouds {dp.money(other)}, big-name clouds {dp.money(big)}."})

    def draw_month():
        fig = _canvas(f"One {chip}, rented\nall month", f"Same chip, running day and night ({HOURS} hours)", end)
        for y, label, price, colour, who in [(0.62, "Cheapest", low, dp.AZURE, cheap),
                                             (0.34, "Most expensive", high, dp.ORANGE, dear)]:
            fig.text(0.5, y + 0.09, f"{label}: {who}", ha="center", fontsize=18, color=dp.INK)
            fig.text(0.5, y, month(price), ha="center", va="center", fontsize=84, fontweight="bold", color=colour)
        fig.text(0.5, 0.17, f"Difference: about {month(high - low)} a month, per chip", ha="center", fontsize=18,
                 fontweight="bold", color=dp.INK)
        return fig

    slides.append({"key": "month", "draw": draw_month,
                   "spec": {"kind": "month", "title": [f"One {chip}, rented", "all month"], "accents": [chip],
                            "sub": [f"Same chip, running day and night ({HOURS} hours)"], "footer": foot,
                            "items": [{"label": f"Cheapest: {cheap}", "text": month(low), "tone": "low"},
                                      {"label": f"Most expensive: {dear}", "text": month(high), "tone": "high"}],
                            "diff": f"Difference: about {month(high - low)} a month, per chip"},
                   "narrative": f"Run one {chip} all month: about {month(low)} at the cheapest, {month(high)} at the most "
                                "expensive. List prices, before any discount.",
                   "alt": f"Monthly cost of one {chip}: {month(low)} against {month(high)}."})

    movers = dp.mover_events(a, 6)
    if len(movers) >= 3:
        rows = [{"label": f"{e['name']} {e['gpu']}", "value": round(e["pct"], 1), "text": f"{e['pct']:+.0f}%",
                 "sub": f"{dp.money(e['from'])} to {dp.money(e['to'])}", "tone": "high" if e["pct"] > 0 else "low"} for e in movers]

        def draw_movers():
            fig = _canvas("Biggest price\nmoves this week", "Change in listed price, last 7 days\nUp = costs more", end)
            ax = fig.add_axes((0.06, 0.15, 0.88, 0.57))
            top = max(abs(r["value"]) for r in rows)
            for i, r in enumerate(reversed(rows)):
                ax.barh(i, r["value"], 0.6, color=dp.ORANGE if r["value"] > 0 else dp.AZURE)
                ax.text(r["value"] + (top * 0.03 if r["value"] > 0 else -top * 0.03), i, r["text"], va="center",
                        ha="left" if r["value"] > 0 else "right", fontsize=20, fontweight="bold", color=dp.INK)
                ax.text(0, i + 0.42, f"{r['label']}  {r['sub']}", fontsize=13, color=dp.MUTED, va="bottom")
            ax.axvline(0, color=GREY, lw=2)
            ax.set_xlim(-top * 1.35, top * 1.35)
            ax.set_ylim(-0.6, len(rows) - 0.1)
            ax.axis("off")
            return fig

        slides.append({"key": "movers", "draw": draw_movers,
                       "spec": {"kind": "movers", "title": ["Biggest price", "moves this week"], "accents": ["moves"],
                                "sub": ["Change in listed price, last 7 days", "Up = costs more"], "footer": foot, "bars": rows},
                       "narrative": "Biggest price moves this week: " + ", ".join(
                           f"{r['label']} {r['text']}" for r in rows[:3]) + ".",
                       "alt": "Bars showing the change in listed price over 7 days: " + ", ".join(
                           f"{r['label']} {r['text']} ({r['sub']})" for r in rows) + "."})

    series = trend_series(data, end) if with_trend else []
    if len(series) >= 2:
        summary = ", ".join(f"{s['chip'].split()[0]} {change_word(s['pct'])}" for s in series)
        head = trend_headline(series).split("\n")
        moved = [s for s in series if abs(s["pct"]) >= 1]
        accents = [moved[0]["chip"].split()[0], change_word(moved[0]["pct"])] if len(moved) == 1 else [head[1]]
        first = date.fromisoformat(min(s["points"][0][0] for s in series))
        weeks = round((date.fromisoformat(end) - first).days / 7)
        slides.append({"key": "trend", "draw": lambda: draw_trend(series, end),
                       "spec": {"kind": "trend", "title": head, "accents": accents, "footer": foot,
                                "sub": [f"Typical rental price, last {weeks} weeks", "Higher line = costs more"],
                                "series": [{"name": s["chip"].split()[0], "label": change_word(s["pct"]),
                                            "points": [[d, v] for d, v in s["points"]]} for s in series]},
                       "narrative": f"How rental prices moved over recent weeks: {summary}. Compares only companies "
                                    "listed for the whole period.",
                       "alt": f"Line chart of typical rental prices: {summary}."})
    return slides


# ---------------------------------------------------------------- output

def copy_context(a: dict, data: dict, chip: str, today: str) -> dict:
    """Numbers for daily_copy.compose, all from the same facts the slides use."""
    f = facts(a, chip)
    (low_p, low), (high_p, high) = f["low"], f["high"]
    series = trend_series(data, a["end"])
    first = date.fromisoformat(min(x["points"][0][0] for x in series)) if series else None
    big, other = f["big_typical"], f["other_typical"]
    show_big = bool(big and other and big / other >= 1.1)
    return {"chip": chip, "article": "an" if chip[0] in "AH" else "a", "n": f["n"], "day": dp.day_label(today),
            "cheap": dp.provider_name(low_p), "dear": dp.provider_name(high_p), "low": dp.money(low), "high": dp.money(high),
            "typical": dp.money(f["typical"]), "ratio": high / low, "month_low": month(low), "month_high": month(high),
            "month_gap": month(high - low), "ranking": [(dp.provider_name(p), dp.money(v)) for p, v in
                                                       sorted(a["gpus"][chip]["prices"].items(), key=lambda kv: (kv[1], kv[0]))[:5]],
            "big": dp.money(big) if show_big else None, "other": dp.money(other) if show_big else None,
            "big_names": ", ".join(dp.provider_name(p) for p in f["big"]), "premium": premium(big / other) if show_big else "",
            "trend": [(x["chip"].split()[0], change_word(x["pct"])) for x in series],
            "weeks": round((date.fromisoformat(a["end"]) - first).days / 7) if first else 0,
            "same": min((x["n"] for x in series), default=0),
            "movers": [{"name": e["name"], "gpu": e["gpu"], "from": dp.money(e["from"]), "to": dp.money(e["to"]),
                        "pct": f"{e['pct']:+.0f}%", "arrow": "▲" if e["pct"] > 0 else "▼"} for e in dp.mover_events(a, 5)],
            "poll_n": POLL_GPUS, "poll_low": month(low * POLL_GPUS), "poll_typ": month(f["typical"] * POLL_GPUS),
            "poll_high": month(high * POLL_GPUS),
            "also": [(c, dp.money(a["gpus"][c]["cheapest"]), dp.provider_name(a["gpus"][c]["cheapest_provider"]))
                     for c in CHIPS if c != chip and c in a["gpus"]]}


def site_link(source: str, chip: str) -> str:
    return f"{dp.SITE}/?utm_source={source}&utm_medium=social&utm_campaign=daily_{chip.lower()}"


def check_slides(slides: list[dict]) -> str | None:
    if len(slides) < 2:
        return f"only {len(slides)} slide(s), need at least 2"
    for s in slides:
        if len(s["narrative"]) > dp.POST_LIMIT:
            return f"{s['key']}: narrative is {len(s['narrative'])} characters"
    return None


def check_post(post: str | None, reply: str | None) -> str | None:
    if not post or not reply:
        return "no X post"
    if len(post) > dc.LONG_LIMIT:
        return f"X post is {len(post)} characters"
    if "http" in post or "becloudready" in post:
        return "X post contains a URL (links go in the reply)"
    if dp.SITE not in reply:
        return "X reply has no site URL"
    return None


# Written for suppliers, the people we want leads from; the rest of the post is what buyers read.
SELLER_X = "Selling GPU inventory? List idle GPU capacity, bare metal or GPU servers:"
SELLER_LINKEDIN = ("Selling GPU inventory? If you have idle GPU capacity, bare metal GPU clusters or GPU servers to sell "
                   "or rent out, list them with us. We review every supplier before anything is published:")
HASHTAGS = "#GPUCloud #BareMetal #GPUServers"


def supplier_link(source: str, chip: str) -> str:
    return (f"https://gpuprice.becloudready.com/list-your-gpus"
            f"?utm_source={source}&utm_medium=social&utm_campaign=daily_{chip.lower()}")


CHARTS_DIR = Path(__file__).resolve().parents[2] / "charts"


def render_with_node(slides: list[dict], out_dir: Path, res: dict) -> bool:
    """Redraw the slide images with charts/render.mjs (Chart.js in headless Chrome) over the matplotlib ones, and
    rebuild the PDF from them. Any failure leaves the matplotlib images and PDF exactly as they were."""
    import shutil
    import subprocess
    import tempfile

    if not (CHARTS_DIR / "render.mjs").exists() or not shutil.which("node"):
        print("node renderer unavailable: using the matplotlib charts")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "spec.json"
        names = [e["file"] for e in res["slides"]]
        spec.write_text(json.dumps({"slides": [{"file": n, **s["spec"]} for n, s in zip(names, slides)]}), encoding="utf-8")
        run = subprocess.run(["node", str(CHARTS_DIR / "render.mjs"), str(spec), tmp + "/img"],
                             capture_output=True, text=True, timeout=600)
        if run.returncode != 0:
            msg = f"node renderer failed (exit {run.returncode}): {(run.stderr or run.stdout).strip()[-400:]}"
            print(f"::warning::{msg}" if os.environ.get("GITHUB_ACTIONS") else msg)
            return False
        plt = _plt()
        from matplotlib.backends.backend_pdf import PdfPages

        with PdfPages(Path(tmp) / "set.pdf") as pdf:
            for n in names:
                fig = plt.figure(figsize=(8, 10), dpi=135)
                ax = fig.add_axes((0, 0, 1, 1))
                ax.axis("off")
                ax.imshow(plt.imread(Path(tmp) / "img" / n), aspect="auto")
                pdf.savefig(fig)
                plt.close(fig)
        for n in names:
            shutil.copyfile(Path(tmp) / "img" / n, out_dir / n)
        shutil.copyfile(Path(tmp) / "set.pdf", out_dir / res["pdf"])
    return True


def build(data: dict, chip: str, today: str, out_dir: Path, end: str | None = None, renderer: str = "matplotlib") -> dict:
    a = dp.analyse(data, end)
    reason = dp.sanity(a, today)
    slides = [] if reason else slides_for(a, data, chip)
    style = variant = None
    if slides:
        style, variant = dc.style_for(today, {s["key"] for s in slides})
        slides = dc.order_slides(slides, style)
    reason = reason or check_slides(slides)
    res = {"date": today, "data_date": a["end"], "chip": chip, "ok": reason is None, "reason": reason,
           "style": style, "variant": variant, "slides": [], "pdf": None, "linkedin_text": None, "x_post": None, "x_short": None, "x_reply": None}
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = chip.lower()
    res["renderer"] = None
    if reason is None:
        plt = _plt()
        from matplotlib.backends.backend_pdf import PdfPages

        res["pdf"] = f"{today}-{slug}.pdf"
        with PdfPages(out_dir / res["pdf"]) as pdf:
            for i, s in enumerate(slides, 1):
                name = f"{today}-{slug}-{i}-{s['key']}.png"
                fig = s["draw"]()
                fig.savefig(out_dir / name, facecolor=fig.get_facecolor())
                pdf.savefig(fig, facecolor=fig.get_facecolor())
                plt.close(fig)
                res["slides"].append({"file": name, "narrative": s["narrative"], "alt": s["alt"]})
        res["renderer"] = "matplotlib"
        if renderer in ("node", "auto") and render_with_node(slides, out_dir, res):
            res["renderer"] = "node"
        elif renderer == "node":
            raise RuntimeError("node renderer requested but it failed")
        ctx = copy_context(a, data, chip, today)
        post = dc.compose(style, variant, ctx)
        opener = post.split("\n", 1)[0]
        res["linkedin_text"] = "\n\n".join([opener, *(s["narrative"] for s in slides), CAVEAT,
                                            f"Click through the charts. Live prices:\n{site_link('linkedin', chip)}",
                                            f"{SELLER_LINKEDIN}\n{supplier_link('linkedin', chip)}", HASHTAGS])
        # One long post carrying every image, then one reply with the links (the post itself has none).
        res["x_post"], res["x_short"] = post, dc.shorten(post)
        res["x_reply"] = dc.reply(variant, chip, site_link("x", chip), supplier_link("x", chip), SELLER_X)
        bad = check_post(res["x_post"], res["x_reply"])
        if bad:
            res.update(ok=False, reason=bad, x_post=None, x_short=None, x_reply=None)
    (out_dir / f"{slug}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


def attach(latest: Path, data: dict, public_base: str, renderer: str = "matplotlib") -> str:
    """Add today's set to daily_post's latest.json. Returns what happened, for the log."""
    res = json.loads(latest.read_text(encoding="utf-8"))
    res["carousel"] = None
    note = "no carousel: the daily post itself is not ok"
    if res.get("ok"):
        today = res["date"]
        chip = pick_chip(data, today, res["data_date"])
        folder = f"carousel/{today}"
        made = build(data, chip, today, latest.parent / folder, res["data_date"], renderer)
        note = f"no carousel: {made['reason']}"
        if made["ok"]:
            base = f"{public_base.rstrip('/')}/{folder}"
            slides = [{"image_url": f"{base}/{s['file']}", "alt": s["alt"]} for s in made["slides"]]
            res["carousel"] = {
                "chip": chip, "slides": slides, "pdf_url": f"{base}/{made['pdf']}",
                "pdf_title": f"{chip} rental prices, {dp.day_label(today)}",
                "thumbnail_url": slides[0]["image_url"], "linkedin_text": made["linkedin_text"],
                "style": made["style"], "x_post": made["x_post"],  # one post carrying all slides
                "x_short": made["x_short"], "x_reply": made["x_reply"],  # second post: the links, text only
            }
            note = f"carousel: {chip}, {len(slides)} slides, drawn with {made['renderer']}"
    latest.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return note


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=f"{dp.SITE}/data/trends/daily.json")
    ap.add_argument("--out-dir", default="daily")
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--end", help="last data day, default the latest in the data")
    ap.add_argument("--chip", choices=CHIPS)
    ap.add_argument("--renderer", choices=["matplotlib", "node", "auto"], default="auto",
                    help="node = Chart.js in headless Chrome (charts/); auto falls back to matplotlib if that fails")
    ap.add_argument("--latest", help="add today's set to this latest.json from daily_post")
    ap.add_argument("--public-base", default=dp.DEFAULT_PUBLIC_BASE)
    args = ap.parse_args()
    data = dp.load(args.input)
    if args.latest:
        print(attach(Path(args.latest), data, args.public_base, args.renderer))
        return 0
    chip = args.chip or pick_chip(data, args.date, args.end)
    res = build(data, chip, args.date, Path(args.out_dir), args.end, args.renderer)
    print(f"ok    {chip}: {len(res['slides'])} slides" if res["ok"] else f"FAIL  {chip}: {res['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
