"use client";

import { useEffect, useMemo, useState } from "react";
import NewsletterForm from "@/components/NewsletterForm";
import { ENGINES } from "@/lib/tco/specs";
import { MODELS, modelById, type Quant } from "@/lib/tco/models";
import { BYTES, fitLayouts, sizeInference, sizeTraining, weightsGB, type Method, type Result, type SlimOffer } from "@/lib/tco/engine";
import { providerName } from "@/lib/names";
import { LINKS } from "@/lib/site";

type Mode = "train" | "infer";
interface State {
  mode: Mode; model: string;
  method: Method; tokensM: number; epochs: number; seqLen: number; setupHours: number;
  quant: Quant | "default"; kvFp8: boolean; engine: keyof typeof ENGINES;
  users: number; reqPerHour: number; avgIn: number; avgOut: number; targetTps: number; hoursPerDay: number; peak: number; conc: number;
  inStockOnly: boolean;
}
const DEFAULTS: State = {
  mode: "infer", model: "llama-3.1-8b", method: "qlora", tokensM: 20, epochs: 2, seqLen: 2048, setupHours: 1,
  quant: "default", kvFp8: false, engine: "vllm", users: 50, reqPerHour: 10, avgIn: 500, avgOut: 300, targetTps: 20, hoursPerDay: 24, peak: 3, conc: 0, inStockOnly: false,
};

