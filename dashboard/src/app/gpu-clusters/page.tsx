import type { Metadata } from "next";
import Link from "next/link";
import LeadForm from "@/components/LeadForm";
import { Crumbs, Shell } from "@/components/SeoPage";

// Per request, so the header can show "GPU Servers" when a listing is live.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Rent Bare Metal GPU Clusters: H100, H200, B200, B300" },
  description: "Tell us the GPUs, count, start date and term you need, and we will look for bare metal cluster capacity.",
  alternates: { canonical: "/gpu-clusters" },
};

export default function GpuClustersPage() {
  return (
    <Shell>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "GPU Clusters" }]} />
      <h1 className="text-3xl font-bold text-slate-900 dark:text-zinc-50">Request Bare Metal GPU Cluster Capacity</h1>
      <p className="mt-3 text-slate-600 dark:text-zinc-400">
        For multi-node or longer-term needs that hourly cloud listings do not cover. Tell us what you need and we will
        look for suppliers. Availability and price are not guaranteed.
      </p>
      <LeadForm kind="cluster" submitLabel="Request capacity"
        consent="BeCloudReady uses these details to answer your request and may share your requirement with capacity suppliers." />
      <p className="mt-6 text-sm">
        Have GPUs to offer? <Link href="/list-your-gpus" className="underline">List your capacity</Link>.
      </p>
    </Shell>
  );
}
