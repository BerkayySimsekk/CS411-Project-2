/**
 * 3.2.1 HR Analytics Dashboard
 *
 * Layout, quick to detailed: filters -> 6 KPI cards -> charts -> department table.
 * Every figure follows the period + department filters (kept in the URL).
 * Aggregates only: this page never shows employee names.
 */

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { BarChart3, Download, Info, Minus, ShieldCheck, TrendingDown, TrendingUp, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { analyticsApi, type DashboardFilters } from "../api";
import type { Dashboard, DepartmentRow, ExitReason, Kpi, MonthPoint } from "../types";

// Color carries meaning only: orange = normal data, green = good, red = bad, gray = neutral.
const C = {
  brand: "#FF7B1D",
  good: "#4E8A12",
  neutral: "#9AA5B8",
  ink: "#38455D",
  muted: "#64728C",
  line: "#E8EAEF",
};
const BAD_TEXT = "#B91C1C";

const PERIODS = [3, 6, 12, 24] as const;

// ---------------------------------------------------------------------------
// Formatting
// ---------------------------------------------------------------------------

const money = (v: number) =>
  new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    notation: v >= 100_000 ? "compact" : "standard",
    maximumFractionDigits: v >= 100_000 ? 2 : 0,
  }).format(v);

const pct = (v: number) => `${v.toFixed(v !== 0 && Math.abs(v) < 1 ? 2 : 1)}%`;

function formatValue(value: number | null, unit: Kpi["unit"]): string {
  if (value === null) return "—";
  switch (unit) {
    case "percent":
      return pct(value);
    case "currency":
      return money(value);
    case "score":
      return value.toFixed(2);
    case "days":
      return `${value.toFixed(0)} days`;
    default:
      return Math.round(value).toLocaleString("en-US");
  }
}

function formatDelta(kpi: Kpi): string | null {
  if (kpi.value === null || kpi.previous === null) return null;
  const d = kpi.value - kpi.previous;
  if (Math.abs(d) < 1e-9) return "No change";
  const sign = d > 0 ? "+" : "−";
  const abs = Math.abs(d);
  switch (kpi.unit) {
    case "percent":
      return `${sign}${abs.toFixed(abs < 1 ? 2 : 1)} pts`;
    case "currency":
      return kpi.previous === 0 ? `${sign}${money(abs)}` : `${sign}${((abs / kpi.previous) * 100).toFixed(1)}%`;
    case "score":
      return `${sign}${abs.toFixed(2)}`;
    default:
      return `${sign}${Math.round(abs).toLocaleString("en-US")}`;
  }
}

const monthShort = (yyyyMm: string) => {
  const [y, m] = yyyyMm.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleString("en-US", { month: "short", year: "2-digit" });
};

