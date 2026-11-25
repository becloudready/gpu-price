import { BLOCK_STORAGE_PER_GB_MONTH, DEFAULT_EGRESS, EGRESS, ENGINES, GPU_SPECS, HOURS_PER_MONTH } from "./specs";
import type { ModelSpec, Quant } from "./models";

export interface SlimOffer {
  provider: string; gpu: string; gpuCount: number; vram: number | null;
  vcpu: number | null; ram: number | null; diskTb: number | null;
  price: number; // instance price, USD per hour
  instance: string | null; region: string | null; url: string | null;
  availability: "in_stock" | "out_of_stock" | null;
}

/** Bytes per parameter. int4 includes quantization scales (about 4.4 bits). */
export const BYTES: Record<Quant, number> = { fp16: 2, fp8: 1, int4: 0.55 };
const GPU_MEM_UTIL = 0.9;
/** LoRA adapter size as a share of base parameters (roughly rank 16). Assumption. */
const ADAPTER_FRACTION = 0.005;
/** MoE routing and expert-parallel all-to-all cost, assumption. MoE throughput is the least certain estimate here. */
const MOE_PENALTY = 0.6;

export const kvBytesPerToken = (m: ModelSpec, kvBytes: number) =>
  m.layers * (m.mlaDim ?? 2 * m.kvHeads * m.headDim) * kvBytes;

export interface Line { label: string; usd: number; note?: string }
export interface Result {
  offer: SlimOffer;
  total: number;           // expected, USD for the whole scenario (training) or per month (inference)
  totalLow: number; totalHigh: number;
  lines: Line[];
  warnings: string[];
  detail: Record<string, number | string>;
}

const rate = (provider: string) => EGRESS[provider] ?? DEFAULT_EGRESS;
const usable = (o: SlimOffer) => (o.vram ? o.vram * o.gpuCount * GPU_MEM_UTIL : 0);

function diskLine(o: SlimOffer, needGB: number, months: number, copies = 1): Line {
  const have = o.diskTb != null ? o.diskTb * 1000 : null;
  if (have != null && have >= needGB) return { label: "Disk", usd: 0, note: `${needGB.toFixed(0)} GB needed, ${have.toFixed(0)} GB included` };
  const usd = needGB * copies * BLOCK_STORAGE_PER_GB_MONTH * months;
  return { label: "Disk", usd, note: have == null ? `${needGB.toFixed(0)} GB at block-storage rate (disk size not listed by provider)` : `${needGB.toFixed(0)} GB needed, only ${have.toFixed(0)} GB included` };
}
function egressLine(o: SlimOffer, gb: number): Line {
  const r = rate(o.provider);
  return { label: "Egress", usd: gb * r.perGB, note: `${gb < 10 ? gb.toFixed(2) : gb.toFixed(0)} GB at $${r.perGB}/GB${r.verified ? "" : r.perGB === 0 ? " (no fee found, unverified)" : " (list price, unverified)"}` };
}

// ---------------------------------------------------------------- inference

export interface InferenceInput {
  quant: Quant; kvFp8: boolean; engine: keyof typeof ENGINES;
  users: number;             // active users
  reqPerUserHour: number;
  avgIn: number; avgOut: number;
  targetTps: number;         // wanted tokens/s per user
  hoursPerDay: number;
  peakFactor: number;        // peak concurrency vs average
  concurrentOverride: number | null;
  bwEff?: number;
}

export function weightsGB(m: ModelSpec, q: Quant) { return m.totalB * BYTES[q]; }
export function concurrencyOf(i: InferenceInput) {
  if (i.concurrentOverride) return Math.max(1, Math.round(i.concurrentOverride));
  const latency = i.avgOut / Math.max(1, i.targetTps) + 1; // generation time plus about 1 s of prefill/queue
  return Math.max(1, Math.ceil((i.users * i.reqPerUserHour * latency / 3600) * i.peakFactor));
}

export function stepsPerSec(m: ModelSpec, q: Quant, o: SlimOffer, B: number, ctxAvg: number, kvBytes: number, eff: number): number {
  const spec = GPU_SPECS[o.gpu]; if (!spec) return 0;
  const total = weightsGB(m, q), active = m.activeB * BYTES[q];
  // MoE: with a batch, more experts get touched per step, so weight reads grow toward the full model
  const touched = m.experts && m.topK ? 1 - Math.pow(1 - m.topK / m.experts, B) : 1;
  const wRead = active + (total - active) * touched;
  const kvRead = B * ctxAvg * kvBytesPerToken(m, kvBytes) / 1e9;
  const tpEff = (o.gpuCount > 1 ? 0.85 : 1) * (m.experts ? MOE_PENALTY : 1);
  const bwSteps = (spec.bw * o.gpuCount * eff * tpEff) / (wRead + kvRead);
  const computeSteps = (spec.tflops * 1e3 * o.gpuCount * 0.4) / (2 * m.activeB * B); // TFLOPS*1e3 = GFLOPS, active in B params -> GFLOP/token
  return Math.min(bwSteps, computeSteps);
}

