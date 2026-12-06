import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { coreHrApi } from "../../core-hr/api";
import { talentApi } from "../api";
import type { LearningCourse } from "../types";

export function EditCourseDetails({ course }: { course: LearningCourse }) {
  const panel = useRef<HTMLDetailsElement>(null);
  const [departmentId, setDepartmentId] = useState(String(course.department_id ?? ""));
  const queryClient = useQueryClient();
  const departments = useQuery({
    queryKey: ["talent", "learning", "departments"],
    queryFn: coreHrApi.listDepartments,
  });
  const save = useMutation({
    mutationFn: (form: FormData) => {
      const department = form.get("department");
      return talentApi.updateLearningCourse(course.id, {
        department_id: department ? Number(department) : null,
        description: String(form.get("description")).trim() || null,
        external_url: String(form.get("external_url")).trim() || null,
        certificate_issuer: String(form.get("certificate_issuer")).trim() || null,
      });
    },
    onSuccess: () => {
      if (panel.current) panel.current.open = false;
      return queryClient.invalidateQueries({ queryKey: ["talent", "learning", "courses"] });
    },
  });

  return (
    <div>
      <details ref={panel} className="mt-3 border-t border-slate-200 pt-3">
      <summary className="cursor-pointer text-sm font-medium text-blue-700">Edit course details</summary>
      <form
        className="mt-3 space-y-3"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(new FormData(event.currentTarget));
        }}
      >
        <label className="block text-sm">
          Responsible department
          <select name="department" value={departmentId} onChange={(event) => setDepartmentId(event.target.value)}
            disabled={!departments.data}
            className="mt-1 block w-full rounded border border-slate-300 p-2">
            <option value="">HR · Company-wide</option>
            {departments.data?.map((department) => (
              <option key={department.id} value={department.id}>{department.name}</option>
            ))}
          </select>
        </label>
        {departments.isError && <p role="alert" className="text-sm text-red-700">Could not load departments.</p>}
        <label className="block text-sm">
          Description and completion instructions
          <textarea name="description" defaultValue={course.description ?? ""} maxLength={4000}
            className="mt-1 block w-full rounded border border-slate-300 p-2" rows={3} />
        </label>
        <label className="block text-sm">
          External course URL
          <input name="external_url" type="url" defaultValue={course.external_url ?? ""} maxLength={2048}
            className="mt-1 block w-full rounded border border-slate-300 p-2" />
        </label>
        <label className="block text-sm">
          Certificate issuer
          <input name="certificate_issuer" defaultValue={course.certificate_issuer ?? ""} maxLength={160}
            className="mt-1 block w-full rounded border border-slate-300 p-2" />
          <span className="mt-1 block text-xs text-slate-600">Enter the employer’s name for courses that issue a certificate.</span>
        </label>
        <button type="submit" disabled={!departments.data || save.isPending}
          className="rounded bg-blue-700 px-3 py-2 text-sm text-white disabled:opacity-50">
          {save.isPending ? "Saving…" : "Save details"}
        </button>
        {save.isError && <p role="alert" className="text-sm text-red-700">{save.error.message}</p>}
      </form>
      </details>
      {save.isSuccess && <p role="status" className="mt-2 text-sm text-green-700">Course details saved.</p>}
    </div>
  );
}
