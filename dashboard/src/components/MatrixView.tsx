"use client";

import { useMemo, useState } from "react";
import { providerName, usd } from "@/lib/names";
import {
  TIERS, applyFilters, buildMatrix, type Filters, type Interconnect, type MatrixRow, type Tier,
} from "@/lib/matrix";

const HEADLINE = ["H100", "H200", "B200", "A100"];

function Chip({ active, disabled, onClick, children, title }: {
  active?: boolean; disabled?: boolean; onClick?: () => void; children: React.ReactNode; title?: string;
}) {
  return (
    <button
      type="button" disabled={disabled} onClick={onClick} title={title}
      className={`rounded-full border px-3 py-1 text-xs transition-colors ${
        disabled ? "cursor-not-allowed border-slate-200 dark:border-zinc-800 text-slate-400 dark:text-zinc-600"
        : active ? "border-brand bg-brand/10 text-brand-600 dark:text-brand-300"
        : "border-slate-300 dark:border-zinc-700 text-slate-600 dark:text-zinc-400 hover:border-slate-400 dark:hover:border-zinc-500 hover:text-slate-900 dark:hover:text-zinc-200"}`}
    >
      {children}
    </button>
  );
}

function Group({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="flex flex-wrap gap-1.5">{children}</div>
    </div>
  );
}

