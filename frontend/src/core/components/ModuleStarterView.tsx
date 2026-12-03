import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, Code2, Database, FolderGit2 } from "lucide-react";
import { apiFetch } from "../api/client";
import type { ModuleStarterSummary } from "../types";

interface ModuleStarterViewProps {
  endpoint: string;
  backendFolder: string;
  frontendFolder: string;
}

export function ModuleStarterView({
  endpoint,
  backendFolder,
  frontendFolder,
}: ModuleStarterViewProps) {
  const { data, isLoading, error } = useQuery({
    queryKey: ["starter-summary", endpoint],
    queryFn: () => apiFetch<ModuleStarterSummary>(endpoint),
  });

  if (isLoading) {
    return (
      <div className="oxd-card flex items-center gap-3 p-8 text-sm font-semibold text-[#64728C]">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-[#FF7B1D] border-t-transparent" />
        Fetching live module starter data...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-[20px] border border-[#F35C17]/30 bg-[#FFF3E8] p-6 text-sm font-bold text-[#D9430E]">
        Could not load module summary: {(error as Error)?.message ?? "Unknown error"}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* OXD Paper Header Container */}
      <div className="oxd-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
                {data.owner_slot} Workspace
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F1F9E8] px-3 py-1 text-xs font-extrabold text-[#5B9814]">
                <Database className="h-3.5 w-3.5 text-[#76BC21]" />
                Live Seeded DB Connected
              </span>
            </div>
            <h1 className="mt-3 text-xl font-extrabold tracking-tight text-[#38455D]">
              {data.module_name}
            </h1>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              Phase 0 Starter Skeleton — extend this module inside your isolated folders
              without merge conflicts.
            </p>
          </div>

          <div className="rounded-2xl border border-[#E8EAEF] bg-[#F6F5FB] px-4 py-3 text-xs text-[#64728C]">
            <div className="flex items-center gap-1.5 font-extrabold text-[#38455D]">
              <Code2 className="h-4 w-4 text-[#FF7B1D]" />
              API Prefix:{" "}
              <code className="rounded-full bg-white px-2 py-0.5 font-mono text-[11px] text-[#FF7B1D]">
                {data.api_prefix}
              </code>
            </div>
            <div className="mt-1.5 flex items-center gap-1.5 font-semibold">
              <FolderGit2 className="h-3.5 w-3.5 text-[#9AA5B8]" />
              <span>{backendFolder}</span>
            </div>
            <div className="mt-0.5 flex items-center gap-1.5 font-semibold">
              <FolderGit2 className="h-3.5 w-3.5 text-[#9AA5B8]" />
              <span>{frontendFolder}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Live DB Proof Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {data.metrics.map((m) => (
          <div key={m.label} className="oxd-card p-5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                {m.label}
              </span>
              <span className="h-2 w-2 rounded-full bg-[#FF7B1D]" />
            </div>
            <div className="mt-2.5 text-2xl font-extrabold text-[#38455D]">
              {m.value}
            </div>
            <div className="mt-1 text-xs font-semibold text-[#64728C]">
              {m.hint}
            </div>
          </div>
        ))}
      </div>

      {/* Specification Deliverable Checklist */}
      <div className="oxd-card p-6">
        <h2 className="text-[15px] font-extrabold text-[#38455D]">
          {data.owner_slot} Implementation Checklist (Stage 1+)
        </h2>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          Add your new pages &amp; sidebar items in{" "}
          <code className="rounded-md bg-[#F6F5FB] px-1.5 py-0.5 font-mono text-[#38455D]">
            {frontendFolder}/index.tsx
          </code>{" "}
          and your FastAPI endpoints in{" "}
          <code className="rounded-md bg-[#F6F5FB] px-1.5 py-0.5 font-mono text-[#38455D]">
            {backendFolder}/router.py
          </code>
          .
        </p>

        <hr className="my-4 border-[#E8EAEF]" />

        <div className="divide-y divide-[#E8EAEF]">
          {data.roadmap.map((item) => (
            <div key={item.spec_id} className="flex items-start gap-3 py-3.5">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[#76BC21]" />
              <div>
                <div className="text-sm font-extrabold text-[#38455D]">
                  <span className="mr-2 inline-block rounded-full bg-[#FFF3E8] px-2.5 py-0.5 font-mono text-[11px] font-bold text-[#FF7B1D]">
                    {item.spec_id}
                  </span>
                  {item.title}
                </div>
                <p className="mt-1 text-xs font-semibold text-[#64728C]">
                  {item.summary}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