const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-US", { day: "numeric", month: "short", year: "numeric" });

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function HrDashboardPage() {
  const [params, setParams] = useSearchParams();
  const monthsParam = Number(params.get("months"));
  const months = (PERIODS as readonly number[]).includes(monthsParam) ? monthsParam : 12;
  const deptParam = params.get("dept");
  const departmentId = deptParam ? Number(deptParam) : null;
  const filters: DashboardFilters = { months, departmentId };

  const setFilters = (next: Partial<DashboardFilters>) => {
    const merged = { ...filters, ...next };
    const sp = new URLSearchParams();
    if (merged.months !== 12) sp.set("months", String(merged.months));
    if (merged.departmentId !== null) sp.set("dept", String(merged.departmentId));
    setParams(sp, { replace: true });
  };

  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["analytics", "dashboard", months, departmentId],
    queryFn: () => analyticsApi.getDashboard(filters),
    placeholderData: keepPreviousData,
  });

  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const exportCsv = async () => {
    setExporting(true);
    setExportError(null);
    try {
      await analyticsApi.downloadDashboardCsv(filters);
    } catch (e) {
      setExportError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Layer 1: header + filters */}
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
              Module 3 · 3.2.1 HR Analytics Dashboard
            </span>
            <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Workforce Dashboard</h1>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              {data
                ? `${longDate(data.period.start)} – ${longDate(data.period.end)} · ${
                    data.department?.name ?? "All departments"
                  } · compared with the ${data.period.months} months before`
                : "Headcount, turnover, absenteeism, recruitment and labor cost."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div role="group" aria-label="Period" className="flex rounded-full border border-[#E8EAEF] bg-white p-0.5">
              {PERIODS.map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={months === m}
                  onClick={() => setFilters({ months: m })}
                  className={`rounded-full px-3 py-1.5 text-xs font-extrabold transition ${
                    months === m ? "bg-[#FF7B1D] text-white" : "text-[#64728C] hover:text-[#38455D]"
                  }`}
                >
                  {m} mo
                </button>
              ))}
            </div>
            <select
              aria-label="Department"
              value={departmentId ?? ""}
              onChange={(e) => setFilters({ departmentId: e.target.value ? Number(e.target.value) : null })}
              className="hrm-input w-48 text-xs"
            >
              <option value="">All departments</option>
              {data?.departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => void exportCsv()}
              disabled={exporting || !data}
              className="hrm-btn-main py-2 text-xs disabled:opacity-60"
            >
              <Download className="h-3.5 w-3.5" />
              {exporting ? "Exporting…" : "Export CSV"}
            </button>
          </div>
        </div>
        {data?.department && (
          <button
            type="button"
            onClick={() => setFilters({ departmentId: null })}
            className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-[#F6F5FB] px-3 py-1 text-[11px] font-bold text-[#38455D] hover:bg-[#E8EAEF]"
          >
            Filtered to {data.department.name}
            <X className="h-3 w-3" />
          </button>
        )}
        {exportError && <p className="mt-2 text-xs font-bold text-[#B91C1C]">{exportError}</p>}
      </div>

      {isLoading && <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">Loading dashboard…</div>}
      {error && !data && (
        <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">
          Could not load the dashboard: {error instanceof Error ? error.message : "unknown error"}
        </div>
      )}

      {data && (
        <div className={`space-y-6 transition-opacity ${isFetching ? "opacity-60" : ""}`}>
          {/* Layer 2: KPI cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
            {data.kpis.map((k) => (
              <KpiCard key={k.key} kpi={k} />
            ))}
          </div>

          {/* Layer 3: charts. Largest, most important chart top-left. */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
            <ChartCard
              className="xl:col-span-3"
              title="Headcount over time"
              subtitle="Employees on the payroll at each month end"
            >
              <HeadcountChart data={data.monthly} />
            </ChartCard>
            <ChartCard className="xl:col-span-2" title="Who came and who left" subtitle="Hires above the line, exits below">
              <HiresExitsChart data={data.monthly} />
            </ChartCard>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <ChartCard
              title="Why people leave"
              subtitle={`${data.exit_reasons.reduce((s, r) => s + r.count, 0)} exits in the period`}
              legend={
                <>
                  <LegendDot color={C.brand} label="Chose to leave" />
                  <LegendDot color={C.neutral} label="Company decision" />
                </>
              }
            >
              <ExitReasonsChart data={data.exit_reasons} />
            </ChartCard>
            <ChartCard
              title="Recruitment funnel"
              subtitle={`${data.recruitment.applicants} applicants · ${data.recruitment.open_requisitions} open requisitions`}
            >
              <FunnelChart data={data} />
            </ChartCard>
            <ChartCard title="Monthly labor cost" subtitle="Gross pay + employer benefit cost, from payroll runs">
              <LaborCostChart data={data.monthly} />
            </ChartCard>
          </div>

          <DepartmentTable
            rows={data.department_rows}
            company={data.company_row}
            selectedId={departmentId}
            onSelect={(id) => setFilters({ departmentId: id === departmentId ? null : id })}
          />

          <div className="hrm-card space-y-2 p-5 text-[11px] font-semibold text-[#64728C]">
            <div className="flex items-start gap-2">
              <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#76BC21]" />
              <span>Totals only: no employee names or individual records appear on this page or in the export.</span>
            </div>
            {data.notes.map((n) => (
              <div key={n} className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#9AA5B8]" />
                <span>{n}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// KPI card: label, big number, comparison
// ---------------------------------------------------------------------------

function KpiCard({ kpi }: { kpi: Kpi }) {
  const delta = formatDelta(kpi);
  const diff = kpi.value !== null && kpi.previous !== null ? kpi.value - kpi.previous : 0;
  let tone: "good" | "bad" | "neutral" = "neutral";
  if (diff !== 0 && kpi.higher_is !== "neutral") {
    tone = (diff > 0) === (kpi.higher_is === "good") ? "good" : "bad";
  }
  const toneClass = {
    good: "bg-[#F1F9E8] text-[#4E8A12]",
    bad: "bg-[#FEE2E2] text-[#B91C1C]",
    neutral: "bg-[#F6F5FB] text-[#64728C]",
  }[tone];
  let Arrow = Minus;
  if (diff > 0) Arrow = TrendingUp;
  else if (diff < 0) Arrow = TrendingDown;

  return (
    <div className="hrm-card flex flex-col p-5" title={kpi.hint ?? undefined}>
      <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{kpi.label}</div>
      <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
        {formatValue(kpi.value, kpi.unit)}
        {kpi.unit === "score" && kpi.value !== null && (
          <span className="ml-1 text-xs font-bold text-[#9AA5B8]">/ 5</span>
        )}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px] font-bold">
        {delta ? (
          <>
            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 ${toneClass}`}>
              <Arrow className="h-3 w-3" />
              {delta}
            </span>
            <span className="text-[#9AA5B8]">{kpi.comparison_label}</span>
          </>
        ) : (
          <span className="text-[#9AA5B8]">{kpi.comparison_label}</span>
        )}
      </div>
      {kpi.hint && <div className="mt-auto pt-2 text-[10.5px] font-semibold leading-snug text-[#9AA5B8]">{kpi.hint}</div>}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Charts
// ---------------------------------------------------------------------------

function ChartCard({
  title,
  subtitle,
  legend,
  className = "",
  children,
}: {
  title: string;
  subtitle: string;
  legend?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={`hrm-card flex flex-col p-6 ${className}`}>
      <h2 className="text-[15px] font-extrabold text-[#38455D]">{title}</h2>
      <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>
      {legend && <div className="mt-2 flex flex-wrap gap-3">{legend}</div>}
      <div className="mt-4 h-64 w-full">{children}</div>
    </div>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-[#64728C]">
      <span className="h-2.5 w-2.5 rounded-sm" style={{ background: color }} />
      {label}
    </span>
  );
}

function EmptyChart({ text }: { text: string }) {
  return (
    <div className="flex h-full items-center justify-center rounded-2xl border border-dashed border-[#E8EAEF] text-xs font-semibold text-[#9AA5B8]">
      {text}
    </div>
  );
}

const axisTick = { fontSize: 11, fill: C.muted };
const tooltipStyle = {
  contentStyle: { borderRadius: 12, border: `1px solid ${C.line}`, fontSize: 12 },
  labelStyle: { color: C.ink, fontWeight: 800 },
};

function HeadcountChart({ data }: { data: MonthPoint[] }) {
  const rows = data.map((m) => ({ month: monthShort(m.month), Headcount: m.headcount }));
  const values = data.map((m) => m.headcount);
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const pad = Math.max(2, Math.ceil((hi - lo) * 0.2));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={C.line} vertical={false} />
        <XAxis dataKey="month" tick={axisTick} tickLine={false} />
        <YAxis
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          allowDecimals={false}
          domain={[Math.max(0, lo - pad), hi + pad]}
          label={{ value: "Employees", angle: -90, position: "insideLeft", style: { ...axisTick, textAnchor: "middle" } }}
        />
        <Tooltip {...tooltipStyle} />
        <Line type="monotone" dataKey="Headcount" stroke={C.brand} strokeWidth={2.5} dot={{ r: 3 }} activeDot={{ r: 5 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function HiresExitsChart({ data }: { data: MonthPoint[] }) {
  const rows = data.map((m) => ({ month: monthShort(m.month), Hires: m.hires, Exits: -m.exits }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={rows} stackOffset="sign" margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={C.line} vertical={false} />
        <XAxis dataKey="month" tick={axisTick} tickLine={false} />
        <YAxis
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          allowDecimals={false}
          tickFormatter={(v: number) => String(Math.abs(v))}
          label={{ value: "People", angle: -90, position: "insideLeft", style: { ...axisTick, textAnchor: "middle" } }}
        />
        <Tooltip {...tooltipStyle} formatter={(v: number, name: string) => [Math.abs(v), name]} />
        <ReferenceLine y={0} stroke={C.ink} />
        <Bar dataKey="Hires" stackId="flow" fill={C.brand} radius={[4, 4, 0, 0]} />
        <Bar dataKey="Exits" stackId="flow" fill={C.ink} radius={[0, 0, 4, 4]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

function ExitReasonsChart({ data }: { data: ExitReason[] }) {
  if (data.length === 0) return <EmptyChart text="No exits in this period" />;
  const color = (r: ExitReason) => {
    if (r.category === "voluntary") return C.brand;
    if (r.category === "involuntary") return C.neutral;
    return "#CBD2DD";
  };
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 24, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={C.line} horizontal={false} />
        <XAxis type="number" tick={axisTick} tickLine={false} allowDecimals={false} />
        <YAxis type="category" dataKey="reason" tick={axisTick} tickLine={false} axisLine={false} width={150} />
        <Tooltip {...tooltipStyle} formatter={(v: number) => [v, "Exits"]} cursor={{ fill: "#F6F5FB" }} />
        <Bar dataKey="count" radius={[0, 4, 4, 0]} barSize={18} label={{ position: "right", fontSize: 11, fill: C.ink }}>
          {data.map((r) => (
            <Cell key={r.reason} fill={color(r)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function FunnelChart({ data }: { data: Dashboard }) {
  const r = data.recruitment;
  if (r.applicants === 0) return <EmptyChart text="No applications in this period" />;
  const top = r.funnel[0]?.count || 1;
  const rows = r.funnel.map((f) => ({ ...f, share: Math.round((f.count / top) * 100) }));
  const days = (v: number | null, n: number, what: string) =>
    v === null ? `— (no ${what})` : `${v.toFixed(0)} days · ${n} ${what}`;
  return (
    <div className="flex h-full flex-col">
      <div className="min-h-0 flex-1">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 48, left: 0, bottom: 0 }}>
            <XAxis type="number" hide domain={[0, top]} />
            <YAxis type="category" dataKey="label" tick={axisTick} tickLine={false} axisLine={false} width={72} />
            <Tooltip
              {...tooltipStyle}
              cursor={{ fill: "#F6F5FB" }}
              formatter={(v: number, _n: string, item: { payload?: { share: number } }) => [
                `${v} (${item.payload?.share ?? 0}% of applicants)`,
                "Reached stage",
              ]}
            />
            <Bar
              dataKey="count"
              fill={C.brand}
              radius={[0, 4, 4, 0]}
              barSize={18}
              label={{ position: "right", fontSize: 11, fill: C.ink }}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 grid grid-cols-2 gap-2 text-[11px] font-semibold text-[#64728C]">
        <div className="rounded-xl bg-[#F6F5FB] px-3 py-2">
          <div className="font-extrabold text-[#38455D]">Time to hire</div>
          {days(r.avg_time_to_hire_days, r.hires_measured, r.hires_measured === 1 ? "hire" : "hires")}
        </div>
        <div className="rounded-xl bg-[#F6F5FB] px-3 py-2">
          <div className="font-extrabold text-[#38455D]">Time to fill</div>
          {days(r.avg_time_to_fill_days, r.requisitions_closed, "closed")}
        </div>
      </div>
    </div>
  );
}

function LaborCostChart({ data }: { data: MonthPoint[] }) {
  const rows = data.map((m) => ({ month: monthShort(m.month), Cost: m.labor_cost }));
  if (rows.every((r) => r.Cost === null)) return <EmptyChart text="No payroll runs in this period" />;
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={rows} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={C.line} vertical={false} />
        <XAxis dataKey="month" tick={axisTick} tickLine={false} />
        <YAxis
          tick={axisTick}
          tickLine={false}
          axisLine={false}
          width={56}
          tickFormatter={(v: number) => money(v)}
        />
        <Tooltip {...tooltipStyle} formatter={(v: number) => [money(v), "Labor cost"]} />
        <Line type="monotone" dataKey="Cost" stroke={C.brand} strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  );
}

// ---------------------------------------------------------------------------
// Department table: exact numbers, colored against the company figure
// ---------------------------------------------------------------------------

type Judge = "good" | "bad" | null;

function judgeRate(value: number | null, company: number | null): Judge {
  if (value === null || company === null || company === 0) return null;
  if (value >= company * 1.25) return "bad";
  if (value <= company * 0.75) return "good";
  return null;
}

function judgeRating(value: number | null, company: number | null): Judge {
  if (value === null || company === null) return null;
  if (value >= company + 0.1) return "good";
  if (value <= company - 0.1) return "bad";
  return null;
}

function Judged({ value, judge, text }: { value: number | null; judge: Judge; text: string }) {
  if (value === null) return <span className="text-[#9AA5B8]">—</span>;
  let color = C.ink;
  if (judge === "good") color = C.good;
  else if (judge === "bad") color = BAD_TEXT;
  return (
    <span className="font-extrabold" style={{ color }}>
      {text}
    </span>
  );
}

function DepartmentTable({
  rows,
  company,
  selectedId,
  onSelect,
}: {
  rows: DepartmentRow[];
  company: DepartmentRow;
  selectedId: number | null;
  onSelect: (id: number) => void;
}) {
  const sorted = [...rows].sort((a, b) => b.headcount - a.headcount);
  const cells = (r: DepartmentRow, judge: boolean) => (
    <>
      <td className="px-3 py-3 text-right font-bold text-[#38455D]">{r.headcount}</td>
      <td className="px-3 py-3 text-right font-semibold text-[#64728C]">{r.hires}</td>
      <td className="px-3 py-3 text-right font-semibold text-[#64728C]">{r.exits}</td>
      <td className="px-3 py-3 text-right">
        <Judged
          value={r.turnover_pct}
          judge={judge ? judgeRate(r.turnover_pct, company.turnover_pct) : null}
          text={r.turnover_pct === null ? "" : pct(r.turnover_pct)}
        />
      </td>
      <td className="px-3 py-3 text-right">
        <Judged
          value={r.absence_rate_pct}
          judge={judge ? judgeRate(r.absence_rate_pct, company.absence_rate_pct) : null}
          text={r.absence_rate_pct === null ? "" : pct(r.absence_rate_pct)}
        />
      </td>
      <td className="px-3 py-3 text-right font-semibold text-[#38455D]">
        {r.monthly_labor_cost === null ? "—" : money(r.monthly_labor_cost)}
      </td>
      <td className="px-5 py-3 text-right">
        <Judged
          value={r.avg_rating}
          judge={judge ? judgeRating(r.avg_rating, company.avg_rating) : null}
          text={r.avg_rating === null ? "" : r.avg_rating.toFixed(2)}
        />
      </td>
    </>
  );

  return (
    <div className="hrm-card overflow-hidden">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[#E8EAEF] p-5">
        <div>
          <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
            <BarChart3 className="h-4 w-4 text-[#FF7B1D]" />
            Departments at a glance
          </h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">
            Click a department to filter the whole page. Colors compare each department with the company figure.
          </p>
        </div>
        <div className="flex gap-3">
          <LegendDot color={C.good} label="Better than company" />
          <LegendDot color={BAD_TEXT} label="Worse than company" />
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <tr>
              <th className="px-5 py-3">Department</th>
              <th className="px-3 py-3 text-right">Headcount</th>
              <th className="px-3 py-3 text-right">Hires</th>
              <th className="px-3 py-3 text-right">Exits</th>
              <th className="px-3 py-3 text-right">Turnover</th>
              <th className="px-3 py-3 text-right">Absence</th>
              <th className="px-3 py-3 text-right">Labor cost / mo</th>
              <th className="px-5 py-3 text-right">Avg rating</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8EAEF]">
            {sorted.map((r) => {
              const selected = r.department_id === selectedId;
              return (
                <tr
                  key={r.department_id}
                  onClick={() => onSelect(r.department_id)}
                  className={`cursor-pointer transition ${selected ? "bg-[#FFF3E8]" : "hover:bg-[#FFF9F4]"}`}
                >
                  <td className="px-5 py-3">
                    <button
                      type="button"
                      aria-pressed={selected}
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelect(r.department_id);
                      }}
                      className="text-left font-extrabold text-[#38455D] hover:text-[#FF7B1D]"
                    >
                      {r.name}
                      <span className="ml-1.5 font-bold text-[#9AA5B8]">{r.code}</span>
                    </button>
                  </td>
                  {cells(r, true)}
                </tr>
              );
            })}
          </tbody>
          <tfoot className="border-t-2 border-[#E8EAEF] bg-[#F6F5FB]">
            <tr>
              <td className="px-5 py-3 font-extrabold uppercase tracking-wider text-[#64728C]">Company</td>
              {cells(company, false)}
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}
