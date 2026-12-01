import { readLake } from "@/lib/s3data";
import { interconnectOf, matrixFamily, type MatrixRow, type Tier } from "@/lib/matrix";

interface Raw {
  provider?: string; gpu_model?: string; gpu_count?: number; vram_gb?: number | null;
  price_per_gpu_hour_usd?: number; instance_type?: string | null; region?: string | null;
  pricing?: string; stale?: boolean;
}

export async function loadMatrixRows(): Promise<{ rows: MatrixRow[]; generatedAt: string | null }> {
  const [all, alt, meta] = await Promise.all([
    readLake("latest/all.json"), readLake("latest/alt_pricing.json"), readLake("latest/meta.json"),
  ]);
  if (!all) throw new Error("latest/all.json missing from lake");
  const raw: Raw[] = [...JSON.parse(all), ...(alt ? JSON.parse(alt) : [])];
  const rows: MatrixRow[] = [];
  for (const r of raw) {
    const tier = (r.pricing ?? "on_demand") as Tier;
    if (!r.provider || !r.gpu_model || !r.gpu_count || !(r.price_per_gpu_hour_usd! > 0)) continue;
    if (tier !== "on_demand" && tier !== "spot" && tier !== "community") continue;
    const ic = interconnectOf(r.provider, r.instance_type ?? null, r.gpu_model);
    rows.push({
      provider: r.provider, family: matrixFamily(r.gpu_model), vram: r.vram_gb ?? null,
      interconnect: ic.value, interconnectBasis: ic.basis, tier, price: r.price_per_gpu_hour_usd!,
      gpuCount: r.gpu_count, instance: r.instance_type ?? null, region: r.region ?? null,
    });
  }
  return { rows, generatedAt: meta ? JSON.parse(meta).generated_at_utc ?? null : null };
}
