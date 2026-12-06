import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../../../core/auth/AuthContext";
import { successionApi, type Readiness, type Successor, type SuccessorInput } from "../successionApi";

const readinessLabels: Record<Readiness, string> = {
  READY_NOW: "Ready now", DEVELOPING: "Developing", LONG_TERM: "Long-term",
};
const alternate = "rounded border border-slate-300 px-3 py-2 text-sm font-medium text-blue-800 disabled:opacity-50";
const pageSize = 15;

export function SuccessionPage() {
  const { user } = useAuth();
  if (!user) return null;
  return <SuccessionWorkspace key={user.id} userId={user.id} isHr={user.role === "HR_ADMIN"} />;
}

function SuccessionWorkspace({ userId, isHr }: { userId: number; isHr: boolean }) {
  const [positionId, setPositionId] = useState("");
  const positions = useQuery({
    queryKey: ["talent", "succession", "positions", userId],
    queryFn: successionApi.positions,
  });

  return (
    <div className="space-y-5">
      <section className="hrm-card space-y-3 p-5">
        <h1 className="text-2xl font-semibold">Succession Planning</h1>
        {positions.isPending && <p role="status" className="text-sm">Loading critical positions…</p>}
        {positions.isError && <p role="alert" className="text-sm text-red-700">{positions.error.message}</p>}
        {positions.data?.length === 0 && <p className="text-sm">No critical positions are available in your scope.</p>}
        {!!positions.data?.length && (
          <label className="block text-sm font-medium">
            Critical position
            <select className="hrm-input mt-1 block" value={positionId} onChange={(event) => setPositionId(event.target.value)}>
              <option value="">Choose a position</option>
              {positions.data.map((position) => (
                <option key={position.id} value={position.id}>{position.title} · {position.department}</option>
              ))}
            </select>
          </label>
        )}
      </section>
      {positionId && <PlanPanel key={positionId} positionId={Number(positionId)} userId={userId} isHr={isHr} />}
    </div>
  );
}

function PlanPanel({ positionId, userId, isHr }: { positionId: number; userId: number; isHr: boolean }) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [removingId, setRemovingId] = useState<number | null>(null);
  const queryClient = useQueryClient();
  const key = ["talent", "succession", "plan", userId, positionId];
  const plan = useQuery({ queryKey: key, queryFn: () => successionApi.plan(positionId) });
  const write = useMutation({
    mutationFn: (action: { type: "create" } | { type: "add" | "edit"; employeeId: number; input: SuccessorInput }
      | { type: "remove"; employeeId: number }) => {
      if (action.type === "create") return successionApi.create(positionId);
      if (action.type === "remove") return successionApi.remove(positionId, action.employeeId);
      if (action.type === "add") return successionApi.add(positionId, action.employeeId, action.input);
      return successionApi.update(positionId, action.employeeId, action.input);
    },
    onSuccess: async (updated) => {
      queryClient.setQueryData(key, updated);
      setEditingId(null);
      setRemovingId(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["talent", "succession", "positions", userId] }),
        queryClient.invalidateQueries({ queryKey: ["talent", "succession", "suggestions", userId, positionId] }),
      ]);
    },
  });
  if (plan.isPending) return <p role="status" className="text-sm">Loading plan…</p>;
  if (plan.isError) return <p role="alert" className="text-sm text-red-700">{plan.error.message}</p>;
  const { position, candidates } = plan.data;
  const nextPriority = Array.from({ length: 100 }, (_, index) => index + 1)
    .find((priority) => !candidates.some((candidate) => candidate.priority === priority));

  return (
    <>
      <section className="hrm-card space-y-4 p-5">
        <h2 className="text-lg font-semibold">{position.title} · Succession plan</h2>
        {!position.has_plan && (
          <div className="space-y-2">
            <p className="text-sm">No plan has been created for this position.</p>
            {isHr && <button type="button" className="hrm-btn-main" disabled={write.isPending}
              onClick={() => write.mutate({ type: "create" })}>Create succession plan</button>}
          </div>
        )}
        {position.has_plan && candidates.length === 0 && <p className="text-sm">No candidates on this plan yet.</p>}
        {!!candidates.length && (
          <ol className="divide-y divide-slate-200">
            {candidates.map((candidate) => (
              <li key={candidate.employee_id} className="space-y-2 py-3 text-sm">
                <div className="flex flex-wrap justify-between gap-2">
                  <div>
                    <h3 className="font-semibold">{candidate.priority}. {candidate.employee_name}</h3>
                    <p className="text-slate-600">{candidate.current_position} · {readinessLabels[candidate.readiness]}</p>
                  </div>
                  {isHr && (
                    <div className="flex flex-wrap gap-2">
                      <button type="button" className={alternate} onClick={() => {
                        setRemovingId(null);
                        setEditingId(editingId === candidate.employee_id ? null : candidate.employee_id);
                      }}>Edit</button>
                      <button type="button" className={alternate} onClick={() => {
                        setEditingId(null);
                        setRemovingId(candidate.employee_id);
                      }}>Remove</button>
                    </div>
                  )}
                </div>
                {!candidate.eligible && <p className="text-amber-800">No longer eligible for this position.</p>}
                {candidate.notes && <p className="whitespace-pre-line text-slate-700">{candidate.notes}</p>}
                {isHr && editingId === candidate.employee_id && (
                  <CandidateForm initial={candidate} disabled={write.isPending} submitLabel="Save candidate"
                    onSubmit={(input) => write.mutate({ type: "edit", employeeId: candidate.employee_id, input })} />
                )}
                {isHr && removingId === candidate.employee_id && (
                  <div className="flex flex-wrap items-center gap-2">
                    <span>Remove {candidate.employee_name} from the plan?</span>
                    <button type="button" className={alternate} disabled={write.isPending}
                      onClick={() => write.mutate({ type: "remove", employeeId: candidate.employee_id })}>Confirm removal</button>
                    <button type="button" className={alternate} onClick={() => setRemovingId(null)}>Cancel</button>
                  </div>
                )}
              </li>
            ))}
          </ol>
        )}
        {write.isError && write.variables?.type !== "add" && <p role="alert" className="text-sm text-red-700">{write.error.message}</p>}
      </section>
      {isHr && position.has_plan && nextPriority !== undefined && (
        <FindCandidates positionId={positionId} userId={userId} nextPriority={nextPriority}
          pending={write.isPending} error={write.variables?.type === "add" ? write.error?.message : undefined}
          onAdd={(employeeId, input, done) => write.mutate({ type: "add", employeeId, input }, { onSuccess: done })} />
      )}
    </>
  );
}

