# Adding a GPU cloud provider

A provider is one Python file plus one registry line plus one offline test. This page is everything you need.
(Coding agents: read `CLAUDE.md` too.)

## 1. The 10-minute path

```bash
pip install -e '.[dev]'
cp src/gpuprice/sources/_template.py src/gpuprice/sources/<name>.py   # edit it
# register it in src/gpuprice/registry.py (see step 3)
# add tests/test_<name>.py with a saved sample of the feed (step 4)
pytest                      # must pass, no network needed
gpup ingest --only <name>   # live dry run into ./lake, no credentials needed
```

## 2. What a source returns: `Offer`

`fetch(raw) -> list[Offer]` (`src/gpuprice/schema.py`). One `Offer` is one rentable SKU.

| Field | Required | Meaning |
|---|---|---|
| `provider` | yes | lowercase id, no spaces, same as the file name, e.g. `cloudgpu` |
| `instance_type` | yes | the provider's own SKU id. Together with provider, model, count and pricing it must be **unique** |
| `gpu_model` | yes | canonical name, via `canonical_model(raw, vram_gb)` (step 5) |
| `gpu_count` | yes | integer >= 1, GPUs in the SKU |
| `price_per_gpu_hour_usd` | yes | USD for **one GPU for one hour**, > 0 |
| `instance_price_usd_per_hour` | yes | whole-SKU USD per hour. Must equal `price_per_gpu_hour_usd * gpu_count` (within 2%) |
| `vram_gb` | no, but fill it | per-GPU memory in GB. Many rows with it missing raises a warning |
| `region` / `regions` | no | `regions` is `{region: per-GPU price}`; the same SKU in several regions is collapsed to the cheapest |
| `vcpus`, `system_ram_gb`, `local_storage_tb` | no | per instance |
| `deploy_url` | no | where a visitor rents it. No tracking parameters you do not want published |
| `source` | no | short tag such as `cloudgpu-json` |
| `pricing` | yes (default) | `"on_demand"` (default), `"spot"` (interruptible, preemptible, community), see below |
| `availability` | no | `"in_stock"`, `"out_of_stock"`, or `None` if unknown. Keep out-of-stock offers, flag them |

Rules that trip people up:
- **Price is per GPU.** If the provider shows a node or instance price, divide by `gpu_count`. If it shows a per-card
  price, use it as is. Check against the provider's own pricing page and say which in the module docstring.
- **Spot is not on-demand.** Keep spot offers as `pricing="spot"` so they stay out of on-demand medians. Never
  publish a spot price as on-demand.
- **USD only.** Raise instead of converting an unexpected currency.
- **Reserved, committed-use, prepaid-term and fractional-GPU (vGPU slice) prices are not on-demand.** Skip them.
- **Skip rows you cannot price** (null, zero, "contact sales"). Do not invent a number.

## 3. Register it

`src/gpuprice/registry.py`, inside `build()`:

```python
jobs["<name>"] = Job("<name>", <name>.fetch, MIN_ROWS, "direct_api")
```

`MIN_ROWS` is a floor: fewer valid rows than this marks the job failed (yesterday's data is carried forward as stale).
Set it to roughly 70% of today's row count so a half-empty feed cannot silently shrink the data.
Tiers: `direct_api` (provider's own JSON), `html` (parsed pricing page), `aggregator`, `catalog`.
Add the import at the top of the file and a row to `docs/SOURCES.md`.

## 4. Test it offline

CI never calls the network. Save a small real sample under `tests/fixtures/<name>.json` (or `.html`) and parse it:

```python
from gpuprice.sources import <name>

def test_<name>_parses_fixture():
    offers = <name>.parse(json.loads(Path("tests/fixtures/<name>.json").read_text()))
    assert offers and all(o.price_per_gpu_hour_usd > 0 for o in offers)
```

Also cover the cases that go wrong: a spot row, a multi-GPU row (assert per-GPU price **and** instance price), a row
with a missing price (skipped), an out-of-stock row, and an unexpected payload (raises `LayoutChanged`).

## 5. Names and sanity bounds

- `canonical_model(raw, vram_gb)` maps spellings (`H100 SXM`, `nvidia-h100`) to one display name from the table
  `_MODELS` in `schema.py`. A100 and V100 also get the memory size (`A100 80GB`). If a new GPU is missing, add it to
  `_MODELS` in a separate commit with a one-line reason.
- Strip form-factor and memory noise (`SXM5`, `PCIe`, `80G`) before calling it, but do **not** merge a different SKU into
  a stock one: `RTX 4090 48G` (modified card) is not `RTX 4090`.
- `in_bounds()` quarantines rows outside per-model USD/GPU-hour limits (`_BOUNDS`, default 0.05 to 60). Quarantined rows
  are saved but not published. More than 10% quarantined fails the whole job, which almost always means a unit bug.

## 6. What the pipeline checks for you

Each job is judged independently after `fetch()`:
- **fail:** fewer than `MIN_ROWS` valid rows; more than 10% out of bounds; duplicate SKUs; per-GPU price x count not
  matching the instance price on more than 5% of rows; row count below 70% of the trailing median; more than 25% of SKUs
  jumping by 40% or more in a day (unit or currency bug).
- **warn (published, recorded in the run manifest):** unknown GPU names, more than 30% of rows without `vram_gb`, row
  count spike.

## 7. HTTP and HTML helpers

- `gpuprice.http.get(url, params=..., headers=...)`: retries, timeout, user agent. Use it, not bare `requests`.
- `raw(filename, bytes)`: pass the raw response so a bad day can be re-parsed later.
- HTML pages: `gpuprice.sources._html` (`tokens`, `find`, `money`, `model_and_vram`). Parse text relative to an anchor
  phrase, raise `LayoutChanged` when the anchor disappears. See `together.py`.
- Prefer an official JSON endpoint over HTML. Do not use endpoints that need a login or a key.

## 8. Pull request checklist

- [ ] one provider per PR; source, registry line, test, fixture, `docs/SOURCES.md` row
- [ ] `pytest` passes; `gpup ingest --only <name>` ran live and the row counts and prices look right
- [ ] per-GPU vs per-instance price checked against the provider's pricing page
- [ ] spot, reserved and sold-out cases handled
- [ ] **if you work for the provider, say so in the PR** (this is welcome, not a problem)
- [ ] no secrets, no tracking parameters, no network calls in tests

Maintainers read every source before merging, because merged sources run in the daily ingest with write credentials.
First-time contributors need a maintainer to approve the CI run.
