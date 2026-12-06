import type { Metadata } from "next";
import Link from "next/link";
import LeadForm from "@/components/LeadForm";
import { Crumbs, JsonLd, Shell } from "@/components/SeoPage";
import { bcr } from "@/lib/site";

// Per request, so the header can show "GPU Servers" when a listing is live.
export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "List Your GPU Cloud: Sell Idle GPU Capacity" },
  description:
    "Neoclouds and hardware suppliers: list your GPU cloud, sell idle GPU capacity, or find renters for bare metal AI servers.",
  alternates: { canonical: "/list-your-gpus" },
};

const FAQ = [
  { q: "Who can list GPU capacity?",
    a: "GPU clouds, neoclouds and hardware suppliers with GPUs or servers to rent or sell, including bare metal sold in bulk." },
  { q: "Is my listing published automatically?",
    a: "No. We review every supplier first, and nothing is published without your permission." },
  { q: "I only sell bare metal and have no VM or container platform. Can I still list?",
    a: "Yes. Send us what you have. You do not need a self-service platform to contact us." },
  { q: "How often are the tracked cloud prices updated?",
    a: "Daily, from provider APIs and public pricing pages." },
];

const H2 = "mb-2 mt-10 text-xl font-semibold text-slate-900 dark:text-zinc-100";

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
      <JsonLd data={{
        "@context": "https://schema.org",
        "@type": "FAQPage",
        mainEntity: FAQ.map((x) => ({ "@type": "Question", name: x.q, acceptedAnswer: { "@type": "Answer", text: x.a } })),
      }} />

      <h2 className={H2}>For small and emerging neoclouds</h2>
      <p className="text-sm">
        Have idle GPU capacity? Tell us which GPUs you have, how many and where. beCloudReady also runs hands-on GPU labs and
        developer workshops, and organizes the TorontoAI community (10K+ members), so engineers can try your platform.{" "}
        <a href={bcr("/labs")} target="_blank" rel="noopener" className="underline">See DevRel and workshops</a>.
      </p>

      <h2 className={H2}>For hardware and server suppliers</h2>
      <p className="text-sm">
        Own bare metal AI servers with H100, H200 or B200 GPUs? Compare current on-demand rental list prices for{" "}
        <Link href="/gpu/h100" className="underline">H100</Link>, <Link href="/gpu/h200" className="underline">H200</Link> and{" "}
        <Link href="/gpu/b200" className="underline">B200</Link> before deciding whether to rent out or sell, then send us
        what you have. List prices are not a forecast of what your servers will earn.
      </p>

      <h2 className={H2}>Questions</h2>
      <dl className="space-y-4 text-sm">
        {FAQ.map((x) => (
          <div key={x.q}>
            <dt className="font-medium text-slate-900 dark:text-zinc-100">{x.q}</dt>
            <dd className="mt-1 text-slate-600 dark:text-zinc-400">{x.a}</dd>
          </div>
        ))}
      </dl>

      <p className="mt-8 text-sm">
        Looking for capacity? <Link href="/gpu-clusters" className="underline">Request a cluster</Link>.
      </p>
    </Shell>
  );
}
