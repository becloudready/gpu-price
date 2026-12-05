import Link from "next/link";
import ProviderLogo from "@/components/ProviderLogo";
import { type Offer, providerName, slugify, usd } from "@/lib/pricing";

// Editorial list, not a ranking from this site's data: the neo clouds AI teams most often shortlist.
export const POPULAR_NEOCLOUDS = ["coreweave", "nebius", "lambdalabs", "runpod", "crusoe", "together", "vultr", "verda"];
const HEADLINE = ["H100", "H200", "B200", "B300", "A100"];

/** Up to three GPU families this provider sells: headline models first, then its most-listed others. */
function pick(mine: Offer[]) {
  const counts = new Map<string, number>();
  mine.forEach((o) => counts.set(o.family, (counts.get(o.family) ?? 0) + 1));
  const head = HEADLINE.filter((f) => counts.has(f));
  const rest = [...counts.keys()].filter((f) => !HEADLINE.includes(f)).sort((a, b) => counts.get(b)! - counts.get(a)!);
  return [...head, ...rest].slice(0, 3);
}

export default function PopularClouds({ offers }: { offers: Offer[] }) {
  const cards = POPULAR_NEOCLOUDS.map((id) => {
    const mine = offers.filter((o) => o.provider === id);
    const prices = pick(mine).map((fam) => ({ fam, min: Math.min(...mine.filter((o) => o.family === fam).map((o) => o.price)) }));
    return { id, count: mine.length, models: new Set(mine.map((o) => o.family)).size, prices };
  }).filter((c) => c.count > 0);
  if (cards.length === 0) return null;
  return (
    <section aria-labelledby="popular-clouds" className="mb-8">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="popular-clouds" className="text-lg font-semibold text-zinc-900 dark:text-zinc-50">Popular neo clouds</h2>
        <p className="text-xs text-zinc-500">Lowest on-demand price per GPU-hour. Our selection of widely shortlisted providers, not a ranking.</p>
      </div>
      {/* A swipeable row on phones, so eight cards do not push the rest of the page down. */}
      <ul className="flex snap-x gap-3 overflow-x-auto pb-2 sm:grid sm:grid-cols-2 sm:overflow-visible sm:pb-0 lg:grid-cols-4">
        {cards.map((c) => (
          <li key={c.id} className="w-64 shrink-0 snap-start sm:w-auto">
            <Link href={`/provider/${slugify(c.id)}`}
              className="block h-full rounded-xl border border-zinc-200 bg-white p-4 transition-colors hover:border-azure dark:border-zinc-800 dark:bg-zinc-900/40 dark:hover:border-azure">
              <div className="flex items-center gap-2.5">
                <ProviderLogo name={c.id} size={28} />
                <span className="font-semibold text-zinc-900 dark:text-zinc-100">{providerName(c.id)}</span>
              </div>
              <dl className="mt-3 flex justify-between gap-2 text-center">
                {c.prices.map((p) => (
                  <div key={p.fam}>
                    <dt className="text-[11px] text-zinc-500">{p.fam}</dt>
                    <dd className="text-sm font-medium tabular-nums text-zinc-900 dark:text-zinc-100">{usd(p.min)}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-xs text-zinc-500">{c.count} offers across {c.models} GPU models</p>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
