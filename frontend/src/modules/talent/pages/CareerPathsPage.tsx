import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useAuth } from "../../../core/auth/AuthContext";
import { coreHrApi } from "../../core-hr/api";
import { talentApi } from "../api";
import { careerPathsApi, type CareerPath } from "../careerPathsApi";

export function CareerPathsPage() {
  const { user } = useAuth();
  if (!user) return null;

  return (
    <div key={user.id} className="space-y-5">
      <MyCareerPaths userId={user.id} />
      {user.role === "HR_ADMIN" && <ManageCareerPaths userId={user.id} />}
    </div>
  );
}

function MyCareerPaths({ userId }: { userId: number }) {
  const [target, setTarget] = useState<CareerPath | null>(null);
  const paths = useQuery({
    queryKey: ["talent", "career-paths", "mine", userId],
    queryFn: careerPathsApi.myPaths,
  });

  return (
    <section className="hrm-card space-y-4 p-5">
      <h1 className="text-2xl font-semibold text-slate-900">My Career Paths</h1>
      {paths.isPending && <p role="status" className="text-sm">Loading career paths…</p>}
      {paths.isError && <p role="alert" className="text-sm text-red-700">{paths.error.message}</p>}
      {paths.data && !paths.data.position && <p className="text-sm">Your account has no assigned position.</p>}
      {paths.data?.position && (
        <p className="text-sm text-slate-600">
          Current role: <strong>{paths.data.position.title}</strong> · {paths.data.position.department}
        </p>
      )}
      {paths.data?.position && paths.data.paths.length === 0 && <p className="text-sm">No career paths have been defined for your current role.</p>}
      {!!paths.data?.paths.length && (
        <ul className="grid gap-3 md:grid-cols-2">
          {paths.data.paths.map((path) => (
            <li className="rounded-lg border border-slate-200 p-4" key={path.id}>
              <h2 className="font-semibold">{path.target.title}</h2>
              <p className="text-sm text-slate-600">{path.target.department}</p>
              {path.description && <p className="mt-2 text-sm">{path.description}</p>}
              <button type="button" className="mt-3 rounded border border-slate-300 px-3 py-2 text-sm font-medium text-blue-800"
                aria-expanded={target?.id === path.id} aria-controls={target?.id === path.id ? "career-role-requirements" : undefined}
                onClick={() => setTarget(target?.id === path.id ? null : path)}>
                {target?.id === path.id ? "Hide skill comparison" : "Compare my skills"}
              </button>
            </li>
          ))}
        </ul>
      )}
      {target && <TargetRequirements path={target} userId={userId} />}
    </section>
  );
}

