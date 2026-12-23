# gpu-price: daily cloud GPU prices

[![CI](https://github.com/becloudready/gpu-price/actions/workflows/ci.yml/badge.svg)](https://github.com/becloudready/gpu-price/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Open-source tracker for on-demand **GPU rental prices (price per GPU-hour)** across neo clouds and hyperscalers:
H100, H200, B200, B300, A100, L40S, RTX 4090/5090 and more. Live at **https://gpuprice.becloudready.com**, refreshed daily.

[![gpuprice.becloudready.com](dashboard/public/og-image.png)](https://gpuprice.becloudready.com)

## What you get
- [Price per GPU-hour for every major GPU](https://gpuprice.becloudready.com/gpu), cheapest provider first
- [Per-provider price lists](https://gpuprice.becloudready.com/provider) and [GPU vs GPU comparisons](https://gpuprice.becloudready.com/compare)
- [Price trends and daily movers](https://gpuprice.becloudready.com/trends), including hyperscaler premium and spot discounts
- A [cost calculator](https://gpuprice.becloudready.com/calculator) for planning self-hosted LLM inference
- Daily price moves posted on X

## Providers tracked
- AWS
- Microsoft Azure
- Google Cloud
- Oracle Cloud
- RunPod
- Lambda
- Nebius
- Verda
- CloudRift
- Crusoe
- Denvr Dataworks
- Massed Compute
- Paperspace
- Hyperstack
- Scaleway
- Linode (Akamai)
- Vultr
- BoostRun
- Excess Supply
- CoreWeave
- Together AI
- Jarvis Labs
- Thunder Compute
- DigitalOcean
- Voltage Park
- Koyeb
- Civo
- Qbrin
- Spheron
- Lium (new, appears after the next ingest)
- Runcrate (new, appears after the next ingest)
- CloudGPU (new, appears after the next ingest)

Source details: [`docs/SOURCES.md`](docs/SOURCES.md).

**Is your cloud missing or mispriced?** Add it in about ten minutes: see [CONTRIBUTING.md](CONTRIBUTING.md), or open an issue
with a link to your public pricing page or JSON feed. If you work for the provider, say so; that is welcome.

Prices are public list prices for on-demand single GPU-hours (spot, reserved and fractional-GPU offers are tracked
separately and excluded from on-demand figures). They are not quotes.

## Contributing
Start with [CONTRIBUTING.md](CONTRIBUTING.md) (setup, schema, tests) and the template in `src/gpuprice/sources/_template.py`.
Security issues: see [SECURITY.md](SECURITY.md).

## Credits
Lium (`surcyf123`) and Runcrate (`heydryft`) sources were contributed by their authors (PRs #5 and #6). The CloudGPU
source follows the feed shape proposed in PR #7. Created by [LabAgent](https://becloudready.com).
History: this repo was formed by merging the former private `gpu-price-data` repo into the original `gpu-price` repo.
