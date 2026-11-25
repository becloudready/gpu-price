// Hardware and pricing reference data for the TCO calculator.
// GPU figures are NVIDIA/AMD spec-sheet values (memory bandwidth GB/s, dense BF16/FP16 tensor TFLOPS).
// They are approximate and only used for relative sizing; edit here if a spec is wrong.
export const GPU_SPECS: Record<string, { bw: number; tflops: number }> = {
  "H100": { bw: 3350, tflops: 989 }, "H100 NVL": { bw: 3900, tflops: 835 },
  "H200": { bw: 4800, tflops: 989 }, "H200 NVL": { bw: 4800, tflops: 835 },
  "B200": { bw: 8000, tflops: 2250 }, "B300": { bw: 8000, tflops: 2250 },
  "A100 80GB": { bw: 2039, tflops: 312 }, "A100 40GB": { bw: 1555, tflops: 312 },
  "L40S": { bw: 864, tflops: 362 }, "L40": { bw: 864, tflops: 181 }, "L4": { bw: 300, tflops: 121 },
  "A40": { bw: 696, tflops: 150 }, "A6000": { bw: 768, tflops: 155 }, "RTX 6000 Ada": { bw: 960, tflops: 182 },
  "A10": { bw: 600, tflops: 125 }, "A10G": { bw: 600, tflops: 70 }, "A5000": { bw: 768, tflops: 111 },
  "A4000": { bw: 448, tflops: 76 }, "A30": { bw: 933, tflops: 165 }, "T4": { bw: 320, tflops: 65 },
  "V100 16GB": { bw: 900, tflops: 125 }, "RTX 3090": { bw: 936, tflops: 71 }, "RTX 4090": { bw: 1008, tflops: 165 },
  "RTX 5090": { bw: 1792, tflops: 210 }, "RTX PRO 6000": { bw: 1792, tflops: 500 }, "MI300X": { bw: 5300, tflops: 1307 },
};

export interface EngineProfile { label: string; bwEff: number; maxBatch: number; note: string }
// bwEff = share of peak memory bandwidth the engine realistically reaches during decode.
// These are planning assumptions, not benchmarks. Override-able in the UI.
export const ENGINES: Record<string, EngineProfile> = {
  vllm: { label: "vLLM", bwEff: 0.65, maxBatch: 256, note: "Continuous batching and PagedAttention. Best for many concurrent users." },
  sglang: { label: "SGLang", bwEff: 0.65, maxBatch: 256, note: "Similar to vLLM, strong with shared prompt prefixes." },
  tgi: { label: "TGI", bwEff: 0.55, maxBatch: 128, note: "Hugging Face Text Generation Inference." },
  ollama: { label: "Ollama", bwEff: 0.45, maxBatch: 4, note: "Built for one local user. Concurrency above a few requests queues." },
};

// Egress $/GB by provider. Hyperscaler figures are standard first-tier internet egress list prices
// and not re-verified here; neo-cloud entries are "no egress fee reported" and unverified.
// verified=false means: check the provider's own pricing page before relying on it.
export const EGRESS: Record<string, { perGB: number; verified: boolean }> = {
  aws: { perGB: 0.09, verified: false }, azure: { perGB: 0.087, verified: false },
  gcp: { perGB: 0.12, verified: false }, oracle: { perGB: 0.0085, verified: false },
};
export const DEFAULT_EGRESS = { perGB: 0, verified: false };

/** Block storage $/GB-month when an offer does not list local disk. Typical cloud list price, assumption. */
export const BLOCK_STORAGE_PER_GB_MONTH = 0.08;
export const HOURS_PER_MONTH = 730;
