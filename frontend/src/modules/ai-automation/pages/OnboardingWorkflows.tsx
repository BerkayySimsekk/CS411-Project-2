import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetch } from "../../../core/api/client";
import { coreHrApi } from "../../core-hr/api";

interface ReviewDocument {
  id: number;
  title: string;
  file_name: string;
  category: string;
}

interface OnboardingReview {
  id: number;
  employee_id: number;
  employee_name: string;
  status: "PENDING" | "APPROVED";
  document_id: number | null;
  documents: ReviewDocument[];
}

type ReviewAction =
  | { taskId: number; documentId: number; kind: "link" }
  | { taskId: number; kind: "complete" };

const endpoint = "/ai/workflows/onboarding";
const buttonClass =
  "rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50";

export function OnboardingWorkflows({ userId }: { userId: number }) {
  const queryClient = useQueryClient();
  const queryKey = ["ai-automation", "onboarding", userId];
  const reviews = useQuery({
    queryKey,
    queryFn: ({ signal }) => apiFetch<OnboardingReview[]>(endpoint, { signal }),
  });
  const action = useMutation({
    mutationFn: (change: ReviewAction) => {
      const taskPath = `${endpoint}/${change.taskId}`;
      return change.kind === "link"
        ? apiFetch<unknown>(`${taskPath}/document`, {
            method: "PATCH",
            body: JSON.stringify({ document_id: change.documentId }),
          })
        : apiFetch<unknown>(`${taskPath}/complete`, { method: "POST" });
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <header>
        <h1 className="text-2xl font-bold text-slate-800">Workflows</h1>
        <p className="mt-1 text-sm text-slate-600">Onboarding document reviews assigned to you.</p>
      </header>
      {reviews.isPending && <p role="status">Loading onboarding reviews…</p>}
      {reviews.isError && (
        <p role="alert" className="text-sm text-red-700">
          Could not load onboarding reviews.{" "}
          <button type="button" className="font-semibold underline" onClick={() => void reviews.refetch()}>
            Try again
          </button>
        </p>
      )}
      {action.isError && <p role="alert" className="text-sm text-red-700">{action.error.message}</p>}
      {reviews.isSuccess && reviews.data.length === 0 && (
        <p className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
          You have no assigned onboarding reviews.
        </p>
      )}
      {reviews.data?.map((task) => (
        <ReviewCard
          key={task.id}
          task={task}
          busy={action.isPending}
          save={action.mutate}
        />
      ))}
    </section>
  );
}

function ReviewCard({
  task,
  busy,
  save,
}: {
  task: OnboardingReview;
  busy: boolean;
  save: (change: ReviewAction) => void;
}) {
  const [selected, setSelected] = useState<number | null>(null);
  const attached = task.documents.find((document) => document.id === task.document_id);
  const selection = selected ?? task.document_id;
  const completed = task.status === "APPROVED";
  const download = useMutation({
    mutationFn: (document: ReviewDocument) =>
      coreHrApi.downloadDocument(document.id, document.file_name),
  });
  const preview = useQuery({
    queryKey: ["ai-automation", "onboarding-preview", task.id, task.document_id],
    queryFn: ({ signal }) => apiFetch<{ text: string | null; message: string | null }>(
      `${endpoint}/${task.id}/preview`, { signal }
    ),
    enabled: false,
  });

  return (
    <article className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-semibold text-slate-800">{task.employee_name}</h2>
          <p className="text-sm text-slate-600">Review onboarding document</p>
        </div>
        <p role="status" className="rounded-full bg-slate-100 px-3 py-1 text-sm font-semibold text-slate-700">
          {completed ? "Reviewed" : attached ? "Ready for review" : "Awaiting document"}
        </p>
      </div>
      {attached && (
        <div className="flex flex-wrap items-center gap-3 text-sm text-slate-700">
          <span>{attached.title}</span>
          <button type="button" className={buttonClass} disabled={preview.isFetching}
            onClick={() => void preview.refetch()}>
            {preview.isFetching ? "Preparing preview…" : "Preview text"}
          </button>
          <button
            type="button"
            className={buttonClass}
            disabled={download.isPending}
            onClick={() => download.mutate(attached)}
          >
            {download.isPending ? "Downloading…" : "Download document"}
          </button>
        </div>
      )}
      {download.isError && <p role="alert" className="text-sm text-red-700">{download.error.message}</p>}
      {preview.isError && <p role="alert" className="text-sm text-red-700">{preview.error.message}</p>}
      {preview.data?.message && <p role="status" className="text-sm text-slate-600">{preview.data.message}</p>}
      {preview.data?.text && (
        <pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
          {preview.data.text}
        </pre>
      )}
      {!completed && (
        <div className="space-y-3">
          {task.documents.length ? (
            <div className="flex flex-wrap items-end gap-2">
              <label className="block text-sm text-slate-700">
                Personnel document
                <select
                  value={selection ?? ""}
                  onChange={(event) => setSelected(event.target.value ? Number(event.target.value) : null)}
                  disabled={busy}
                  className="mt-1 block max-w-full rounded-xl border border-slate-300 bg-white px-3 py-2"
                >
                  <option value="">Select a document</option>
                  {task.documents.map((document) => (
                    <option key={document.id} value={document.id}>{document.title} ({document.category})</option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className={buttonClass}
                disabled={busy || selection === null || selection === task.document_id}
                onClick={() => {
                  if (selection !== null) save({ taskId: task.id, documentId: selection, kind: "link" });
                }}
              >
                Attach document
              </button>
            </div>
          ) : (
            <p className="text-sm text-slate-600">
              Upload a contract, identification document, certificate, or policy acknowledgement in the employee’s Documents tab.
            </p>
          )}
          <div className="flex flex-wrap items-center gap-3">
            <Link to={`/core-hr/employees/${task.employee_id}`} className="text-sm font-semibold text-orange-700 underline">
              Open employee profile
            </Link>
            <button
              type="button"
              disabled={busy || !attached}
              onClick={() => save({ taskId: task.id, kind: "complete" })}
              className="rounded-xl bg-orange-600 px-3 py-2 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
            >
              Mark reviewed
            </button>
          </div>
        </div>
      )}
    </article>
  );
}
