// Analytics Overview -> a few numbers + a card for each feature
// each role only sees the cards it can open

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, FlaskConical, LayoutDashboard, Puzzle, TrendingUp, UserMinus, type LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import type { ModuleStarterSummary, Role } from "../../../core/types";

type Feature = {
  spec: string;
  title: string;
  text: string;
  to: string;
  icon: LucideIcon;
  roles: Role[];
  who: string;
};

const FEATURES: Feature[] = [
  {
    spec: "3.2.1",
    title: "HR Dashboard",
    text: "Headcount, turnover, hires & exits, why people leave, recruitment, labor cost.",
    to: "/analytics/dashboard",
    icon: LayoutDashboard,
    roles: ["HR_ADMIN"],
    who: "HR",
  },
  {
    spec: "3.2.2",
    title: "Workforce Planning",
    text: "People, work hours and cost for the next 6-12 months, with targets and budget.",
    to: "/analytics/planning",
    icon: TrendingUp,
    roles: ["HR_ADMIN", "MANAGER"],
    who: "HR, managers (own dept)",
  },
  {
    spec: "3.2.3",
    title: "Attrition Risk",
    text: "Who may leave, the main reasons, and what HR can do about it.",
    to: "/analytics/attrition",
    icon: UserMinus,
    roles: ["HR_ADMIN", "MANAGER"],
    who: "HR, managers (totals only)",
  },
  {
    spec: "3.2.4",
    title: "Skills Intelligence",
    text: "Skills we have and miss, best people for each role, what to learn next.",
    to: "/analytics/skills",
    icon: Puzzle,
    roles: ["HR_ADMIN", "MANAGER", "EMPLOYEE"],
    who: "HR, managers (own team), employees (only themselves)",
  },
  {
    spec: "3.2.5",
    title: "Scenario Analysis",
    text: "Try hiring, pay and restructuring plans and compare them before deciding.",
    to: "/analytics/scenarios",
    icon: FlaskConical,
    roles: ["HR_ADMIN"],
    who: "HR",
  },
];

export function AnalyticsStarterPage() {
  const { user } = useAuth();
  const { data } = useQuery({
    queryKey: ["starter-summary", "/analytics/starter-summary"],
    queryFn: () => apiFetch<ModuleStarterSummary>("/analytics/starter-summary"),
  });
  const mine = FEATURES.filter((f) => user && f.roles.includes(user.role));

  return (
    <div className="space-y-6">
      <div className="hrm-card p-6">
        <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
          Module 3 · People Analytics
        </span>
        <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Analytics Overview</h1>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          Turns HR data into answers: what happened, what will happen, who may leave, which skills we miss, and what
          if we change something. It only reads Core HR and Talent data, never changes it.
        </p>
      </div>

      {data && data.metrics.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {data.metrics.map((m) => (
            <div key={m.label} className="hrm-card p-5">
              <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{m.label}</div>
              <div className="mt-2 text-2xl font-extrabold text-[#38455D]">{m.value}</div>
              <div className="mt-1 text-xs font-semibold text-[#64728C]">{m.hint}</div>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {mine.map((f) => (
          <Link
            key={f.spec}
            to={f.to}
            className="hrm-card group flex flex-col p-5 transition hover:border-[#FF7B1D] hover:bg-[#FFF9F4]"
          >
            <div className="flex items-center justify-between">
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                <f.icon className="h-4 w-4" />
              </span>
              <span className="font-mono text-[11px] font-bold text-[#9AA5B8]">{f.spec}</span>
            </div>
            <div className="mt-3 text-sm font-extrabold text-[#38455D] group-hover:text-[#FF7B1D]">{f.title}</div>
            <p className="mt-1 flex-1 text-xs font-semibold text-[#64728C]">{f.text}</p>
            <div className="mt-3 flex items-center justify-between text-[11px] font-bold text-[#9AA5B8]">
              <span>For: {f.who}</span>
              <ArrowRight className="h-3.5 w-3.5 group-hover:text-[#FF7B1D]" />
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
