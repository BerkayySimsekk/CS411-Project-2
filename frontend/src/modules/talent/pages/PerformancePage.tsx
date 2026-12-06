import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, MoreVertical, Search, Target } from "lucide-react";
import { useAuth } from "../../../core/auth/AuthContext";
import { talentApi } from "../api";
import { DEFAULT_REVIEW_PERIOD, type GoalOKR, type PerformanceReview } from "../types";

const PERIODS = ["2026-H1", "2026-H2"];
type PerformanceTab = "goals" | "reviews" | "feedback";

type GoalStatusFilter = "" | "OPEN" | "DONE" | "MISSED" | "OVERDUE";
type GoalScopeFilter = "" | "PERSONAL" | "TEAM" | "COMPANY";
type ReviewScoreFilter = "" | "HIGH" | "MID" | "LOW";

function matchesGoalFilters(
  goal: GoalOKR,
  search: string,
  status: GoalStatusFilter,
  scope: GoalScopeFilter,
  department: string
): boolean {
  if (status === "OVERDUE") {
    if (!goal.is_overdue) return false;
  } else if (status && goal.status !== status) {
    return false;
  }
  if (scope && goal.scope !== scope) return false;
  if (department && goal.department_name !== department) return false;
  const q = search.trim().toLowerCase();
  if (!q) return true;
  return [
    goal.title,
    goal.target_text,
    goal.employee_name,
    goal.employee_code,
    goal.department_name,
    goal.metric_label ?? "",
  ]
    .join(" ")
    .toLowerCase()
    .includes(q);
}

function matchesReviewFilters(
  review: PerformanceReview,
  search: string,
  department: string,
  scoreBand: ReviewScoreFilter
): boolean {
  if (department && review.department_name !== department) return false;
  if (scoreBand === "HIGH" && review.performance_score < 4) return false;
  if (scoreBand === "MID" && (review.performance_score < 3 || review.performance_score >= 4)) {
    return false;
  }
  if (scoreBand === "LOW" && review.performance_score >= 3) return false;
  const q = search.trim().toLowerCase();
  if (!q) return true;
  return [
    review.employee_name,
    review.employee_code,
    review.department_name,
    review.reviewer_name ?? "",
    review.summary ?? "",
  ]
    .join(" ")
    .toLowerCase()
    .includes(q);
}

