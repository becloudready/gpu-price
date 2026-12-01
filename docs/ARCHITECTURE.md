# Architecture

## Principles
1. **Observations are immutable facts.** A row in `offers/` means "source X said this on day D".
   A failed or rejected job leaves a gap; nothing is fabricated or back-filled. Only `latest/`
   carries stale rows forward, and flags them.
2. **Every source is independent.** One failure never blocks another. Each job has its own
   status, row count, findings and error in the run manifest.
3. **Gates before the lake.** Data that fails a `fail` check does not enter `offers/`.
4. **Same code local and in CI.** Storage is an interface (`LocalStore`, `R2Store`).
5. **Prefer the provider's own open endpoint** over a third-party catalog, and keep the catalog
   as a fallback (`registry.py`, `tier` and `fallback`).

## Flow
```
sources/*  ->  collapse regions  ->  contract check (split_invalid)  ->  bounds check
           ->  quality gates (history aware)  ->  offers/ partition  ->  run manifest  ->  latest/
```

## Lake layout
| Path | Contents |
|---|---|
| `raw/dt=D/job=J/*` | untouched upstream responses, for re-parsing after a parser fix |
| `offers/dt=D/job=J.parquet` | validated observations; schema in `lake.py` (`SCHEMA_VERSION`) |
| `quarantine/dt=D/job=J.json` | rows rejected by contract or bounds checks |
| `runs/dt=D/<run_id>.json` | manifest: per-job status, rows, findings, fallback use, git sha |
| `latest/all.json`, `alt_pricing.json`, `meta.json` | website-facing snapshot (stale carry-forward) |

Re-running a date overwrites that day's `offers/` partitions and adds a new manifest.
`job=legacy` partitions hold history imported from the old public pipeline.

## Data contract (offers)
One row per SKU per day. `sku_key = provider|instance_type|gpu_model|gpu_count|pricing`.
Regions are collapsed to the cheapest region; per-region per-GPU prices are in `regions_json`.
`pricing` is `on_demand | community | spot`. `latest/all.json` is on-demand only because the
legacy dashboard assumes it; everything else is in `alt_pricing.json`.
`availability` is `in_stock | out_of_stock | null` (null means unknown, not available).

## Quality gates (`quality.py`)
| Check | Severity | Rule |
|---|---|---|
| min_rows | fail | fewer valid rows than the job minimum |
| quarantine | fail >10%, else warn | rows out of bounds or breaking the contract |
| duplicate_sku | fail | repeated `sku_key` after collapse |
| price_consistency | fail >5% rows, else warn | per-GPU price x count differs from instance price by >2% |
| rowcount_drop | fail | valid rows < 70% of trailing median (needs 3+ days of history) |
| rowcount_spike | warn | > 160% of trailing median |
| price_shift | fail | >25% of matched SKUs moved >40% vs previous day (unit or parser bug) |
| price_jump | warn | individual SKUs moved >40% (real repricing is plausible) |
| unknown_model | warn | GPU name not in the canonical table (add an alias) |
| null_rate_vram | warn | >30% rows without vram |

Thresholds are constants at the top of `quality.py`. They are untuned: review them against
two to three weeks of real runs.

## Alerting
`gpup ingest --strict` exits 1 if any job failed (after writing manifest and latest), so GitHub
emails a red run. `freshness.yml` is a dead man's switch for the case where ingest never ran.
Warnings are only in the manifest; nothing alerts on them yet.

## Roadmap
1. Ingestion and gates (this repo, done).
2. Backfill legacy history from the old R2 bucket.
3. Transform layer: DuckDB over `offers/` for daily/weekly aggregates (fixed basket, medians,
   week-over-week, new/removed SKUs). Output Parquet under `marts/`.
4. Reports: weekly newsletter markdown/CSV and website data files from `marts/`.
5. Publish: copy a curated subset to a public location; the lake itself stays private.
6. Tune gates; add per-provider alerts for warnings.
