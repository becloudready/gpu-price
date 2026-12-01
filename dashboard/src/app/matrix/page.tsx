import type { Metadata } from "next";
import { Crumbs, DataNote, Shell } from "@/components/SeoPage";
import MatrixView from "@/components/MatrixView";
import { loadMatrixRows } from "@/lib/matrixData";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "GPU Cloud Core Comparison Matrix: H100, H200, B200, A100 by Provider" },
  description: "Per-GPU-hour prices for H100, H200, B200 and A100 across cloud providers, filterable by interconnect, VRAM and pricing tier.",
  alternates: { canonical: "/matrix" },
};

export default async function MatrixPage() {
  const { rows, generatedAt } = await loadMatrixRows();
  return (
    <Shell wide>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "Comparison matrix" }]} />
      <h1 className="text-3xl font-bold text-slate-900 dark:text-zinc-50">Core Comparison Matrix</h1>
      <p className="mb-6 mt-3 max-w-3xl text-slate-600 dark:text-zinc-400">
        Lowest price per GPU-hour by provider, normalized as instance price divided by GPU count.
        Each cell is the provider&apos;s cheapest matching offer.
      </p>
      <MatrixView rows={rows} />
      <DataNote generatedAt={generatedAt} />
    </Shell>
  );
}
