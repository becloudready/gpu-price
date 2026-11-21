// Pure trend math over the compact daily file (one row per day x provider x gpu_model x tier).

export type TrendTier = "on_demand" | "spot" | "community";
export interface TrendRow { dt: string; p: string; g: string; t: TrendTier; min: number; med: number; n: number }
export interface TrendNote { provider: string; dt: string; note: string }
export interface TrendData { rows: TrendRow[]; notes: TrendNote[]; days: string[] }

export type Group = "all" | "hyperscaler" | "neocloud";
const HYPERSCALERS = new Set(["aws", "azure", "gcp", "oracle"]);
export const groupOf = (p: string): Exclude<Group, "all"> => (HYPERSCALERS.has(p) ? "hyperscaler" : "neocloud");
const inGroup = (p: string, g: Group) => g === "all" || groupOf(p) === g;

export function median(v: number[]): number {
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

export function windowDays(days: string[], n: number | "all"): string[] {
  return n === "all" ? days : days.slice(-n);
}

export interface Opts {
  gpus: string[]; tier: TrendTier; group: Group; days: string[];
  likeForLike: boolean;
}

/** provider -> day -> cheapest per-GPU price for that provider/gpu, within the selected scope */
function providerSeries(rows: TrendRow[], gpu: string, o: Opts) {
  const out = new Map<string, Map<string, number>>();
  const dayset = new Set(o.days);
  for (const r of rows) {
    if (r.g !== gpu || r.t !== o.tier || !dayset.has(r.dt) || !inGroup(r.p, o.group)) continue;
    if (!out.has(r.p)) out.set(r.p, new Map());
    out.get(r.p)!.set(r.dt, r.min);
  }
  if (o.likeForLike && o.days.length > 1) {
    const first = o.days[0], last = o.days[o.days.length - 1];
    for (const [p, m] of out) if (!m.has(first) || !m.has(last)) out.delete(p);
  }
  return out;
}

export interface IndexPoint { dt: string; [gpu: string]: number | string | null }

/** Market line per GPU: median (or cheapest) across providers' cheapest offers, per day. */
export function marketIndex(rows: TrendRow[], o: Opts, metric: "median" | "cheapest", rebase: boolean) {
  const per = Object.fromEntries(o.gpus.map((g) => [g, providerSeries(rows, g, o)]));
  const pts: IndexPoint[] = o.days.map((dt) => {
    const pt: IndexPoint = { dt };
    for (const g of o.gpus) {
      const v = [...per[g].values()].map((m) => m.get(dt)).filter((x): x is number => x !== undefined);
      pt[g] = v.length ? (metric === "median" ? median(v) : Math.min(...v)) : null;
    }
    return pt;
  });
  if (rebase) {
    for (const g of o.gpus) {
      const base = pts.find((p) => p[g] !== null)?.[g] as number | undefined;
      if (base) pts.forEach((p) => { if (p[g] !== null) p[g] = ((p[g] as number) / base) * 100; });
    }
  }
  const providers = Object.fromEntries(o.gpus.map((g) => [g, per[g].size]));
  return { pts, providers };
}

export interface Mover { provider: string; gpu: string; first: number; last: number; pct: number; firstDt: string; lastDt: string; changes: number }

export function movers(rows: TrendRow[], o: Opts, allGpus: string[]): Mover[] {
  const out: Mover[] = [];
  for (const g of allGpus) {
    for (const [p, m] of providerSeries(rows, g, { ...o, likeForLike: false })) {
      const ds = [...m.keys()].sort();
      if (ds.length < 2) continue;
      const first = m.get(ds[0])!, last = m.get(ds[ds.length - 1])!;
      let changes = 0;
      for (let i = 1; i < ds.length; i++) if (Math.abs(m.get(ds[i])! / m.get(ds[i - 1])! - 1) > 0.005) changes++;
      out.push({ provider: p, gpu: g, first, last, pct: (last / first - 1) * 100, firstDt: ds[0], lastDt: ds[ds.length - 1], changes });
    }
  }
  return out.sort((a, b) => Math.abs(b.pct) - Math.abs(a.pct));
}

/** Hyperscaler median / neocloud median per day for one GPU (>1 means hyperscalers cost more). */
export function premiumSeries(rows: TrendRow[], gpu: string, o: Opts) {
  const h = providerSeries(rows, gpu, { ...o, group: "hyperscaler", likeForLike: false });
  const n = providerSeries(rows, gpu, { ...o, group: "neocloud", likeForLike: false });
  return o.days.map((dt) => {
    const hv = [...h.values()].map((m) => m.get(dt)).filter((x): x is number => x !== undefined);
    const nv = [...n.values()].map((m) => m.get(dt)).filter((x): x is number => x !== undefined);
    return { dt, hyper: hv.length ? median(hv) : null, neo: nv.length ? median(nv) : null,
             ratio: hv.length && nv.length ? median(hv) / median(nv) : null, nh: hv.length, nn: nv.length };
  });
}

/** Spread across providers per day for one GPU: cheapest, median, most expensive. */
export function spreadSeries(rows: TrendRow[], gpu: string, o: Opts) {
  const per = providerSeries(rows, gpu, o);
  return o.days.map((dt) => {
    const v = [...per.values()].map((m) => m.get(dt)).filter((x): x is number => x !== undefined);
    return { dt, min: v.length ? Math.min(...v) : null, med: v.length ? median(v) : null, max: v.length ? Math.max(...v) : null, n: v.length };
  });
}

export interface Discount { gpu: string; provider: string; onDemand: number; alt: number; tier: TrendTier; pct: number }

/** Latest-day alt-tier discount versus the same provider's on-demand price for the same GPU. */
export function altDiscounts(rows: TrendRow[], lastDay: string): Discount[] {
  const od = new Map<string, number>();
  for (const r of rows) if (r.dt === lastDay && r.t === "on_demand") od.set(`${r.p}|${r.g}`, r.min);
  const out: Discount[] = [];
  for (const r of rows) {
    if (r.dt !== lastDay || r.t === "on_demand") continue;
    const base = od.get(`${r.p}|${r.g}`);
    if (base) out.push({ gpu: r.g, provider: r.p, onDemand: base, alt: r.min, tier: r.t, pct: (1 - r.min / base) * 100 });
  }
  return out.sort((a, b) => b.pct - a.pct);
}

/** Fraction of hours a commitment must be used to beat on-demand: (1 - discount). */
export const breakEvenUtilization = (discountPct: number) => 1 - discountPct / 100;
