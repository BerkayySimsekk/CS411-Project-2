import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import type { AuthUser } from "../../../core/types";

interface Survey {
  id: number;
  title: string;
  question: string;
  has_responded: boolean;
}

interface Ratings {
  distribution: { rating: number; count: number }[];
  response_count: number;
}

interface Analysis {
  comment_count: number;
  sentiment: "POSITIVE" | "NEUTRAL" | "NEGATIVE" | "MIXED" | null;
  themes: string[];
  summary: string;
}

interface KudosInbox {
  peers: { id: number; name: string }[];
  received: { id: number; sender_name: string; message: string; created_at: string }[];
}

const endpoint = "/ai/engagement";
const sectionClass = "space-y-4 rounded-2xl border border-slate-200 bg-white p-5";
const inputClass = "mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm";
const buttonClass = "rounded-xl bg-orange-600 px-3 py-2 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50";

export function EmployeeEngagementPage() {
  const { user } = useAuth();
  return user ? <Engagement key={user.id} user={user} /> : null;
}

function Engagement({ user }: { user: AuthUser }) {
  const [selectedId, setSelectedId] = useState<number>();
  const queryKey = ["ai-automation", "engagement", user.id, "surveys"];
  const isHr = user.role === "HR_ADMIN";
  const surveys = useQuery({
    queryKey,
    queryFn: ({ signal }) => apiFetch<Survey[]>(`${endpoint}/surveys`, { signal }),
  });
  const selected = surveys.data?.find((survey) => survey.id === selectedId) ?? surveys.data?.[0];

  return (
    <section className="mx-auto max-w-4xl space-y-5">
      <h1 className="text-2xl font-bold text-slate-800">Employee Engagement</h1>
      {isHr && <PublishSurvey onPublished={(id) => setSelectedId(id)} queryKey={queryKey} />}
      <section className={sectionClass}>
        <h2 className="font-semibold text-slate-800">Pulse surveys</h2>
        {surveys.isPending && <p role="status">Loading surveys…</p>}
        {surveys.isError && <p role="alert" className="text-sm text-red-700">{surveys.error.message}</p>}
        {surveys.data?.length === 0 && <p className="text-sm text-slate-600">No published surveys.</p>}
        {selected && (
          <>
            <label className="block text-sm font-semibold text-slate-700">
              Survey
              <select className={inputClass} value={selected.id} onChange={(event) => setSelectedId(Number(event.target.value))}>
                {surveys.data?.map((survey) => <option key={survey.id} value={survey.id}>{survey.title}</option>)}
              </select>
            </label>
            <p className="text-sm text-slate-800">{selected.question}</p>
            {user.employee_id !== null && (
              <SurveyResponse key={`response-${selected.id}`} survey={selected} queryKey={queryKey} userId={user.id} />
            )}
            {isHr && <SurveyReport key={`report-${selected.id}`} surveyId={selected.id} userId={user.id} />}
          </>
        )}
      </section>
      {user.employee_id !== null && <Kudos userId={user.id} />}
    </section>
  );
}

function PublishSurvey({ onPublished, queryKey }: { onPublished: (id: number) => void; queryKey: readonly unknown[] }) {
  const [title, setTitle] = useState("");
  const [question, setQuestion] = useState("");
  const queryClient = useQueryClient();
  const publish = useMutation({
    mutationFn: () => apiFetch<Survey>(`${endpoint}/surveys`, {
      method: "POST",
      body: JSON.stringify({ title, question }),
    }),
    onSuccess: (survey) => {
      setTitle("");
      setQuestion("");
      queryClient.setQueryData<Survey[]>(queryKey, (previous) => [survey, ...(previous ?? [])]);
      onPublished(survey.id);
      return queryClient.invalidateQueries({ queryKey });
    },
  });
  return (
    <form className={sectionClass} onSubmit={(event) => { event.preventDefault(); publish.mutate(); }}>
      <h2 className="font-semibold text-slate-800">Publish a survey</h2>
      <label className="block text-sm">Title
        <input className={inputClass} value={title} onChange={(event) => setTitle(event.target.value)} maxLength={140} required />
      </label>
      <label className="block text-sm">Question
        <input className={inputClass} value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={400} required />
      </label>
      <button type="submit" className={buttonClass} disabled={publish.isPending || !title.trim() || !question.trim()}>
        {publish.isPending ? "Publishing…" : "Publish survey"}
      </button>
      {publish.isError && <p role="alert" className="text-sm text-red-700">{publish.error.message}</p>}
      {publish.isSuccess && <p role="status" className="text-sm text-slate-700">Survey published.</p>}
    </form>
  );
}

function SurveyResponse({ survey, queryKey, userId }: { survey: Survey; queryKey: readonly unknown[]; userId: number }) {
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const queryClient = useQueryClient();
  const response = useMutation({
    mutationFn: () => apiFetch<unknown>(`${endpoint}/surveys/${survey.id}/responses`, {
      method: "POST",
      body: JSON.stringify({ rating, comment }),
    }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ai-automation", "engagement", userId, survey.id, "ratings"] }),
    onSettled: () => queryClient.invalidateQueries({ queryKey }),
  });
  if (survey.has_responded) return <p className="text-sm text-slate-700">You have responded to this survey.</p>;
  return (
    <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); response.mutate(); }}>
      <label className="block text-sm">Rating
        <select className={inputClass} value={rating} onChange={(event) => setRating(Number(event.target.value))} required>
          <option value={0}>Choose a rating</option>
          {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} / 5</option>)}
        </select>
      </label>
      <label className="block text-sm">Comment
        <textarea className={inputClass} value={comment} onChange={(event) => setComment(event.target.value)} rows={3} maxLength={1000} required />
      </label>
      <button type="submit" className={buttonClass} disabled={response.isPending || !rating || !comment.trim()}>
        {response.isPending ? "Submitting…" : "Submit response"}
      </button>
      {response.isError && <p role="alert" className="text-sm text-red-700">{response.error.message}</p>}
    </form>
  );
}

