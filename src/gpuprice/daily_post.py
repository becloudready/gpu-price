#!/usr/bin/env python3
"""Build the daily "GPU prices this week" X thread (text plus one chart) from the site's trends data.

Usage (from repo root):
  python -m gpuprice.daily_post --input https://gpuprice.becloudready.com/data/trends/daily.json --out-dir daily

--input takes a local path or an http(s) URL. Writes <out-dir>/<date>.png and <out-dir>/latest.json.
If a sanity check fails, latest.json has ok=false and a reason, and no image or thread is produced, so the
poster stays silent.

Method (same as the dashboard trends): one price per provider per GPU per day, the provider's cheapest
on-demand offer. The medians are over all providers listing the GPU. The week-over-week change and the
named moves are like-for-like: only providers priced on both the start day and the end day count, and a
provider with a recorded source break inside the window is left out.

Thread: post 1 (headline, key moves, chart), one post each for H100 and B200, one to three posts for other
GPUs with price action, and a last post with the site URL. Posts 1 to n-1 contain no URL or domain.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

CHART_GPUS = ["H100", "B200"]  # shown in the chart and always get their own post
FLAGSHIP = ["H100", "H200", "B200", "B300", "A100 80GB", "GH200"]  # eligible for the key-moves list
WINDOW_DAYS = 7
MIN_PROVIDERS = 5  # a GPU needs this many providers today to get a post
MIN_COMMON = 3  # like-for-like set size needed to state a median change
FLAT_PCT = 1.0  # a median move smaller than this is called flat
MOVE_PCT = 2.0  # a provider move smaller than this is not named
ACTION_PCT = 3.0  # an extra-GPU post needs a median or provider move of at least this
BIG_MOVE_PCT = 40.0  # moves at least this large are published but listed under "warnings"
BROAD_MIN = 3  # a provider that moved this many GPUs gets one repricing post instead of one mention per GPU
MAX_POSTS = 7
POST_LIMIT = 280
LONG_LIMIT = 1500  # the single long X post (paid account); the old thread's posts joined must fit
H100_RANGE = (0.50, 20.0)
HYPERSCALERS = {"aws", "azure", "gcp", "oracle"}
SITE = "https://labagent.dev"  # where the posts link: GPU price pages moved here from gpuprice.becloudready.com
PRICES = f"{SITE}/gpus"  # the live GPU price home page
DATA_SITE = "https://gpuprice.becloudready.com"  # still serves the /data feed the posts are built from
REPO = "https://github.com/becloudready/gpu-price"
DEFAULT_PUBLIC_BASE = "https://raw.githubusercontent.com/becloudready/gpu-price/weekly-charts"

# Display names. Keep in sync with PROVIDER_NAMES in nextjs-dashboard/src/lib/names.ts, except for the
# deliberate short forms in SHORT (a test enforces this).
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
    "coreweave": "CoreWeave",
    "together": "Together AI",
    "jarvislabs": "Jarvis Labs",
    "thundercompute": "Thunder Compute",
    "digitalocean": "DigitalOcean",
    "voltagepark": "Voltage Park",
    "koyeb": "Koyeb",
    "civo": "Civo",
}
SHORT = {"oracle": "Oracle", "denvr": "Denvr"}
EXTRA_NAMES = {
    "coreweave": "CoreWeave", "voltagepark": "Voltage Park", "thundercompute": "Thunder Compute",
    "jarvislabs": "Jarvis Labs", "together": "Together AI", "digitalocean": "DigitalOcean", "imwt": "IMWT",
    "koyeb": "Koyeb", "civo": "Civo", "latitude": "Latitude", "horizon": "Horizon",
}
NAMES = {**PROVIDER_NAMES, **SHORT, **EXTRA_NAMES}

AZURE, ORANGE, SLATE, INK, MUTED, GRID = "#3EADF3", "#E8482F", "#475569", "#0F172A", "#64748B", "#E2E8F0"


def provider_name(pid: str) -> str:
    return NAMES.get(pid, pid[:1].upper() + pid[1:])


def money(x: float) -> str:
    return f"${round(x + 1e-9, 2):.2f}"  # round half up so $6.155 shows as $6.16


def day_label(d: str) -> str:
    return f"{date.fromisoformat(d):%b} {date.fromisoformat(d).day}"


# ---------------------------------------------------------------- analysis

def load(path: str) -> dict:
    if path.startswith(("http://", "https://")):
        req = urllib.request.Request(path, headers={"User-Agent": "gpu-price-daily-post/1.0"})  # default UA is blocked
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    return json.loads(Path(path).read_text(encoding="utf-8"))


def analyse(data: dict, end: str | None = None, window: int = WINDOW_DAYS) -> dict:
    rows = [r for r in data["rows"] if r["t"] == "on_demand"]
    days = sorted({r["dt"] for r in rows})
    end = end or days[-1]
    want = (date.fromisoformat(end) - timedelta(days=window)).isoformat()
    start = max([d for d in days if d <= want] or [days[0]])
    price = {(r["dt"], r["p"], r["g"]): r["min"] for r in rows}
    notes = data.get("notes", [])
    broken = {n["provider"] for n in notes if n["dt"] > start}
    dynamic = {n["provider"] for n in notes if "dynamic" in n.get("note", "").lower()}
    in_window = [d for d in days if start < d <= end]

    gpus: dict[str, dict] = {}
    for g in sorted({r["g"] for r in rows}):
        today = {p: v for (d, p, gg), v in price.items() if d == end and gg == g}
        if len(today) < MIN_PROVIDERS:
            continue
        common = sorted(p for p in today if (start, p, g) in price and p not in broken)
        change = start_med = end_med = None
        if len(common) >= MIN_COMMON:
            start_med = statistics.median(price[(start, p, g)] for p in common)
            end_med = statistics.median(price[(end, p, g)] for p in common)
            change = round((end_med / start_med - 1) * 100, 2)
        events = []
        for p in common:
            a, b = price[(start, p, g)], price[(end, p, g)]
            pct = (b / a - 1) * 100
            if abs(pct) < MOVE_PCT:
                continue
            when, prev = end, a
            for d in in_window:  # last day the price changed
                if (d, p, g) in price:
                    if price[(d, p, g)] != prev:
                        when = d
                    prev = price[(d, p, g)]
            events.append({"gpu": g, "provider": p, "name": provider_name(p), "from": a, "to": b, "pct": pct,
                           "date": when, "dynamic": p in dynamic})
        cheapest_p, cheapest = min(today.items(), key=lambda kv: (kv[1], kv[0]))
        hyper = today.get("aws")
        gpus[g] = {
            "gpu": g, "prices": today, "providers": len(today), "median": statistics.median(today.values()),
            "common": len(common), "start_median": start_med, "end_median": end_med, "change_pct": change,
            "cheapest": cheapest, "cheapest_provider": cheapest_p, "aws": hyper, "events": events,
        }
    return {"start": start, "end": end, "gpus": gpus, "broken": sorted(broken), "dynamic": sorted(dynamic)}


def named_events(g: dict, skip: set | frozenset = frozenset()) -> list[dict]:
    """Moves worth naming: not from dynamic-pricing providers, biggest dollar move first."""
    return sorted((e for e in g["events"] if not e["dynamic"] and e["provider"] not in skip),
                  key=lambda e: -abs(e["to"] - e["from"]))


def mover_events(a: dict, limit: int = 6) -> list[dict]:
    """The week's biggest flagship price moves, one per provider and GPU, for a chart. Moves of BIG_MOVE_PCT or more
    are left out: they are published as warnings to check, not as news."""
    out = [e for name, g in a["gpus"].items() if name in FLAGSHIP for e in named_events(g)
           if MOVE_PCT <= abs(e["pct"]) < BIG_MOVE_PCT]
    return sorted(out, key=lambda e: -abs(e["pct"]))[:limit]


def action(g: dict, skip: set | frozenset = frozenset()) -> float:
    ev = [abs(e["pct"]) for e in named_events(g, skip)]
    chg = abs(g["change_pct"] or 0)
    return max([chg if chg >= FLAT_PCT else 0] + ev)


def broad_providers(a: dict) -> dict[str, list[dict]]:
    """Providers that moved BROAD_MIN or more GPUs: {provider: events}."""
    by: dict[str, list[dict]] = {}
    for g in a["gpus"].values():
        for e in named_events(g):
            by.setdefault(e["provider"], []).append(e)
    return {p: ev for p, ev in by.items() if len(ev) >= BROAD_MIN}


def sanity(a: dict, today: str) -> str | None:
    gp = a["gpus"]
    if date.fromisoformat(a["end"]) < date.fromisoformat(today) - timedelta(days=1):
        return f"data is stale: latest day {a['end']}, today {today}"
    missing = [g for g in CHART_GPUS if g not in gp]
    if missing:
        return f"not enough providers for {', '.join(missing)}"
    lo, hi = H100_RANGE
    h = gp["H100"]["cheapest"]
    if not lo <= h <= hi:
        return f"H100 cheapest ${h:.2f} outside ${lo:.2f} to ${hi:.2f}"
    if len([g for g in FLAGSHIP if g in gp]) < 4:
        return "fewer than 4 flagship GPUs have enough providers"
    return None


# ---------------------------------------------------------------- text

def state(g: dict) -> str:
    c = g["change_pct"]
    if c is None:
        return "not comparable"
    if abs(c) < FLAT_PCT:
        return "flat"
    return f"{'up' if c > 0 else 'down'} {abs(c):.1f}%"


def pick(rng: random.Random | None, options: list[str]) -> str:
    """Choose one phrasing. With no rng (tests, ad hoc use) the first option is returned, so output is stable."""
    return options[0] if rng is None else rng.choice(options)


HEADLINES = ["GPU prices this week: {body}", "Weekly GPU price check: {body}", "This week in GPU pricing: {body}",
             "GPU price watch, 7-day view: {body}", "Cloud GPU prices over the past week: {body}"]
MOVES_LABELS = ["Key moves:", "Biggest moves:", "What changed:", "Who moved:"]
NO_MOVES = ["No provider changed a flagship GPU price", "No flagship GPU list prices changed at any provider",
            "Flagship GPU list prices held steady across providers"]
MEDIAN_INTROS = ["{gpu}: the median across {n} providers", "{gpu} median across {n} providers",
                 "Across {n} providers, the {gpu} median"]
ALL_WEEK = [" all week.", " through the whole week.", " for the full seven days."]
CHEAPEST = ["Cheapest:", "Lowest listed:", "Best price:", "Cheapest listed:"]
HYPER = [" AWS is at {x}, {rel}.", " AWS lists it at {x}, {rel}.", " For comparison, AWS charges {x}, {rel}."]
REPRICE = ["{name}'s listed on-demand prices changed on {n} GPUs{when}: {items}{more}.",
           "{name} repriced {n} GPUs{when}: {items}{more}.",
           "{name} changed list prices on {n} GPUs{when}: {items}{more}."]
LAST_GPU = ["{gpu} prices across {p} providers, with history and a cost calculator:\n{url}",
            "Compare all {p} {gpu} providers, with price history:\n{url}",
            "Live {gpu} prices from {p} providers, refreshed daily:\n{url}"]
LAST_HOME = ["Daily on-demand prices for 30+ GPUs across neoclouds and hyperscalers:\n{url}",
             "Every GPU, every provider, refreshed daily:\n{url}",
             "Track 30+ GPUs across neoclouds and hyperscalers:\n{url}"]


CONTRIBUTE = ["Missing a provider or a wrong price? Open source, PRs welcome:\n{repo}",
              "See bad data or a cloud we miss? Open an issue or PR:\n{repo}",
              "Know a GPU cloud we do not track? Contributions welcome:\n{repo}"]


def headline(a: dict, rng: random.Random | None = None) -> str:
    sts = [(x, state(a["gpus"][x])) for x in CHART_GPUS]
    if len({s for _, s in sts}) == 1:
        body = f"{' and '.join(x for x, _ in sts)} {sts[0][1]}"
    else:
        body = ", ".join(f"{x} {s}" for x, s in sts)
    return pick(rng, HEADLINES).format(body=body)


def key_moves(a: dict, n: int = 3) -> list[str]:
    """One line per provider: its biggest flagship move, plus a count of its other moved GPUs."""
    allev: dict[str, list[dict]] = {}
    for g in a["gpus"].values():
        for e in named_events(g):
            allev.setdefault(e["provider"], []).append(e)
    lines = []
    for p, ev in allev.items():
        flag = [e for e in ev if e["gpu"] in FLAGSHIP]
        if not flag:
            continue
        top = max(flag, key=lambda e: abs(e["pct"]))
        more = len(ev) - 1
        tail = f" and {more} more GPU{'s' if more != 1 else ''}" if more else ""
        lines.append((abs(top["pct"]), f"{top['name']} {top['gpu']} {money(top['from'])} to {money(top['to'])}{tail} ({day_label(top['date'])})"))
    return [t for _, t in sorted(lines, reverse=True)[:n]]


def post1(a: dict, rng: random.Random | None = None, day: str | None = None) -> str:
    """First post. `day` is the date the thread is posted; when given it ends the headline, e.g. "(Dec 3)"."""
    moves = key_moves(a)
    head, label, none = headline(a, rng), pick(rng, MOVES_LABELS), pick(rng, NO_MOVES)
    if day:
        head = f"{head} ({day_label(day)})"

    def render(m: list[str]) -> str:
        body = "\n".join(m) if m else none
        return f"{head}\n\n{label}\n{body}"

    while len(render(moves)) > POST_LIMIT and moves:
        moves.pop()
    return render(moves)


def hyper_clause(g: dict, rng: random.Random | None = None) -> str:
    if not g["aws"]:
        return ""
    r = g["aws"] / g["median"]
    rel = "about twice the median" if 1.85 <= r <= 2.15 else f"{r:.1f}x the median"
    return pick(rng, HYPER).format(x=money(g["aws"]), rel=rel)


def gpu_post(g: dict, skip: set | frozenset = frozenset(), rng: random.Random | None = None) -> str:
    n = g["common"] if g["common"] >= MIN_COMMON else g["providers"]
    ev = named_events(g, skip)[:2]
    s, e_ = g["start_median"], g["end_median"]
    flat = g["change_pct"] is None or abs(g["change_pct"]) < FLAT_PCT
    if flat:
        unchanged = s is None or money(s) == money(e_)
        verb = "stayed at" if unchanged else "was little changed at"
        intro = pick(rng, MEDIAN_INTROS).format(gpu=g["gpu"], n=n)
        text = f"{intro} {verb} {money(g['median'])} per GPU-hour"
        text += (". " + "; ".join(f"{x['name']} went from {money(x['from'])} to {money(x['to'])} on {day_label(x['date'])}"
                                  for x in ev) + ".") if ev else pick(rng, ALL_WEEK)
    else:
        verb = "rose" if g["change_pct"] > 0 else "fell"
        intro = pick(rng, MEDIAN_INTROS).format(gpu=g["gpu"], n=n)
        text = f"{intro} {verb} from {money(s)} to {money(e_)}"
        if len(ev) == 1:
            x = ev[0]
            text += f" on {day_label(x['date'])}, when {x['name']}'s {g['gpu']} went from {money(x['from'])} to {money(x['to'])}."
        elif ev:
            text += " this week, after " + " and ".join(
                f"{x['name']}'s {g['gpu']} went from {money(x['from'])} to {money(x['to'])} on {day_label(x['date'])}"
                for x in ev) + "."
        else:
            text += " this week."
    hc = hyper_clause(g, rng)
    text += f" {pick(rng, CHEAPEST)} {money(g['cheapest'])} ({provider_name(g['cheapest_provider'])})." + hc
    if len(text) > POST_LIMIT:  # drop the hyperscaler clause, then the second move
        text = text.replace(hc, "") if hc else text
    return text


def repricing_post(provider: str, events: list[dict], rng: random.Random | None = None) -> str:
    events = sorted(events, key=lambda e: -abs(e["pct"]))
    dates = {e["date"] for e in events}
    when = f" on {day_label(events[0]['date'])}" if len(dates) == 1 else " this week"
    name = events[0]["name"]
    tmpl = pick(rng, REPRICE)

    def render(k: int) -> str:
        items = ", ".join(f"{e['gpu']} {money(e['from'])} to {money(e['to'])}" for e in events[:k])
        more = f" (+{len(events) - k} more)" if len(events) > k else ""
        return tmpl.format(name=name, n=len(events), when=when, items=items, more=more)

    k = len(events)
    while len(render(k)) > POST_LIMIT and k > 1:
        k -= 1
    return render(k)


def pick_extras(a: dict, skip: set, limit: int, minimum: int) -> list[str]:
    """Other GPUs with price action (not counting moves already told in a repricing post)."""
    others = [g for name, g in a["gpus"].items() if name not in CHART_GPUS]
    acted = sorted((g for g in others if action(g, skip) >= ACTION_PCT),
                   key=lambda g: (-action(g, skip), -g["providers"]))
    chosen = acted[:limit]
    if len(chosen) < minimum:  # keep the thread at five posts: add the best-covered quiet GPU
        rest = sorted((g for g in others if g not in chosen), key=lambda g: (g["gpu"] not in FLAGSHIP, -g["providers"]))
        chosen += rest[:minimum - len(chosen)]
    return [g["gpu"] for g in chosen]


def gpu_url(gpu: str) -> str:
    """Deep link to the page for one GPU, tagged so the daily thread's traffic is measurable."""
    slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"\s+\d+\s?GB$", "", gpu, flags=re.I).lower()).strip("-")  # pages are per family
    return f"{SITE}/gpu/{slug}?utm_source=x&utm_medium=social&utm_campaign=daily_thread"


