"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import LeadForm, { selectSystemEvent } from "@/components/LeadForm";
import { ANY_SYSTEM } from "@/lib/leads";

/** Table button: jumps to the form and preselects the system. */
export function QuoteButton({ product }: { product: string }) {
  return (
    <a href="#quote" onClick={() => window.dispatchEvent(new CustomEvent(selectSystemEvent, { detail: product }))}
      className="whitespace-nowrap rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90">
      Request quote
    </a>
  );
}

export default function QuoteForm({ products }: { products: string[] }) {
  const [system, setSystem] = useState(ANY_SYSTEM);
  const [round, setRound] = useState(0); // a new pick after sending shows a fresh form

  useEffect(() => {
    const pick = (e: Event) => {
      setSystem((e as CustomEvent<string>).detail);
      setRound((n) => n + 1);
    };
    window.addEventListener(selectSystemEvent, pick);
    return () => window.removeEventListener(selectSystemEvent, pick);
  }, []);

  return (
    <section id="quote" className="mb-8 scroll-mt-24 rounded-lg border border-slate-200 p-4 sm:p-6 dark:border-zinc-800">
      <h2 className="text-xl font-semibold text-slate-900 dark:text-zinc-100">Request a quote</h2>
      <LeadForm key={round} kind="quote" submitLabel="Send request"
        system={{ options: [ANY_SYSTEM, ...products], value: system, onChange: setSystem }}
        consent="BeCloudReady uses these details to answer your request and may share your requirement with a hardware supplier to price it." />
      <p className="mt-3 text-sm">
        Renting instead? <Link href="/gpu-clusters" className="underline">Request cluster capacity</Link>. Have GPUs to offer?{" "}
        <Link href="/list-your-gpus" className="underline">List your capacity</Link>.
      </p>
    </section>
  );
}