const money = (n: number) => (n >= 1000 ? `$${Math.round(n).toLocaleString("en-US")}` : n >= 10 ? `$${n.toFixed(0)}` : `$${n.toFixed(2)}`);
const field = "h-9 w-full rounded-lg border border-slate-300 bg-white px-3 text-sm text-slate-900 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100";
const card = "rounded-2xl border border-slate-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900/40";

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium text-slate-600 dark:text-zinc-400">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] leading-snug text-slate-400">{hint}</span>}
    </label>
  );
}
function Num({ value, onChange, min = 0, step = 1 }: { value: number; onChange: (n: number) => void; min?: number; step?: number }) {
  return <input type="number" inputMode="decimal" className={field} value={Number.isFinite(value) ? value : ""} min={min} step={step}
    onChange={(e) => onChange(e.target.value === "" ? NaN : Math.max(min, Number(e.target.value)))} />;
}
function Seg<T extends string>({ value, options, onChange }: { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-zinc-800 dark:bg-zinc-900">
      {options.map(([v, l]) => (
        <button key={v} type="button" onClick={() => onChange(v)} aria-pressed={value === v}
          className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${value === v ? "bg-brand text-white shadow-sm" : "text-slate-600 hover:text-slate-900 dark:text-zinc-400 dark:hover:text-zinc-100"}`}>{l}</button>
      ))}
    </div>
  );
}

function Stock({ a }: { a: SlimOffer["availability"] }) {
  if (a === "in_stock") return <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:text-emerald-400">In stock</span>;
  if (a === "out_of_stock") return <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-zinc-800">Out of stock</span>;
  return <span title="This provider does not publish stock levels" className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] text-slate-400 dark:bg-zinc-800">Stock not reported</span>;
}

export default function TcoCalculator({ offers }: { offers: SlimOffer[] }) {
  const [s, setS] = useState<State>(DEFAULTS);
  const [copied, setCopied] = useState(false);
  const set = <K extends keyof State>(k: K, v: State[K]) => setS((p) => ({ ...p, [k]: v }));

  // restore a shared scenario from the URL
  useEffect(() => {
    try {
      const q = new URLSearchParams(window.location.search); if (![...q.keys()].length) return;
      const next: Record<string, unknown> = { ...DEFAULTS };
      for (const [k, d] of Object.entries(DEFAULTS)) { const v = q.get(k); if (v == null) continue; next[k] = typeof d === "number" ? Number(v) : typeof d === "boolean" ? v === "1" : v; }
      setS(next as unknown as State);
    } catch { /* ignore malformed links */ }
  }, []);

  const model = modelById(s.model);
  const quant: Quant = s.quant === "default" ? model.defaultQuant : s.quant;
  const pool = useMemo(() => (s.inStockOnly ? offers.filter((o) => o.availability === "in_stock") : offers), [offers, s.inStockOnly]);

  const out = useMemo(() => {
    const n = (v: number, d: number) => (Number.isFinite(v) && v > 0 ? v : d);
    if (s.mode === "train") {
      const r = sizeTraining(model, { method: s.method, tokens: n(s.tokensM, 1) * 1e6, epochs: n(s.epochs, 1), seqLen: n(s.seqLen, 512), setupHours: Number.isFinite(s.setupHours) ? s.setupHours : 1 }, pool);
      return { results: r.results, minGB: r.minGB, concurrent: 0 };
    }
    const r = sizeInference(model, { quant, kvFp8: s.kvFp8, engine: s.engine, users: n(s.users, 1), reqPerUserHour: n(s.reqPerHour, 1), avgIn: n(s.avgIn, 1), avgOut: n(s.avgOut, 1), targetTps: n(s.targetTps, 1), hoursPerDay: Math.min(24, n(s.hoursPerDay, 24)), peakFactor: n(s.peak, 1), concurrentOverride: s.conc > 0 ? s.conc : null }, pool);
    return r;
  }, [s, model, quant, pool]);

  const top = out.results.slice(0, 12);
  const best = top.find((r) => r.offer.availability !== "out_of_stock") ?? top[0];
  const train = s.mode === "train";
  const campaign = `${s.mode}_${s.model}`;
  const callUrl = `${LINKS.calendly}?utm_source=gpuprice&utm_medium=calculator&utm_campaign=tco&utm_content=${encodeURIComponent(campaign)}`;

  function share() {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(s)) if (v !== (DEFAULTS as unknown as Record<string, unknown>)[k]) q.set(k, typeof v === "boolean" ? (v ? "1" : "0") : String(v));
    const url = `${window.location.origin}${window.location.pathname}${q.toString() ? "?" + q : ""}`;
    window.history.replaceState(null, "", url);
    navigator.clipboard?.writeText(url).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1800); }).catch(() => {});
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Seg value={s.mode} onChange={(v) => set("mode", v)} options={[["infer", "Run inference"], ["train", "Train or fine-tune"]]} />
        <button type="button" onClick={share} className="rounded-lg border border-slate-200 px-3 py-1.5 text-sm text-slate-600 transition-colors hover:border-azure hover:text-azure-700 dark:border-zinc-700 dark:text-zinc-300">
          {copied ? "Link copied" : "Copy link to this scenario"}
        </button>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
        {/* ------------------------------------------------ inputs */}
        <div className={`${card} space-y-4 self-start`}>
          <Field label="Model" hint={model.blurb}>
            <select className={field} value={s.model} onChange={(e) => set("model", e.target.value)}>
              {MODELS.map((m) => <option key={m.id} value={m.id}>{m.name}{m.experts ? ` (MoE, ${m.activeB}B active)` : ""}</option>)}
            </select>
          </Field>
          {train ? (
            <>
              <Field label="Method" hint={s.method === "full" ? "Updates every weight. Needs about 16 bytes per parameter." : s.method === "lora" ? "Trains small adapters on frozen 16-bit weights." : "LoRA on 4-bit weights. Cheapest way to tune a large model."}>
                <Seg value={s.method} onChange={(v) => set("method", v)} options={[["qlora", "QLoRA"], ["lora", "LoRA"], ["full", "Full"]]} />
              </Field>
              <div className="grid grid-cols-2 items-end gap-3">
                <Field label="Dataset (million tokens)" hint="10,000 examples of 1,000 tokens is 10M"><Num value={s.tokensM} onChange={(v) => set("tokensM", v)} min={0.1} step={1} /></Field>
                <Field label="Epochs"><Num value={s.epochs} onChange={(v) => set("epochs", v)} min={1} /></Field>
                <Field label="Sequence length"><Num value={s.seqLen} onChange={(v) => set("seqLen", v)} min={128} step={256} /></Field>
                <Field label="Setup hours" hint="Download, env, eval. Billed."><Num value={s.setupHours} onChange={(v) => set("setupHours", v)} step={0.5} /></Field>
              </div>
            </>
          ) : (
            <>
              <div className="grid grid-cols-2 items-end gap-3">
                <Field label="Serving engine">
                  <select className={field} value={s.engine} onChange={(e) => set("engine", e.target.value as keyof typeof ENGINES)}>
                    {Object.entries(ENGINES).map(([k, e]) => <option key={k} value={k}>{e.label}</option>)}
                  </select>
                </Field>
                <Field label="Weights precision">
                  <select className={field} value={s.quant} onChange={(e) => set("quant", e.target.value as State["quant"])}>
                    <option value="default">Default ({model.defaultQuant})</option>
                    <option value="fp16">16-bit</option><option value="fp8">8-bit</option><option value="int4">4-bit</option>
                  </select>
                </Field>
              </div>
              <p className="-mt-2 text-[11px] text-slate-400">{ENGINES[s.engine].note}</p>
              <div className="grid grid-cols-2 items-end gap-3">
                <Field label="Active users"><Num value={s.users} onChange={(v) => set("users", v)} min={1} /></Field>
                <Field label="Requests per user per hour"><Num value={s.reqPerHour} onChange={(v) => set("reqPerHour", v)} min={0.1} step={1} /></Field>
                <Field label="Avg prompt tokens"><Num value={s.avgIn} onChange={(v) => set("avgIn", v)} min={1} step={100} /></Field>
                <Field label="Avg reply tokens"><Num value={s.avgOut} onChange={(v) => set("avgOut", v)} min={1} step={50} /></Field>
                <Field label="Target tokens/s per user" hint="About 15 to 25 reads smoothly"><Num value={s.targetTps} onChange={(v) => set("targetTps", v)} min={1} step={5} /></Field>
                <Field label="Hours per day running"><Num value={s.hoursPerDay} onChange={(v) => set("hoursPerDay", v)} min={1} /></Field>
              </div>
              <details className="text-sm">
                <summary className="cursor-pointer text-xs font-medium text-azure-700 dark:text-azure">Advanced</summary>
                <div className="mt-3 grid grid-cols-2 gap-3">
                  <Field label="Peak factor" hint="Peak vs average load"><Num value={s.peak} onChange={(v) => set("peak", v)} min={1} step={0.5} /></Field>
                  <Field label="Set concurrency" hint="0 = derive from users"><Num value={s.conc} onChange={(v) => set("conc", v)} /></Field>
                </div>
                <label className="mt-3 flex items-center gap-2 text-xs text-slate-600 dark:text-zinc-400"><input type="checkbox" checked={s.kvFp8} onChange={(e) => set("kvFp8", e.target.checked)} /> FP8 KV cache (halves cache memory)</label>
              </details>
            </>
          )}
          <label className="flex items-center gap-2 border-t border-slate-100 pt-3 text-sm text-slate-600 dark:border-zinc-800 dark:text-zinc-400">
            <input type="checkbox" checked={s.inStockOnly} onChange={(e) => set("inStockOnly", e.target.checked)} />
            Only offers reported in stock
          </label>
        </div>

        {/* ------------------------------------------------ results */}
        <div className="min-w-0 space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className={card}><p className="text-xs text-slate-500">{train ? "Memory needed" : "Weights in memory"}</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900 dark:text-white">{train ? Math.ceil(out.minGB) : Math.round(weightsGB(model, quant))} GB</p>
              <p className="mt-1 text-[11px] text-slate-400">{train ? "Weights, gradients, optimizer, activations" : `${model.totalB}B params × ${BYTES[quant]} B each, plus cache per request`}</p></div>
            <div className={card}><p className="text-xs text-slate-500">{train ? "Cheapest estimate" : "Cheapest per month"}</p>
              <p className="mt-1 text-2xl font-semibold text-brand">{best ? (train ? `${money(best.totalLow)} to ${money(best.totalHigh)}` : money(best.total)) : "No fit"}</p>
              <p className="mt-1 text-[11px] text-slate-400">{best ? `${providerName(best.offer.provider)}, ${best.offer.gpuCount}×${best.offer.gpu}` : "Try lower precision or a smaller model"}</p></div>
            <div className={card}><p className="text-xs text-slate-500">{train ? "Training time" : "Concurrent requests"}</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900 dark:text-white">{train ? (best ? `${(best.detail.hoursExp as number).toFixed(1)} h` : "n/a") : out.concurrent}</p>
              <p className="mt-1 text-[11px] text-slate-400">{train ? "On the cheapest option, expected efficiency" : s.conc > 0 ? "Set by you" : "From users, requests and speed target"}</p></div>
          </div>

          <p className="text-sm text-slate-600 dark:text-zinc-400">
            <span className="font-medium text-slate-900 dark:text-zinc-200">GPU layouts that fit:</span> {fitLayouts(out.minGB).join(", ")}.
            {!train && " Speed target may need more."}
          </p>

          <div className="overflow-hidden rounded-2xl border border-slate-200 dark:border-zinc-800">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-[11px] uppercase tracking-wide text-slate-500 dark:bg-zinc-900">
                <tr><th className="px-4 py-3">Provider</th><th className="px-4 py-3">Configuration</th><th className="hidden px-4 py-3 sm:table-cell">Stock</th><th className="px-4 py-3 text-right">{train ? "Total (low to high)" : "Per month"}</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-zinc-800">
                {top.length === 0 && <tr><td colSpan={4} className="px-4 py-10 text-center text-slate-500">No single instance fits this. Lower the precision, shorten the sequence, pick a smaller model, or relax the speed target.</td></tr>}
                {top.map((r, i) => <Row key={r.offer.provider} r={r} first={r === best} train={train} />)}
              </tbody>
            </table>
          </div>
          <p className="text-xs leading-relaxed text-slate-500">
            Single node only, list on-demand prices, cheapest viable instance per provider. Stock is reported by about a third of providers; "not reported" does not mean unavailable.
          </p>

          <Lead campaign={campaign} callUrl={callUrl} />
          <Assumptions train={train} s={s} />
        </div>
      </div>
    </div>
  );
}

function Row({ r, first, train }: { r: Result; first: boolean; train: boolean }) {
  const d = r.detail;
  return (
    <>
      <tr className={first ? "bg-brand/5" : ""}>
        <td className="px-4 py-3 font-medium text-slate-900 dark:text-zinc-100">{providerName(r.offer.provider)}{first && <span className="ml-2 rounded-full bg-brand/10 px-2 py-0.5 text-[11px] font-medium text-brand-600 dark:text-brand-300">cheapest</span>}</td>
        <td className="px-4 py-3 text-slate-600 dark:text-zinc-400">{r.offer.gpuCount}×{r.offer.gpu} <span className="text-slate-400">({r.offer.vram} GB each)</span>
          {!train && <div className="text-[11px] text-slate-400">{d.replicas as number} instance{(d.replicas as number) > 1 ? "s" : ""}, about {d.perUserTps as number} tok/s per user, up to {d.maxBatch as number} at once</div>}
          {train && <div className="text-[11px] text-slate-400">{(d.hoursLow as number).toFixed(1)} to {(d.hoursHigh as number).toFixed(1)} h</div>}</td>
        <td className="hidden px-4 py-3 sm:table-cell"><Stock a={r.offer.availability} /></td>
        <td className="px-4 py-3 text-right font-semibold tabular-nums text-slate-900 dark:text-zinc-100">{train ? `${money(r.totalLow)} to ${money(r.totalHigh)}` : money(r.total)}
          {!train && (d.perMTok as number) > 0 && <div className="text-[11px] font-normal text-slate-400">{money(d.perMTok as number)} / 1M reply tokens</div>}</td>
      </tr>
      <tr><td colSpan={4} className="px-4 pb-3 pt-0">
        <details className="text-xs text-slate-500">
          <summary className="cursor-pointer text-azure-700 dark:text-azure">Cost breakdown</summary>
          <ul className="mt-2 space-y-1">
            {r.lines.map((l) => <li key={l.label} className="flex justify-between gap-4"><span><span className="font-medium text-slate-700 dark:text-zinc-300">{l.label}</span> {l.note}</span><span className="tabular-nums">{money(l.usd)}</span></li>)}
            {r.warnings.map((w) => <li key={w} className="text-amber-700 dark:text-amber-400">{w}</li>)}
            {r.offer.url && <li><a href={r.offer.url} target="_blank" rel="noopener noreferrer" className="text-azure-700 hover:underline dark:text-azure">View this offer at {providerName(r.offer.provider)}</a></li>}
          </ul>
        </details>
      </td></tr>
    </>
  );
}

function Lead({ campaign, callUrl }: { campaign: string; callUrl: string }) {
  return (
    <div className="rounded-2xl border border-azure/30 bg-azure/5 p-5">
      <h2 className="text-base font-semibold text-slate-900 dark:text-white">Want a second pair of eyes on this?</h2>
      <p className="mt-1 text-sm text-slate-600 dark:text-zinc-400">
        These are planning estimates. If real money is on the line, an engineer can check the sizing against your workload, and tell you where the estimate is likely wrong.
      </p>
      <div className="mt-4 flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <a href={callUrl} data-campaign={campaign} target="_blank" rel="noopener noreferrer"
          className="inline-block shrink-0 rounded-lg bg-brand px-4 py-2 text-sm font-medium text-white shadow-sm transition-all hover:bg-brand-600">Book a 30-minute review</a>
        <div className="md:max-w-sm"><p className="mb-2 text-xs text-slate-500">Or get the weekly GPU price report. It does not email this estimate, use the link button above to save it.</p><NewsletterForm /></div>
      </div>
    </div>
  );
}

function Assumptions({ train, s }: { train: boolean; s: State }) {
  return (
    <details className={card}>
      <summary className="cursor-pointer text-sm font-semibold text-slate-900 dark:text-white">How this is calculated, and how far to trust it</summary>
      <div className="mt-3 space-y-2 text-sm leading-relaxed text-slate-600 dark:text-zinc-400">
        {train ? (
          <>
            <p><b>Memory</b> (high confidence on the formula): full fine-tune is 16 bytes per parameter (weights, gradients, Adam state), LoRA is 2 bytes per parameter plus small adapters, QLoRA is about 0.55. Activations assume gradient checkpointing and micro-batch 1.</p>
            <p><b>Time</b> (low to moderate confidence): FLOPs are 8 (full) or 6 (LoRA/QLoRA) × active parameters × tokens. Hardware utilization is assumed at 20 to 40% (full), 15 to 35% (LoRA), 10 to 30% (QLoRA). The range shown is those bounds. Real runs vary a lot with your framework and data loader.</p>
          </>
        ) : (
          <>
            <p><b>Memory</b> (high confidence on the formula): weights plus KV cache per request. KV bytes per token is 2 × layers × KV heads × head size × bytes (DeepSeek uses a compressed cache). Cache is sized for prompt plus reply length. GPU memory use is capped at 90%.</p>
            <p><b>Speed</b> (low confidence): token generation is limited by memory bandwidth. We assume {Math.round(ENGINES[s.engine].bwEff * 100)}% of peak bandwidth for {ENGINES[s.engine].label}, 85% scaling across multiple GPUs, and a further 40% penalty for MoE routing. These are planning assumptions, not benchmarks. Relative ranking of GPUs is more reliable than the absolute tokens per second.</p>
            <p><b>Concurrency</b>: users × requests per hour × time per request, times the peak factor. Replicas are added until that many requests fit at your speed target.</p>
          </>
        )}
        <p><b>Disk and egress</b>: included disk is used when the provider lists it, otherwise block storage is priced at $0.08 per GB-month. Egress uses list prices for AWS, Azure, GCP and Oracle; other providers are treated as free, which is unverified. Streaming replies are assumed to be about 250 bytes per token. For serving text, egress is usually a rounding error. It matters for downloading large checkpoints.</p>
        <p><b>Not included</b>: taxes, support plans, reserved or committed discounts, spot prices, multi-node clusters, and your own engineering time.</p>
      </div>
    </details>
  );
}