export function sizeInference(m: ModelSpec, i: InferenceInput, offers: SlimOffer[]): { results: Result[]; concurrent: number; minGB: number } {
  const eng = ENGINES[i.engine]; const eff = i.bwEff ?? eng.bwEff;
  const kvB = i.kvFp8 ? 1 : 2;
  const seq = i.avgIn + i.avgOut, ctxAvg = i.avgIn + i.avgOut / 2;
  const kvReq = kvBytesPerToken(m, kvB) * seq / 1e9;
  const concurrent = concurrencyOf(i);
  const w = weightsGB(m, i.quant);
  const hours = i.hoursPerDay * 30;
  const reqMonth = i.users * i.reqPerUserHour * i.hoursPerDay * 30;
  const outTokMonth = reqMonth * i.avgOut;
  const ramRec = Math.max(16, Math.ceil(w));
  const results: Result[] = [];

  for (const o of offers) {
    if (!GPU_SPECS[o.gpu] || !o.vram) continue;
    const overhead = 0.06 * w + 1.0 * o.gpuCount;
    const free = usable(o) - w - overhead;
    if (free < kvReq) continue; // weights plus one request do not fit
    const bMem = Math.floor(free / kvReq);
    const bCap = Math.min(bMem, eng.maxBatch);
    if (stepsPerSec(m, i.quant, o, 1, ctxAvg, kvB, eff) < i.targetTps) continue; // too slow for even one user
    let lo = 1, hi = Math.max(1, bCap);
    while (lo < hi) { const mid = Math.ceil((lo + hi) / 2); stepsPerSec(m, i.quant, o, mid, ctxAvg, kvB, eff) >= i.targetTps ? (lo = mid) : (hi = mid - 1); }
    const maxB = lo;
    const replicas = Math.ceil(concurrent / maxB);
    const gpuUsd = replicas * o.price * hours;
    const diskNeed = w + 30;
    const warnings: string[] = [];
    if (i.engine === "ollama" && concurrent > eng.maxBatch) warnings.push(`Ollama handles about ${eng.maxBatch} parallel requests; ${concurrent} concurrent will queue. Use vLLM.`);
    if (o.ram != null && o.ram < ramRec) warnings.push(`RAM ${o.ram} GB is below the ${ramRec} GB rule of thumb for loading this model.`);
    if (m.experts) warnings.push("MoE throughput is the least certain estimate. Benchmark before committing.");
    const bytesPerReq = i.avgOut * 250 + 3000; // streamed chunk is roughly 250 bytes per token plus headers
    const egressGB = reqMonth * bytesPerReq / 1e9;
    const disk = diskLine(o, diskNeed, hours / HOURS_PER_MONTH, replicas);
    const egress = egressLine(o, egressGB);
    const total = gpuUsd + disk.usd + egress.usd;
    results.push({
      offer: o, total, totalLow: total, totalHigh: total,
      lines: [
        { label: "GPU", usd: gpuUsd, note: `${replicas} × ${o.gpuCount}×${o.gpu} at $${o.price.toFixed(2)}/hr × ${hours} h` },
        { label: "CPU and RAM", usd: 0, note: `included: ${o.vcpu ?? "?"} vCPU, ${o.ram ?? "?"} GB RAM` },
        disk, egress,
      ],
      warnings,
      detail: { replicas, maxBatch: maxB, perUserTps: Math.round(stepsPerSec(m, i.quant, o, Math.min(maxB, concurrent), ctxAvg, kvB, eff)), weightsGB: Math.round(w), kvPerReqGB: +kvReq.toFixed(3), perMTok: outTokMonth > 0 ? total / (outTokMonth / 1e6) : 0, outTokMonth, reqMonth, egressGB },
    });
  }
  return { results: bestPerProvider(results), concurrent, minGB: w + 0.06 * w + 1 + kvReq };
}

// ----------------------------------------------------------------- training

export type Method = "full" | "lora" | "qlora";
export interface TrainInput {
  method: Method; tokens: number; epochs: number; seqLen: number;
  setupHours: number; // download, environment, evaluation, billed
}

const MFU: Record<Method, [number, number, number]> = { full: [0.2, 0.3, 0.4], lora: [0.15, 0.25, 0.35], qlora: [0.1, 0.2, 0.3] };
const FLOP_K: Record<Method, number> = { full: 8, lora: 6, qlora: 6 }; // x active params x tokens; includes activation checkpointing

