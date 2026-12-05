# Hardware vendor listings

Vendors send prices for GPU servers, racks and cards. This is separate from the rental data: different units,
different cadence, and nothing here feeds `latest/`, the trends or the daily post.

## Privacy
Code is public, data is not. Vendor files, contacts and prices live in the private S3 bucket, never in git.
Test fixtures are synthetic.

## Intake
1. `pip install -e '.[hardware]'`
2. `python -m gpuprice.hardware template blank.xlsx` and send it to the vendor.
3. `python -m gpuprice.hardware validate their.xlsx --out records.json`

A submission is publishable only with no errors, `status=final`, `publish_consent=yes` and a current validity
window (`valid_until` defaults to `valid_from` + 30 days).

## Model (schema version 1)
- **Spec shown:** product, GPU, GPUs per unit, CPU, RAM. Everything else: the buyer contacts the vendor.
- **Price:** `price_low`/`price_high` (equal for a single price), `currency`, `price_unit`
  (system, rack, card, piece), `price_type` (list, guide, firm_quote, on_request). No midpoints, no currency
  conversion, no averaging across price types.
- **Terms:** condition, lead time range in weeks, warranty, eligibility (free text), notes.
- **Unknown columns** are kept in `extra` and not published. Promote one to a real field when a second vendor needs it.
- Blank means unknown. Never fill a value the vendor did not give.

Keep each original file next to its records so it can be re-parsed after a schema change.

## Publishing
```
AWS_PROFILE=<writer> python -m gpuprice.hardware publish their.xlsx --bucket <lake bucket>
```
Refuses anything not publishable. Writes `published/hardware/listings.json` with allow-listed fields only (no contact
email, notes or extra columns), replacing the previous file, so one vendor at a time. The site picks it up within
about 15 minutes. `/gpu-servers`, its nav link and sitemap entry appear only while that file is valid. To withdraw,
delete the object (the site may serve a cached copy for a few minutes).

## Local preview
Put `HARDWARE_PREVIEW_FILE=/absolute/path/to/records.json` in `dashboard/.env.local` (gitignored) and restart
`npm run dev`. The preview shows unpublishable records with a warning banner. Remove it before `npm run deploy`.

## Not built yet
Several vendors on one page, supersede history and per-model pages. "Request quote" opens our Calendly.

## Leads

| Form | Page | `interest_type` |
|---|---|---|
| Hardware quote | `/gpu-servers` | `hardware_quote` |
| Cluster capacity request | `/gpu-clusters` | `cluster_request` |
| Supplier listing (2 steps) | `/list-your-gpus` | `hardware_vendor` |

All post to `/api/leads`, which inserts into the `leads` table of the `bcr-leads` D1 database (shared with
becloudready.com; `source_page` is the page above). Supplier step 2 appends to the step 1 row. Nothing is
published automatically.

Slack notification: create an incoming webhook, then from `dashboard/` run
`npx wrangler secret put LEAD_SLACK_WEBHOOK`. The URL is a secret; never commit it. Without it leads are still
stored. To read them:

```
npx wrangler d1 execute bcr-leads --remote --command \
  "SELECT created_at, interest_type, email, company, message FROM leads WHERE source_page IN ('/gpu-servers','/gpu-clusters','/list-your-gpus') ORDER BY created_at DESC LIMIT 20"
```