export function PerformancePage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [period, setPeriod] = useState(DEFAULT_REVIEW_PERIOD);
  const [employeeId, setEmployeeId] = useState<string>("");
  const [activeTab, setActiveTab] = useState<PerformanceTab>("goals");
  const [error, setError] = useState<string | null>(null);
  const [goalSearch, setGoalSearch] = useState("");
  const [goalStatus, setGoalStatus] = useState<GoalStatusFilter>("");
  const [goalScope, setGoalScope] = useState<GoalScopeFilter>("");
  const [goalDepartment, setGoalDepartment] = useState("");
  const [reviewSearch, setReviewSearch] = useState("");
  const [reviewDepartment, setReviewDepartment] = useState("");
  const [reviewScore, setReviewScore] = useState<ReviewScoreFilter>("");
  const [expandedGoalId, setExpandedGoalId] = useState<number | null>(null);
  const [goalMenuId, setGoalMenuId] = useState<number | null>(null);
  const [extendGoalId, setExtendGoalId] = useState<number | null>(null);
  const [extendDays, setExtendDays] = useState("14");
  const [goalFormOpen, setGoalFormOpen] = useState(false);

  const [goalForm, setGoalForm] = useState({
    assign_to: "self",
    title: "",
    target_text: "",
    metric_label: "",
    metric_target: "",
    metric_current: "0",
    due_date: "",
    progress_pct: "0",
  });
  const [reviewForm, setReviewForm] = useState({
    performance_score: "4",
    potential_score: "4",
    summary: "",
  });
  const [feedbackForm, setFeedbackForm] = useState({
    subject_employee_id: "",
    relationship: "PEER" as "PEER" | "MANAGER",
    score: "4",
    comment: "",
  });

  const selectedEmployeeId = employeeId ? Number(employeeId) : undefined;
  const isHr = user?.role === "HR_ADMIN";
  const isManager = user?.role === "MANAGER";

  const people = useQuery({
    queryKey: ["talent", "performance", "employees"],
    queryFn: () => talentApi.listPerformanceEmployees(),
  });
  const goals = useQuery({
    queryKey: ["talent", "performance", "goals", period, selectedEmployeeId ?? "all"],
    queryFn: () => talentApi.listGoals(period, selectedEmployeeId),
  });
  const reviews = useQuery({
    queryKey: ["talent", "performance", "reviews", period, selectedEmployeeId ?? "all"],
    queryFn: () => talentApi.listReviews(period, selectedEmployeeId),
  });
  const feedback = useQuery({
    queryKey: ["talent", "performance", "feedback", period, selectedEmployeeId ?? "all"],
    queryFn: () => talentApi.listFeedback360(period, selectedEmployeeId),
  });
  const goalContext = useQuery({
    queryKey: ["talent", "performance", "goal-context", expandedGoalId],
    queryFn: () => talentApi.getGoalContext(expandedGoalId as number),
    enabled: expandedGoalId != null,
  });

  const reports = useMemo(
    () => (people.data?.items ?? []).filter((item) => item.is_report),
    [people.data]
  );
  const feedbackTargets = useMemo(
    () => (people.data?.items ?? []).filter((item) => !item.is_self),
    [people.data]
  );
  const filteredGoals = useMemo(
    () =>
      (goals.data?.items ?? []).filter((goal) =>
        matchesGoalFilters(goal, goalSearch, goalStatus, goalScope, goalDepartment)
      ),
    [goals.data, goalSearch, goalStatus, goalScope, goalDepartment]
  );
  const filteredReviews = useMemo(
    () =>
      (reviews.data?.items ?? []).filter((review) =>
        matchesReviewFilters(review, reviewSearch, reviewDepartment, reviewScore)
      ),
    [reviews.data, reviewSearch, reviewDepartment, reviewScore]
  );
  const goalDepartments = useMemo(() => {
    const names = new Set(
      (goals.data?.items ?? []).map((item) => item.department_name).filter(Boolean)
    );
    return [...names].sort((a, b) => a.localeCompare(b));
  }, [goals.data]);
  const reviewDepartments = useMemo(() => {
    const names = new Set(
      (reviews.data?.items ?? []).map((item) => item.department_name).filter(Boolean)
    );
    return [...names].sort((a, b) => a.localeCompare(b));
  }, [reviews.data]);

  function refresh() {
    void qc.invalidateQueries({ queryKey: ["talent", "performance"] });
  }

  const createGoal = useMutation({
    mutationFn: () => {
      const assign = goalForm.assign_to;
      let audience: "SELF" | "EMPLOYEE" | "TEAM" | "EVERYONE" = "SELF";
      let employee_id: number | undefined;
      if (assign === "team") {
        audience = "TEAM";
      } else if (assign === "everyone") {
        audience = "EVERYONE";
      } else if (assign.startsWith("employee:")) {
        audience = "EMPLOYEE";
        employee_id = Number(assign.slice("employee:".length));
      }
      return talentApi.createGoal({
        review_period: period,
        title: goalForm.title,
        target_text: goalForm.target_text,
        metric_label: goalForm.metric_label || undefined,
        metric_target: goalForm.metric_target ? Number(goalForm.metric_target) : undefined,
        metric_current: goalForm.metric_current ? Number(goalForm.metric_current) : undefined,
        due_date: goalForm.due_date || undefined,
        progress_pct: Number(goalForm.progress_pct),
        audience,
        employee_id,
      });
    },
    onSuccess: () => {
      setGoalForm({
        assign_to: isHr || isManager ? goalForm.assign_to : "self",
        title: "",
        target_text: "",
        metric_label: "",
        metric_target: "",
        metric_current: "0",
        due_date: "",
        progress_pct: "0",
      });
      setGoalFormOpen(false);
      setError(null);
      refresh();
    },
    onError: (cause) => setError((cause as Error).message),
  });

  const updateGoal = useMutation({
    mutationFn: (input: {
      id: number;
      progress_pct?: number;
      metric_current?: number;
      status?: string;
      overdue_action?: "extend" | "carry_next" | "mark_missed";
      extend_days?: number;
    }) =>
      talentApi.updateGoal(input.id, {
        progress_pct: input.progress_pct,
        metric_current: input.metric_current,
        status: input.status,
        overdue_action: input.overdue_action,
        extend_days: input.extend_days,
      }),
    onSuccess: () => {
      setError(null);
      setExtendGoalId(null);
      setGoalMenuId(null);
      void qc.invalidateQueries({ queryKey: ["talent", "performance", "goal-context"] });
      refresh();
    },
    onError: (cause) => setError((cause as Error).message),
  });

  const saveReview = useMutation({
    mutationFn: async () => {
      if (!selectedEmployeeId) throw new Error("Pick an employee to review.");
      const existing = reviews.data?.items.find((item) => item.employee_id === selectedEmployeeId);
      const body = {
        performance_score: Number(reviewForm.performance_score),
        potential_score: Number(reviewForm.potential_score),
        summary: reviewForm.summary || undefined,
      };
      if (existing) return talentApi.updateReview(existing.id, body);
      return talentApi.createReview({
        employee_id: selectedEmployeeId,
        review_period: period,
        ...body,
      });
    },
    onSuccess: () => {
      setError(null);
      refresh();
    },
    onError: (cause) => setError((cause as Error).message),
  });

  const createFeedback = useMutation({
    mutationFn: () =>
      talentApi.createFeedback360({
        subject_employee_id: Number(feedbackForm.subject_employee_id),
        review_period: period,
        relationship: feedbackForm.relationship,
        score: Number(feedbackForm.score),
        comment: feedbackForm.comment || undefined,
      }),
    onSuccess: () => {
      setFeedbackForm({ subject_employee_id: "", relationship: "PEER", score: "4", comment: "" });
      setError(null);
      refresh();
    },
    onError: (cause) => setError((cause as Error).message),
  });

  const canWriteReview =
    (isHr || isManager) &&
    !!selectedEmployeeId &&
    (isHr || reports.some((item) => item.id === selectedEmployeeId));

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <div className="flex items-center gap-2">
          <Target className="h-5 w-5 text-[#FF7B1D]" />
          <h1 className="text-lg font-extrabold text-[#38455D]">Performance & Goals</h1>
        </div>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          Set OKRs, record manager reviews, and submit 360 feedback for the selected period.
        </p>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          <select
            className="hrm-input text-xs"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            aria-label="Review period"
          >
            {PERIODS.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
          <select
            className="hrm-input text-xs"
            value={employeeId}
            onChange={(e) => setEmployeeId(e.target.value)}
            aria-label="Employee filter"
          >
            <option value="">Everyone in my scope</option>
            {(people.data?.items ?? []).map((item) => (
              <option key={item.id} value={item.id}>
                {item.full_name} · {item.employee_code}
                {item.is_self ? " (me)" : ""}
                {item.is_report ? " (report)" : ""}
              </option>
            ))}
          </select>
        </div>
        <div className="mt-4 flex flex-wrap gap-1 border-b border-[#E8EAEF]">
          {(
            [
              ["goals", "Goals", filteredGoals.length],
              ["reviews", "Reviews", filteredReviews.length],
              ["feedback", "360 feedback", feedback.data?.items.length ?? 0],
            ] as const
          ).map(([id, label, count]) => (
            <button
              key={id}
              type="button"
              className={
                activeTab === id
                  ? "border-b-2 border-[#FF7B1D] px-3 py-2 text-xs font-extrabold text-[#FF7B1D]"
                  : "border-b-2 border-transparent px-3 py-2 text-xs font-extrabold text-[#64728C]"
              }
              onClick={() => setActiveTab(id)}
              aria-pressed={activeTab === id}
            >
              {label} · {count}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="rounded-2xl bg-[#FFF1EC] px-4 py-3 text-xs font-bold text-[#D9430E]">{error}</p>}

      {activeTab === "goals" && (
      <section className="hrm-card space-y-4 p-6">
        <div>
          <h2 className="text-sm font-extrabold text-[#38455D]">Goals</h2>
          <p className="mt-1 text-xs font-semibold text-[#64728C]">
            Employees set personal goals. Managers can assign to a report or the whole team. HR can
            assign to anyone or everyone company-wide. Open a goal to see every assignee and their
            period review beside goal progress.
          </p>
        </div>
        {!goalFormOpen ? (
          <button type="button" className="hrm-btn-main py-2 text-xs" onClick={() => setGoalFormOpen(true)}>
            Add goal
          </button>
        ) : (
        <form
          className="space-y-3"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            createGoal.mutate();
          }}
        >
          {(isHr || isManager) && (
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                Assign to
              </span>
              <select
                className="hrm-input text-xs"
                value={goalForm.assign_to}
                onChange={(e) => setGoalForm({ ...goalForm, assign_to: e.target.value })}
                required
              >
                <option value="self">Myself</option>
                {isManager &&
                  reports.map((item) => (
                    <option key={item.id} value={`employee:${item.id}`}>
                      {item.full_name} · {item.employee_code}
                    </option>
                  ))}
                {isManager && <option value="team">Entire team (shared)</option>}
                {isHr &&
                  (people.data?.items ?? [])
                    .filter((item) => !item.is_self)
                    .map((item) => (
                      <option key={item.id} value={`employee:${item.id}`}>
                        {item.full_name} · {item.employee_code}
                      </option>
                    ))}
                {isHr && <option value="everyone">Everyone (company-wide)</option>}
              </select>
            </label>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Goal title</span>
              <input
                className="hrm-input text-xs"
                placeholder="e.g. Incident backlog"
                value={goalForm.title}
                onChange={(e) => setGoalForm({ ...goalForm, title: e.target.value })}
                required
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Due date</span>
              <input
                className="hrm-input text-xs"
                type="date"
                value={goalForm.due_date}
                onChange={(e) => setGoalForm({ ...goalForm, due_date: e.target.value })}
              />
            </label>
          </div>
          <label className="block space-y-1">
            <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
              Success criteria
            </span>
            <textarea
              className="hrm-input min-h-[72px] text-xs"
              placeholder="e.g. Close two high-priority incidents without reopen"
              value={goalForm.target_text}
              onChange={(e) => setGoalForm({ ...goalForm, target_text: e.target.value })}
              required
            />
          </label>
          <div className="grid gap-3 md:grid-cols-4">
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                What you count
              </span>
              <input
                className="hrm-input text-xs"
                placeholder="e.g. P1 incidents closed"
                value={goalForm.metric_label}
                onChange={(e) => setGoalForm({ ...goalForm, metric_label: e.target.value })}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                Target to reach
              </span>
              <input
                className="hrm-input text-xs"
                type="number"
                min={0.1}
                step="any"
                placeholder="e.g. 2"
                value={goalForm.metric_target}
                onChange={(e) => {
                  const metric_target = e.target.value;
                  const targetNum = Number(metric_target);
                  const currentNum = Number(goalForm.metric_current);
                  const next = { ...goalForm, metric_target };
                  if (
                    metric_target &&
                    Number.isFinite(targetNum) &&
                    Number.isFinite(currentNum) &&
                    currentNum > targetNum
                  ) {
                    next.metric_current = String(targetNum);
                  }
                  setGoalForm(next);
                }}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                Completed so far
              </span>
              <input
                className="hrm-input text-xs"
                type="number"
                min={0}
                max={goalForm.metric_target || undefined}
                step="any"
                placeholder="e.g. 0"
                value={goalForm.metric_current}
                onChange={(e) => {
                  const raw = e.target.value;
                  const targetNum = Number(goalForm.metric_target);
                  const currentNum = Number(raw);
                  if (
                    goalForm.metric_target &&
                    Number.isFinite(targetNum) &&
                    Number.isFinite(currentNum) &&
                    currentNum > targetNum
                  ) {
                    setGoalForm({ ...goalForm, metric_current: String(targetNum) });
                    return;
                  }
                  setGoalForm({ ...goalForm, metric_current: raw });
                }}
              />
            </label>
            <label className="block space-y-1">
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                Progress %
              </span>
              <input
                className="hrm-input text-xs"
                type="number"
                min={0}
                max={100}
                value={goalForm.progress_pct}
                onChange={(e) => setGoalForm({ ...goalForm, progress_pct: e.target.value })}
              />
            </label>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={createGoal.isPending}>
              Save goal
            </button>
            <button
              type="button"
              className="hrm-btn-secondary py-2 text-xs"
              onClick={() => setGoalFormOpen(false)}
            >
              Cancel
            </button>
          </div>
        </form>
        )}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="relative md:col-span-1">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={goalSearch}
              onChange={(e) => setGoalSearch(e.target.value)}
              placeholder="Search goals, name, or code"
              className="hrm-input pl-9 text-xs"
              aria-label="Search goals"
            />
          </div>
          <select
            className="hrm-input text-xs"
            value={goalStatus}
            onChange={(e) => setGoalStatus(e.target.value as GoalStatusFilter)}
            aria-label="Goal status filter"
          >
            <option value="">Any status</option>
            <option value="OPEN">Open</option>
            <option value="DONE">Done</option>
            <option value="MISSED">Missed</option>
            <option value="OVERDUE">Overdue</option>
          </select>
          <select
            className="hrm-input text-xs"
            value={goalScope}
            onChange={(e) => setGoalScope(e.target.value as GoalScopeFilter)}
            aria-label="Goal scope filter"
          >
            <option value="">All scopes</option>
            <option value="PERSONAL">Personal</option>
            <option value="TEAM">Team</option>
            <option value="COMPANY">Company</option>
          </select>
          <select
            className="hrm-input text-xs"
            value={goalDepartment}
            onChange={(e) => setGoalDepartment(e.target.value)}
            aria-label="Goal department filter"
          >
            <option value="">All departments</option>
            {goalDepartments.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-2">
          {(goals.data?.items ?? []).length === 0 && (
            <p className="text-xs font-semibold text-[#64728C]">No goals for this period yet.</p>
          )}
          {(goals.data?.items ?? []).length > 0 && filteredGoals.length === 0 && (
            <p className="text-xs font-semibold text-[#64728C]">No goals match these filters.</p>
          )}
          {filteredGoals.map((goal) => {
            const expanded = expandedGoalId === goal.id;
            return (
            <article key={goal.id} className="rounded-2xl border border-[#E8EAEF]">
              <div className="flex flex-wrap items-start justify-between gap-2 px-4 py-3">
                <button
                  type="button"
                  className="flex min-w-0 flex-1 items-start gap-2 text-left"
                  onClick={() => setExpandedGoalId(expanded ? null : goal.id)}
                  aria-expanded={expanded}
                >
                  {expanded ? (
                    <ChevronDown className="mt-0.5 h-4 w-4 shrink-0 text-[#64728C]" />
                  ) : (
                    <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-[#64728C]" />
                  )}
                  <div className="min-w-0">
                    <h3 className="text-sm font-extrabold text-[#38455D]">
                      {goal.title}
                      {goal.scope === "TEAM" ? (
                        <span className="ml-2 text-[10px] font-extrabold uppercase tracking-wider text-[#FF7B1D]">
                          Team
                        </span>
                      ) : null}
                      {goal.scope === "COMPANY" ? (
                        <span className="ml-2 text-[10px] font-extrabold uppercase tracking-wider text-[#FF7B1D]">
                          Company
                        </span>
                      ) : null}
                      {goal.is_overdue ? (
                        <span className="ml-2 text-[10px] font-extrabold uppercase tracking-wider text-[#D9430E]">
                          Overdue
                        </span>
                      ) : null}
                    </h3>
                    <p className="text-[11px] font-semibold text-[#64728C]">
                      {goal.employee_name} · {goal.employee_code} · {goal.progress_pct}% · {goal.status}
                      {goal.due_date ? ` · Due ${goal.due_date}` : ""}
                    </p>
                    <p className="mt-1 text-xs font-semibold text-[#38455D]">{goal.target_text}</p>
                    {(goal.metric_label || goal.metric_target != null) && (
                      <p className="mt-1 text-[11px] font-semibold text-[#64728C]">
                        Counting {goal.metric_label || "progress"}:{" "}
                        {Math.min(goal.metric_current ?? 0, goal.metric_target ?? goal.metric_current ?? 0)}
                        {goal.metric_target != null ? ` of ${goal.metric_target} done` : " done"}
                      </p>
                    )}
                  </div>
                </button>
                {goal.can_edit && goal.status === "OPEN" && (
                  <div className="relative flex flex-wrap items-center gap-2">
                    {goal.metric_target != null ? (
                      <button
                        type="button"
                        className="hrm-btn-secondary py-1.5 text-xs disabled:cursor-not-allowed disabled:opacity-50"
                        disabled={(goal.metric_current ?? 0) >= goal.metric_target}
                        onClick={() =>
                          updateGoal.mutate({
                            id: goal.id,
                            metric_current: Math.min(
                              (goal.metric_current ?? 0) + 1,
                              goal.metric_target as number
                            ),
                          })
                        }
                      >
                        +1 completed
                      </button>
                    ) : (
                      <button
                        type="button"
                        className="hrm-btn-secondary py-1.5 text-xs"
                        onClick={() =>
                          updateGoal.mutate({
                            id: goal.id,
                            progress_pct: Math.min(100, goal.progress_pct + 10),
                          })
                        }
                      >
                        +10%
                      </button>
                    )}
                    <button
                      type="button"
                      className="hrm-btn-main py-1.5 text-xs"
                      onClick={() => updateGoal.mutate({ id: goal.id, status: "DONE", progress_pct: 100 })}
                    >
                      Mark done
                    </button>
                    <button
                      type="button"
                      className="rounded-lg border border-[#E8EAEF] p-1.5 text-[#64728C] hover:bg-[#F7F8FB]"
                      aria-label="More goal actions"
                      aria-expanded={goalMenuId === goal.id}
                      onClick={(e) => {
                        e.stopPropagation();
                        setGoalMenuId(goalMenuId === goal.id ? null : goal.id);
                      }}
                    >
                      <MoreVertical className="h-4 w-4" />
                    </button>
                    {goalMenuId === goal.id && (
                      <div className="absolute right-0 top-full z-20 mt-1 min-w-[200px] rounded-xl border border-[#E8EAEF] bg-white py-1 shadow-sm">
                        {goal.is_overdue && (
                          <>
                            {extendGoalId === goal.id ? (
                              <div className="space-y-2 px-3 py-2">
                                <label className="block space-y-1">
                                  <span className="text-[10px] font-extrabold uppercase tracking-wider text-[#64728C]">
                                    Days to extend
                                  </span>
                                  <input
                                    className="hrm-input py-1.5 text-xs"
                                    type="number"
                                    min={1}
                                    max={365}
                                    value={extendDays}
                                    onChange={(e) => setExtendDays(e.target.value)}
                                    autoFocus
                                  />
                                </label>
                                <div className="flex gap-2">
                                  <button
                                    type="button"
                                    className="hrm-btn-main flex-1 py-1.5 text-[11px]"
                                    onClick={() => {
                                      const days = Number(extendDays);
                                      if (!Number.isFinite(days) || days < 1) {
                                        setError("Enter a day count of at least 1.");
                                        return;
                                      }
                                      updateGoal.mutate({
                                        id: goal.id,
                                        overdue_action: "extend",
                                        extend_days: days,
                                      });
                                    }}
                                  >
                                    Apply
                                  </button>
                                  <button
                                    type="button"
                                    className="hrm-btn-secondary flex-1 py-1.5 text-[11px]"
                                    onClick={() => setExtendGoalId(null)}
                                  >
                                    Back
                                  </button>
                                </div>
                              </div>
                            ) : (
                              <button
                                type="button"
                                className="block w-full px-3 py-2 text-left text-xs font-semibold text-[#38455D] hover:bg-[#F7F8FB]"
                                onClick={() => {
                                  setExtendDays("14");
                                  setExtendGoalId(goal.id);
                                }}
                              >
                                Extend due date…
                              </button>
                            )}
                            <button
                              type="button"
                              className="block w-full px-3 py-2 text-left text-xs font-semibold text-[#38455D] hover:bg-[#F7F8FB]"
                              onClick={() => {
                                setGoalMenuId(null);
                                setExtendGoalId(null);
                                updateGoal.mutate({ id: goal.id, overdue_action: "carry_next" });
                              }}
                            >
                              Carry to next period
                            </button>
                          </>
                        )}
                        <button
                          type="button"
                          className="block w-full px-3 py-2 text-left text-xs font-semibold text-[#D9430E] hover:bg-[#FFF1EC]"
                          onClick={() => {
                            setGoalMenuId(null);
                            setExtendGoalId(null);
                            updateGoal.mutate({ id: goal.id, overdue_action: "mark_missed" });
                          }}
                        >
                          Mark missed
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
              {expanded && (
                <div className="space-y-2 border-t border-[#E8EAEF] px-4 py-3">
                  <p className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                    Assignees & period reviews
                  </p>
                  {goalContext.isLoading && (
                    <p className="text-xs font-semibold text-[#64728C]">Loading assignees…</p>
                  )}
                  {goalContext.isError && (
                    <p className="text-xs font-bold text-[#D9430E]">
                      {(goalContext.error as Error).message}
                    </p>
                  )}
                  {(goalContext.data?.assignees ?? []).map((assignee) => (
                    <div
                      key={`${assignee.goal_id}-${assignee.employee_id}`}
                      className="rounded-xl bg-[#F7F8FB] px-3 py-2"
                    >
                      <p className="text-xs font-extrabold text-[#38455D]">
                        {assignee.employee_name} · {assignee.employee_code}
                      </p>
                      <p className="text-[11px] font-semibold text-[#64728C]">
                        {assignee.department_name} · Goal {assignee.progress_pct}% · {assignee.status}
                        {assignee.metric_target != null
                          ? ` · ${assignee.metric_current ?? 0}/${assignee.metric_target}${
                              assignee.metric_label ? ` ${assignee.metric_label}` : ""
                            }`
                          : ""}
                      </p>
                      {assignee.review ? (
                        <p className="mt-1 text-[11px] font-semibold text-[#38455D]">
                          Review: perf {assignee.review.performance_score}/5 · pot{" "}
                          {assignee.review.potential_score}/5 · OKR {assignee.review.okr_completion_pct}%
                          {assignee.review.reviewer_name
                            ? ` · Reviewer ${assignee.review.reviewer_name}`
                            : ""}
                          {assignee.review.summary ? ` · ${assignee.review.summary}` : ""}
                        </p>
                      ) : (
                        <p className="mt-1 text-[11px] font-semibold text-[#64728C]">
                          No review for this period yet.
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </article>
            );
          })}
        </div>
      </section>
      )}

      {activeTab === "reviews" && (
      <section className="hrm-card space-y-4 p-6">
        <h2 className="text-sm font-extrabold text-[#38455D]">Reviews</h2>
        {canWriteReview && (
          <form
            className="grid gap-2 md:grid-cols-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              saveReview.mutate();
            }}
          >
            <input
              className="hrm-input text-xs"
              type="number"
              min={1}
              max={5}
              step={0.1}
              value={reviewForm.performance_score}
              onChange={(e) => setReviewForm({ ...reviewForm, performance_score: e.target.value })}
              aria-label="Performance score"
              required
            />
            <input
              className="hrm-input text-xs"
              type="number"
              min={1}
              max={5}
              step={0.1}
              value={reviewForm.potential_score}
              onChange={(e) => setReviewForm({ ...reviewForm, potential_score: e.target.value })}
              aria-label="Potential score"
              required
            />
            <input
              className="hrm-input text-xs"
              placeholder="Summary"
              value={reviewForm.summary}
              onChange={(e) => setReviewForm({ ...reviewForm, summary: e.target.value })}
            />
            <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={saveReview.isPending}>
              Save review
            </button>
          </form>
        )}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={reviewSearch}
              onChange={(e) => setReviewSearch(e.target.value)}
              placeholder="Search name, code, or reviewer"
              className="hrm-input pl-9 text-xs"
              aria-label="Search reviews"
            />
          </div>
          <select
            className="hrm-input text-xs"
            value={reviewDepartment}
            onChange={(e) => setReviewDepartment(e.target.value)}
            aria-label="Review department filter"
          >
            <option value="">All departments</option>
            {reviewDepartments.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
          <select
            className="hrm-input text-xs"
            value={reviewScore}
            onChange={(e) => setReviewScore(e.target.value as ReviewScoreFilter)}
            aria-label="Review score filter"
          >
            <option value="">Any performance score</option>
            <option value="HIGH">High (4.0+)</option>
            <option value="MID">Mid (3.0–3.9)</option>
            <option value="LOW">Low (under 3.0)</option>
          </select>
        </div>
        <div className="space-y-2">
          {(reviews.data?.items ?? []).length === 0 && (
            <p className="text-xs font-semibold text-[#64728C]">No reviews for this period yet.</p>
          )}
          {(reviews.data?.items ?? []).length > 0 && filteredReviews.length === 0 && (
            <p className="text-xs font-semibold text-[#64728C]">No reviews match these filters.</p>
          )}
          {filteredReviews.map((review) => (
            <article key={review.id} className="rounded-2xl border border-[#E8EAEF] px-4 py-3">
              <h3 className="text-sm font-extrabold text-[#38455D]">{review.employee_name}</h3>
              <p className="text-[11px] font-semibold text-[#64728C]">
                Performance {review.performance_score}/5 · Potential {review.potential_score}/5 · OKR{" "}
                {review.okr_completion_pct}%
                {review.reviewer_name ? ` · Reviewer ${review.reviewer_name}` : ""}
              </p>
              {review.summary && <p className="mt-1 text-xs font-semibold text-[#38455D]">{review.summary}</p>}
            </article>
          ))}
        </div>
      </section>
      )}

      {activeTab === "feedback" && (
      <section className="hrm-card space-y-4 p-6">
        <h2 className="text-sm font-extrabold text-[#38455D]">360 feedback</h2>
        <form
          className="grid gap-2 md:grid-cols-5"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            createFeedback.mutate();
          }}
        >
          <select
            className="hrm-input text-xs"
            value={feedbackForm.subject_employee_id}
            onChange={(e) => setFeedbackForm({ ...feedbackForm, subject_employee_id: e.target.value })}
            required
          >
            <option value="">Select colleague</option>
            {feedbackTargets.map((item) => (
              <option key={item.id} value={item.id}>
                {item.full_name}
              </option>
            ))}
          </select>
          <select
            className="hrm-input text-xs"
            value={feedbackForm.relationship}
            onChange={(e) =>
              setFeedbackForm({
                ...feedbackForm,
                relationship: e.target.value as "PEER" | "MANAGER",
              })
            }
          >
            <option value="PEER">Peer</option>
            <option value="MANAGER">Manager</option>
          </select>
          <input
            className="hrm-input text-xs"
            type="number"
            min={1}
            max={5}
            step={0.1}
            value={feedbackForm.score}
            onChange={(e) => setFeedbackForm({ ...feedbackForm, score: e.target.value })}
            aria-label="360 score"
            required
          />
          <input
            className="hrm-input text-xs"
            placeholder="Comment"
            value={feedbackForm.comment}
            onChange={(e) => setFeedbackForm({ ...feedbackForm, comment: e.target.value })}
          />
          <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={createFeedback.isPending}>
            Submit 360
          </button>
        </form>
        <div className="space-y-2">
          {(feedback.data?.items ?? []).length === 0 && (
            <p className="text-xs font-semibold text-[#64728C]">No 360 feedback visible for this filter.</p>
          )}
          {(feedback.data?.items ?? []).map((item) => (
            <article key={item.id} className="rounded-2xl border border-[#E8EAEF] px-4 py-3">
              <h3 className="text-sm font-extrabold text-[#38455D]">
                {item.subject_name} · {item.score}/5 · {item.relationship}
              </h3>
              <p className="text-[11px] font-semibold text-[#64728C]">From {item.author_name}</p>
              {item.comment && <p className="mt-1 text-xs font-semibold text-[#38455D]">{item.comment}</p>}
            </article>
          ))}
        </div>
      </section>
      )}
    </div>
  );
}
