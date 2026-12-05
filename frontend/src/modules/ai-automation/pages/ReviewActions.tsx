export type ReviewDecision = "ACCEPTED" | "REJECTED";

export function ReviewActions({
  disabled, onDecide,
}: { disabled: boolean; onDecide: (decision: ReviewDecision) => void }) {
  const buttonClass = "rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50";
  return (
    <div className="flex flex-wrap gap-2">
      <button type="button" className={buttonClass} disabled={disabled} onClick={() => onDecide("ACCEPTED")}>Accept</button>
      <button type="button" className={buttonClass} disabled={disabled} onClick={() => onDecide("REJECTED")}>Reject</button>
    </div>
  );
}
