# gpu-price-data

Private ingestion and data-quality pipeline for GPU cloud prices. Daily snapshots go into a
partitioned data lake (Parquet on Cloudflare R2, or a local directory). Reports and the public
website are built downstream from the lake; they are not part of this repo yet.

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
