import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Search, UserPlus, X } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { downloadCandidateCv, fetchCandidateCv, talentApi } from "../api";
import { PIPELINE_STAGES, type Candidate, type Requisition } from "../types";

function money(value: number): string {
  return value.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function sourceLabel(source: Candidate["score_source"]): string {
  if (source === "FILE") return "Read from the CV";
  if (source === "MANUAL") return "Marked by HR";
  return "Written summary";
}

function CvPreview({ candidateId, filename }: { candidateId: number; filename: string }) {
  const [mode, setMode] = useState<"closed" | "pdf" | "text">("closed");
  const [text, setText] = useState("");
  const [url, setUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [url]);

  async function toggle() {
    if (mode !== "closed") {
      setMode("closed");
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      const blob = await fetchCandidateCv(candidateId);
      const ext = filename.split(".").pop()?.toLowerCase();
      if (ext === "txt") {
        setText(await blob.text());
        setMode("text");
      } else if (ext === "pdf") {
        setUrl((current) => {
          if (current) URL.revokeObjectURL(current);
          return URL.createObjectURL(blob);
        });
        setMode("pdf");
      } else {
        const objectUrl = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = objectUrl;
        link.download = filename;
        link.click();
        URL.revokeObjectURL(objectUrl);
        setMessage("This Word file was downloaded so you can open it beside the skill marks.");
      }
    } catch (err) {
      setMessage((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2 rounded-2xl bg-[#F6F5FB] p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-extrabold text-[#38455D]">{filename}</p>
        <button type="button" className="hrm-btn-secondary py-2 text-xs" onClick={() => void toggle()} disabled={busy}>
          {mode === "closed" ? "Show CV" : "Hide CV"}
        </button>
      </div>
      {message && <p className="text-xs font-semibold text-[#64728C]">{message}</p>}
      {mode === "pdf" && url && <iframe title={filename} src={url} className="h-80 w-full rounded-xl bg-white" />}
      {mode === "text" && (
        <pre className="max-h-80 overflow-auto whitespace-pre-wrap text-xs font-semibold leading-5 text-[#38455D]">{text}</pre>
      )}
    </div>
  );
}

function PositionInfo({ requisition }: { requisition: Requisition }) {
  return (
    <div className="hrm-card space-y-4 p-6">
      <div>
        <h2 className="text-sm font-extrabold text-[#38455D]">Who this requisition is hiring</h2>
        <p className="mt-1 text-xs font-semibold leading-5 text-[#64728C]">
          {requisition.title} · {requisition.position_title} · {requisition.position_level} · {requisition.department_name}
        </p>
        <p className="mt-1 text-xs font-semibold text-[#64728C]">
          {requisition.status} · {requisition.hired_count}/{requisition.openings} hired · opened {requisition.opened_date}
          {requisition.closed_date ? ` · closed ${requisition.closed_date}` : ""}
        </p>
      </div>
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Required skills</h3>
        {requisition.skills.length > 0 ? (
          <ul className="mt-2 flex flex-wrap gap-2">
            {requisition.skills.map((skill) => (
              <li key={skill.name} className="rounded-full bg-[#F6F5FB] px-3 py-1 text-xs font-extrabold text-[#38455D]">
                {skill.name} · level {skill.required_level}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-2 text-xs font-semibold text-[#64728C]">This position has no required skills.</p>
        )}
      </div>
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Salary band</h3>
        <p className="mt-1 text-xs font-extrabold text-[#38455D]">
          {money(requisition.salary_min)} – {money(requisition.salary_max)}
        </p>
      </div>
      <div>
        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[#64728C]">Description</h3>
        <p className="mt-1 text-xs font-semibold leading-5 text-[#38455D]">
          {requisition.position_description || "This position has no description yet."}
        </p>
      </div>
    </div>
  );
}

export function PipelinePage() {
  const { requisitionId } = useParams();
  const id = Number(requisitionId);
  const { user } = useAuth();
  const isHr = user?.role === "HR_ADMIN";
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [stageFilter, setStageFilter] = useState("");
  const [showInfo, setShowInfo] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [applicant, setApplicant] = useState({ full_name: "", email: "", phone: "", applied_date: "" });
  const [cvFile, setCvFile] = useState<File | null>(null);
  const [pendingTicks, setPendingTicks] = useState<Candidate | null>(null);
  const [draftTicks, setDraftTicks] = useState<string[]>([]);
  const [profileTicks, setProfileTicks] = useState<string[]>([]);
  const [profileSaved, setProfileSaved] = useState<string | null>(null);
  const [addSaved, setAddSaved] = useState<string | null>(null);
  const [card, setCard] = useState({ score: "4", notes: "" });
  const [hire, setHire] = useState({
    first_name: "",
    last_name: "",
    base_salary: "120000",
    work_arrangement: "HYBRID",
    manager_id: "",
  });

  const requisition = useQuery({
    queryKey: ["talent", "requisition", id],
    queryFn: () => talentApi.getRequisition(id),
    enabled: Number.isFinite(id),
  });
  const candidates = useQuery({
    queryKey: ["talent", "candidates", id],
    queryFn: () => talentApi.listCandidates(id),
    enabled: Number.isFinite(id),
  });
  const managers = useQuery({
    queryKey: ["talent", "hire-managers", id],
    queryFn: () => talentApi.listHireManagers(id),
    enabled: isHr && Number.isFinite(id),
  });

  useEffect(() => {
    const allowed = new Set((managers.data?.items ?? []).map((item) => String(item.id)));
    setHire((current) =>
      current.manager_id && !allowed.has(current.manager_id)
        ? { ...current, manager_id: "" }
        : current
    );
  }, [managers.data]);

  const selected = useMemo(
    () => candidates.data?.items.find((item) => item.id === selectedId) ?? null,
    [candidates.data, selectedId]
  );

  useEffect(() => {
    setProfileSaved(null);
  }, [selected?.id]);

  useEffect(() => {
    if (selected?.score_source === "MANUAL") {
      setProfileTicks(selected.matched_skills);
    } else {
      setProfileTicks([]);
    }
  }, [selected]);

  function refresh() {
    void qc.invalidateQueries({ queryKey: ["talent", "candidates", id] });
    void qc.invalidateQueries({ queryKey: ["talent", "requisition", id] });
    void qc.invalidateQueries({ queryKey: ["talent", "requisitions"] });
  }

  function closeAdd() {
    setShowAdd(false);
    setPendingTicks(null);
    setDraftTicks([]);
    setCvFile(null);
    setAddSaved(null);
    setApplicant({ full_name: "", email: "", phone: "", applied_date: "" });
  }

  const addMut = useMutation({
    mutationFn: () => {
      if (!cvFile) throw new Error("Choose a CV file.");
      return talentApi.uploadCandidate({
        requisition_id: id,
        full_name: applicant.full_name,
        email: applicant.email,
        phone: applicant.phone,
        applied_date: applicant.applied_date || undefined,
        cv: cvFile,
      });
    },
    onSuccess: (created) => {
      setSelectedId(created.id);
      setError(null);
      refresh();
      if (created.score_source === "MANUAL") {
        setPendingTicks(created);
        setDraftTicks([]);
        return;
      }
      closeAdd();
    },
    onError: (err) => setError((err as Error).message),
  });
  const tickMut = useMutation({
    mutationFn: ({ candidateId, names }: { candidateId: number; names: string[]; origin: "profile" | "add" }) =>
      talentApi.saveSkillTicks(candidateId, names),
    onSuccess: (updated, variables) => {
      setSelectedId(updated.id);
      setError(null);
      const note = `Skill marks saved. Match is ${updated.match_score.toFixed(0)}%.`;
      setProfileSaved(note);
      if (variables.origin === "add") {
        setAddSaved(note);
        setPendingTicks(updated);
      }
      refresh();
    },
    onError: (err) => setError((err as Error).message),
  });
  const replaceMut = useMutation({
    mutationFn: (file: File) => {
      if (!selected) throw new Error("Select a candidate.");
      return talentApi.replaceCv(selected.id, file);
    },
    onSuccess: (updated) => {
      setSelectedId(updated.id);
      setError(null);
      refresh();
    },
    onError: (err) => setError((err as Error).message),
  });
  const stageMut = useMutation({
    mutationFn: ({ candidateId, stage }: { candidateId: number; stage: string }) =>
      talentApi.updateCandidate(candidateId, { stage }),
    onSuccess: (updated) => {
      setSelectedId(updated.id);
      setError(null);
      refresh();
    },
    onError: (err) => setError((err as Error).message),
  });
  const cardMut = useMutation({
    mutationFn: () => {
      if (!selected || user?.employee_id == null) {
        throw new Error("Your login is not linked to an employee, so a scorecard cannot name you.");
      }
      return talentApi.addScorecard(selected.id, {
        interviewer_employee_id: user.employee_id,
        score: Number(card.score),
        notes: card.notes,
      });
    },
    onSuccess: () => {
      setCard({ score: "4", notes: "" });
      setError(null);
      refresh();
    },
    onError: (err) => setError((err as Error).message),
  });
  const hireMut = useMutation({
    mutationFn: () => {
      if (!selected) throw new Error("Select a candidate.");
      return talentApi.hire(selected.id, {
        first_name: hire.first_name,
        last_name: hire.last_name,
        base_salary: Number(hire.base_salary),
        work_arrangement: hire.work_arrangement,
        manager_id: hire.manager_id ? Number(hire.manager_id) : null,
      });
    },
    onSuccess: () => {
      setError(null);
      refresh();
    },
    onError: (err) => setError((err as Error).message),
  });

  function openCandidate(candidate: Candidate) {
    setSelectedId(candidate.id);
    setError(null);
    const parts = candidate.full_name.trim().split(/\s+/);
    setHire((current) => ({
      ...current,
      first_name: parts[0] ?? "",
      last_name: parts.slice(1).join(" ") || parts[0] || "",
    }));
  }

  function toggleName(list: string[], name: string): string[] {
    return list.includes(name) ? list.filter((item) => item !== name) : [...list, name];
  }

  const allCandidates = candidates.data?.items ?? [];
  const stageCounts = PIPELINE_STAGES.map((stage) => ({
    stage,
    count: allCandidates.filter((item) => item.stage === stage).length,
  }));
  const stageOrder = new Map<string, number>(PIPELINE_STAGES.map((stage, index) => [stage, index]));
  const visibleCandidates = allCandidates
    .filter((candidate) => {
      const haystack = `${candidate.full_name} ${candidate.email}`.toLowerCase();
      if (search.trim() && !haystack.includes(search.trim().toLowerCase())) return false;
      if (stageFilter && candidate.stage !== stageFilter) return false;
      return true;
    })
    .sort((left, right) => {
      const byStage = (stageOrder.get(left.stage) ?? 99) - (stageOrder.get(right.stage) ?? 99);
      if (byStage !== 0) return byStage;
      if (right.match_score !== left.match_score) return right.match_score - left.match_score;
      return left.full_name.localeCompare(right.full_name);
    });

  const req = requisition.data;
  const tickNames = pendingTicks?.position_skill_names ?? [];

  return (
    <div className="space-y-5">
      <div className="hrm-card p-6">
        <Link to="/talent/requisitions" className="inline-flex items-center gap-1 text-xs font-extrabold text-[#FF7B1D]">
          <ArrowLeft className="h-3.5 w-3.5" />
          All requisitions
        </Link>
        {requisition.isLoading ? (
          <p className="mt-3 text-xs font-semibold text-[#64728C]">Loading pipeline...</p>
        ) : requisition.error ? (
          <p className="mt-3 text-xs font-bold text-[#D9430E]">{(requisition.error as Error).message}</p>
        ) : req ? (
          <div className="mt-3 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-lg font-extrabold text-[#38455D]">{req.title}</h1>
              <p className="mt-1 text-xs font-semibold text-[#64728C]">
                {req.req_code} · {req.department_name} · {req.position_title} · {req.status} · {req.hired_count}/
                {req.openings} hired · {req.active_candidate_count} active applicants
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button type="button" className="hrm-btn-secondary py-2 text-xs" onClick={() => setShowInfo((open) => !open)}>
                {showInfo ? "Hide position info" : "Position info"}
              </button>
              {req.status === "OPEN" && (
                <button type="button" className="hrm-btn-main py-2 text-xs" onClick={() => setShowAdd(true)}>
                  <UserPlus className="h-4 w-4" />
                  Add applicant
                </button>
              )}
            </div>
          </div>
        ) : null}
      </div>

      {showInfo && req && <PositionInfo requisition={req} />}

      {error && <div className="rounded-2xl bg-[#FFF1EC] px-4 py-3 text-xs font-bold text-[#D9430E]">{error}</div>}

      <div className="hrm-card overflow-hidden">
        <div className="grid grid-cols-1 gap-3 border-b border-[#E8EAEF] p-4 md:grid-cols-[1fr_220px]">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[#9AA5B8]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search applicant name or email"
              className="hrm-input pl-9 text-xs"
            />
          </div>
          <select value={stageFilter} onChange={(e) => setStageFilter(e.target.value)} className="hrm-input text-xs">
            <option value="">All stages, including rejected</option>
            {PIPELINE_STAGES.map((stage) => (
              <option key={stage} value={stage}>
                {stage} ({stageCounts.find((item) => item.stage === stage)?.count ?? 0})
              </option>
            ))}
          </select>
        </div>
        {candidates.isLoading ? (
          <div className="p-8 text-center text-xs font-semibold text-[#64728C]">Loading applicants...</div>
        ) : candidates.error ? (
          <div className="p-6 text-xs font-bold text-[#D9430E]">{(candidates.error as Error).message}</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E8EAEF] bg-[#F6F5FB] text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
                <tr>
                  <th className="px-5 py-3.5">Applicant</th>
                  <th className="px-4 py-3.5">Stage</th>
                  <th className="px-4 py-3.5">Match</th>
                  <th className="px-4 py-3.5">Applied</th>
                  <th className="px-5 py-3.5 text-right">Profile</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E8EAEF]">
                {visibleCandidates.map((candidate) => (
                  <tr
                    key={candidate.id}
                    className={`transition hover:bg-[#FFF9F4] ${selectedId === candidate.id ? "bg-[#FFF9F4]" : ""}`}
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-extrabold text-[#38455D]">{candidate.full_name}</div>
                      <div className="text-[11px] font-semibold text-[#64728C]">{candidate.email}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="rounded-full bg-[#F6F5FB] px-2.5 py-1 text-[11px] font-extrabold text-[#38455D]">
                        {candidate.stage}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 font-extrabold text-[#76BC21]">{candidate.match_score.toFixed(0)}%</td>
                    <td className="px-4 py-3.5 font-semibold text-[#64728C]">{candidate.applied_date}</td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => openCandidate(candidate)}
                        className="font-extrabold text-[#FF7B1D] hover:underline"
                      >
                        Profile
                      </button>
                    </td>
                  </tr>
                ))}
                {visibleCandidates.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-5 py-8 text-center font-semibold text-[#64728C]">
                      No applicants match this search.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selected && req && (
        <div
          className="fixed inset-0 z-40 flex items-center justify-center bg-[#38455D]/40 p-4"
          onClick={() => setSelectedId(null)}
        >
        <div
          className="hrm-card max-h-[90vh] w-full max-w-2xl space-y-5 overflow-auto p-6"
          onClick={(event) => event.stopPropagation()}
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-[11px] font-extrabold uppercase tracking-wider text-[#FF7B1D]">Applicant profile</p>
              <h2 className="mt-1 text-base font-extrabold text-[#38455D]">{selected.full_name}</h2>
              <p className="mt-1 text-xs font-semibold text-[#64728C]">
                {selected.stage} · match {selected.match_score.toFixed(0)}%
              </p>
            </div>
            <button
              type="button"
              className="rounded-full p-1 text-[#64728C] hover:bg-[#F6F5FB] hover:text-[#38455D]"
              aria-label="Close profile"
              onClick={() => setSelectedId(null)}
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          {error && <div className="rounded-2xl bg-[#FFF1EC] px-4 py-3 text-xs font-bold text-[#D9430E]">{error}</div>}
          <section>
            <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Identity</h3>
            <p className="mt-1 text-xs font-semibold leading-5 text-[#64728C]">
              {selected.email}
              {selected.phone ? ` · ${selected.phone}` : ""}
              {` · applied ${selected.applied_date}`}
              {` · ${req.req_code} ${req.title}`}
            </p>
          </section>

          <section className="space-y-3 border-t border-[#E8EAEF] pt-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <h2 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Screening</h2>
              <div className="text-right text-xs font-extrabold text-[#38455D]">
                Match {selected.match_score.toFixed(1)}% · {sourceLabel(selected.score_source)}
                <div className="mt-1 font-semibold text-[#64728C]">
                  {selected.matched_skills.length > 0 ? selected.matched_skills.join(", ") : "No required skills matched"}
                </div>
              </div>
            </div>
            {selected.score_source === "MANUAL" ? (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-[#64728C]">The CV had no readable text. Mark the skills you saw.</p>
                {selected.cv_filename && <CvPreview candidateId={selected.id} filename={selected.cv_filename} />}
                {selected.position_skill_names.map((name) => (
                  <label key={name} className="flex items-center gap-2 text-xs font-bold text-[#38455D]">
                    <input
                      type="checkbox"
                      checked={profileTicks.includes(name)}
                      onChange={() => {
                        setProfileSaved(null);
                        setProfileTicks((current) => toggleName(current, name));
                      }}
                    />
                    {name}
                  </label>
                ))}
                <button
                  type="button"
                  className="hrm-btn-main py-2 text-xs"
                  disabled={tickMut.isPending}
                  onClick={() => tickMut.mutate({ candidateId: selected.id, names: profileTicks, origin: "profile" })}
                >
                  {tickMut.isPending ? "Saving..." : "Save skill marks"}
                </button>
                {profileSaved && (
                  <p className="rounded-2xl bg-[#EAF6D8] px-3 py-2 text-xs font-extrabold text-[#3F6B12]">{profileSaved}</p>
                )}
              </div>
            ) : (
              <p className="max-h-40 overflow-auto whitespace-pre-wrap text-xs font-semibold leading-5 text-[#38455D]">
                {selected.resume_summary || "No resume summary yet."}
              </p>
            )}
            <div className="flex flex-wrap items-center gap-3">
              {selected.cv_filename ? (
                <button
                  type="button"
                  className="text-xs font-extrabold text-[#FF7B1D] hover:underline"
                  onClick={() => {
                    void downloadCandidateCv(selected.id, selected.cv_filename || "cv").catch((err: Error) => setError(err.message));
                  }}
                >
                  Download {selected.cv_filename}
                </button>
              ) : (
                <span className="text-xs font-semibold text-[#64728C]">No CV file on this applicant.</span>
              )}
              <label className="text-xs font-extrabold text-[#38455D]">
                Replace CV
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,application/pdf,text/plain"
                  className="mt-1 block text-[11px] font-semibold"
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    if (file) replaceMut.mutate(file);
                    event.target.value = "";
                  }}
                />
              </label>
            </div>
          </section>

          <section className="space-y-3 border-t border-[#E8EAEF] pt-4">
            <h2 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Interview</h2>
            {(selected.stage === "INTERVIEW" || selected.stage === "OFFER") && user?.employee_id != null && (
              <form
                className="grid gap-2 md:grid-cols-[120px_1fr_auto]"
                onSubmit={(event) => {
                  event.preventDefault();
                  cardMut.mutate();
                }}
              >
                <select className="hrm-input text-xs" value={card.score} onChange={(e) => setCard({ ...card, score: e.target.value })}>
                  {[1, 2, 3, 4, 5].map((score) => (
                    <option key={score} value={score}>
                      Score {score}
                    </option>
                  ))}
                </select>
                <input
                  className="hrm-input text-xs"
                  placeholder="Interview note"
                  value={card.notes}
                  onChange={(e) => setCard({ ...card, notes: e.target.value })}
                />
                <button type="submit" className="hrm-btn-secondary py-2 text-xs">
                  Add scorecard
                </button>
              </form>
            )}
            {selected.scorecards.length > 0 ? (
              <ul className="space-y-2">
                {selected.scorecards.map((item) => (
                  <li key={item.id} className="rounded-2xl bg-[#F6F5FB] px-4 py-2 text-xs">
                    <span className="font-extrabold text-[#38455D]">
                      {item.interviewer_name} · {item.score}/5
                    </span>
                    {item.notes && <span className="font-semibold text-[#64728C]"> — {item.notes}</span>}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs font-semibold text-[#64728C]">No scorecards yet.</p>
            )}
          </section>

          <section className="space-y-3 border-t border-[#E8EAEF] pt-4">
            <h2 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Outcome</h2>
            {selected.hired_employee_id && (
              <p className="text-xs font-extrabold text-[#38455D]">
                Hired as {selected.hired_employee_code || `employee #${selected.hired_employee_id}`}
                {" · "}
                <Link
                  to={`/talent/checklists?employee=${selected.hired_employee_id}`}
                  className="text-[#FF7B1D]"
                >
                  Onboarding checklist
                </Link>
              </p>
            )}
            <div className="flex flex-wrap gap-2">
              {selected.allowed_next_stages.map((stage) => (
                <button
                  key={stage}
                  type="button"
                  className={stage === "REJECTED" ? "hrm-btn-secondary py-2 text-xs" : "hrm-btn-main py-2 text-xs"}
                  onClick={() => stageMut.mutate({ candidateId: selected.id, stage })}
                >
                  Move to {stage}
                </button>
              ))}
            </div>
            {isHr && selected.stage === "OFFER" && (
              <form
                className="grid gap-2 md:grid-cols-3"
                onSubmit={(event) => {
                  event.preventDefault();
                  hireMut.mutate();
                }}
              >
                <input className="hrm-input text-xs" placeholder="First name" value={hire.first_name} onChange={(e) => setHire({ ...hire, first_name: e.target.value })} required />
                <input className="hrm-input text-xs" placeholder="Last name" value={hire.last_name} onChange={(e) => setHire({ ...hire, last_name: e.target.value })} required />
                <input className="hrm-input text-xs" type="number" min={1} value={hire.base_salary} onChange={(e) => setHire({ ...hire, base_salary: e.target.value })} required />
                <select className="hrm-input text-xs" value={hire.work_arrangement} onChange={(e) => setHire({ ...hire, work_arrangement: e.target.value })}>
                  <option value="HYBRID">Hybrid</option>
                  <option value="REMOTE">Remote</option>
                  <option value="ONSITE">Onsite</option>
                </select>
                <select
                  className="hrm-input text-xs"
                  value={hire.manager_id}
                  onChange={(e) => setHire({ ...hire, manager_id: e.target.value })}
                  aria-label="Department manager"
                >
                  <option value="">
                    {(managers.data?.items.length ?? 0) === 0
                      ? "No manager in this department"
                      : "No manager"}
                  </option>
                  {(managers.data?.items ?? []).map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.full_name}
                      {emp.position_title ? ` · ${emp.position_title}` : ""}
                    </option>
                  ))}
                </select>
                <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={hireMut.isPending}>
                  Hire into Core HR
                </button>
              </form>
            )}
          </section>
        </div>
        </div>
      )}

      {showAdd && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-[#38455D]/40 p-4">
          <form
            className={`hrm-card max-h-[90vh] w-full space-y-3 overflow-auto p-6 ${pendingTicks ? "max-w-3xl" : "max-w-lg"}`}
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              if (addSaved) {
                closeAdd();
                return;
              }
              if (pendingTicks) {
                tickMut.mutate({ candidateId: pendingTicks.id, names: draftTicks, origin: "add" });
                return;
              }
              addMut.mutate();
            }}
          >
            <h2 className="text-sm font-extrabold text-[#38455D]">Add applicant</h2>
            {!pendingTicks && (
              <>
                <input
                  className="hrm-input text-xs"
                  placeholder="Full name"
                  value={applicant.full_name}
                  onChange={(e) => setApplicant({ ...applicant, full_name: e.target.value })}
                  required
                />
                <input
                  className="hrm-input text-xs"
                  placeholder="Email"
                  type="email"
                  value={applicant.email}
                  onChange={(e) => setApplicant({ ...applicant, email: e.target.value })}
                  required
                />
                <input
                  className="hrm-input text-xs"
                  placeholder="Phone (optional)"
                  value={applicant.phone}
                  onChange={(e) => setApplicant({ ...applicant, phone: e.target.value })}
                />
                <input
                  className="hrm-input text-xs"
                  type="date"
                  value={applicant.applied_date}
                  onChange={(e) => setApplicant({ ...applicant, applied_date: e.target.value })}
                />
                <label className="block text-xs font-extrabold text-[#38455D]">
                  CV (.pdf, .docx, or .txt)
                  <input
                    className="mt-1 block w-full text-[11px] font-semibold"
                    type="file"
                    accept=".pdf,.docx,.txt,application/pdf,text/plain"
                    required
                    onChange={(event) => setCvFile(event.target.files?.[0] ?? null)}
                  />
                </label>
              </>
            )}
            {pendingTicks && (
              <div className="space-y-3">
                <p className="text-xs font-semibold leading-5 text-[#64728C]">
                  {pendingTicks.full_name} is on the list. This CV had no readable text, so open it and mark the skills you saw.
                  Leaving them empty keeps the match at 0%.
                </p>
                {pendingTicks.cv_filename && (
                  <CvPreview candidateId={pendingTicks.id} filename={pendingTicks.cv_filename} />
                )}
                {tickNames.map((name) => (
                  <label key={name} className="flex items-center gap-2 text-xs font-bold text-[#38455D]">
                    <input
                      type="checkbox"
                      checked={draftTicks.includes(name)}
                      onChange={() => {
                        setAddSaved(null);
                        setDraftTicks((current) => toggleName(current, name));
                      }}
                    />
                    {name}
                  </label>
                ))}
                {addSaved && (
                  <p className="rounded-2xl bg-[#EAF6D8] px-3 py-2 text-xs font-extrabold text-[#3F6B12]">{addSaved}</p>
                )}
              </div>
            )}
            {error && <p className="text-xs font-bold text-[#D9430E]">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" className="hrm-btn-secondary py-2 text-xs" onClick={closeAdd}>
                {pendingTicks ? "Close" : "Cancel"}
              </button>
              <button type="submit" className="hrm-btn-main py-2 text-xs" disabled={addMut.isPending || tickMut.isPending}>
                {addSaved ? "Done" : pendingTicks ? (tickMut.isPending ? "Saving..." : "Save skill marks") : "Add applicant"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
