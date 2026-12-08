import { useQuery } from "@tanstack/react-query";
import { Activity, BarChart3, BookOpen, ShieldAlert } from "lucide-react";
import { apiFetch } from "../../../core/api/client";
import { useAuth } from "../../../core/auth/AuthContext";
import { HomeStrip, HomeStripLoading, type StripTone } from "../../../core/components/HomeStrip";
import type {
  AttritionOverview,
  Dashboard,
  DepartmentRiskSummary,
  LevelCounts,
  PersonSkills,
  WorkforcePlan,
} from "../types";

export function AnalyticsHomeWidget() {
  const { user } = useAuth();
  if (!user) return null;
  if (user.role === "HR_ADMIN") return <OrgPulseStrip />;
  if (user.role === "MANAGER") return <TeamPulseStrip />;
  return <MySkillsStrip />;
}

/** Share of people flagged high-risk, bucketed into a simple level for the pill. */
function riskLevel(counts: LevelCounts): { label: string; tone: StripTone } {
  const total = counts.high + counts.medium + counts.low;
  const highShare = total ? counts.high / total : 0;
  if (highShare >= 0.12) return { label: "HIGH", tone: "red" };
  if (highShare >= 0.06) return { label: "MED", tone: "orange" };
  return { label: "LOW", tone: "green" };
}

function forecastValue(plan: WorkforcePlan) {
  return `${plan.cards.current_headcount} → ${Math.round(plan.cards.forecast_headcount)}`;
}

/** Employee view: how my skills match my role and what to learn next. */
function MySkillsStrip() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics", "home-strip", "skills-me"],
    queryFn: () => apiFetch<PersonSkills>("/analytics/skills/me"),
  });

  if (isLoading) return <HomeStripLoading label="skills summary" />;
  if (isError || !data) return null;

  const roleScore = data.current_role ? Math.round(data.current_role.score) : null;
  const topGap = data.current_role?.missing[0]?.skill ?? data.learn_next[0]?.skill ?? null;
  const nextRole = data.best_roles[0];
  const tone: StripTone =
    roleScore === null ? "neutral" : roleScore >= 85 ? "green" : roleScore >= 60 ? "orange" : "red";

  return (
    <HomeStrip
      icon={Activity}
      title="My Skills"
      pill={roleScore === null ? undefined : { label: `${roleScore}% ROLE MATCH`, tone }}
      subtitle={data.person.position ?? "Skills profile"}
      metrics={[
        { label: "Skills Tracked", value: data.skills.length },
        { label: "Top Gap", value: topGap ?? "None", tone: topGap ? "orange" : "green" },
        {
          label: "Next Role Fit",
          value: nextRole ? (
            <span title={nextRole.role.title}>{Math.round(nextRole.match.score)}%</span>
          ) : (
            "—"
          ),
        },
      ]}
      empty={
        data.skills.length === 0
          ? {
              message: "No skills on your profile yet.",
              link: { label: "Explore skills", to: "/analytics/skills" },
            }
          : undefined
      }
      primary={{ label: "Close Skill Gap", to: "/talent/learning", icon: BookOpen }}
      secondary={{ label: "Skills", to: "/analytics/skills" }}
    />
  );
}

/** Manager view: attrition risk and headcount outlook for my department. */
function TeamPulseStrip() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics", "home-strip", "team"],
    queryFn: async () => {
      const [risk, plan] = await Promise.all([
        apiFetch<DepartmentRiskSummary>("/analytics/attrition/my-department"),
        apiFetch<WorkforcePlan>("/analytics/workforce-plan"),
      ]);
      return { risk, plan };
    },
  });

  if (isLoading) return <HomeStripLoading label="team pulse" />;
  if (isError || !data) return null;

  const dept = data.risk.department;
  if (!dept) {
    return (
      <HomeStrip
        icon={ShieldAlert}
        title="Team Pulse"
        empty={{
          message: "No department risk data yet.",
          link: { label: "View attrition", to: "/analytics/attrition" },
        }}
        secondary={{ label: "Attrition", to: "/analytics/attrition" }}
      />
    );
  }

  const level = riskLevel(dept.counts);

  return (
    <HomeStrip
      icon={ShieldAlert}
      title="Team Pulse"
      pill={{ label: `TEAM RISK: ${level.label}`, tone: level.tone }}
      subtitle={`${dept.name} · ${dept.headcount} people`}
      metrics={[
        { label: "High Risk", value: dept.counts.high, tone: dept.counts.high ? "red" : "neutral" },
        { label: "Medium Risk", value: dept.counts.medium },
        { label: "Headcount Forecast", value: forecastValue(data.plan) },
      ]}
      primary={{ label: "View At-Risk", to: "/analytics/attrition", icon: ShieldAlert }}
      secondary={{ label: "Planning", to: "/analytics/planning" }}
    />
  );
}

/** HR view: company-wide turnover, risk and plan outlook. */
function OrgPulseStrip() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics", "home-strip", "org"],
    queryFn: async () => {
      const [attrition, dashboard, plan] = await Promise.all([
        apiFetch<AttritionOverview>("/analytics/attrition"),
        apiFetch<Dashboard>("/analytics/dashboard"),
        apiFetch<WorkforcePlan>("/analytics/workforce-plan"),
      ]);
      return { attrition, dashboard, plan };
    },
  });

  if (isLoading) return <HomeStripLoading label="organization pulse" />;
  if (isError || !data) return null;

  const level = riskLevel(data.attrition.counts);
  const turnover = data.dashboard.kpis.find((k) => k.key === "turnover");
  const turnoverWorse =
    turnover?.value != null && turnover.previous != null && turnover.value > turnover.previous;
  const overBudget = data.plan.cards.over_budget === true;

  return (
    <HomeStrip
      icon={BarChart3}
      title="Org Pulse"
      pill={{ label: `ORG RISK: ${level.label}`, tone: level.tone }}
      subtitle={overBudget ? "Forecast is over budget" : "Company-wide, last 12 months"}
      metrics={[
        {
          label: "Turnover",
          value: turnover?.value != null ? `${turnover.value.toFixed(1)}%` : "—",
          tone: turnoverWorse ? "red" : "neutral",
        },
        {
          label: "High Risk",
          value: data.attrition.counts.high,
          tone: data.attrition.counts.high ? "red" : "neutral",
        },
        {
          label: "Headcount Forecast",
          value: forecastValue(data.plan),
          tone: overBudget ? "orange" : "neutral",
        },
      ]}
      primary={{ label: "Open Dashboard", to: "/analytics/dashboard", icon: BarChart3 }}
      secondary={{ label: "Attrition", to: "/analytics/attrition" }}
    />
  );
}
