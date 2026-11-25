import { readLake } from "@/lib/s3data";
import type { SlimOffer } from "@/lib/tco/engine";

interface Raw {
  provider?: string; gpu_model?: string; gpu_count?: number; vram_gb?: number | null; vcpus?: number | null;
  system_ram_gb?: number | null; local_storage_tb?: number | null; instance_price_usd_per_hour?: number;
  instance_type?: string | null; region?: string | null; deploy_url?: string | null; pricing?: string;
  stale?: boolean; availability?: "in_stock" | "out_of_stock" | null;
}

/** On-demand, non-stale offers with the fields the TCO calculator needs. */
export async function loadTcoOffers(): Promise<{ offers: SlimOffer[]; generatedAt: string | null }> {
  const [all, meta] = await Promise.all([readLake("latest/all.json"), readLake("latest/meta.json")]);
  if (!all) throw new Error("latest/all.json missing from lake");
  const offers: SlimOffer[] = [];
  for (const r of JSON.parse(all) as Raw[]) {
    if (r.stale || (r.pricing ?? "on_demand") !== "on_demand") continue;
    if (!r.provider || !r.gpu_model || !r.gpu_count || !(r.instance_price_usd_per_hour! > 0)) continue;
    offers.push({
      provider: r.provider, gpu: r.gpu_model, gpuCount: r.gpu_count, vram: r.vram_gb ?? null, vcpu: r.vcpus ?? null,
      ram: r.system_ram_gb ?? null, diskTb: r.local_storage_tb ?? null, price: r.instance_price_usd_per_hour!,
      instance: r.instance_type ?? null, region: r.region ?? null, url: r.deploy_url ?? null, availability: r.availability ?? null,
    });
  }
  return { offers, generatedAt: meta ? JSON.parse(meta).generated_at_utc ?? null : null };
}
