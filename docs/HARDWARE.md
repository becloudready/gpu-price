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

## Local preview of `/gpu-servers`
Put these in `dashboard/.env.local` (gitignored) and restart `npm run dev`:
```
HARDWARE_PREVIEW_FILE=/absolute/path/to/records.json
NEXT_PUBLIC_HARDWARE_PREVIEW=1
```
Without them the page is a 404 and has no nav link. The preview shows unpublishable records with a warning banner.

## Not built yet
S3 upload and reading from S3, showing only publishable records, several vendors on one page, supersede/withdraw
handling, a "request quote" action, and per-model pages. The page is `noindex` and not in the sitemap until then.
