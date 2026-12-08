import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Award,
  Briefcase,
  Download,
  Edit3,
  FileText,
  History,
  Lock,
  Plus,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { formatCurrency, StatusBadge } from "../components/StatusBadge";
import { useFlashMessages } from "../components/useFlashMessages";

type ProfileTab = "overview" | "contracts" | "history" | "qualifications" | "documents";


// Who decided the exit drives People Analytics ("Chose to leave" vs "Company decision").
// Keep in step with backend/app/modules/core_hr/separation_reasons.py.
const SEPARATION_REASONS: { label: string; reasons: string[] }[] = [
  {
    label: "Employee chose to leave",
    reasons: [
      "Career Growth Opportunity",
      "Compensation & Market Offer",
      "Workload & Burnout",
      "Relocation",
      "Personal Reasons",
      "Retirement",
    ],
  },
  {
    label: "Company decision",
    reasons: [
      "Performance Separation",
      "Misconduct Dismissal",
      "Layoff / Redundancy",
      "Position Eliminated",
      "End of Fixed-Term Contract",
    ],
  },
];

export function EmployeeProfilePage() {
  const { id } = useParams<{ id: string }>();
  const employeeId = Number(id);
  const { user } = useAuth();
  const qc = useQueryClient();

  const isHrAdmin = user?.role === "HR_ADMIN";
  const isSelf = user?.employee_id === employeeId;

  const [tab, setTab] = useState<ProfileTab>("overview");
  const [showEditModal, setShowEditModal] = useState(false);
  const { feedback, errorMsg, setFeedback, setErrorMsg } = useFlashMessages();
  const [editError, setEditError] = useState<string | null>(null);

  const { data: profile, isLoading, error } = useQuery({
    queryKey: ["core-hr", "employee", employeeId],
    queryFn: () => coreHrApi.getEmployeeProfile(employeeId),
    enabled: Number.isFinite(employeeId),
  });

  const { data: departments = [] } = useQuery({
    queryKey: ["core-hr", "departments"],
    queryFn: () => coreHrApi.listDepartments(),
    enabled: isHrAdmin,
  });
  const { data: positions = [] } = useQuery({
    queryKey: ["core-hr", "positions"],
    queryFn: () => coreHrApi.listPositions(),
    enabled: isHrAdmin,
  });
  const { data: managerLookup } = useQuery({
    queryKey: ["core-hr", "employees", "manager-lookup"],
    queryFn: () => coreHrApi.listEmployees({ status: "ACTIVE", limit: 200 }),
    enabled: isHrAdmin && showEditModal,
  });

  // Edit HRIS form
  const [editForm, setEditForm] = useState({
    department_id: "",
    position_id: "",
    manager_id: "",
    base_salary: "",
    work_arrangement: "HYBRID",
    status: "ACTIVE",
    phone: "",
    address: "",
    termination_reason: "",
    termination_date: "",
    change_note: "",
  });

  function openEditModal() {
    if (!profile) return;
    setEditForm({
      department_id: String(profile.department_id),
      position_id: String(profile.position_id),
      manager_id: profile.manager_id ? String(profile.manager_id) : "",
      base_salary: String(profile.base_salary ?? ""),
      work_arrangement: profile.work_arrangement,
      status: profile.status,
      phone: profile.phone ?? "",
      address: profile.address ?? "",
      termination_reason: profile.termination_reason ?? "",
      termination_date: profile.termination_date ?? new Date().toISOString().slice(0, 10),
      change_note: "",
    });
    setEditError(null);
    setShowEditModal(true);
  }

  const updateMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      coreHrApi.updateEmployee(employeeId, payload),
    onSuccess: () => {
      setShowEditModal(false);
      setFeedback("Employee profile updated and job history recorded.");
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setEditError((e as Error).message),
  });

  // Contract form
  const [contractForm, setContractForm] = useState({
    contract_type: "FULL_TIME",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: "",
    weekly_hours: "40",
    annual_salary: "115000",
    notes: "",
  });
  const addContractMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      coreHrApi.addContract(employeeId, payload),
    onSuccess: () => {
      setFeedback("Employment contract added.");
      void qc.invalidateQueries({ queryKey: ["core-hr", "employee", employeeId] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Qualification form
  const [qualForm, setQualForm] = useState({
    qualification_type: "CERTIFICATION",
    title: "",
    institution: "",
    issued_date: "",
    credential_id: "",
  });
  const addQualMut = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      coreHrApi.addQualification(employeeId, payload),
    onSuccess: () => {
      setQualForm({
        qualification_type: "CERTIFICATION",
        title: "",
        institution: "",
        issued_date: "",
        credential_id: "",
      });
      setFeedback("Qualification added.");
      void qc.invalidateQueries({ queryKey: ["core-hr", "employee", employeeId] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });
  const delQualMut = useMutation({
    mutationFn: (qualId: number) => coreHrApi.deleteQualification(employeeId, qualId),
    onSuccess: () => {
      setFeedback("Qualification removed.");
      void qc.invalidateQueries({ queryKey: ["core-hr", "employee", employeeId] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Document upload form
  const [docTitle, setDocTitle] = useState("");
  const [docCategory, setDocCategory] = useState("CERTIFICATE");
  const [docConfidential, setDocConfidential] = useState(false);
  const [docFile, setDocFile] = useState<File | null>(null);
  const uploadDocMut = useMutation({
    mutationFn: () => {
      if (!docFile) throw new Error("Please select a file.");
      return coreHrApi.uploadDocument(employeeId, {
        title: docTitle || docFile.name,
        category: docCategory,
        is_confidential: docConfidential,
        file: docFile,
      });
    },
    onSuccess: () => {
      setDocTitle("");
      setDocFile(null);
      setFeedback("Document uploaded securely to personnel file.");
      void qc.invalidateQueries({ queryKey: ["core-hr", "employee", employeeId] });
    },
    onError: (e) => setErrorMsg(`Upload error: ${(e as Error).message}`),
  });
  const delDocMut = useMutation({
    mutationFn: (docId: number) => coreHrApi.deleteDocument(docId),
    onSuccess: () => {
      setFeedback("Document deleted.");
      void qc.invalidateQueries({ queryKey: ["core-hr", "employee", employeeId] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  if (isLoading) {
    return (
      <div className="hrm-card p-8 text-xs font-semibold text-[#64728C]">
        Loading 360° employee profile...
      </div>
    );
  }
  if (error || !profile) {
    return (
      <div className="hrm-card p-6 text-xs font-bold text-[#D9430E]">
        {(error as Error)?.message ?? "Employee not found."}
      </div>
    );
  }

  const initials = `${profile.first_name[0] ?? ""}${profile.last_name[0] ?? ""}`.toUpperCase();

  function handleUpdateSubmit(e: FormEvent) {
    e.preventDefault();
    if (!profile) return;
    const terminating = editForm.status === "TERMINATED" && profile.status !== "TERMINATED";
    if (
      terminating &&
      !window.confirm(
        `Terminate ${profile.full_name} effective ${editForm.termination_date}? This ends their contract, suspends their benefits and revokes their login.`
      )
    ) {
      return;
    }
    const payload: Record<string, unknown> = {
      department_id: Number(editForm.department_id),
      position_id: Number(editForm.position_id),
      base_salary: editForm.base_salary ? Number(editForm.base_salary) : undefined,
      work_arrangement: editForm.work_arrangement,
      status: editForm.status,
      phone: editForm.phone || null,
      address: editForm.address || null,
      termination_reason:
        editForm.status === "TERMINATED" ? editForm.termination_reason || null : null,
      change_note: editForm.change_note || undefined,
    };
    const nextManagerId = editForm.manager_id ? Number(editForm.manager_id) : null;
    if (nextManagerId !== profile.manager_id) payload.manager_id = nextManagerId;
    if (terminating && editForm.termination_date) payload.termination_date = editForm.termination_date;
    setEditError(null);
    updateMut.mutate(payload);
  }

  const tabs: { key: ProfileTab; label: string; show: boolean }[] = [
    { key: "overview", label: "Overview & Personal", show: true },
    { key: "contracts", label: `Contracts (${profile.contracts.length})`, show: profile.can_view_sensitive },
    { key: "history", label: `Job History (${profile.job_history.length})`, show: profile.can_view_sensitive },
    { key: "qualifications", label: `Qualifications (${profile.qualifications.length})`, show: true },
    { key: "documents", label: `Documents (${profile.documents.length})`, show: profile.can_view_sensitive },
  ];

  return (
    <div className="space-y-5">
      <Link
        to="/core-hr/employees"
        className="inline-flex items-center gap-1.5 text-xs font-extrabold text-[#64728C] hover:text-[#FF7B1D]"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to Employee Directory
      </Link>

      {feedback && (
        <div className="flex items-center justify-between rounded-2xl bg-[#F1F9E8] px-4 py-3 text-xs font-bold text-[#5B9814]">
          <span>{feedback}</span>
          <button type="button" onClick={() => setFeedback(null)} aria-label="Dismiss message">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center justify-between rounded-2xl bg-[#FEE2E2] px-4 py-3 text-xs font-bold text-[#B91C1C]">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)} aria-label="Dismiss error">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Header Card */}
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#FF920B] to-[#F35C17] text-lg font-extrabold text-white shadow-md">
              {initials}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-extrabold text-[#38455D]">{profile.full_name}</h1>
                <StatusBadge value={profile.status} />
                <StatusBadge value={profile.work_arrangement} />
              </div>
              <p className="mt-1 text-xs font-semibold text-[#64728C]">
                {profile.employee_code} · {profile.position_title} · {profile.department_name}
              </p>
              <p className="mt-0.5 text-xs font-semibold text-[#64728C]">
                {profile.email} {profile.phone ? `· ${profile.phone}` : ""}
              </p>
            </div>
          </div>

          {isHrAdmin && (
            <button type="button" onClick={openEditModal} className="hrm-btn-main py-2 text-xs">
              <Edit3 className="h-3.5 w-3.5" />
              Edit / Promote / Status
            </button>
          )}
        </div>

        {!profile.can_view_sensitive && (
          <div className="mt-4 flex items-center gap-2 rounded-2xl bg-[#F6F5FB] px-4 py-2.5 text-xs font-semibold text-[#64728C]">
            <Lock className="h-4 w-4 shrink-0 text-[#FF7B1D]" />
            Showing sanitized directory view. Compensation, contracts, job history, and private
            PII are restricted to HR Admin, the employee, and their direct manager.
          </div>
        )}

        {/* Sub-tabs */}
        <div className="mt-5 flex flex-wrap gap-2 border-t border-[#E8EAEF] pt-4">
          {tabs
            .filter((t) => t.show)
            .map((t) => (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`rounded-full px-4 py-1.5 text-xs font-extrabold transition ${
                  tab === t.key
                    ? "bg-[#FF7B1D] text-white"
                    : "bg-[#F6F5FB] text-[#64728C] hover:text-[#38455D]"
                }`}
              >
                {t.label}
              </button>
            ))}
        </div>
      </div>

      {/* TAB 1: Overview & Personal */}
      {tab === "overview" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">Employment &amp; Org Details</h2>
            <dl className="mt-4 grid grid-cols-2 gap-y-3 text-xs">
              <dt className="font-bold text-[#64728C]">Department</dt>
              <dd className="font-bold text-[#38455D]">{profile.department_name}</dd>
              <dt className="font-bold text-[#64728C]">Position</dt>
              <dd className="font-bold text-[#38455D]">{profile.position_title}</dd>
              <dt className="font-bold text-[#64728C]">Reporting Manager</dt>
              <dd className="font-bold text-[#38455D]">
                {profile.manager_id ? (
                  <Link
                    to={`/core-hr/employees/${profile.manager_id}`}
                    className="text-[#FF7B1D] hover:underline"
                  >
                    {profile.manager_name}
                  </Link>
                ) : (
                  "Top-Level Executive"
                )}
              </dd>
              <dt className="font-bold text-[#64728C]">Hire Date</dt>
              <dd className="font-bold text-[#38455D]">{profile.hire_date}</dd>
              <dt className="font-bold text-[#64728C]">Last Promotion</dt>
              <dd className="font-bold text-[#38455D]">{profile.last_promotion_date ?? "—"}</dd>
              {profile.can_view_sensitive && (
                <>
                  <dt className="font-bold text-[#64728C]">Annual Base Salary</dt>
                  <dd className="font-extrabold text-[#5B9814]">
                    {formatCurrency(profile.base_salary)}
                  </dd>
                  <dt className="font-bold text-[#64728C]">Annual / Sick Leave</dt>
                  <dd className="font-bold text-[#38455D]">
                    {profile.annual_leave_balance}d annual · {profile.sick_leave_balance}d sick
                  </dd>
                </>
              )}
            </dl>
          </div>

          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">
              {profile.can_view_sensitive ? "Personal & Emergency Info" : "Direct Reports"}
            </h2>
            {profile.can_view_sensitive ? (
              <dl className="mt-4 grid grid-cols-2 gap-y-3 text-xs">
                <dt className="font-bold text-[#64728C]">Date of Birth</dt>
                <dd className="font-bold text-[#38455D]">
                  {profile.date_of_birth ??
                    (!isHrAdmin && !isSelf ? "Restricted (HR & Self)" : "—")}
                </dd>
                <dt className="font-bold text-[#64728C]">National ID (Masked)</dt>
                <dd className="font-mono font-bold text-[#38455D]">
                  {profile.national_id_masked ??
                    (!isHrAdmin && !isSelf ? "Restricted (HR & Self)" : "—")}
                </dd>
                <dt className="font-bold text-[#64728C]">Home Address</dt>
                <dd className="font-bold text-[#38455D]">
                  {profile.address ?? (!isHrAdmin && !isSelf ? "Restricted (HR & Self)" : "—")}
                </dd>
                <dt className="font-bold text-[#64728C]">Emergency Contact</dt>
                <dd className="font-bold text-[#38455D]">
                  {profile.emergency_contact_name ?? "—"}
                  {profile.emergency_contact_phone ? ` (${profile.emergency_contact_phone})` : ""}
                </dd>
              </dl>
            ) : null}

            {profile.direct_reports.length > 0 && (
              <div className={profile.can_view_sensitive ? "mt-5 border-t border-[#E8EAEF] pt-4" : "mt-3"}>
                <div className="text-xs font-extrabold text-[#64728C]">
                  Direct Reports ({profile.direct_reports.length})
                </div>
                <div className="mt-2 flex flex-wrap gap-2">
                  {profile.direct_reports.map((rep) => (
                    <Link
                      key={rep.id}
                      to={`/core-hr/employees/${rep.id}`}
                      className="rounded-full bg-[#F6F5FB] px-3 py-1 text-xs font-bold text-[#38455D] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                    >
                      {rep.full_name} · {rep.position_title}
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: Contracts */}
      {tab === "contracts" && profile.can_view_sensitive && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <div className="flex items-center gap-2">
              <Briefcase className="h-4 w-4 text-[#FF7B1D]" />
              <h2 className="text-sm font-extrabold text-[#38455D]">Employment Contracts</h2>
            </div>
            <div className="mt-4 space-y-3">
              {profile.contracts.map((c) => (
                <div
                  key={c.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E8EAEF] p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-extrabold text-[#38455D]">
                        {c.contract_type.replace(/_/g, " ")}
                      </span>
                      <StatusBadge value={c.status} />
                    </div>
                    <div className="mt-1 font-semibold text-[#64728C]">
                      Start: {c.start_date} {c.end_date ? `· End: ${c.end_date}` : "· Indefinite"} ·{" "}
                      {c.weekly_hours}h/week
                    </div>
                    {c.notes && <div className="mt-1 text-[#64728C]">{c.notes}</div>}
                  </div>
                  <div className="text-right font-extrabold text-[#38455D]">
                    {formatCurrency(c.annual_salary)} / yr
                  </div>
                </div>
              ))}
            </div>
          </div>

          {isHrAdmin && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                addContractMut.mutate({
                  contract_type: contractForm.contract_type,
                  start_date: contractForm.start_date,
                  end_date: contractForm.end_date || null,
                  weekly_hours: Number(contractForm.weekly_hours),
                  annual_salary: Number(contractForm.annual_salary),
                  status: "ACTIVE",
                  notes: contractForm.notes || null,
                });
              }}
              className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-3"
            >
              <div className="col-span-full text-sm font-extrabold text-[#38455D]">
                Add / Renew Employment Contract
              </div>
              <select
                value={contractForm.contract_type}
                onChange={(e) => setContractForm({ ...contractForm, contract_type: e.target.value })}
                className="hrm-input text-xs"
              >
                <option value="FULL_TIME">Full-Time</option>
                <option value="PART_TIME">Part-Time</option>
                <option value="CONTRACTOR">Contractor</option>
                <option value="INTERN">Intern</option>
              </select>
              <input
                type="date"
                required
                value={contractForm.start_date}
                onChange={(e) => setContractForm({ ...contractForm, start_date: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                type="number"
                required
                placeholder="Annual salary"
                value={contractForm.annual_salary}
                onChange={(e) => setContractForm({ ...contractForm, annual_salary: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                placeholder="Contract notes..."
                value={contractForm.notes}
                onChange={(e) => setContractForm({ ...contractForm, notes: e.target.value })}
                className="hrm-input text-xs sm:col-span-2"
              />
              <button type="submit" className="hrm-btn-main py-2 text-xs">
                <Plus className="h-3.5 w-3.5" />
                Save Contract
              </button>
            </form>
          )}
        </div>
      )}

      {/* TAB 3: Job & Compensation History */}
      {tab === "history" && profile.can_view_sensitive && (
        <div className="hrm-card p-6">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-[#FF7B1D]" />
            <h2 className="text-sm font-extrabold text-[#38455D]">
              Job &amp; Compensation History Timeline
            </h2>
          </div>
          <div className="mt-4 space-y-3 border-l-2 border-[#FFF3E8] pl-4">
            {profile.job_history.map((h) => (
              <div key={h.id} className="rounded-2xl bg-[#F6F5FB] p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <StatusBadge value={h.change_type} />
                    <span className="font-extrabold text-[#38455D]">
                      {h.position_title} · {h.department_name}
                    </span>
                  </div>
                  <span className="font-bold text-[#64728C]">{h.effective_date}</span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center justify-between text-[#64728C]">
                  <span>{h.notes ?? "Recorded change"}</span>
                  <span className="font-extrabold text-[#38455D]">
                    {formatCurrency(h.base_salary)} / yr
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: Qualifications */}
      {tab === "qualifications" && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <div className="flex items-center gap-2">
              <Award className="h-4 w-4 text-[#FF7B1D]" />
              <h2 className="text-sm font-extrabold text-[#38455D]">
                Education, Certifications &amp; Licenses
              </h2>
            </div>
            <div className="mt-4 space-y-3">
              {profile.qualifications.map((q) => (
                <div
                  key={q.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E8EAEF] p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={q.qualification_type} />
                      <span className="font-extrabold text-[#38455D]">{q.title}</span>
                    </div>
                    <div className="mt-1 font-semibold text-[#64728C]">
                      {q.institution} {q.issued_date ? `· Issued ${q.issued_date}` : ""}{" "}
                      {q.credential_id ? `· ID: ${q.credential_id}` : ""}
                    </div>
                  </div>
                  {(isHrAdmin || isSelf) && (
                    <button
                      type="button"
                      aria-label={`Remove ${q.title}`}
                      onClick={() => delQualMut.mutate(q.id)}
                      className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FEE2E2] hover:text-[#B91C1C]"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {(isHrAdmin || isSelf) && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                addQualMut.mutate({
                  qualification_type: qualForm.qualification_type,
                  title: qualForm.title,
                  institution: qualForm.institution,
                  issued_date: qualForm.issued_date || null,
                  credential_id: qualForm.credential_id || null,
                });
              }}
              className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-3"
            >
              <div className="col-span-full text-sm font-extrabold text-[#38455D]">
                Add Qualification / Certification
              </div>
              <select
                value={qualForm.qualification_type}
                onChange={(e) => setQualForm({ ...qualForm, qualification_type: e.target.value })}
                className="hrm-input text-xs"
              >
                <option value="DEGREE">Degree</option>
                <option value="CERTIFICATION">Certification</option>
                <option value="LICENSE">License</option>
                <option value="TRAINING">Training</option>
              </select>
              <input
                required
                placeholder="Title (e.g. AWS Solutions Architect)"
                value={qualForm.title}
                onChange={(e) => setQualForm({ ...qualForm, title: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                required
                placeholder="Institution / Issuer"
                value={qualForm.institution}
                onChange={(e) => setQualForm({ ...qualForm, institution: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                type="date"
                value={qualForm.issued_date}
                onChange={(e) => setQualForm({ ...qualForm, issued_date: e.target.value })}
                className="hrm-input text-xs"
              />
              <input
                placeholder="Credential ID (optional)"
                value={qualForm.credential_id}
                onChange={(e) => setQualForm({ ...qualForm, credential_id: e.target.value })}
                className="hrm-input text-xs"
              />
              <button type="submit" className="hrm-btn-main py-2 text-xs">
                <Plus className="h-3.5 w-3.5" />
                Add Qualification
              </button>
            </form>
          )}
        </div>
      )}

      {/* TAB 5: Digital Personnel Documents */}
      {tab === "documents" && profile.can_view_sensitive && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-[#FF7B1D]" />
              <h2 className="text-sm font-extrabold text-[#38455D]">Digital Personnel Records</h2>
            </div>
            <div className="mt-4 space-y-2.5">
              {profile.documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E8EAEF] p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={doc.category} />
                      <span className="font-extrabold text-[#38455D]">{doc.title}</span>
                      {doc.is_confidential && (
                        <span className="rounded-full bg-[#FEE2E2] px-2 py-0.5 text-[10px] font-extrabold text-[#B91C1C]">
                          Confidential
                        </span>
                      )}
                    </div>
                    <div className="mt-1 font-semibold text-[#64728C]">
                      {doc.file_name} · {(doc.file_size_bytes / 1024).toFixed(1)} KB
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void coreHrApi.downloadDocument(doc.id, doc.file_name)}
                      className="inline-flex items-center gap-1 rounded-full bg-[#F6F5FB] px-3 py-1.5 text-xs font-bold text-[#38455D] hover:bg-[#FFF3E8] hover:text-[#FF7B1D]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                    {(isHrAdmin ||
                      (isSelf && !doc.is_confidential && doc.uploaded_by_user_id === user?.id)) && (
                      <button
                        type="button"
                        aria-label={`Delete ${doc.title}`}
                        onClick={() => {
                          if (window.confirm(`Permanently delete "${doc.title}"?`)) {
                            delDocMut.mutate(doc.id);
                          }
                        }}
                        className="rounded-full p-1.5 text-[#9AA5B8] hover:bg-[#FEE2E2] hover:text-[#B91C1C]"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {profile.documents.length === 0 && (
                <div className="text-xs font-semibold text-[#64728C]">
                  No personnel documents uploaded yet.
                </div>
              )}
            </div>
          </div>

          {(isHrAdmin || isSelf) && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                uploadDocMut.mutate();
              }}
              className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-4"
            >
              <div className="col-span-full text-sm font-extrabold text-[#38455D]">
                Upload Personnel Document (PDF, TXT, PNG, JPG, DOCX — max 5 MB)
              </div>
              <input
                required
                placeholder="Document title"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
                className="hrm-input text-xs"
              />
              <select
                value={docCategory}
                onChange={(e) => setDocCategory(e.target.value)}
                className="hrm-input text-xs"
              >
                <option value="CONTRACT">Contract</option>
                <option value="CERTIFICATE">Certificate</option>
                <option value="IDENTIFICATION">Identification</option>
                <option value="POLICY_ACK">Policy Acknowledgement</option>
                <option value="OTHER">Other</option>
              </select>
              <input
                type="file"
                required
                onChange={(e) => setDocFile(e.target.files?.[0] ?? null)}
                className="hrm-input text-xs"
              />
              <button
                type="submit"
                disabled={uploadDocMut.isPending}
                className="hrm-btn-main py-2 text-xs"
              >
                <Upload className="h-3.5 w-3.5" />
                {uploadDocMut.isPending ? "Uploading..." : "Upload File"}
              </button>
              {isHrAdmin && (
                <label className="col-span-full flex items-center gap-2 text-xs font-semibold text-[#64728C]">
                  <input
                    type="checkbox"
                    checked={docConfidential}
                    onChange={(e) => setDocConfidential(e.target.checked)}
                  />
                  Mark as Confidential (HR Admin &amp; employee only)
                </label>
              )}
            </form>
          )}
        </div>
      )}

      {/* Edit HRIS Modal (HR_ADMIN) */}
      {showEditModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#38455D]/40 p-4 backdrop-blur-[1px]">
          <div className="w-full max-w-xl rounded-[24px] bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-extrabold text-[#38455D]">
                Update HRIS Profile — {profile.full_name}
              </h2>
              <button
                type="button"
                onClick={() => setShowEditModal(false)}
                className="rounded-full p-1 text-[#64728C] hover:bg-[#F6F5FB]"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <hr className="my-3.5 border-[#E8EAEF]" />
            <form onSubmit={handleUpdateSubmit} className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Department</label>
                <select
                  value={editForm.department_id}
                  onChange={(e) => {
                    const nextDeptId = e.target.value;
                    const deptPositions = positions.filter(
                      (p) => p.department_id === Number(nextDeptId)
                    );
                    setEditForm({
                      ...editForm,
                      department_id: nextDeptId,
                      position_id: deptPositions[0] ? String(deptPositions[0].id) : "",
                    });
                  }}
                  className="hrm-input text-xs"
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Position</label>
                <select
                  required
                  value={editForm.position_id}
                  onChange={(e) => setEditForm({ ...editForm, position_id: e.target.value })}
                  className="hrm-input text-xs"
                >
                  {positions
                    .filter(
                      (p) =>
                        !editForm.department_id ||
                        p.department_id === Number(editForm.department_id)
                    )
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} ({p.code})
                      </option>
                    ))}
                </select>
              </div>
              <div className="col-span-full">
                <label htmlFor="edit-manager" className="mb-1 block text-xs font-bold text-[#64728C]">
                  Reporting Manager
                </label>
                <select
                  id="edit-manager"
                  value={editForm.manager_id}
                  onChange={(e) => setEditForm({ ...editForm, manager_id: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="">Top-Level / No Direct Manager</option>
                  {profile.manager_id &&
                    !(managerLookup?.items ?? []).some((m) => m.id === profile.manager_id) && (
                      <option value={profile.manager_id}>{profile.manager_name ?? "Current manager"}</option>
                    )}
                  {(managerLookup?.items ?? [])
                    .filter((m) => m.id !== profile.id)
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.full_name} — {m.position_title} ({m.department_name})
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Annual Base Salary (USD)
                </label>
                <input
                  type="number"
                  step={500}
                  value={editForm.base_salary}
                  onChange={(e) => setEditForm({ ...editForm, base_salary: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Work Arrangement
                </label>
                <select
                  value={editForm.work_arrangement}
                  onChange={(e) => setEditForm({ ...editForm, work_arrangement: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="HYBRID">Hybrid</option>
                  <option value="REMOTE">Remote</option>
                  <option value="ONSITE">Onsite</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Employment Status
                </label>
                <select
                  value={editForm.status}
                  onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
                  className="hrm-input text-xs"
                >
                  <option value="ACTIVE">Active</option>
                  <option value="ONBOARDING">Onboarding</option>
                  <option value="ON_LEAVE">On Leave</option>
                  <option value="TERMINATED">Terminated</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">Phone</label>
                <input
                  value={editForm.phone}
                  onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              {editForm.status === "TERMINATED" && (
                <>
                  <div>
                    <label htmlFor="edit-term-reason" className="mb-1 block text-xs font-bold text-[#64728C]">
                      Termination Reason
                    </label>
                    <select
                      id="edit-term-reason"
                      required
                      value={editForm.termination_reason}
                      onChange={(e) =>
                        setEditForm({ ...editForm, termination_reason: e.target.value })
                      }
                      className="hrm-input text-xs"
                    >
                      <option value="">Select a reason</option>
                      {SEPARATION_REASONS.map((group) => (
                        <optgroup key={group.label} label={group.label}>
                          {group.reasons.map((reason) => (
                            <option key={reason} value={reason}>
                              {reason}
                            </option>
                          ))}
                        </optgroup>
                      ))}
                      {editForm.termination_reason &&
                        !SEPARATION_REASONS.some((g) => g.reasons.includes(editForm.termination_reason)) && (
                          <option value={editForm.termination_reason}>{editForm.termination_reason}</option>
                        )}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="edit-term-date" className="mb-1 block text-xs font-bold text-[#64728C]">
                      Termination Date
                    </label>
                    <input
                      id="edit-term-date"
                      type="date"
                      required
                      min={profile.hire_date}
                      disabled={profile.status === "TERMINATED"}
                      value={editForm.termination_date}
                      onChange={(e) =>
                        setEditForm({ ...editForm, termination_date: e.target.value })
                      }
                      className="hrm-input text-xs"
                    />
                  </div>
                </>
              )}
              {editError && (
                <div className="col-span-full rounded-2xl bg-[#FEE2E2] px-4 py-2.5 text-xs font-bold text-[#B91C1C]">
                  {editError}
                </div>
              )}
              <div className="col-span-full">
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Job History Change Note
                </label>
                <input
                  placeholder="e.g., Q4 promotion to Senior Engineer"
                  value={editForm.change_note}
                  onChange={(e) => setEditForm({ ...editForm, change_note: e.target.value })}
                  className="hrm-input text-xs"
                />
              </div>
              <div className="col-span-full flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowEditModal(false)}
                  className="rounded-full border border-[#D8DCE6] px-5 py-2 text-xs font-bold text-[#64728C]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={updateMut.isPending}
                  className="hrm-btn-main py-2 text-xs"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
