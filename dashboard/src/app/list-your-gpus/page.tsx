import type { Metadata } from "next";
import Link from "next/link";
import LeadForm from "@/components/LeadForm";
import { Crumbs, Shell } from "@/components/SeoPage";

// Per request, so the header can show "GPU Servers" when a listing is live.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "List Your GPU Capacity: Bare Metal Clusters and Servers" },
  description: "GPU clouds and hardware suppliers: tell us what you have to rent or sell.",
  alternates: { canonical: "/list-your-gpus" },
};

export default function ListYourGpusPage() {
  return (
    <Shell>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "List your GPUs" }]} />
      <h1 className="text-3xl font-bold text-slate-900 dark:text-zinc-50">List Your GPU Capacity</h1>
      <p className="mt-3 text-slate-600 dark:text-zinc-400">
        Have bare metal GPU nodes or servers to rent or sell? Start with four fields. We review every supplier before
        anything is published.
      </p>
      <LeadForm kind="supplier" submitLabel="Submit"
        consent="BeCloudReady uses these details to review your offer and contact you. Nothing is published without your permission." />
      <p className="mt-6 text-sm">
        Looking for capacity? <Link href="/gpu-clusters" className="underline">Request a cluster</Link>.
      </p>
    </Shell>
  );
}
