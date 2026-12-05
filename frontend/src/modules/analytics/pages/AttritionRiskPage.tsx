/**
 * 3.2.3 Employee Retention & Attrition Prediction — "Attrition Risk" page.
 *
 * HR_ADMIN: risk counts, model quality, risk per department, sortable risk table,
 *           per-person detail (score, reasons, suggested actions), model info.
 * MANAGER:  totals for their own department only (no names, no scores).
 * Nothing on this page triggers an action; it only informs HR.
 */

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BrainCircuit,
  Lightbulb,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../../../core/auth/AuthContext";
import { analyticsApi } from "../api";
import type { AttritionOverview, LevelCounts, ModelInfo, RiskLevel, RiskRow } from "../types";

const LEVEL: Record<RiskLevel, { label: string; text: string; bg: string; bar: string; range: string }> = {
  HIGH: { label: "High", text: "#B91C1C", bg: "#FEE2E2", bar: "#DC2626", range: "score above 0.6" },
  MEDIUM: { label: "Medium", text: "#B45309", bg: "#FEF3C7", bar: "#F59E0B", range: "score 0.3 – 0.6" },
  LOW: { label: "Low", text: "#4E8A12", bg: "#F1F9E8", bar: "#76BC21", range: "score below 0.3" },
};
const INK = "#38455D";
const MUTED = "#64728C";
const LINE = "#E8EAEF";