function TargetRequirements({ path, userId }: { path: CareerPath; userId: number }) {
  const requirements = useQuery({
    queryKey: ["talent", "career-paths", "requirements", userId, path.id],
    queryFn: () => careerPathsApi.requirements(path.id),
  });
  const courses = useQuery({
    queryKey: ["talent", "learning", "courses", userId],
    queryFn: talentApi.listLearningCourses,
  });
  const names = new Map(courses.data?.map((course) => [course.id, course.title]));
  return (
    <section id="career-role-requirements" className="space-y-3 border-t border-slate-200 pt-4" aria-labelledby="career-role-heading">
      <h2 id="career-role-heading" className="font-semibold">{path.target.title} · Skill requirements</h2>
      {requirements.isPending && <p role="status" className="text-sm">Loading skill comparison…</p>}
      {requirements.isError && <p role="alert" className="text-sm text-red-700">{requirements.error.message}</p>}
      {requirements.data?.length === 0 && <p className="text-sm">This role has no defined skill requirements.</p>}
      {!!requirements.data?.length && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200">
              <tr>{["Skill", "Required", "Your level", "Gap", "Matching courses"].map((heading) => (
                <th className="p-2" scope="col" key={heading}>{heading}</th>
              ))}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {requirements.data.map((item) => (
                <tr key={item.skill.id}>
                  <th scope="row" className="p-2 font-medium">{item.skill.name}</th>
                  <td className="p-2">{item.required_level}/5</td>
                  <td className="p-2">{item.assessed_level == null ? "Not assessed" : `${item.assessed_level}/5`}</td>
                  <td className="p-2">{item.gap == null ? "—" : item.gap === 0 ? "Meets requirement" : item.gap}</td>
                  <td className="p-2">
                    {item.gap === 0 ? "—" : item.course_ids.length === 0 ? "No matching course"
                      : courses.isPending ? "Loading courses…" : courses.isError ? "Unavailable"
                        : item.course_ids.map((id) => names.get(id)).filter(Boolean).join(", ") || "No matching course"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!!requirements.data?.some((item) => item.course_ids.length) && (
        <Link to="/talent/learning" className="inline-block text-sm font-medium text-blue-800 underline">Open Learning &amp; Development</Link>
      )}
    </section>
  );
}

function ManageCareerPaths({ userId }: { userId: number }) {
  const [sourceId, setSourceId] = useState("");
  const [targetId, setTargetId] = useState("");
  const [description, setDescription] = useState("");
  const queryClient = useQueryClient();
  const positions = useQuery({
    queryKey: ["talent", "career-paths", "positions", userId],
    queryFn: () => coreHrApi.listPositions(),
  });
  const paths = useQuery({
    queryKey: ["talent", "career-paths", "managed", userId],
    queryFn: careerPathsApi.list,
  });
  const create = useMutation({
    mutationFn: careerPathsApi.create,
    onSuccess: async () => {
      setSourceId("");
      setTargetId("");
      setDescription("");
      await queryClient.invalidateQueries({ queryKey: ["talent", "career-paths"] });
    },
  });
  const activePositions = positions.data?.filter((position) => position.is_active) ?? [];
  const distinct = !!sourceId && !!targetId && sourceId !== targetId;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (distinct) create.mutate({
      source_position_id: Number(sourceId), target_position_id: Number(targetId), description: description.trim() || null,
    });
  }

  return (
    <section className="hrm-card space-y-4 p-5" aria-labelledby="career-admin-heading">
      <h2 id="career-admin-heading" className="text-lg font-semibold">Manage career paths</h2>
      <form className="grid gap-3 md:grid-cols-2" onSubmit={submit}>
        {([
          ["Source position", sourceId, targetId, setSourceId],
          ["Target position", targetId, sourceId, setTargetId],
        ] as const).map(([label, value, other, setValue]) => (
          <label key={label} className="text-sm font-medium">{label}
            <select className="hrm-input mt-1 block w-full" required value={value}
              onChange={(event) => setValue(event.target.value)} disabled={positions.isPending}>
              <option value="">Choose a position</option>
              {activePositions.map((position) => (
                <option key={position.id} value={position.id} disabled={String(position.id) === other}>
                  {position.title} · {position.department_name}
                </option>
              ))}
            </select>
          </label>
        ))}
        <label className="text-sm font-medium md:col-span-2">Development notes
          <textarea className="hrm-input mt-1 block w-full" value={description} maxLength={1000}
            onChange={(event) => setDescription(event.target.value)} />
        </label>
        <div className="md:col-span-2">
          <button type="submit" className="hrm-btn-main" disabled={!distinct || create.isPending}>Create career path</button>
        </div>
      </form>
      {positions.isError && <p role="alert" className="text-sm text-red-700">Could not load positions.</p>}
      {create.isError && <p role="alert" className="text-sm text-red-700">{create.error.message}</p>}
      {create.isSuccess && <p role="status" className="text-sm text-green-800">Career path created.</p>}
      {paths.isPending && <p role="status" className="text-sm">Loading configured paths…</p>}
      {paths.isError && <p role="alert" className="text-sm text-red-700">{paths.error.message}</p>}
      {paths.data?.length === 0 && <p className="text-sm">No career paths have been defined.</p>}
      {!!paths.data?.length && (
        <ul className="divide-y divide-slate-100">
          {paths.data.map((path) => (
            <li key={path.id} className="py-2 text-sm">
              <strong>{path.source.title}</strong> ({path.source.department}) → <strong>{path.target.title}</strong> ({path.target.department})
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
