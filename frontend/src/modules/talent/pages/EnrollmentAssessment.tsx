import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { assessmentApi, type PublishedAssessment } from "../assessmentApi";

export function EnrollmentAssessment({ enrollmentId, employeeId, userId, canTake }: {
  enrollmentId: number;
  employeeId: number;
  userId: number;
  canTake: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const queryClient = useQueryClient();
  const resultsKey = ["talent", "assessment-results", userId, employeeId, enrollmentId];
  const results = useQuery({
    queryKey: resultsKey,
    queryFn: () => assessmentApi.listResults(employeeId, enrollmentId),
    enabled: open,
  });
  const assessment = useQuery({
    queryKey: ["talent", "published-assessment", userId, enrollmentId],
    queryFn: () => assessmentApi.getAssessment(enrollmentId),
    enabled: open && canTake,
  });

  return (
    <details className="mt-2 w-full" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer font-medium text-blue-700">{canTake ? "Assessment" : "Assessment results"}</summary>
      {open && (
        <div className="mt-2 space-y-2">
          {results.isPending && <p role="status">Loading assessment results…</p>}
          {results.isError && <p role="alert" className="text-red-700">{results.error.message}</p>}
          {results.data?.length === 0 && <p>No attempts yet.</p>}
          {!!results.data?.length && (
            <ul className="space-y-1">
              {results.data.map((result) => (
                <li key={result.id}>
                  <strong>{result.passed ? "Passed" : "Failed"}</strong>
                  {" · "}{result.correct_count}/{result.question_count} correct · Version {result.version}
                </li>
              ))}
            </ul>
          )}
          {canTake && assessment.isPending && <p role="status">Loading assessment…</p>}
          {canTake && assessment.isError && <p role="alert" className="text-red-700">{assessment.error.message}</p>}
          {canTake && assessment.data === null && <p>No published assessment is available.</p>}
          {canTake && assessment.data && !showForm && (
            <div className="space-y-2">
              <p>Unlimited attempts until you pass.</p>
              <button type="button" className="rounded bg-blue-700 px-3 py-2 text-white"
              onClick={() => setShowForm(true)}>{results.data?.length ? "Retake assessment" : "Take assessment"}</button>
            </div>
          )}
          {canTake && assessment.data && showForm && (
            <AssessmentForm assessment={assessment.data} enrollmentId={enrollmentId}
              onSubmitted={async () => {
                setShowForm(false);
                await Promise.all([
                  queryClient.invalidateQueries({ queryKey: resultsKey }),
                  queryClient.invalidateQueries({ queryKey: ["talent", "learning", "enrollments", userId, employeeId] }),
                  assessment.refetch(),
                ]);
              }} />
          )}
        </div>
      )}
    </details>
  );
}

function AssessmentForm({ assessment, enrollmentId, onSubmitted }: {
  assessment: PublishedAssessment;
  enrollmentId: number;
  onSubmitted: () => Promise<void>;
}) {
  const [submissionId] = useState(() => crypto.randomUUID());
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const submit = useMutation({
    mutationFn: () => assessmentApi.submit(enrollmentId, assessment.id, submissionId,
      assessment.questions.map((_, index) => answers[index])),
    onSuccess: onSubmitted,
  });

  return (
    <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); submit.mutate(); }}>
      <p>Passing score: {assessment.passing_score}%</p>
      <fieldset disabled={submit.isPending} className="space-y-3">
        {assessment.questions.map((question, index) => (
          <fieldset key={index} className="rounded border border-slate-200 p-3">
            <legend className="font-medium">{question.prompt}</legend>
            {question.options.map((option, optionIndex) => (
              <label key={optionIndex} className="flex items-center gap-2 py-1">
                <input type="radio" name={`assessment-${enrollmentId}-${index}`} required
                  checked={answers[index] === optionIndex}
                  onChange={() => setAnswers((previous) => ({ ...previous, [index]: optionIndex }))} />
                {option}
              </label>
            ))}
          </fieldset>
        ))}
        <button type="submit" className="rounded bg-blue-700 px-3 py-2 text-white disabled:opacity-50"
          disabled={Object.keys(answers).length !== assessment.questions.length}>Submit assessment</button>
      </fieldset>
      {submit.isError && <p className="text-red-700" role="alert">{submit.error.message}</p>}
    </form>
  );
}
