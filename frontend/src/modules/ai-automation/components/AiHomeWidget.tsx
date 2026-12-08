import { useState, type FormEvent } from "react";
import { useQuery } from "@tanstack/react-query";
import { Bot, ClipboardCheck, Send } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { HomeStrip, HomeStripLoading, type StripMetric } from "../../../core/components/HomeStrip";

interface NotificationItem {
  id: number;
  read_at: string | null;
}

interface OnboardingReviewItem {
  id: number;
  status: "PENDING" | "APPROVED";
}

export interface CopilotPrefillState {
  copilotQuestion?: string;
}

const SUGGESTIONS = ["How much annual leave do I have?", "Show my latest payslip"];

export function AiHomeWidget() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [question, setQuestion] = useState("");
  const role = user?.role;

  const { data, isLoading } = useQuery({
    queryKey: ["ai-automation", "home-strip", user?.id],
    enabled: Boolean(user),
    queryFn: async () => {
      const [notifications, leaveApprovals, onboardingReviews] = await Promise.all([
        apiFetch<NotificationItem[]>("/ai/notifications"),
        role === "MANAGER" ? apiFetch<unknown[]>("/ai/workflows") : Promise.resolve(null),
        role === "HR_ADMIN"
          ? apiFetch<OnboardingReviewItem[]>("/ai/workflows/onboarding")
          : Promise.resolve(null),
      ]);
      return { notifications, leaveApprovals, onboardingReviews };
    },
  });

  if (!user || !role) return null;
  if (isLoading || !data) return <HomeStripLoading label="Copilot summary" />;

  function askCopilot(text: string) {
    const trimmed = text.trim();
    if (!trimmed) return;
    const state: CopilotPrefillState = { copilotQuestion: trimmed };
    navigate("/ai/copilot", { state });
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    askCopilot(question);
  }

  const unread = data.notifications.filter((n) => !n.read_at).length;
  const approvals =
    role === "MANAGER"
      ? data.leaveApprovals?.length ?? 0
      : role === "HR_ADMIN"
        ? data.onboardingReviews?.filter((r) => r.status === "PENDING").length ?? 0
        : 0;

  const metrics: StripMetric[] = [
    { label: "Unread", value: unread, tone: unread ? "orange" : "neutral" },
  ];
  if (role === "MANAGER") {
    metrics.push({ label: "Leave Approvals", value: approvals, tone: approvals ? "orange" : "neutral" });
  } else if (role === "HR_ADMIN") {
    metrics.push({ label: "Onboarding Reviews", value: approvals, tone: approvals ? "orange" : "neutral" });
  }

  const nothingWaiting = unread === 0 && approvals === 0;
  const canApprove = role !== "EMPLOYEE";

  return (
    <HomeStrip
      icon={Bot}
      title="HR Copilot"
      pill={
        nothingWaiting
          ? { label: "ALL CAUGHT UP", tone: "green" }
          : { label: `${unread + approvals} WAITING`, tone: "orange" }
      }
      subtitle="Ask about policies, leave or pay"
      metrics={metrics}
      empty={
        nothingWaiting
          ? { message: "Nothing waiting for you." }
          : undefined
      }
      primary={
        canApprove && approvals > 0
          ? { label: `Review ${approvals} ${approvals === 1 ? "Approval" : "Approvals"}`, to: "/ai/workflows", icon: ClipboardCheck }
          : { label: "Open Copilot", to: "/ai/copilot", icon: Bot }
      }
      secondary={{ label: "Notifications", to: "/ai/notifications" }}
    >
      <form onSubmit={onSubmit} className="space-y-1.5">
        <div className="flex items-center gap-2 rounded-full bg-[#F6F5FB] py-1 pl-4 pr-1 ring-1 ring-transparent focus-within:ring-[#FF7B1D]/40">
          <input
            type="text"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="Ask Copilot..."
            aria-label="Ask HR Copilot"
            className="min-w-0 flex-1 bg-transparent text-xs font-semibold text-[#38455D] placeholder:text-[#9AA5B8] focus:outline-none"
          />
          <button
            type="submit"
            disabled={!question.trim()}
            aria-label="Ask"
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#FF7B1D] text-white transition hover:bg-[#e8660c] disabled:opacity-40"
          >
            <Send className="h-3.5 w-3.5" />
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => askCopilot(suggestion)}
              className="whitespace-nowrap rounded-full bg-[#FFF3E8] px-2.5 py-0.5 text-[10px] font-bold text-[#FF7B1D] transition hover:bg-[#FF7B1D] hover:text-white"
            >
              {suggestion}
            </button>
          ))}
        </div>
      </form>
    </HomeStrip>
  );
}
