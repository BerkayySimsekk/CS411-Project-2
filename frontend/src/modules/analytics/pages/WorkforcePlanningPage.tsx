/**
 * 3.2.2 Workforce Planning & Forecasting.
 *
 * Controls (department, 6/12 months) -> 4 cards -> headcount chart (history solid,
 * forecast dashed, low-high band, target dot) -> cost & capacity -> backtest ->
 * department table with HR targets -> assumptions.
 * HR_ADMIN: all departments, can edit targets. MANAGER: own department, read-only.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, FlaskConical, Info, Pencil, Target as TargetIcon, Trash2, X } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi } from "../api";
import type { DepartmentPlan, TargetInput, WorkforcePlan } from "../types";

const BRAND = "#FF7B1D";
const BAND = "#FFD9BD";
const INK = "#38455D";
const MUTED = "#64728C";
const LINE = "#E8EAEF";
const GOOD = "#4E8A12";
const BAD = "#B91C1C";
const NEUTRAL = "#9AA5B8";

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
const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric" });

export function WorkforcePlanningPage() {
  const [params, setParams] = useSearchParams();
  const months = params.get("months") === "6" ? 6 : 12;
  const deptParam = params.get("dept");
  const departmentId = deptParam ? Number(deptParam) : null;
  const setFilters = (next: { months?: number; departmentId?: number | null }) => {
    const m = next.months ?? months;
    const d = next.departmentId === undefined ? departmentId : next.departmentId;
    const sp = new URLSearchParams();
    if (m !== 12) sp.set("months", String(m));
    if (d !== null) sp.set("dept", String(d));
    setParams(sp, { replace: true });
  };

  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ["analytics", "workforce-plan", months, departmentId],
    queryFn: () => analyticsApi.getWorkforcePlan(months, departmentId),
    placeholderData: (prev) => prev,
  });
  const [editing, setEditing] = useState<DepartmentPlan | null>(null);

  return (
    <div className="space-y-6">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
              Module 3 · 3.2.2 Workforce Planning &amp; Forecasting
            </span>
            <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Workforce Planning</h1>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              {data
                ? `${data.department?.name ?? "All departments"} · next ${data.months} months from ${dayLabel(data.as_of)} (last complete month)`
                : "Headcount, capacity and cost for the next months, against HR's targets and budget."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex rounded-full border border-[#E8EAEF] bg-white p-0.5" aria-label="Forecast length">
              {[6, 12].map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={months === m}
                  onClick={() => setFilters({ months: m })}
                  className={`rounded-full px-3 py-1.5 text-xs font-extrabold transition ${
                    months === m ? "bg-[#FF7B1D] text-white" : "text-[#64728C] hover:text-[#38455D]"
                  }`}
                >
                  {m} months
                </button>
              ))}
            </div>
            {data && data.can_edit_targets ? (
              <select
                aria-label="Department"
                value={departmentId ?? ""}
                onChange={(e) => setFilters({ departmentId: e.target.value ? Number(e.target.value) : null })}
                className="hrm-input w-48 text-xs"
              >
                <option value="">All departments</option>
                {data.departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            ) : (
              data?.department && (
                <span className="rounded-full bg-[#F6F5FB] px-3 py-1.5 text-xs font-extrabold text-[#38455D]">
                  {data.department.name}
                </span>
              )
            )}
          </div>
        </div>
      </div>

      {isLoading && <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">Forecasting…</div>}
      {error && !data && <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">{(error as Error).message}</div>}

      {data && (
        <div className={`space-y-6 transition-opacity ${isFetching ? "opacity-60" : ""}`}>
          <Cards data={data} />

          <ChartCard
            title="Headcount: history and forecast"
            subtitle={`Solid = real month-end headcount · dashed = forecast · band = low to high (turnover and hiring ±${data.assumptions.uncertainty_pct}%)`}
          >
            <HeadcountChart data={data} />
          </ChartCard>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <ChartCard title="Monthly cost vs budget" subtitle="Salaries + employer benefits, with each department's raise %">
              <CostChart data={data} />
            </ChartCard>
            <ChartCard
              title="Capacity (hours of work available)"
              subtitle={`${num(data.assumptions.standard_hours_per_month, 1)} contract hours − ${num(data.assumptions.leave_hours_per_month, 1)} leave hours per person a month`}
            >
              <CapacityChart data={data} />
            </ChartCard>
          </div>

          {data.backtest && <BacktestCard data={data} />}

          <DepartmentTable
            data={data}
            selectedId={departmentId}
            onSelect={(id) => setFilters({ departmentId: id === departmentId ? null : id })}
            onEdit={setEditing}
          />

          <Assumptions data={data} />
        </div>
      )}

      {editing && <TargetDialog row={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Cards
// ---------------------------------------------------------------------------

function Card({ label, value, sub, tone }: { label: string; value: ReactNode; sub: ReactNode; tone?: "good" | "bad" }) {
  const color = tone === "good" ? GOOD : tone === "bad" ? BAD : INK;
  return (
    <div className="hrm-card p-5">
      <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{label}</div>
      <div className="mt-2 text-2xl font-extrabold" style={{ color }}>
        {value}
      </div>
      <div className="mt-1 text-xs font-semibold text-[#64728C]">{sub}</div>
    </div>
  );
}

function Cards({ data }: { data: WorkforcePlan }) {
  const c = data.cards;
  const end = data.forecast[data.forecast.length - 1];
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Card
        label={`Forecast headcount, ${monthLabel(end.month)}`}
        value={num(c.forecast_headcount)}
        sub={`Range ${num(c.forecast_low)}–${num(c.forecast_high)} · ${num(c.current_headcount)} today`}
      />
      <Card
        label={`Expected exits, ${data.months} mo`}
        value={num(c.expected_exits, 1)}
        sub={`${num(data.assumptions.annual_turnover_pct, 1)}% a year · split by attrition risk`}
      />
      <Card
        label="Hires needed for targets"
        value={c.hires_needed ?? "—"}
        sub={c.targets_set ? `${c.targets_set} department target(s) set` : "No targets set yet"}
      />
      <Card
        label={`Cost vs budget, ${monthLabel(end.month)}`}
        value={money(c.cost_end)}
        tone={c.over_budget === null ? undefined : c.over_budget ? "bad" : "good"}
        sub={
          c.budget_end === null
            ? "No budget available"
            : `${c.over_budget ? "Over" : "Under"} budget of ${money(c.budget_end)} by ${money(Math.abs(c.cost_end - c.budget_end))}`
        }
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Charts
// ---------------------------------------------------------------------------

function ChartCard({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="hrm-card p-6">
      <h2 className="text-[15px] font-extrabold text-[#38455D]">{title}</h2>
      <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>
      <div className="mt-4 h-72 w-full">{children}</div>
    </div>
  );
}

function HeadcountChart({ data }: { data: WorkforcePlan }) {
  const rows = [
    ...data.history.map((h, i) => ({
      month: h.month,
      Actual: h.headcount,
      // Connect the forecast to the last real point so the line has no gap.
      Forecast: i === data.history.length - 1 ? h.headcount : undefined,
      Range: i === data.history.length - 1 ? [h.headcount, h.headcount] : undefined,
    })),
    ...data.forecast.map((f) => ({
      month: f.month,
      Forecast: f.headcount,
      Range: [f.low, f.high],
      Trend: f.trend,
    })),
  ];
  const target = data.department ? data.department_rows.find((r) => r.department_id === data.department!.id)?.target : null;
  const allTargets = data.department ? [] : data.department_rows.filter((r) => r.target);
  const sameMonth = allTargets.length > 0 && allTargets.length === data.department_rows.length &&
    allTargets.every((r) => r.target!.target_month === allTargets[0].target!.target_month);
  const dot = target
    ? { month: target.target_month, value: target.target_headcount }
    : sameMonth
      ? { month: allTargets[0].target!.target_month, value: allTargets.reduce((s, r) => s + r.target!.target_headcount, 0) }
      : null;
  const inRange = dot && rows.some((r) => r.month === dot.month);
  return (
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={rows} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
        <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} minTickGap={16} />
        <YAxis
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          domain={["auto", "auto"]}
          allowDecimals={false}
          label={{ value: "Employees", angle: -90, position: "insideLeft", style: { ...axisTick, textAnchor: "middle" } }}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(m: string) => monthLabel(m)}
          formatter={(v: number | number[], name: string) =>
            Array.isArray(v) ? [`${num(v[0])} – ${num(v[1])}`, "Low – high"] : [num(v, name === "Actual" ? 0 : 1), name]
          }
        />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Area dataKey="Range" name="Low – high" stroke="none" fill={BAND} fillOpacity={0.7} isAnimationActive={false} />
        <Line dataKey="Trend" name="Simple trend (comparison)" stroke={NEUTRAL} strokeDasharray="2 4" dot={false} strokeWidth={1.5} />
        <Line dataKey="Actual" stroke={INK} strokeWidth={2.5} dot={{ r: 2.5 }} connectNulls={false} />
        <Line dataKey="Forecast" stroke={BRAND} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 2.5 }} />
        {dot && inRange && (
          <ReferenceDot
            x={dot.month}
            y={dot.value}
            r={6}
            fill={GOOD}
            stroke="#fff"
            strokeWidth={2}
            label={{ value: `Target ${dot.value}`, position: "top", fontSize: 11, fill: GOOD, fontWeight: 800 }}
          />
        )}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

function CostChart({ data }: { data: WorkforcePlan }) {
  const rows = data.forecast.map((f) => ({ month: f.month, Cost: f.cost, Range: [f.cost_low, f.cost_high], Budget: f.budget }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={rows} margin={{ top: 10, right: 16, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
        <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
        <YAxis tick={axisTick} tickLine={false} axisLine={false} width={64} tickFormatter={(v: number) => money(v)} domain={["auto", "auto"]} />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(m: string) => monthLabel(m)}
          formatter={(v: number | number[], name: string) =>
            Array.isArray(v) ? [`${money(v[0])} – ${money(v[1])}`, "Low – high"] : [money(v), name]
          }
        />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Area dataKey="Range" name="Low – high" stroke="none" fill={BAND} fillOpacity={0.7} isAnimationActive={false} />
        <Line dataKey="Budget" stroke={GOOD} strokeWidth={2} dot={false} />
        <Line dataKey="Cost" name="Forecast cost" stroke={BRAND} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 2.5 }} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

function CapacityChart({ data }: { data: WorkforcePlan }) {
  const rows = data.forecast.map((f) => ({ month: f.month, Capacity: f.capacity_hours, Range: [f.capacity_low, f.capacity_high] }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={rows} margin={{ top: 10, right: 16, left: 8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
        <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
        <YAxis
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          width={56}
          domain={["auto", "auto"]}
          tickFormatter={(v: number) => `${num(v / 1000, 1)}k h`}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(m: string) => monthLabel(m)}
          formatter={(v: number | number[], name: string) =>
            Array.isArray(v) ? [`${num(v[0])} – ${num(v[1])} h`, "Low – high"] : [`${num(v)} h`, name]
          }
        />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Area dataKey="Range" name="Low – high" stroke="none" fill={BAND} fillOpacity={0.7} isAnimationActive={false} />
        <Line dataKey="Capacity" name="Forecast hours" stroke={BRAND} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 2.5 }} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

function BacktestCard({ data }: { data: WorkforcePlan }) {
  const b = data.backtest!;
  const rows = b.points.map((p) => ({ month: p.month, Actual: p.actual, Forecast: p.forecast, Range: [p.low, p.high], Trend: p.trend }));
  return (
    <div className="hrm-card grid grid-cols-1 gap-6 p-6 xl:grid-cols-5">
      <div className="xl:col-span-2">
        <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
          <FlaskConical className="h-4 w-4 text-[#FF7B1D]" />
          Does it work? Backtest
        </h2>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          The last {b.months} months were hidden and forecast from data up to {monthLabel(b.cutoff_month)}.
        </p>
        <div className="mt-4 grid grid-cols-3 gap-3">
          <Metric value={`${num(b.mape_pct, 1)}%`} label="Average error" />
          <Metric value={`${num(b.final_error_pct, 1)}%`} label={`Error in month ${b.months}`} />
          <Metric value={`${b.months_within_band}/${b.months}`} label="Months inside band" />
        </div>
        <p className="mt-3 text-xs font-semibold text-[#64728C]">
          Forecast was within <b className="text-[#38455D]">{num(b.mape_pct, 1)}%</b> of real headcount on average. A simple
          trend line scored {num(b.trend_mape_pct, 1)}%.
        </p>
        <p className="mt-2 text-[11px] font-semibold text-[#9AA5B8]">{b.note}</p>
      </div>
      <div className="h-56 xl:col-span-3">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={LINE} vertical={false} />
            <XAxis dataKey="month" tickFormatter={monthLabel} tick={axisTick} tickLine={false} />
            <YAxis tick={axisTick} tickLine={false} axisLine={false} domain={["auto", "auto"]} allowDecimals={false} />
            <Tooltip
              {...tooltipStyle}
              labelFormatter={(m: string) => monthLabel(m)}
              formatter={(v: number | number[], name: string) =>
                Array.isArray(v) ? [`${num(v[0])} – ${num(v[1])}`, "Low – high"] : [num(v, 1), name]
              }
            />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Area dataKey="Range" name="Low – high" stroke="none" fill={BAND} fillOpacity={0.7} isAnimationActive={false} />
            <Line dataKey="Trend" name="Simple trend" stroke={NEUTRAL} strokeDasharray="2 4" dot={false} />
            <Line dataKey="Actual" name="Real" stroke={INK} strokeWidth={2.5} dot={{ r: 3 }} />
            <Line dataKey="Forecast" stroke={BRAND} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 3 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

function Metric({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-2xl bg-[#F6F5FB] px-3 py-2.5">
      <div className="text-lg font-extrabold text-[#38455D]">{value}</div>
      <div className="text-[10.5px] font-bold text-[#64728C]">{label}</div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Department table + targets
// ---------------------------------------------------------------------------

function DepartmentTable({
  data,
  selectedId,
  onSelect,
  onEdit,
}: {
  data: WorkforcePlan;
  selectedId: number | null;
  onSelect: (id: number) => void;
  onEdit: (row: DepartmentPlan) => void;
}) {
  const today = new Date();
  return (
    <div className="hrm-card overflow-hidden">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[#E8EAEF] p-5">
        <div>
          <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
            <TargetIcon className="h-4 w-4 text-[#FF7B1D]" />
            Departments, targets and hiring plan
          </h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">
            Hires needed = growth to the target + replacements for expected exits.{" "}
            {data.can_edit_targets ? "Click a department to focus the page, or set its target." : ""}
          </p>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <tr>
              <th className="px-5 py-3">Department</th>
              <th className="px-3 py-3 text-right">Current</th>
              <th className="px-3 py-3 text-right">Forecast ({data.months} mo)</th>
              <th className="px-3 py-3 text-right" title="Exit rate vs company, from the attrition model">
                Exit risk
              </th>
              <th className="px-3 py-3">Target</th>
              <th className="px-3 py-3 text-right" title="Target − baseline forecast at the target month">
                Gap
              </th>
              <th className="px-3 py-3 text-right">Hires needed</th>
              <th className="px-3 py-3">Start recruiting</th>
              <th className="px-3 py-3 text-right">Cost / mo (end)</th>
              <th className="px-3 py-3 text-right">Budget / mo</th>
              {data.can_edit_targets && <th className="px-5 py-3" />}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8EAEF]">
            {data.department_rows.map((r) => {
              const selected = r.department_id === selectedId;
              const recruitBy = r.start_recruiting_by ? new Date(`${r.start_recruiting_by}T00:00:00`) : null;
              const late = recruitBy !== null && recruitBy <= today;
              return (
                <tr
                  key={r.department_id}
                  onClick={() => data.can_edit_targets && onSelect(r.department_id)}
                  className={`${data.can_edit_targets ? "cursor-pointer" : ""} transition ${selected ? "bg-[#FFF3E8]" : "hover:bg-[#FFF9F4]"}`}
                >
                  <td className="px-5 py-3 font-extrabold text-[#38455D]">
                    {r.name} <span className="font-bold text-[#9AA5B8]">{r.code}</span>
                  </td>
                  <td className="px-3 py-3 text-right font-bold text-[#38455D]">{r.current}</td>
                  <td className="px-3 py-3 text-right">
                    <span className="font-extrabold text-[#38455D]">{num(r.forecast_end)}</span>
                    <span className="ml-1 text-[11px] font-semibold text-[#9AA5B8]">
                      ({num(r.forecast_low)}–{num(r.forecast_high)})
                    </span>
                  </td>
                  <td
                    className="px-3 py-3 text-right font-bold"
                    style={{ color: r.risk_multiplier >= 1.2 ? BAD : r.risk_multiplier <= 0.8 ? GOOD : MUTED }}
                    title={`${num(r.expected_exits, 1)} expected exits`}
                  >
                    ×{num(r.risk_multiplier, 2)}
                  </td>
                  <td className="px-3 py-3 font-semibold text-[#38455D]">
                    {r.target ? (
                      <>
                        {r.target.target_headcount} by {monthLabel(r.target.target_month)}
                        {r.target.raise_pct !== 0 && (
                          <span className="ml-1 text-[11px] text-[#9AA5B8]">+{num(r.target.raise_pct, 1)}% pay</span>
                        )}
                      </>
                    ) : (
                      <span className="text-[#9AA5B8]">—</span>
                    )}
                  </td>
                  <td
                    className="px-3 py-3 text-right font-bold"
                    style={{
                      color: r.shortfall_vs_baseline === null ? NEUTRAL : Math.abs(r.shortfall_vs_baseline) < 0.5 ? MUTED : INK,
                    }}
                  >
                    {r.shortfall_vs_baseline === null ? "—" : `${r.shortfall_vs_baseline > 0 ? "+" : ""}${num(r.shortfall_vs_baseline, 1)}`}
                  </td>
                  <td className="px-3 py-3 text-right">
                    {r.hires_needed === null ? (
                      <span className="text-[#9AA5B8]">—</span>
                    ) : (
                      <div>
                        <span className="font-extrabold text-[#38455D]">{r.hires_needed}</span>
                        <div className="text-[10.5px] font-semibold text-[#9AA5B8]">
                          {r.growth_hires} growth + {r.replacement_hires} replace
                        </div>
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-3 font-semibold">
                    {recruitBy ? (
                      <span className="inline-flex items-center gap-1" style={{ color: late ? BAD : INK }}>
                        <CalendarClock className="h-3.5 w-3.5" />
                        {late ? "Now" : dayLabel(r.start_recruiting_by!)}
                      </span>
                    ) : (
                      <span className="text-[#9AA5B8]">—</span>
                    )}
                  </td>
                  <td
                    className="px-3 py-3 text-right font-extrabold"
                    style={{ color: r.over_budget === null ? INK : r.over_budget ? BAD : GOOD }}
                  >
                    {money(r.cost_end)}
                  </td>
                  <td className="px-3 py-3 text-right font-semibold text-[#64728C]">
                    {r.budget === null ? "—" : money(r.budget)}
                    <div className="text-[10px] font-bold text-[#9AA5B8]">
                      {r.budget_source === "target" ? "HR target" : r.budget_source === "core_hr" ? "Core HR budget" : ""}
                    </div>
                  </td>
                  {data.can_edit_targets && (
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onEdit(r);
                        }}
                        className="inline-flex items-center gap-1 rounded-full bg-[#FFF3E8] px-2.5 py-1 text-[11px] font-extrabold text-[#FF7B1D] hover:bg-[#FFE6D1]"
                      >
                        <Pencil className="h-3 w-3" />
                        {r.target ? "Edit" : "Set target"}
                      </button>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function nextMonth(offset: number): string {
  const d = new Date();
  d.setDate(1);
  d.setMonth(d.getMonth() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function TargetDialog({ row, onClose }: { row: DepartmentPlan; onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    target_headcount: String(row.target?.target_headcount ?? row.current),
    target_month: row.target?.target_month ?? nextMonth(6),
    monthly_budget: row.target?.monthly_budget != null ? String(row.target.monthly_budget) : "",
    raise_pct: String(row.target?.raise_pct ?? 0),
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["analytics", "workforce-plan"] });
  const save = useMutation({
    mutationFn: (body: TargetInput) => analyticsApi.saveWorkforceTarget(row.department_id, body),
    onSuccess: () => {
      void refresh();
      onClose();
    },
  });
  const remove = useMutation({
    mutationFn: () => analyticsApi.deleteWorkforceTarget(row.department_id),
    onSuccess: () => {
      void refresh();
      onClose();
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate({
      target_headcount: Number(form.target_headcount),
      target_month: form.target_month,
      monthly_budget: form.monthly_budget === "" ? null : Number(form.monthly_budget),
      raise_pct: Number(form.raise_pct || 0),
    });
  };
  const err = (save.error ?? remove.error) as Error | null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <button type="button" aria-label="Close" className="absolute inset-0 bg-[#38455D]/30" onClick={onClose} />
      <form
        onSubmit={submit}
        role="dialog"
        aria-modal="true"
        aria-label={`Target for ${row.name}`}
        className="relative w-full max-w-md rounded-3xl bg-white p-6 shadow-hrmBrand"
      >
        <div className="flex items-start justify-between">
          <div>
            <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Department target</div>
            <h2 className="mt-1 text-lg font-extrabold text-[#38455D]">{row.name}</h2>
            <p className="text-xs font-semibold text-[#64728C]">
              {row.current} people today · baseline forecast {num(row.forecast_end)}
            </p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close dialog" className="rounded-full p-1.5 text-[#64728C] hover:bg-[#F6F5FB]">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-3">
          <Field label="Target headcount">
            <input
              type="number"
              min={0}
              required
              value={form.target_headcount}
              onChange={(e) => setForm({ ...form, target_headcount: e.target.value })}
              className="hrm-input text-sm"
            />
          </Field>
          <Field label="Reach it by">
            <input
              type="month"
              required
              min={nextMonth(0)}
              value={form.target_month}
              onChange={(e) => setForm({ ...form, target_month: e.target.value })}
              className="hrm-input text-sm"
            />
          </Field>
          <Field label="Monthly budget ($)" hint={row.budget_source === "core_hr" ? `Empty = Core HR budget ${money(row.budget ?? 0)}` : "Empty = Core HR budget"}>
            <input
              type="number"
              min={0}
              step="any"
              value={form.monthly_budget}
              onChange={(e) => setForm({ ...form, monthly_budget: e.target.value })}
              className="hrm-input text-sm"
            />
          </Field>
          <Field label="Expected raise (%)">
            <input
              type="number"
              min={-20}
              max={50}
              step="0.1"
              value={form.raise_pct}
              onChange={(e) => setForm({ ...form, raise_pct: e.target.value })}
              className="hrm-input text-sm"
            />
          </Field>
        </div>
        {err && <p className="mt-3 text-xs font-bold text-[#B91C1C]">{err.message}</p>}
        <div className="mt-5 flex items-center justify-between gap-2">
          {row.target ? (
            <button
              type="button"
              onClick={() => remove.mutate()}
              disabled={remove.isPending}
              className="inline-flex items-center gap-1 text-xs font-extrabold text-[#B91C1C] disabled:opacity-60"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Remove target
            </button>
          ) : (
            <span />
          )}
          <div className="flex gap-2">
            <button type="button" onClick={onClose} className="hrm-btn-secondary py-2 text-xs">
              Cancel
            </button>
            <button type="submit" disabled={save.isPending} className="hrm-btn-main py-2 text-xs disabled:opacity-60">
              {save.isPending ? "Saving…" : "Save target"}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{label}</span>
      <div className="mt-1">{children}</div>
      {hint && <span className="mt-1 block text-[10.5px] font-semibold text-[#9AA5B8]">{hint}</span>}
    </label>
  );
}

// ---------------------------------------------------------------------------
// Assumptions
// ---------------------------------------------------------------------------

function Assumptions({ data }: { data: WorkforcePlan }) {
  const a = data.assumptions;
  const items: [string, string][] = [
    ["Exit rate used", `${num(a.monthly_turnover_pct, 2)}% a month (${num(a.annual_turnover_pct, 1)}% a year), last ${a.lookback_months} months`],
    ["Hires assumed", `${num(a.hires_per_month, 2)} a month (${a.lookback_months}-month average)`],
    ["Uncertainty", `Turnover and hiring ±${num(a.uncertainty_pct)}%`],
    ["Raise", `${num(a.raise_pct, 1)}% (cost-weighted)`],
    ["Cost per employee", `${money(a.avg_monthly_cost_per_employee)} a month (salary + employer benefits)`],
    ["Time to hire", `${num(a.time_to_hire_days)} days · ${a.time_to_hire_source}`],
  ];
  return (
    <div className="hrm-card p-6">
      <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
        <Info className="h-4 w-4 text-[#FF7B1D]" />
        Assumptions and limits
      </h2>
      <div className="mt-4 grid grid-cols-1 gap-6 text-xs lg:grid-cols-2">
        <dl className="space-y-2">
          {items.map(([k, v]) => (
            <div key={k} className="flex gap-3">
              <dt className="w-36 shrink-0 font-extrabold text-[#38455D]">{k}</dt>
              <dd className="font-semibold text-[#64728C]">{v}</dd>
            </div>
          ))}
        </dl>
        <ul className="list-disc space-y-1.5 pl-4 font-semibold text-[#64728C]">
          {a.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
