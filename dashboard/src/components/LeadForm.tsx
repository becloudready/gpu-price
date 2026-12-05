"use client";

import { useState } from "react";
import { FIELDS, type Field, type LeadKind } from "@/lib/leads";
import { bcr, LINKS } from "@/lib/site";

const control =
  "w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-base text-zinc-900 sm:text-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100";
const labelClass = "block text-sm font-medium text-slate-700 dark:text-zinc-300";
const button = "rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-60";

export const selectSystemEvent = "gpuprice:quote";

function Control({ f, value, onChange }: { f: Field; value?: string; onChange?: (v: string) => void }) {
  const common = { name: f.name, required: f.required, className: control };
  if (f.options)
    return (
      <select {...common} {...(onChange ? { value, onChange: (e) => onChange(e.target.value) } : { defaultValue: "" })}>
        {!onChange && <option value="">Choose</option>}
        {f.options.map((o) => <option key={o}>{o}</option>)}
      </select>
    );
  if (f.type === "textarea") return <textarea {...common} rows={3} maxLength={f.max} />;
  if (f.type === "number") return <input {...common} type="number" min={1} max={999999} />;
  return <input {...common} type={f.type ?? "text"} maxLength={f.max} autoComplete={f.autoComplete} />;
}

async function send(payload: Record<string, unknown>) {
  const r = await fetch("/api/leads", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) });
  const j = (await r.json().catch(() => ({}))) as { error?: string; id?: string };
  if (!r.ok) throw new Error(j.error ?? "Something went wrong.");
  return j;
}

/** GA4 events carry no personal data. gtag exists only in production. */
const track = (event: string, kind: LeadKind) =>
  (window as { gtag?: (...a: unknown[]) => void }).gtag?.("event", event, { lead_type: kind });

type Props = {
  kind: "quote" | "cluster" | "supplier";
  submitLabel: string;
  consent: string;
  /** One row on desktop, for embedding the first step in another page. */
  compact?: boolean;
  /** Controlled select for the quote form's system field. */
  system?: { options: string[]; value: string; onChange: (v: string) => void };
};

export default function LeadForm({ kind, submitLabel, consent, system, compact }: Props) {
  const [step, setStep] = useState<"form" | "details" | "done">("form");
  const [first, setFirst] = useState<{ id?: string; email?: string }>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
    setBusy(true);
    setError("");
    try {
      if (step === "details") {
        await send({ ...values, kind: "supplier_details", ...first });
        track("supplier_details", kind);
        setStep("done");
      } else {
        const { id } = await send({ ...values, kind });
        track("generate_lead", kind);
        setFirst({ id, email: values.email });
        setStep(kind === "supplier" && id ? "details" : "done");
      }
    } catch (err) {
      setError((err as Error).message);
    }
    setBusy(false);
  }

  if (step === "done")
    return <p role="status" className="mt-3 text-sm font-medium text-emerald-600">Received. We will reply by email.</p>;

  const fields = FIELDS[step === "details" ? "supplier_details" : kind];
  const row = compact && step === "form";
  return (
    <>
      {step === "details" && (
        <p role="status" className="mt-3 text-sm font-medium text-emerald-600">
          Saved. These optional details help us match you with buyers.
        </p>
      )}
      <form key={step} onSubmit={submit} className={`mt-3 grid gap-3 ${row ? "grid-cols-2 lg:grid-cols-4" : "max-w-2xl sm:grid-cols-2"}`}>
        {fields.map((f) => (
          <label key={f.name}
            className={`${labelClass} ${row ? (f.name === "company" || f.name === "email" ? "col-span-2 lg:col-span-1" : "") : f.wide ? "sm:col-span-2" : ""}`}>
            {f.label}
            {f.name === "product" && system ? (
              <Control f={{ ...f, options: system.options }} value={system.value} onChange={system.onChange} />
            ) : (
              <Control f={f} />
            )}
          </label>
        ))}
        {/* honeypot: hidden from people and assistive tech */}
        <input name="hp" tabIndex={-1} autoComplete="off" aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 opacity-0" />
        <div className={row ? "col-span-full" : "sm:col-span-2"}>
          <div className="flex items-center gap-4">
            <button type="submit" disabled={busy} className={button}>
              {busy ? "Sending..." : step === "details" ? "Add details" : submitLabel}
            </button>
            {step === "details" && (
              <button type="button" onClick={() => setStep("done")} className="text-sm underline">Skip</button>
            )}
          </div>
          {error && <p role="alert" className="mt-2 text-sm text-red-600">{error}</p>}
          <p className="mt-2 text-xs text-slate-500">
            {consent} <a href={bcr("/privacy")} target="_blank" rel="noopener" className="underline">Privacy</a>. Prefer to talk?{" "}
            <a href={`${LINKS.calendly}?utm_source=gpuprice&utm_medium=${kind}_form&utm_campaign=quote`} target="_blank"
              rel="noopener noreferrer" className="underline">Book a call</a>.
          </p>
        </div>
      </form>
    </>
  );
}
