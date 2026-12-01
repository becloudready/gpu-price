"""Helpers for sources that parse a public pricing page.

Pages are reduced to their visible text tokens (one per element) and parsed by position
relative to stable anchor text, not by CSS classes or DOM paths, so markup changes do not
break them but copy or layout changes do. When an anchor is missing the parser raises
LayoutChanged: a loud failure is the goal, never a silently wrong number.
"""

from __future__ import annotations

import html as _html
import re

from gpuprice.schema import canonical_model

# Memory per GPU that pages omit but is fixed by the SKU itself.
KNOWN_VRAM_GB = {"H100": 80, "H200": 141, "B200": 180, "B300": 288, "L4": 24, "L40": 48, "L40S": 48, "A6000": 48, "RTX PRO 6000": 96, "RTX 4000 SFF Ada": 20}


class LayoutChanged(RuntimeError):
    """The page no longer has the structure this parser expects."""


def decode(resp) -> str:
    """Page text from the raw bytes. `resp.text` falls back to Latin-1 when the server sends no
    charset, which turns UTF-8 non-breaking spaces into 'Â' and breaks unit parsing."""
    return resp.content.decode("utf-8", errors="replace")


def tokens(page: str) -> list[str]:
    page = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", page, flags=re.S)
    page = _html.unescape(re.sub(r"<[^>]+>", "\n", page))
    return [re.sub(r"\s+", " ", t).strip() for t in page.split("\n") if t.strip()]


def money(tok: str | None) -> float | None:
    m = re.fullmatch(r"\$\s*([\d,]+(?:\.\d+)?)(?:\s*/\s*hr)?", (tok or "").strip())
    return float(m.group(1).replace(",", "")) if m else None


def num(tok: str | None) -> float | None:
    m = re.match(r"\s*([\d,]+(?:\.\d+)?)", tok or "")
    return float(m.group(1).replace(",", "")) if m else None


def gb(tok: str | None) -> float | None:
    """'184 GB', '200GB', '1.9TB' -> GB."""
    m = re.match(r"\s*([\d,]+(?:\.\d+)?)\s*(GB|TB|GiB|TiB)", tok or "", re.I)
    if not m:
        return None
    v = float(m.group(1).replace(",", ""))
    return v * 1000 if m.group(2).lower().startswith("t") else v


def find(toks: list[str], text: str, start: int = 0) -> int:
    for i in range(start, len(toks)):
        if toks[i] == text:
            return i
    raise LayoutChanged(f"anchor text {text!r} not found")


_NOISE = re.compile(r"\b(NVIDIA|AMD|HGX|GPU|Blackwell|Server Edition|Workstation Edition|NVL\d+|SXM\d*|PCIe|HBM\w*)\b", re.I)


def model_and_vram(name: str, vram_gb: float | None = None) -> tuple[str, float | None]:
    """Marketing name -> (canonical model, per-GPU vram). A memory size inside the name is used."""
    m = re.search(r"\b(\d+)\s?GB\b", name)
    if m and vram_gb is None:
        vram_gb = float(m.group(1))
    s = re.sub(r"\([^)]*\)", " ", name)
    s = re.sub(r"\b\d+\s?GB\b", " ", s)
    s = _NOISE.sub(" ", s).replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^RTX (A\d{4})$", r"\1", s, flags=re.I)
    model = canonical_model(s, vram_gb)
    return model, vram_gb or KNOWN_VRAM_GB.get(model)
