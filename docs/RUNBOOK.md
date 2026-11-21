# Runbook

## Run locally
```
python -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
gpup ingest                 # writes ./lake
gpup ingest --only runpod   # debug one source (raw responses land in lake/raw/)
```

## Run against R2
Set the `R2_*` variables (see `.env.example`) and pass `--storage r2`, or set `GPUP_STORAGE=r2`.
GitHub Actions secrets: `R2_BUCKET`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`.
Use a token scoped to this bucket with object read and write only.

## Bucket decision (before going live)
The old public pipeline publishes to a public bucket that the public dashboard and at least one
third party read. Making that bucket private breaks them. Recommended: create a NEW private
bucket for this lake, import legacy history into it, and leave the old bucket public until the
site is repointed.

## Backfill legacy history
```
aws s3 sync s3://OLD_BUCKET/history ./legacy-history --endpoint-url https://ACCOUNT.r2.cloudflarestorage.com
gpup --storage r2 backfill-legacy --from-date 2025-01-01 --to-date 2026-11-18 --legacy-dir ./legacy-history
```
Old rows missing current required fields are skipped and counted in the output. Check the
skipped counts before trusting the early dates.

## A job failed
1. `runs/dt=D/<run_id>.json`, find the job, read `error` and `findings`.
2. Raw responses are in `raw/dt=D/job=J/`. Reproduce with `gpup ingest --only J --date D`.
3. If the upstream changed format, fix the parser, re-run for that date. The partition is
   overwritten and a new manifest is added.
4. If a gate was a false positive (real market move), adjust the threshold in `quality.py`
   with a note, do not bypass the gate.

## Adding a source
1. Module in `src/gpuprice/sources/` exposing `fetch(raw) -> list[Offer]`, saving the raw
   response via `raw(name, bytes)`.
2. Register in `registry.py` with `min_rows` and `tier`.
3. Parser test with a saved sample payload. Add any new GPU names to `schema._MODELS`.


## Bucket and history migration (S3)
```bash
export GPUP_STORAGE=s3 S3_BUCKET=<bucket> AWS_PROFILE=root_account_gpu_price AWS_REGION=us-east-1
# 1. history from the old public R2 host (no keys needed): download each history/<date>/all.json
#    into ./legacy-history/<date>/all.json (gitignored)
# 2. import
gpup backfill-legacy --from-date 2026-02-05 --to-date 2026-11-20 --legacy-dir legacy-history
# 3. today's real ingest
gpup ingest --strict
```
Known history shape: 2026-02-05..03-28 is the v0 scrape format (archived under
`archive/legacy_v0/`, not in offers/), 2026-03-29..10-11 does not exist in the old bucket
(gap, not recoverable), 2026-10-12..11-20 imports as job=legacy.
