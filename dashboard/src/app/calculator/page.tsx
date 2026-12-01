import type { Metadata } from "next";
import { Crumbs, DataNote, Shell } from "@/components/SeoPage";
import TcoCalculator from "@/components/TcoCalculator";
import { loadTcoOffers } from "@/lib/tcoData";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "GPU TCO Calculator: Cost to Run or Fine-Tune an LLM (vLLM, Ollama, TGI)" },
  description: "Estimate the monthly cost to serve a model like Llama, Qwen, gpt-oss or DeepSeek, or the cost to fine-tune it, using live GPU cloud prices. Includes GPU, RAM, disk and egress.",
  alternates: { canonical: "/calculator" },
};

export default async function CalculatorPage() {
  const { offers, generatedAt } = await loadTcoOffers();
  return (
    <Shell wide>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "TCO calculator" }]} />
      <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-zinc-50 md:text-4xl">GPU TCO calculator</h1>
      <p className="mb-8 mt-3 max-w-3xl text-slate-600 dark:text-zinc-400">
        Pick a model and describe your workload. We size the GPU memory, then price the cheapest instance at each cloud from today&apos;s list prices, including disk and egress. Built for single-node jobs: side projects, prototypes and small production services.
      </p>
      <TcoCalculator offers={offers} />
      <DataNote generatedAt={generatedAt} />
    </Shell>
  );
}
