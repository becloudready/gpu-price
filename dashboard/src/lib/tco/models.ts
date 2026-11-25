// Model catalog. Architecture fields (layers, KV heads, head dim, hidden size, vocab, MLA, experts)
// come from each model's published Hugging Face config.json (fetched and checked 2026-11-24).
// Parameter counts are the publishers' stated totals. MoE: totalB drives memory, activeB drives compute.
export type Quant = "fp16" | "fp8" | "int4";

export interface ModelSpec {
  id: string;
  name: string;
  family: string;
  totalB: number;
  activeB: number;
  layers: number;
  kvHeads: number;
  headDim: number;
  hidden: number;
  vocab: number;
  /** DeepSeek MLA: cached elements per token per layer (kv_lora_rank + qk_rope_head_dim). Overrides kvHeads/headDim. */
  mlaDim?: number;
  /** MoE routing: experts and experts used per token. */
  experts?: number;
  topK?: number;
  defaultQuant: Quant;
  blurb: string;
}

export const MODELS: ModelSpec[] = [
  { id: "llama-3.2-3b", name: "Llama 3.2 3B", family: "Llama", totalB: 3.21, activeB: 3.21, layers: 28, kvHeads: 8, headDim: 128, hidden: 3072, vocab: 128256, defaultQuant: "fp16", blurb: "Tiny assistant, runs on almost anything" },
  { id: "llama-3.1-8b", name: "Llama 3.1 8B", family: "Llama", totalB: 8.03, activeB: 8.03, layers: 32, kvHeads: 8, headDim: 128, hidden: 4096, vocab: 128256, defaultQuant: "fp16", blurb: "The common starting point" },
  { id: "mistral-7b", name: "Mistral 7B v0.3", family: "Mistral", totalB: 7.25, activeB: 7.25, layers: 32, kvHeads: 8, headDim: 128, hidden: 4096, vocab: 32768, defaultQuant: "fp16", blurb: "Compact general model" },
  { id: "qwen2.5-7b", name: "Qwen2.5 7B", family: "Qwen", totalB: 7.62, activeB: 7.62, layers: 28, kvHeads: 4, headDim: 128, hidden: 3584, vocab: 152064, defaultQuant: "fp16", blurb: "Small KV cache, good for many users" },
  { id: "gemma-2-9b", name: "Gemma 2 9B", family: "Gemma", totalB: 9.24, activeB: 9.24, layers: 42, kvHeads: 8, headDim: 256, hidden: 3584, vocab: 256000, defaultQuant: "fp16", blurb: "Large vocabulary, heavier KV cache" },
  { id: "gpt-oss-20b", name: "gpt-oss 20B", family: "gpt-oss", totalB: 21.5, activeB: 3.6, layers: 24, kvHeads: 8, headDim: 64, hidden: 2880, vocab: 201088, experts: 32, topK: 4, defaultQuant: "int4", blurb: "MoE, 4-bit native, fast per token" },
  { id: "qwen3-30b-a3b", name: "Qwen3 30B-A3B", family: "Qwen", totalB: 30.5, activeB: 3.3, layers: 48, kvHeads: 4, headDim: 128, hidden: 2048, vocab: 151936, experts: 128, topK: 8, defaultQuant: "int4", blurb: "MoE, 3B active parameters" },
  { id: "qwen2.5-32b", name: "Qwen2.5 32B", family: "Qwen", totalB: 32.5, activeB: 32.5, layers: 64, kvHeads: 8, headDim: 128, hidden: 5120, vocab: 152064, defaultQuant: "int4", blurb: "Strong mid-size dense model" },
  { id: "r1-distill-qwen-32b", name: "DeepSeek-R1-Distill-Qwen 32B", family: "DeepSeek", totalB: 32.8, activeB: 32.8, layers: 64, kvHeads: 8, headDim: 128, hidden: 5120, vocab: 152064, defaultQuant: "int4", blurb: "Reasoning distill of R1" },
  { id: "mixtral-8x7b", name: "Mixtral 8x7B", family: "Mistral", totalB: 46.7, activeB: 12.9, layers: 32, kvHeads: 8, headDim: 128, hidden: 4096, vocab: 32000, experts: 8, topK: 2, defaultQuant: "int4", blurb: "Classic MoE" },
  { id: "llama-3.3-70b", name: "Llama 3.3 70B", family: "Llama", totalB: 70.6, activeB: 70.6, layers: 80, kvHeads: 8, headDim: 128, hidden: 8192, vocab: 128256, defaultQuant: "int4", blurb: "Top open dense model for one node" },
  { id: "qwen2.5-72b", name: "Qwen2.5 72B", family: "Qwen", totalB: 72.7, activeB: 72.7, layers: 80, kvHeads: 8, headDim: 128, hidden: 8192, vocab: 152064, defaultQuant: "int4", blurb: "Large dense model" },
  { id: "gpt-oss-120b", name: "gpt-oss 120B", family: "gpt-oss", totalB: 116.8, activeB: 5.1, layers: 36, kvHeads: 8, headDim: 64, hidden: 2880, vocab: 201088, experts: 128, topK: 4, defaultQuant: "int4", blurb: "MoE that fits one 80 GB GPU in 4-bit" },
  { id: "deepseek-v3", name: "DeepSeek V3 / V3.2", family: "DeepSeek", totalB: 671, activeB: 37, layers: 61, kvHeads: 128, headDim: 56, hidden: 7168, vocab: 129280, mlaDim: 576, experts: 256, topK: 8, defaultQuant: "fp8", blurb: "671B MoE, needs a full 8-GPU node" },
];

export const modelById = (id: string) => MODELS.find((m) => m.id === id) ?? MODELS[1];
