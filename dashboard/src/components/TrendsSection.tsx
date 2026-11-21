"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import TrendsView from "@/components/TrendsView";
import { DATA_BASE_URL } from "@/lib/constants";
import type { TrendData } from "@/lib/trends";

// Loads the (~0.5 MB) trends file only when the section nears the viewport, so the table above stays fast.
export default function TrendsSection() {
  const ref = useRef<HTMLElement>(null);
  const [data, setData] = useState<TrendData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const load = () => {
      if (started.current) return;
      started.current = true;
      fetch(`${DATA_BASE_URL}/trends/daily.json`)
        .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json() as Promise<TrendData>; })
        .then(setData)
        .catch((e) => setError(String(e.message ?? e)));
    };
    if (!("IntersectionObserver" in window)) { load(); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { load(); io.disconnect(); } }, { rootMargin: "600px" });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <section ref={ref} id="trends" className="border-t border-slate-200 dark:border-zinc-800 bg-white dark:bg-zinc-950 text-slate-700 dark:text-zinc-300">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="text-2xl font-bold text-slate-900 dark:text-zinc-50">Price trends</h2>
            <p className="mt-1 max-w-3xl text-sm text-slate-600 dark:text-zinc-400">
              Pick a view: market index, biggest movers, hyperscaler premium, provider spread, spot discounts, or a cost calculator.
            </p>
          </div>
          <Link href="/trends" className="text-sm text-azure-600 dark:text-azure hover:underline">Open full page</Link>
        </div>
        {error ? (
          <p className="rounded-lg border border-slate-200 dark:border-zinc-800 p-6 text-sm text-red-400">Could not load trend data ({error}).</p>
        ) : data ? (
          <TrendsView data={data} />
        ) : (
          <div className="h-96 animate-pulse rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40" />
        )}
      </div>
    </section>
  );
}
