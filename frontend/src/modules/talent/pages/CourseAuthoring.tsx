import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { coreHrApi } from "../../core-hr/api";
import { courseAuthoringApi, type AuthoredCourse, type CourseAction } from "../courseAuthoringApi";
import { CourseAssessmentEditor } from "./CourseAssessmentEditor";

const actionButton = "rounded border border-slate-300 px-3 py-2 text-sm font-medium text-blue-800 disabled:opacity-50";
const input = "mt-1 block w-full rounded border border-slate-300 p-2 text-sm";
const statusNames = { DRAFT: "Draft", PENDING_REVIEW: "Pending review", RETURNED: "Returned for edits", PUBLISHED: "Published" };

export function CourseAuthoring({ userId, isHr }: { userId: number; isHr: boolean }) {
  const [open, setOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [notice, setNotice] = useState("");
  const courses = useQuery({
    queryKey: ["talent", "course-authoring", "courses", userId],
    queryFn: courseAuthoringApi.listCourses,
    enabled: open,
  });

  return (
    <details className="rounded-xl border border-slate-200 bg-white p-5"
      onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-lg font-semibold">Course authoring</summary>
      {open && (
        <div className="mt-3 space-y-3">
          <button type="button" className={actionButton} onClick={() => setCreating(!creating)}>
            {creating ? "Cancel new course" : "Add course"}
          </button>
          {notice && <p role="status" className="text-sm text-green-800">{notice}</p>}
          {creating && (
            <CourseDraftForm userId={userId} isHr={isHr}
              onSaved={() => { setCreating(false); setNotice("Course draft created."); }} />
          )}
          {courses.isPending && <p role="status" className="text-sm">Loading course drafts…</p>}
          {courses.isError && <p role="alert" className="text-sm text-red-700">{courses.error.message}</p>}
          {courses.data?.length === 0 && <p className="text-sm text-slate-600">No courses awaiting publication.</p>}
          {courses.data?.map((course) => (
            <CourseDraftCard key={course.id} course={course} userId={userId} isHr={isHr} onDecision={setNotice} />
          ))}
        </div>
      )}
    </details>
  );
}

function useAuthoringRefresh(userId: number) {
  const queryClient = useQueryClient();
  return () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ["talent", "course-authoring", "courses", userId] }),
    queryClient.invalidateQueries({ queryKey: ["talent", "learning", "courses"] }),
    queryClient.invalidateQueries({ queryKey: ["talent", "learning", "skill-gaps"] }),
  ]);
}

