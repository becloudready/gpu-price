// Shared by the browser table and the server render of its first page, so both show the same rows.
import { ITEMS_PER_PAGE } from "@/lib/constants";
import { normalizeRow, unique } from "@/lib/utils";
import type { GPURaw, GPURow } from "@/types/gpu";

export function toRows(raw: GPURaw[]): GPURow[] {
  return raw
    .map(normalizeRow)
    .filter((r) => (r.gpu || r.provider) && r.gpu_count !== null && r.vram !== null && r.vcpu !== null && r.ram !== null);
}

export function facets(rows: GPURow[]) {
  const prices = rows.flatMap((r) => (r.price_num === null ? [] : [r.price_num]));
  return {
    total: rows.length,
    providers: unique(rows.map((r) => r.provider).filter(Boolean)).sort(),
    gpuTypes: unique(rows.map((r) => r.gpu).filter(Boolean)).sort(),
    gpuCounts: unique(rows.map((r) => (r.gpu_count !== null ? String(r.gpu_count) : "")).filter(Boolean))
      .sort((a, b) => Number(a) - Number(b)),
    minPrice: prices.length ? Math.min(...prices) : null,
  };
}

/** What the server sends with the page: the default first page only, not the whole dataset (about 700 KB). */
export function initialTable(raw: GPURaw[], updatedAt: string | null) {
  const rows = toRows(raw);
  const cheapest = [...rows].sort((a, b) => (a.price_num ?? Infinity) - (b.price_num ?? Infinity));
  return { ...facets(rows), rows: cheapest.slice(0, ITEMS_PER_PAGE), updatedAt };
}

export type InitialTable = ReturnType<typeof initialTable>;
