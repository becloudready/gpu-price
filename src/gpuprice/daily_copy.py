"""Daily X post copy: one long post (paid X account) plus a reply that carries the links.

The post is rotated so no two days read alike:
  * style: which angle leads (question, ranking, line chart, big names vs the rest, monthly cost) and which
    charts go with it. Five styles against three chips means the same chip/style pair repeats every 15 days.
  * variant: which of three wordings of that style is used, so the same pair reads differently the next time.
Both are a pure function of the date, so a rerun of the same day produces the same post.

No numbers are written here: every figure comes from the `facts` dict built by daily_themes.
"""

from __future__ import annotations

from datetime import date

STYLES = ["question", "ranking", "line", "bigcloud", "month"]
VARIANTS = 3
LONG_LIMIT = 1500  # characters; X Premium allows far more, this keeps the post a quick read

# Which slides (by key) lead each style, best first. Missing keys are skipped; MAX_IMAGES is X's limit per post.
STYLE_SLIDES = {
    "question": ["range", "big-names", "month"],
    "ranking": ["ranking", "range", "month"],
    "line": ["trend", "ranking", "range"],
    "bigcloud": ["big-names", "range", "month"],
    "month": ["month", "ranking", "range"],
}
MAX_IMAGES = 3
NEEDS = {"line": "trend", "bigcloud": "big-names", "ranking": "ranking"}  # style needs this slide, else falls back

TAIL = "Published list prices, on-demand. Networking, storage and minimums differ."


def style_for(day: str, available: set[str] | None = None) -> tuple[str, int]:
    """(style, wording variant) for a date. A style whose lead chart is not available today is swapped for 'question'."""
    n = date.fromisoformat(day).toordinal()
    style, variant = STYLES[n % len(STYLES)], (n // len(STYLES)) % VARIANTS
    if available is not None and NEEDS.get(style) and NEEDS[style] not in available:
        style = "question"
    return style, variant


def order_slides(slides: list[dict], style: str) -> list[dict]:
    """Slides for the style, lead chart first, at most MAX_IMAGES. Never fewer than 2 (falls back to all)."""
    by_key = {s["key"]: s for s in slides}
    chosen = [by_key[k] for k in STYLE_SLIDES[style] if k in by_key][:MAX_IMAGES]
    return chosen if len(chosen) >= 2 else slides[:MAX_IMAGES]


def _pick(options: list[str], variant: int) -> str:
    return options[variant % len(options)]


def compose(style: str, variant: int, c: dict) -> str:
    """The long post. `c` has: chip, article, n, cheap, dear, low, high, typical, ratio, month_low, month_high,
    month_gap, ranking [(name, price)], big (typical or None), other, big_names, premium, trend [(chip, word)],
    weeks, same (providers compared in trend), day, also [(chip, price, provider)] for the other chips."""
    chip, art = c["chip"], c["article"]
    if style == "ranking":
        hook = _pick([f"Cheapest {chip} rentals right now, ranked:", f"Lowest {chip} prices today ({c['day']}):",
                      f"The {chip} price leaderboard, {c['day']}:"], variant)
        rows = [f"{i}. {name}: {price}/hr" for i, (name, price) in enumerate(c["ranking"][:5], 1)]
        body = rows + ["", f"Typical across {c['n']} companies: {c['typical']}/hr", f"Most expensive: {c['dear']} at {c['high']}/hr"]
        close = _pick(["Is your provider on this list?", "The full ranking, every provider, is behind the link below.",
                       "Would you move for a lower rate, or is stability worth more?"], variant)
    elif style == "line":
        hook = _pick(["Zoom out: where have GPU rental prices been heading?", f"{c['weeks']} weeks of GPU rental prices, in one chart:",
                      "Are cloud GPU prices moving, or just noise day to day?"], variant)
        body = [f"• {chip_}: {word}" for chip_, word in c["trend"]]
        body += ["", f"Compared like for like: the same {c['same']} companies for the whole period."]
        close = _pick(["Flat, up or down: what do you see on your own bill?",
                       "Only companies listed for the whole period are compared, so new listings cannot skew it.",
                       "Which of these would you bet on next month?"], variant)
    elif style == "bigcloud":
        hook = _pick([f"Do you pay a brand premium to rent {art} {chip}?", f"Big-name clouds vs other GPU clouds, one {chip}:",
                      f"Same chip, different logo: what {art} {chip} costs per hour."], variant)
        body = [f"• Big-name clouds ({c['big_names']}): {c['big']}/hr typical", f"• Other GPU clouds: {c['other']}/hr typical",
                f"• Big names charge {c['premium']}"]
        close = _pick(["Is the brand worth it for your workload?", "Same chip either way. Only the price tag differs.",
                       "Where do you rent: a big name or a specialist?"], variant)
    elif style == "month":
        hook = _pick([f"One {chip}, running day and night for a month:", f"What a month of {chip} costs, cheapest to priciest:",
                      f"The monthly bill for one {chip}, depending on where you rent it:"], variant)
        body = [f"• {c['cheap']}: {c['month_low']}", f"• {c['dear']}: {c['month_high']}",
                f"• Difference: about {c['month_gap']} per chip, per month"]
        close = _pick(["How many GPUs are you running?", "That is before any committed-use or reserved discount.",
                       "Does your budget plan for that spread?"], variant)
    else:  # question
        hook = _pick([f"What does it cost to rent {art} {chip} by the hour today?",
                      f"Guess: how far apart are the cheapest and priciest {chip} prices?",
                      f"Is the cheapest {chip} cloud really that much cheaper than the priciest?"], variant)
        body = [f"• Cheapest: {c['cheap']}, {c['low']}/hr", f"• Priciest: {c['dear']}, {c['high']}/hr",
                f"• Typical across {c['n']} companies: {c['typical']}/hr", f"• The gap: {c['ratio']:.1f}x, or about {c['month_gap']} a month per chip"]
        close = _pick(["Did that surprise you?", "Same chip, same hour, very different bills.", "Which provider are you on?"], variant)
    also = [f"{g} {price} ({name})" for g, price, name in c.get("also", [])]
    extra = ["", "Also today, cheapest per hour: " + ", ".join(also)] if also else []
    return "\n".join([hook, "", *body, *extra, "", close, "", TAIL])


def shorten(post: str, limit: int = 280) -> str:
    """The long post cut to `limit` characters, for a channel Buffer still treats as a free X profile. Paragraphs are
    kept whole: headline, then the figures, then the closing line, then the "also today" line; the caveat is dropped."""
    parts = [p for p in post.split("\n\n") if p != TAIL]
    keep = {0}
    for i in (1, len(parts) - 1, *range(2, len(parts) - 1)):
        if i not in keep and len("\n\n".join(parts[j] for j in sorted(keep | {i}))) <= limit:
            keep.add(i)
    return "\n\n".join(parts[j] for j in sorted(keep))[:limit]


def reply(variant: int, chip: str, site_url: str, supplier_url: str, seller_line: str) -> str:
    first = _pick(["Live prices, history and a cost calculator:", f"Check any {chip} price yourself, updated daily:",
                   "All 30+ GPUs, every provider, updated daily:"], variant)
    return f"{first}\n{site_url}\n\n{seller_line}\n{supplier_url}"