function FindCandidates({ positionId, userId, nextPriority, pending, error, onAdd }: {
  positionId: number;
  userId: number;
  nextPriority: number;
  pending: boolean;
  error?: string;
  onAdd: (employeeId: number, input: SuccessorInput, done: () => void) => void;
}) {
  const [draftSearch, setDraftSearch] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const suggestions = useQuery({
    queryKey: ["talent", "succession", "suggestions", userId, positionId, search, offset],
    queryFn: () => successionApi.suggestions(positionId, search, pageSize, offset),
  });

  return (
    <section className="hrm-card space-y-4 p-5">
      <h2 className="text-lg font-semibold">Find internal candidates</h2>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
        event.preventDefault();
        setSearch(draftSearch.trim());
        setOffset(0);
        setSelectedId(null);
      }}>
        <label className="text-sm font-medium">Employee name or code
          <input className="hrm-input mt-1 block" value={draftSearch} maxLength={160}
            onChange={(event) => setDraftSearch(event.target.value)} />
        </label>
        <button className={alternate} type="submit">Search</button>
      </form>
      {suggestions.isPending && <p role="status" className="text-sm">Comparing skills…</p>}
      {suggestions.isError && <p role="alert" className="text-sm text-red-700">{suggestions.error.message}</p>}
      {suggestions.data?.items.length === 0 && <p className="text-sm">No eligible employees found.</p>}
      <ul className="divide-y divide-slate-200">
        {suggestions.data?.items.map((item) => (
          <li key={item.employee_id} className="space-y-2 py-3 text-sm">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <h3 className="font-semibold">{item.employee_name}</h3>
                <p className="text-slate-600">{item.current_position} · {item.required
                  ? `${item.matched}/${item.required} skill requirements met` : "No skill requirements defined"}</p>
              </div>
              <button type="button" className={alternate} disabled={pending}
                onClick={() => setSelectedId(selectedId === item.employee_id ? null : item.employee_id)}>
                {selectedId === item.employee_id ? "Cancel selection" : "Select candidate"}
              </button>
            </div>
            {!!item.below_required.length && <p>Below required level: {item.below_required.join(", ")}</p>}
            {!!item.not_assessed.length && <p>Not assessed: {item.not_assessed.join(", ")}</p>}
            {selectedId === item.employee_id && (
              <>
                <CandidateForm initial={{ priority: nextPriority, readiness: "DEVELOPING", notes: null }}
                  disabled={pending} submitLabel="Add to plan"
                  onSubmit={(input) => onAdd(item.employee_id, input, () => setSelectedId(null))} />
                {error && <p role="alert" className="text-red-700">{error}</p>}
              </>
            )}
          </li>
        ))}
      </ul>
      {(offset > 0 || suggestions.data?.has_more) && (
        <nav className="flex gap-2" aria-label="Candidate search pages">
          <button type="button" className={alternate} disabled={!offset}
            onClick={() => { setOffset(offset - pageSize); setSelectedId(null); }}>Previous</button>
          <button type="button" className={alternate} disabled={!suggestions.data?.has_more}
            onClick={() => { setOffset(offset + pageSize); setSelectedId(null); }}>Next</button>
        </nav>
      )}
    </section>
  );
}

function CandidateForm({ initial, disabled, submitLabel, onSubmit }: {
  initial: SuccessorInput | Successor;
  disabled: boolean;
  submitLabel: string;
  onSubmit: (input: SuccessorInput) => void;
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    onSubmit({
      priority: Number(data.get("priority")),
      readiness: data.get("readiness") as Readiness,
      notes: String(data.get("notes")).trim() || null,
    });
  }

  return (
    <form onSubmit={submit} className="space-y-2 rounded border border-slate-200 p-3">
      <div className="flex flex-wrap gap-3">
        <label>Priority
          <input name="priority" type="number" min={1} max={100} required defaultValue={initial.priority}
            className="hrm-input mt-1 block" />
        </label>
        <label>Readiness
          <select name="readiness" defaultValue={initial.readiness} className="hrm-input mt-1 block">
            {Object.entries(readinessLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      <label className="block">Development notes
        <textarea name="notes" maxLength={1000} defaultValue={initial.notes ?? ""} className="hrm-input mt-1 block w-full" />
      </label>
      <button type="submit" className={alternate} disabled={disabled}>{submitLabel}</button>
    </form>
  );
}
