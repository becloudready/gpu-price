# Notes for coding agents (and humans in a hurry)

Open-source GPU price tracker. Python pipeline in `src/gpuprice`, Next.js dashboard in `dashboard/` (Cloudflare Workers),
daily social post generator in `src/gpuprice/daily_post.py`. Live site: https://gpuprice.becloudready.com

## Adding a provider
Follow `CONTRIBUTING.md` exactly; start from `src/gpuprice/sources/_template.py`. The short version:
1. `src/gpuprice/sources/<name>.py` with a pure `parse(payload) -> list[Offer]` and `fetch(raw)`.
2. One `jobs[...] = Job(...)` line in `src/gpuprice/registry.py`.
3. Offline test with a saved fixture in `tests/fixtures/`. CI has no network.
4. A row in `docs/SOURCES.md`.

Non-negotiable data rules:
- `price_per_gpu_hour_usd` is USD per ONE GPU-hour. Verify per-GPU vs per-instance on the provider's own pricing page.
- Spot / preemptible / community is `pricing="spot"`. Never publish it as on-demand.
- `instance_price_usd_per_hour == price_per_gpu_hour_usd * gpu_count`.
- Skip unpriced rows; never invent values. Raise `LayoutChanged` on an unexpected payload.
- Keep out-of-stock offers with `availability="out_of_stock"`.
- Do not merge a different SKU into a stock model (`RTX 4090 48G` is not `RTX 4090`).

## Commands
```
pip install -e '.[dev]'
pytest                       # offline, must pass
gpup jobs                    # list sources
gpup ingest --only <name>    # live dry run into ./lake (no credentials)
```

## Do not
- Commit secrets, `.env`, `.dev.vars`, or AWS keys. The lake bucket is private; the site reads it through a Worker.
- Run live ingest against production storage (`--storage s3`) unless asked.
- Call the network from tests.
- Edit `dashboard/` without reading `dashboard/AGENTS.md` (this Next.js has breaking changes).

## Layout
`src/gpuprice/{schema,quality,registry,ingest,lake,http}.py` core; `sources/` one file per provider; `docs/ARCHITECTURE.md`,
`docs/SOURCES.md`, `docs/RUNBOOK.md`, `docs/DEPLOY.md`; workflows in `.github/workflows` (ingest, freshness, contract, ci,
daily_post).
