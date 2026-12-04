import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Crumbs, Shell } from "@/components/SeoPage";
import { loadHardware, type HardwareOffer } from "@/lib/hardware";
import { LINKS } from "@/lib/site";

export const dynamic = "force-dynamic";

// Indexable only when the data may be published, matching the sitemap.
export async function generateMetadata(): Promise<Metadata> {
  const publishable = (await loadHardware())?.publishable === true;
  return {
    title: { absolute: "GPU Server Prices: H100, H200, B200, B300 (Buy)" },
    description:
      "Vendor guide prices to buy GPU servers and AI servers: HGX H100, H200, B200 and B300 systems, racks and GPU cards.",
    alternates: { canonical: "/gpu-servers" },
    robots: { index: publishable, follow: publishable },
  };
}

const SECTIONS = [
  { category: "gpu_server", title: "GPU servers" },
  { category: "gpu_rack", title: "Rack-scale systems" },
  { category: "gpu_card", title: "GPU cards" },
  { category: "network", title: "Networking" },
  { category: "storage", title: "Storage" },
  { category: "other", title: "Other" },
];

const money = (n: number, currency: string) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency, maximumFractionDigits: 0 }).format(n);

function price(o: HardwareOffer) {
  if (o.price_low === null || o.price_high === null || !o.currency) return "On request";
  const low = money(o.price_low, o.currency);
  return o.price_low === o.price_high ? low : `${low} to ${money(o.price_high, o.currency)}`;
}

const leadTime = (o: HardwareOffer) =>
  o.lead_time_min_weeks === null ? "On request" : `${o.lead_time_min_weeks} to ${o.lead_time_max_weeks ?? "?"} weeks`;

/** Leads come to us, not the vendor; utm_content records which system the visitor asked about. */
const quoteUrl = (product: string) =>
  `${LINKS.calendly}?utm_source=gpuprice&utm_medium=gpu_servers&utm_campaign=quote&utm_content=${encodeURIComponent(product)}`;

const KIND = { list: "List price", guide: "Guide price", firm_quote: "Firm quote", on_request: "" };

export default async function GpuServersPage() {
  const data = await loadHardware();
  if (!data) notFound();
  const { vendor, offers } = data;
  const terms = [...new Set(offers.map((o) => o.eligibility).filter(Boolean))];

  return (
    <Shell wide>
      <Crumbs items={[{ name: "Home", href: "/" }, { name: "GPU Servers" }]} />
      {!data.publishable && (
        <div className="mb-6 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <strong>Local preview, not publishable:</strong> {data.blockers.join(", ")}.
        </div>
      )}
      <h1 className="text-3xl font-bold text-slate-900 dark:text-zinc-50">GPU Server and AI Server Prices</h1>
      <p className="mb-8 mt-3 text-slate-600 dark:text-zinc-400">
        Vendor guide prices to buy GPU servers, racks and cards. Configurations differ in networking, storage and
        warranty. Request a quote for the full specification and a firm price.
      </p>
      {SECTIONS.map((s) => {
        const rows = offers.filter((o) => o.category === s.category);
        if (!rows.length) return null;
        return (
          <section key={s.category} className="mb-8">
            <h2 className="mb-3 text-xl font-semibold text-slate-900 dark:text-zinc-100">{s.title}</h2>
            <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500 dark:bg-zinc-900">
                  <tr>
                    {["System", "GPU", "CPU", "RAM", "Condition", "Lead time"].map((h) => (
                      <th key={h} className="px-3 py-2">{h}</th>
                    ))}
                    <th className="px-3 py-2 text-right">Price</th>
                    <th className="px-3 py-2"><span className="sr-only">Quote</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
                  {rows.map((o) => (
                    <tr key={o.product}>
                      <td className="px-3 py-2 font-medium text-slate-900 dark:text-zinc-100">{o.product}</td>
                      <td className="whitespace-nowrap px-3 py-2">
                        {o.gpu ? `${o.gpus_per_unit && o.gpus_per_unit > 1 ? `${o.gpus_per_unit}x ` : ""}${o.gpu}` : "On request"}
                      </td>
                      <td className="px-3 py-2">{o.cpu ?? "On request"}</td>
                      <td className="px-3 py-2">{o.ram ?? "On request"}</td>
                      <td className="px-3 py-2 capitalize">{o.condition}</td>
                      <td className="whitespace-nowrap px-3 py-2">{leadTime(o)}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-right">
                        <div className="font-semibold text-slate-900 dark:text-zinc-100">{price(o)}</div>
                        <div className="text-xs text-slate-500">
                          {o.price_low === null ? `per ${o.price_unit}` : `${KIND[o.price_type]}, per ${o.price_unit}`}
                        </div>
                      </td>
                      <td className="px-3 py-2 text-right">
                        <a href={quoteUrl(o.product)} target="_blank" rel="noopener noreferrer"
                          className="whitespace-nowrap rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90">
                          Request quote
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
      <div className="space-y-1 text-xs text-slate-500">
        <p>
          Supplied by {vendor.vendor_name ?? "a hardware vendor"}. Valid {vendor.valid_from} to {vendor.valid_until}.
        </p>
        {terms.map((t) => <p key={t}>Eligibility: {t}</p>)}
        <p>Guide prices only, subject to quote. Taxes and shipping may be extra.</p>
      </div>
    </Shell>
  );
}
