import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { ReviewActions, type ReviewDecision } from "./ReviewActions";

type Kind = "recruitment" | "talent" | "workforce";
type Finding = { criterion: string; status: "MET" | "GAP" | "UNKNOWN"; evidence: string };
type Recommendation = {
  id: number;
  title: string;
  findings: Finding[];
  rationale: string;
  status: "PENDING" | ReviewDecision;
};
type Evaluation = { message: string; findings: Finding[]; recommendation: Recommendation | null };
const endpoint = "/ai/decision-support";
const kinds: Record<Kind, string> = {
  recruitment: "Recruitment", talent: "Talent Matching", workforce: "Workforce Allocation",
};
const statusLabel = { MET: "Met", GAP: "Gap", UNKNOWN: "Missing evidence" };
const selectClass = "mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm";

export function DecisionSupportPage() {
  const { user } = useAuth();
  return user ? <DecisionSupport key={user.id} userId={user.id} /> : null;
}

function DecisionSupport({ userId }: { userId: number }) {
  const [kind, setKind] = useState<Kind>("recruitment");
  const [subject, setSubject] = useState("");
  const subjects = useQuery({
    queryKey: ["decision-support", userId, kind, "subjects"],
    queryFn: ({ signal }) => apiFetch<{ id: number; label: string }[]>(`${endpoint}/${kind}/subjects`, { signal }),
  });
  return (
    <section className="mx-auto max-w-5xl space-y-5">
      <h1 className="text-2xl font-bold text-slate-800">Decision Support</h1>
      <div className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-5 sm:grid-cols-2">
        <label className="text-sm font-semibold text-slate-700">
          Review type
          <select className={selectClass} value={kind} onChange={(event) => {
            setKind(event.target.value as Kind);
            setSubject("");
          }}>
            {Object.entries(kinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="text-sm font-semibold text-slate-700">
          {{ recruitment: "Candidate", talent: "Employee", workforce: "Saved scenario" }[kind]}
          <select className={selectClass} value={subject} onChange={(event) => setSubject(event.target.value)}>
            <option value="">{subjects.isPending ? "Loading…" : "Select a record"}</option>
            {subjects.data?.map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
          </select>
        </label>
        {subjects.isError && <p role="alert" className="text-red-700">{subjects.error.message}</p>}
      </div>
      {subject && <EvidenceReview key={`${kind}:${subject}`} kind={kind} subject={subject} userId={userId} />}
    </section>
  );
}

function EvidenceReview({ kind, subject, userId }: { kind: Kind; subject: string; userId: number }) {
  const queryClient = useQueryClient();
  const path = `${endpoint}/${kind}/${subject}`;
  const queryKey = ["decision-support", userId, kind, subject];
  const records = useQuery({
    queryKey,
    queryFn: ({ signal }) => apiFetch<Recommendation[]>(path, { signal }),
  });
  const evaluation = useMutation({
    mutationFn: () => apiFetch<Evaluation>(`${path}/evaluate`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey }),
  });
  const decision = useMutation({
    mutationFn: ({ id, value }: { id: number; value: ReviewDecision }) =>
      apiFetch<Recommendation>(`${endpoint}/recommendations/${id}/decide`, {
        method: "POST", body: JSON.stringify({ decision: value }),
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
  const busy = evaluation.isPending || decision.isPending;
  return (
    <div className="space-y-4">
      <button className="rounded-xl bg-orange-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        type="button" disabled={busy} onClick={() => evaluation.mutate()}>
        {evaluation.isPending ? "Evaluating…" : "Evaluate evidence"}
      </button>
      {evaluation.data && <p role="status" className="text-sm text-slate-700">{evaluation.data.message}</p>}
      {evaluation.data && !evaluation.data.recommendation && <FindingList findings={evaluation.data.findings} />}
      {[records.error, evaluation.error, decision.error].find(Boolean) && (
        <p role="alert" className="text-sm text-red-700">
          {(records.error ?? evaluation.error ?? decision.error)?.message}
        </p>
      )}
      {records.data?.map((record) => (
        <article key={record.id} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex flex-wrap justify-between gap-2">
            <h2 className="font-semibold text-slate-800">{record.title}</h2>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-sm">
              {{ PENDING: "Pending HR review", ACCEPTED: "Accepted", REJECTED: "Rejected" }[record.status]}
            </span>
          </div>
          <p className="text-sm text-slate-700">{record.rationale}</p>
          <FindingList findings={record.findings} />
          {record.status === "PENDING" && <ReviewActions disabled={busy}
            onDecide={(value) => decision.mutate({ id: record.id, value })} />}
        </article>
      ))}
    </div>
  );
}

function FindingList({ findings }: { findings: Finding[] }) {
  return (
    <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-slate-50 text-sm">
      {findings.map((item, index) => (
        <li key={index} className="p-3">
          <p className="font-medium text-slate-800">{item.criterion} · {statusLabel[item.status]}</p>
          <p className="text-slate-700">{item.evidence}</p>
        </li>
      ))}
    </ul>
  );
}
