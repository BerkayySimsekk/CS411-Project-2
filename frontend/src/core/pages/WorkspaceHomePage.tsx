import { Link } from "react-router-dom";
import { useQueries } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  CalendarDays,
  Layers,
  Mail,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { apiFetch } from "../api/client";
import { REGISTERED_MODULES } from "../../modules/registry";
import type { ModuleStarterSummary } from "../types";

function getTimeGreeting(): string {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

export function WorkspaceHomePage() {
  const { user } = useAuth();
  if (!user) return null;

  const firstName = user.full_name.split(" ")[0] || user.full_name;

  const formattedDate = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date());

  const accessibleModules = REGISTERED_MODULES.filter((m) =>
    m.allowedRoles.includes(user.role)
  );

  const summaryQueries = useQueries({
    queries: accessibleModules.map((mod) => ({
      queryKey: ["starter-summary", mod.starterSummaryEndpoint],
      queryFn: () => apiFetch<ModuleStarterSummary>(mod.starterSummaryEndpoint),
    })),
  });

  const plugInWidgets = accessibleModules
    .filter((m) => Boolean(m.homeWidget))
    .map((m) => ({ id: m.id, Widget: m.homeWidget! }));

  return (
    <div className="space-y-6">
      {/* 1. Borderless Editorial Header directly on canvas */}
      <header className="flex flex-col justify-between gap-3 border-b border-[#E3E6EE] pb-5 pt-1 sm:flex-row sm:items-end px-1">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#FF7B1D]">
            <CalendarDays className="h-3.5 w-3.5" />
            <span>{formattedDate}</span>
          </div>
          <h1 className="mt-1.5 truncate text-2xl font-extrabold tracking-tight text-[#38455D] sm:text-[26px]">
            {getTimeGreeting()}, {firstName}
          </h1>
          <div className="mt-1 flex flex-wrap items-center gap-x-3.5 gap-y-1 text-xs font-semibold text-[#64728C]">
            <span className="font-bold text-[#38455D]">
              {user.job_title ?? "Team Member"}
            </span>
            {user.department_name && (
              <span className="inline-flex items-center gap-1">
                <Building2 className="h-3.5 w-3.5 text-[#9AA5B8]" />
                {user.department_name}
              </span>
            )}
            <span className="inline-flex items-center gap-1">
              <Mail className="h-3.5 w-3.5 text-[#9AA5B8]" />
              {user.email}
            </span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-[11px] font-bold text-[#38455D] shadow-sm ring-1 ring-[#E8EAEF]">
            <span className="h-2 w-2 rounded-full bg-[#76BC21]" />
            Active Workspace
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-[#F1F9E8] px-3 py-1 text-[11px] font-extrabold text-[#5B9814] ring-1 ring-[#CBE8A8]/70">
            <ShieldCheck className="h-3.5 w-3.5" />
            {user.role}
          </span>
        </div>
      </header>

      {/* 2. First Elevated Card: Shift & Leave Bar (plus any additional module widgets) */}
      {plugInWidgets.length > 0 && (
        <section
          className={
            plugInWidgets.length === 1
              ? "grid grid-cols-1 gap-5"
              : "grid grid-cols-1 gap-5 lg:grid-cols-2"
          }
        >
          {plugInWidgets.map(({ id, Widget }) => (
            <Widget key={id} />
          ))}
        </section>
      )}

      {/* 3. Platform Module Cards */}
      <section>
        <div className="mb-3.5 flex items-center gap-2 px-1">
          <Layers className="h-4 w-4 text-[#FF7B1D]" />
          <h2 className="text-[15px] font-extrabold text-[#38455D]">
            EasyHRM Workspace Modules ({accessibleModules.length} of{" "}
            {REGISTERED_MODULES.length})
          </h2>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {accessibleModules.map((mod, idx) => {
            const Icon = mod.icon;
            const summary = summaryQueries[idx]?.data;
            const previewMetrics = summary?.metrics.slice(0, 2) ?? [];

            return (
              <div
                key={mod.id}
                className="hrm-card flex flex-col justify-between p-6 transition hover:shadow-lg"
              >
                <div>
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                        <Icon className="h-4 w-4" />
                      </span>
                      <h3 className="text-[15px] font-extrabold text-[#38455D]">
                        {mod.cardTitle}
                      </h3>
                    </div>
                    <span className="shrink-0 rounded-full bg-[#F6F5FB] px-3 py-1 text-[11px] font-bold text-[#64728C]">
                      Module {mod.moduleNumber}
                    </span>
                  </div>

                  <hr className="my-3.5 border-[#E8EAEF]" />

                  <p className="text-xs font-semibold leading-relaxed text-[#64728C]">
                    {mod.cardDescription}
                  </p>

                  {previewMetrics.length > 0 && (
                    <div className="mt-4 grid grid-cols-2 gap-3 rounded-2xl bg-[#F6F5FB] p-3.5">
                      {previewMetrics.map((metric) => (
                        <div key={metric.label}>
                          <div className="text-[11px] font-bold text-[#64728C]">
                            {metric.label}
                          </div>
                          <div className="mt-0.5 text-base font-extrabold text-[#38455D]">
                            {metric.value}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="mt-5 flex items-center justify-end border-t border-[#E8EAEF] pt-4">
                  <Link
                    to={mod.basePath}
                    className="inline-flex items-center gap-1.5 rounded-full bg-[#FFF3E8] px-4 py-1.5 text-xs font-extrabold text-[#FF7B1D] transition hover:bg-[#FF7B1D] hover:text-white"
                  >
                    Open {mod.groupLabel}
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
