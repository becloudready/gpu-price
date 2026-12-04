import "server-only";
import { readLake } from "./s3data";

// Hardware listings (docs/HARDWARE.md). The site reads published/hardware/listings.json from the lake.
// HARDWARE_PREVIEW_FILE swaps in a local validator output, drafts included, for previewing.

export interface HardwareOffer {
  product: string;
  category: string;
  gpu: string | null;
  gpus_per_unit: number | null;
  cpu: string | null;
  ram: string | null;
  price_unit: string;
  price_type: "list" | "guide" | "firm_quote" | "on_request";
  price_low: number | null;
  price_high: number | null;
  currency: string | null;
  condition: string;
  lead_time_min_weeks: number | null;
  lead_time_max_weeks: number | null;
  warranty: string | null;
  eligibility: string | null;
}

export interface HardwareSubmission {
  vendor: { vendor_name: string | null; website: string | null; valid_from: string | null; valid_until: string | null };
  offers: HardwareOffer[];
  publishable: boolean;
  blockers: string[];
}

/** Null means there is nothing to show: no page, no nav link, no sitemap entry. */
export async function loadHardware(): Promise<HardwareSubmission | null> {
  const file = process.env.HARDWARE_PREVIEW_FILE;
  if (file) {
    const { readFile } = await import("node:fs/promises");
    return JSON.parse(await readFile(file, "utf8")) as HardwareSubmission;
  }
  try {
    const body = await readLake("hardware/listings.json");
    if (!body) return null;
    const data = JSON.parse(body) as HardwareSubmission;
    const today = new Date().toISOString().slice(0, 10);
    const expired = !data.vendor.valid_until || data.vendor.valid_until < today;
    return data.publishable && !expired && data.offers.length ? data : null;
  } catch (err) {
    console.error(`hardware listings unavailable: ${(err as Error).message}`);
    return null;
  }
}