export default function MatrixView({ rows }: { rows: MatrixRow[] }) {
  const [f, setF] = useState<Filters>({ families: ["H100"], interconnect: "any", vram: "any", tier: "on_demand" });
  const [showAll, setShowAll] = useState(false);

  const allFamilies = useMemo(() => {
    const counts = new Map<string, number>();
    rows.forEach((r) => counts.set(r.family, (counts.get(r.family) ?? 0) + 1));
    const others = [...counts.keys()].filter((k) => !HEADLINE.includes(k)).sort((a, b) => counts.get(b)! - counts.get(a)!);
    return { headline: HEADLINE.filter((h) => counts.has(h)), others };
  }, [rows]);

  // Options offered for interconnect / VRAM reflect what exists for the other active filters.
  const base = useMemo(() => applyFilters(rows, { ...f, interconnect: "any", vram: "any" }), [rows, f.families, f.tier]); // eslint-disable-line react-hooks/exhaustive-deps
  const icCounts = useMemo(() => {
    const c: Record<Interconnect, number> = { SXM: 0, PCIe: 0, Unspecified: 0 };
    base.forEach((r) => c[r.interconnect]++);
    return c;
  }, [base]);
  const vramOptions = useMemo(
    () => [...new Set(applyFilters(rows, { ...f, vram: "any" }).map((r) => r.vram).filter((v): v is number => v !== null))].sort((a, b) => a - b),
    [rows, f.families, f.tier, f.interconnect], // eslint-disable-line react-hooks/exhaustive-deps
  );

  const filtered = useMemo(() => applyFilters(rows, f), [rows, f]);
  const m = useMemo(() => buildMatrix(filtered), [filtered]);
  const hiddenUnspecified = f.interconnect !== "any" ? icCounts.Unspecified : 0;
  const basis = useMemo(() => {
    const b = { explicit: 0, model: 0, platform: 0, none: 0 };
    filtered.forEach((r) => b[r.interconnectBasis]++);
    return b;
  }, [filtered]);

  const toggleFamily = (fam: string) =>
    setF((s) => ({ ...s, vram: "any", families: s.families.includes(fam) ? s.families.filter((x) => x !== fam) : [...s.families, fam] }));

  return (
    <div className="space-y-5">
      <div className="grid gap-4 rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-4 md:grid-cols-2">
        <Group label="GPU model">
          {allFamilies.headline.map((h) => (
            <Chip key={h} active={f.families.includes(h)} onClick={() => toggleFamily(h)}>{h}</Chip>
          ))}
          {showAll && allFamilies.others.map((h) => (
            <Chip key={h} active={f.families.includes(h)} onClick={() => toggleFamily(h)}>{h}</Chip>
          ))}
          <Chip onClick={() => setShowAll((v) => !v)}>{showAll ? "fewer" : `+${allFamilies.others.length} more`}</Chip>
        </Group>

        <Group label="Pricing tier">
          {TIERS.map((t) => (
            <Chip
              key={t.id} disabled={!t.available} active={f.tier === t.id}
              title={t.available ? undefined : "No source publishes reserved or committed-use prices yet, so there is nothing to show."}
              onClick={() => t.available && setF((s) => ({ ...s, tier: t.id as Tier, vram: "any" }))}
            >
              {t.label}{!t.available && " (no data)"}
            </Chip>
          ))}
        </Group>

        <Group label="Interconnect">
          {(["any", "SXM", "PCIe"] as const).map((v) => (
            <Chip key={v} active={f.interconnect === v} onClick={() => setF((s) => ({ ...s, interconnect: v, vram: "any" }))}>
              {v === "any" ? "Any" : `${v} (${icCounts[v]})`}
            </Chip>
          ))}
        </Group>

        <Group label="VRAM">
          <Chip active={f.vram === "any"} onClick={() => setF((s) => ({ ...s, vram: "any" }))}>Any</Chip>
          {vramOptions.map((v) => (
            <Chip key={v} active={f.vram === v} onClick={() => setF((s) => ({ ...s, vram: v }))}>{v} GB</Chip>
          ))}
        </Group>
      </div>

      {m.columns.length === 0 ? (
        <p className="rounded-lg border border-slate-200 dark:border-zinc-800 p-6 text-sm text-slate-600 dark:text-zinc-400">
          No offers match these filters. Try another tier or interconnect.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
          <table className="w-full border-collapse text-left text-sm">
            <thead className="bg-slate-50 dark:bg-zinc-900 text-xs text-slate-600 dark:text-zinc-400">
              <tr>
                <th className="sticky left-0 z-10 bg-slate-50 dark:bg-zinc-900 px-3 py-2 font-medium uppercase tracking-wide text-slate-500">Provider</th>
                {m.columns.map((c) => (
                  <th key={c.key} className="whitespace-nowrap px-3 py-2 text-right font-medium">
                    <div className="text-slate-800 dark:text-zinc-200">{c.family}{c.vram ? ` ${c.vram}GB` : ""}</div>
                    <div className="text-[11px] font-normal text-slate-500">{c.interconnect}</div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
              {m.providers.map((p) => (
                <tr key={p}>
                  <td className="sticky left-0 z-10 whitespace-nowrap bg-white dark:bg-zinc-950 px-3 py-2 text-slate-800 dark:text-zinc-200">{providerName(p)}</td>
                  {m.columns.map((c) => {
                    const cell = m.cells.get(`${p}|${c.key}`);
                    if (!cell) return <td key={c.key} className="px-3 py-2 text-right text-slate-300 dark:text-zinc-700">·</td>;
                    const best = m.columnMin.get(c.key)!;
                    const isBest = cell.min === best;
                    const over = Math.round((cell.min / best - 1) * 100);
                    const x = cell.cheapest;
                    return (
                      <td
                        key={c.key} className="px-3 py-2 text-right tabular-nums"
                        title={`${x.instance ?? "instance n/a"} · ${x.gpuCount}x GPU${x.region ? ` · ${x.region}` : ""} · ${cell.count} offer${cell.count > 1 ? "s" : ""}`}
                      >
                        <div className={isBest ? "font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-800 dark:text-zinc-200"}>{usd(cell.min)}</div>
                        <div className="text-[11px] text-slate-500">
                          {isBest ? "lowest" : `+${over}%`} · {cell.minGpus === cell.maxGpus ? `${cell.minGpus}x` : `${cell.minGpus}-${cell.maxGpus}x`}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
            <tfoot className="bg-slate-50 dark:bg-zinc-900/60 text-xs text-slate-600 dark:text-zinc-400">
              <tr>
                <td className="sticky left-0 bg-slate-50 dark:bg-zinc-900 px-3 py-2">Median across providers</td>
                {m.columns.map((c) => (
                  <td key={c.key} className="px-3 py-2 text-right tabular-nums">
                    {usd(m.columnMedian.get(c.key)!)}
                    <div className="text-[11px] text-slate-400 dark:text-zinc-600">{[...m.cells.keys()].filter((k) => k.endsWith(`|${c.key}`)).length} providers</div>
                  </td>
                ))}
              </tr>
            </tfoot>
          </table>
        </div>
      )}

      <div className="space-y-1 text-xs text-slate-500">
        <p>
          Interconnect is derived, not published by providers: {basis.explicit} offers state it in the instance name,
          {" "}{basis.model} come from the card model (NVL), {basis.platform} from a fixed hyperscaler platform
          (for example AWS p5 is SXM), and {basis.none} are Unspecified.
          {hiddenUnspecified > 0 && ` ${hiddenUnspecified} Unspecified offers are hidden by the ${f.interconnect} filter.`}
        </p>
        <p>
          Reserved and committed-use prices are not collected by any source yet. Spot and community rows come from
          providers that publish them (RunPod, CoreWeave, Jarvis Labs, Together, Shadeform). Cells are lowest offer, so
          availability is not guaranteed. Hover a cell for the instance and region.
        </p>
      </div>
    </div>
  );
}
