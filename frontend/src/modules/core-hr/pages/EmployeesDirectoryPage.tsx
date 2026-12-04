import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Plus, Search, Shield, Users, X } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { StatusBadge } from "../components/StatusBadge";

const PAGE_SIZE = 15;

export function EmployeesDirectoryPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "HR_ADMIN";
  const qc = useQueryClient();

  const [search, setSearch] = useState("");
  const [departmentId, setDepartmentId] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("ACTIVE");
  const [arrangement, setArrangement] = useState<string>("");
  const [page, setPage] = useState(0);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const { data: departments = [] } = useQuery({
    queryKey: ["core-hr", "departments"],
    queryFn: () => coreHrApi.listDepartments(),
  });
  const { data: positions = [] } = useQuery({
    queryKey: ["core-hr", "positions"],
    queryFn: () => coreHrApi.listPositions(),
  });
  const { data: managerOptions } = useQuery({
    queryKey: ["core-hr", "employees", "managers-lookup"],
    queryFn: () => coreHrApi.listEmployees({ status: "ACTIVE", limit: 200 }),
    enabled: isHrAdmin && showCreateModal,
  });

  const { data, isLoading, error } = useQuery({
    queryKey: [
      "core-hr",
      "employees",
      search,
      departmentId,
      statusFilter,
      arrangement,
      page,
    ],
    queryFn: () =>
      coreHrApi.listEmployees({
        search: search || undefined,
        department_id: departmentId ? Number(departmentId) : undefined,
        status: statusFilter || undefined,
        work_arrangement: arrangement || undefined,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
  });

  // Create Employee Form state
  const [formState, setFormState] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    hire_date: new Date().toISOString().slice(0, 10),
    department_id: "",
    position_id: "",
    manager_id: "",
    base_salary: "95000",
    work_arrangement: "HYBRID",
    contract_type: "FULL_TIME",
    weekly_hours: "40",
  });
  const [formError, setFormError] = useState<string | null>(null);

  const createMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) => coreHrApi.createEmployee(payload),
    onSuccess: () => {
      setShowCreateModal(false);
      setFormError(null);
      setFormState({
        first_name: "",
        last_name: "",
        email: "",
        phone: "",
        hire_date: new Date().toISOString().slice(0, 10),
        department_id: "",
        position_id: "",
        manager_id: "",
        base_salary: "95000",
        work_arrangement: "HYBRID",
        contract_type: "FULL_TIME",
        weekly_hours: "40",
      });
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (err) => setFormError((err as Error).message),
  });

  function handleCreateSubmit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    createMut.mutate({
      first_name: formState.first_name,
      last_name: formState.last_name,
      email: formState.email,
      phone: formState.phone || null,
      hire_date: formState.hire_date,
      department_id: Number(formState.department_id),
      position_id: Number(formState.position_id),
      manager_id: formState.manager_id ? Number(formState.manager_id) : null,
      base_salary: Number(formState.base_salary),
      work_arrangement: formState.work_arrangement,
      contract_type: formState.contract_type,
      weekly_hours: Number(formState.weekly_hours),
    });
  }

  const filteredPositions = formState.department_id
    ? positions.filter((p) => p.department_id === Number(formState.department_id))
    : [];

  const total = data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Users className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">
                Employee Directory &amp; HRIS
              </h1>
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Centralized personnel directory. Click any employee to open their 360° HRIS profile.
            </p>
          </div>
          {isHrAdmin && (
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="hrm-btn-main py-2 text-xs"
            >
              <Plus className="h-4 w-4" />
              Add Employee
            </button>
          )}
        </div>

        {!isHrAdmin && (
          <div className="mt-4 flex items-center gap-2 rounded-2xl bg-[#F6F5FB] px-4 py-2.5 text-xs font-semibold text-[#64728C]">
            <Shield className="h-4 w-4 shrink-0 text-[#76BC21]" />
            Privacy protection active: salary, contracts, and personal PII are hidden for
            colleagues outside your authorization scope.
          </div>
        )}

        {/* Filter Bar */}
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(0);
              }}
              placeholder="Search name, code, email, title..."
              className="hrm-input pl-9 text-xs"
            />
          </div>

          <select
            value={departmentId}
            onChange={(e) => {
              setDepartmentId(e.target.value);
              setPage(0);
            }}
            className="hrm-input text-xs"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.active_headcount})
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(0);
            }}
            className="hrm-input text-xs"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="ONBOARDING">Onboarding</option>
            <option value="ON_LEAVE">On Leave</option>
            <option value="TERMINATED">Terminated</option>
          </select>

          <select
            value={arrangement}
            onChange={(e) => {
              setArrangement(e.target.value);
              setPage(0);
            }}
            className="hrm-input text-xs"
          >
            <option value="">All Work Arrangements</option>
            <option value="HYBRID">Hybrid</option>
            <option value="REMOTE">Remote</option>
            <option value="ONSITE">Onsite</option>
          </select>
        </div>
      </div>

      {/* Directory Table */}
      <div className="hrm-card overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center text-xs font-semibold text-[#64728C]">
            Loading employee directory...
          </div>
        ) : error ? (
          <div className="p-6 text-xs font-bold text-[#D9430E]">
            {(error as Error).message}
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                  <tr>
                    <th className="px-5 py-3.5">Employee</th>
                    <th className="px-4 py-3.5">Department &amp; Position</th>
                    <th className="px-4 py-3.5">Manager</th>
                    <th className="px-4 py-3.5">Arrangement</th>
                    <th className="px-4 py-3.5">Status</th>
                    <th className="px-4 py-3.5">Hire Date</th>
                    <th className="px-5 py-3.5 text-right">Profile</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8EAEF]">
                  {data?.items.map((emp) => (
                    <tr key={emp.id} className="transition hover:bg-[#FFF9F4]">
                      <td className="px-5 py-3.5">
                        <div className="font-extrabold text-[#38455D]">{emp.full_name}</div>
                        <div className="text-[11px] font-semibold text-[#64728C]">
                          {emp.employee_code} · {emp.email}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-bold text-[#38455D]">{emp.position_title}</div>
                        <div className="text-[11px] font-semibold text-[#64728C]">
                          {emp.department_name}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 font-semibold text-[#64728C]">
                        {emp.manager_name ?? "Executive / Top-Level"}
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge value={emp.work_arrangement} />
                      </td>
                      <td className="px-4 py-3.5">
                        <StatusBadge value={emp.status} />
                      </td>
                      <td className="px-4 py-3.5 font-semibold text-[#64728C]">
                        {emp.hire_date}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Link
                          to={`/core-hr/employees/${emp.id}`}
                          className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-[11px] font-extrabold text-[#FF7B1D] hover:bg-[#FF7B1D] hover:text-white"
                        >
                          View 360°
                        </Link>
                      </td>
                    </tr>
                  ))}
                  {data?.items.length === 0 && (
                    <tr>
                      <td
                        colSpan={7}
                        className="px-5 py-10 text-center text-xs font-semibold text-[#64728C]"
                      >
                        No employees match the current filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between border-t border-[#E8EAEF] px-5 py-3.5 text-xs font-semibold text-[#64728C]">
              <span>
                Showing {data?.items.length ?? 0} of {total} employees (Page {page + 1} of{" "}
                {totalPages})
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="inline-flex items-center gap-1 rounded-full border border-[#D8DCE6] px-3 py-1 text-xs font-bold text-[#38455D] disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                  Prev
                </button>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="inline-flex items-center gap-1 rounded-full border border-[#D8DCE6] px-3 py-1 text-xs font-bold text-[#38455D] disabled:opacity-40"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Add Employee Modal (HR_ADMIN) */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4 backdrop-blur-[1px]">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-[24px] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#38455D]">
                Create New Employee Record (HRIS)
              </h2>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="rounded-full p-1 text-[#64728C] hover:bg-[#F6F5FB]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />

            {formError && (
              <div className="mb-4 rounded-xl bg-[#FFF3E8] px-4 py-2.5 text-xs font-bold text-[#D9430E]">
                {formError}
              </div>
            )}

            <form onSubmit={handleCreateSubmit} className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">First Name *</label>
                <input
                  required
                  value={formState.first_name}
                  onChange={(e) => setFormState({ ...formState, first_name: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Last Name *</label>
                <input
                  required
                  value={formState.last_name}
                  onChange={(e) => setFormState({ ...formState, last_name: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Work Email *</label>
                <input
                  type="email"
                  required
                  value={formState.email}
                  onChange={(e) => setFormState({ ...formState, email: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Phone</label>
                <input
                  value={formState.phone}
                  onChange={(e) => setFormState({ ...formState, phone: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Department *</label>
                <select
                  required
                  value={formState.department_id}
                  onChange={(e) =>
                    setFormState({ ...formState, department_id: e.target.value, position_id: "" })
                  }
                  className="hrm-input text-xs"
                >
                  <option value="">Select department...</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Position *</label>
                <select
                  required
                  value={formState.position_id}
                  disabled={!formState.department_id}
                  onChange={(e) => setFormState({ ...formState, position_id: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="">
                    {formState.department_id ? "Select position..." : "Select a department first"}
                  </option>
                  {filteredPositions.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.title} ({p.code})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Annual Base Salary (USD) *
                </label>
                <input
                  type="number"
                  min={1000}
                  step={500}
                  required
                  value={formState.base_salary}
                  onChange={(e) => setFormState({ ...formState, base_salary: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Hire Date *</label>
                <input
                  type="date"
                  required
                  value={formState.hire_date}
                  onChange={(e) => setFormState({ ...formState, hire_date: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Work Arrangement
                </label>
                <select
                  value={formState.work_arrangement}
                  onChange={(e) => setFormState({ ...formState, work_arrangement: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="HYBRID">Hybrid</option>
                  <option value="REMOTE">Remote</option>
                  <option value="ONSITE">Onsite</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Contract Type
                </label>
                <select
                  value={formState.contract_type}
                  onChange={(e) => setFormState({ ...formState, contract_type: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="FULL_TIME">Full-Time</option>
                  <option value="PART_TIME">Part-Time</option>
                  <option value="CONTRACTOR">Contractor</option>
                  <option value="INTERN">Intern</option>
                </select>
              </div>
              <div className="col-span-full">
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Reporting Manager
                </label>
                <select
                  value={formState.manager_id}
                  onChange={(e) => setFormState({ ...formState, manager_id: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="">Top-Level / No Direct Manager</option>
                  {(managerOptions?.items ?? []).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.full_name} — {m.position_title} ({m.department_name})
                    </option>
                  ))}
                </select>
              </div>

              <div className="col-span-full mt-2 flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="rounded-full border border-[#D8DCE6] px-5 py-2 text-xs font-bold text-[#64728C]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMut.isPending}
                  className="hrm-btn-main py-2 text-xs"
                >
                  {createMut.isPending ? "Creating..." : "Create Employee & Contract"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
