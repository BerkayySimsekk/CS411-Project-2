import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { OnboardingWorkflows } from "./OnboardingWorkflows";

interface LeaveTask {
  id: number;
  employee_name: string;
  leave_type: string;
  start_date: string;
  end_date: string;
  days: number;
  reason: string | null;
}

type Decision = "APPROVED" | "REJECTED";

const workflowsKey = ["ai-automation", "workflows"];

export function WorkflowsPage() {
  const { user } = useAuth();
  return user?.role === "HR_ADMIN"
    ? <OnboardingWorkflows key={user.id} userId={user.id} />
    : <LeaveWorkflows />;
}

function LeaveWorkflows() {
  const queryClient = useQueryClient();
  const tasks = useQuery({
    queryKey: workflowsKey,
    queryFn: () => apiFetch<LeaveTask[]>("/ai/workflows"),
  });
  const decision = useMutation({
    mutationFn: ({ taskId, value }: { taskId: number; value: Decision }) =>
      apiFetch<unknown>(`/ai/workflows/${taskId}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision: value }),
      }),
    onSuccess: (_, { taskId }) => {
      queryClient.setQueryData<LeaveTask[]>(workflowsKey, (previous) =>
        previous?.filter((task) => task.id !== taskId)
      );
      void queryClient.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: workflowsKey }),
  });

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <header>
        <h1 className="text-2xl font-bold text-slate-800">Workflows</h1>
        <p className="mt-1 text-sm text-slate-600">Leave requests awaiting your decision.</p>
      </header>

      {tasks.isPending && <p role="status">Loading leave requests…</p>}
      {tasks.isError && (
        <p role="alert" className="text-sm text-red-700">
          Could not load leave requests.{" "}
          <button type="button" className="font-semibold underline" onClick={() => void tasks.refetch()}>
            Try again
          </button>
        </p>
      )}
      {decision.isError && <p role="alert" className="text-sm text-red-700">{decision.error.message}</p>}
      {decision.isSuccess && (
        <p role="status" className="text-sm text-slate-700">
          Leave request {decision.variables.value.toLowerCase()}.
        </p>
      )}
      {tasks.isSuccess && tasks.data.length === 0 && (
        <p className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
          You have no pending leave requests.
        </p>
      )}
      {tasks.data?.map((task) => (
        <article key={task.id} className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 space-y-1">
              <h2 className="font-semibold text-slate-800">{task.employee_name}</h2>
              <p className="text-sm text-slate-700">
                {task.leave_type.toLowerCase()} leave · {task.days} {task.days === 1 ? "day" : "days"}
              </p>
              <p className="text-sm text-slate-600">{task.start_date} to {task.end_date}</p>
              {task.reason && <p className="whitespace-pre-wrap break-words text-sm text-slate-600">{task.reason}</p>}
            </div>
            <div className="flex flex-wrap gap-2" aria-label={`Decision for ${task.employee_name}`}>
              <button
                type="button"
                disabled={decision.isPending}
                onClick={() => decision.mutate({ taskId: task.id, value: "REJECTED" })}
                className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Reject
              </button>
              <button
                type="button"
                disabled={decision.isPending}
                onClick={() => decision.mutate({ taskId: task.id, value: "APPROVED" })}
                className="rounded-xl bg-orange-600 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
              >
                Approve
              </button>
              {decision.isPending && decision.variables.taskId === task.id && (
                <p role="status" className="self-center text-sm text-slate-600">Saving…</p>
              )}
            </div>
          </div>
        </article>
      ))}
    </section>
  );
}
