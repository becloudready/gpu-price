# Deploying the dashboard to Cloudflare (gpuprice.becloudready.com)

## Architecture
```
GitHub Actions (daily)  --write key-->  S3 bucket (private)  <--read-only key--  Cloudflare Worker  -->  visitors
   gpup ingest --strict                 gpu-price-data-...                         dashboard/ (OpenNext)
```
The Worker is the only reader. Visitors never get a bucket URL or a signed URL: the Worker signs a GET with the
read-only key for a fixed whitelist of paths (`latest/*.json`, `trends/daily.json`, `history/<date>/all.json`) and
caches the result 5 minutes in the isolate and in the Cloudflare cache. If S3 fails it serves the last good copy for
up to 24 hours.

## One-time setup

### 1. Two IAM identities (do not reuse the admin key)
| Identity | Policy | Where the key lives |
|---|---|---|
| `gpu-price-ingest` | `infra/iam-write-policy.json` (Get/Put objects, list bucket, **no delete, no bucket admin**) | GitHub repo secrets |
| `gpu-price-web-read` | `infra/iam-read-policy.json` (GetObject on `latest/*` and `published/*` only) | Cloudflare Worker secrets |

The read key cannot see `raw/`, `runs/`, `offers/` or `archive/`, and cannot write anything, so a leak of the
Cloudflare secret exposes only data that is already public on the site. Prefer an OIDC role for GitHub over a
long-lived write key when you have time (`aws-actions/configure-aws-credentials`).

### 2. GitHub (private data repo)
Settings, Secrets and variables, Actions:
- Secrets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (the ingest key; the Cloudflare read key uses the `GPU_PRICE_` prefix instead)
- Variables: `S3_BUCKET=gpu-price-data-437642028138`, `AWS_REGION=us-east-1`

Run the `Daily ingest` workflow once manually and check that `latest/meta.json` is fresh.

### 3. Cloudflare
```bash
cd dashboard
npx wrangler login
npx wrangler secret put GPU_PRICE_AWS_ACCESS_KEY_ID        # read-only key
npx wrangler secret put GPU_PRICE_AWS_SECRET_ACCESS_KEY    # read-only key
```
Non-secret settings (`S3_BUCKET`, `AWS_REGION`, `NEXT_PUBLIC_*`) are in `wrangler.jsonc`.

### 4. Cache Rule (dashboard, once)
Cloudflare does not cache HTML by default. Rules, Cache Rules, create:
- When: Hostname equals `gpuprice.becloudready.com` and URI Path does not start with `/_next/` (static assets are already cached)
- Then: Eligible for cache, Edge TTL: respect origin headers

The app sends `s-maxage=600, stale-while-revalidate=3600` on pages, so the Worker renders each page at most about
once per 10 minutes per edge location instead of once per visit.

## Deploy
```bash
cd dashboard
npm ci
npm run preview     # builds and runs the Worker locally in workerd; needs .dev.vars (read-only key)
npm run deploy      # builds and deploys
```

### Cutover warning
`wrangler.jsonc` keeps the Worker name `gpu-price` and the custom domain of the existing public dashboard, so
`npm run deploy` **replaces the live site** at gpuprice.becloudready.com. The old site read its data from
freellm.org, which the old pipeline updates; the new one reads only from S3. Before deploying:
- confirm the daily ingest has run at least once into S3
- `npx wrangler deployments list` and note the current version id so you can roll back:
  `npx wrangler rollback <version-id>`

## Checks after deploy
```bash
curl -sI https://gpuprice.becloudready.com/ | grep -i "cache-control\|cf-cache-status"
curl -s  https://gpuprice.becloudready.com/data/latest/meta.json | head -c 200
curl -s -o /dev/null -w "%{http_code}\n" https://gpuprice.becloudready.com/data/raw/x     # expect 404
curl -s https://gpuprice.becloudready.com/sitemap.xml | head
```
Second request to `/` should show `cf-cache-status: HIT` once the Cache Rule is active. Logs: Workers, gpu-price, Logs
(observability is on). A `lake read failed` line means S3 access is broken; the site keeps serving stale data.

## Operations
- Rotate keys: create a new access key for the identity, `wrangler secret put` (or update the GitHub secret), delete the old key.
- Bundle: about 6 MB uncompressed, 1.3 MB gzip, under the Workers 3 MB free limit. SSR of the large pages
  (`/gpu/*`, `/trends`) may exceed the 10 ms CPU limit of the Workers Free plan; if you see error 1102, use Workers Paid.
- Local dev: copy `dashboard/.dev.vars.example` to `.dev.vars` and use a read-only key (or temporary STS credentials).
