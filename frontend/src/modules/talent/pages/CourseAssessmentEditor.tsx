import { useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { assessmentApi, type AssessmentDraftInput, type DraftQuestion } from "../assessmentApi";

const emptyQuestion = (): DraftQuestion => ({ prompt: "", options: ["", ""], correct_option: 0 });
const field = "w-full rounded border border-slate-300 p-2 text-sm";
const button = "rounded border border-slate-300 px-3 py-2 text-sm disabled:opacity-50";

export function CourseAssessmentEditor({ courseId, canPublish }: { courseId: number; canPublish: boolean }) {
  const [open, setOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const panel = useRef<HTMLDetailsElement>(null);
  const editor = useQuery({
    queryKey: ["talent", "assessment-editor", courseId],
    queryFn: () => assessmentApi.getEditor(courseId),
    enabled: open,
  });

  return (
    <div>
      <details ref={panel} className="mt-3 border-t border-slate-200 pt-3" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-medium text-blue-700">Assessment editor</summary>
      {open && editor.isPending && <p className="mt-2 text-sm" role="status">Loading assessment…</p>}
      {open && editor.isError && <p className="mt-2 text-sm text-red-700" role="alert">{editor.error.message}</p>}
      {open && editor.data && (
        <AssessmentDraftForm key={courseId} courseId={courseId} initial={editor.data} canPublish={canPublish}
          onSaved={(message) => {
            setNotice(message);
            if (panel.current) panel.current.open = false;
          }} />
      )}
      </details>
      {notice && <p role="status" className="mt-2 text-sm text-green-700">{notice}</p>}
    </div>
  );
}

function AssessmentDraftForm({ courseId, initial, canPublish, onSaved }: {
  courseId: number;
  initial: Awaited<ReturnType<typeof assessmentApi.getEditor>>;
  canPublish: boolean;
  onSaved: (message: string) => void;
}) {
  const queryClient = useQueryClient();
  const [editor, setEditor] = useState(initial);
  const [questions, setQuestions] = useState<DraftQuestion[]>(initial.draft?.questions ?? [emptyQuestion()]);
  const [passingScore, setPassingScore] = useState(String(initial.draft?.passing_score ?? 80));
  const [expandedQuestion, setExpandedQuestion] = useState<number | null>(initial.draft ? null : 0);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState("");
  const save = useMutation({
    mutationFn: (input: AssessmentDraftInput) => assessmentApi.saveDraft(courseId, input),
    onSuccess: (next) => {
      queryClient.setQueryData(["talent", "assessment-editor", courseId], next);
      setEditor(next);
      setDirty(false);
      onSaved("Draft saved.");
    },
  });
  const publish = useMutation({
    mutationFn: ({ version, revision }: { version: number; revision: number }) =>
      assessmentApi.publish(courseId, version, revision),
    onSuccess: (next) => {
      queryClient.setQueryData(["talent", "assessment-editor", courseId], next);
      setEditor(next);
      onSaved(`Version ${next.published_version} published.`);
    },
  });
  const busy = save.isPending || publish.isPending;

  function replaceQuestion(index: number, change: Partial<DraftQuestion>) {
    setQuestions((items) => items.map((item, i) => i === index ? { ...item, ...change } : item));
    setDirty(true);
    setMessage("");
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalized = questions.map((question) => ({
      ...question,
      prompt: question.prompt.trim(),
      options: question.options.map((option) => option.trim()),
    }));
    const invalidQuestion = normalized.findIndex((question) => !question.prompt || question.options.some((option) => !option)
      || new Set(question.options.map((option) => option.toLowerCase())).size !== question.options.length);
    if (invalidQuestion >= 0) {
      setExpandedQuestion(invalidQuestion);
      setMessage(`Question ${invalidQuestion + 1}: enter a question and distinct answers for each option.`);
      return;
    }
    publish.reset();
    save.mutate({ passing_score: Number(passingScore), questions: normalized,
      version: editor.draft?.version ?? null, revision: editor.draft?.revision ?? null });
  }

  return (
    <form className="mt-3 space-y-3" onSubmit={submit}>
      <p className="text-sm text-slate-600">
        {editor.published_version ? `Published version: ${editor.published_version}.` : "No published assessment."}
        {editor.draft && ` Draft version: ${editor.draft.version}.`}
      </p>
      <fieldset disabled={busy} className="space-y-3">
        <label className="block text-sm">
          Passing score (%)
          <input className={field} type="number" min={1} max={100} required value={passingScore}
            onChange={(event) => { setPassingScore(event.target.value); setDirty(true); }} />
        </label>
        {questions.map((question, index) => (
          <section className="rounded border border-slate-200 p-2" key={index}>
            <button type="button" className="w-full text-left text-sm font-medium" aria-expanded={expandedQuestion === index}
              aria-controls={`course-${courseId}-question-${index}`}
              onClick={() => setExpandedQuestion(expandedQuestion === index ? null : index)}>
              <span aria-hidden="true">{expandedQuestion === index ? "▾" : "▸"}</span>
              {" "}Question {index + 1}{question.prompt.trim() && ` · ${question.prompt.trim()}`}
            </button>
            <div id={`course-${courseId}-question-${index}`} hidden={expandedQuestion !== index} className="mt-2 space-y-2">
            <input className={field} aria-label={`Question ${index + 1} text`} placeholder="Question text"
              maxLength={1000} value={question.prompt}
              onChange={(event) => replaceQuestion(index, { prompt: event.target.value })} />
            {question.options.map((option, optionIndex) => (
              <div className="flex items-center gap-2" key={optionIndex}>
                <input type="radio" name={`correct-${courseId}-${index}`} checked={question.correct_option === optionIndex}
                  aria-label={`Mark option ${optionIndex + 1} correct`}
                  onChange={() => replaceQuestion(index, { correct_option: optionIndex })} />
                <input className={field} placeholder={`Option ${optionIndex + 1}`} aria-label={`Option ${optionIndex + 1}`}
                  maxLength={300} value={option}
                  onChange={(event) => replaceQuestion(index, {
                    options: question.options.map((value, i) => i === optionIndex ? event.target.value : value),
                  })} />
              </div>
            ))}
            <p className="text-xs text-slate-600">Select the radio button beside the correct answer.</p>
            <div className="flex flex-wrap gap-2">
              <button type="button" className={button} disabled={question.options.length >= 6}
                onClick={() => replaceQuestion(index, { options: [...question.options, ""] })}>Add option</button>
              <button type="button" className={button} disabled={question.options.length <= 2}
                onClick={() => replaceQuestion(index, {
                  options: question.options.slice(0, -1),
                  correct_option: Math.min(question.correct_option, question.options.length - 2),
                })}>Remove last option</button>
              <button type="button" className={button} disabled={questions.length <= 1}
                onClick={() => { setQuestions((items) => items.filter((_, i) => i !== index)); setExpandedQuestion(null); setDirty(true); }}>
                Remove question
              </button>
            </div>
            </div>
          </section>
        ))}
        <div className="flex flex-wrap gap-2">
          <button type="button" className={button} disabled={questions.length >= 30}
            onClick={() => { setExpandedQuestion(questions.length); setQuestions((items) => [...items, emptyQuestion()]); setDirty(true); }}>Add question</button>
          <button type="submit" className={button}>Save draft</button>
          {canPublish && editor.draft && (
            <button className={button} type="button" disabled={dirty}
              onClick={() => {
                if (editor.draft) publish.mutate({ version: editor.draft.version, revision: editor.draft.revision });
              }}>Publish assessment</button>
          )}
        </div>
      </fieldset>
      {message && <p className="text-sm" role="status">{message}</p>}
      {(save.error || publish.error) && <p className="text-sm text-red-700" role="alert">{(save.error ?? publish.error)?.message}</p>}
    </form>
  );
}
