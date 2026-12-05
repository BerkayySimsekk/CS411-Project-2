/**
 * 3.2.5 Scenario Analysis & Decision Support (HR only).
 *
 * Left: scenario builder (templates, recruitment, turnover, restructuring, compensation).
 * Right: results vs baseline (cards, headcount lines, cost bars, risk & skills, warnings,
 * decision summary). Below: saved scenarios with side-by-side comparison and CSV export,
 * and the break-even finder. Simulation only: nothing here changes real data.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  AlertTriangle,
  Copy,
  Download,
  FlaskConical,
  Info,
  Lightbulb,
  Play,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi } from "../api";
import type { BreakEven, SavedScenario, ScenarioComparison, ScenarioMetrics, ScenarioParams, ScenarioResult } from "../types";

const BRAND = "#FF7B1D";
const INK = "#38455D";
const MUTED = "#64728C";
const LINE = "#E8EAEF";
const GOOD = "#4E8A12";
const BAD = "#B91C1C";
const GRAY = "#9AA5B8";
const COMPARE_COLORS = [BRAND, "#2563EB", "#7C3AED", "#0D9488"];
const axisTick = { fontSize: 11, fill: MUTED };
const tooltipStyle = {
  contentStyle: { borderRadius: 12, border: `1px solid ${LINE}`, fontSize: 12 },
  labelStyle: { color: INK, fontWeight: 800 },
};

const money = (v: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: Math.abs(v) >= 100_000 ? "compact" : "standard",
    maximumFractionDigits: Math.abs(v) >= 100_000 ? 2 : 0,
  }).format(v);
const num = (v: number, d = 0) => v.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
const monthLabel = (yyyyMm: string) => {
  const [y, m] = yyyyMm.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleString("en-US", { month: "short", year: "2-digit" });
};

const EMPTY: ScenarioParams = {
  months: 12,
  turnover: [],
  recruitment: [],
  moves: [],
  merges: [],
  cuts: [],
  raises: [],
  bonuses: [],
};

type Dept = { id: number; name: string; headcount: number };

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function ScenarioAnalysisPage() {
  const qc = useQueryClient();
  const [params, setParams] = useState<ScenarioParams>(EMPTY);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [loadedId, setLoadedId] = useState<number | null>(null);
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [selected, setSelected] = useState<number[]>([]);
  const [comparison, setComparison] = useState<ScenarioComparison | null>(null);

  const baseline = useQuery({
    queryKey: ["analytics", "scenarios", "baseline"],
    queryFn: () => analyticsApi.runScenario({ months: 12 }),
  });
  const saved = useQuery({ queryKey: ["analytics", "scenarios", "list"], queryFn: () => analyticsApi.listScenarios() });
  const depts: Dept[] =
    baseline.data?.baseline.departments.map((d) => ({ id: d.department_id, name: d.name, headcount: d.start_headcount })) ?? [];

  const run = useMutation({ mutationFn: (p: ScenarioParams) => analyticsApi.runScenario(p), onSuccess: setResult });
  const save = useMutation({
    mutationFn: (asNew: boolean) =>
      analyticsApi.saveScenario({ name, description: description || null, params }, asNew ? undefined : loadedId ?? undefined),
    onSuccess: (s) => {
      setLoadedId(s.id);
      void qc.invalidateQueries({ queryKey: ["analytics", "scenarios", "list"] });
    },
  });
  const compare = useMutation({ mutationFn: (ids: number[]) => analyticsApi.compareScenarios(ids), onSuccess: setComparison });

  useEffect(() => {
    if (baseline.data && !result) setResult(baseline.data);
  }, [baseline.data, result]);

  const load = (s: SavedScenario) => {
    setParams(s.params);
    setName(s.name);
    setDescription(s.description ?? "");
    setLoadedId(s.id);
    run.mutate(s.params);
  };
  const reset = () => {
    setParams(EMPTY);
    setName("");
    setDescription("");
    setLoadedId(null);
    run.reset();
    setResult(baseline.data ?? null);
  };

  return (
    <div className="space-y-6">
      <div className="hrm-card p-6">
        <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
          Module 3 · 3.2.5 Scenario Analysis &amp; Decision Support
        </span>
        <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Scenario Analysis</h1>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          Try “what if” plans on top of the Workforce Planning forecast and see the impact before deciding.
        </p>
        <div className="mt-3 inline-flex items-center gap-2 rounded-full bg-[#F1F9E8] px-3 py-1 text-[11px] font-extrabold text-[#4E8A12]">
          <ShieldCheck className="h-3.5 w-3.5" />
          Simulation only: running or saving a scenario never changes employees, payroll or departments.
        </div>
      </div>

      {baseline.error && <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">{(baseline.error as Error).message}</div>}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="xl:col-span-2">
          <Builder
            params={params}
            setParams={setParams}
            name={name}
            setName={setName}
            description={description}
            setDescription={setDescription}
            depts={depts}
            loadedId={loadedId}
            running={run.isPending}
            saving={save.isPending}
            error={(run.error ?? save.error) as Error | null}
            onRun={() => run.mutate(params)}
            onSave={(asNew) => save.mutate(asNew)}
            onReset={reset}
          />
        </div>
        <div className="space-y-6 xl:col-span-3">
          {result ? <Results result={result} isBaseline={result === baseline.data} /> : <Placeholder text="Loading the baseline forecast…" />}
        </div>
      </div>

      <SavedList
        items={saved.data ?? []}
        selected={selected}
        setSelected={setSelected}
        onLoad={load}
        comparing={compare.isPending}
        compareError={compare.error as Error | null}
        onCompare={() => compare.mutate(selected)}
      />
      {comparison && <Comparison data={comparison} onClose={() => setComparison(null)} />}
      {depts.length > 0 && <BreakEvenFinder depts={depts} />}
    </div>
  );
}

function Placeholder({ text }: { text: string }) {
  return <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">{text}</div>;
}

// ---------------------------------------------------------------------------
// Builder
// ---------------------------------------------------------------------------

function Builder(props: {
  params: ScenarioParams;
  setParams: (p: ScenarioParams) => void;
  name: string;
  setName: (v: string) => void;
  description: string;
  setDescription: (v: string) => void;
  depts: Dept[];
  loadedId: number | null;
  running: boolean;
  saving: boolean;
  error: Error | null;
  onRun: () => void;
  onSave: (asNew: boolean) => void;
  onReset: () => void;
}) {
  const { params, setParams, depts } = props;
  const set = <K extends keyof ScenarioParams>(key: K, value: ScenarioParams[K]) => setParams({ ...params, [key]: value });
  const firstDept = depts[0]?.id ?? 1;
  const secondDept = depts[1]?.id ?? firstDept;

  const templates: { label: string; name: string; build: () => ScenarioParams }[] = [
    { label: "Hiring freeze (6 mo)", name: "Hiring freeze 6 months", build: () => ({ ...EMPTY, recruitment: [{ department_id: null, hires_per_month: null, freeze_months: 6, extra_hires: 0, extra_hires_months: 3 }] }) },
    { label: "+8% for underpaid", name: "+8% raise for underpaid people", build: () => ({ ...EMPTY, raises: [{ department_id: null, pct: 8, target: "underpaid", above_market: false }] }) },
    {
      label: "Cost cut 10%",
      name: "Cost cut 10% (positions)",
      build: () => ({ ...EMPTY, cuts: depts.filter((d) => d.headcount >= 5).map((d) => ({ department_id: d.id, count: Math.max(1, Math.round(d.headcount * 0.1)), rule: "lowest_rating" as const })) }),
    },
    {
      label: "Growth plan",
      name: "Growth plan (+10% people, +3% raise)",
      build: () => ({
        ...EMPTY,
        recruitment: depts.map((d) => ({ department_id: d.id, hires_per_month: null, freeze_months: 0, extra_hires: Math.max(1, Math.round(d.headcount * 0.1)), extra_hires_months: 6 })),
        raises: [{ department_id: null, pct: 3, target: "all" as const, above_market: false }],
      }),
    },
  ];

  const deptSelect = (value: number | null, onChange: (v: number | null) => void, allowAll: boolean, label: string) => (
    <select aria-label={label} value={value ?? ""} onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))} className="hrm-input text-xs">
      {allowAll && <option value="">All departments</option>}
      {depts.map((d) => (
        <option key={d.id} value={d.id}>
          {d.name}
        </option>
      ))}
    </select>
  );
  // Empty box: NaN for optional fields (hires/month = keep forecast), 0 for required ones,
  // so the API always gets a number and can answer with a readable message.
  const numIn = (
    value: number | null,
    onChange: (v: number) => void,
    label: string,
    opts: { step?: string; placeholder?: string; optional?: boolean } = {}
  ) => (
    <input
      aria-label={label}
      type="number"
      step={opts.step ?? "1"}
      placeholder={opts.placeholder}
      value={value === null || Number.isNaN(value) ? "" : value}
      onChange={(e) => onChange(e.target.value === "" ? (opts.optional ? NaN : 0) : Number(e.target.value))}
      className="hrm-input w-full text-xs"
    />
  );
  const remove = <K extends keyof ScenarioParams>(key: K, i: number) =>
    set(key, (params[key] as unknown[]).filter((_, j) => j !== i) as ScenarioParams[K]);
  const update = <K extends "turnover" | "recruitment" | "moves" | "merges" | "cuts" | "raises" | "bonuses">(
    key: K,
    i: number,
    patch: Partial<ScenarioParams[K][number]>
  ) => set(key, (params[key] as object[]).map((row, j) => (j === i ? { ...row, ...patch } : row)) as ScenarioParams[K]);

  return (
    <div className="hrm-card space-y-5 p-6">
      <div>
        <h2 className="text-[15px] font-extrabold text-[#38455D]">Build a scenario</h2>
        <div className="mt-3 flex flex-wrap gap-1.5">
          {templates.map((t) => (
            <button
              key={t.label}
              type="button"
              onClick={() => {
                setParams({ ...t.build(), months: params.months });
                props.setName(t.name);
              }}
              className="rounded-full bg-[#FFF3E8] px-3 py-1 text-[11px] font-extrabold text-[#FF7B1D] hover:bg-[#FFE6D1]"
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2">
        <label className="col-span-2 block">
          <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Name</span>
          <input value={props.name} onChange={(e) => props.setName(e.target.value)} placeholder="e.g. Freeze + 5% raise" className="hrm-input mt-1 w-full text-xs" />
        </label>
        <label className="block">
          <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Period</span>
          <select value={params.months} onChange={(e) => set("months", Number(e.target.value))} className="hrm-input mt-1 w-full text-xs">
            <option value={6}>6 months</option>
            <option value={12}>12 months</option>
          </select>
        </label>
        <label className="col-span-3 block">
          <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Notes (optional)</span>
          <input value={props.description} onChange={(e) => props.setDescription(e.target.value)} className="hrm-input mt-1 w-full text-xs" />
        </label>
      </div>

      <Section
        title="Recruitment"
        hint="Empty hires/month = keep the forecast rate. With 'All departments', numbers apply to each department."
        onAdd={() => set("recruitment", [...params.recruitment, { department_id: null, hires_per_month: null, freeze_months: 0, extra_hires: 0, extra_hires_months: 3 }])}
      >
        {params.recruitment.map((r, i) => (
          <Row key={i} onRemove={() => remove("recruitment", i)}>
            {deptSelect(r.department_id, (v) => update("recruitment", i, { department_id: v }), true, "Recruitment department")}
            <Labeled label="Hires / month">{numIn(r.hires_per_month, (v) => update("recruitment", i, { hires_per_month: Number.isNaN(v) ? null : v }), "Hires per month", { step: "0.1", placeholder: "forecast", optional: true })}</Labeled>
            <Labeled label="Freeze (months)">{numIn(r.freeze_months, (v) => update("recruitment", i, { freeze_months: Number.isNaN(v) ? 0 : v }), "Freeze months")}</Labeled>
            <Labeled label="Extra hires">{numIn(r.extra_hires, (v) => update("recruitment", i, { extra_hires: Number.isNaN(v) ? 0 : v }), "Extra hires")}</Labeled>
            <Labeled label="Over (months)">{numIn(r.extra_hires_months, (v) => update("recruitment", i, { extra_hires_months: Number.isNaN(v) ? 1 : v }), "Extra hires spread")}</Labeled>
          </Row>
        ))}
      </Section>

      <Section title="Turnover" hint="−20 = turnover drops by 20%." onAdd={() => set("turnover", [...params.turnover, { department_id: null, change_pct: -20 }])}>
        {params.turnover.map((t, i) => (
          <Row key={i} onRemove={() => remove("turnover", i)}>
            {deptSelect(t.department_id, (v) => update("turnover", i, { department_id: v }), true, "Turnover department")}
            <Labeled label="Change %">{numIn(t.change_pct, (v) => update("turnover", i, { change_pct: v }), "Turnover change", { step: "1" })}</Labeled>
          </Row>
        ))}
      </Section>

      <Section
        title="Restructuring"
        hint="Moves take the most recently hired people. Cuts pick people by the rule you choose."
        actions={
          <>
            <AddButton label="Move" onClick={() => set("moves", [...params.moves, { from_department_id: firstDept, to_department_id: secondDept, count: 1 }])} />
            <AddButton label="Merge" onClick={() => set("merges", [...params.merges, { from_department_id: secondDept, into_department_id: firstDept }])} />
            <AddButton label="Cut" onClick={() => set("cuts", [...params.cuts, { department_id: firstDept, count: 1, rule: "lowest_rating" }])} />
          </>
        }
      >
        {params.merges.map((m, i) => (
          <Row key={`m${i}`} onRemove={() => remove("merges", i)} tag="Merge">
            {deptSelect(m.from_department_id, (v) => update("merges", i, { from_department_id: v ?? firstDept }), false, "Merge from")}
            <span className="self-center text-[11px] font-bold text-[#64728C]">into</span>
            {deptSelect(m.into_department_id, (v) => update("merges", i, { into_department_id: v ?? firstDept }), false, "Merge into")}
          </Row>
        ))}
        {params.moves.map((m, i) => (
          <Row key={`v${i}`} onRemove={() => remove("moves", i)} tag="Move">
            {deptSelect(m.from_department_id, (v) => update("moves", i, { from_department_id: v ?? firstDept }), false, "Move from")}
            <span className="self-center text-[11px] font-bold text-[#64728C]">→</span>
            {deptSelect(m.to_department_id, (v) => update("moves", i, { to_department_id: v ?? firstDept }), false, "Move to")}
            <Labeled label="People">{numIn(m.count, (v) => update("moves", i, { count: v }), "People to move")}</Labeled>
          </Row>
        ))}
        {params.cuts.map((c, i) => (
          <Row key={`c${i}`} onRemove={() => remove("cuts", i)} tag="Cut">
            {deptSelect(c.department_id, (v) => update("cuts", i, { department_id: v ?? firstDept }), false, "Cut department")}
            <Labeled label="Positions">{numIn(c.count, (v) => update("cuts", i, { count: v }), "Positions to cut")}</Labeled>
            <select aria-label="Cut rule" value={c.rule} onChange={(e) => update("cuts", i, { rule: e.target.value as typeof c.rule })} className="hrm-input text-xs">
              <option value="lowest_rating">Lowest rating</option>
              <option value="most_recent">Most recent hires</option>
              <option value="highest_cost">Highest cost</option>
            </select>
          </Row>
        ))}
      </Section>

      <Section
        title="Compensation"
        hint="General raises keep pace with the market (risk unchanged) unless marked above market."
        actions={
          <>
            <AddButton label="Raise" onClick={() => set("raises", [...params.raises, { department_id: null, pct: 5, target: "all", above_market: false }])} />
            <AddButton label="Bonus" onClick={() => set("bonuses", [...params.bonuses, { department_id: null, pct_of_annual_salary: 5 }])} />
          </>
        }
      >
        {params.raises.map((r, i) => (
          <Row key={`r${i}`} onRemove={() => remove("raises", i)} tag="Raise">
            {deptSelect(r.department_id, (v) => update("raises", i, { department_id: v }), true, "Raise department")}
            <Labeled label="%">{numIn(r.pct, (v) => update("raises", i, { pct: v }), "Raise percent", { step: "0.5" })}</Labeled>
            <select aria-label="Raise target" value={r.target} onChange={(e) => update("raises", i, { target: e.target.value as "all" | "underpaid" })} className="hrm-input text-xs">
              <option value="all">Everyone</option>
              <option value="underpaid">Underpaid only</option>
            </select>
            {r.target === "all" && (
              <label className="flex items-center gap-1.5 self-center text-[11px] font-bold text-[#64728C]">
                <input type="checkbox" checked={r.above_market} onChange={(e) => update("raises", i, { above_market: e.target.checked })} />
                Above market
              </label>
            )}
          </Row>
        ))}
        {params.bonuses.map((b, i) => (
          <Row key={`b${i}`} onRemove={() => remove("bonuses", i)} tag="Bonus">
            {deptSelect(b.department_id, (v) => update("bonuses", i, { department_id: v }), true, "Bonus department")}
            <Labeled label="% of salary">{numIn(b.pct_of_annual_salary, (v) => update("bonuses", i, { pct_of_annual_salary: v }), "Bonus percent", { step: "0.5" })}</Labeled>
          </Row>
        ))}
      </Section>

      {props.error && <p className="rounded-xl bg-[#FEE2E2] px-3 py-2 text-xs font-bold text-[#B91C1C]">{props.error.message}</p>}

      <div className="flex flex-wrap items-center gap-2 border-t border-[#E8EAEF] pt-4">
        <button type="button" onClick={props.onRun} disabled={props.running} className="hrm-btn-main py-2 text-xs disabled:opacity-60">
          <Play className="h-3.5 w-3.5" />
          {props.running ? "Running…" : "Run"}
        </button>
        <button type="button" onClick={() => props.onSave(props.loadedId === null)} disabled={props.saving} className="hrm-btn-secondary py-2 text-xs disabled:opacity-60">
          <Save className="h-3.5 w-3.5" />
          {props.loadedId === null ? "Save" : "Update saved"}
        </button>
        {props.loadedId !== null && (
          <button type="button" onClick={() => props.onSave(true)} className="text-xs font-extrabold text-[#FF7B1D]">
            Save as new
          </button>
        )}
        <button type="button" onClick={props.onReset} className="ml-auto text-xs font-extrabold text-[#64728C] hover:text-[#38455D]">
          Reset
        </button>
      </div>
    </div>
  );
}

function Section({ title, hint, onAdd, actions, children }: { title: string; hint: string; onAdd?: () => void; actions?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{title}</h3>
        <div className="flex gap-1">{actions ?? (onAdd && <AddButton label="Add" onClick={onAdd} />)}</div>
      </div>
      <p className="mt-0.5 text-[10.5px] font-semibold text-[#9AA5B8]">{hint}</p>
      <div className="mt-2 space-y-2">{children}</div>
    </section>
  );
}

function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="inline-flex items-center gap-0.5 rounded-full border border-[#E8EAEF] px-2 py-0.5 text-[11px] font-extrabold text-[#38455D] hover:border-[#FF7B1D]">
      <Plus className="h-3 w-3" />
      {label}
    </button>
  );
}

function Row({ children, onRemove, tag }: { children: ReactNode; onRemove: () => void; tag?: string }) {
  return (
    <div className="flex flex-wrap items-end gap-2 rounded-2xl bg-[#F6F5FB] p-2.5">
      {tag && <span className="self-center rounded-full bg-white px-2 py-0.5 text-[10px] font-extrabold uppercase text-[#64728C]">{tag}</span>}
      {children}
      <button type="button" onClick={onRemove} aria-label="Remove change" className="ml-auto self-center rounded-full p-1 text-[#9AA5B8] hover:bg-white hover:text-[#B91C1C]">
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}

function Labeled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block w-24">
      <span className="text-[10px] font-extrabold uppercase tracking-wider text-[#9AA5B8]">{label}</span>
      {children}
    </label>
  );
}

// ---------------------------------------------------------------------------
// Results
// ---------------------------------------------------------------------------

function Delta({ base, scen, format, goodWhen }: { base: number; scen: number; format: (v: number) => string; goodWhen: "up" | "down" | "none" }) {
  const d = scen - base;
  if (Math.abs(d) < 0.05) return <span className="text-[11px] font-bold text-[#9AA5B8]">same as baseline</span>;
  const good = goodWhen === "none" ? null : (d > 0) === (goodWhen === "up");
  const color = good === null ? MUTED : good ? GOOD : BAD;
  return (
    <span className="text-[11px] font-extrabold" style={{ color }}>
      {d > 0 ? "+" : "−"}
      {format(Math.abs(d))} vs baseline
    </span>
  );
}

function ResultCard({ label, base, scen, format, goodWhen, extra }: { label: string; base: number; scen: number; format: (v: number) => string; goodWhen: "up" | "down" | "none"; extra?: ReactNode }) {
  return (
    <div className="hrm-card p-5">
      <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{label}</div>
      <div className="mt-2 text-2xl font-extrabold text-[#38455D]">{format(scen)}</div>
      <div className="text-[11px] font-semibold text-[#9AA5B8]">baseline {format(base)}</div>
      <div className="mt-1">
        <Delta base={base} scen={scen} format={format} goodWhen={goodWhen} />
      </div>
      {extra}
    </div>
  );
}

function Results({ result, isBaseline }: { result: ScenarioResult; isBaseline: boolean }) {
  const b = result.baseline;
  const s = result.scenario;
  const budgetGap = s.period_budget === null ? null : s.period_cost - s.period_budget;
  const lines = s.series.map((p, i) => ({ month: p.month, Baseline: b.series[i]?.headcount, Scenario: p.headcount }));
  const bars = s.series.map((p, i) => ({ month: p.month, Baseline: b.series[i]?.cost, Scenario: p.cost }));
  return (
    <>
      <div className={`hrm-card flex items-start gap-3 p-5 ${isBaseline ? "" : "border-l-4 border-[#FF7B1D]"}`}>
        <Lightbulb className="mt-0.5 h-5 w-5 shrink-0 text-[#FF7B1D]" />
        <div>
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Decision summary</div>
          <p className="mt-1 text-sm font-bold text-[#38455D]">{result.summary}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4">
        <ResultCard label={`Headcount, month ${result.months}`} base={b.end_headcount} scen={s.end_headcount} format={(v) => num(v)} goodWhen="none" />
        <ResultCard label={`Labor cost, ${result.months} months`} base={b.period_cost} scen={s.period_cost} format={money} goodWhen="down" />
        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Budget status</div>
          {budgetGap === null ? (
            <div className="mt-2 text-sm font-bold text-[#9AA5B8]">No budget data</div>
          ) : (
            <>
              <div className="mt-2 text-2xl font-extrabold" style={{ color: budgetGap > 0 ? BAD : GOOD }}>
                {budgetGap > 0 ? "Over" : "Under"} {money(Math.abs(budgetGap))}
              </div>
              <div className="text-[11px] font-semibold text-[#9AA5B8]">budget {money(s.period_budget!)}</div>
              <div className="mt-1 text-[11px] font-bold text-[#64728C]">
                baseline: {b.over_budget ? "over" : "under"} by {money(Math.abs(b.period_cost - (b.period_budget ?? 0)))}
              </div>
            </>
          )}
        </div>
        <ResultCard
          label="Expected exits"
          base={b.expected_exits}
          scen={s.expected_exits}
          format={(v) => num(v, 1)}
          goodWhen="down"
          extra={
            <div className="mt-1 text-[11px] font-semibold text-[#64728C]">
              High-risk people {b.high_risk} → {s.high_risk}
            </div>
          }
        />
      </div>

      <div className="grid grid-cols-1 gap-6 2xl:grid-cols-2">
        <div className="hrm-card p-6">
          <h2 className="text-[15px] font-extrabold text-[#38455D]">Headcount</h2>
          <div className="mt-3 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={lines} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
                <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
                <YAxis tick={axisTick} tickLine={false} axisLine={false} domain={["auto", "auto"]} allowDecimals={false} />
                <Tooltip {...tooltipStyle} labelFormatter={(m: string) => monthLabel(m)} formatter={(v: number, n: string) => [num(v, 1), n]} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line dataKey="Baseline" stroke={GRAY} strokeWidth={2} strokeDasharray="5 4" dot={false} />
                <Line dataKey="Scenario" stroke={BRAND} strokeWidth={2.5} dot={{ r: 2.5 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="hrm-card p-6">
          <h2 className="text-[15px] font-extrabold text-[#38455D]">Monthly cost</h2>
          <div className="mt-3 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bars} margin={{ top: 5, right: 10, left: 8, bottom: 0 }} barGap={1}>
                <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
                <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
                <YAxis tick={axisTick} tickLine={false} axisLine={false} width={60} tickFormatter={(v: number) => money(v)} />
                <Tooltip {...tooltipStyle} labelFormatter={(m: string) => monthLabel(m)} formatter={(v: number, n: string) => [money(v), n]} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="Baseline" fill="#CBD2DD" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Scenario" fill={BRAND} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 2xl:grid-cols-2">
        <Warnings result={result} />
        <ImpactDetails result={result} />
      </div>

      <div className="hrm-card space-y-1.5 p-5 text-[11px] font-semibold text-[#64728C]">
        <div className="font-extrabold uppercase tracking-wider text-[#38455D]">Assumptions</div>
        {result.assumptions.map((a) => (
          <div key={a} className="flex items-start gap-2">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#9AA5B8]" />
            <span>{a}</span>
          </div>
        ))}
      </div>
    </>
  );
}

function Warnings({ result }: { result: ScenarioResult }) {
  const style = {
    critical: { bg: "#FEF2F2", border: "#FCA5A5", color: BAD, Icon: AlertOctagon },
    warning: { bg: "#FFFBEB", border: "#FDE68A", color: "#92400E", Icon: AlertTriangle },
    info: { bg: "#F6F5FB", border: LINE, color: MUTED, Icon: Info },
  } as const;
  return (
    <div className="hrm-card p-6">
      <h2 className="text-[15px] font-extrabold text-[#38455D]">Warnings</h2>
      {result.warnings.length === 0 ? (
        <p className="mt-3 text-xs font-semibold text-[#9AA5B8]">No warnings for this scenario.</p>
      ) : (
        <ul className="mt-3 space-y-2">
          {result.warnings.map((w) => {
            const st = style[w.level];
            return (
              <li key={w.text} className="flex items-start gap-2 rounded-xl border p-2.5 text-xs font-bold" style={{ background: st.bg, borderColor: st.border, color: st.color }}>
                <st.Icon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                {w.text}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function ImpactDetails({ result }: { result: ScenarioResult }) {
  return (
    <div className="hrm-card space-y-4 p-6 text-xs">
      <div>
        <h2 className="text-[15px] font-extrabold text-[#38455D]">Risk and money</h2>
        <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 font-semibold text-[#64728C]">
          <dt>Risk lower / higher</dt>
          <dd className="text-right font-extrabold text-[#38455D]">
            {result.risk_lower} / {result.risk_higher} people
          </dd>
          <dt>Exits avoided (lower rate)</dt>
          <dd className="text-right font-extrabold text-[#38455D]">{num(result.exits_avoided, 1)}</dd>
          <dt>Replacement cost per exit</dt>
          <dd className="text-right font-extrabold text-[#38455D]">{money(result.replacement_cost_per_exit)}</dd>
          <dt>Cost vs baseline</dt>
          <dd className="text-right font-extrabold" style={{ color: result.cost_delta > 0 ? BAD : GOOD }}>
            {result.cost_delta > 0 ? "+" : ""}
            {money(result.cost_delta)}
          </dd>
          <dt>Net effect</dt>
          <dd className="text-right font-extrabold" style={{ color: result.net_effect >= 0 ? GOOD : BAD }}>
            {result.net_effect >= 0 ? "saves " : "costs "}
            {money(Math.abs(result.net_effect))}
          </dd>
        </dl>
      </div>
      <div>
        <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Skills affected by cuts</h3>
        {result.skills.length === 0 ? (
          <p className="mt-1.5 font-semibold text-[#9AA5B8]">No skills lost: nobody is cut.</p>
        ) : (
          <table className="mt-1.5 w-full">
            <thead className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#9AA5B8]">
              <tr>
                <th className="py-1 text-left">Skill</th>
                <th className="py-1 text-right">People</th>
                <th className="py-1 text-right">Experts</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E8EAEF]">
              {result.skills.slice(0, 6).map((sk) => (
                <tr key={sk.skill}>
                  <td className="py-1.5 font-bold" style={{ color: sk.lost_entirely || sk.last_expert_lost ? BAD : INK }}>
                    {(sk.lost_entirely || sk.last_expert_lost) && "🔴 "}
                    {sk.skill}
                  </td>
                  <td className="py-1.5 text-right font-semibold text-[#64728C]">
                    {sk.holders_before} → {sk.holders_after}
                  </td>
                  <td className="py-1.5 text-right font-semibold text-[#64728C]">
                    {sk.experts_before} → {sk.experts_after}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Saved scenarios + comparison
// ---------------------------------------------------------------------------

function SavedList(props: {
  items: SavedScenario[];
  selected: number[];
  setSelected: (ids: number[]) => void;
  onLoad: (s: SavedScenario) => void;
  comparing: boolean;
  compareError: Error | null;
  onCompare: () => void;
}) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["analytics", "scenarios", "list"] });
  const dup = useMutation({ mutationFn: (id: number) => analyticsApi.duplicateScenario(id), onSuccess: () => void refresh() });
  const del = useMutation({
    mutationFn: (id: number) => analyticsApi.deleteScenario(id),
    onSuccess: (_r, id) => {
      props.setSelected(props.selected.filter((x) => x !== id));
      void refresh();
    },
  });
  const toggle = (id: number) =>
    props.setSelected(props.selected.includes(id) ? props.selected.filter((x) => x !== id) : [...props.selected, id].slice(-4));
  return (
    <div className="hrm-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8EAEF] p-5">
        <div>
          <h2 className="text-[15px] font-extrabold text-[#38455D]">Saved scenarios</h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">Tick up to 4 and compare them side by side against the baseline.</p>
        </div>
        <button type="button" onClick={props.onCompare} disabled={props.selected.length === 0 || props.comparing} className="hrm-btn-main py-2 text-xs disabled:opacity-50">
          {props.comparing ? "Comparing…" : `Compare selected (${props.selected.length})`}
        </button>
      </div>
      {props.compareError && <p className="px-5 pt-3 text-xs font-bold text-[#B91C1C]">{props.compareError.message}</p>}
      {props.items.length === 0 ? (
        <p className="p-5 text-xs font-semibold text-[#9AA5B8]">Nothing saved yet.</p>
      ) : (
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <tr>
              <th className="w-10 px-5 py-3" />
              <th className="px-3 py-3">Scenario</th>
              <th className="px-3 py-3">Created</th>
              <th className="px-3 py-3 text-right">Cost vs baseline</th>
              <th className="px-3 py-3 text-right">Net effect</th>
              <th className="px-5 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8EAEF]">
            {props.items.map((s) => (
              <tr key={s.id} className="hover:bg-[#FFF9F4]">
                <td className="px-5 py-3">
                  <input type="checkbox" aria-label={`Select ${s.name}`} checked={props.selected.includes(s.id)} onChange={() => toggle(s.id)} />
                </td>
                <td className="px-3 py-3">
                  <button type="button" onClick={() => props.onLoad(s)} className="text-left font-extrabold text-[#38455D] hover:text-[#FF7B1D]">
                    {s.name}
                  </button>
                  {s.description && <div className="text-[11px] font-semibold text-[#9AA5B8]">{s.description}</div>}
                  {s.converted_from_legacy && <div className="text-[10.5px] font-bold text-[#B45309]">Converted from the older seed format</div>}
                </td>
                <td className="px-3 py-3 font-semibold text-[#64728C]">
                  {new Date(s.created_at).toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric" })}
                  <div className="text-[11px] text-[#9AA5B8]">{s.created_by ?? "—"}</div>
                </td>
                <td className="px-3 py-3 text-right font-extrabold" style={{ color: s.headline ? (s.headline.cost_delta > 0 ? BAD : GOOD) : GRAY }}>
                  {s.headline ? `${s.headline.cost_delta > 0 ? "+" : ""}${money(s.headline.cost_delta)}` : "—"}
                </td>
                <td className="px-3 py-3 text-right font-extrabold" style={{ color: s.headline ? (s.headline.net_effect >= 0 ? GOOD : BAD) : GRAY }}>
                  {s.headline ? money(s.headline.net_effect) : "—"}
                </td>
                <td className="px-5 py-3 text-right">
                  <div className="inline-flex gap-1">
                    <IconButton label="Duplicate" onClick={() => dup.mutate(s.id)}>
                      <Copy className="h-3.5 w-3.5" />
                    </IconButton>
                    <IconButton
                      label="Delete"
                      danger
                      onClick={() => {
                        if (window.confirm(`Delete scenario "${s.name}"?`)) del.mutate(s.id);
                      }}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </IconButton>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function IconButton({ label, onClick, danger, children }: { label: string; onClick: () => void; danger?: boolean; children: ReactNode }) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      className={`rounded-full p-1.5 ${danger ? "text-[#B91C1C] hover:bg-[#FEE2E2]" : "text-[#64728C] hover:bg-[#F6F5FB]"}`}
    >
      {children}
    </button>
  );
}

const COMPARE_ROWS: { label: string; get: (m: ScenarioMetrics) => number | null; format: (v: number) => string }[] = [
  { label: "Headcount (end)", get: (m) => m.end_headcount, format: (v) => num(v) },
  { label: "Labor cost", get: (m) => m.period_cost, format: money },
  { label: "Budget", get: (m) => m.period_budget, format: money },
  { label: "Over / under budget", get: (m) => (m.period_budget === null ? null : m.period_cost - m.period_budget), format: (v) => `${v > 0 ? "over " : "under "}${money(Math.abs(v))}` },
  { label: "Capacity (h / month, end)", get: (m) => m.capacity_hours_end, format: (v) => num(v) },
  { label: "Expected exits", get: (m) => m.expected_exits, format: (v) => num(v, 1) },
  { label: "High-risk people", get: (m) => m.high_risk, format: (v) => num(v) },
];

function Comparison({ data, onClose }: { data: ScenarioComparison; onClose: () => void }) {
  const lines = data.baseline.series.map((p, i) => {
    const row: Record<string, number | string> = { month: p.month, Baseline: p.headcount };
    data.scenarios.forEach((s) => (row[s.name] = s.result.scenario.series[i]?.headcount ?? 0));
    return row;
  });
  const exportCsv = () => {
    const header = ["Metric", "Baseline", ...data.scenarios.map((s) => s.name)];
    const rows = COMPARE_ROWS.map((r) => [r.label, r.get(data.baseline) ?? "", ...data.scenarios.map((s) => r.get(s.result.scenario) ?? "")]);
    rows.push(["Net effect vs baseline", 0, ...data.scenarios.map((s) => s.result.net_effect)]);
    rows.push(["Summary", "", ...data.scenarios.map((s) => s.result.summary)]);
    const csv = [header, ...rows].map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `scenario_comparison_${data.months}mo.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="hrm-card p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
            <FlaskConical className="h-4 w-4 text-[#FF7B1D]" />
            Side-by-side comparison
          </h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">All scenarios run over {data.months} months against the same baseline.</p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={exportCsv} className="hrm-btn-secondary py-2 text-xs">
            <Download className="h-3.5 w-3.5" />
            Export CSV
          </button>
          <IconButton label="Close comparison" onClick={onClose}>
            <X className="h-4 w-4" />
          </IconButton>
        </div>
      </div>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E8EAEF] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <tr>
              <th className="py-2 pr-3" />
              <th className="px-3 py-2 text-right">Baseline</th>
              {data.scenarios.map((s, i) => (
                <th key={s.id} className="px-3 py-2 text-right" style={{ color: COMPARE_COLORS[i] }}>
                  {s.name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8EAEF]">
            {COMPARE_ROWS.map((r) => {
              const base = r.get(data.baseline);
              return (
                <tr key={r.label}>
                  <td className="py-2 pr-3 font-bold text-[#64728C]">{r.label}</td>
                  <td className="px-3 py-2 text-right font-semibold text-[#64728C]">{base === null ? "—" : r.format(base)}</td>
                  {data.scenarios.map((s) => {
                    const v = r.get(s.result.scenario);
                    return (
                      <td key={s.id} className="px-3 py-2 text-right font-extrabold text-[#38455D]">
                        {v === null ? "—" : r.format(v)}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            <tr>
              <td className="py-2 pr-3 font-bold text-[#64728C]">Net effect</td>
              <td className="px-3 py-2 text-right text-[#9AA5B8]">—</td>
              {data.scenarios.map((s) => (
                <td key={s.id} className="px-3 py-2 text-right font-extrabold" style={{ color: s.result.net_effect >= 0 ? GOOD : BAD }}>
                  {s.result.net_effect >= 0 ? "saves " : "costs "}
                  {money(Math.abs(s.result.net_effect))}
                </td>
              ))}
            </tr>
            <tr>
              <td className="py-2 pr-3 font-bold text-[#64728C]">Critical warnings</td>
              <td className="px-3 py-2 text-right text-[#9AA5B8]">—</td>
              {data.scenarios.map((s) => {
                const n = s.result.warnings.filter((w) => w.level === "critical").length;
                return (
                  <td key={s.id} className="px-3 py-2 text-right font-extrabold" style={{ color: n ? BAD : GOOD }}>
                    {n || "none"}
                  </td>
                );
              })}
            </tr>
          </tbody>
        </table>
      </div>
      <div className="mt-5 h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={lines} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
            <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
            <YAxis tick={axisTick} tickLine={false} axisLine={false} domain={["auto", "auto"]} allowDecimals={false} />
            <Tooltip {...tooltipStyle} labelFormatter={(m: string) => monthLabel(m)} formatter={(v: number, n: string) => [num(v, 1), n]} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Line dataKey="Baseline" stroke={GRAY} strokeDasharray="5 4" strokeWidth={2} dot={false} />
            {data.scenarios.map((s, i) => (
              <Line key={s.id} dataKey={s.name} stroke={COMPARE_COLORS[i]} strokeWidth={2.5} dot={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Break-even finder
// ---------------------------------------------------------------------------

function BreakEvenFinder({ depts }: { depts: Dept[] }) {
  const [dept, setDept] = useState(depts[0].id);
  const [target, setTarget] = useState<"underpaid" | "all">("underpaid");
  const find = useMutation({ mutationFn: () => analyticsApi.findBreakEven(dept, target) });
  const data: BreakEven | undefined = find.data;
  return (
    <div className="hrm-card p-6">
      <h2 className="text-[15px] font-extrabold text-[#38455D]">Break-even finder</h2>
      <p className="mt-1 text-xs font-semibold text-[#64728C]">What is the smallest raise that brings a department's high-risk count to zero? Tries 0%, 1%, 2%… up to 30%.</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <select aria-label="Department" value={dept} onChange={(e) => setDept(Number(e.target.value))} className="hrm-input w-48 text-xs">
          {depts.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        <select aria-label="Who gets the raise" value={target} onChange={(e) => setTarget(e.target.value as "underpaid" | "all")} className="hrm-input w-56 text-xs">
          <option value="underpaid">Underpaid people only</option>
          <option value="all">Everyone (above market)</option>
        </select>
        <button type="button" onClick={() => find.mutate()} disabled={find.isPending} className="hrm-btn-main py-2 text-xs disabled:opacity-60">
          {find.isPending ? "Searching…" : "Find"}
        </button>
      </div>
      {find.error && <p className="mt-3 text-xs font-bold text-[#B91C1C]">{(find.error as Error).message}</p>}
      {data && (
        <div className="mt-4">
          <p className="text-sm font-bold text-[#38455D]">{data.message}</p>
          <div className="mt-3 flex flex-wrap gap-1">
            {data.steps.map((s) => (
              <span
                key={s.pct}
                title={`${s.pct}% raise: ${s.high_risk} high-risk`}
                className="rounded-md px-1.5 py-0.5 text-[10.5px] font-bold"
                style={{ background: s.high_risk === 0 ? "#F1F9E8" : "#F6F5FB", color: s.high_risk === 0 ? GOOD : MUTED }}
              >
                {s.pct}%: {s.high_risk}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
