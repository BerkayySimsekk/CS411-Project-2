import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  CalendarClock,
  CreditCard,
  ShieldCheck,
  UserCheck,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export function CoreHrOverviewPage() {
  const { user } = useAuth();
  const isHrAdmin = user?.role === "HR_ADMIN";

  const { data: orgChart } = useQuery({
    queryKey: ["core-hr", "org-chart"],
    queryFn: () => coreHrApi.getOrgChart(),
  });
  const { data: departments = [] } = useQuery({
    queryKey: ["core-hr", "departments"],
    queryFn: () => coreHrApi.listDepartments(),
  });
  const { data: attendanceSummary } = useQuery({
    queryKey: ["core-hr", "attendance-summary"],
    queryFn: () => coreHrApi.getAttendanceSummary(),
  });
  const { data: leaves = [] } = useQuery({
    queryKey: ["core-hr", "leaves", "visible"],
    queryFn: () => coreHrApi.listLeaves({ scope: "visible" }),
  });
  const { data: auditLogs = [] } = useQuery({
    queryKey: ["core-hr", "audit-logs"],
    queryFn: () => coreHrApi.listAuditLogs(8),
    enabled: isHrAdmin,
  });

  const pendingLeaves = leaves.filter((l) => l.status === "PENDING").length;
  const chartData = departments.map((d) => ({
    name: d.code,
    Active: d.active_headcount,
    Approved: d.approved_headcount,
  }));

  const featureLinks = [
    {
      spec: "1.2.1",
      title: "Employee Directory & HRIS",
      desc: "Searchable directory, 360° profiles, contracts, job history, qualifications, and digital personnel records.",
      to: "/core-hr/employees",
      icon: Users,
      show: true,
    },
    {
      spec: "1.2.2",
      title: "Organization & Positions",
      desc: "Interactive reporting & department org charts, headcount fill-rates, and department budget tracking.",
      to: "/core-hr/organization",
      icon: Building2,
      show: true,
    },
    {
      spec: "1.2.3",
      title: "Time, Attendance & Leave",
      desc: "Clock-in/out logs, overtime tracking, flexible work arrangements, leave balances, and approval queue.",
      to: "/core-hr/time-leave",
      icon: CalendarClock,
      show: true,
    },
    {
      spec: "1.2.4",
      title: "Payroll & Benefits Admin",
      desc: "Monthly payroll calculator (base, 1.5x OT, bonus, tax, social security), benefit plans, and statutory CSV reports.",
      to: "/core-hr/payroll",
      icon: CreditCard,
      show: isHrAdmin,
    },
    {
      spec: "1.2.5",
      title: "Employee Self-Service (ESS)",
      desc: "Personal profile updates, clock-in/out, leave requests, itemized payslips, benefits, documents, and HR requests.",
      to: "/core-hr/ess",
      icon: UserCheck,
      show: true,
    },
  ].filter((x) => x.show);

  return (
    <div className="space-y-6">
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
              Module 1 · Core HR &amp; Workforce Administration
            </span>
            <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">
              Workforce Operations Command Center
            </h1>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Single source of truth for employee records, organizational structures, attendance,
              payroll, and self-service workflows.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link to="/core-hr/ess" className="hrm-btn-secondary py-2 text-xs">
              My Self-Service
            </Link>
            <Link to="/core-hr/employees" className="hrm-btn-main py-2 text-xs">
              Open Directory
            </Link>
          </div>
        </div>
      </div>

      {/* Live KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Active Workforce
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
            {orgChart?.total_active_employees ?? "—"}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Of {orgChart?.total_approved_headcount ?? "—"} approved seats
          </div>
        </div>

        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Departments
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
            {departments.length}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Active organizational units
          </div>
        </div>

        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Pending Leave Approvals
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#FF7B1D]">
            {pendingLeaves}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Synced with workflow engine
          </div>
        </div>

        <div className="hrm-card p-5">
          <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
            Tracked Overtime
          </div>
          <div className="mt-2 text-2xl font-extrabold text-[#38455D]">
            {attendanceSummary ? `${attendanceSummary.total_overtime_hours}h` : "—"}
          </div>
          <div className="mt-1 text-xs font-semibold text-[#64728C]">
            Across {attendanceSummary?.total_logs ?? 0} visible attendance logs
          </div>
        </div>
      </div>

      {/* Chart + Feature Cards */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="hrm-card p-6 xl:col-span-3">
          <h2 className="text-[15px] font-extrabold text-[#38455D]">
            Department Headcount vs. Approved Capacity
          </h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">
            Live rollup across active employees and authorized position headcount.
          </p>
          <div className="mt-5 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E8EAEF" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#64728C" }} />
                <YAxis tick={{ fontSize: 12, fill: "#64728C" }} />
                <Tooltip />
                <Bar dataKey="Active" fill="#FF7B1D" radius={[6, 6, 0, 0]} />
                <Bar dataKey="Approved" fill="#76BC21" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="hrm-card p-6 xl:col-span-2">
          <h2 className="text-[15px] font-extrabold text-[#38455D]">
            Core HR Capabilities
          </h2>
          <div className="mt-4 space-y-3">
            {featureLinks.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.spec}
                  to={item.to}
                  className="group flex items-start gap-3 rounded-2xl border border-[#E8EAEF] p-3.5 transition hover:border-[#FF7B1D] hover:bg-[#FFF9F4]"
                >
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                    <Icon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-extrabold text-[#38455D] group-hover:text-[#FF7B1D]">
                        {item.spec} · {item.title}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 shrink-0 text-[#9AA5B8] group-hover:text-[#FF7B1D]" />
                    </div>
                    <p className="mt-0.5 text-[11px] font-semibold text-[#64728C]">
                      {item.desc}
                    </p>
                  </div>
                </Link>
              );
            })}
          </div>
        </div>
      </div>

      {/* Security & Compliance Audit Feed (HR_ADMIN only) */}
      {isHrAdmin && auditLogs.length > 0 && (
        <div className="hrm-card p-6">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#76BC21]" />
            <h2 className="text-[15px] font-extrabold text-[#38455D]">
              Recent Core HR Security &amp; Audit Trail
            </h2>
          </div>
          <div className="mt-4 divide-y divide-[#E8EAEF]">
            {auditLogs.map((log) => (
              <div
                key={log.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
              >
                <div className="flex items-center gap-2.5">
                  <StatusBadge value={log.action} />
                  <span className="font-semibold text-[#38455D]">{log.summary}</span>
                </div>
                <span className="text-[11px] font-semibold text-[#64728C]">
                  {log.actor_email} · {new Date(log.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
