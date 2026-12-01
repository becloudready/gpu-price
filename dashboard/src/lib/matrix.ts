// Pure logic for the Core Comparison Matrix. No I/O, so it can run on server or client.

export type Tier = "on_demand" | "spot" | "community";
export type Interconnect = "SXM" | "PCIe" | "Unspecified";

export interface MatrixRow {
  provider: string;
  family: string; // H100, H200, B200, A100 ...
  vram: number | null;
  interconnect: Interconnect;
  interconnectBasis: "explicit" | "model" | "platform" | "none";
  tier: Tier;
  price: number; // USD per GPU-hour (normalized: instance price / GPU count)
  gpuCount: number;
  instance: string | null;
  region: string | null;
}

export const TIERS: { id: Tier | "reserved"; label: string; available: boolean }[] = [
  { id: "on_demand", label: "On-demand", available: true },
  { id: "spot", label: "Spot / preemptible", available: true },
  { id: "community", label: "Community", available: true },
  // Commitment prices are not collected by any source yet. Shown disabled instead of hidden so the gap is visible.
  { id: "reserved", label: "Reserved", available: false },
];

/** H100 NVL -> H100, A100 80GB -> A100. The NVL suffix is kept as interconnect information instead. */
export function matrixFamily(gpuModel: string): string {
  return gpuModel.replace(/\s+\d+\s?GB$/i, "").replace(/\s+NVL$/i, "").trim();
}

/**
 * Interconnect is not a field in any source feed, so it is derived, most reliable first:
 *  1. explicit token in the instance name (sxm / hgx / pcie)
 *  2. NVL card model (PCIe form factor, bridged NVLink)
 *  3. a short table of hyperscaler platforms whose GPU form factor is fixed by the instance family
 * Everything else is "Unspecified" rather than guessed.
 */
export function interconnectOf(
  provider: string, instance: string | null, gpuModel: string,
): { value: Interconnect; basis: MatrixRow["interconnectBasis"] } {
  const i = (instance ?? "").toLowerCase();
  if (/pcie/.test(i)) return { value: "PCIe", basis: "explicit" };
  if (/sxm|hgx/.test(i)) return { value: "SXM", basis: "explicit" };
  if (/\bnvl$/i.test(gpuModel)) return { value: "PCIe", basis: "model" };
  const sxmPlatform =
    (provider === "aws" && /^p(4d|4de|5|5e|5en|6-b200|6-b300)\./.test(i)) ||
    (provider === "gcp" && /^a[234]-/.test(i)) ||
    (provider === "azure" && /^standard_nd\d/.test(i)) ||
    (provider === "oracle" && /^bm\.gpu/.test(i));
  if (sxmPlatform) return { value: "SXM", basis: "platform" };
  if (provider === "azure" && /^standard_nc\d+ad/.test(i)) return { value: "PCIe", basis: "platform" };
  return { value: "Unspecified", basis: "none" };
}

export interface Filters {
  families: string[]; // empty = all
  interconnect: Interconnect | "any";
  vram: number | "any";
  tier: Tier;
}

export function applyFilters(rows: MatrixRow[], f: Filters): MatrixRow[] {
  return rows.filter((r) =>
    r.tier === f.tier &&
    (f.families.length === 0 || f.families.includes(r.family)) &&
    (f.interconnect === "any" || r.interconnect === f.interconnect) &&
    (f.vram === "any" || r.vram === f.vram));
}

export interface Column { key: string; family: string; vram: number | null; interconnect: Interconnect }
export interface Cell { min: number; count: number; minGpus: number; maxGpus: number; cheapest: MatrixRow }
export interface Matrix {
  columns: Column[];
  providers: string[];
  cells: Map<string, Cell>; // `${provider}|${column.key}`
  columnMin: Map<string, number>;
  columnMedian: Map<string, number>;
}

const colKey = (r: MatrixRow) => `${r.family}|${r.vram ?? "?"}|${r.interconnect}`;
const FAMILY_ORDER = ["B300", "B200", "H200", "H100", "A100"];

export function buildMatrix(rows: MatrixRow[]): Matrix {
  const cols = new Map<string, Column>();
  const cells = new Map<string, Cell>();
  const perCol = new Map<string, number[]>();
  for (const r of rows) {
    const key = colKey(r);
    cols.set(key, { key, family: r.family, vram: r.vram, interconnect: r.interconnect });
    const ck = `${r.provider}|${key}`;
    const c = cells.get(ck);
    if (!c) {
      cells.set(ck, { min: r.price, count: 1, minGpus: r.gpuCount, maxGpus: r.gpuCount, cheapest: r });
    } else {
      c.count++;
      c.minGpus = Math.min(c.minGpus, r.gpuCount);
      c.maxGpus = Math.max(c.maxGpus, r.gpuCount);
      if (r.price < c.min) { c.min = r.price; c.cheapest = r; }
    }
  }
  // one value per provider per column (its cheapest), so a provider with 20 SKUs doesn't dominate the median
  for (const [ck, c] of cells) {
    const key = ck.slice(ck.indexOf("|") + 1);
    perCol.set(key, [...(perCol.get(key) ?? []), c.min]);
  }
  const columnMin = new Map<string, number>();
  const columnMedian = new Map<string, number>();
  for (const [k, v] of perCol) {
    v.sort((a, b) => a - b);
    columnMin.set(k, v[0]);
    const m = v.length >> 1;
    columnMedian.set(k, v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2);
  }
  const order = (f: string) => { const i = FAMILY_ORDER.indexOf(f); return i < 0 ? 99 : i; };
  const columns = [...cols.values()].sort((a, b) =>
    order(a.family) - order(b.family) || a.family.localeCompare(b.family) ||
    (a.vram ?? 0) - (b.vram ?? 0) || a.interconnect.localeCompare(b.interconnect));
  const filled = (p: string) => columns.filter((c) => cells.has(`${p}|${c.key}`)).length;
  const providers = [...new Set(rows.map((r) => r.provider))]
    .sort((a, b) => filled(b) - filled(a) || a.localeCompare(b));
  return { columns, providers, cells, columnMin, columnMedian };
}
