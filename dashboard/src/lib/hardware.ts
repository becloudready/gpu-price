import "server-only";

// Local preview of hardware listings (docs/HARDWARE.md). Reads the validator's JSON from a file outside git.
// Without HARDWARE_PREVIEW_FILE there is no data and /gpu-servers is a 404, so production shows nothing.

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

export async function loadHardware(): Promise<HardwareSubmission | null> {
  const file = process.env.HARDWARE_PREVIEW_FILE;
  if (!file) return null;
  const { readFile } = await import("node:fs/promises");
  return JSON.parse(await readFile(file, "utf8")) as HardwareSubmission;
}