const fmtDateTime = (iso: string) =>
  new Date(iso).toLocaleString("en-US", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
const fmtMetric = (v: number | null) => (v === null ? "—" : v.toFixed(2));

export function AttritionRiskPage() {
  const { user } = useAuth();
  if (user?.role === "MANAGER") return <ManagerView />;
  return <HrView />;
}

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

function Disclaimer({ text }: { text: string }) {
  return (
    <div className="flex items-start gap-2.5 rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] px-4 py-3 text-xs font-bold text-[#92400E]">
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
      <span>
        {text} Nothing happens automatically because of a score: any conversation or change is an HR decision.
      </span>
    </div>
  );
}

function LevelBadge({ level }: { level: RiskLevel }) {
  const s = LEVEL[level];
  return (
    <span
      className="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-extrabold"
      style={{ color: s.text, background: s.bg }}
    >
      {s.label}
    </span>
  );
}

function ScoreBar({ score, level }: { score: number; level: RiskLevel }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-[#E8EAEF]">
        <div className="h-full rounded-full" style={{ width: `${score * 100}%`, background: LEVEL[level].bar }} />
      </div>
      <span className="w-8 text-right font-extrabold tabular-nums text-[#38455D]">{Math.round(score * 100)}%</span>
    </div>
  );
}

function LevelTiles({ counts, total }: { counts: LevelCounts; total: number }) {
  const items: [RiskLevel, number][] = [
    ["HIGH", counts.high],
    ["MEDIUM", counts.medium],
    ["LOW", counts.low],
  ];
  return (
    <>
      {items.map(([level, n]) => (
        <div key={level} className="hrm-card p-5">
          <div className="flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: LEVEL[level].bar }} />
            {LEVEL[level].label} risk
          </div>
          <div className="mt-2 text-2xl font-extrabold" style={{ color: LEVEL[level].text }}>
            {n}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            {total ? `${Math.round((n / total) * 100)}% of current staff` : "—"} · {LEVEL[level].range}
          </div>
        </div>
      ))}
    </>
  );
}

function Card({ title, subtitle, children, className = "" }: { title: string; subtitle?: string; children: ReactNode; className?: string }) {
  return (
    <div className={`hrm-card p-6 ${className}`}>
      <h2 className="text-[15px] font-extrabold text-[#38455D]">{title}</h2>
      {subtitle && <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>}
      <div className="mt-4">{children}</div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Manager view: department totals only
// ---------------------------------------------------------------------------

function ManagerView() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics", "attrition", "my-department"],
    queryFn: () => analyticsApi.getMyDepartmentRisk(),
  });
  return (
    <div className="space-y-6">
      <PageHeader subtitle="Retention risk totals for your department." />
      {isLoading && <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">Loading…</div>}
      {error && <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">{(error as Error).message}</div>}
      {data && (
        <>
          <Disclaimer text={data.disclaimer} />
          {data.department ? (
            <>
              <h2 className="px-1 text-sm font-extrabold text-[#38455D]">
                {data.department.name} · {data.department.headcount} people
              </h2>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <LevelTiles counts={data.department.counts} total={data.department.headcount} />
              </div>
            </>
          ) : (
            <div className="hrm-card p-6 text-sm font-semibold text-[#64728C]">
              Your account is not linked to a department.
            </div>
          )}
          <div className="hrm-card flex items-start gap-2 p-5 text-xs font-semibold text-[#64728C]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#76BC21]" />
            Names and individual scores are visible to HR only. If you are concerned about someone in your team,
            talk to your HR business partner. Model last trained {fmtDateTime(data.model_trained_at)}.
          </div>
        </>
      )}
    </div>
  );
}

function PageHeader({ subtitle, right }: { subtitle: string; right?: ReactNode }) {
  return (
    <div className="hrm-card p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
            Module 3 · 3.2.3 Retention &amp; Attrition Prediction
          </span>
          <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Attrition Risk</h1>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>
        </div>
        {right}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// HR view
// ---------------------------------------------------------------------------

function HrView() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics", "attrition", "overview"],
    queryFn: () => analyticsApi.getAttritionOverview(),
  });
  const retrain = useMutation({
    mutationFn: () => analyticsApi.retrainAttritionModel(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["analytics", "attrition"] }),
  });
  const [selected, setSelected] = useState<number | null>(null);

  return (
    <div className="space-y-6">
      <PageHeader
        subtitle="Which current employees may leave, why, and what HR can do to keep them."
        right={
          data && (
            <div className="flex flex-col items-end gap-1.5">
              <button
                type="button"
                onClick={() => retrain.mutate()}
                disabled={retrain.isPending}
                className="hrm-btn-secondary py-2 text-xs disabled:opacity-60"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${retrain.isPending ? "animate-spin" : ""}`} />
                {retrain.isPending ? "Training…" : "Retrain model"}
              </button>
              <span className="text-[11px] font-semibold text-[#64728C]">
                Last trained {fmtDateTime(data.model.trained_at)} · {data.model.trained_by}
              </span>
              {retrain.error && (
                <span className="text-[11px] font-bold text-[#B91C1C]">{(retrain.error as Error).message}</span>
              )}
            </div>
          )
        }
      />
      {isLoading && <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">Training and scoring…</div>}
      {error && <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">{(error as Error).message}</div>}
      {data && (
        <>
          <Disclaimer text={data.disclaimer} />

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <LevelTiles counts={data.counts} total={data.employees.length} />
            <ModelQualityCard model={data.model} />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
            <Card
              className="xl:col-span-3"
              title="At-risk people per department"
              subtitle="Departments sorted by number of high-risk people"
            >
              <DepartmentChart data={data} />
            </Card>
            <Card className="xl:col-span-2" title="What drives the score" subtitle="Learned effect of each factor (standardised weights)">
              <DriversList model={data.model} />
            </Card>
          </div>

          <RiskTable data={data} onOpen={setSelected} />

          <ModelInfoBox model={data.model} />
        </>
      )}
      {selected !== null && <DetailDrawer employeeId={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

function ModelQualityCard({ model }: { model: ModelInfo }) {
  const high = model.at_thresholds.find((t) => t.threshold === 0.6);
  return (
    <div className="hrm-card p-5">
      <div className="flex items-center gap-2 text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
        <BrainCircuit className="h-3.5 w-3.5 text-[#FF7B1D]" />
        Model quality ({model.folds}-fold CV)
      </div>
      <div className="mt-2 grid grid-cols-3 gap-2">
        {[
          ["ROC-AUC", model.roc_auc],
          ["Recall", high?.recall ?? null],
          ["Precision", high?.precision ?? null],
        ].map(([label, v]) => (
          <div key={label as string}>
            <div className="text-xl font-extrabold text-[#38455D]">{fmtMetric(v as number | null)}</div>
            <div className="text-[10.5px] font-bold text-[#64728C]">{label}</div>
          </div>
        ))}
      </div>
      <div className="mt-1 text-[10.5px] font-semibold leading-snug text-[#9AA5B8]">
        Recall/precision at the high-risk cutoff (0.6). Trained on {model.n_leavers} leavers vs {model.n_stayers} stayers.
      </div>
    </div>
  );
}

function DepartmentChart({ data }: { data: AttritionOverview }) {
  const rows = [...data.departments]
    .sort((a, b) => b.counts.high - a.counts.high || b.counts.medium - a.counts.medium)
    .map((d) => ({ name: d.name, High: d.counts.high, Medium: d.counts.medium, headcount: d.headcount }));
  return (
    <div className="h-64">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={LINE} horizontal={false} />
          <XAxis
            type="number"
            allowDecimals={false}
            tick={{ fontSize: 11, fill: MUTED }}
            tickLine={false}
            label={{ value: "People", position: "insideBottomRight", offset: -2, style: { fontSize: 11, fill: MUTED } }}
          />
          <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11, fill: MUTED }} tickLine={false} axisLine={false} />
          <Tooltip
            cursor={{ fill: "#F6F5FB" }}
            contentStyle={{ borderRadius: 12, border: `1px solid ${LINE}`, fontSize: 12 }}
            labelStyle={{ color: INK, fontWeight: 800 }}
            formatter={(v: number, name: string, item: { payload?: { headcount: number } }) => [
              `${v} of ${item.payload?.headcount ?? "?"} people`,
              `${name} risk`,
            ]}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Bar dataKey="High" stackId="r" fill={LEVEL.HIGH.bar} barSize={18} />
          <Bar dataKey="Medium" stackId="r" fill={LEVEL.MEDIUM.bar} barSize={18} radius={[0, 4, 4, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function DriversList({ model }: { model: ModelInfo }) {
  const max = Math.max(...model.features.map((f) => Math.abs(f.weight)), 0.01);
  return (
    <div className="space-y-2.5">
      {model.features.map((f) => (
        <div key={f.key}>
          <div className="flex items-center justify-between gap-2 text-[11px] font-bold">
            <span className="text-[#38455D]">{f.label}</span>
            <span className="tabular-nums text-[#9AA5B8]">{f.weight > 0 ? "+" : "−"}{Math.abs(f.weight).toFixed(2)}</span>
          </div>
          <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-[#F6F5FB]">
            <div
              className="h-full rounded-full"
              style={{ width: `${(Math.abs(f.weight) / max) * 100}%`, background: Math.abs(f.weight) / max > 0.25 ? "#FF7B1D" : "#CBD2DD" }}
            />
          </div>
          <div className="mt-0.5 text-[10.5px] font-semibold text-[#64728C]">{f.effect}</div>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Risk table
// ---------------------------------------------------------------------------

function RiskTable({ data, onOpen }: { data: AttritionOverview; onOpen: (id: number) => void }) {
  const [dept, setDept] = useState<number | "">("");
  const [level, setLevel] = useState<RiskLevel | "">("");
  const [query, setQuery] = useState("");
  const [showAll, setShowAll] = useState(false);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.employees.filter(
      (r) =>
        (dept === "" || r.department_id === dept) &&
        (level === "" || r.level === level) &&
        (q === "" || r.full_name.toLowerCase().includes(q) || r.employee_code.toLowerCase().includes(q))
    );
  }, [data.employees, dept, level, query]);
  const visible = showAll ? rows : rows.slice(0, 25);

  return (
    <div className="hrm-card overflow-hidden">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-[#E8EAEF] p-5">
        <div>
          <h2 className="text-[15px] font-extrabold text-[#38455D]">Risk list</h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">
            Current employees, highest risk first. Click a person for reasons and suggested actions.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#9AA5B8]" />
            <input
              aria-label="Search by name or code"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Name or code"
              className="hrm-input w-40 pl-8 text-xs"
            />
          </div>
          <select
            aria-label="Department"
            value={dept}
            onChange={(e) => setDept(e.target.value ? Number(e.target.value) : "")}
            className="hrm-input w-44 text-xs"
          >
            <option value="">All departments</option>
            {data.departments.map((d) => (
              <option key={d.department_id} value={d.department_id}>
                {d.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Risk level"
            value={level}
            onChange={(e) => setLevel(e.target.value as RiskLevel | "")}
            className="hrm-input w-32 text-xs"
          >
            <option value="">All levels</option>
            <option value="HIGH">High</option>
            <option value="MEDIUM">Medium</option>
            <option value="LOW">Low</option>
          </select>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            <tr>
              <th className="px-5 py-3">Employee</th>
              <th className="px-3 py-3">Department</th>
              <th className="px-3 py-3">Risk</th>
              <th className="px-3 py-3">Level</th>
              <th className="px-5 py-3">Main reasons</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E8EAEF]">
            {visible.map((r) => (
              <RiskTableRow key={r.employee_id} row={r} onOpen={onOpen} />
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={5} className="px-5 py-8 text-center font-semibold text-[#9AA5B8]">
                  No employees match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {rows.length > 25 && (
        <div className="border-t border-[#E8EAEF] p-3 text-center">
          <button type="button" onClick={() => setShowAll((v) => !v)} className="text-xs font-extrabold text-[#FF7B1D]">
            {showAll ? "Show top 25" : `Show all ${rows.length}`}
          </button>
        </div>
      )}
    </div>
  );
}

function RiskTableRow({ row, onOpen }: { row: RiskRow; onOpen: (id: number) => void }) {
  return (
    <tr onClick={() => onOpen(row.employee_id)} className="cursor-pointer transition hover:bg-[#FFF9F4]">
      <td className="px-5 py-3">
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onOpen(row.employee_id);
          }}
          className="text-left"
        >
          <div className="font-extrabold text-[#38455D] hover:text-[#FF7B1D]">{row.full_name}</div>
          <div className="text-[11px] font-semibold text-[#9AA5B8]">
            {row.employee_code} · {row.position_title}
          </div>
        </button>
      </td>
      <td className="px-3 py-3 font-semibold text-[#64728C]">{row.department_name}</td>
      <td className="px-3 py-3">
        <ScoreBar score={row.score} level={row.level} />
      </td>
      <td className="px-3 py-3">
        <LevelBadge level={row.level} />
      </td>
      <td className="px-5 py-3">
        <div className="flex flex-wrap gap-1">
          {row.reasons.slice(0, 2).map((r) => (
            <span key={r.key} className="rounded-full bg-[#F6F5FB] px-2 py-0.5 text-[11px] font-semibold text-[#38455D]">
              {r.label}
            </span>
          ))}
          {row.reasons.length === 0 && <span className="text-[11px] font-semibold text-[#9AA5B8]">—</span>}
          {row.signals.length > 0 && (
            <span
              className="inline-flex items-center gap-1 rounded-full bg-[#FFFBEB] px-2 py-0.5 text-[11px] font-bold text-[#B45309]"
              title={row.signals.map((s) => s.label).join("\n")}
            >
              <AlertTriangle className="h-3 w-3" />
              {row.signals.length} signal{row.signals.length > 1 ? "s" : ""}
            </span>
          )}
        </div>
      </td>
    </tr>
  );
}

// ---------------------------------------------------------------------------
// Detail drawer
// ---------------------------------------------------------------------------

function DetailDrawer({ employeeId, onClose }: { employeeId: number; onClose: () => void }) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics", "attrition", "detail", employeeId],
    queryFn: () => analyticsApi.getAttritionDetail(employeeId),
  });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const e = data?.employee;
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button type="button" aria-label="Close" className="absolute inset-0 bg-[#38455D]/30" onClick={onClose} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label="Attrition risk detail"
        className="relative flex h-full w-full max-w-md flex-col overflow-y-auto bg-white shadow-hrmSide"
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#E8EAEF] p-5">
          <div>
            <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Attrition risk</div>
            <h2 className="mt-1 text-lg font-extrabold text-[#38455D]">{e?.full_name ?? "…"}</h2>
            {e && (
              <div className="text-xs font-semibold text-[#64728C]">
                {e.employee_code} · {e.position_title} · {e.department_name}
              </div>
            )}
          </div>
          <button type="button" onClick={onClose} className="rounded-full p-1.5 text-[#64728C] hover:bg-[#F6F5FB]" aria-label="Close panel">
            <X className="h-4 w-4" />
          </button>
        </div>

        {isLoading && <div className="p-6 text-sm font-semibold text-[#64728C]">Loading…</div>}
        {error && <div className="p-6 text-sm font-bold text-[#B91C1C]">{(error as Error).message}</div>}
        {data && e && (
          <div className="space-y-5 p-5">
            <div className="flex items-center gap-4 rounded-2xl p-4" style={{ background: LEVEL[e.level].bg }}>
              <div className="text-3xl font-extrabold tabular-nums" style={{ color: LEVEL[e.level].text }}>
                {Math.round(e.score * 100)}%
              </div>
              <div>
                <LevelBadge level={e.level} />
                <div className="mt-1 text-[11px] font-semibold text-[#64728C]">
                  Risk score {e.score.toFixed(2)} · {LEVEL[e.level].range}
                </div>
              </div>
            </div>

            <section>
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Why (from the model)</h3>
              {e.reasons.length === 0 ? (
                <p className="mt-2 text-xs font-semibold text-[#9AA5B8]">No strong risk drivers.</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {e.reasons.map((r) => (
                    <li key={r.key} className="rounded-2xl border border-[#E8EAEF] p-3">
                      <div className="text-xs font-extrabold text-[#38455D]">{r.label}</div>
                      <div className="mt-1 flex items-start gap-1.5 text-[11px] font-bold text-[#4E8A12]">
                        <Lightbulb className="mt-px h-3.5 w-3.5 shrink-0" />
                        Suggested: {r.action}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section>
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Warning signals (not in score)</h3>
              {e.signals.length === 0 ? (
                <p className="mt-2 text-xs font-semibold text-[#9AA5B8]">None.</p>
              ) : (
                <ul className="mt-2 space-y-2">
                  {e.signals.map((s) => (
                    <li key={s.key} className="rounded-2xl border border-[#FDE68A] bg-[#FFFBEB] p-3">
                      <div className="flex items-start gap-1.5 text-xs font-extrabold text-[#92400E]">
                        <AlertTriangle className="mt-px h-3.5 w-3.5 shrink-0" />
                        {s.label}
                      </div>
                      <div className="mt-1 flex items-start gap-1.5 text-[11px] font-bold text-[#4E8A12]">
                        <Lightbulb className="mt-px h-3.5 w-3.5 shrink-0" />
                        Suggested: {s.action}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section>
              <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Compared with current staff</h3>
              <table className="mt-2 w-full text-xs">
                <thead className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#9AA5B8]">
                  <tr>
                    <th className="py-1.5 text-left">Factor</th>
                    <th className="py-1.5 text-right">This person</th>
                    <th className="py-1.5 text-right">Average</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8EAEF]">
                  {data.features.map((f) => (
                    <tr key={f.label}>
                      <td className="py-2 font-semibold text-[#64728C]">{f.label}</td>
                      <td className="py-2 text-right font-extrabold text-[#38455D]">{f.value}</td>
                      <td className="py-2 text-right font-semibold text-[#64728C]">{f.company_average}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            <Disclaimer text={data.disclaimer} />
          </div>
        )}
      </aside>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Model info
// ---------------------------------------------------------------------------

function ModelInfoBox({ model }: { model: ModelInfo }) {
  return (
    <div className="hrm-card p-6">
      <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
        <BrainCircuit className="h-4 w-4 text-[#FF7B1D]" />
        About the model
      </h2>
      <div className="mt-4 grid grid-cols-1 gap-6 text-xs lg:grid-cols-3">
        <div className="space-y-1.5 font-semibold text-[#64728C]">
          <div className="font-extrabold text-[#38455D]">Training data</div>
          <p>
            Logistic regression with balanced class weights, trained on {model.n_samples} employees:{" "}
            <b className="text-[#38455D]">{model.n_leavers} voluntary leavers</b> and {model.n_stayers} current employees.
          </p>
          <p>
            {model.n_excluded} people were left out. {model.excluded_reason}
          </p>
          <p>Leavers are measured at their leaving date and current staff as of today, so the model never sees the future.</p>
          <p>
            Trained {fmtDateTime(model.trained_at)} by {model.trained_by}.
          </p>
        </div>
        <div className="space-y-1.5 font-semibold text-[#64728C]">
          <div className="font-extrabold text-[#38455D]">How good is it? ({model.folds}-fold cross-validation)</div>
          <p>
            ROC-AUC <b className="text-[#38455D]">{fmtMetric(model.roc_auc)}</b> (per fold:{" "}
            {model.roc_auc_folds.map((v) => v.toFixed(2)).join(", ")}). 0.5 is guessing, 1.0 is perfect.
          </p>
          <table className="w-full">
            <thead className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#9AA5B8]">
              <tr>
                <th className="py-1 text-left">Cutoff</th>
                <th className="py-1 text-right">Recall</th>
                <th className="py-1 text-right">Precision</th>
                <th className="py-1 text-right">Flagged</th>
              </tr>
            </thead>
            <tbody>
              {model.at_thresholds.map((t) => (
                <tr key={t.threshold}>
                  <td className="py-1">{t.threshold.toFixed(1)}</td>
                  <td className="py-1 text-right font-extrabold text-[#38455D]">{fmtMetric(t.recall)}</td>
                  <td className="py-1 text-right font-extrabold text-[#38455D]">{fmtMetric(t.precision)}</td>
                  <td className="py-1 text-right">{t.flagged}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>Recall: share of real leavers the model caught. Precision: share of flagged people who really left.</p>
        </div>
        <div className="space-y-1.5 font-semibold text-[#64728C]">
          <div className="font-extrabold text-[#38455D]">Limits</div>
          <ul className="list-disc space-y-1 pl-4">
            {model.caveats.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <div className="pt-1 font-extrabold text-[#38455D]">Not in the model</div>
          <ul className="list-disc space-y-1 pl-4">
            {model.not_in_model.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
