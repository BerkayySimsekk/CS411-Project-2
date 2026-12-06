import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { downloadLearningCertificate, talentApi } from "../api";

export function CompletionReview({ userId, employeeId, enrollmentId }: {
  userId: number;
  employeeId: number;
  enrollmentId: number;
}) {
  const [open, setOpen] = useState(false);
  const [levels, setLevels] = useState<Record<number, string>>({});
  const queryClient = useQueryClient();
  const key = ["talent", "completion-review", userId, employeeId, enrollmentId];
  const review = useQuery({
    queryKey: key,
    queryFn: () => talentApi.getCompletionReview(employeeId, enrollmentId),
    enabled: open,
  });
  const approve = useMutation({
    mutationFn: () => talentApi.approveCompletion(employeeId, enrollmentId,
      (review.data?.skills ?? []).map((skill) => ({ skill_id: skill.id, level: Number(levels[skill.id]) }))),
    onSuccess: (updated) => {
      queryClient.setQueryData(key, updated);
      return queryClient.invalidateQueries({ queryKey: ["talent", "learning", "skill-gaps", userId, employeeId] });
    },
  });
  const download = useMutation({
    mutationFn: (reference: string) => downloadLearningCertificate(employeeId, enrollmentId, reference),
  });

  const certificate = review.data?.certificate;

  return (
    <details className="mt-2 w-full" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer font-medium text-blue-700">Completion review &amp; certificate</summary>
      {open && (
        <div className="mt-2 space-y-2">
          {review.isPending && <p role="status">Loading completion review…</p>}
          {review.isError && <p role="alert" className="text-red-700">{review.error.message}</p>}
          {review.data && (
            <>
              <p>{review.data.approved_on ? `Approved on ${review.data.approved_on}` : "Awaiting manager or HR approval."}</p>
              {review.data.levels.length > 0 && (
                <ul className="list-disc pl-5">
                  {review.data.levels.map((skill) => (
                    <li key={skill.skill_id}>{skill.name} · Verified level {skill.level}/5</li>
                  ))}
                </ul>
              )}
              {review.data.can_approve && (
                <form className="space-y-2" onSubmit={(event) => { event.preventDefault(); approve.mutate(); }}>
                  {review.data.skills.map((skill) => (
                    <label key={skill.id} className="flex flex-wrap items-center gap-2">
                      <span>{skill.name}</span>
                      <select required value={levels[skill.id] ?? ""} className="rounded border border-slate-300 p-1"
                        onChange={(event) => {
                          const level = event.target.value;
                          setLevels((previous) => ({ ...previous, [skill.id]: level }));
                        }}>
                        <option value="">Select verified level</option>
                        {[1, 2, 3, 4, 5].map((level) => <option key={level} value={level}>{level}/5</option>)}
                      </select>
                    </label>
                  ))}
                  <button type="submit" disabled={approve.isPending}
                    className="rounded bg-blue-700 px-3 py-2 text-white disabled:opacity-50">Approve completion</button>
                  {approve.isError && <p role="alert" className="text-red-700">{approve.error.message}</p>}
                </form>
              )}
              {certificate ? (
                <div className="space-y-1">
                  <p>Issued by {certificate.issuer}</p>
                  <button type="button" disabled={download.isPending}
                    className="rounded border border-slate-300 px-3 py-2 font-medium text-blue-700"
                    onClick={() => download.mutate(certificate.reference)}>Download certificate (PDF)</button>
                  {download.isError && <p role="alert" className="text-red-700">{download.error.message}</p>}
                </div>
              ) : review.data.approved_on && <p>This course does not issue a certificate.</p>}
            </>
          )}
        </div>
      )}
    </details>
  );
}
