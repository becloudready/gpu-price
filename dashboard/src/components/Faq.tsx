import { type Offer, providerName, statsFor, usd } from "@/lib/pricing";
import { POPULAR_NEOCLOUDS } from "@/components/PopularClouds";

export interface QA { q: string; a: string }

/** Answers are computed from the live dataset so they are specific, current and quotable. */
export function buildFaq(offers: Offer[]): QA[] {
  const out: QA[] = [];
  for (const fam of ["H100", "H200", "B200", "A100"]) {
    const s = statsFor(offers.filter((o) => o.family === fam));
    if (!s || s.providers < 3) continue;
    out.push({
      q: `How much does an ${fam} GPU cost per hour in the cloud?`,
      a: `Across ${s.providers} cloud providers, on-demand ${fam} prices range from ${usd(s.min)} to ${usd(s.max)} per GPU-hour, with a median of ${usd(s.median)}. ` +
         `The lowest listed price is ${usd(s.min)} on ${providerName(s.cheapest.provider)}. Prices are normalized per GPU and exclude storage, egress and taxes.`,
    });
  }
  const h = statsFor(offers.filter((o) => o.family === "H100"));
  if (h) {
    out.push({
      q: "Which cloud has the cheapest H100?",
      a: `Today the lowest on-demand H100 price in our dataset is ${usd(h.min)} per GPU-hour on ${providerName(h.cheapest.provider)}. ` +
         `Cheapest is not always best: check availability, interconnect (SXM or PCIe), networking and support before choosing.`,
    });
  }
  out.push({
    q: "What are the most popular neo clouds for GPUs?",
    a: `Teams commonly shortlist ${POPULAR_NEOCLOUDS.map(providerName).join(", ")}. Each has a page with its current GPU prices.`,
  });
  out.push({
    q: "How often is the pricing data updated?",
    a: "Prices are collected once a day from provider APIs and public pricing pages, and validated before they are published. Price history charts show how each GPU's market price has moved.",
  });
  out.push({
    q: "What is the difference between on-demand, spot and reserved GPU pricing?",
    a: "On-demand is pay-as-you-go with no commitment. Spot or preemptible capacity is cheaper but can be reclaimed at short notice. Reserved or committed-use pricing trades a 1 to 3 year commitment for a discount. This site compares on-demand and, where providers publish it, spot and community prices.",
  });
  return out;
}

export default function Faq({ items }: { items: QA[] }) {
  if (!items.length) return null;
  return (
    <section aria-labelledby="faq" className="mt-12">
      <h2 id="faq" className="mb-4 text-xl font-semibold text-slate-900 dark:text-zinc-100">GPU cloud pricing FAQ</h2>
      <div className="space-y-3">
        {items.map((x) => (
          <details key={x.q} className="group rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-4">
            <summary className="cursor-pointer font-medium text-slate-900 dark:text-zinc-100">{x.q}</summary>
            <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-zinc-400">{x.a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}