def last_post(gpu: dict | None = None, rng: random.Random | None = None) -> str:
    """Closing post with the only URL in the thread: the lead GPU's page, else the home page."""
    if gpu:
        main = pick(rng, LAST_GPU).format(gpu=gpu["gpu"], p=gpu["providers"], url=gpu_url(gpu["gpu"]))
    else:
        main = pick(rng, LAST_HOME).format(url=PRICES)
    return f"{main}\n\n{pick(rng, CONTRIBUTE).format(repo=REPO)}"


def build_thread(a: dict, rng: random.Random | None = None, day: str | None = None) -> list[str]:
    order = sorted(CHART_GPUS, key=lambda x: -action(a["gpus"][x]))  # biggest mover first
    broad = broad_providers(a)
    top = max(broad, key=lambda p: len(broad[p])) if broad else None
    repricing = [repricing_post(top, broad[top], rng)] if top else []
    skip = {top} if top else set()
    room = MAX_POSTS - (1 + len(order) + len(repricing) + 1)
    minimum = max(0, 5 - (1 + len(order) + len(repricing) + 1))
    extras = pick_extras(a, skip, room, minimum)
    return ([post1(a, rng, day)] + [gpu_post(a["gpus"][x], rng=rng) for x in order] + repricing
            + [gpu_post(a["gpus"][x], skip, rng) for x in extras]
            + [last_post(a["gpus"][order[0]] if order else None, rng)])


