import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../../core-hr/api";
import { nineBoxApi, type Band, type BoxCell } from "../nineBoxApi";

const labels: Record<Band, string> = { LOW: "Low", MEDIUM: "Medium", HIGH: "High" };
const columns: Band[] = ["LOW", "MEDIUM", "HIGH"];
const rows: Band[] = ["HIGH", "MEDIUM", "LOW"];
const pageSize = 25;
const input = "hrm-input block";

function currentPeriod() {
  const now = new Date();
  return `${now.getFullYear()}-H${now.getMonth() < 6 ? "1" : "2"}`;
}

export function NineBoxPage() {
  const { user } = useAuth();
  const isHr = user?.role === "HR_ADMIN";
  const [period, setPeriod] = useState(currentPeriod);
  const [draftPeriod, setDraftPeriod] = useState(period);
  const [departmentId, setDepartmentId] = useState("");
  const [selected, setSelected] = useState<BoxCell | "unreviewed" | null>(null);
  const [offset, setOffset] = useState(0);
  const scope = { period, departmentId };
  const grid = useQuery({
    queryKey: ["talent", "nine-box", "grid", user?.id, scope],
    queryFn: () => nineBoxApi.grid(scope),
  });
  const cells = grid.data?.cells ?? [];
  const departments = useQuery({
    queryKey: ["talent", "nine-box", "departments", user?.id],
    queryFn: coreHrApi.listDepartments,
    enabled: isHr,
  });
  const selection = selected === "unreviewed" ? null : selected;
  const employees = useQuery({
    queryKey: ["talent", "nine-box", "employees", user?.id, scope, selected, offset],
    queryFn: () => nineBoxApi.employees(scope, selection, offset, pageSize),
    enabled: selected !== null,
  });

  function selectCell(cell: BoxCell | "unreviewed" | null) {
    setSelected(cell);
    setOffset(0);
  }

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-2xl font-semibold text-slate-900">9-box talent review</h1>
        <p className="mt-1 text-sm text-slate-600">
          {isHr ? "Company workforce" : "Your direct reports"} by performance and potential in the selected review period.
        </p>
      </header>

      <section className="hrm-card space-y-4 p-5" aria-label="Talent review matrix">
        <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => {
          event.preventDefault();
          setPeriod(draftPeriod.trim().toUpperCase());
          selectCell(null);
        }}>
          <label className="text-sm font-medium">
            Review period
            <input className={input} value={draftPeriod} onChange={(event) => setDraftPeriod(event.target.value)}
              required pattern="[0-9]{4}-[Hh][12]" placeholder="2026-H2" maxLength={7} />
          </label>
          <button className="hrm-btn-main" type="submit">Apply period</button>
          {isHr && (
            <label className="text-sm font-medium">Department
              <select className={input} value={departmentId} onChange={(event) => {
                setDepartmentId(event.target.value);
                selectCell(null);
              }}>
                <option value="">All departments</option>
                {departments.data?.map((department) => (
                  <option key={department.id} value={department.id}>{department.name}</option>
                ))}
              </select>
            </label>
          )}
        </form>
        {departments.isError && <p role="alert" className="text-sm text-red-700">Could not load departments.</p>}
        {grid.isPending && <p role="status" className="text-sm">Loading 9-box grid…</p>}
        {grid.isError && <p role="alert" className="text-sm text-red-700">{grid.error.message}</p>}
        {grid.data && (
          <>
            <div className="flex flex-wrap items-center gap-4 text-sm">
              <span className="font-medium">{grid.data.period} · {grid.data.reviewed} reviewed</span>
              <button type="button" className="rounded border border-slate-300 px-3 py-1 text-blue-800"
                onClick={() => selectCell("unreviewed")} aria-pressed={selected === "unreviewed"}>
                {grid.data.unreviewed} unreviewed
              </button>
            </div>
            <div className="overflow-x-auto">
              <div className="grid min-w-[420px] grid-cols-[auto_repeat(3,minmax(0,1fr))] items-stretch gap-2">
                <span className="self-end text-xs font-medium text-slate-600">Potential ↓ / Performance →</span>
                {columns.map((performance) => (
                  <span key={performance} className="text-center text-sm font-medium">{labels[performance]}</span>
                ))}
                {rows.map((potential) => (
                  <Fragment key={potential}>
                    <span className="self-center text-sm font-medium">{labels[potential]}</span>
                    {columns.map((performance) => {
                      const cell = cells.find((item) => item.performance === performance && item.potential === potential);
                      if (!cell) return null;
                      const active = selection?.performance === performance && selection.potential === potential;
                      return (
                        <button type="button" key={performance} aria-pressed={active}
                          aria-label={`${labels[performance]} performance, ${labels[potential]} potential: ${cell.count} employees`}
                          className={`min-h-16 rounded-lg border p-3 text-xl font-semibold ${active
                            ? "border-blue-800 bg-blue-100 text-blue-900"
                            : "border-slate-200 bg-slate-50 text-slate-800 hover:bg-blue-50"}`}
                          onClick={() => selectCell(cell)}>
                          {cell.count}
                        </button>
                      );
                    })}
                  </Fragment>
                ))}
              </div>
            </div>
            <p className="text-xs text-slate-600">
              Low: below {grid.data.medium_min} · Medium: {grid.data.medium_min} to below {grid.data.high_min} · High: {grid.data.high_min} to 5
            </p>
          </>
        )}
      </section>

      {selected && (
        <section className="hrm-card space-y-3 p-5" aria-label="Employees in selection">
          <h2 className="text-lg font-semibold">
            {selected === "unreviewed" ? "Unreviewed employees"
              : `${labels[selected.performance]} performance / ${labels[selected.potential]} potential`}
          </h2>
          {employees.isPending && <p role="status" className="text-sm">Loading employees…</p>}
          {employees.isError && <p role="alert" className="text-sm text-red-700">{employees.error.message}</p>}
          {employees.data?.items.length === 0 && <p className="text-sm text-slate-600">No employees in this selection.</p>}
          {!!employees.data?.items.length && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200">
                  <tr>{["Employee", "Department", "Performance", "Potential"].map((heading) => (
                    <th className="p-2" scope="col" key={heading}>{heading}</th>
                  ))}</tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {employees.data.items.map((employee) => (
                    <tr key={employee.employee_id}>
                      <th scope="row" className="p-2 font-medium">{employee.employee_name}</th>
                      <td className="p-2">{employee.department_name}</td>
                      <td className="p-2">{employee.performance_score == null ? "—" : `${employee.performance_score}/5`}</td>
                      <td className="p-2">{employee.potential_score == null ? "—" : `${employee.potential_score}/5`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(offset > 0 || employees.data?.has_more) && (
            <div className="flex items-center gap-3 text-sm">
              <button type="button" disabled={offset === 0} className="rounded border px-3 py-1 disabled:opacity-50"
                onClick={() => setOffset((value) => value - pageSize)}>Previous</button>
              <span>Page {offset / pageSize + 1}</span>
              <button type="button" disabled={!employees.data?.has_more} className="rounded border px-3 py-1 disabled:opacity-50"
                onClick={() => setOffset((value) => value + pageSize)}>Next</button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
