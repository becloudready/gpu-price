// Sanity checks for the TCO engine. Run: npx tsx scripts/tco-check.ts
import { kvBytesPerToken, weightsGB, sizeInference, sizeTraining, trainMemoryGB, concurrencyOf, type SlimOffer } from "../src/lib/tco/engine";
import { modelById } from "../src/lib/tco/models";
let fail = 0;
const eq = (name: string, got: number, want: number, tol = 0.02) => { const ok = Math.abs(got - want) <= Math.abs(want) * tol; if (!ok) fail++; console.log(ok ? "ok  " : "FAIL", name, got, "want", want); };
// VMware worked example: Llama-3.1-8B-class KV is 0.000122 GiB per token at fp16
eq("llama8b kv bytes/token", kvBytesPerToken(modelById("llama-3.1-8b"), 2), 131072, 0);
eq("llama8b fp16 weights GB", weightsGB(modelById("llama-3.1-8b"), "fp16"), 16.06);
eq("deepseek fp8 weights GB", weightsGB(modelById("deepseek-v3"), "fp8"), 671);
eq("deepseek MLA kv bytes/token (fp16)", kvBytesPerToken(modelById("deepseek-v3"), 2), 61 * 576 * 2, 0);
// MLA cache vs the equivalent full-MHA cache (128 heads x 128 dim K+V): about 57x per DeepSeek's own claims family
const mha = 61 * 2 * 128 * 128 * 2; console.log("MHA/MLA ratio", (mha / (61 * 576 * 2)).toFixed(1));
const o = (gpu: string, n: number, vram: number, price: number, extra: Partial<SlimOffer> = {}): SlimOffer => ({ provider: "x" + gpu + n, gpu, gpuCount: n, vram, vcpu: 32, ram: 256, diskTb: 2, price, instance: null, region: null, url: null, availability: null, ...extra });
const offers = [o("RTX 4090", 1, 24, 0.5), o("H100", 1, 80, 2.5), o("H100", 8, 80, 20), o("H200", 8, 141, 30), o("B200", 8, 180, 45)];
const inf = (id: string, q: "fp16" | "fp8" | "int4") => sizeInference(modelById(id), { quant: q, kvFp8: false, engine: "vllm", users: 100, reqPerUserHour: 10, avgIn: 500, avgOut: 300, targetTps: 20, hoursPerDay: 24, peakFactor: 3, concurrentOverride: null }, offers);
const a = inf("llama-3.1-8b", "fp16"); console.log("8B fp16 concurrent", a.concurrent, a.results.map((r) => `${r.offer.gpu}x${r.offer.gpuCount} $${r.total.toFixed(0)}/mo repl=${r.detail.replicas} B=${r.detail.maxBatch} tps=${r.detail.perUserTps}`));
const b = inf("llama-3.3-70b", "int4"); console.log("70B int4", b.results.map((r) => `${r.offer.gpu}x${r.offer.gpuCount} $${r.total.toFixed(0)}/mo repl=${r.detail.replicas} B=${r.detail.maxBatch} tps=${r.detail.perUserTps}`));
const d = inf("deepseek-v3", "fp8"); console.log("DeepSeek V3 fp8", d.results.map((r) => `${r.offer.gpu}x${r.offer.gpuCount} $${r.total.toFixed(0)}/mo B=${r.detail.maxBatch} tps=${r.detail.perUserTps}`));
if (d.results.some((r) => r.offer.gpu === "H100")) { fail++; console.log("FAIL: DeepSeek fp8 must not fit 8xH100 (640GB)"); }
if (!d.results.some((r) => r.offer.gpu === "H200")) { fail++; console.log("FAIL: DeepSeek fp8 should fit 8xH200"); }
const mem = trainMemoryGB(modelById("llama-3.1-8b"), { method: "qlora", tokens: 1e7, epochs: 1, seqLen: 2048, setupHours: 1 });
console.log("8B qlora mem", mem); if (mem.total > 24) { fail++; console.log("FAIL: 8B QLoRA should fit a 24GB card"); }
const full8 = trainMemoryGB(modelById("llama-3.1-8b"), { method: "full", tokens: 1e7, epochs: 1, seqLen: 2048, setupHours: 1 }); console.log("8B full mem", full8.total.toFixed(0), "GB (expect > 128)");
const t = sizeTraining(modelById("llama-3.1-8b"), { method: "qlora", tokens: 2e7, epochs: 2, seqLen: 2048, setupHours: 1 }, offers);
console.log("8B qlora 20Mx2", t.results.map((r) => `${r.offer.gpu}x${r.offer.gpuCount} $${r.totalLow.toFixed(0)}-${r.totalHigh.toFixed(0)} h=${(r.detail.hoursExp as number).toFixed(1)}`));
console.log(fail ? `${fail} FAILED` : "all checks passed"); process.exit(fail ? 1 : 0);