# ---------------------------------------------------------------- schedule

DELAY_EPOCH = date(2026, 1, 1)
DELAY_MAX = 45  # minutes after the routine's base time
STEP_MIN, STEP_MAX = 15, 20


def post_delay_minutes(day: str) -> int:
    """Minutes the poster waits after its base time. Each day differs from the previous day by 15 to 20 minutes,
    so the thread never lands at the same clock time two days running. Deterministic per date (a walk from a
    fixed epoch that bounces off 0 and DELAY_MAX), so reruns of the same day agree."""
    target = date.fromisoformat(day)
    pos, d = DELAY_MAX // 2, DELAY_EPOCH
    while d < target:
        d += timedelta(days=1)
        r = random.Random(f"delay-{d.isoformat()}")
        step = r.randint(STEP_MIN, STEP_MAX) * r.choice((-1, 1))
        if not 0 <= pos + step <= DELAY_MAX:
            step = -step
        pos += step
    return pos


def long_post(thread: list[str]) -> tuple[str, str]:
    """The weekly thread as one formatted X post plus a reply with the link. The first post is the headline; the
    posts between are bulleted; the last post (the only one with a link) becomes the reply."""
    body = [thread[0], "", *(f"• {p}" for p in thread[1:-1])]
    return "\n".join(body), thread[-1]


