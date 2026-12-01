"use client";

import { useMemo, useState } from "react";
import {
  CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { providerName, usd } from "@/lib/names";
import {
  altDiscounts, breakEvenUtilization, groupOf, marketIndex, median, movers, premiumSeries, spreadSeries,
  windowDays, type Group, type Opts, type TrendData, type TrendTier,
} from "@/lib/trends";

const PRESETS = [
  { id: "index", label: "Market index", hint: "Where is the price of each GPU, and which way is it going?" },
  { id: "movers", label: "Biggest movers", hint: "Who raised or cut prices in the window?" },
  { id: "premium", label: "Hyperscaler premium", hint: "How much more AWS, Azure, GCP and Oracle charge than specialist clouds." },
  { id: "spread", label: "Provider spread", hint: "Cheapest, median and most expensive provider for one GPU." },
  { id: "discounts", label: "Spot and community discounts", hint: "What interruptible capacity saves versus the same provider's on-demand price." },
  { id: "calc", label: "Cost calculator", hint: "Monthly spend, effective cost at your utilization, commitment break-even." },
] as const;
type PresetId = (typeof PRESETS)[number]["id"];

const COLORS = ["#e8482f", "#3eadf3", "#1460a0", "#f59e0b", "#14b8a6", "#8b5cf6", "#ec4899", "#65a30d"];
const HEADLINE = ["H100", "H200", "B200", "A100 80GB"];

function Chip({ active, onClick, children, disabled, title }: {
  active?: boolean; onClick?: () => void; children: React.ReactNode; disabled?: boolean; title?: string;
}) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} title={title}
      className={`rounded-full border px-3 py-1 text-xs transition-colors ${
        disabled ? "cursor-not-allowed border-slate-200 dark:border-zinc-800 text-slate-400 dark:text-zinc-600"
        : active ? "border-brand bg-brand/10 text-brand-600 dark:text-brand-300"
        : "border-slate-300 dark:border-zinc-700 text-slate-600 dark:text-zinc-400 hover:border-slate-400 dark:hover:border-zinc-500 hover:text-slate-900 dark:hover:text-zinc-200"}`}>
      {children}
    </button>
  );
}
function Group_({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-500">{label}</div>
      <div className="flex flex-wrap gap-1.5">{children}</div>
    </div>
  );
}
const pct = (n: number) => `${n > 0 ? "+" : ""}${n.toFixed(1)}%`;
const shortDate = (d: string) => d.slice(5);

function ChartBox({ children }: { children: React.ReactElement }) {
  return <div className="h-80 w-full rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-3"><ResponsiveContainer>{children}</ResponsiveContainer></div>;
}
const tip = { contentStyle: { background: "var(--chart-tip-bg)", border: "1px solid var(--chart-tip-border)", fontSize: 12, borderRadius: 8 }, labelStyle: { color: "var(--chart-tip-label)" } };

