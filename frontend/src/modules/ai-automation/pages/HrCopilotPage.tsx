import { useRef, useState, type FormEvent } from "react";
import { useLocation } from "react-router-dom";
import { FileText, LoaderCircle, Send } from "lucide-react";
import type { CopilotPrefillState } from "../components/AiHomeWidget";
import { apiFetch, ApiError } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";

interface CopilotSource {
  id: number;
  slug: string;
  title: string;
  category: string;
}

interface CopilotReply {
  answer: string;
  sources: CopilotSource[];
}

interface Exchange extends CopilotReply {
  question: string;
}

export function HrCopilotPage() {
  const { user } = useAuth();
  return user ? <CopilotConversation key={user.id} /> : null;
}

function CopilotConversation() {
  // A question typed on Workspace Home arrives as router state and pre-fills the input.
  const prefill = (useLocation().state as CopilotPrefillState | null)?.copilotQuestion ?? "";
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [draft, setDraft] = useState(prefill);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const submitting = useRef(false);

  async function sendQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || submitting.current) return;

    submitting.current = true;
    setPending(true);
    setError("");
    try {
      const reply = await apiFetch<CopilotReply>("/ai/copilot/chat", {
        method: "POST",
        body: JSON.stringify({ question }),
      });
      setExchanges((previous) => [...previous, { question, ...reply }]);
      setDraft("");
    } catch (cause) {
      setError(
        cause instanceof ApiError && cause.status === 503
          ? "HR Copilot is temporarily unavailable. You can retry your question."
          : "Your question could not be sent. Please try again."
      );
    } finally {
      submitting.current = false;
      setPending(false);
    }
  }

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <header>
        <h1 className="text-2xl font-bold text-slate-800">HR Copilot</h1>
        <p className="mt-1 text-sm text-slate-600">
          Ask about company policies, your annual leave balance, or your latest payslip.
        </p>
      </header>

      <div role="log" aria-label="Conversation" className="space-y-4">
        {exchanges.map(({ question, answer, sources }, index) => (
          <article key={index} className="space-y-3">
            <p className="ml-auto w-fit max-w-full whitespace-pre-wrap break-words rounded-2xl bg-orange-50 px-4 py-3 text-sm text-slate-800">
              <span className="sr-only">Your question: </span>
              {question}
            </p>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
              <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-800">
                <span className="sr-only">Copilot answer: </span>
                {answer}
              </p>
              <div className="mt-4 border-t border-slate-100 pt-3">
                <h2 className="text-sm font-semibold text-slate-800">Sources</h2>
                {sources.length ? (
                  <ul className="mt-2 space-y-2">
                    {sources.map((source) => (
                      <li key={source.id} className="flex items-start gap-2 text-sm text-slate-700">
                        <FileText aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-orange-600" />
                        <div className="min-w-0 break-words">
                          <div>{source.title}</div>
                          <div className="text-xs text-slate-600">{source.category}</div>
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1 text-sm text-slate-600">No matching policy sources.</p>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>

      <form onSubmit={sendQuestion} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
        <label htmlFor="copilot-question" className="block text-sm font-semibold text-slate-800">
          Your question
        </label>
        <textarea
          id="copilot-question"
          rows={3}
          autoFocus={Boolean(prefill)}
          value={draft}
          readOnly={pending}
          placeholder="How many paid vacation days do full-time employees accrue?"
          onChange={(event) => {
            setDraft(event.target.value);
            setError("");
          }}
          className="block w-full resize-y rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-200"
        />
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            disabled={pending || !draft.trim()}
            className="inline-flex items-center gap-2 rounded-xl bg-orange-600 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-orange-600 disabled:cursor-not-allowed disabled:opacity-55"
          >
            {pending ? (
              <LoaderCircle aria-hidden="true" className="h-4 w-4 animate-spin" />
            ) : (
              <Send aria-hidden="true" className="h-4 w-4" />
            )}
            {error ? "Retry question" : "Send question"}
          </button>
          {pending && <p role="status" className="text-sm text-slate-600">Waiting for Copilot…</p>}
        </div>
      </form>
    </section>
  );
}