def check_thread(posts: list[str]) -> str | None:
    if len(posts) < 5:
        return f"thread has {len(posts)} posts, need at least 5"
    for i, p in enumerate(posts):
        if len(p) > POST_LIMIT:
            return f"post {i + 1} is {len(p)} characters"
        has_url = "http" in p or "becloudready" in p or "labagent.dev" in p
        if i < len(posts) - 1 and has_url:
            return f"post {i + 1} contains a URL"
    if SITE not in posts[-1]:
        return "last post has no site URL"
    return None


def warnings(a: dict) -> list[str]:
    by: dict[str, list[dict]] = {}
    for g in a["gpus"].values():
        for e in g["events"]:
            if abs(e["pct"]) >= BIG_MOVE_PCT and not e["dynamic"]:
                by.setdefault(e["name"], []).append(e)
    out = []
    for name, ev in by.items():
        ev = sorted(ev, key=lambda e: -abs(e["pct"]))
        shown = ", ".join(f"{e['gpu']} {money(e['from'])} to {money(e['to'])}" for e in ev[:3])
        out.append(f"{name} moved {len(ev)} GPU price{'s' if len(ev) != 1 else ''} by {min(abs(e['pct']) for e in ev):.0f}% "
                   f"or more ({shown}); check the provider's page before reading it as a market move")
    return out


