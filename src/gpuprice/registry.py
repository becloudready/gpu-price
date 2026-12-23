"""Source registry. One Job per upstream; every job is independent.

tier documents how trustworthy and how breakable a source is:
  direct_api   the provider's own open endpoint (best)
  catalog      third-party crawl of provider pricing (gpuhunt)
  aggregator   marketplace covering many providers (Shadeform)
A job may name a `fallback` job's fetch to use if its primary raises.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import Callable, Optional

from gpuprice.sources import (civo, cloudgpu, coreweave, gpuhunt, jarvislabs, koyeb, linode, lium, qbrin, runcrate, runpod, shadeform,
                              spheron, thundercompute, together, verda, vultr)


@dataclass(frozen=True)
class Job:
    name: str
    fetch: Callable            # fetch(raw) -> list[Offer]
    min_rows: int              # fewer valid rows than this is a failure
    tier: str
    fallback: Optional[Callable] = None


# Providers with their own open endpoint; gpuhunt is the fallback for them.
DIRECT = {"runpod": runpod.fetch, "verda": verda.fetch}
MIN_ROWS_OVERRIDE = {"gpuhunt-cloudrift": 3}


def build() -> dict[str, Job]:
    jobs: dict[str, Job] = {}
    for pid in gpuhunt.PROVIDERS:
        fb = partial(gpuhunt.fetch_provider, pid)
        if pid in DIRECT:
            jobs[pid] = Job(pid, DIRECT[pid], 15, "direct_api", fallback=fb)
        else:
            name = f"gpuhunt-{pid}"
            jobs[name] = Job(name, fb, MIN_ROWS_OVERRIDE.get(name, 5), "catalog")
    jobs["shadeform"] = Job("shadeform", shadeform.fetch, 20, "aggregator")
    jobs["linode"] = Job("linode", linode.fetch, 3, "direct_api")
    jobs["vultr"] = Job("vultr", vultr.fetch, 3, "direct_api")
    # Contributed by surcyf123 (Lium) and heydryft (Runcrate), who run or work with these providers.
    jobs["lium"] = Job("lium", lium.fetch, 5, "direct_api")
    jobs["runcrate"] = Job("runcrate", runcrate.fetch, 3, "direct_api")
    jobs["cloudgpu"] = Job("cloudgpu", cloudgpu.fetch, 10, "direct_api")  # feed shape from cloudgpuapp's PR #7
    # Public pricing pages (HTML). Fragile by nature: each parser raises LayoutChanged when its
    # anchor text disappears, and min_rows catches a table that silently shrinks.
    for name, mod, min_rows in [("coreweave", coreweave, 8), ("together", together, 4), ("jarvislabs", jarvislabs, 6),
                                ("civo", civo, 8), ("koyeb", koyeb, 10), ("thundercompute", thundercompute, 3), ("qbrin", qbrin, 6)]:
        jobs[name] = Job(name, mod.fetch, min_rows, "html")
    # Spheron is a marketplace (cheapest live rate per model), so it is an aggregator row, not a list price.
    jobs["spheron"] = Job("spheron", spheron.fetch, 6, "aggregator")
    return jobs
