import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CalendarClock,
  Check,
  Clock,
  LogIn,
  LogOut,
  Plus,
  X,
} from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { useFlashMessages } from "../components/useFlashMessages";

const PIE_COLORS = ["#FF7B1D", "#76BC21", "#0284C7"];

export function TimeLeavePage() {
  const { user } = useAuth();
  const canApprove = user?.role === "MANAGER" || user?.role === "HR_ADMIN";
  const qc = useQueryClient();

  const [tab, setTab] = useState<"leaves" | "approvals" | "attendance">(
    canApprove ? "approvals" : "leaves"
  );
  const { feedback, errorMsg, setFeedback, setErrorMsg } = useFlashMessages();

  const { data: summary } = useQuery({
    queryKey: ["core-hr", "attendance-summary"],
    queryFn: () => coreHrApi.getAttendanceSummary(),
  });
  const { data: attendanceLogs = [] } = useQuery({
    queryKey: ["core-hr", "attendance"],
    queryFn: () => coreHrApi.listAttendance({ limit: 80 }),
  });
  const { data: visibleLeaves = [] } = useQuery({
    queryKey: ["core-hr", "leaves", "visible"],
    queryFn: () => coreHrApi.listLeaves({ scope: "visible" }),
  });
  const { data: teamLeaves = [] } = useQuery({
    queryKey: ["core-hr", "leaves", "team"],
    queryFn: () => coreHrApi.listLeaves({ scope: "team", status: "PENDING" }),
    enabled: canApprove,
  });
  const { data: employeeLookup } = useQuery({
    queryKey: ["core-hr", "employees", "attendance-lookup"],
    queryFn: () => coreHrApi.listEmployees({ status: "ACTIVE", limit: 200 }),
    enabled: canApprove && tab === "attendance",
  });

  // Manual Attendance Form (Managers / HR Admin)
  const [manualForm, setManualForm] = useState({
    employee_id: "",
    work_date: new Date().toISOString().slice(0, 10),
    hours_worked: "8",
    overtime_hours: "0",
    status: "PRESENT",
    notes: "",
  });

  const manualAttMut = useMutation({
    mutationFn: () =>
      coreHrApi.logManualAttendance({
        employee_id: Number(manualForm.employee_id),
        work_date: manualForm.work_date,
        hours_worked: Number(manualForm.hours_worked),
        overtime_hours: Number(manualForm.overtime_hours),
        status: manualForm.status,
        // Omit work_arrangement so the backend uses the employee's own arrangement.
        notes: manualForm.notes || null,
      }),
    onSuccess: () => {
      setFeedback("Manual attendance entry saved.");
      setErrorMsg(null);
      setManualForm((prev) => ({ ...prev, notes: "", overtime_hours: "0" }));
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const cancelLeaveMut = useMutation({
    mutationFn: (leaveId: number) => coreHrApi.cancelLeave(leaveId),
    onSuccess: () => {
      setFeedback("Pending leave request cancelled.");
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Apply Leave Form
  const [leaveForm, setLeaveForm] = useState({
    leave_type: "ANNUAL",
    start_date: "",
    end_date: "",
    reason: "",
  });

  const clockInMut = useMutation({
    mutationFn: () => coreHrApi.clockIn({}),
    onSuccess: () => {
      setFeedback("Clocked in for today's shift.");
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const clockOutMut = useMutation({
    mutationFn: () => coreHrApi.clockOut({}),
    onSuccess: (res) => {
      setFeedback(`Clocked out. Logged ${res.hours_worked}h (${res.overtime_hours}h overtime).`);
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const submitLeaveMut = useMutation({
    mutationFn: () => coreHrApi.submitLeave(leaveForm),
    onSuccess: () => {
      setFeedback("Leave request submitted and routed to approval workflow.");
      setErrorMsg(null);
      setLeaveForm({ leave_type: "ANNUAL", start_date: "", end_date: "", reason: "" });
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const decideLeaveMut = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: "APPROVED" | "REJECTED" }) =>
      coreHrApi.decideLeave(id, { decision }),
    onSuccess: (res) => {
      setFeedback(`Leave request #${res.id} marked ${res.status}.`);
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  function handleLeaveSubmit(e: FormEvent) {
    e.preventDefault();
    submitLeaveMut.mutate();
  }

  const pieData = summary
    ? Object.entries(summary.work_arrangement_breakdown).map(([name, value]) => ({
        name,
        value,
      }))
    : [];

  const today = summary?.today_status;
  const isClockedIn = Boolean(today?.clock_in_at && !today?.clock_out_at);

  return (
    <div className="space-y-5">
      {/* Header + Clock Action */}
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <CalendarClock className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">
                Time, Attendance &amp; Leave Management
              </h1>
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Track working hours, overtime, flexible work arrangements, leave balances, and
              approval workflows.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {!today && (
              <button
                type="button"
                onClick={() => clockInMut.mutate()}
                disabled={clockInMut.isPending}
                className="hrm-btn-secondary py-2 text-xs"
              >
                <LogIn className="h-3.5 w-3.5" />
                Clock In Today
              </button>
            )}
            {isClockedIn && (
              <button
                type="button"
                onClick={() => clockOutMut.mutate()}
                disabled={clockOutMut.isPending}
                className="hrm-btn-main py-2 text-xs"
              >
                <LogOut className="h-3.5 w-3.5" />
                Clock Out
              </button>
            )}
            {today?.clock_out_at && (
              <span className="rounded-full bg-[#F1F9E8] px-3.5 py-1.5 text-xs font-extrabold text-[#5B9814]">
                Today completed: {today.hours_worked}h
              </span>
            )}
          </div>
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

      {/* KPI + Flexible Work Arrangement Breakdown */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Hours Logged
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
            {summary?.total_hours_worked ?? 0}h
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            {summary?.present_count ?? 0} present entries
          </div>
        </div>
        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Overtime Hours
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#FF7B1D]">
            {summary?.total_overtime_hours ?? 0}h
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Auto-fed to 1.5x payroll
          </div>
        </div>
        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Pending Leave Queue
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
            {canApprove ? teamLeaves.length : visibleLeaves.filter((l) => l.status === "PENDING").length}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Awaiting decision
          </div>
        </div>
        <div className="hrm-card flex items-center justify-between p-4">
          <div>
            <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
              Work Modes
            </div>
            <div className="mt-2 space-y-1 text-[11px] font-bold text-[#38455D]">
              {pieData.map((p, idx) => (
                <div key={p.name} className="flex items-center gap-1.5">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                  />
                  {p.name}: {p.value}
                </div>
              ))}
            </div>
          </div>
          <div className="h-24 w-24">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" innerRadius={22} outerRadius={38}>
                  {pieData.map((entry, index) => (
                    <Cell key={entry.name} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Quick Apply for Leave Form */}
      <form
        onSubmit={handleLeaveSubmit}
        className="hrm-card grid grid-cols-1 gap-3 p-5 md:grid-cols-5"
      >
        <div className="col-span-full flex items-center gap-2 text-xs font-extrabold text-[#38455D]">
          <Plus className="h-4 w-4 text-[#FF7B1D]" />
          Submit New Leave Request
        </div>
        <select
          value={leaveForm.leave_type}
          onChange={(e) => setLeaveForm({ ...leaveForm, leave_type: e.target.value })}
          className="hrm-input text-xs"
        >
          <option value="ANNUAL">Annual Leave</option>
          <option value="SICK">Sick Leave</option>
          <option value="PARENTAL">Parental Leave</option>
          <option value="UNPAID">Unpaid Leave</option>
        </select>
        <input
          type="date"
          required
          value={leaveForm.start_date}
          onChange={(e) => setLeaveForm({ ...leaveForm, start_date: e.target.value })}
          className="hrm-input text-xs"
        />
        <input
          type="date"
          required
          value={leaveForm.end_date}
          onChange={(e) => setLeaveForm({ ...leaveForm, end_date: e.target.value })}
          className="hrm-input text-xs"
        />
        <input
          placeholder="Reason (optional)"
          value={leaveForm.reason}
          onChange={(e) => setLeaveForm({ ...leaveForm, reason: e.target.value })}
          className="hrm-input text-xs"
        />
        <button
          type="submit"
          disabled={submitLeaveMut.isPending}
          className="hrm-btn-main py-2 text-xs"
        >
          Apply Leave
        </button>
      </form>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        {canApprove && (
          <button
            type="button"
            onClick={() => setTab("approvals")}
            className={`rounded-full px-4 py-1.5 text-xs font-extrabold ${
              tab === "approvals" ? "bg-[#FF7B1D] text-white" : "bg-white text-[#64728C]"
            }`}
          >
            Approval Queue ({teamLeaves.length})
          </button>
        )}
        <button
          type="button"
          onClick={() => setTab("leaves")}
          className={`rounded-full px-4 py-1.5 text-xs font-extrabold ${
            tab === "leaves" ? "bg-[#FF7B1D] text-white" : "bg-white text-[#64728C]"
          }`}
        >
          Leave Requests ({visibleLeaves.length})
        </button>
        <button
          type="button"
          onClick={() => setTab("attendance")}
          className={`rounded-full px-4 py-1.5 text-xs font-extrabold ${
            tab === "attendance" ? "bg-[#FF7B1D] text-white" : "bg-white text-[#64728C]"
          }`}
        >
          Attendance &amp; Overtime Logs ({attendanceLogs.length})
        </button>
      </div>

      {/* TAB: Approval Queue */}
      {tab === "approvals" && canApprove && (
        <div className="hrm-card overflow-hidden">
          <div className="divide-y divide-[#E8EAEF]">
            {teamLeaves.map((lv) => (
              <div
                key={lv.id}
                className="flex flex-wrap items-center justify-between gap-4 p-5 text-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-extrabold text-[#38455D]">{lv.employee_name}</span>
                    <StatusBadge value={lv.leave_type} />
                    <span className="font-bold text-[#FF7B1D]">{lv.days} working days</span>
                  </div>
                  <div className="mt-1 font-semibold text-[#64728C]">
                    {lv.department_name} · {lv.start_date} to {lv.end_date}{" "}
                    {lv.reason ? `· "${lv.reason}"` : ""}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => decideLeaveMut.mutate({ id: lv.id, decision: "APPROVED" })}
                    className="hrm-btn-secondary py-1.5 px-4 text-xs"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => decideLeaveMut.mutate({ id: lv.id, decision: "REJECTED" })}
                    className="inline-flex items-center gap-1 rounded-full bg-[#FEE2E2] px-4 py-1.5 text-xs font-bold text-[#B91C1C] hover:bg-[#FCA5A5]"
                  >
                    <X className="h-3.5 w-3.5" />
                    Reject
                  </button>
                </div>
              </div>
            ))}
            {teamLeaves.length === 0 && (
              <div className="p-8 text-center text-xs font-semibold text-[#64728C]">
                No pending leave requests in your approval queue.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: All Visible Leaves */}
      {tab === "leaves" && (
        <div className="hrm-card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
              <tr>
                <th className="px-5 py-3.5">Employee</th>
                <th className="px-4 py-3.5">Type</th>
                <th className="px-4 py-3.5">Dates</th>
                <th className="px-4 py-3.5">Days</th>
                <th className="px-4 py-3.5">Reason</th>
                <th className="px-4 py-3.5">Status</th>
                <th className="px-5 py-3.5">Reviewed By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E8EAEF]">
              {visibleLeaves.map((lv) => (
                <tr key={lv.id} className="hover:bg-[#FFF9F4]">
                  <td className="px-5 py-3.5 font-extrabold text-[#38455D]">
                    {lv.employee_name}
                    <div className="text-[11px] font-semibold text-[#64728C]">
                      {lv.department_name}
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <StatusBadge value={lv.leave_type} />
                  </td>
                  <td className="px-4 py-3.5 font-semibold text-[#64728C]">
                    {lv.start_date} → {lv.end_date}
                  </td>
                  <td className="px-4 py-3.5 font-extrabold text-[#38455D]">{lv.days}d</td>
                  <td className="px-4 py-3.5 text-[#64728C]">{lv.reason ?? "—"}</td>
                  <td className="px-4 py-3.5">
                    <StatusBadge value={lv.status} />
                  </td>
                  <td className="px-5 py-3.5 text-[#64728C]">
                    <div className="flex items-center justify-between gap-2">
                      <span>{lv.reviewed_by_name ?? "—"}</span>
                      {lv.status === "PENDING" &&
                        (user?.role === "HR_ADMIN" || user?.employee_id === lv.employee_id) && (
                          <button
                            type="button"
                            onClick={() => cancelLeaveMut.mutate(lv.id)}
                            disabled={cancelLeaveMut.isPending}
                            className="rounded-full bg-[#FEE2E2] px-2.5 py-0.5 text-[11px] font-bold text-[#B91C1C] hover:bg-[#FCA5A5]"
                          >
                            Cancel
                          </button>
                        )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* TAB: Attendance Logs */}
      {tab === "attendance" && (
        <div className="space-y-4">
          {canApprove && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                manualAttMut.mutate();
              }}
              className="hrm-card grid grid-cols-1 gap-3 p-5 md:grid-cols-7"
            >
              <div className="col-span-full text-xs font-extrabold text-[#38455D]">
                Log / Adjust Team Attendance (Manager &amp; HR Admin)
              </div>
              <select
                required
                value={manualForm.employee_id}
                onChange={(e) => setManualForm({ ...manualForm, employee_id: e.target.value })}
                className="hrm-input text-xs md:col-span-2"
              >
                <option value="">Select Employee...</option>
                {(employeeLookup?.items ?? [])
                  .filter(
                    (emp) =>
                      user?.role === "HR_ADMIN" || emp.manager_id === user?.employee_id
                  )
                  .map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.full_name} ({emp.employee_code})
                    </option>
                  ))}
              </select>
              <input
                type="date"
                required
                value={manualForm.work_date}
                onChange={(e) => setManualForm({ ...manualForm, work_date: e.target.value })}
                className="hrm-input text-xs"
              />
              <select
                aria-label="Attendance status"
                value={manualForm.status}
                onChange={(e) => {
                  const nextStatus = e.target.value;
                  const noHours = nextStatus === "ABSENT" || nextStatus === "ON_LEAVE";
                  setManualForm({
                    ...manualForm,
                    status: nextStatus,
                    hours_worked: noHours ? "0" : nextStatus === "HALF_DAY" ? "4" : manualForm.hours_worked === "0" ? "8" : manualForm.hours_worked,
                    overtime_hours: noHours ? "0" : manualForm.overtime_hours,
                  });
                }}
                className="hrm-input text-xs"
              >
                <option value="PRESENT">Present</option>
                <option value="REMOTE">Remote</option>
                <option value="HALF_DAY">Half Day</option>
                <option value="ABSENT">Absent</option>
                <option value="ON_LEAVE">On Leave</option>
              </select>
              <input
                type="number"
                step={0.5}
                min={0}
                max={24}
                aria-label="Hours worked"
                placeholder="Hours"
                value={manualForm.hours_worked}
                onChange={(e) => setManualForm({ ...manualForm, hours_worked: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                type="number"
                step={0.5}
                min={0}
                max={16}
                aria-label="Overtime hours"
                placeholder="Overtime (h)"
                value={manualForm.overtime_hours}
                onChange={(e) => setManualForm({ ...manualForm, overtime_hours: e.target.value })}
                className="hrm-input text-xs"
              />
              <button
                type="submit"
                disabled={manualAttMut.isPending}
                className="hrm-btn-main py-2 text-xs"
              >
                Save Log
              </button>
            </form>
          )}

          <div className="hrm-card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                <tr>
                  <th className="px-5 py-3.5">Date</th>
                  <th className="px-4 py-3.5">Employee</th>
                  <th className="px-4 py-3.5">Work Mode</th>
                  <th className="px-4 py-3.5">Hours</th>
                  <th className="px-4 py-3.5">Overtime</th>
                  <th className="px-5 py-3.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAEF]">
                {attendanceLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-[#FFF9F4]">
                    <td className="px-5 py-3 font-bold text-[#38455D]">
                      <span className="inline-flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5 text-[#9AA5B8]" />
                        {log.work_date}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-extrabold text-[#38455D]">
                      {log.employee_name}
                      <span className="ml-1.5 text-[11px] font-semibold text-[#64728C]">
                        ({log.department_name})
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      {log.work_arrangement && <StatusBadge value={log.work_arrangement} />}
                    </td>
                    <td className="px-4 py-3 font-bold text-[#38455D]">{log.hours_worked}h</td>
                    <td className="px-4 py-3 font-bold text-[#FF7B1D]">
                      {log.overtime_hours > 0 ? `+${log.overtime_hours}h` : "0h"}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge value={log.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