export function trainMemoryGB(m: ModelSpec, t: TrainInput) {
  const adapter = ADAPTER_FRACTION * m.totalB * 16; // adapter weights + grads + Adam state
  const weights = t.method === "full" ? m.totalB * 16 : t.method === "lora" ? m.totalB * 2 + adapter : m.totalB * 0.55 + adapter;
  const s = t.seqLen, h = m.hidden;
  const act = (m.layers * s * h * 2 + 34 * s * h + s * m.vocab * 8) / 1e9; // checkpoints + one live layer + logits, micro-batch 1
  return { weights, act, total: (weights + act) * 1.1 + 2 };
}

export function sizeTraining(m: ModelSpec, t: TrainInput, offers: SlimOffer[]): { results: Result[]; minGB: number; mem: ReturnType<typeof trainMemoryGB> } {
  const mem = trainMemoryGB(m, t);
  const results: Result[] = [];
  const dsTokens = t.tokens * t.epochs;
  const flops = FLOP_K[t.method] * m.activeB * 1e9 * dsTokens;
  const fp16GB = m.totalB * 2;
  const ramRec = Math.max(32, Math.ceil(fp16GB * 0.5));
  const dlGB = t.method === "full" ? fp16GB : Math.max(0.1, m.totalB * ADAPTER_FRACTION * 2);
  const diskNeed = fp16GB + (t.method === "full" ? 2 * fp16GB : fp16GB) + t.tokens * 4 / 1e9 + 50;
  const [mLow, mExp, mHigh] = MFU[t.method];

  for (const o of offers) {
    const spec = GPU_SPECS[o.gpu]; if (!spec || !o.vram) continue;
    if (usable(o) < mem.total) continue;
    const scale = o.gpuCount > 1 ? 0.9 : 1;
    const hrs = (mfu: number) => flops / (o.gpuCount * spec.tflops * 1e12 * mfu * scale) / 3600;
    const cost = (h: number) => (h + t.setupHours) * o.price;
    const hExp = hrs(mExp), hLow = hrs(mHigh), hHigh = hrs(mLow);
    const months = (hExp + t.setupHours) / HOURS_PER_MONTH;
    const disk = diskLine(o, diskNeed, months);
    const egress = egressLine(o, dlGB);
    const warnings: string[] = [];
    if (o.ram != null && o.ram < ramRec) warnings.push(`RAM ${o.ram} GB is below the ${ramRec} GB rule of thumb for loading this model.`);
    if (m.experts) warnings.push("MoE fine-tuning kernels often run well below dense efficiency. Treat the high estimate as likelier.");
    results.push({
      offer: o,
      total: cost(hExp) + disk.usd + egress.usd, totalLow: cost(hLow) + disk.usd + egress.usd, totalHigh: cost(hHigh) + disk.usd + egress.usd,
      lines: [
        { label: "GPU", usd: cost(hExp), note: `${hExp.toFixed(1)} h training + ${t.setupHours} h setup at $${o.price.toFixed(2)}/hr` },
        { label: "CPU and RAM", usd: 0, note: `included: ${o.vcpu ?? "?"} vCPU, ${o.ram ?? "?"} GB RAM` },
        disk, egress,
      ],
      warnings,
      detail: { hoursExp: hExp, hoursLow: hLow, hoursHigh: hHigh, vramNeeded: Math.ceil(mem.total) },
    });
  }
  return { results: bestPerProvider(results), minGB: mem.total, mem };
}

/** Per provider keep the cheapest viable offer, preferring ones not reported out of stock; rank in-stock/unknown above out-of-stock, then by cost. */
const oos = (r: Result) => (r.offer.availability === "out_of_stock" ? 1 : 0);
const byRank = (a: Result, b: Result) => oos(a) - oos(b) || a.total - b.total;
function bestPerProvider(rs: Result[]): Result[] {
  const best = new Map<string, Result>();
  for (const r of rs) { const b = best.get(r.offer.provider); if (!b || byRank(r, b) < 0) best.set(r.offer.provider, r); }
  return [...best.values()].sort(byRank);
}

/** Single-node layouts (1, 2, 4 or 8 GPUs) that hold `gb` of memory at 90% usable, e.g. "2 × 80 GB". */
export function fitLayouts(gb: number): string[] {
  const out: string[] = [];
  for (const v of [24, 32, 48, 80, 96, 141, 192]) { const need = Math.ceil(gb / (v * GPU_MEM_UTIL)); const n = [1, 2, 4, 8].find((k) => k >= need); if (n) out.push(`${n} × ${v} GB`); }
  return out.length ? out : ["more than one 8-GPU node (not covered)"];
}
