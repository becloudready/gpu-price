# gpu-price

Open-source GPU cloud price tracker: https://gpuprice.becloudready.com. This repo holds the ingestion and
data-quality pipeline, the Next.js dashboard (`dashboard/`, Cloudflare Workers) and the daily social post generator
(`src/gpuprice/daily_post.py`).

Ingestion and data-quality pipeline for GPU cloud prices. Daily snapshots go into a
partitioned data lake (Parquet on Cloudflare R2, or a local directory). The raw lake lives in a private
S3 bucket; the website serves a curated subset of it.

```
pip install -e '.[dev]'
gpup jobs                          # list sources
gpup ingest                        # fetch everything into ./lake (local, no credentials)
gpup ingest --only runpod verda    # subset, does not rebuild latest/
gpup --storage r2 ingest --strict  # production: R2, non-zero exit if any job failed
gpup freshness                     # is latest/ recent enough?
pytest
```

See `docs/ARCHITECTURE.md` (design, lake layout, quality gates), `docs/SOURCES.md` (every
source, what is open, what is not), `docs/RUNBOOK.md` (operations, backfill, triage).

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full guide and `src/gpuprice/sources/_template.py` as a starting point.

## Contributing a provider (summary)

Add `src/gpuprice/sources/<name>.py` with `parse()` and `fetch(raw)`, register it in `src/gpuprice/registry.py`, and add an
offline test with a small fixture. Prices must be USD per GPU-hour; keep spot as `pricing="spot"`, skip unmappable
names. If you work for the provider, say so in the PR. Pull requests from first-time contributors need a maintainer
to approve the CI run; a merged source module runs in the daily ingest, so review is by hand.

## Credits

Lium (`surcyf123`) and Runcrate (`heydryft`) sources were contributed by their authors, via PRs #5 and #6 on the
original `gpu-price` repo. Maintenance sessions use labagent (https://github.com/becloudready/labagent).

History: this repo was formed by merging the former private `gpu-price-data` repo into the original `gpu-price` repo.
