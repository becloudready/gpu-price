# Sources

Researched 2026-11-19. Endpoints are undocumented or semi-documented; the weekly contract
workflow exists to catch changes.

## In use
| Job | Tier | Source | Notes |
|---|---|---|---|
| gpuhunt-{aws,azure,gcp,oci,lambdalabs,nebius,cloudrift} | catalog | dstack gpuhunt public catalog (S3) | third-party crawl; on-demand only, spot dropped |
| runpod | direct_api | `api.runpod.io/graphql` `gpuTypes` (no key) | secure (on_demand), community, spot; stock status for the cheapest tier; price 0 or tier flag false = not offered; fallback gpuhunt |
| verda | direct_api | `api.verda.com/v1/instance-types` (no key) | on-demand and spot per location; fallback gpuhunt |
| shadeform | aggregator | `api.shadeform.ai/v1/instances/types` (no key) | many neoclouds; keeps out-of-stock offers with availability |
| linode | direct_api | Linode public types API | |
| vultr | direct_api | Vultr public plans API | |
| cloudgpu | direct_api | cloudgpu.app/gpu-prices.json | usd_per_hour treated as per GPU (matches their pricing page); spot SKUs flagged; vendor to confirm |
| lium | direct_api | Lium public nodes feed | contributed by surcyf123; spot nodes kept as pricing=spot |
| runcrate | direct_api | Runcrate gpu-pricing feed | contributed by heydryft |
| coreweave | html | coreweave.com/pricing | instance price / GPU count; on-demand and spot; "Contact sales" cards skipped |
| together | html | together.ai/pricing, "GPU Clusters" table | HGX nodes (8 GPUs); on-demand and preemptible (spot). The "Dedicated Inference" table is a different product and is ignored |
| jarvislabs | html | jarvislabs.ai/pricing | 1-GPU instances; on-demand and spot |
| spheron | html (aggregator) | spheron.network/pricing, "Live marketplace rates" | cheapest live per-GPU rate per model across Spheron's upstream providers, so it moves with inventory; on-demand and spot; "Last known" rows kept as out_of_stock; "Reserve" rows skipped |
| qbrin | html | qbrin.cloud/pricing, "Rate card" | indicative per-GPU-hour rates (page says exact prices show in the console and has a waitlist button); Saver (interruptible) = spot, Reliable = on_demand; the AWS/Azure reference column and fixed-price job quotes are ignored |
| civo | html | civo.com/pricing | on-demand only; commitment prices ignored |
| koyeb | html | koyeb.com/pricing | GPU memory not on the page; set only where the SKU fixes it (A100 left blank, so a vram null-rate warning is expected) |
| thundercompute | html | thundercompute.com/pricing | only Thunder's own table; the hero comparison with competitors' prices is ignored |

HTML sources parse the page's visible text relative to anchor text (`sources/_html.py`), not CSS
or DOM paths. A missing anchor raises `LayoutChanged` and fails the job; a shrinking table trips
`min_rows` and the row-count gate. Decode the response bytes as UTF-8, never `resp.text`: pages
without a charset header come back as Latin-1 and break unit parsing (regression-tested).
Fixtures in `tests/fixtures/` are the pages' text as of 2026-11-20.

## Open but not implemented
| Provider | Source | Why not yet |
|---|---|---|
| Vast.ai | `console.vast.ai/api/v0/bundles/` | **Blocked on purpose.** The endpoint returns 403 to an honest client and 200 only to a browser-like user agent. Spoofing one bypasses an access control, so it is not done. Use Vast's official API with a free account key instead (add it as a repo secret). It is a marketplace, so store an aggregate per GPU model (p10, median, count), not per-offer rows |
| Lambda, Nebius | HTML pricing pages | same numbers as current data; useful as cross-check gates |

## Checked 2026-12-17 and not added
| Provider | Finding |
|---|---|
| Massed Compute | Public page parses (price per instance, divide by GPU count), but Shadeform already carries it within 1-2% and adds stock status. A second source would double-count the provider |
| GMI Cloud | Pricing page shows only "from $X" headline prices for H100, H200, B200, GB200, not per-SKU rows |
| Voltage Park | Page shows one prose "starting at $1.99" for H100, no table |
| Hyperbolic | Pricing is a JS app, no prices in the served HTML |

## Not usable without a key or sales contact
Fluidstack (rate-limited, 429, unretested), Cudo (quote on request), TensorDock (401),
Hyperstack/Latitude/DigitalOcean/Crusoe (token; covered via Shadeform), Hetzner (token),
Scaleway open API (returns price 0).

## Findings that shaped the design
- RunPod via gpuhunt swung between 25 and 97 rows per day (it lists only in-stock capacity);
  the direct endpoint plus the row-count gate fix and detect this.
- Prices from gpuhunt matched Lambda, Nebius and Verda public pages at the headline price.
- RunPod returns placeholder prices (0.50) for tiers a GPU does not offer; the tier flags are
  authoritative.