function SurveyReport({ surveyId, userId }: { surveyId: number; userId: number }) {
  const surveyEndpoint = `${endpoint}/surveys/${surveyId}`;
  const ratings = useQuery({
    queryKey: ["ai-automation", "engagement", userId, surveyId, "ratings"],
    queryFn: ({ signal }) => apiFetch<Ratings>(`${surveyEndpoint}/ratings`, { signal }),
  });
  const analysis = useMutation({
    mutationFn: () => apiFetch<Analysis | null>(`${surveyEndpoint}/analysis`, { method: "POST" }),
  });
  const totals = ratings.data;
  return (
    <section className="space-y-3 border-t border-slate-200 pt-4">
      <h3 className="font-semibold text-slate-800">Rating distribution</h3>
      {ratings.isPending && <p role="status">Loading ratings…</p>}
      {ratings.isError && <p role="alert" className="text-sm text-red-700">{ratings.error.message}</p>}
      {totals && (
        <>
          <p className="text-sm text-slate-600">{totals.response_count} responses</p>
          <ul className="space-y-2">
            {totals.distribution.map(({ rating, count }) => (
              <li key={rating} className="grid grid-cols-[3rem_1fr_2rem] items-center gap-3 text-sm text-slate-700">
                <span>{rating} / 5</span>
                <span aria-hidden="true" className="h-2 overflow-hidden rounded-full bg-slate-100">
                  <span className="block h-full rounded-full bg-orange-500" style={{ width: `${totals.response_count ? count * 100 / totals.response_count : 0}%` }} />
                </span>
                <span aria-label={`${count} responses`}>{count}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3 className="font-semibold text-slate-800">Comment sentiment and themes</h3>
      <button type="button" className={buttonClass} onClick={() => analysis.mutate()}
        disabled={analysis.isPending || !totals?.response_count}>
        {analysis.isPending ? "Analyzing…" : "Analyze comments"}
      </button>
      {analysis.isError && <p role="alert" className="text-sm text-red-700">{analysis.error.message}</p>}
      {(totals?.response_count === 0 || (analysis.isSuccess && !analysis.data)) && (
        <p role="status" className="text-sm text-slate-600">No comments to analyze.</p>
      )}
      {analysis.data && (
        <div role="status" className="space-y-2 text-sm text-slate-700">
          <p>{analysis.data.comment_count} {analysis.data.comment_count === 1 ? "comment" : "comments"} received</p>
          <p className="font-semibold">
            {analysis.data.sentiment ? `${analysis.data.sentiment.toLowerCase()} sentiment` : "Sentiment undetermined"}
          </p>
          <p>{analysis.data.summary}</p>
          {analysis.data.themes.length > 0 && (
            <ul className="list-inside list-disc">{analysis.data.themes.map((theme, index) => <li key={index}>{theme}</li>)}</ul>
          )}
        </div>
      )}
    </section>
  );
}

function Kudos({ userId }: { userId: number }) {
  const [recipient, setRecipient] = useState(0);
  const [message, setMessage] = useState("");
  const inbox = useQuery({
    queryKey: ["ai-automation", "engagement", userId, "kudos"],
    queryFn: ({ signal }) => apiFetch<KudosInbox>(`${endpoint}/kudos`, { signal }),
  });
  const send = useMutation({
    mutationFn: () => apiFetch<unknown>(`${endpoint}/kudos`, {
      method: "POST",
      body: JSON.stringify({ recipient_employee_id: recipient, message }),
    }),
    onSuccess: () => { setRecipient(0); setMessage(""); },
  });
  return (
    <section className={sectionClass}>
      <h2 className="font-semibold text-slate-800">Kudos</h2>
      {inbox.isPending && <p role="status">Loading kudos…</p>}
      {inbox.isError && <p role="alert" className="text-sm text-red-700">{inbox.error.message}</p>}
      {inbox.data?.peers.length === 0 && <p className="text-sm text-slate-600">No teammates available.</p>}
      {!!inbox.data?.peers.length && (
        <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); send.mutate(); }}>
          <label className="block text-sm">Teammate
            <select className={inputClass} value={recipient} onChange={(event) => setRecipient(Number(event.target.value))}>
              <option value={0}>Select a teammate</option>
              {inbox.data.peers.map((peer) => <option key={peer.id} value={peer.id}>{peer.name}</option>)}
            </select>
          </label>
          <label className="block text-sm">Message
            <textarea className={inputClass} value={message} onChange={(event) => setMessage(event.target.value)} rows={3} maxLength={500} required />
          </label>
          <button type="submit" className={buttonClass} disabled={send.isPending || !recipient || !message.trim()}>
            {send.isPending ? "Sending…" : "Send kudos"}
          </button>
          {send.isError && <p role="alert" className="text-sm text-red-700">{send.error.message}</p>}
          {send.isSuccess && <p role="status" className="text-sm text-slate-700">Kudos sent.</p>}
        </form>
      )}
      <h3 className="font-semibold text-slate-800">Received kudos</h3>
      {inbox.data?.received.length === 0 && <p className="text-sm text-slate-600">No kudos received yet.</p>}
      <ul className="space-y-3">
        {inbox.data?.received.map((item) => (
          <li key={item.id} className="rounded-xl bg-slate-50 p-3 text-sm text-slate-700">
            <p className="font-semibold">{item.sender_name}</p>
            <p className="whitespace-pre-wrap break-words">{item.message}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