export default function TrendsView({ data }: { data: TrendData }) {
  const [preset, setPreset] = useState<PresetId>("index");
  const [gpus, setGpus] = useState<string[]>(["H100", "H200", "B200", "A100 80GB"]);
  const [spreadGpu, setSpreadGpu] = useState("H100");
  const [win, setWin] = useState<7 | 14 | 30 | "all">("all");
  const [group, setGroup] = useState<Group>("all");
  const [tier, setTier] = useState<TrendTier>("on_demand");
  const [metric, setMetric] = useState<"median" | "cheapest">("median");
  const [rebase, setRebase] = useState(false);
  const [lfl, setLfl] = useState(true);

  const allGpus = useMemo(() => {
    const c = new Map<string, number>();
    data.rows.forEach((r) => r.t === "on_demand" && c.set(r.g, (c.get(r.g) ?? 0) + 1));
    return [...c.keys()].sort((a, b) => {
      const ia = HEADLINE.indexOf(a), ib = HEADLINE.indexOf(b);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || c.get(b)! - c.get(a)!;
    });
  }, [data]);

  const days = useMemo(() => windowDays(data.days, win), [data.days, win]);
  const o: Opts = { gpus, tier, group, days, likeForLike: lfl };
  const lastDay = data.days[data.days.length - 1];
  const toggleGpu = (g: string) => setGpus((s) => (s.includes(g) ? s.filter((x) => x !== g) : [...s, g]));
  const breaks = useMemo(() => [...new Set(data.notes.map((n) => n.dt))].filter((d) => days.includes(d)), [data.notes, days]);
  const hint = PRESETS.find((p) => p.id === preset)!.hint;

  const showTimeControls = ["index", "movers", "premium", "spread"].includes(preset);
  const showGpuMulti = preset === "index" || preset === "movers";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        {PRESETS.map((p) => (
          <button key={p.id} type="button" onClick={() => setPreset(p.id)}
            className={`rounded-lg border px-3 py-1.5 text-sm transition-colors ${
              preset === p.id ? "border-brand bg-brand/10 text-brand-600 dark:text-brand-300" : "border-slate-300 dark:border-zinc-700 text-slate-600 dark:text-zinc-400 hover:border-slate-400 dark:hover:border-zinc-500 hover:text-slate-900 dark:hover:text-zinc-200"}`}>
            {p.label}
          </button>
        ))}
      </div>
      <p className="text-sm text-slate-500">{hint}</p>

      {preset !== "calc" && preset !== "discounts" && (
        <div className="grid gap-4 rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-4 md:grid-cols-3">
          {showGpuMulti && (
            <Group_ label="GPU">
              {allGpus.slice(0, 14).map((g) => <Chip key={g} active={gpus.includes(g)} onClick={() => toggleGpu(g)}>{g}</Chip>)}
            </Group_>
          )}
          {(preset === "spread" || preset === "premium") && (
            <Group_ label="GPU">
              {allGpus.slice(0, 10).map((g) => <Chip key={g} active={spreadGpu === g} onClick={() => setSpreadGpu(g)}>{g}</Chip>)}
            </Group_>
          )}
          {showTimeControls && (
            <Group_ label="Window">
              {([7, 14, 30, "all"] as const).map((w) => <Chip key={w} active={win === w} onClick={() => setWin(w)}>{w === "all" ? "All" : `${w}d`}</Chip>)}
            </Group_>
          )}
          {preset !== "premium" && (
            <Group_ label="Providers">
              {(["all", "hyperscaler", "neocloud"] as const).map((g) => (
                <Chip key={g} active={group === g} onClick={() => setGroup(g)} title={g === "hyperscaler" ? "AWS, Azure, Google Cloud, Oracle" : undefined}>
                  {g === "all" ? "All" : g === "hyperscaler" ? "Hyperscalers" : "Specialist clouds"}
                </Chip>
              ))}
            </Group_>
          )}
          <Group_ label="Price tier">
            <Chip active={tier === "on_demand"} onClick={() => setTier("on_demand")}>On-demand</Chip>
            <Chip active={tier === "spot"} onClick={() => setTier("spot")} title="Spot history only exists since the new pipeline started">Spot</Chip>
            <Chip active={tier === "community"} onClick={() => setTier("community")}>Community</Chip>
          </Group_>
          {preset === "index" && (
            <>
              <Group_ label="Line shows">
                <Chip active={metric === "median"} onClick={() => setMetric("median")}>Median provider</Chip>
                <Chip active={metric === "cheapest"} onClick={() => setMetric("cheapest")}>Cheapest provider</Chip>
              </Group_>
              <Group_ label="Scale">
                <Chip active={!rebase} onClick={() => setRebase(false)}>$ per GPU-hr</Chip>
                <Chip active={rebase} onClick={() => setRebase(true)}>Indexed to 100</Chip>
              </Group_>
            </>
          )}
          {(preset === "index" || preset === "spread") && (
            <Group_ label="Basket">
              <Chip active={lfl} onClick={() => setLfl(true)} title="Only providers priced on both the first and last day of the window">Like-for-like</Chip>
              <Chip active={!lfl} onClick={() => setLfl(false)} title="Every provider seen on each day, so new providers shift the line">All providers each day</Chip>
            </Group_>
          )}
        </div>
      )}

      {preset === "index" && <IndexPreset data={data} o={o} metric={metric} rebase={rebase} breaks={breaks} />}
      {preset === "movers" && <MoversPreset data={data} o={o} allGpus={allGpus} />}
      {preset === "premium" && <PremiumPreset data={data} o={{ ...o, gpus: [spreadGpu] }} gpu={spreadGpu} breaks={breaks} />}
      {preset === "spread" && <SpreadPreset data={data} o={{ ...o, gpus: [spreadGpu] }} gpu={spreadGpu} breaks={breaks} />}
      {preset === "discounts" && <DiscountPreset data={data} lastDay={lastDay} />}
      {preset === "calc" && <Calculator data={data} lastDay={lastDay} allGpus={allGpus} />}

      {data.notes.length > 0 && preset !== "calc" && (
        <div className="space-y-1 text-xs text-slate-500">
          <p className="font-medium text-slate-600 dark:text-zinc-400">Data notes</p>
          {data.notes.map((n) => <p key={n.provider + n.dt}>{providerName(n.provider)} from {n.dt}: {n.note}</p>)}
          <p>The dashed line marks the switch from the old catalog feed to direct provider sources. Prices are list prices at ~midnight UTC.</p>
        </div>
      )}
    </div>
  );
}

