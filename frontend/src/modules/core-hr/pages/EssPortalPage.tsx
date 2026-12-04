import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Download,
  FileText,
  HeartPulse,
  LogIn,
  LogOut,
  Receipt,
  Save,
  Send,
  Upload,
  UserCheck,
  X,
} from "lucide-react";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../api";
import { PayslipModal } from "../components/PayslipModal";
import { formatCurrency, StatusBadge } from "../components/StatusBadge";
import { useFlashMessages } from "../components/useFlashMessages";
import type { PayrollRecordItem } from "../types";

type EssTab = "profile" | "payslips" | "benefits" | "documents" | "requests";

export function EssPortalPage() {
  const { user } = useAuth();
  const canApproveTeam = user?.role === "MANAGER" || user?.role === "HR_ADMIN";
  const qc = useQueryClient();

  const [tab, setTab] = useState<EssTab>("profile");
  const { feedback, errorMsg, setFeedback, setErrorMsg } = useFlashMessages();
  const [selectedPayslip, setSelectedPayslip] = useState<PayrollRecordItem | null>(null);

  const { data: ess, isLoading } = useQuery({
    queryKey: ["core-hr", "ess-dashboard"],
    queryFn: () => coreHrApi.getEssDashboard(),
  });

  const { data: availablePlans = [] } = useQuery({
    queryKey: ["core-hr", "benefit-plans", "active"],
    queryFn: () => coreHrApi.listBenefitPlans(true),
    enabled: tab === "benefits",
  });

  const { data: teamEssRequests = [] } = useQuery({
    queryKey: ["core-hr", "ess-requests", "team"],
    queryFn: () => coreHrApi.listEssRequests("team"),
    enabled: canApproveTeam && tab === "requests",
  });

  // Profile self-update state
  const [contactForm, setContactForm] = useState<{
    phone: string;
    address: string;
    emergency_contact_name: string;
    emergency_contact_phone: string;
  } | null>(null);

  const activeContact = contactForm ?? {
    phone: ess?.profile.phone ?? "",
    address: ess?.profile.address ?? "",
    emergency_contact_name: ess?.profile.emergency_contact_name ?? "",
    emergency_contact_phone: ess?.profile.emergency_contact_phone ?? "",
  };

  const updateProfileMut = useMutation({
    mutationFn: () => coreHrApi.updateMyProfile(activeContact),
    onSuccess: () => {
      setFeedback("Your personal contact details were saved.");
      setErrorMsg(null);
      setContactForm(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const clockInMut = useMutation({
    mutationFn: () => coreHrApi.clockIn({}),
    onSuccess: () => {
      setFeedback("Clocked in for today.");
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const clockOutMut = useMutation({
    mutationFn: () => coreHrApi.clockOut({}),
    onSuccess: (res) => {
      setFeedback(`Clocked out (${res.hours_worked}h logged).`);
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // ESS HR Request form
  const [reqForm, setReqForm] = useState({
    request_type: "WORK_ARRANGEMENT_CHANGE",
    subject: "",
    details: "",
    requested_value: "",
  });
  // Only offer arrangements the employee is not already on.
  const arrangementOptions = ["REMOTE", "HYBRID", "ONSITE"].filter(
    (a) => a !== ess?.profile.work_arrangement
  );
  const selectedArrangement = arrangementOptions.includes(reqForm.requested_value)
    ? reqForm.requested_value
    : arrangementOptions[0];
  const submitReqMut = useMutation({
    mutationFn: () =>
      coreHrApi.submitEssRequest({
        ...reqForm,
        requested_value:
          reqForm.request_type === "WORK_ARRANGEMENT_CHANGE"
            ? selectedArrangement
            : reqForm.requested_value || null,
      }),
    onSuccess: () => {
      setFeedback("Self-service HR request submitted to approval workflow.");
      setErrorMsg(null);
      setReqForm({
        request_type: "WORK_ARRANGEMENT_CHANGE",
        subject: "",
        details: "",
        requested_value: "",
      });
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  const decideReqMut = useMutation({
    mutationFn: ({ id, decision }: { id: number; decision: "APPROVED" | "REJECTED" }) =>
      coreHrApi.decideEssRequest(id, { decision }),
    onSuccess: (res) => {
      setFeedback(`HR Request #${res.id} marked ${res.status}.`);
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Self Benefit enroll/cancel
  const enrollMut = useMutation({
    mutationFn: (planId: number) =>
      coreHrApi.enrollBenefit({
        employee_id: ess!.profile.id,
        benefit_plan_id: planId,
        coverage_tier: "EMPLOYEE_ONLY",
      }),
    onSuccess: () => {
      setFeedback("Enrolled in benefit plan.");
      setErrorMsg(null);
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });
  const cancelBenMut = useMutation({
    mutationFn: (enrollmentId: number) => coreHrApi.cancelBenefit(enrollmentId),
    onSuccess: () => {
      setFeedback("Benefit enrollment cancelled.");
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  // Self Document upload
  const [docTitle, setDocTitle] = useState("");
  const [docCategory, setDocCategory] = useState("CERTIFICATE");
  const [docFile, setDocFile] = useState<File | null>(null);
  const uploadDocMut = useMutation({
    mutationFn: () => {
      if (!docFile || !ess) throw new Error("Choose a file first.");
      return coreHrApi.uploadDocument(ess.profile.id, {
        title: docTitle || docFile.name,
        category: docCategory,
        is_confidential: false,
        file: docFile,
      });
    },
    onSuccess: () => {
      setDocTitle("");
      setDocFile(null);
      setFeedback("Document uploaded to your personal file.");
      void qc.invalidateQueries({ queryKey: ["core-hr"] });
    },
    onError: (e) => setErrorMsg((e as Error).message),
  });

  if (isLoading || !ess) {
    return (
      <div className="hrm-card p-8 text-xs font-semibold text-[#64728C]">
        Loading Employee Self-Service portal...
      </div>
    );
  }

  const today = ess.today_attendance;
  const isClockedIn = Boolean(today?.clock_in_at && !today?.clock_out_at);
  const enrolledPlanIds = new Set(ess.my_benefits.map((b) => b.benefit_plan_id));

  function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    updateProfileMut.mutate();
  }

  return (
    <div className="space-y-5">
      {/* Top Personal Portal Banner */}
      <div className="hrm-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <UserCheck className="h-5 w-5 text-[#FF7B1D]" />
              <h1 className="text-lg font-extrabold text-[#38455D]">
                Employee Self-Service Portal — {ess.profile.full_name}
              </h1>
              <StatusBadge value={ess.profile.work_arrangement} />
            </div>
            <p className="mt-1 text-xs font-semibold text-[#64728C]">
              {ess.profile.employee_code} · {ess.profile.position_title} ·{" "}
              {ess.profile.department_name} · Annual Leave:{" "}
              <strong className="text-[#38455D]">
                {ess.leave_balance.annual_leave_balance}d
              </strong>{" "}
              · Sick Leave:{" "}
              <strong className="text-[#38455D]">{ess.leave_balance.sick_leave_balance}d</strong>
            </p>
          </div>
          <div className="flex items-center gap-2">
            {!today && (
              <button
                type="button"
                onClick={() => clockInMut.mutate()}
                className="hrm-btn-secondary py-2 text-xs"
              >
                <LogIn className="h-3.5 w-3.5" />
                Clock In
              </button>
            )}
            {isClockedIn && (
              <button
                type="button"
                onClick={() => clockOutMut.mutate()}
                className="hrm-btn-main py-2 text-xs"
              >
                <LogOut className="h-3.5 w-3.5" />
                Clock Out
              </button>
            )}
            {today?.clock_out_at && (
              <span className="rounded-full bg-[#F1F9E8] px-3.5 py-1.5 text-xs font-extrabold text-[#5B9814]">
                Shift Logged ({today.hours_worked}h)
              </span>
            )}
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2 border-t border-[#E8EAEF] pt-4">
          {[
            { key: "profile" as EssTab, label: "My Profile & Contact", icon: UserCheck },
            { key: "payslips" as EssTab, label: `My Payslips (${ess.my_payslips.length})`, icon: Receipt },
            { key: "benefits" as EssTab, label: `My Benefits (${ess.my_benefits.length})`, icon: HeartPulse },
            { key: "documents" as EssTab, label: `My Documents (${ess.profile.documents.length})`, icon: FileText },
            {
              key: "requests" as EssTab,
              label: `HR Requests (${ess.my_requests.length}${
                ess.pending_team_ess_approvals > 0 ? ` · ${ess.pending_team_ess_approvals} team` : ""
              })`,
              icon: Send,
            },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setTab(t.key)}
                className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-extrabold transition ${
                  tab === t.key
                    ? "bg-[#FF7B1D] text-white"
                    : "bg-[#F6F5FB] text-[#64728C] hover:text-[#38455D]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {feedback && (
        <div className="flex items-center justify-between rounded-2xl bg-[#F1F9E8] px-4 py-3 text-xs font-bold text-[#5B9814]">
          <span>{feedback}</span>
          <button type="button" onClick={() => setFeedback(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}
      {errorMsg && (
        <div className="flex items-center justify-between rounded-2xl bg-[#FFF3E8] px-4 py-3 text-xs font-bold text-[#D9430E]">
          <span>{errorMsg}</span>
          <button type="button" onClick={() => setErrorMsg(null)}>
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* TAB 1: My Profile & Contact Self-Update */}
      {tab === "profile" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <form onSubmit={handleSaveProfile} className="hrm-card space-y-3.5 p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">
              Update My Personal Contact &amp; Emergency Info
            </h2>
            <div>
              <label className="mb-1 block text-xs font-bold text-[#64728C]">Phone Number</label>
              <input
                value={activeContact.phone}
                onChange={(e) => setContactForm({ ...activeContact, phone: e.target.value })}
                className="hrm-input text-xs"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-[#64728C]">Home Address</label>
              <input
                value={activeContact.address}
                onChange={(e) => setContactForm({ ...activeContact, address: e.target.value })}
                className="hrm-input text-xs"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Emergency Contact Name
                </label>
                <input
                  value={activeContact.emergency_contact_name}
                  onChange={(e) =>
                    setContactForm({ ...activeContact, emergency_contact_name: e.target.value })
                  }
                  className="hrm-input text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold text-[#64728C]">
                  Emergency Phone
                </label>
                <input
                  value={activeContact.emergency_contact_phone}
                  onChange={(e) =>
                    setContactForm({ ...activeContact, emergency_contact_phone: e.target.value })
                  }
                  className="hrm-input text-xs"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={updateProfileMut.isPending}
              className="hrm-btn-main py-2 text-xs"
            >
              <Save className="h-3.5 w-3.5" />
              Save Contact Changes
            </button>
          </form>

          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">My HRIS Employment Summary</h2>
            <dl className="mt-4 grid grid-cols-2 gap-y-3 text-xs">
              <dt className="font-bold text-[#64728C]">Employee Code</dt>
              <dd className="font-bold text-[#38455D]">{ess.profile.employee_code}</dd>
              <dt className="font-bold text-[#64728C]">Work Email</dt>
              <dd className="font-bold text-[#38455D]">{ess.profile.email}</dd>
              <dt className="font-bold text-[#64728C]">Manager</dt>
              <dd className="font-bold text-[#38455D]">{ess.profile.manager_name ?? "Executive"}</dd>
              <dt className="font-bold text-[#64728C]">Hire Date</dt>
              <dd className="font-bold text-[#38455D]">{ess.profile.hire_date}</dd>
              <dt className="font-bold text-[#64728C]">Annual Base Salary</dt>
              <dd className="font-extrabold text-[#5B9814]">
                {formatCurrency(ess.profile.base_salary)}
              </dd>
              <dt className="font-bold text-[#64728C]">Pending Annual Leave</dt>
              <dd className="font-bold text-[#FF7B1D]">
                {ess.leave_balance.pending_annual_days}d
              </dd>
            </dl>
          </div>
        </div>
      )}

      {/* TAB 2: My Payslips */}
      {tab === "payslips" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {ess.my_payslips.map((rec) => (
            <div key={rec.id ?? rec.pay_period} className="hrm-card p-5">
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-[#FFF3E8] px-3 py-0.5 text-xs font-extrabold text-[#FF7B1D]">
                  {rec.pay_period}
                </span>
                <StatusBadge value={rec.status} />
              </div>
              <div className="mt-3 text-2xl font-extrabold text-[#38455D]">
                {formatCurrency(rec.net_pay)}
              </div>
              <div className="mt-1 text-xs font-semibold text-[#64728C]">
                Gross {formatCurrency(rec.gross_pay)} · Deductions -{formatCurrency(rec.deductions)}
              </div>
              <button
                type="button"
                onClick={() => setSelectedPayslip(rec)}
                className="mt-4 w-full rounded-full bg-[#F6F5FB] py-2 text-xs font-extrabold text-[#38455D] hover:bg-[#FF7B1D] hover:text-white"
              >
                Open Itemized Payslip
              </button>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: My Benefits */}
      {tab === "benefits" && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">My Active Benefit Enrollments</h2>
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
              {ess.my_benefits.map((b) => (
                <div
                  key={b.id}
                  className="flex items-center justify-between rounded-2xl border border-[#E8EAEF] p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={b.category} />
                      <span className="font-extrabold text-[#38455D]">{b.plan_name}</span>
                    </div>
                    <div className="mt-1 font-semibold text-[#64728C]">
                      Employee: {formatCurrency(b.employee_monthly_cost)}/mo · Employer:{" "}
                      {formatCurrency(b.employer_monthly_cost)}/mo
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      if (
                        window.confirm(
                          `Drop your ${b.plan_name} enrollment? Coverage ends and the deduction stops from the next payroll run.`
                        )
                      ) {
                        cancelBenMut.mutate(b.id);
                      }
                    }}
                    className="rounded-full bg-[#FEE2E2] px-3 py-1 text-[11px] font-bold text-[#B91C1C]"
                  >
                    Drop
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">Available Benefit Plans</h2>
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
              {availablePlans
                .filter((p) => !enrolledPlanIds.has(p.id))
                .map((p) => (
                  <div
                    key={p.id}
                    className="flex items-center justify-between rounded-2xl bg-[#F6F5FB] p-4 text-xs"
                  >
                    <div>
                      <div className="font-extrabold text-[#38455D]">{p.name}</div>
                      <div className="mt-0.5 text-[#64728C]">
                        Your cost: {formatCurrency(p.employee_monthly_cost)}/mo
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => enrollMut.mutate(p.id)}
                      className="hrm-btn-secondary py-1.5 px-4 text-xs"
                    >
                      Enroll
                    </button>
                  </div>
                ))}
              {availablePlans.filter((p) => !enrolledPlanIds.has(p.id)).length === 0 && (
                <div className="text-xs font-semibold text-[#64728C]">
                  You are enrolled in all active company benefit plans.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: My Documents */}
      {tab === "documents" && (
        <div className="space-y-4">
          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">My Personnel Documents</h2>
            <div className="mt-4 space-y-2.5">
              {ess.profile.documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between rounded-2xl border border-[#E8EAEF] p-4 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={doc.category} />
                      <span className="font-extrabold text-[#38455D]">{doc.title}</span>
                    </div>
                    <div className="mt-1 font-semibold text-[#64728C]">{doc.file_name}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void coreHrApi.downloadDocument(doc.id, doc.file_name)}
                    className="inline-flex items-center gap-1 rounded-full bg-[#FFF3E8] px-3.5 py-1.5 font-extrabold text-[#FF7B1D]"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download
                  </button>
                </div>
              ))}
            </div>
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              uploadDocMut.mutate();
            }}
            className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-4"
          >
            <div className="col-span-full text-sm font-extrabold text-[#38455D]">
              Upload Personal Document
            </div>
            <input
              required
              placeholder="Document Title"
              value={docTitle}
              onChange={(e) => setDocTitle(e.target.value)}
              className="hrm-input text-xs"
            />
            <select
              value={docCategory}
              onChange={(e) => setDocCategory(e.target.value)}
              className="hrm-input text-xs"
            >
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
            <button type="submit" className="hrm-btn-main py-2 text-xs">
              <Upload className="h-3.5 w-3.5" />
              Upload
            </button>
          </form>
        </div>
      )}

      {/* TAB 5: HR Requests + Manager Team Approvals */}
      {tab === "requests" && (
        <div className="space-y-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitReqMut.mutate();
            }}
            className="hrm-card grid grid-cols-1 gap-3 p-6 sm:grid-cols-2"
          >
            <div className="col-span-full text-sm font-extrabold text-[#38455D]">
              Submit HR Self-Service Request
            </div>
            <select
              value={reqForm.request_type}
              onChange={(e) => setReqForm({ ...reqForm, request_type: e.target.value })}
              className="hrm-input text-xs"
            >
              <option value="WORK_ARRANGEMENT_CHANGE">Work Arrangement Change</option>
              <option value="EMPLOYMENT_CERTIFICATE">Employment Verification Certificate</option>
              <option value="PROFILE_UPDATE">Official HRIS Profile Correction</option>
              <option value="BENEFIT_CHANGE">Benefits Inquiry / Life Event</option>
              <option value="OTHER">General HR Request</option>
            </select>
            {reqForm.request_type === "WORK_ARRANGEMENT_CHANGE" ? (
              <select
                value={selectedArrangement}
                onChange={(e) => setReqForm({ ...reqForm, requested_value: e.target.value })}
                className="hrm-input text-xs"
                aria-label="Requested work arrangement"
              >
                {arrangementOptions.map((a) => (
                  <option key={a} value={a}>
                    Request: {a} (currently {ess.profile.work_arrangement})
                  </option>
                ))}
              </select>
            ) : (
              <input
                placeholder="Requested value / target (optional)"
                value={reqForm.requested_value}
                onChange={(e) => setReqForm({ ...reqForm, requested_value: e.target.value })}
                className="hrm-input text-xs"
              />
            )}
            <input
              required
              placeholder="Subject"
              value={reqForm.subject}
              onChange={(e) => setReqForm({ ...reqForm, subject: e.target.value })}
              className="hrm-input text-xs sm:col-span-2"
            />
            <textarea
              required
              rows={2}
              placeholder="Provide details for your manager / HR team..."
              value={reqForm.details}
              onChange={(e) => setReqForm({ ...reqForm, details: e.target.value })}
              className="hrm-input text-xs sm:col-span-2"
            />
            <div className="col-span-full flex justify-end">
              <button type="submit" className="hrm-btn-main py-2 text-xs">
                <Send className="h-3.5 w-3.5" />
                Submit Request
              </button>
            </div>
          </form>

          {canApproveTeam && teamEssRequests.filter((r) => r.status === "PENDING").length > 0 && (
            <div className="hrm-card p-6">
              <h2 className="text-sm font-extrabold text-[#38455D]">
                Pending Team Self-Service Requests
              </h2>
              <div className="mt-3 divide-y divide-[#E8EAEF]">
                {teamEssRequests
                  .filter((r) => r.status === "PENDING")
                  .map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-extrabold text-[#38455D]">{r.employee_name}</span>
                          <StatusBadge value={r.request_type} />
                          {r.requested_value && (
                            <span className="font-bold text-[#FF7B1D]">→ {r.requested_value}</span>
                          )}
                        </div>
                        <div className="mt-0.5 font-semibold text-[#64728C]">
                          {r.subject}: {r.details}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => decideReqMut.mutate({ id: r.id, decision: "APPROVED" })}
                          className="hrm-btn-secondary py-1.5 px-3.5 text-xs"
                        >
                          <Check className="h-3.5 w-3.5" />
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() => decideReqMut.mutate({ id: r.id, decision: "REJECTED" })}
                          className="rounded-full bg-[#FEE2E2] px-3.5 py-1.5 text-xs font-bold text-[#B91C1C]"
                        >
                          Reject
                        </button>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          )}

          <div className="hrm-card p-6">
            <h2 className="text-sm font-extrabold text-[#38455D]">My Submitted Requests</h2>
            <div className="mt-3 divide-y divide-[#E8EAEF]">
              {ess.my_requests.map((r) => (
                <div
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <StatusBadge value={r.request_type} />
                      <span className="font-extrabold text-[#38455D]">{r.subject}</span>
                    </div>
                    <div className="mt-0.5 font-semibold text-[#64728C]">{r.details}</div>
                  </div>
                  <StatusBadge value={r.status} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <PayslipModal record={selectedPayslip} onClose={() => setSelectedPayslip(null)} />
    </div>
  );
}