function CourseDraftCard({ course, userId, isHr, onDecision }: {
  course: AuthoredCourse;
  userId: number;
  isHr: boolean;
  onDecision: (message: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [returning, setReturning] = useState(false);
  const [note, setNote] = useState("");
  const refresh = useAuthoringRefresh(userId);
  const decision = useMutation({
    mutationFn: (action: CourseAction) => courseAuthoringApi.decide(course, action, action === "RETURN" ? note : undefined),
    onSettled: refresh,
    onSuccess: (updated) => {
      setReturning(false);
      setNote("");
      onDecision(`${updated.title} · ${statusNames[updated.status]}`);
    },
  });
  const underReview = course.status === "PENDING_REVIEW";
  const busy = decision.isPending;

  return (
    <article className="space-y-2 rounded-lg border border-slate-200 p-4 text-sm">
      <h3 className="font-semibold">{course.title}</h3>
      <p className="text-slate-600">{course.code} · {course.department_name ?? "HR · Company-wide"} · {statusNames[course.status]}</p>
      {course.skills.length > 0 && <p>{course.skills.map((skill) => skill.name).join(", ")}</p>}
      {course.description && <p className="whitespace-pre-line">{course.description}</p>}
      {course.external_url && (
        <a className="text-blue-700 underline" href={course.external_url} target="_blank" rel="noopener noreferrer">
          Open external course
        </a>
      )}
      {course.certificate_issuer && <p>Certificate issuer: {course.certificate_issuer}</p>}
      {course.review_note && <p className="rounded bg-amber-50 p-2">HR feedback: {course.review_note}</p>}
      <div className="flex flex-wrap gap-2">
        {(isHr || !underReview) && (
          <button type="button" className={actionButton} onClick={() => setEditing(!editing)} disabled={busy}>
            {editing ? "Cancel edit" : "Edit draft"}
          </button>
        )}
        {!isHr && !underReview && (
          <button type="button" className={actionButton} disabled={editing || busy}
            onClick={() => decision.mutate("SUBMIT")}>Submit for review</button>
        )}
        {isHr && (
          <button type="button" className={actionButton} disabled={editing || returning || busy}
            onClick={() => decision.mutate("PUBLISH")}>Publish course</button>
        )}
        {isHr && underReview && (
          <button type="button" className={actionButton} disabled={editing || busy}
            onClick={() => setReturning(!returning)}>{returning ? "Cancel return" : "Return for edits"}</button>
        )}
      </div>
      {editing && <CourseDraftForm key={course.revision} userId={userId} isHr={isHr} course={course} onSaved={() => setEditing(false)} />}
      {returning && (
        <form className="space-y-2" onSubmit={(event) => {
          event.preventDefault();
          if (note.trim()) decision.mutate("RETURN");
        }}>
          <label className="block">What should change?
            <textarea className={input} value={note} onChange={(event) => setNote(event.target.value)} maxLength={1000} required />
          </label>
          <button type="submit" className={actionButton} disabled={!note.trim() || busy}>Send back to department</button>
        </form>
      )}
      {decision.isError && <p role="alert" className="text-red-700">{decision.error.message}</p>}
      <CourseAssessmentEditor courseId={course.id} canPublish={false} />
    </article>
  );
}

function CourseDraftForm({ userId, isHr, course, onSaved }: {
  userId: number;
  isHr: boolean;
  course?: AuthoredCourse;
  onSaved: () => void;
}) {
  const refresh = useAuthoringRefresh(userId);
  const [departmentId, setDepartmentId] = useState(String(course?.department_id ?? ""));
  const [selectedSkills, setSelectedSkills] = useState(course?.skills.map((skill) => skill.id) ?? []);
  const skills = useQuery({
    queryKey: ["talent", "course-authoring", "skills", userId],
    queryFn: courseAuthoringApi.listSkills,
  });
  const departments = useQuery({
    queryKey: ["talent", "course-authoring", "departments", userId],
    queryFn: coreHrApi.listDepartments,
    enabled: isHr,
  });
  const save = useMutation({
    mutationFn: (form: FormData) => courseAuthoringApi.save({
      code: String(form.get("code")),
      title: String(form.get("title")),
      description: String(form.get("description")).trim() || null,
      external_url: String(form.get("external_url")).trim() || null,
      department_id: isHr && departmentId ? Number(departmentId) : null,
      skill_ids: selectedSkills,
      ...(isHr ? { certificate_issuer: String(form.get("certificate_issuer")).trim() || null } : {}),
    }, course),
    onSettled: refresh,
    onSuccess: onSaved,
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selectedSkills.length) save.mutate(new FormData(event.currentTarget));
  }

  return (
    <form className="space-y-3 rounded-lg border border-slate-200 p-4 text-sm" onSubmit={submit}>
      <label className="block">Course code
        <input name="code" className={input} defaultValue={course?.code ?? ""} pattern="[A-Za-z0-9][A-Za-z0-9_\-]*"
          maxLength={40} required placeholder="SQL-101" />
      </label>
      <label className="block">Course title
        <input name="title" className={input} defaultValue={course?.title ?? ""} maxLength={160} required />
      </label>
      {isHr ? (
        <label className="block">Responsible department
          <select className={input} value={departmentId} disabled={!departments.data}
            onChange={(event) => setDepartmentId(event.target.value)}>
            <option value="">HR · Company-wide</option>
            {departments.data?.map((department) => (
              <option key={department.id} value={department.id}>{department.name}</option>
            ))}
          </select>
        </label>
      ) : <p>Responsible department: {course?.department_name ?? "Your department"}</p>}
      {departments.isError && <p role="alert" className="text-red-700">Could not load departments.</p>}
      <label className="block">Description and completion instructions
        <textarea name="description" className={input} defaultValue={course?.description ?? ""} maxLength={4000} />
      </label>
      <label className="block">External course URL
        <input name="external_url" className={input} type="url" defaultValue={course?.external_url ?? ""} maxLength={2048} />
      </label>
      {isHr && (
        <label className="block">Certificate issuer
          <input name="certificate_issuer" className={input} defaultValue={course?.certificate_issuer ?? ""} maxLength={160} />
        </label>
      )}
      <fieldset className="rounded border border-slate-200 p-3">
        <legend className="font-medium">Skills taught</legend>
        {skills.isPending && <p role="status">Loading skills…</p>}
        {skills.isError && <p role="alert" className="text-red-700">Could not load skills.</p>}
        <div className="grid gap-2 sm:grid-cols-2">
          {skills.data?.map((skill) => (
            <label className="flex items-center gap-2" key={skill.id}>
              <input type="checkbox" checked={selectedSkills.includes(skill.id)}
                onChange={(event) => {
                  const checked = event.target.checked;
                  setSelectedSkills((previous) => checked ? [...previous, skill.id] : previous.filter((id) => id !== skill.id));
                }} />
              {skill.name}
            </label>
          ))}
        </div>
      </fieldset>
      <button type="submit" className={actionButton}
        disabled={save.isPending || !skills.data || !selectedSkills.length || (isHr && !departments.data)}>
        {save.isPending ? "Saving…" : "Save course draft"}
      </button>
      {save.isError && <p role="alert" className="text-red-700">{save.error.message}</p>}
    </form>
  );
}
