import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Briefcase,
  Building2,
  ChevronDown,
  ChevronRight,
  Edit3,
  GitBranch,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { formatCurrency, StatusBadge } from "../components/StatusBadge";
import type {
  DepartmentItem,
  OrgChartDepartmentNode,
  OrgChartEmployeeNode,
  PositionItem,
} from "../types";

type OrgTab = "chart" | "departments" | "positions";

function ReportingNode({ node, depth = 0 }: { node: OrgChartEmployeeNode; depth?: number }) {
  const [expanded, setExpanded] = useState(depth < 1);
  const hasChildren = node.children.length > 0;

  return (
    <div className={depth > 0 ? "ml-5 border-l-2 border-[#FFF3E8] pl-4" : ""}>
      <div className="my-2 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E8EAEF] bg-white px-4 py-3 text-xs shadow-sm">
        <div className="flex items-center gap-2.5">
          {hasChildren ? (
            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              className="flex h-6 w-6 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]"
            >
              {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
            </button>
          ) : (
            <span className="h-2.5 w-2.5 rounded-full bg-[#76BC21]" />
          )}
          <div>
            <Link
              to={`/core-hr/employees/${node.id}`}
              className="font-extrabold text-[#38455D] hover:text-[#FF7B1D]"
            >
              {node.full_name}
            </Link>
            <div className="text-[11px] font-semibold text-[#64728C]">
              {node.position_title} · {node.department_name} · {node.employee_code}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge value={node.work_arrangement} />
          {hasChildren && (
            <span className="rounded-full bg-[#F6F5FB] px-2.5 py-0.5 text-[11px] font-bold text-[#64728C]">
              {node.direct_report_count} reports
            </span>
          )}
        </div>
      </div>

      {expanded && hasChildren && (
        <div>
          {node.children.map((child) => (
            <ReportingNode key={child.id} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

function DepartmentTreeNode({ node, depth = 0 }: { node: OrgChartDepartmentNode; depth?: number }) {
  const fillPct =
    node.approved_headcount > 0
      ? Math.min(100, Math.round((node.active_headcount / node.approved_headcount) * 100))
      : 0;

  return (
    <div className={depth > 0 ? "ml-6 border-l-2 border-[#E8EAEF] pl-4" : ""}>
      <div className="my-2.5 rounded-2xl border border-[#E8EAEF] bg-white p-4 text-xs shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="rounded-full bg-[#FFF3E8] px-2.5 py-0.5 font-mono text-[11px] font-extrabold text-[#FF7B1D]">
              {node.code}
            </span>
            <span className="text-sm font-extrabold text-[#38455D]">{node.name}</span>
          </div>
          <div className="flex items-center gap-3 text-[11px] font-bold text-[#64728C]">
            <span>Head: {node.head_employee_name ?? "Unassigned"}</span>
            <span>
              HC: {node.active_headcount}/{node.approved_headcount} ({fillPct}%)
            </span>
            {node.annual_budget !== null && (
              <span className="text-[#5B9814]">Budget: {formatCurrency(node.annual_budget)}</span>
            )}
          </div>
        </div>
      </div>
      {node.children.map((c) => (
        <DepartmentTreeNode key={c.id} node={c} depth={depth + 1} />
      ))}
    </div>
  );
}

const EMPTY_DEPT_FORM = {
  code: "",
  name: "",
  description: "",
  annual_budget: "750000",
  parent_department_id: "",
  head_employee_id: "",
};

export function OrganizationPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "HR_ADMIN";
  const qc = useQueryClient();

  const [tab, setTab] = useState<OrgTab>("chart");
  const [chartMode, setChartMode] = useState<"reporting" | "department">("reporting");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: orgChart } = useQuery({
    queryKey: ["core-hr", "org-chart"],
    queryFn: () => coreHrApi.getOrgChart(),
  });
  const { data: departments = [] } = useQuery({
    queryKey: ["core-hr", "departments"],
    queryFn: () => coreHrApi.listDepartments(),
  });
  const { data: positions = [] } = useQuery({
    queryKey: ["core-hr", "positions"],
    queryFn: () => coreHrApi.listPositions(),
  });

  // Department creation / edit form
  const [showDeptModal, setShowDeptModal] = useState(false);
  const [editingDeptId, setEditingDeptId] = useState<number | null>(null);
  const [deptForm, setDeptForm] = useState(EMPTY_DEPT_FORM);
  const { data: headLookup } = useQuery({
    queryKey: ["core-hr", "employees", "dept-head-lookup"],
    queryFn: () => coreHrApi.listEmployees({ status: "ACTIVE", limit: 200 }),
    enabled: isHrAdmin && showDeptModal,
  });
  // Prefer people already in the department being edited; list everyone for a new department.
  const headCandidates = (headLookup?.items ?? []).filter(
    (emp) =>
      editingDeptId === null ||
      emp.department_id === editingDeptId ||
      String(emp.id) === deptForm.head_employee_id
  );
  const saveDeptMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      editingDeptId
        ? coreHrApi.updateDepartment(editingDeptId, payload)
        : coreHrApi.createDepartment(payload),
    onSuccess: () => {
      setShowDeptModal(false);
      setEditingDeptId(null);
      setDeptForm(EMPTY_DEPT_FORM);
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });
  const delDeptMut = useMutation({
    mutationFn: (id: number) => coreHrApi.deleteDepartment(id),
    onSuccess: () => {
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Position creation / edit form
  const [showPosModal, setShowPosModal] = useState(false);
  const [editingPosId, setEditingPosId] = useState<number | null>(null);
  const [posForm, setPosForm] = useState({
    code: "",
    title: "",
    department_id: "",
    level: "MID",
    min_salary: "85000",
    max_salary: "115000",
    approved_headcount: "3",
    is_critical_role: false,
  });
  const savePosMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      editingPosId
        ? coreHrApi.updatePosition(editingPosId, payload)
        : coreHrApi.createPosition(payload),
    onSuccess: () => {
      setShowPosModal(false);
      setEditingPosId(null);
      setPosForm({
        code: "",
        title: "",
        department_id: "",
        level: "MID",
        min_salary: "85000",
        max_salary: "115000",
        approved_headcount: "3",
        is_critical_role: false,
      });
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });
  const delPosMut = useMutation({
    mutationFn: (id: number) => coreHrApi.deletePosition(id),
    onSuccess: () => {
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  function openEditDept(d: DepartmentItem) {
    setEditingDeptId(d.id);
    setDeptForm({
      code: d.code,
      name: d.name,
      description: d.description ?? "",
      annual_budget: String(d.annual_budget ?? 0),
      parent_department_id: d.parent_department_id ? String(d.parent_department_id) : "",
      head_employee_id: d.head_employee_id ? String(d.head_employee_id) : "",
    });
    setErrorMsg(null);
    setShowDeptModal(true);
  }

  function openEditPos(p: PositionItem) {
    setEditingPosId(p.id);
    setPosForm({
      code: p.code,
      title: p.title,
      department_id: String(p.department_id),
      level: p.level,
      min_salary: String(p.min_salary ?? 85000),
      max_salary: String(p.max_salary ?? 115000),
      approved_headcount: String(p.approved_headcount),
      is_critical_role: p.is_critical_role,
    });
    setShowPosModal(true);
  }

  function handleCreateDept(e: FormEvent) {
    e.preventDefault();
    saveDeptMut.mutate({
      code: deptForm.code,
      name: deptForm.name,
      description: deptForm.description || null,
      annual_budget: Number(deptForm.annual_budget),
      parent_department_id: deptForm.parent_department_id
        ? Number(deptForm.parent_department_id)
        : null,
      head_employee_id: deptForm.head_employee_id ? Number(deptForm.head_employee_id) : null,
    });
  }

  function handleCreatePos(e: FormEvent) {
    e.preventDefault();
    savePosMut.mutate({
      code: posForm.code,
      title: posForm.title,
      department_id: Number(posForm.department_id),
      level: posForm.level,
      min_salary: Number(posForm.min_salary),
      max_salary: Number(posForm.max_salary),
      approved_headcount: Number(posForm.approved_headcount),
      is_critical_role: posForm.is_critical_role,
    });
  }

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Building2 className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">
                Organization &amp; Position Management
              </h1>
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Manage organizational hierarchies, reporting trees, job positions, and headcount
              structures.
            </p>
          </div>
          {isHrAdmin && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  setEditingDeptId(null);
                  setDeptForm(EMPTY_DEPT_FORM);
                  setErrorMsg(null);
                  setShowDeptModal(true);
                }}
                className="hrm-btn-secondary py-2 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                New Department
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditingPosId(null);
                  setPosForm({
                    code: "",
                    title: "",
                    department_id: "",
                    level: "MID",
                    min_salary: "85000",
                    max_salary: "115000",
                    approved_headcount: "3",
                    is_critical_role: false,
                  });
                  setShowPosModal(true);
                }}
                className="hrm-btn-main py-2 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                New Position
              </button>
            </div>
          )}
        </div>

        <div className="mt-5 flex flex-wrap gap-2 border-t border-[#E8EAEF] pt-4">
          {[
            { key: "chart" as OrgTab, label: "Interactive Org Chart", icon: GitBranch },
            { key: "departments" as OrgTab, label: `Departments (${departments.length})`, icon: Building2 },
            { key: "positions" as OrgTab, label: `Job Positions (${positions.length})`, icon: Briefcase },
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

      {errorMsg && (
        <div className="flex items-center justify-between rounded-2xl bg-[#FFF3E8] px-4 py-3 text-xs font-bold text-[#D9430E]">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* TAB 1: Interactive Org Chart */}
      {tab === "chart" && (
        <div className="hrm-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs font-bold text-[#64728C]">
              <Users className="h-4 w-4 text-[#FF7B1D]" />
              <span>
                {orgChart?.total_active_employees ?? 0} active employees across{" "}
                {orgChart?.total_departments ?? 0} departments (
                {orgChart?.total_approved_headcount ?? 0} approved seats)
              </span>
            </div>
            <div className="flex rounded-full bg-[#F6F5FB] p-1 text-xs font-bold">
              <button
                type="button"
                onClick={() => setChartMode("reporting")}
                className={`rounded-full px-3.5 py-1 transition ${
                  chartMode === "reporting" ? "bg-white text-[#FF7B1D] shadow-sm" : "text-[#64728C]"
                }`}
              >
                Reporting Hierarchy
              </button>
              <button
                type="button"
                onClick={() => setChartMode("department")}
                className={`rounded-full px-3.5 py-1 transition ${
                  chartMode === "department" ? "bg-white text-[#FF7B1D] shadow-sm" : "text-[#64728C]"
                }`}
              >
                Department Tree
              </button>
            </div>
          </div>

          <div className="mt-4">
            {chartMode === "reporting"
              ? orgChart?.reporting_tree.map((root) => <ReportingNode key={root.id} node={root} />)
              : orgChart?.department_tree.map((d) => <DepartmentTreeNode key={d.id} node={d} />)}
          </div>
        </div>
      )}

      {/* TAB 2: Departments */}
      {tab === "departments" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {departments.map((d) => {
            const hcPct =
              d.approved_headcount > 0
                ? Math.min(100, Math.round((d.active_headcount / d.approved_headcount) * 100))
                : 0;
            return (
              <div key={d.id} className="hrm-card p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-full bg-[#FFF3E8] px-2.5 py-0.5 font-mono text-[11px] font-extrabold text-[#FF7B1D]">
                        {d.code}
                      </span>
                      <h3 className="text-sm font-extrabold text-[#38455D]">{d.name}</h3>
                    </div>
                    <p className="mt-1 text-xs font-semibold text-[#64728C]">
                      {d.description ?? "Organizational unit"}
                    </p>
                  </div>
                  {isHrAdmin && (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => openEditDept(d)}
                        title="Edit department"
                        className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                      >
                        <Edit3 className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => delDeptMut.mutate(d.id)}
                        title="Delete department"
                        className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FEE2E2] hover:text-[#B91C1C]"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                </div>

                <div className="mt-4 space-y-2.5 text-xs">
                  <div className="flex justify-between font-bold text-[#64728C]">
                    <span>Department Head</span>
                    <span className="text-[#38455D]">{d.head_employee_name ?? "Unassigned"}</span>
                  </div>
                  {d.parent_department_name && (
                    <div className="flex justify-between font-bold text-[#64728C]">
                      <span>Parent Department</span>
                      <span className="text-[#38455D]">{d.parent_department_name}</span>
                    </div>
                  )}
                  <div>
                    <div className="flex justify-between font-bold text-[#64728C]">
                      <span>Headcount Fill Rate</span>
                      <span className="text-[#38455D]">
                        {d.active_headcount} / {d.approved_headcount} ({hcPct}%)
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-[#F6F5FB]">
                      <div
                        className="h-full rounded-full bg-[#FF7B1D]"
                        style={{ width: `${hcPct}%` }}
                      />
                    </div>
                  </div>
                  {d.annual_salary_spend !== null && (
                    <div className="flex justify-between border-t border-[#E8EAEF] pt-2.5 font-bold text-[#64728C]">
                      <span>Payroll Spend vs Budget</span>
                      <span className="text-[#5B9814]">
                        {formatCurrency(d.annual_salary_spend)} / {formatCurrency(d.annual_budget)}{" "}
                        ({d.budget_utilization_pct}%)
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* TAB 3: Positions */}
      {tab === "positions" && (
        <div className="hrm-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                <tr>
                  <th className="px-5 py-3.5">Position</th>
                  <th className="px-4 py-3.5">Department</th>
                  <th className="px-4 py-3.5">Level</th>
                  <th className="px-4 py-3.5">Headcount</th>
                  <th className="px-4 py-3.5">Salary Band</th>
                  <th className="px-4 py-3.5">Flags</th>
                  {isHrAdmin && <th className="px-5 py-3.5 text-right">Actions</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAEF]">
                {positions.map((p) => (
                  <tr key={p.id} className="hover:bg-[#FFF9F4]">
                    <td className="px-5 py-3.5">
                      <div className="font-extrabold text-[#38455D]">{p.title}</div>
                      <div className="font-mono text-[11px] font-semibold text-[#64728C]">
                        {p.code}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-[#64728C]">{p.department_name}</td>
                    <td className="px-4 py-3.5">
                      <StatusBadge value={p.level} />
                    </td>
                    <td className="px-4 py-3.5 font-bold text-[#38455D]">
                      {p.filled_headcount} / {p.approved_headcount}{" "}
                      <span className="text-[11px] text-[#5B9814]">({p.open_headcount} open)</span>
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-[#64728C]">
                      {p.min_salary !== null
                        ? `${formatCurrency(p.min_salary)} – ${formatCurrency(p.max_salary)}`
                        : "Restricted"}
                    </td>
                    <td className="px-4 py-3.5">
                      {p.is_critical_role ? (
                        <span className="rounded-full bg-[#FFF3E8] px-2.5 py-0.5 text-[10px] font-extrabold text-[#FF7B1D]">
                          Critical Role
                        </span>
                      ) : (
                        <span className="text-[11px] text-[#9AA5B8]">Standard</span>
                      )}
                    </td>
                    {isHrAdmin && (
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => openEditPos(p)}
                            title="Edit position"
                            className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                          >
                            <Edit3 className="h-4 w-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() => delPosMut.mutate(p.id)}
                            title="Delete position"
                            className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FEE2E2] hover:text-[#B91C1C]"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* New Department Modal */}
      {showDeptModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4">
          <div className="w-full max-w-lg rounded-[24px] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#38455D]">
                {editingDeptId ? "Edit Department" : "Create Department"}
              </h2>
              <button type="button" onClick={() => setShowDeptModal(false)}>
                <X className="h-5 w-5 text-[#64728C]" />
              </button>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />
            <form onSubmit={handleCreateDept} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <input
                  required
                  placeholder="Code (e.g. DATA)"
                  value={deptForm.code}
                  onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })}
                  className="hrm-input text-xs"
                />
                <input
                  required
                  placeholder="Department Name"
                  value={deptForm.name}
                  onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <input
                placeholder="Description"
                value={deptForm.description}
                onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })}
                className="hrm-input text-xs"
              />
              <div className="grid grid-cols-2 gap-3">
                <input
                  type="number"
                  min={0}
                  step={10000}
                  placeholder="Annual Budget (USD)"
                  value={deptForm.annual_budget}
                  onChange={(e) => setDeptForm({ ...deptForm, annual_budget: e.target.value })}
                  className="hrm-input text-xs"
                />
                <select
                  value={deptForm.parent_department_id}
                  onChange={(e) =>
                    setDeptForm({ ...deptForm, parent_department_id: e.target.value })
                  }
                  className="hrm-input text-xs"
                >
                  <option value="">No Parent (Top-Level)</option>
                  {departments
                    .filter((d) => d.id !== editingDeptId)
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        Parent: {d.name}
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label htmlFor="dept-head" className="mb-1 block text-xs font-bold text-[#64728C]">
                  Department Head
                </label>
                <select
                  id="dept-head"
                  value={deptForm.head_employee_id}
                  onChange={(e) => setDeptForm({ ...deptForm, head_employee_id: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="">Unassigned</option>
                  {headCandidates.map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.full_name} — {emp.position_title} ({emp.department_name})
                    </option>
                  ))}
                </select>
              </div>
              {errorMsg && (
                <div className="rounded-2xl bg-[#FEE2E2] px-4 py-2.5 text-xs font-bold text-[#B91C1C]">
                  {errorMsg}
                </div>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowDeptModal(false)}
                  className="rounded-full border border-[#D8DCE6] px-4 py-2 text-xs font-bold text-[#64728C]"
                >
                  Cancel
                </button>
                <button type="submit" className="hrm-btn-secondary py-2 text-xs">
                  {editingDeptId ? "Save Department" : "Create Department"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* New Position Modal */}
      {showPosModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4">
          <div className="w-full max-w-lg rounded-[24px] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#38455D]">
                {editingPosId ? "Edit Job Position" : "Create Job Position"}
              </h2>
              <button type="button" onClick={() => setShowPosModal(false)}>
                <X className="h-5 w-5 text-[#64728C]" />
              </button>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />
            <form onSubmit={handleCreatePos} className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Code (e.g. ENG-STAFF)"
                value={posForm.code}
                onChange={(e) => setPosForm({ ...posForm, code: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                required
                placeholder="Job Title"
                value={posForm.title}
                onChange={(e) => setPosForm({ ...posForm, title: e.target.value })}
                className="hrm-input text-xs"
              />
              <select
                required
                value={posForm.department_id}
                onChange={(e) => setPosForm({ ...posForm, department_id: e.target.value })}
                className="hrm-input text-xs"
              >
                <option value="">Select Department...</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <select
                value={posForm.level}
                onChange={(e) => setPosForm({ ...posForm, level: e.target.value })}
                className="hrm-input text-xs"
              >
                <option value="JUNIOR">Junior</option>
                <option value="MID">Mid</option>
                <option value="SENIOR">Senior</option>
                <option value="MGR">Manager</option>
                <option value="EXEC">Executive</option>
              </select>
              <input
                type="number"
                required
                placeholder="Min Salary"
                value={posForm.min_salary}
                onChange={(e) => setPosForm({ ...posForm, min_salary: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                type="number"
                required
                placeholder="Max Salary"
                value={posForm.max_salary}
                onChange={(e) => setPosForm({ ...posForm, max_salary: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                type="number"
                min={1}
                required
                placeholder="Approved Headcount"
                value={posForm.approved_headcount}
                onChange={(e) => setPosForm({ ...posForm, approved_headcount: e.target.value })}
                className="hrm-input text-xs"
              />
              <label className="flex items-center gap-2 text-xs font-bold text-[#38455D]">
                <input
                  type="checkbox"
                  checked={posForm.is_critical_role}
                  onChange={(e) => setPosForm({ ...posForm, is_critical_role: e.target.checked })}
                />
                Critical Role
              </label>
              <div className="col-span-2 flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowPosModal(false)}
                  className="rounded-full border border-[#D8DCE6] px-4 py-2 text-xs font-bold text-[#64728C]"
                >
                  Cancel
                </button>
                <button type="submit" className="hrm-btn-main py-2 text-xs">
                  {editingPosId ? "Save Position" : "Create Position"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
