import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Clock, LogIn, LogOut } from "lucide-react";
import { Link } from "react-router-dom";
import { coreHrApi } from "../api";

export function CoreHrHomeWidget() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ["core-hr", "ess-dashboard"],
    queryFn: () => coreHrApi.getEssDashboard(),
  });

  const clockInMut = useMutation({
    mutationFn: () => coreHrApi.clockIn({}),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
  });

  const clockOutMut = useMutation({
    mutationFn: () => coreHrApi.clockOut({}),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
  });

  if (isLoading || !data) {
    return (
      <div className="hrm-card px-6 py-5 text-xs font-semibold text-[#64728C]">
        Loading shift &amp; leave summary...
      </div>
    );
  }

  const today = data.today_attendance;
  const isClockedIn = Boolean(today?.clock_in_at && !today?.clock_out_at);
  const isCompleted = Boolean(today?.clock_out_at);
  const pendingCount =
    data.my_leaves.filter((l) => l.status === "PENDING").length +
    data.my_requests.filter((r) => r.status === "PENDING").length;

  return (
    <div className="hrm-card px-6 py-4">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        {/* Left: Shift Status */}
        <div className="flex items-center gap-3.5">
          <span
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
              isClockedIn
                ? "bg-[#FFF3E8] text-[#FF7B1D]"
                : isCompleted
                  ? "bg-[#F1F9E8] text-[#5B9814]"
                  : "bg-[#F6F5FB] text-[#64728C]"
            }`}
          >
            <Clock className="h-5 w-5" />
          </span>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-extrabold text-[#38455D]">
                Today&apos;s Shift
              </span>
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${
                  isClockedIn
                    ? "bg-[#FFF3E8] text-[#FF7B1D]"
                    : isCompleted
                      ? "bg-[#F1F9E8] text-[#5B9814]"
                      : "bg-[#F6F5FB] text-[#64728C]"
                }`}
              >
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    isClockedIn
                      ? "animate-pulse bg-[#FF7B1D]"
                      : isCompleted
                        ? "bg-[#76BC21]"
                        : "bg-[#9AA5B8]"
                  }`}
                />
                {isClockedIn
                  ? "ACTIVE"
                  : isCompleted
                    ? `${today?.hours_worked ?? 0}H LOGGED`
                    : "OFF SHIFT"}
              </span>
            </div>
            <div className="mt-0.5 text-xs font-semibold text-[#64728C]">
              {data.profile.work_arrangement.replace(/_/g, " ")} schedule
            </div>
          </div>
        </div>

        {/* Center: Clean Inline Metrics with Subtle Hairline Dividers (No Sub-Cards) */}
        <div className="grid grid-cols-3 divide-x divide-[#E8EAEF] border-y border-[#E8EAEF] py-3 lg:border-y-0 lg:py-0">
          <div className="px-4 first:pl-0 lg:px-7 lg:first:pl-7 lg:border-l lg:border-[#E8EAEF]">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#64728C]">
              Annual Leave
            </div>
            <div className="mt-0.5 text-base font-extrabold text-[#38455D]">
              {data.leave_balance.annual_leave_balance}d
            </div>
          </div>

          <div className="px-4 lg:px-7">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#64728C]">
              Sick Leave
            </div>
            <div className="mt-0.5 text-base font-extrabold text-[#38455D]">
              {data.leave_balance.sick_leave_balance}d
            </div>
          </div>

          <div className="px-4 last:pr-0 lg:px-7">
            <div className="text-[10px] font-bold uppercase tracking-wider text-[#64728C]">
              Pending
            </div>
            <div className="mt-0.5 text-base font-extrabold text-[#FF7B1D]">
              {pendingCount}
            </div>
          </div>
        </div>

        {/* Right: Primary Clock Action + Self-Service Link */}
        <div className="flex items-center justify-end gap-3">
          {!today && (
            <button
              type="button"
              onClick={() => clockInMut.mutate()}
              disabled={clockInMut.isPending}
              className="hrm-btn-secondary py-2 px-5 text-xs"
            >
              <LogIn className="h-3.5 w-3.5" />
              Clock In
            </button>
          )}
          {isClockedIn && (
            <button
              type="button"
              onClick={() => clockOutMut.mutate()}
              disabled={clockOutMut.isPending}
              className="hrm-btn-main py-2 px-5 text-xs"
            >
              <LogOut className="h-3.5 w-3.5" />
              Clock Out
            </button>
          )}
          {isCompleted && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F1F9E8] px-3.5 py-1.5 text-xs font-extrabold text-[#5B9814]">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Done
            </span>
          )}

          <Link
            to="/core-hr/ess"
            className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF3E8] px-4 py-2 text-xs font-extrabold text-[#FF7B1D] transition hover:bg-[#FF7B1D] hover:text-white"
          >
            Self-Service
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
