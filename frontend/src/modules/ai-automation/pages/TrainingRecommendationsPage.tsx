import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../../core-hr/api";

type Decision = "ACCEPTED" | "REJECTED";

interface Recommendation {
  id: number;
  course_title: string;
  rationale: string;
  skill_gaps: { skill: string; current_level: number; required_level: number }[];
  status: "PENDING" | Decision;
}

interface GenerationResult {
  recommendations: Recommendation[];
  message: string;
}

const baseEndpoint = "/ai/training-recommendations";
const controlClass = "mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800";
const actionClass = "rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50";

export function TrainingRecommendationsPage() {
  const { user } = useAuth();
  return user ? <TrainingRecommendations key={user.id} userId={user.id} /> : null;
}

function TrainingRecommendations({ userId }: { userId: number }) {
  const [search, setSearch] = useState("");
  const [employeeId, setEmployeeId] = useState<number>();
  const employees = useQuery({
    queryKey: ["ai-automation", "training-directory", userId, search.trim()],
    queryFn: () => coreHrApi.listEmployees({ search: search.trim(), limit: 25 }),
  });

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-slate-800">Training Recommendations</h1>
      <div className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-5 sm:grid-cols-2">
        <label className="text-sm font-semibold text-slate-700">
          Search by name or employee code
          <input
            type="search"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setEmployeeId(undefined);
            }}
            className={controlClass}
          />
        </label>
        <label className="text-sm font-semibold text-slate-700">
          Employee
          <select
            className={controlClass}
            value={employeeId ?? ""}
            disabled={employees.isPending || employees.isError}
            onChange={(event) => setEmployeeId(event.target.value ? Number(event.target.value) : undefined)}
          >
            <option value="">{employees.isPending ? "Loading employees…" : "Select an employee"}</option>
            {employees.data?.items.map((employee) => (
              <option key={employee.id} value={employee.id}>
                {employee.full_name} ({employee.employee_code})
              </option>
            ))}
          </select>
        </label>
        {employees.isError && <p role="alert" className="text-sm text-red-700">{employees.error.message}</p>}
        {employees.data?.items.length === 0 && <p className="text-sm text-slate-600">No employees found.</p>}
      </div>
      {employeeId !== undefined && (
        <EmployeeRecommendations key={employeeId} employeeId={employeeId} userId={userId} />
      )}
    </section>
  );
}

function EmployeeRecommendations({ employeeId, userId }: { employeeId: number; userId: number }) {
  const queryClient = useQueryClient();
  const queryKey = ["ai-automation", "training-recommendations", userId, employeeId];
  const endpoint = `${baseEndpoint}/employees/${employeeId}`;
  const recommendations = useQuery({
    queryKey,
    queryFn: ({ signal }) => apiFetch<Recommendation[]>(endpoint, { signal }),
  });
  const generation = useMutation({
    mutationFn: () => apiFetch<GenerationResult>(`${endpoint}/generate`, { method: "POST" }),
    onSuccess: (result) => {
      queryClient.setQueryData(queryKey, result.recommendations);
      return queryClient.invalidateQueries({ queryKey });
    },
  });
  const decision = useMutation({
    mutationFn: ({ id, value }: { id: number; value: Decision }) =>
      apiFetch<Recommendation>(`${baseEndpoint}/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision: value }),
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
  const busy = generation.isPending || decision.isPending;

  return (
    <div className="space-y-4">
      <button type="button" className={actionClass} disabled={busy} onClick={() => generation.mutate()}>
        {generation.isPending ? "Generating…" : "Generate recommendations"}
      </button>
      {generation.data && <p role="status" className="text-sm text-slate-700">{generation.data.message}</p>}
      {recommendations.isPending && <p role="status">Loading recommendations…</p>}
      {recommendations.isError && <p role="alert" className="text-sm text-red-700">{recommendations.error.message}</p>}
      {generation.isError && <p role="alert" className="text-sm text-red-700">{generation.error.message}</p>}
      {decision.isError && <p role="alert" className="text-sm text-red-700">{decision.error.message}</p>}
      {recommendations.data?.length === 0 && !generation.data && (
        <p className="text-sm text-slate-600">No saved recommendations for this employee.</p>
      )}
      {recommendations.data?.map((recommendation) => (
        <article key={recommendation.id} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold text-slate-800">{recommendation.course_title}</h2>
            <p className="rounded-full bg-slate-100 px-3 py-1 text-sm font-semibold text-slate-700">
              {{ PENDING: "Pending HR review", ACCEPTED: "Accepted", REJECTED: "Rejected" }[recommendation.status]}
            </p>
          </div>
          <p className="text-sm text-slate-700">{recommendation.rationale}</p>
          <div>
            <h3 className="text-sm font-semibold text-slate-800">Skill gaps</h3>
            <ul className="mt-1 space-y-1 text-sm text-slate-700">
              {recommendation.skill_gaps.map((gap) => (
                <li key={gap.skill}>{gap.skill} · current level {gap.current_level}/5 · required {gap.required_level}/5</li>
              ))}
            </ul>
          </div>
          {recommendation.status === "PENDING" && (
            <div className="flex flex-wrap gap-2">
              <button type="button" className={actionClass} disabled={busy}
                onClick={() => decision.mutate({ id: recommendation.id, value: "ACCEPTED" })}>
                Accept
              </button>
              <button type="button" className={actionClass} disabled={busy}
                onClick={() => decision.mutate({ id: recommendation.id, value: "REJECTED" })}>
                Reject
              </button>
            </div>
          )}
        </article>
      ))}
    </div>
  );
}
