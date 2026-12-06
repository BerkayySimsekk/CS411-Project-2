import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../../../core/auth/AuthContext";
import { talentApi } from "../api";
import { CompletionReview } from "./CompletionReview";
import { EditCourseDetails } from "./EditCourseDetails";
import { CourseAuthoring } from "./CourseAuthoring";
import { CourseAssessmentEditor } from "./CourseAssessmentEditor";
import { EnrollmentAssessment } from "./EnrollmentAssessment";

export function LearningPage() {
  const { user } = useAuth();
  const [selectedEmployeeId, setSelectedEmployeeId] = useState<number | null>(null);
  const canSelectEmployee = user?.role === "MANAGER" || user?.role === "HR_ADMIN";

  const employees = useQuery({
    queryKey: ["talent", "learning", "employees", user?.id],
    queryFn: talentApi.listPerformanceEmployees,
    enabled: canSelectEmployee,
  });
  const employeeId =
    (canSelectEmployee ? selectedEmployeeId : null) ?? user?.employee_id ?? null;
  const courses = useQuery({
    queryKey: ["talent", "learning", "courses", user?.id],
    queryFn: talentApi.listLearningCourses,
  });
  const profile = useQuery({
    queryKey: ["talent", "learning", "skill-gaps", user?.id, employeeId],
    queryFn: () => talentApi.getEmployeeSkillGaps(employeeId!),
    enabled: employeeId !== null,
  });
  const queryClient = useQueryClient();
  const enrollmentKey = ["talent", "learning", "enrollments", user?.id, employeeId];
  const enrollments = useQuery({
    queryKey: enrollmentKey,
    queryFn: () => talentApi.listLearningEnrollments(employeeId!),
    enabled: employeeId !== null,
  });
  const enroll = useMutation({
    mutationFn: ({ targetId, courseId }: { targetId: number; courseId: number }) =>
      talentApi.enrollInCourse(targetId, courseId),
    onSettled: (_, __, { targetId }) => queryClient.invalidateQueries({
      queryKey: ["talent", "learning", "enrollments", user?.id, targetId],
    }),
  });
  const enrolledCourseIds = new Set(enrollments.data?.map((enrollment) => enrollment.course_id));
  const courseTitles = new Map(courses.data?.map((course) => [course.id, course.title]));

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Learning &amp; Development</h1>

      <section className="rounded-xl border border-slate-200 bg-white p-5" aria-labelledby="skills-heading">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 id="skills-heading" className="text-lg font-semibold">Position skill requirements</h2>
            {profile.data?.position_title && (
              <p className="text-sm text-slate-600">{profile.data.position_title}</p>
            )}
          </div>
          {canSelectEmployee && (
            <label className="text-sm font-medium text-slate-700">
              Employee
              <select
                className="ml-2 rounded-lg border border-slate-300 bg-white px-3 py-2"
                value={selectedEmployeeId ?? ""}
                onChange={(event) => {
                  setSelectedEmployeeId(event.target.value ? Number(event.target.value) : null);
                  enroll.reset();
                }}
              >
                <option value="">{user?.employee_id ? "My profile" : "Select an employee"}</option>
                {employees.data?.items.filter((employee) => !employee.is_self).map((employee) => (
                  <option key={employee.id} value={employee.id}>
                    {employee.full_name} · {employee.employee_code}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
        {employees.isError && <p role="alert" className="mt-4 text-sm text-red-700">Could not load employees.</p>}
        {employeeId === null && (
          <p className="mt-4 text-sm text-slate-600">
            {canSelectEmployee ? "Select an employee to see their skill requirements." : "Your account has no employee profile."}
          </p>
        )}
        {employeeId !== null && profile.isPending && <p role="status" className="mt-4 text-sm">Loading skill requirements…</p>}
        {profile.isError && <p role="alert" className="mt-4 text-sm text-red-700">Could not load this employee’s skill requirements.</p>}
        {profile.data && profile.data.requirements.length === 0 && (
          <p className="mt-4 text-sm text-slate-600">
            {profile.data.position_title ? "No skills are configured for this position." : "No position is assigned."}
          </p>
        )}
        {!!profile.data?.requirements.length && (
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-slate-600">
                <tr>
                  {["Skill", "Required", "Assessed", "Gap", "Matching courses"].map((label) => (
                    <th key={label} scope="col" className="px-3 py-2">{label}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {profile.data.requirements.map((item) => (
                  <tr key={item.skill.id}>
                    <th scope="row" className="px-3 py-3 font-medium">{item.skill.name}</th>
                    <td className="px-3 py-3">{item.required_level}/5</td>
                    <td className="px-3 py-3">
                      {item.assessed_level === null ? "Not assessed" : `${item.assessed_level}/5`}
                      {item.last_assessed_date && <span className="block text-xs text-slate-500">{item.last_assessed_date}</span>}
                    </td>
                    <td className="px-3 py-3">{item.gap === null ? "—" : item.gap === 0 ? "Meets requirement" : item.gap}</td>
                    <td className="px-3 py-3">
                      {item.gap === 0 ? "—" : courses.isPending ? "Loading…" : courses.isError ? "Unavailable" :
                        item.course_ids.map((id) => courseTitles.get(id)).filter(Boolean).join(", ") || "No matching course"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {employeeId !== null && (
        <section className="rounded-xl border border-slate-200 bg-white p-5" aria-labelledby="enrollments-heading">
          <h2 id="enrollments-heading" className="text-lg font-semibold">
            {employeeId === user?.employee_id ? "My Learning" : "Employee learning"}
          </h2>
          {enrollments.isPending && <p role="status" className="mt-3 text-sm">Loading enrollments…</p>}
          {enrollments.isError && <p role="alert" className="mt-3 text-sm text-red-700">Could not load enrollments.</p>}
          {enrollments.data?.length === 0 && <p className="mt-3 text-sm text-slate-600">No course enrollments yet.</p>}
          {!!enrollments.data?.length && (
            <ul className="mt-3 divide-y divide-slate-100">
              {enrollments.data.map((item) => (
                <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                  <span className="font-medium">{item.course_title}</span>
                  <span className="text-slate-600">
                    {item.status === "COMPLETED" ? "Completed" : "Enrolled"} · {item.enrolled_on}
                  </span>
                  {user && <EnrollmentAssessment key={`${user.id}-${item.id}`} enrollmentId={item.id}
                    employeeId={employeeId} userId={user.id}
                    canTake={employeeId === user.employee_id && item.status === "ENROLLED"} />}
                  {user && item.status === "COMPLETED" && (
                    <CompletionReview key={`${user.id}-${item.id}-review`} userId={user.id}
                      employeeId={employeeId} enrollmentId={item.id} />
                  )}
                </li>
              ))}
            </ul>
          )}
          {enroll.isError && enroll.variables?.targetId === employeeId && (
            <p role="alert" className="mt-3 text-sm text-red-700">{enroll.error.message}</p>
          )}
        </section>
      )}

      {user && canSelectEmployee && (
        <CourseAuthoring key={user.id} userId={user.id} isHr={user.role === "HR_ADMIN"} />
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5" aria-labelledby="catalog-heading">
        <h2 id="catalog-heading" className="text-lg font-semibold">Course catalog</h2>
        {courses.isPending && <p role="status" className="mt-3 text-sm">Loading courses…</p>}
        {courses.isError && <p role="alert" className="mt-3 text-sm text-red-700">Could not load the course catalog.</p>}
        {courses.data?.length === 0 && <p className="mt-3 text-sm text-slate-600">No active courses.</p>}
        {!!courses.data?.length && (
          <ul className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {courses.data.map((course) => (
              <li key={course.id} className="rounded-lg border border-slate-200 p-4">
                <p className="text-xs text-slate-500">{course.code}</p>
                <h3 className="mt-1 font-medium text-slate-900">{course.title}</h3>
                {course.skills.length > 0 && (
                  <p className="mt-2 text-sm text-slate-600">{course.skills.map((skill) => skill.name).join(", ")}</p>
                )}
                <details className="mt-3">
                  <summary className="cursor-pointer text-sm font-medium text-blue-700">Course details</summary>
                  <p className="mt-2 text-sm text-slate-600">Responsible team: {course.department_name ?? "HR · Company-wide"}</p>
                  {course.description && <p className="mt-2 whitespace-pre-line text-sm">{course.description}</p>}
                  {course.external_url && (
                    <a href={course.external_url} target="_blank" rel="noopener noreferrer"
                      className="mt-2 inline-block text-sm font-medium text-blue-700 underline">
                      Open external course
                    </a>
                  )}
                </details>
                {employeeId !== null && enrollments.data && (
                  <button
                    type="button"
                    className="mt-3 rounded bg-blue-700 px-3 py-2 text-sm text-white disabled:bg-slate-500"
                    disabled={enroll.isPending || enrolledCourseIds.has(course.id)}
                    onClick={() => enroll.mutate({ targetId: employeeId, courseId: course.id })}
                  >
                    {enrolledCourseIds.has(course.id) ? "Enrolled" : employeeId === user?.employee_id ? "Enroll" : "Enroll selected employee"}
                  </button>
                )}
                {user?.role === "HR_ADMIN" && <EditCourseDetails course={course} />}
                {user && course.can_edit_assessment && (
                  <CourseAssessmentEditor key={`${user.id}-${course.id}`} courseId={course.id} canPublish={user.role === "HR_ADMIN"} />
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}