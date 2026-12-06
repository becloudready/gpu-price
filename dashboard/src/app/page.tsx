import Dashboard from "@/components/Dashboard";
import TrendsSection from "@/components/TrendsSection";
import PopularClouds from "@/components/PopularClouds";
import Faq, { buildFaq } from "@/components/Faq";
import LeadForm from "@/components/LeadForm";
import { LINKS } from "@/lib/site";
import type { Metadata } from "next";
import Link from "next/link";
import { CompareLinks, GpuIndex, ProviderLinks } from "@/components/Hub";
import { loadDataset, loadInitialTable, type Offer } from "@/lib/pricing";

const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "https://gpuprice.becloudready.com";
const dataUrl = `${siteUrl}/data/latest/all.json`;

const jsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${siteUrl}/#website`,
      name: "GPU Cloud Pricing",
      url: siteUrl,
      description:
        "Compare GPU rental prices across neo cloud providers. Updated daily.",
      potentialAction: {
        "@type": "SearchAction",
        target: { "@type": "EntryPoint", urlTemplate: `${siteUrl}/?q={search_term_string}` },
        "query-input": "required name=search_term_string",
      },
    },
    {
      "@type": "WebApplication",
      "@id": `${siteUrl}/#app`,
      name: "GPU Cloud Pricing Comparison Tool",
      url: siteUrl,
      description:
        "A daily-updated comparison tool for GPU cloud rental pricing across AWS, Azure, GCP, Oracle, RunPod, Lambda Labs, Nebius, Crusoe and other neo cloud providers.",
      applicationCategory: "DeveloperApplication",
      operatingSystem: "Web",
      isAccessibleForFree: true,
      offers: {
        "@type": "Offer",
        price: "0",
        priceCurrency: "USD",
      },
      featureList: [
        "GPU pricing from 30+ cloud providers",
        "Compare H100, A100, L40S, H200, B200 pricing",
        "60-day historical price charts per GPU SKU",
        "Filter by cloud provider, GPU type, and GPU count",
        "Side-by-side GPU spec and price comparison (up to 4 GPUs)",
        "Pricing data updated daily",
        "Downloadable JSON and CSV datasets",
      ],
      audience: {
        "@type": "Audience",
        audienceType: "Developers, AI engineers, ML researchers, data scientists",
      },
    },
    {
      "@type": "Dataset",
      "@id": `${siteUrl}/#dataset`,
      name: "GPU Cloud Pricing Dataset",
      description:
        "Nightly-updated GPU rental pricing data across neo cloud providers including AWS, Azure, GCP, Oracle, RunPod, Lambda Labs, Nebius, and Crusoe. Includes GPU model, VRAM, vCPU, RAM, storage, and price per hour.",
      url: dataUrl,
      distribution: [
        {
          "@type": "DataDownload",
          encodingFormat: "application/json",
          contentUrl: dataUrl,
        },
      ],
      keywords: [
        "GPU pricing", "H100", "A100", "L40S", "cloud computing",
        "AWS", "Azure", "RunPod", "Lambda Labs", "Nebius", "Crusoe",
        "AI training", "machine learning", "LLM", "inference",
      ],
      temporalCoverage: "2024/..",
      spatialCoverage: "Global",
      isAccessibleForFree: true,
      creator: {
        "@type": "Organization",
        name: "GPU Cloud Pricing",
        url: siteUrl,
      },
    },
  ],
};

export const dynamic = "force-dynamic";

const TITLE = "GPU Cloud Price Comparison: H100, H200, B200";
const DESCRIPTION =
  "Compare on-demand GPU rental prices per hour across neoclouds and hyperscalers, updated daily. Estimate workload cost or list your GPU capacity.";

export const metadata: Metadata = {
  title: { absolute: TITLE },
  description: DESCRIPTION,
  alternates: { canonical: "/" },
};

export default async function Home() {
  let offers: Offer[] = [];
  try {
    offers = (await loadDataset()).offers;
  } catch {
    // dashboard still works client-side; the crawlable section is just omitted
  }
  const initial = await loadInitialTable().catch(() => null);
  const faq = buildFaq(offers);
  const ld = {
    ...jsonLd,
    "@graph": [
      ...jsonLd["@graph"],
      {
        "@type": "Organization",
        "@id": `${siteUrl}/#publisher`,
        name: "BeCloudReady",
        url: LINKS.bcr,
        logo: `${siteUrl}/icon-512.png`,
        sameAs: [LINKS.linkedin],
      },
      ...(faq.length
        ? [{
            "@type": "FAQPage",
            "@id": `${siteUrl}/#faq`,
            mainEntity: faq.map((x) => ({ "@type": "Question", name: x.q, acceptedAnswer: { "@type": "Answer", text: x.a } })),
          }]
        : []),
    ],
  };
  return (
    <>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(ld) }}
      />
      <Dashboard
        initial={initial}
        beforeTable={
          <>
            {offers.length > 0 && <PopularClouds offers={offers} />}
            <section aria-labelledby="list-gpus"
              className="mb-6 rounded-xl border border-zinc-200 bg-white p-4 sm:p-5 dark:border-zinc-800 dark:bg-zinc-900/40">
              <h2 id="list-gpus" className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">List your GPUs</h2>
              <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
                Have bare metal GPUs or servers to rent or sell? We review every supplier before anything is published.
              </p>
              <LeadForm compact kind="supplier" submitLabel="List my GPUs"
                consent="BeCloudReady uses these details to review your offer and contact you." />
            </section>
          </>
        }
      >
        <TrendsSection />
      </Dashboard>
      {offers.length > 0 && (
        <section className="mx-auto max-w-7xl px-4 py-10 text-slate-700 dark:text-zinc-300 sm:px-6 lg:px-8">
          <h2 className="text-xl font-semibold text-slate-900 dark:text-zinc-100">Cloud GPU prices by model</h2>
          <p className="mb-4 mt-2 text-sm text-slate-600 dark:text-zinc-400">
            Lowest and median on-demand price per GPU-hour across {new Set(offers.map((o) => o.provider)).size} providers.
          </p>
          <GpuIndex offers={offers} />
          <h2 className="mb-3 mt-10 text-xl font-semibold text-slate-900 dark:text-zinc-100">Pricing by provider</h2>
          <ProviderLinks offers={offers} />
          <h2 className="mb-3 mt-10 text-xl font-semibold text-slate-900 dark:text-zinc-100">Compare GPUs</h2>
          <CompareLinks offers={offers} />
          <h2 className="mb-3 mt-10 text-xl font-semibold text-slate-900 dark:text-zinc-100">Tools</h2>
          <ul className="grid gap-2 text-sm sm:grid-cols-3">
            <li><Link href="/matrix" className="text-azure-600 dark:text-azure hover:underline">GPU comparison matrix: H100, H200, B200, A100 by provider</Link></li>
            <li><Link href="/trends" className="text-azure-600 dark:text-azure hover:underline">GPU price trends, movers and cost calculator</Link></li>
            <li><Link href="/gpu" className="text-azure-600 dark:text-azure hover:underline">All GPUs</Link></li>
          </ul>
          <Faq items={faq} />
        </section>
      )}
    </>
  );
}