function IndexPreset({ data, o, metric, rebase, breaks }: { data: TrendData; o: Opts; metric: "median" | "cheapest"; rebase: boolean; breaks: string[] }) {
  const { pts, providers } = useMemo(() => marketIndex(data.rows, o, metric, rebase), [data.rows, o.gpus.join(), o.tier, o.group, o.days.join(), o.likeForLike, metric, rebase]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!o.gpus.length) return <Empty text="Select at least one GPU." />;
  const latest = pts[pts.length - 1], first = pts.find((p) => o.gpus.some((g) => p[g] !== null)) ?? pts[0];
  return (
    <>
      <ChartBox>
        <LineChart data={pts}>
          <CartesianGrid stroke="var(--chart-grid)" />
          <XAxis dataKey="dt" tickFormatter={shortDate} stroke="var(--chart-axis)" fontSize={11} />
          <YAxis stroke="var(--chart-axis)" fontSize={11} domain={["auto", "auto"]} tickFormatter={(v) => (rebase ? `${v.toFixed(0)}` : `$${v.toFixed(1)}`)} />
          <Tooltip {...tip} formatter={(v) => (typeof v === "number" ? (rebase ? v.toFixed(1) : usd(v)) : "n/a")} />
          <Legend />
          {breaks.map((b) => <ReferenceLine key={b} x={b} stroke="var(--chart-axis)" strokeDasharray="4 4" />)}
          {o.gpus.map((g, i) => <Line key={g} dataKey={g} stroke={COLORS[i % COLORS.length]} dot={false} strokeWidth={2} connectNulls />)}
        </LineChart>
      </ChartBox>
      <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 dark:bg-zinc-900 text-xs uppercase tracking-wide text-slate-500">
            <tr><th className="px-3 py-2">GPU</th><th className="px-3 py-2 text-right">First day</th><th className="px-3 py-2 text-right">Latest</th><th className="px-3 py-2 text-right">Change</th><th className="px-3 py-2 text-right">Providers in basket</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
            {o.gpus.map((g, i) => {
              const a = first[g] as number | null, b = latest[g] as number | null;
              return (
                <tr key={g}>
                  <td className="px-3 py-2"><span className="mr-2 inline-block h-2 w-2 rounded-full" style={{ background: COLORS[i % COLORS.length] }} />{g}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{a === null ? "n/a" : rebase ? a.toFixed(0) : usd(a)}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{b === null ? "n/a" : rebase ? b.toFixed(1) : usd(b)}</td>
                  <td className={`px-3 py-2 text-right tabular-nums ${a && b ? (b > a ? "text-brand" : b < a ? "text-emerald-600 dark:text-emerald-400" : "") : ""}`}>{a && b ? pct((b / a - 1) * 100) : "n/a"}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{providers[g]}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}

function MoversPreset({ data, o, allGpus }: { data: TrendData; o: Opts; allGpus: string[] }) {
  const list = useMemo(() => movers(data.rows, o, o.gpus.length ? o.gpus : allGpus).filter((m) => Math.abs(m.pct) >= 0.5), [data.rows, o.gpus.join(), o.tier, o.group, o.days.join()]); // eslint-disable-line react-hooks/exhaustive-deps
  const noteFor = (p: string) => data.notes.find((n) => n.provider === p && o.days.includes(n.dt));
  if (!list.length) return <Empty text="No price changes of 0.5% or more in this window for the selected GPUs." />;
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 dark:bg-zinc-900 text-xs uppercase tracking-wide text-slate-500">
          <tr><th className="px-3 py-2">Provider</th><th className="px-3 py-2">GPU</th><th className="px-3 py-2 text-right">From</th><th className="px-3 py-2 text-right">To</th><th className="px-3 py-2 text-right">Change</th><th className="px-3 py-2 text-right">Moves</th><th className="px-3 py-2">Flag</th></tr>
        </thead>
        <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
          {list.slice(0, 60).map((m) => {
            const n = noteFor(m.provider);
            return (
              <tr key={m.provider + m.gpu}>
                <td className="px-3 py-2">{providerName(m.provider)}<span className="ml-2 text-[11px] text-slate-400 dark:text-zinc-600">{groupOf(m.provider) === "hyperscaler" ? "hyperscaler" : ""}</span></td>
                <td className="px-3 py-2">{m.gpu}</td>
                <td className="px-3 py-2 text-right tabular-nums">{usd(m.first)}<div className="text-[11px] text-slate-400 dark:text-zinc-600">{m.firstDt.slice(5)}</div></td>
                <td className="px-3 py-2 text-right tabular-nums">{usd(m.last)}<div className="text-[11px] text-slate-400 dark:text-zinc-600">{m.lastDt.slice(5)}</div></td>
                <td className={`px-3 py-2 text-right font-medium tabular-nums ${m.pct > 0 ? "text-brand" : "text-emerald-600 dark:text-emerald-400"}`}>{pct(m.pct)}</td>
                <td className="px-3 py-2 text-right tabular-nums text-slate-600 dark:text-zinc-400">{m.changes}</td>
                <td className="px-3 py-2 text-xs text-amber-400/90" title={n?.note}>{n ? "source break" : m.changes > 8 ? "volatile or dynamic" : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-slate-200 dark:border-zinc-800 px-3 py-2 text-xs text-slate-500">Red is a price increase. &quot;Moves&quot; counts day-to-day changes above 0.5%. Many moves with small steps usually means dynamic pricing.</p>
    </div>
  );
}

function PremiumPreset({ data, o, gpu, breaks }: { data: TrendData; o: Opts; gpu: string; breaks: string[] }) {
  const s = useMemo(() => premiumSeries(data.rows, gpu, o), [data.rows, gpu, o.tier, o.days.join()]); // eslint-disable-line react-hooks/exhaustive-deps
  const last = [...s].reverse().find((x) => x.ratio !== null);
  return (
    <>
      <p className="text-sm text-slate-700 dark:text-zinc-300">
        {last ? <>On {last.dt}, the median hyperscaler ({last.nh} providers) charges <b>{usd(last.hyper!)}</b> per {gpu} GPU-hour versus <b>{usd(last.neo!)}</b> at the median specialist cloud ({last.nn} providers): a premium of <b>{pct((last.ratio! - 1) * 100)}</b>.</> : "Not enough data for both groups."}
      </p>
      <ChartBox>
        <LineChart data={s}>
          <CartesianGrid stroke="var(--chart-grid)" />
          <XAxis dataKey="dt" tickFormatter={shortDate} stroke="var(--chart-axis)" fontSize={11} />
          <YAxis stroke="var(--chart-axis)" fontSize={11} domain={["auto", "auto"]} tickFormatter={(v) => `$${v.toFixed(1)}`} />
          <Tooltip {...tip} formatter={(v) => (typeof v === "number" ? usd(v) : "n/a")} />
          <Legend />
          {breaks.map((b) => <ReferenceLine key={b} x={b} stroke="var(--chart-axis)" strokeDasharray="4 4" />)}
          <Line dataKey="hyper" name="Hyperscaler median" stroke="#e8482f" dot={false} strokeWidth={2} connectNulls />
          <Line dataKey="neo" name="Specialist cloud median" stroke="#3eadf3" dot={false} strokeWidth={2} connectNulls />
        </LineChart>
      </ChartBox>
      <p className="text-xs text-slate-500">Hyperscalers: AWS, Azure, Google Cloud, Oracle. The two groups have different providers on different days, so read the level and the gap, not small wiggles.</p>
    </>
  );
}

function SpreadPreset({ data, o, gpu, breaks }: { data: TrendData; o: Opts; gpu: string; breaks: string[] }) {
  const s = useMemo(() => spreadSeries(data.rows, gpu, o), [data.rows, gpu, o.tier, o.group, o.days.join(), o.likeForLike]); // eslint-disable-line react-hooks/exhaustive-deps
  const last = s[s.length - 1];
  return (
    <>
      {last?.min != null && <p className="text-sm text-slate-700 dark:text-zinc-300">{gpu} on {last.dt}: cheapest <b>{usd(last.min)}</b>, median <b>{usd(last.med!)}</b>, most expensive <b>{usd(last.max!)}</b> across {last.n} providers. The most expensive provider charges <b>{(last.max! / last.min).toFixed(1)}x</b> the cheapest.</p>}
      <ChartBox>
        <LineChart data={s}>
          <CartesianGrid stroke="var(--chart-grid)" />
          <XAxis dataKey="dt" tickFormatter={shortDate} stroke="var(--chart-axis)" fontSize={11} />
          <YAxis stroke="var(--chart-axis)" fontSize={11} domain={["auto", "auto"]} tickFormatter={(v) => `$${v.toFixed(1)}`} />
          <Tooltip {...tip} formatter={(v) => (typeof v === "number" ? usd(v) : "n/a")} />
          <Legend />
          {breaks.map((b) => <ReferenceLine key={b} x={b} stroke="var(--chart-axis)" strokeDasharray="4 4" />)}
          <Line dataKey="min" name="Cheapest" stroke="#3eadf3" dot={false} strokeWidth={2} connectNulls />
          <Line dataKey="med" name="Median" stroke="#1460a0" dot={false} strokeWidth={2} connectNulls />
          <Line dataKey="max" name="Most expensive" stroke="#e8482f" dot={false} strokeWidth={2} connectNulls />
        </LineChart>
      </ChartBox>
    </>
  );
}

function DiscountPreset({ data, lastDay }: { data: TrendData; lastDay: string }) {
  const list = useMemo(() => altDiscounts(data.rows, lastDay), [data.rows, lastDay]);
  const med = (t: string) => { const v = list.filter((d) => d.tier === t).map((d) => d.pct); return v.length ? median(v) : null; };
  return (
    <>
      <p className="text-sm text-slate-700 dark:text-zinc-300">
        Snapshot for {lastDay}. Median spot discount <b>{med("spot") === null ? "n/a" : `${med("spot")!.toFixed(0)}%`}</b>, median community discount <b>{med("community") === null ? "n/a" : `${med("community")!.toFixed(0)}%`}</b>, each versus the same provider&apos;s on-demand price for the same GPU.
      </p>
      <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 dark:bg-zinc-900 text-xs uppercase tracking-wide text-slate-500">
            <tr><th className="px-3 py-2">GPU</th><th className="px-3 py-2">Provider</th><th className="px-3 py-2">Tier</th><th className="px-3 py-2 text-right">On-demand</th><th className="px-3 py-2 text-right">Alt price</th><th className="px-3 py-2 text-right">Saving</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
            {list.map((d) => (
              <tr key={d.gpu + d.provider + d.tier}>
                <td className="px-3 py-2">{d.gpu}</td><td className="px-3 py-2">{providerName(d.provider)}</td><td className="px-3 py-2 text-slate-600 dark:text-zinc-400">{d.tier}</td>
                <td className="px-3 py-2 text-right tabular-nums">{usd(d.onDemand)}</td><td className="px-3 py-2 text-right tabular-nums">{usd(d.alt)}</td>
                <td className="px-3 py-2 text-right font-medium tabular-nums text-emerald-600 dark:text-emerald-400">{d.pct.toFixed(0)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500">Spot and community history only exists since the new pipeline started, so this is a snapshot, not a trend. Spot capacity can be reclaimed, so a discount is not a like-for-like saving.</p>
    </>
  );
}

function Calculator({ data, lastDay, allGpus }: { data: TrendData; lastDay: string; allGpus: string[] }) {
  const [gpu, setGpu] = useState("H100");
  const [count, setCount] = useState(8);
  const [hours, setHours] = useState(730);
  const [util, setUtil] = useState(60);
  const [disc, setDisc] = useState(30);
  const offers = useMemo(() => data.rows.filter((r) => r.dt === lastDay && r.g === gpu && r.t === "on_demand").sort((a, b) => a.min - b.min), [data.rows, lastDay, gpu]);
  const cheapest = offers[0], med = offers.length ? median(offers.map((o) => o.min)) : null;
  const be = breakEvenUtilization(disc);
  const num = (v: string, lo: number, hi: number) => Math.min(hi, Math.max(lo, Number(v) || lo));
  const field = "w-24 rounded border border-slate-300 dark:border-zinc-700 bg-slate-50 dark:bg-zinc-900 px-2 py-1 text-sm text-slate-900 dark:text-zinc-100";
  return (
    <div className="space-y-5">
      <div className="grid gap-4 rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <label className="text-xs text-slate-500">GPU<select value={gpu} onChange={(e) => setGpu(e.target.value)} className={`${field} mt-1 block w-full`}>{allGpus.map((g) => <option key={g}>{g}</option>)}</select></label>
        <label className="text-xs text-slate-500">GPUs<input type="number" value={count} min={1} onChange={(e) => setCount(num(e.target.value, 1, 100000))} className={`${field} mt-1 block`} /></label>
        <label className="text-xs text-slate-500">Hours per month (730 = always on)<input type="number" value={hours} min={1} max={744} onChange={(e) => setHours(num(e.target.value, 1, 744))} className={`${field} mt-1 block`} /></label>
        <label className="text-xs text-slate-500">Utilization %<input type="number" value={util} min={1} max={100} onChange={(e) => setUtil(num(e.target.value, 1, 100))} className={`${field} mt-1 block`} /></label>
        <label className="text-xs text-slate-500">Commitment discount %<input type="number" value={disc} min={0} max={90} onChange={(e) => setDisc(num(e.target.value, 0, 90))} className={`${field} mt-1 block`} /></label>
      </div>
      {cheapest && med !== null ? (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            {[
              ["Monthly spend at cheapest", usd(cheapest.min * count * hours), `${providerName(cheapest.p)} at ${usd(cheapest.min)}/GPU-hr`],
              ["Monthly spend at median", usd(med * count * hours), `${usd(med)}/GPU-hr across ${offers.length} providers`],
              ["Effective cost per useful GPU-hr", usd(cheapest.min / (util / 100)), `${usd(cheapest.min)} / ${util}% utilization`],
            ].map(([t, v, s]) => (
              <div key={t} className="rounded-lg border border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900/40 p-4">
                <div className="text-xs text-slate-500">{t}</div><div className="mt-1 text-2xl font-semibold text-slate-900 dark:text-zinc-50">{v}</div><div className="mt-1 text-xs text-slate-500">{s}</div>
              </div>
            ))}
          </div>
          <p className="text-sm text-slate-700 dark:text-zinc-300">
            A {disc}% commitment discount only beats on-demand if the GPUs are busy more than <b>{(be * 100).toFixed(0)}%</b> of the committed hours.
            At {util}% utilization, a commitment is {util / 100 > be ? <b className="text-emerald-600 dark:text-emerald-400">cheaper</b> : <b className="text-brand">more expensive</b>} than on-demand
            (commitment cost per useful GPU-hr {usd((cheapest.min * (1 - disc / 100)) / (util / 100))} vs on-demand if you could switch off idle GPUs {usd(cheapest.min)}).
            Discount is your input: this site does not collect reserved prices yet.
          </p>
          <div className="overflow-x-auto rounded-lg border border-slate-200 dark:border-zinc-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-zinc-900 text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="px-3 py-2">Provider</th><th className="px-3 py-2 text-right">$/GPU-hr</th><th className="px-3 py-2 text-right">vs cheapest</th><th className="px-3 py-2 text-right">Monthly</th><th className="px-3 py-2 text-right">Effective $/useful GPU-hr</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-zinc-800">
                {offers.map((x) => (
                  <tr key={x.p}>
                    <td className="px-3 py-2">{providerName(x.p)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{usd(x.min)}</td>
                    <td className="px-3 py-2 text-right tabular-nums text-slate-600 dark:text-zinc-400">{x.min === cheapest.min ? "lowest" : pct((x.min / cheapest.min - 1) * 100)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{usd(x.min * count * hours)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{usd(x.min / (util / 100))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-slate-500">List on-demand prices for {lastDay}, each provider&apos;s cheapest offer for {gpu}. Excludes storage, egress, networking and support. Availability is not guaranteed at these prices.</p>
        </>
      ) : <Empty text={`No on-demand offers for ${gpu} on ${lastDay}.`} />}
    </div>
  );
}

function Empty({ text }: { text: string }) {
  return <p className="rounded-lg border border-slate-200 dark:border-zinc-800 p-6 text-sm text-slate-600 dark:text-zinc-400">{text}</p>;
}