# ---------------------------------------------------------------- chart

def draw_chart(a: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    panels = [a["gpus"][g] for g in CHART_GPUS]
    row, pad_top, pad_bot, head, foot, width = 0.245, 0.75, 0.55, 1.15, 1.2, 8.7
    height = head + foot + sum(len(p["prices"]) * row + pad_top + pad_bot for p in panels)
    fig = plt.figure(figsize=(width, height), dpi=150, facecolor="white")
    d = date.fromisoformat(a["end"])
    fig.text(0.03, 1 - 0.18 / height, " and ".join(CHART_GPUS) + " prices this week", fontsize=21, fontweight="bold",
             color=INK, va="top")
    fig.text(0.03, 1 - 0.58 / height, f"Cheapest on-demand offer per provider, snapshot of {d:%b} {d.day}, {d.year}",
             fontsize=12.5, color=MUTED, va="top")

    y_top = height - head
    for p in panels:
        n = len(p["prices"])
        items = sorted(p["prices"].items(), key=lambda kv: (kv[1], kv[0]))
        h_axes = n * row
        ax = fig.add_axes([0.205, (y_top - pad_top - h_axes) / height, 0.75, h_axes / height], facecolor="white")
        vmax = max(v for _, v in items)
        for i, (pid, v) in enumerate(items):
            col = ORANGE if i == 0 else (SLATE if pid in HYPERSCALERS else AZURE)
            ax.barh(n - 1 - i, v, height=0.68, color=col, zorder=3)
            ax.text(v + vmax * 0.012, n - 1 - i, money(v), va="center", ha="left", fontsize=10.5, color=INK, zorder=6,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1.2))  # keeps the median line off the numbers
        ax.set_yticks(range(n))
        ax.set_yticklabels([provider_name(pid) for pid, _ in reversed(items)], fontsize=10.5, color=INK)
        ax.set_ylim(-0.6, n - 0.4)
        ax.set_xlim(0, vmax * 1.12)
        ax.axvline(p["median"], color=INK, linestyle=(0, (4, 3)), linewidth=1.4, zorder=4)
        ax.text(p["median"] + vmax * 0.012, n - 0.35, f"median {money(p['median'])}", fontsize=11.5, fontweight="bold",
                color=INK, va="bottom", ha="left")
        ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
        for k, s in ax.spines.items():
            s.set_visible(k == "bottom")
            s.set_color(GRID)
        ax.tick_params(length=0, labelsize=10, colors=MUTED)
        for lbl in ax.get_yticklabels():
            lbl.set_color(INK)
        ax.set_xlabel("USD per GPU-hour, on demand", fontsize=10.5, color=MUTED)
        fig.text(0.205, (y_top - 0.3) / height, f"{p['gpu']}: {p['providers']} providers", fontsize=15,
                 fontweight="bold", color=INK, va="center")
        y_top -= h_axes + pad_top + pad_bot

    fig.legend(handles=[Patch(color=ORANGE, label="Cheapest"), Patch(color=AZURE, label="Neocloud / specialist"),
                        Patch(color=SLATE, label="Hyperscaler"),
                        Line2D([0], [0], color=INK, linestyle=(0, (4, 3)), linewidth=1.4, label="Median")],
               loc="lower left", bbox_to_anchor=(0.03, 0.78 / height), ncol=4, frameon=False, fontsize=10.5,
               labelcolor=INK, columnspacing=1.6, handlelength=2.2)
    fig.text(0.03, 0.3 / height, "labagent.dev/gpus", fontsize=12.5, fontweight="bold", color=ORANGE,
             ha="left", va="center")
    fig.savefig(path, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- output

def build(data: dict, today: str, public_base: str, out_dir: Path, end: str | None = None) -> dict:
    a = analyse(data, end)
    reason = sanity(a, today)
    thread = None
    if reason is None:
        thread = build_thread(a, random.Random(f"thread-{today}"), today)
        reason = check_thread(thread)
        if reason:
            thread = None
    gpus = [{"gpu": g["gpu"], "cheapest": round(g["cheapest"], 2), "provider": provider_name(g["cheapest_provider"]),
             "median": round(g["median"], 2), "median_change_pct": g["change_pct"], "providers": g["providers"]}
            for name, g in a["gpus"].items() if name in FLAGSHIP or name in CHART_GPUS]
    res = {"date": today, "data_date": a["end"], "window_start": a["start"], "ok": reason is None, "reason": reason,
           "gpus": gpus, "image_url": None, "image_alt": None, "thread": thread, "x_post": None, "x_short": None, "x_reply": None, "warnings": warnings(a) if thread else [],
           "post_delay_minutes": post_delay_minutes(today)}
    out_dir.mkdir(parents=True, exist_ok=True)
    if thread:
        res["x_post"], res["x_reply"] = long_post(thread)
        res["x_short"] = thread[0]  # for a channel Buffer treats as a free profile (280 characters)
        if len(res["x_post"]) > LONG_LIMIT:
            res["x_post"] = res["x_short"] = res["x_reply"] = None
        draw_chart(a, out_dir / f"{today}.png")
        res["image_url"] = f"{public_base.rstrip('/')}/{today}.png"
        res["image_alt"] = ("Horizontal bar charts of the cheapest on-demand price per GPU-hour from each provider for "
                            + " and ".join(f"{g} ({a['gpus'][g]['providers']} providers, median {money(a['gpus'][g]['median'])})"
                                           for g in CHART_GPUS) + f", snapshot of {day_label(a['end'])}.")
    (out_dir / "latest.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=f"{DATA_SITE}/data/trends/daily.json")
    ap.add_argument("--out-dir", default="daily")
    ap.add_argument("--public-base", default=DEFAULT_PUBLIC_BASE)
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--end", help="last data day, default the latest in the data")
    args = ap.parse_args()
    res = build(load(args.input), args.date, args.public_base, Path(args.out_dir), args.end)
    if res["ok"]:
        print(f"ok    {args.out_dir}/{args.date}.png and latest.json ({len(res['thread'])} posts)")
        for w in res["warnings"]:
            print(f"WARN  {w}")
    else:
        print(f"FAIL  {res['reason']}; wrote latest.json with ok=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
