import { useMemo, useState, type Dispatch, type SetStateAction } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { talentApi } from "../api";
import type { Checklist, ChecklistPage } from "../types";

const GROUP_LABEL: Record<string, string> = {
  HR: "HR",
  IT: "IT",
  DEPARTMENT: "Department",
};

type StatusFilter = "" | "OPEN" | "COMPLETE";

function matchesFilters(
  checklist: Checklist,
  search: string,
  statusFilter: StatusFilter,
  department: string
): boolean {
  if (statusFilter === "OPEN" && checklist.status === "COMPLETE") return false;
  if (statusFilter === "COMPLETE" && checklist.status !== "COMPLETE") return false;
  if (department && checklist.department_name !== department) return false;
  const q = search.trim().toLowerCase();
  if (!q) return true;
  return (
    checklist.employee_name.toLowerCase().includes(q) ||
    checklist.employee_code.toLowerCase().includes(q) ||
    checklist.department_name.toLowerCase().includes(q)
  );
}

function ChecklistBody({
  checklist,
  pendingId,
  onComplete,
}: {
  checklist: Checklist;
  pendingId?: number | null;
  onComplete?: (itemId: number) => void;
}) {
  return (
    <ul className="mt-3 space-y-3">
      {checklist.tasks.map((task) => (
        <li key={task.id} className="rounded-2xl bg-[#F6F5FB] px-4 py-3">
          <div>
            <p className="text-xs font-extrabold text-[#38455D]">
              {GROUP_LABEL[task.owner_group] ?? task.owner_group} · {task.title}
              {task.status === "DONE" ? " · Done" : ""}
            </p>
            <p className="text-[11px] font-semibold text-[#64728C]">
              {task.assignee_name ? `Owner: ${task.assignee_name}` : "Owner: HR"}
            </p>
          </div>
          <ul className="mt-2 space-y-1.5">
            {(task.items ?? []).map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2"
              >
                <p className="text-xs font-semibold text-[#38455D]">
                  {item.title}
                  {item.status === "DONE" ? " · Done" : ""}
                </p>
                {item.can_complete && onComplete && (
                  <button
                    type="button"
                    className="hrm-btn-main py-1.5 text-xs"
                    disabled={pendingId === item.id}
                    onClick={(event) => {
                      event.stopPropagation();
                      onComplete(item.id);
                    }}
                  >
                    {pendingId === item.id ? "Saving..." : "Mark done"}
                  </button>
                )}
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ul>
  );
}

function ChecklistRow({
  checklist,
  expanded,
  onToggle,
  pendingId,
  onComplete,
}: {
  checklist: Checklist;
  expanded: boolean;
  onToggle: () => void;
  pendingId: number | null;
  onComplete: (itemId: number) => void;
}) {
  const isComplete = checklist.status === "COMPLETE";
  return (
    <article className="rounded-2xl border border-[#E8EAEF]">
      <button
        type="button"
        className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left"
        onClick={onToggle}
        aria-expanded={expanded}
      >
        <div className="flex min-w-0 items-center gap-2">
          {expanded ? (
            <ChevronDown className="h-4 w-4 shrink-0 text-[#64728C]" />
          ) : (
            <ChevronRight className="h-4 w-4 shrink-0 text-[#64728C]" />
          )}
          <div className="min-w-0">
            <h3 className="truncate text-sm font-extrabold text-[#38455D]">{checklist.employee_name}</h3>
            <p className="truncate text-[11px] font-semibold text-[#64728C]">
              {checklist.employee_code} · {checklist.department_name}
            </p>
          </div>
        </div>
        <span className="shrink-0 rounded-full bg-[#F6F5FB] px-2.5 py-1 text-[10px] font-extrabold text-[#38455D]">
          {isComplete ? "Complete" : "Open"}
        </span>
      </button>
      {expanded && (
        <div className="border-t border-[#E8EAEF] px-4 pb-4">
          <ChecklistBody checklist={checklist} pendingId={pendingId} onComplete={onComplete} />
        </div>
      )}
    </article>
  );
}

function ChecklistBoard({
  title,
  emptyText,
  items,
  pendingId,
  onComplete,
  expandedIds,
  onToggle,
}: {
  title: string;
  emptyText: string;
  items: Checklist[];
  pendingId: number | null;
  onComplete: (itemId: number) => void;
  expandedIds: Set<number>;
  onToggle: (id: number) => void;
}) {
  const openItems = items.filter((item) => item.status !== "COMPLETE");
  const completeItems = items.filter((item) => item.status === "COMPLETE");

  return (
    <section className="hrm-card space-y-4 p-6">
      <div>
        <h2 className="text-sm font-extrabold text-[#38455D]">{title}</h2>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          {`${openItems.length} open · ${completeItems.length} complete`}
        </p>
      </div>

      {items.length === 0 && <p className="text-xs font-semibold text-[#64728C]">{emptyText}</p>}

      {openItems.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Open</h3>
          {openItems.map((checklist) => (
            <ChecklistRow
              key={checklist.id}
              checklist={checklist}
              expanded={expandedIds.has(checklist.id)}
              onToggle={() => onToggle(checklist.id)}
              pendingId={pendingId}
              onComplete={onComplete}
            />
          ))}
        </div>
      )}

      {completeItems.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Complete</h3>
          {completeItems.map((checklist) => (
            <ChecklistRow
              key={checklist.id}
              checklist={checklist}
              expanded={expandedIds.has(checklist.id)}
              onToggle={() => onToggle(checklist.id)}
              pendingId={pendingId}
              onComplete={onComplete}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function filterPage(
  data: ChecklistPage | undefined,
  search: string,
  statusFilter: StatusFilter,
  department: string
): Checklist[] {
  return (data?.items ?? []).filter((item) => matchesFilters(item, search, statusFilter, department));
}

export function ChecklistsPage() {
  const { user } = useAuth();
  if (!user) return null;
  return user.role === "EMPLOYEE"
    ? <MyOnboarding key={user.id} userId={user.id} />
    : <ManageChecklists key={user.id} userId={user.id} />;
}

function MyOnboarding({ userId }: { userId: number }) {
  const onboarding = useQuery({
    queryKey: ["talent", "onboarding", userId, "self"],
    queryFn: () => talentApi.listOnboarding(),
  });
  const checklist = onboarding.data?.items[0];
  const tasks = checklist?.tasks.flatMap((task) => task.items ?? []) ?? [];
  const completed = tasks.filter((item) => item.status === "DONE").length;

  return (
    <section className="hrm-card space-y-3 p-6">
      <h1 className="text-lg font-extrabold text-[#38455D]">My Onboarding</h1>
      {onboarding.isPending && <p role="status" className="text-sm">Loading your onboarding checklist…</p>}
      {onboarding.isError && <p role="alert" className="text-sm text-red-700">{onboarding.error.message}</p>}
      {onboarding.data && !checklist && <p className="text-sm text-slate-600">You have no onboarding checklist.</p>}
      {checklist && (
        <>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold">
              {checklist.status === "COMPLETE" ? "Complete" : "In progress"}
            </span>
            {tasks.length > 0 && <span>{completed} of {tasks.length} steps complete</span>}
          </div>
          <ChecklistBody checklist={checklist} />
        </>
      )}
    </section>
  );
}

function ManageChecklists({ userId }: { userId: number }) {
  const [params] = useSearchParams();
  const employeeParam = params.get("employee");
  const employeeId = employeeParam && /^\d+$/.test(employeeParam) ? Number(employeeParam) : undefined;
  const qc = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const [pendingId, setPendingId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("");
  const [department, setDepartment] = useState("");
  const [expandedOnboarding, setExpandedOnboarding] = useState<Set<number>>(() => new Set());
  const [expandedOffboarding, setExpandedOffboarding] = useState<Set<number>>(() => new Set());

  const onboarding = useQuery({
    queryKey: ["talent", "onboarding", userId, employeeId ?? "all"],
    queryFn: () => talentApi.listOnboarding(employeeId),
  });
  const offboarding = useQuery({
    queryKey: ["talent", "offboarding", userId, employeeId ?? "all"],
    queryFn: () => talentApi.listOffboarding(employeeId),
  });

  const departmentOptions = useMemo(() => {
    const names = new Set<string>();
    for (const item of [...(onboarding.data?.items ?? []), ...(offboarding.data?.items ?? [])]) {
      if (item.department_name) names.add(item.department_name);
    }
    return [...names].sort((a, b) => a.localeCompare(b));
  }, [onboarding.data, offboarding.data]);

  const onboardingItems = useMemo(
    () => filterPage(onboarding.data, search, statusFilter, department),
    [onboarding.data, search, statusFilter, department]
  );
  const offboardingItems = useMemo(
    () => filterPage(offboarding.data, search, statusFilter, department),
    [offboarding.data, search, statusFilter, department]
  );

  const complete = useMutation({
    mutationFn: (input: { kind: "onboarding" | "offboarding"; itemId: number }) =>
      input.kind === "onboarding"
        ? talentApi.completeOnboardingItem(input.itemId)
        : talentApi.completeOffboardingItem(input.itemId),
    onMutate: (input) => {
      setError(null);
      setPendingId(input.itemId);
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["talent", "onboarding"] });
      await qc.invalidateQueries({ queryKey: ["talent", "offboarding"] });
    },
    onError: (cause) => setError((cause as Error).message),
    onSettled: () => setPendingId(null),
  });

  function toggleExpanded(setter: Dispatch<SetStateAction<Set<number>>>, id: number) {
    setter((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const onboardingEmpty = onboarding.data?.items.length
    ? "No onboarding checklists match these filters."
    : "No onboarding checklists yet. Hiring a candidate opens one.";
  const offboardingEmpty = offboarding.data?.items.length
    ? "No offboarding checklists match these filters."
    : "No offboarding checklists yet. Terminating an employee in Core HR opens one.";

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <h1 className="text-lg font-extrabold text-[#38455D]">Onboarding & Offboarding</h1>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          HR, IT, and the department mark their coordination steps. Completing a list does not change the
          employee record.
        </p>
        {employeeId && (
          <p className="mt-3 text-xs font-extrabold text-[#38455D]">
            Showing employee #{employeeId}.{" "}
            <Link to="/talent/checklists" className="text-[#FF7B1D]">
              Show every checklist
            </Link>
          </p>
        )}
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name or employee code"
              className="hrm-input pl-9 text-xs"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as StatusFilter)}
            className="hrm-input text-xs"
            aria-label="Status filter"
          >
            <option value="">Open or complete</option>
            <option value="OPEN">Open</option>
            <option value="COMPLETE">Complete</option>
          </select>
          <select
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className="hrm-input text-xs"
            aria-label="Department filter"
          >
            <option value="">All departments</option>
            {departmentOptions.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {(onboarding.error || offboarding.error || error) && (
        <p className="rounded-2xl bg-[#FFF1EC] px-4 py-3 text-xs font-bold text-[#D9430E]">
          {error ?? ((onboarding.error || offboarding.error) as Error).message}
        </p>
      )}
      {(onboarding.isLoading || offboarding.isLoading) && (
        <p className="text-xs font-semibold text-[#64728C]">Loading checklists...</p>
      )}
      <ChecklistBoard
        title="Onboarding"
        emptyText={onboardingEmpty}
        items={onboardingItems}
        pendingId={pendingId}
        onComplete={(itemId) => complete.mutate({ kind: "onboarding", itemId })}
        expandedIds={expandedOnboarding}
        onToggle={(id) => toggleExpanded(setExpandedOnboarding, id)}
      />
      <ChecklistBoard
        title="Offboarding"
        emptyText={offboardingEmpty}
        items={offboardingItems}
        pendingId={pendingId}
        onComplete={(itemId) => complete.mutate({ kind: "offboarding", itemId })}
        expandedIds={expandedOffboarding}
        onToggle={(id) => toggleExpanded(setExpandedOffboarding, id)}
      />
    </div>
  );
}
