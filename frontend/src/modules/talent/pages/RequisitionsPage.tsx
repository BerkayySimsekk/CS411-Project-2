import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../../core-hr/api";
import { talentApi } from "../api";
import type { Requisition } from "../types";

const STATUS_LABEL: Record<Requisition["status"], string> = {
  OPEN: "Open",
  ON_HOLD: "On hold",
  CLOSED: "Closed",
};

export function RequisitionsPage() {
  const { user } = useAuth();
  const isHr = user?.role === "HR_ADMIN";
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [department, setDepartment] = useState("");
  const [position, setPosition] = useState("");
  const [openedFrom, setOpenedFrom] = useState("");
  const [openedTo, setOpenedTo] = useState("");
  const [form, setForm] = useState({
    title: "",
    department_id: "",
    position_id: "",
    openings: "1",
  });
  const [formError, setFormError] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["talent", "requisitions"],
    queryFn: () => talentApi.listRequisitions(),
  });
  const { data: departments = [] } = useQuery({
    queryKey: ["core-hr", "departments"],
    queryFn: () => coreHrApi.listDepartments(),
    enabled: isHr && showCreate,
  });
  const { data: positions = [] } = useQuery({
    queryKey: ["core-hr", "positions", form.department_id],
    queryFn: () => coreHrApi.listPositions(Number(form.department_id)),
    enabled: isHr && showCreate && Boolean(form.department_id),
  });

  const createMut = useMutation({
    mutationFn: talentApi.createRequisition,
    onSuccess: () => {
      setShowCreate(false);
      setFormError(null);
      setForm({ title: "", department_id: "", position_id: "", openings: "1" });
      void qc.invalidateQueries({ queryKey: ["talent", "requisitions"] });
    },
    onError: (err) => setFormError((err as Error).message),
  });
  const statusMut = useMutation({
    mutationFn: ({ id, status }: { id: number; status: string }) =>
      talentApi.updateRequisitionStatus(id, status),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["talent", "requisitions"] }),
  });

  const items = data?.items ?? [];
  const departmentOptions = useMemo(
    () => [...new Set(items.map((item) => item.department_name))].sort(),
    [items]
  );
  const positionOptions = useMemo(
    () =>
      [
        ...new Set(
          items
            .filter((item) => !department || item.department_name === department)
            .map((item) => item.position_title)
        ),
      ].sort(),
    [items, department]
  );
  const visible = items.filter((req) => {
    const haystack = `${req.title} ${req.req_code}`.toLowerCase();
    if (search.trim() && !haystack.includes(search.trim().toLowerCase())) return false;
    if (statusFilter && req.status !== statusFilter) return false;
    if (department && req.department_name !== department) return false;
    if (position && req.position_title !== position) return false;
    if (openedFrom && req.opened_date < openedFrom) return false;
    if (openedTo && req.opened_date > openedTo) return false;
    return true;
  });

  function submitCreate(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    createMut.mutate({
      title: form.title,
      department_id: Number(form.department_id),
      position_id: Number(form.position_id),
      openings: Number(form.openings),
    });
  }

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Briefcase className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">Job Requisitions</h1>
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Open a requisition to see who applied, and which stage they are in.
            </p>
          </div>
          {isHr && (
            <button type="button" className="hrm-btn-main py-2 text-xs" onClick={() => setShowCreate(true)}>
              <Plus className="h-4 w-4" />
              New requisition
            </button>
          )}
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <div className="relative xl:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search title or code"
              className="hrm-input pl-9 text-xs"
            />
          </div>
          <select value={department} onChange={(e) => { setDepartment(e.target.value); setPosition(""); }} className="hrm-input text-xs">
            <option value="">All departments</option>
            {departmentOptions.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
          <select value={position} onChange={(e) => setPosition(e.target.value)} className="hrm-input text-xs">
            <option value="">All positions</option>
            {positionOptions.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="hrm-input text-xs">
            <option value="">Open, on hold, or closed</option>
            <option value="OPEN">Open</option>
            <option value="ON_HOLD">On hold</option>
            <option value="CLOSED">Closed</option>
          </select>
          <div className="grid grid-cols-2 gap-2">
            <input type="date" value={openedFrom} onChange={(e) => setOpenedFrom(e.target.value)} className="hrm-input text-xs" aria-label="Opened from" />
            <input type="date" value={openedTo} onChange={(e) => setOpenedTo(e.target.value)} className="hrm-input text-xs" aria-label="Opened to" />
          </div>
        </div>
      </div>

      <div className="hrm-card overflow-hidden">
        {isLoading ? (
          <div className="p-8 text-center text-xs font-semibold text-[#64728C]">Loading requisitions...</div>
        ) : error ? (
          <div className="p-6 text-xs font-bold text-[#D9430E]">{(error as Error).message}</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                <tr>
                  <th className="px-5 py-3.5">Requisition</th>
                  <th className="px-4 py-3.5">Department &amp; position</th>
                  <th className="px-4 py-3.5">Openings</th>
                  <th className="px-4 py-3.5">Applicants</th>
                  <th className="px-4 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Pipeline</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAEF]">
                {visible.map((req) => (
                  <tr key={req.id} className="transition hover:bg-[#FFF9F4]">
                    <td className="px-5 py-3.5">
                      <div className="font-extrabold text-[#38455D]">{req.title}</div>
                      <div className="text-[11px] font-semibold text-[#64728C]">
                        {req.req_code} · opened {req.opened_date}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-bold text-[#38455D]">{req.position_title}</div>
                      <div className="text-[11px] font-semibold text-[#64728C]">{req.department_name}</div>
                    </td>
                    <td className="px-4 py-3.5 font-bold text-[#38455D]">
                      {req.hired_count}/{req.openings} hired
                    </td>
                    <td className="px-4 py-3.5 font-semibold text-[#64728C]">
                      {req.active_candidate_count} active
                    </td>
                    <td className="px-4 py-3.5">
                      {isHr ? (
                        <select
                          value={req.status}
                          className="hrm-input py-1 text-[11px]"
                          onChange={(e) => statusMut.mutate({ id: req.id, status: e.target.value })}
                        >
                          <option value="OPEN">Open</option>
                          <option value="ON_HOLD">On hold</option>
                          <option value="CLOSED">Closed</option>
                        </select>
                      ) : (
                        <span className="font-bold text-[#38455D]">{STATUS_LABEL[req.status]}</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Link
                        to={`/talent/requisitions/${req.id}`}
                        className="font-extrabold text-[#FF7B1D] hover:underline"
                      >
                        Open pipeline
                      </Link>
                    </td>
                  </tr>
                ))}
                {visible.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-5 py-8 text-center font-semibold text-[#64728C]">
                      No requisitions match this search.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-[#38455D]/40 p-4">
          <form onSubmit={submitCreate} className="hrm-card w-full max-w-lg space-y-3 p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">Open a requisition</h2>
            <input
              className="hrm-input text-xs"
              placeholder="Title"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              required
            />
            <select
              className="hrm-input text-xs"
              value={form.department_id}
              onChange={(e) => setForm({ ...form, department_id: e.target.value, position_id: "" })}
              required
            >
              <option value="">Department</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name}
                </option>
              ))}
            </select>
            <select
              className="hrm-input text-xs"
              value={form.position_id}
              onChange={(e) => setForm({ ...form, position_id: e.target.value })}
              required
            >
              <option value="">Position</option>
              {positions.map((pos) => (
                <option key={pos.id} value={pos.id}>
                  {pos.title}
                </option>
              ))}
            </select>
            <input
              className="hrm-input text-xs"
              type="number"
              min={1}
              max={50}
              value={form.openings}
              onChange={(e) => setForm({ ...form, openings: e.target.value })}
              required
            />
            {formError && <p className="text-xs font-bold text-[#D9430E]">{formError}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" className="hrm-btn-secondary py-2 text-xs" onClick={() => setShowCreate(false)}>
                Cancel
              </button>
              <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={createMut.isPending}>
                Create
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
