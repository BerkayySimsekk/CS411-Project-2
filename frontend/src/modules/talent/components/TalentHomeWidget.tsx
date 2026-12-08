import { useQuery } from "@tanstack/react-query";
import { BookOpen, GraduationCap, Users } from "lucide-react";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { HomeStrip, HomeStripLoading } from "../../../core/components/HomeStrip";
import type { AuthUser } from "../../../core/types";
import type {
  ChecklistPage,
  FeedbackPage,
  GoalPage,
  LearningEnrollment,
  RequisitionPage,
  ReviewPage,
} from "../types";

interface ScopeEmployeePage {
  items: { id: number; is_report: boolean }[];
  total: number;
}

export function TalentHomeWidget() {
  const { user } = useAuth();
  if (!user) return null;
  return user.role === "EMPLOYEE" ? <MyGrowthStrip user={user} /> : <HiringStrip user={user} />;
}

/** Employee view: personal goals, learning and feedback. */
function MyGrowthStrip({ user }: { user: AuthUser }) {
  const employeeId = user.employee_id;
  const { data, isLoading } = useQuery({
    queryKey: ["talent", "home-strip", "growth", employeeId],
    enabled: employeeId !== null,
    queryFn: async () => {
      const [goals, reviews, feedback, enrollments, onboarding] = await Promise.all([
        apiFetch<GoalPage>(`/talent/performance/goals?employee_id=${employeeId}`),
        apiFetch<ReviewPage>("/talent/performance/reviews"),
        apiFetch<FeedbackPage>("/talent/performance/feedback-360"),
        apiFetch<LearningEnrollment[]>(`/talent/learning/employees/${employeeId}/enrollments`),
        apiFetch<ChecklistPage>(`/talent/onboarding-checklists?employee_id=${employeeId}`),
      ]);
      return { goals, reviews, feedback, enrollments, onboarding };
    },
  });

  if (employeeId === null) return null;
  if (isLoading || !data) return <HomeStripLoading label="growth summary" />;

  const myGoals = data.goals.items.filter((g) => g.employee_id === employeeId);
  const myReview = data.reviews.items.find((r) => r.employee_id === employeeId);
  const feedbackReceived = data.feedback.items.filter((f) => f.subject_employee_id === employeeId).length;
  const coursesInProgress = data.enrollments.filter((e) => e.status !== "COMPLETED").length;
  const openOnboarding = data.onboarding.items.find(
    (c) => c.employee_id === employeeId && c.status === "OPEN"
  );
  const goalProgress = myGoals.length
    ? Math.round(myGoals.reduce((sum, g) => sum + g.progress_pct, 0) / myGoals.length)
    : null;
  const hasOverdueGoal = myGoals.some((g) => g.is_overdue);

  let pill: { label: string; tone: "orange" | "green" | "red" };
  if (openOnboarding) {
    const done = openOnboarding.tasks.filter((t) => t.status === "DONE").length;
    pill = { label: `ONBOARDING ${done}/${openOnboarding.tasks.length}`, tone: "orange" };
  } else if (hasOverdueGoal) {
    pill = { label: "GOAL OVERDUE", tone: "red" };
  } else if (!myReview) {
    pill = { label: "REVIEW PENDING", tone: "orange" };
  } else {
    pill = { label: "ON TRACK", tone: "green" };
  }

  const isEmpty =
    myGoals.length === 0 && data.enrollments.length === 0 && feedbackReceived === 0;

  return (
    <HomeStrip
      icon={GraduationCap}
      title="My Growth"
      pill={pill}
      subtitle={
        myReview
          ? `${data.reviews.review_period} review score ${myReview.performance_score.toFixed(1)} / 5`
          : `${data.reviews.review_period} review period`
      }
      metrics={[
        {
          label: "Goal Progress",
          value: goalProgress === null ? "No goals" : `${goalProgress}%`,
          tone: hasOverdueGoal ? "red" : "neutral",
        },
        { label: "Courses Active", value: coursesInProgress },
        { label: "Feedback In", value: feedbackReceived },
      ]}
      empty={
        isEmpty
          ? {
              message: "No goals or courses yet.",
              link: { label: "Set a goal", to: "/talent/performance" },
            }
          : undefined
      }
      primary={{ label: "Continue Learning", to: "/talent/learning", icon: BookOpen }}
      secondary={{ label: "My Growth", to: "/talent/performance" }}
    />
  );
}

/** Manager / HR view: hiring pipeline, onboarding and review work. */
function HiringStrip({ user }: { user: AuthUser }) {
  const { data, isLoading } = useQuery({
    queryKey: ["talent", "home-strip", "hiring", user.id],
    queryFn: async () => {
      const [requisitions, onboarding, reviews, scope] = await Promise.all([
        apiFetch<RequisitionPage>("/talent/requisitions?status=OPEN&limit=100"),
        apiFetch<ChecklistPage>("/talent/onboarding-checklists?limit=100"),
        apiFetch<ReviewPage>("/talent/performance/reviews?limit=200"),
        apiFetch<ScopeEmployeePage>("/talent/performance/employees"),
      ]);
      return { requisitions, onboarding, reviews, scope };
    },
  });

  if (isLoading || !data) return <HomeStripLoading label="hiring summary" />;

  const openRoles = data.requisitions.items.filter((r) => r.status === "OPEN");
  const activeCandidates = openRoles.reduce((sum, r) => sum + r.active_candidate_count, 0);
  const onboardingTasks = data.onboarding.items
    .filter((c) => c.status === "OPEN")
    .flatMap((c) => c.tasks)
    .filter((t) => t.status === "OPEN" && t.can_complete).length;
  const reviewed = new Set(data.reviews.items.map((r) => r.employee_id));
  const reviewsToWrite = data.scope.items.filter((e) => e.is_report && !reviewed.has(e.id)).length;

  const isEmpty =
    openRoles.length === 0 && activeCandidates === 0 && onboardingTasks === 0 && reviewsToWrite === 0;

  return (
    <HomeStrip
      icon={Users}
      title="Talent & Hiring"
      pill={{
        label: `${openRoles.length} OPEN ${openRoles.length === 1 ? "ROLE" : "ROLES"}`,
        tone: openRoles.length ? "orange" : "neutral",
      }}
      subtitle={`${data.reviews.review_period} review period`}
      metrics={[
        { label: "Candidates", value: activeCandidates },
        { label: "Onboarding Tasks", value: onboardingTasks, tone: onboardingTasks ? "orange" : "neutral" },
        { label: "Reviews To Write", value: reviewsToWrite, tone: reviewsToWrite ? "orange" : "neutral" },
      ]}
      empty={
        isEmpty
          ? {
              message: "No open roles or pending reviews.",
              link: { label: "Open a requisition", to: "/talent/requisitions" },
            }
          : undefined
      }
      primary={{ label: "Review Candidates", to: "/talent/requisitions", icon: Users }}
      secondary={{ label: "Performance", to: "/talent/performance" }}
    />
  );
}
