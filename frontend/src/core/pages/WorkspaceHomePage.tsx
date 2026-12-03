import { Link } from "react-router-dom";
import { useQueries } from "@tanstack/react-query";
import {
  ArrowRight,
  Briefcase,
  ClipboardCheck,
  Clock,
  Layers,
  Mail,
  ShieldCheck,
  Zap,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { apiFetch } from "../api/client";
import { REGISTERED_MODULES } from "../../modules/registry";
import type { ModuleStarterSummary } from "../types";

const ACTION_ICON_TONES = [
  "bg-[#F1F9E8] text-[#64A319]",
  "bg-[#FFF3E8] text-[#FF7B1D]",
  "bg-[#E0F2FE] text-[#0284C7]",
  "bg-[#FEF3C7] text-[#D97706]",
];

export function WorkspaceHomePage() {
  const { user } = useAuth();
  if (!user) return null;

  const initials = user.full_name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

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

  // Collect 1 live headline metric from each accessible module for the OXD "My Actions" widget
  const actionHighlights = accessibleModules.map((mod, idx) => {
    const firstMetric = summaryQueries[idx]?.data?.metrics?.[0];
    return {
      mod,
      metricLabel: firstMetric?.label ?? mod.groupLabel,
      metricValue: firstMetric?.value ?? "Live",
      tone: ACTION_ICON_TONES[idx % ACTION_ICON_TONES.length],
    };
  });

  return (
    <div className="space-y-6">
      {/* 1. OrangeHRM 3-Column Dashboard Widget Row (Time at Work · My Actions · Quick Launch) */}
      <section className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
        {/* Widget A: Time at Work / Active Employee Profile */}
        <div className="oxd-card flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                <Clock className="h-4 w-4" />
              </span>
              <h2 className="text-[14px] font-extrabold text-[#38455D]">
                Time at Work
              </h2>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />

            <div className="flex items-center gap-3.5">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#FF920B] to-[#F35C17] text-sm font-extrabold text-white shadow-sm">
                {initials}
              </div>
              <div className="min-w-0">
                <div className="truncate text-[15px] font-extrabold text-[#38455D]">
                  {user.full_name}
                </div>
                <div className="truncate text-xs font-semibold text-[#64728C]">
                  {user.job_title ?? "Team Member"}
                </div>
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between rounded-2xl bg-[#F6F5FB] px-4 py-3">
              <div>
                <div className="text-[11px] font-bold uppercase tracking-wider text-[#64728C]">
                  Workforce Status
                </div>
                <div className="mt-0.5 flex items-center gap-1.5 text-xs font-extrabold text-[#38455D]">
                  <span className="h-2 w-2 rounded-full bg-[#76BC21]" />
                  Active Session · {user.department_name ?? "HQ"}
                </div>
              </div>
              <Link
                to="/core-hr"
                title="Open Core HR"
                className="flex h-9 w-9 items-center justify-center rounded-full bg-[#FF7B1D] text-white shadow-sm transition hover:bg-[#e8660c]"
              >
                <Briefcase className="h-4 w-4" />
              </Link>
            </div>
          </div>

          <div className="mt-4 flex items-center justify-between border-t border-[#E8EAEF] pt-3 text-xs">
            <span className="inline-flex items-center gap-1.5 truncate font-semibold text-[#64728C]">
              <Mail className="h-3.5 w-3.5 shrink-0 text-[#9AA5B8]" />
              <span className="truncate">{user.email}</span>
            </span>
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[#F1F9E8] px-2.5 py-0.5 text-[11px] font-extrabold text-[#5B9814]">
              <ShieldCheck className="h-3 w-3" />
              {user.role}
            </span>
          </div>
        </div>

        {/* Widget B: My Actions & Live Pulse (matches MyActionSummaryWidget.vue) */}
        <div className="oxd-card flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                <ClipboardCheck className="h-4 w-4" />
              </span>
              <h2 className="text-[14px] font-extrabold text-[#38455D]">
                My Actions &amp; Live Summary
              </h2>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />

            <div className="space-y-2.5">
              {actionHighlights.map(({ mod, metricLabel, metricValue, tone }) => {
                const Icon = mod.icon;
                return (
                  <Link
                    key={mod.id}
                    to={mod.basePath}
                    className="group flex items-center gap-3 rounded-xl px-2 py-1.5 transition hover:bg-[#F6F5FB]"
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${tone}`}
                    >
                      <Icon className="h-4 w-4" />
                    </span>
                    <div className="min-w-0 flex-1 text-xs">
                      <span className="font-extrabold text-[#38455D] group-hover:text-[#FF7B1D]">
                        ({metricValue})
                      </span>{" "}
                      <span className="font-semibold text-[#64728C]">
                        {metricLabel}
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          </div>

          <div className="mt-4 border-t border-[#E8EAEF] pt-3 text-[11px] font-semibold text-[#64728C]">
            Showing live records from {accessibleModules.length} authorized
            modules
          </div>
        </div>

        {/* Widget C: Quick Launch (matches QuickLaunchWidget.vue) */}
        <div className="oxd-card flex flex-col justify-between p-5 md:col-span-2 xl:col-span-1">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#FFF3E8] text-[#FF7B1D]">
                <Zap className="h-4 w-4" />
              </span>
              <h2 className="text-[14px] font-extrabold text-[#38455D]">
                Quick Launch
              </h2>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />

            <div className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-3">
              {accessibleModules.map((mod) => {
                const Icon = mod.icon;
                return (
                  <Link
                    key={mod.id}
                    to={mod.basePath}
                    className="group flex flex-col items-center rounded-2xl p-2.5 text-center transition hover:bg-[#FFF9F4]"
                  >
                    <span className="flex h-12 w-12 items-center justify-center rounded-full bg-[#F6F5FB] text-[#64728C] transition group-hover:bg-[#FFF3E8] group-hover:text-[#FF7B1D]">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="mt-2 line-clamp-2 text-[11px] font-bold leading-tight text-[#64728C] group-hover:text-[#38455D]">
                      {mod.groupLabel}
                    </span>
                  </Link>
                );
              })}
            </div>
          </div>

          <div className="mt-4 border-t border-[#E8EAEF] pt-3 text-[11px] font-semibold text-[#64728C]">
            1-click shortcuts filtered for role{" "}
            <span className="font-extrabold text-[#38455D]">{user.role}</span>
          </div>
        </div>
      </section>

      {/* 2. Platform Module Cards (OXD Paper Containers) */}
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
                className="oxd-card flex flex-col justify-between p-6 transition hover:shadow-lg"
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

      {/* 3. Optional Plug-In Module Widgets (Stage 1+ homeWidget extension hook) */}
      {plugInWidgets.length > 0 && (
        <section className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {plugInWidgets.map(({ id, Widget }) => (
            <Widget key={id} />
          ))}
        </section>
      )}
    </div>
  );
}
