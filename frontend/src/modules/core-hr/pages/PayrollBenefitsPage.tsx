import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Calculator,
  CreditCard,
  Download,
  FileSpreadsheet,
  HeartPulse,
  Play,
  Plus,
  Receipt,
  X,
} from "lucide-react";
import { coreHrApi } from "../api";
import { PayslipModal } from "../components/PayslipModal";
import { formatCurrency, StatusBadge } from "../components/StatusBadge";
import { useFlashMessages } from "../components/useFlashMessages";
import type { PayrollRecordItem, PayrollRunResult } from "../types";

type PayrollTab = "run" | "register" | "benefits" | "statutory";

export function PayrollBenefitsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<PayrollTab>("run");
  const { feedback, errorMsg, setFeedback, setErrorMsg } = useFlashMessages();
  const [selectedPayslip, setSelectedPayslip] = useState<PayrollRecordItem | null>(null);

  // Payroll Run state (defaults to the current month)
  const [runPeriod, setRunPeriod] = useState(() => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
  });
  const [bonusPct, setBonusPct] = useState("0");
  const [previewResult, setPreviewResult] = useState<PayrollRunResult | null>(null);
  const [showAllPreview, setShowAllPreview] = useState(false);

  const { data: periods = [] } = useQuery({
    queryKey: ["core-hr", "payroll-periods"],
    queryFn: () => coreHrApi.listPayrollPeriods(),
  });
  const [selectedPeriod, setSelectedPeriod] = useState<string>("2026-11");
  const activePeriod = periods.includes(selectedPeriod)
    ? selectedPeriod
    : (periods[0] ?? "2026-11");

  const { data: records = [] } = useQuery({
    queryKey: ["core-hr", "payroll-records", activePeriod],
    queryFn: () => coreHrApi.listPayrollRecords({ pay_period: activePeriod }),
    enabled: tab === "register",
  });

  const { data: statutory } = useQuery({
    queryKey: ["core-hr", "statutory-report", activePeriod],
    queryFn: () => coreHrApi.getStatutoryReport(activePeriod),
    enabled: tab === "statutory" && Boolean(activePeriod),
  });

  const { data: benefitPlans = [] } = useQuery({
    queryKey: ["core-hr", "benefit-plans"],
    queryFn: () => coreHrApi.listBenefitPlans(),
    enabled: tab === "benefits",
  });
  const { data: enrollments = [] } = useQuery({
    queryKey: ["core-hr", "benefit-enrollments-admin"],
    queryFn: () => coreHrApi.listBenefitEnrollments(),
    enabled: tab === "benefits",
  });
  const { data: activeEmployees } = useQuery({
    queryKey: ["core-hr", "employees", "benefits-lookup"],
    queryFn: () => coreHrApi.listEmployees({ status: "ACTIVE", limit: 200 }),
    enabled: tab === "benefits",
  });

  const [enrollForm, setEnrollForm] = useState({
    employee_id: "",
    benefit_plan_id: "",
    coverage_tier: "EMPLOYEE_ONLY",
  });
  const adminEnrollMut = useMutation({
    mutationFn: () =>
      coreHrApi.enrollBenefit({
        employee_id: Number(enrollForm.employee_id),
        benefit_plan_id: Number(enrollForm.benefit_plan_id),
        coverage_tier: enrollForm.coverage_tier,
      }),
    onSuccess: () => {
      setFeedback("Employee enrolled in benefit plan.");
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });
  const adminCancelBenMut = useMutation({
    mutationFn: (id: number) => coreHrApi.cancelBenefit(id),
    onSuccess: () => {
      setFeedback("Benefit enrollment cancelled.");
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // New Benefit Plan form
  const [planForm, setPlanForm] = useState({
    code: "",
    name: "",
    category: "WELLNESS",
    employer_monthly_cost: "100",
    employee_monthly_cost: "25",
    description: "",
  });
  const createPlanMut = useMutation({
    mutationFn: () =>
      coreHrApi.createBenefitPlan({
        code: planForm.code,
        name: planForm.name,
        category: planForm.category,
        employer_monthly_cost: Number(planForm.employer_monthly_cost),
        employee_monthly_cost: Number(planForm.employee_monthly_cost),
        description: planForm.description || null,
      }),
    onSuccess: () => {
      setFeedback("Benefit plan added to catalog.");
      setErrorMsg(null);
      setPlanForm({
        code: "",
        name: "",
        category: "WELLNESS",
        employer_monthly_cost: "100",
        employee_monthly_cost: "25",
        description: "",
      });
      void qc.invalidateQueries({ queryKey: ["core-hr", "benefit-plans"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const runPayrollMut = useMutation({
    mutationFn: (dryRun: boolean) =>
      coreHrApi.runPayroll({
        pay_period: runPeriod,
        default_bonus_pct: Number(bonusPct) || 0,
        dry_run: dryRun,
        finalize: true,
      }),
    onSuccess: (res) => {
      setPreviewResult(res);
      setErrorMsg(null);
      if (res.dry_run) {
        setFeedback(`Dry-run preview calculated for ${res.pay_period} (${res.employee_count} employees).`);
      } else {
        setFeedback(`Payroll ${res.pay_period} finalized & disbursed (${res.employee_count} payslips).`);
        setSelectedPeriod(res.pay_period);
        void qc.invalidateQueries({ queryKey: ["core-hr"] });
      }
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  function handleCreatePlan(e: FormEvent) {
    e.preventDefault();
    createPlanMut.mutate();
  }

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <CreditCard className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">
                Payroll &amp; Benefits Administration
              </h1>
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Run monthly payroll calculations (base, 1.5x overtime, bonuses, progressive tax,
              social security, benefits), manage benefit plans, and export statutory reports.
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2 border-t border-[#E8EAEF] pt-4">
          {[
            { key: "run" as PayrollTab, label: "Run Monthly Payroll", icon: Calculator },
            { key: "register" as PayrollTab, label: "Payroll Register & Payslips", icon: Receipt },
            { key: "benefits" as PayrollTab, label: "Benefits Administration", icon: HeartPulse },
            { key: "statutory" as PayrollTab, label: "Statutory Tax Reporting", icon: FileSpreadsheet },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-extrabold transition ${
                  tab === t.key
                    ? "bg-[#FF7B1D] text-white"
                    : "bg-[#F6F5FB] text-[#64728C] hover:text-[#38455D]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {feedback && (
        <div className="flex items-center justify-between rounded-2xl bg-[#F1F9E8] px-4 py-3 text-xs font-bold text-[#5B9814]">
          <span>{feedback}</span>
          <button type="button" onClick={() => setFeedback(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center justify-between rounded-2xl bg-[#FFF3E8] px-4 py-3 text-xs font-bold text-[#D9430E]">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* TAB 1: Monthly Payroll Calculator */}
      {tab === "run" && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">
              Execute Monthly Payroll Cycle
            </h2>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Preview calculates base salary + 1.5x logged overtime + bonus minus progressive
              income tax, 6.2% social security, and active benefit enrollments without writing to
              the database.
            </p>
            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Pay Period (YYYY-MM)
                </label>
                <input
                  value={runPeriod}
                  onChange={(e) => setRunPeriod(e.target.value)}
                  placeholder="2026-12"
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Company Bonus % (Optional)
                </label>
                <input
                  type="number"
                  min={0}
                  max={50}
                  step={0.5}
                  value={bonusPct}
                  onChange={(e) => setBonusPct(e.target.value)}
                  className="hrm-input text-xs"
                />
              </div>
              <div className="flex items-end">
                <button
                  type="button"
                  onClick={() => runPayrollMut.mutate(true)}
                  disabled={runPayrollMut.isPending}
                  className="hrm-btn-secondary w-full py-2.5 text-xs"
                >
                  <Calculator className="h-3.5 w-3.5" />
                  Preview Dry-Run
                </button>
              </div>
              <div className="flex items-end">
                <button
                  type="button"
                  onClick={() => {
                    if (
                      window.confirm(
                        `Finalize and disburse payroll for ${runPeriod}? This writes PAID payslips for every active employee and cannot be undone or re-run for this period.`
                      )
                    ) {
                      runPayrollMut.mutate(false);
                    }
                  }}
                  disabled={runPayrollMut.isPending}
                  className="hrm-btn-main w-full py-2.5 text-xs"
                >
                  <Play className="h-3.5 w-3.5" />
                  Finalize &amp; Disburse
                </button>
              </div>
            </div>
          </div>

          {previewResult && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <div className="hrm-card p-4">
                  <div className="text-[11px] font-bold text-[#64728C]">Gross Payroll</div>
                  <div className="mt-1 text-xl font-extrabold text-[#38455D]">
                    {formatCurrency(previewResult.total_gross_pay)}
                  </div>
                </div>
                <div className="hrm-card p-4">
                  <div className="text-[11px] font-bold text-[#64728C]">Income Tax + SS</div>
                  <div className="mt-1 text-xl font-extrabold text-[#D9430E]">
                    {formatCurrency(
                      previewResult.total_tax_withheld + previewResult.total_social_security
                    )}
                  </div>
                </div>
                <div className="hrm-card p-4">
                  <div className="text-[11px] font-bold text-[#64728C]">Employer Benefits</div>
                  <div className="mt-1 text-xl font-extrabold text-[#FF7B1D]">
                    {formatCurrency(previewResult.total_employer_benefit_cost)}
                  </div>
                </div>
                <div className="hrm-card p-4">
                  <div className="text-[11px] font-bold text-[#64728C]">Total Net Disbursed</div>
                  <div className="mt-1 text-xl font-extrabold text-[#5B9814]">
                    {formatCurrency(previewResult.total_net_pay)}
                  </div>
                </div>
              </div>

              <div className="hrm-card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E8EAEF] px-5 py-3 text-xs font-bold text-[#64728C]">
                  <span>
                    Showing{" "}
                    {showAllPreview
                      ? previewResult.records.length
                      : Math.min(25, previewResult.records.length)}{" "}
                    of {previewResult.records.length} calculated payslips
                  </span>
                  {previewResult.records.length > 25 && (
                    <button
                      type="button"
                      onClick={() => setShowAllPreview((v) => !v)}
                      className="font-extrabold text-[#FF7B1D] hover:underline"
                    >
                      {showAllPreview ? "Show First 25" : `Show All (${previewResult.records.length})`}
                    </button>
                  )}
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                      <tr>
                        <th className="px-4 py-3">Employee</th>
                        <th className="px-3 py-3">Base</th>
                        <th className="px-3 py-3">OT + Bonus</th>
                        <th className="px-3 py-3">Tax &amp; SS</th>
                        <th className="px-3 py-3">Benefits</th>
                        <th className="px-3 py-3">Net Pay</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E8EAEF]">
                      {(showAllPreview
                        ? previewResult.records
                        : previewResult.records.slice(0, 25)
                      ).map((r) => (
                        <tr key={r.employee_id} className="hover:bg-[#FFF9F4]">
                          <td className="px-4 py-2.5 font-bold text-[#38455D]">
                            {r.employee_name} ({r.department_name})
                          </td>
                          <td className="px-3 py-2.5">{formatCurrency(r.base_pay)}</td>
                          <td className="px-3 py-2.5">
                            {formatCurrency(r.overtime_pay + r.bonus)}
                          </td>
                          <td className="px-3 py-2.5 text-[#D9430E]">
                            -{formatCurrency(r.tax_withheld + r.social_security)}
                          </td>
                          <td className="px-3 py-2.5 text-[#D9430E]">
                            -{formatCurrency(r.benefit_deductions)}
                          </td>
                          <td className="px-3 py-2.5 font-extrabold text-[#5B9814]">
                            {formatCurrency(r.net_pay)}
                          </td>
                          <td className="px-4 py-2.5">
                            <StatusBadge value={r.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: Payroll Register */}
      {tab === "register" && (
        <div className="hrm-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8EAEF] p-5">
            <h2 className="text-sm font-extrabold text-[#38455D]">
              Payroll Register ({records.length} payslips)
            </h2>
            <select
              value={activePeriod}
              onChange={(e) => setSelectedPeriod(e.target.value)}
              className="hrm-input w-44 text-xs"
            >
              {periods.map((p) => (
                <option key={p} value={p}>
                  Period {p}
                </option>
              ))}
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                <tr>
                  <th className="px-5 py-3">Employee</th>
                  <th className="px-4 py-3">Gross</th>
                  <th className="px-4 py-3">Deductions</th>
                  <th className="px-4 py-3">Net Pay</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Payslip</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAEF]">
                {records.map((rec) => (
                  <tr key={rec.id ?? rec.employee_id} className="hover:bg-[#FFF9F4]">
                    <td className="px-5 py-3 font-extrabold text-[#38455D]">
                      {rec.employee_name}
                      <div className="text-[11px] font-semibold text-[#64728C]">
                        {rec.employee_code} · {rec.department_name}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-bold">{formatCurrency(rec.gross_pay)}</td>
                    <td className="px-4 py-3 text-[#D9430E]">-{formatCurrency(rec.deductions)}</td>
                    <td className="px-4 py-3 font-extrabold text-[#5B9814]">
                      {formatCurrency(rec.net_pay)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={rec.status} />
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedPayslip(rec)}
                        className="rounded-full bg-[#FFF3E8] px-3 py-1 text-[11px] font-extrabold text-[#FF7B1D] hover:bg-[#FF7B1D] hover:text-white"
                      >
                        View Payslip
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: Benefits Administration */}
      {tab === "benefits" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {benefitPlans.map((bp) => (
              <div key={bp.id} className="hrm-card p-5">
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-[#FFF3E8] px-2.5 py-0.5 font-mono text-[11px] font-extrabold text-[#FF7B1D]">
                    {bp.code}
                  </span>
                  <StatusBadge value={bp.category} />
                </div>
                <h3 className="mt-2.5 text-sm font-extrabold text-[#38455D]">{bp.name}</h3>
                <p className="mt-1 text-xs font-semibold text-[#64728C]">{bp.description}</p>
                <div className="mt-4 grid grid-cols-2 gap-2 rounded-2xl bg-[#F6F5FB] p-3 text-xs">
                  <div>
                    <div className="text-[10px] font-bold text-[#64728C]">Employer / mo</div>
                    <div className="font-extrabold text-[#5B9814]">
                      {formatCurrency(bp.employer_monthly_cost)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] font-bold text-[#64728C]">Employee / mo</div>
                    <div className="font-extrabold text-[#38455D]">
                      {formatCurrency(bp.employee_monthly_cost)}
                    </div>
                  </div>
                </div>
                <div className="mt-3 text-[11px] font-bold text-[#64728C]">
                  Active Enrollments: <span className="text-[#38455D]">{bp.enrolled_count}</span>
                </div>
              </div>
            ))}
          </div>

          <form
            onSubmit={handleCreatePlan}
            className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-3"
          >
            <div className="col-span-full text-sm font-extrabold text-[#38455D]">
              Add New Benefit Plan
            </div>
            <input
              required
              placeholder="Code (e.g. COMMUTE-100)"
              value={planForm.code}
              onChange={(e) => setPlanForm({ ...planForm, code: e.target.value })}
              className="hrm-input text-xs"
            />
            <input
              required
              placeholder="Plan Name"
              value={planForm.name}
              onChange={(e) => setPlanForm({ ...planForm, name: e.target.value })}
              className="hrm-input text-xs"
            />
            <select
              value={planForm.category}
              onChange={(e) => setPlanForm({ ...planForm, category: e.target.value })}
              className="hrm-input text-xs"
            >
              <option value="HEALTH">Health</option>
              <option value="DENTAL">Dental</option>
              <option value="RETIREMENT">Retirement</option>
              <option value="WELLNESS">Wellness</option>
              <option value="LEARNING">Learning</option>
            </select>
            <input
              type="number"
              min={0}
              placeholder="Employer Monthly Cost"
              value={planForm.employer_monthly_cost}
              onChange={(e) =>
                setPlanForm({ ...planForm, employer_monthly_cost: e.target.value })
              }
              className="hrm-input text-xs"
            />
            <input
              type="number"
              min={0}
              placeholder="Employee Monthly Cost"
              value={planForm.employee_monthly_cost}
              onChange={(e) =>
                setPlanForm({ ...planForm, employee_monthly_cost: e.target.value })
              }
              className="hrm-input text-xs"
            />
            <button type="submit" className="hrm-btn-main py-2 text-xs">
              <Plus className="h-3.5 w-3.5" />
              Create Plan
            </button>
          </form>

          {/* HR Admin Employee Enrollment Manager */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              adminEnrollMut.mutate();
            }}
            className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-4"
          >
            <div className="col-span-full text-sm font-extrabold text-[#38455D]">
              Enroll Employee in Benefit Plan
            </div>
            <select
              required
              value={enrollForm.employee_id}
              onChange={(e) => setEnrollForm({ ...enrollForm, employee_id: e.target.value })}
              className="hrm-input text-xs"
            >
              <option value="">Select Employee...</option>
              {(activeEmployees?.items ?? []).map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name} ({emp.employee_code})
                </option>
              ))}
            </select>
            <select
              required
              value={enrollForm.benefit_plan_id}
              onChange={(e) => setEnrollForm({ ...enrollForm, benefit_plan_id: e.target.value })}
              className="hrm-input text-xs"
            >
              <option value="">Select Plan...</option>
              {benefitPlans
                .filter((p) => p.is_active)
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code})
                  </option>
                ))}
            </select>
            <select
              value={enrollForm.coverage_tier}
              onChange={(e) => setEnrollForm({ ...enrollForm, coverage_tier: e.target.value })}
              className="hrm-input text-xs"
            >
              <option value="EMPLOYEE_ONLY">Employee Only</option>
              <option value="EMPLOYEE_SPOUSE">Employee + Spouse</option>
              <option value="FAMILY">Family</option>
            </select>
            <button
              type="submit"
              disabled={adminEnrollMut.isPending}
              className="hrm-btn-secondary py-2 text-xs"
            >
              <Plus className="h-3.5 w-3.5" />
              Enroll Employee
            </button>
          </form>

          <div className="hrm-card overflow-hidden">
            <div className="border-b border-[#E8EAEF] px-5 py-3.5 text-sm font-extrabold text-[#38455D]">
              Active Employee Benefit Enrollments ({enrollments.length})
            </div>
            <div className="max-h-72 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                  <tr>
                    <th className="px-5 py-3">Employee</th>
                    <th className="px-4 py-3">Plan</th>
                    <th className="px-4 py-3">Tier</th>
                    <th className="px-4 py-3">Monthly Cost (Emp / Employer)</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8EAEF]">
                  {enrollments.slice(0, 40).map((eb) => (
                    <tr key={eb.id} className="hover:bg-[#FFF9F4]">
                      <td className="px-5 py-2.5 font-bold text-[#38455D]">{eb.employee_name}</td>
                      <td className="px-4 py-2.5">
                        {eb.plan_name}{" "}
                        <span className="font-mono text-[11px] text-[#64728C]">
                          ({eb.plan_code})
                        </span>
                      </td>
                      <td className="px-4 py-2.5">
                        <StatusBadge value={eb.coverage_tier} />
                      </td>
                      <td className="px-4 py-2.5 font-semibold text-[#64728C]">
                        {formatCurrency(eb.employee_monthly_cost)} /{" "}
                        {formatCurrency(eb.employer_monthly_cost)}
                      </td>
                      <td className="px-5 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => {
                            if (
                              window.confirm(
                                `Cancel ${eb.employee_name}'s ${eb.plan_name} enrollment?`
                              )
                            ) {
                              adminCancelBenMut.mutate(eb.id);
                            }
                          }}
                          className="rounded-full bg-[#FEE2E2] px-2.5 py-0.5 text-[11px] font-bold text-[#B91C1C]"
                        >
                          Cancel
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: Statutory Tax & Payroll Report */}
      {tab === "statutory" && (
        <div className="hrm-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E8EAEF] p-5">
            <div>
              <h2 className="text-sm font-extrabold text-[#38455D]">
                Statutory Payroll &amp; Tax Withholding Report
              </h2>
              <p className="text-xs font-semibold text-[#64728C]">
                Department-level compliance summary for tax, social security, and benefit filings.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <select
                value={activePeriod}
                onChange={(e) => setSelectedPeriod(e.target.value)}
                className="hrm-input w-40 text-xs"
              >
                {periods.map((p) => (
                  <option key={p} value={p}>
                    Period {p}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => void coreHrApi.downloadStatutoryCsv(activePeriod)}
                className="hrm-btn-main py-2 text-xs"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
            </div>
          </div>

          {statutory && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                  <tr>
                    <th className="px-5 py-3">Department</th>
                    <th className="px-3 py-3">Headcount</th>
                    <th className="px-3 py-3">Gross Payroll</th>
                    <th className="px-3 py-3">Income Tax</th>
                    <th className="px-3 py-3">Social Security</th>
                    <th className="px-3 py-3">Emp Benefits</th>
                    <th className="px-3 py-3">Employer Benefits</th>
                    <th className="px-5 py-3">Net Disbursed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8EAEF]">
                  {statutory.departments.map((d) => (
                    <tr key={d.department_id}>
                      <td className="px-5 py-3 font-extrabold text-[#38455D]">
                        {d.department_name}
                      </td>
                      <td className="px-3 py-3 font-bold">{d.employee_count}</td>
                      <td className="px-3 py-3">{formatCurrency(d.total_gross)}</td>
                      <td className="px-3 py-3 text-[#D9430E]">{formatCurrency(d.total_tax)}</td>
                      <td className="px-3 py-3 text-[#D9430E]">
                        {formatCurrency(d.total_social_security)}
                      </td>
                      <td className="px-3 py-3">{formatCurrency(d.total_benefit_deductions)}</td>
                      <td className="px-3 py-3 text-[#FF7B1D]">
                        {formatCurrency(d.total_employer_benefits)}
                      </td>
                      <td className="px-5 py-3 font-extrabold text-[#5B9814]">
                        {formatCurrency(d.total_net)}
                      </td>
                    </tr>
                  ))}
                  <tr className="bg-[#F6F5FB] font-extrabold text-[#38455D]">
                    <td className="px-5 py-3.5">ENTERPRISE TOTAL</td>
                    <td className="px-3 py-3.5">{statutory.employee_count}</td>
                    <td className="px-3 py-3.5">{formatCurrency(statutory.total_gross_payroll)}</td>
                    <td className="px-3 py-3.5 text-[#D9430E]">
                      {formatCurrency(statutory.total_income_tax_withheld)}
                    </td>
                    <td className="px-3 py-3.5 text-[#D9430E]">
                      {formatCurrency(statutory.total_social_security)}
                    </td>
                    <td className="px-3 py-3.5">
                      {formatCurrency(statutory.total_employee_benefits)}
                    </td>
                    <td className="px-3 py-3.5 text-[#FF7B1D]">
                      {formatCurrency(statutory.total_employer_benefits)}
                    </td>
                    <td className="px-5 py-3.5 text-[#5B9814]">
                      {formatCurrency(statutory.total_net_disbursed)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <PayslipModal record={selectedPayslip} onClose={() => setSelectedPayslip(null)} />
    </div>
  );
}
