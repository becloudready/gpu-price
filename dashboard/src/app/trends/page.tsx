import type { Metadata } from "next";
import { Crumbs, DataNote, Shell } from "@/components/SeoPage";
import TrendsView from "@/components/TrendsView";
import { readLake } from "@/lib/s3data";
import type { TrendData } from "@/lib/trends";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "GPU Cloud Price Trends: Market Index, Movers, Spot Discounts and Cost Calculator" },
  description: "Track H100, H200, B200 and A100 cloud prices over time: market index, biggest movers, hyperscaler premium, spot discounts and a FinOps cost calculator.",
  alternates: { canonical: "/trends" },
};

export default async function TrendsPage() {
  const raw = await readLake("trends/daily.json");
  if (!raw) throw new Error("trends/daily.json missing from lake. Run `gpup publish-history`.");
  const data = JSON.parse(raw) as TrendData;
  return (
    <Shell wide>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "Trends" }]} />
      <h1 className="text-3xl font-bold text-slate-900 dark:text-zinc-50">GPU Price Trends</h1>
      <p className="mb-6 mt-3 max-w-3xl text-slate-600 dark:text-zinc-400">
        Pick a view. Every chart is built from one price per provider per day (the provider&apos;s cheapest offer for that GPU),
        so a provider with many SKUs does not outweigh a provider with one.
      </p>
      <TrendsView data={data} />
      <DataNote generatedAt={data.days[data.days.length - 1] ?? null} />
    </Shell>
  );
}
