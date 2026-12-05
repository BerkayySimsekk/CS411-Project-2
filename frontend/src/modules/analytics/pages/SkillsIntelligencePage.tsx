/**
 * 3.2.4 Skills & Talent Intelligence.
 *
 * HR_ADMIN / MANAGER (own department): cards, open-job internal matches, supply vs demand
 * gap chart, department x skill heatmap, role matcher (role -> people), person explorer
 * (person -> roles), single-expert list (with attrition warnings for HR).
 * EMPLOYEE: "My skills" only — own skills, best next roles, what to learn next.
 */

import { useQuery } from "@tanstack/react-query";
import {
  AlertOctagon,
  BookOpen,
  Briefcase,
  GraduationCap,
  Info,
  Sparkles,
  UserRound,
  Users,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "../../../core/auth/AuthContext";
import { analyticsApi } from "../api";
import type { PersonSkills, SkillMatch, SkillsOverview } from "../types";

const BRAND = "#FF7B1D";
const INK = "#38455D";
const MUTED = "#64728C";
const LINE = "#E8EAEF";
const GOOD = "#4E8A12";
const BAD = "#B91C1C";
const NEUTRAL = "#9AA5B8";
const axisTick = { fontSize: 11, fill: MUTED };

export function SkillsIntelligencePage() {
  const { user } = useAuth();
  if (user?.role === "EMPLOYEE") return <MySkillsView />;
  return <OrgView />;
}

// ---------------------------------------------------------------------------
// Shared pieces
// ---------------------------------------------------------------------------

function Header({ subtitle }: { subtitle: string }) {
  return (
    <div className="hrm-card p-6">
      <span className="inline-flex items-center rounded-full bg-[#FFF3E8] px-3 py-1 text-xs font-extrabold text-[#FF7B1D]">
        Module 3 · 3.2.4 Skills &amp; Talent Intelligence
      </span>
      <h1 className="mt-2.5 text-xl font-extrabold tracking-tight text-[#38455D]">Skills Intelligence</h1>
      <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>
    </div>
  );
}

function Card({ title, subtitle, icon, children, className = "" }: { title: string; subtitle?: string; icon?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <div className={`hrm-card p-6 ${className}`}>
      <h2 className="flex items-center gap-2 text-[15px] font-extrabold text-[#38455D]">
        {icon}
        {title}
      </h2>
      {subtitle && <p className="mt-1 text-xs font-semibold text-[#64728C]">{subtitle}</p>}
      <div className="mt-4">{children}</div>
    </div>
  );
}

function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub: string; tone?: "bad" }) {
  return (
    <div className="hrm-card p-5">
      <div className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">{label}</div>
      <div className="mt-2 text-2xl font-extrabold" style={{ color: tone === "bad" ? BAD : INK }}>
        {value}
      </div>
      <div className="mt-1 text-xs font-semibold text-[#64728C]">{sub}</div>
    </div>
  );
}

function MatchBar({ score }: { score: number }) {
  const color = score >= 80 ? GOOD : score >= 50 ? BRAND : NEUTRAL;
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-[#E8EAEF]">
        <div className="h-full rounded-full" style={{ width: `${score}%`, background: color }} />
      </div>
      <span className="w-10 text-right text-xs font-extrabold tabular-nums" style={{ color }}>
        {Math.round(score)}%
      </span>
    </div>
  );
}

function MissingChips({ match }: { match: SkillMatch }) {
  if (match.missing.length === 0) {
    return <span className="text-[11px] font-bold text-[#4E8A12]">Has every skill at the needed level</span>;
  }
  return (
    <div className="flex flex-wrap gap-1">
      {match.missing.map((m) => (
        <span
          key={m.skill}
          title={m.kind === "required" ? "Required" : "Nice to have"}
          className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
            m.kind === "required" ? "bg-[#FEE2E2] text-[#B91C1C]" : "bg-[#F6F5FB] text-[#64728C]"
          }`}
        >
          {m.skill} {m.have_level === 0 ? "(none" : `(${m.have_level}`}→{m.need_level})
        </span>
      ))}
    </div>
  );
}

function Loading() {
  return <div className="hrm-card p-10 text-center text-sm font-semibold text-[#64728C]">Loading…</div>;
}

function Failure({ error }: { error: unknown }) {
  return <div className="hrm-card p-6 text-sm font-bold text-[#B91C1C]">{(error as Error).message}</div>;
}

// ---------------------------------------------------------------------------
// HR / manager view
// ---------------------------------------------------------------------------

function OrgView() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics", "skills", "overview"],
    queryFn: () => analyticsApi.getSkillsOverview(),
  });
  return (
    <div className="space-y-6">
      <Header
        subtitle={
          data?.scope
            ? `${data.scope.name}: skills your team has, what is missing, and who fits which role.`
            : "What skills the company has, which are missing, who fits which role, and what to learn next."
        }
      />
      {isLoading && <Loading />}
      {error && <Failure error={error} />}
      {data && (
        <>
          <OrgCards data={data} />
          {data.open_jobs.length > 0 && <OpenJobs data={data} />}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
            <Card className="xl:col-span-3" title="Skill gaps: supply vs demand" subtitle="Sorted by biggest gap · demand = seats in roles that need the skill">
              <GapChart data={data} />
            </Card>
            <SingleExperts data={data} />
          </div>
          <Heatmap data={data} />
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <RoleMatcher data={data} />
            <PersonExplorer data={data} />
          </div>
          <div className="hrm-card space-y-1.5 p-5 text-[11px] font-semibold text-[#64728C]">
            {data.notes.map((n) => (
              <div key={n} className="flex items-start gap-2">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#9AA5B8]" />
                <span>{n}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function OrgCards({ data }: { data: SkillsOverview }) {
  const biggest = data.gaps.find((g) => g.gap > 0);
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Stat label="Skills tracked" value={data.skills_tracked} sub={`${data.categories.length} categories`} />
      <Stat
        label="Biggest gap"
        value={biggest ? biggest.skill : "None"}
        sub={biggest ? `${biggest.gap} more people needed (${biggest.supply} of ${biggest.demand})` : "Supply covers demand"}
      />
      <Stat label="Single-expert skills" value={data.single_experts.length} sub="Held by only one person" />
      <Stat
        label="Critical warnings"
        value={data.is_hr ? data.critical_warnings : "—"}
        tone={data.critical_warnings > 0 ? "bad" : undefined}
        sub={data.is_hr ? "Key expertise held by high-risk people" : "Visible to HR only"}
      />
    </div>
  );
}

function OpenJobs({ data }: { data: SkillsOverview }) {
  return (
    <Card title="Open jobs: look inside first" subtitle="Internal people at the same level or one below, matched to each open job" icon={<Briefcase className="h-4 w-4 text-[#FF7B1D]" />}>
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        {data.open_jobs.map((j) => (
          <div key={j.requisition_title} className="rounded-2xl border border-[#E8EAEF] p-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="text-xs font-extrabold text-[#38455D]">{j.requisition_title}</div>
                <div className="text-[11px] font-semibold text-[#9AA5B8]">
                  {j.role.department} · {j.openings} opening{j.openings > 1 ? "s" : ""}
                </div>
              </div>
              <span
                className="rounded-full px-2.5 py-0.5 text-[11px] font-extrabold"
                style={{ background: j.strong_internal ? "#F1F9E8" : "#F6F5FB", color: j.strong_internal ? GOOD : MUTED }}
              >
                {j.strong_internal} internal ≥80%
              </span>
            </div>
            <p className="mt-2 text-[11px] font-semibold text-[#64728C]">
              {j.strong_internal
                ? `${j.strong_internal} internal employee${j.strong_internal > 1 ? "s" : ""} match over 80%. Consider them before hiring outside.`
                : "No strong internal match: hire outside, or train someone (see the role matcher)."}
            </p>
            {j.strong_internal > 0 && (
              <ul className="mt-2 space-y-1">
                {j.top.filter((t) => t.match.score >= 80).map((t) => (
                  <li key={t.person.employee_id} className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="font-bold text-[#38455D]">
                      {t.person.full_name} <span className="font-semibold text-[#9AA5B8]">· {t.person.position}</span>
                    </span>
                    <MatchBar score={t.match.score} />
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </Card>
  );
}

function GapChart({ data }: { data: SkillsOverview }) {
  const rows = data.gaps.filter((g) => g.demand > 0).map((g) => ({ skill: g.skill, Supply: g.supply, Demand: g.demand, gap: g.gap }));
  return (
    <div style={{ height: Math.max(260, rows.length * 30) }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 40, left: 0, bottom: 0 }} barGap={2}>
          <CartesianGrid strokeDasharray="3 3" stroke={LINE} horizontal={false} />
          <XAxis type="number" tick={axisTick} tickLine={false} allowDecimals={false} label={{ value: "People", position: "insideBottomRight", offset: -2, style: axisTick }} />
          <YAxis type="category" dataKey="skill" width={170} tick={axisTick} tickLine={false} axisLine={false} />
          <Tooltip
            cursor={{ fill: "#F6F5FB" }}
            contentStyle={{ borderRadius: 12, border: `1px solid ${LINE}`, fontSize: 12 }}
            labelStyle={{ color: INK, fontWeight: 800 }}
            formatter={(v: number, name: string, item: { payload?: { gap: number } }) => {
              const gap = item.payload?.gap ?? 0;
              return name === "Demand" ? [`${v} (gap ${gap > 0 ? "+" : ""}${gap})`, name] : [v, name];
            }}
          />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Bar dataKey="Demand" fill="#CBD2DD" barSize={9} radius={[0, 3, 3, 0]} />
          <Bar dataKey="Supply" fill={BRAND} barSize={9} radius={[0, 3, 3, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function SingleExperts({ data }: { data: SkillsOverview }) {
  return (
    <Card
      className="xl:col-span-2"
      title="Key-person risk"
      subtitle="Skills held by only one person, and expertise held by people at high attrition risk"
      icon={<AlertOctagon className="h-4 w-4 text-[#B91C1C]" />}
    >
      <div className="space-y-4">
        <section>
          <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Single-expert skills</h3>
          {data.single_experts.length === 0 ? (
            <p className="mt-1.5 text-xs font-semibold text-[#9AA5B8]">None: every skill is held by more than one person.</p>
          ) : (
            <ul className="mt-1.5 space-y-1.5">
              {data.single_experts.map((s) => (
                <li
                  key={s.skill}
                  className="rounded-xl border p-2.5 text-xs"
                  style={{ borderColor: s.critical ? "#FCA5A5" : LINE, background: s.critical ? "#FEF2F2" : "#fff" }}
                >
                  <div className="font-extrabold text-[#38455D]">
                    {s.critical && "🔴 "}
                    {s.skill} <span className="font-semibold text-[#9AA5B8]">· level {s.level}</span>
                  </div>
                  <div className="mt-0.5 font-semibold text-[#64728C]">
                    {s.critical
                      ? `If ${s.holder.full_name} leaves, nobody else knows ${s.skill}. High attrition risk.`
                      : `Only ${s.holder.full_name} (${s.holder.position}).`}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        {data.is_hr && (
          <section>
            <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Expertise at risk (level 4–5)</h3>
            {data.expertise_risk.length === 0 ? (
              <p className="mt-1.5 text-xs font-semibold text-[#9AA5B8]">No experts are at high attrition risk.</p>
            ) : (
              <table className="mt-1.5 w-full text-xs">
                <thead className="text-[10.5px] font-extrabold uppercase tracking-wider text-[#9AA5B8]">
                  <tr>
                    <th className="py-1 text-left">Skill</th>
                    <th className="py-1 text-right">High-risk experts</th>
                    <th className="py-1 text-right">Left if they go</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E8EAEF]">
                  {data.expertise_risk.slice(0, 6).map((e) => (
                    <tr key={e.skill}>
                      <td className="py-1.5 font-bold text-[#38455D]">
                        {e.critical && "🔴 "}
                        {e.skill}
                      </td>
                      <td className="py-1.5 text-right font-extrabold" style={{ color: e.high_risk_experts / e.experts >= 0.4 ? BAD : INK }}>
                        {e.high_risk_experts} of {e.experts}
                      </td>
                      <td className="py-1.5 text-right font-semibold text-[#64728C]">{e.experts_left_if_they_leave}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        )}
      </div>
    </Card>
  );
}

function Heatmap({ data }: { data: SkillsOverview }) {
  const skills = data.heatmap[0]?.cells.map((c) => c.skill) ?? [];
  return (
    <Card
      title="Skills by department"
      subtitle="Darker = a larger share of the department has the skill. Hover a cell for the count and average level."
    >
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-1 text-[11px]">
          <thead>
            <tr>
              <th className="sticky left-0 bg-white px-2 text-left font-extrabold text-[#64728C]">Department</th>
              <th className="px-1 text-right font-extrabold text-[#64728C]" title="Average match of people to their own role">
                Coverage
              </th>
              {skills.map((s) => (
                <th key={s} className="h-28 w-9 align-bottom font-bold text-[#64728C]">
                  <div className="mx-auto w-4 whitespace-nowrap [writing-mode:vertical-rl] rotate-180">{s}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.heatmap.map((row) => (
              <tr key={row.department_id}>
                <td className="sticky left-0 whitespace-nowrap bg-white px-2 font-extrabold text-[#38455D]">
                  {row.department} <span className="font-semibold text-[#9AA5B8]">{row.headcount}</span>
                </td>
                <td className="px-1 text-right font-extrabold text-[#38455D]">
                  {row.coverage_pct === null ? "—" : `${Math.round(row.coverage_pct)}%`}
                </td>
                {row.cells.map((c) => (
                  <td
                    key={c.skill}
                    title={`${row.department} · ${c.skill}: ${c.count} of ${row.headcount} people${c.avg_level ? `, average level ${c.avg_level}` : ""}`}
                    className="h-8 w-9 rounded-md text-center font-bold"
                    style={{
                      background: c.share === 0 ? "#F6F5FB" : `rgba(255, 123, 29, ${0.15 + 0.85 * c.share})`,
                      color: c.share >= 0.55 ? "#fff" : INK,
                    }}
                  >
                    {c.count || ""}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function RoleMatcher({ data }: { data: SkillsOverview }) {
  const [roleId, setRoleId] = useState<number>(data.roles[0]?.position_id ?? 0);
  const { data: matches, isLoading, error } = useQuery({
    queryKey: ["analytics", "skills", "role", roleId],
    queryFn: () => analyticsApi.getRoleMatches(roleId),
    enabled: roleId > 0,
  });
  return (
    <Card title="Role matcher" subtitle="Best internal people for a role (no step-downs, not already in it)" icon={<Users className="h-4 w-4 text-[#FF7B1D]" />}>
      <select aria-label="Role" value={roleId} onChange={(e) => setRoleId(Number(e.target.value))} className="hrm-input w-full text-xs">
        {data.roles.map((r) => (
          <option key={r.position_id} value={r.position_id}>
            {r.title} · {r.department}
          </option>
        ))}
      </select>
      {matches && (
        <div className="mt-2 text-[11px] font-semibold text-[#64728C]">
          Needs <b className="text-[#38455D]">{matches.role.required.join(", ")}</b>
          {matches.role.nice_to_have.length > 0 && <> · nice to have {matches.role.nice_to_have.join(", ")}</>}
        </div>
      )}
      {isLoading && <p className="mt-3 text-xs font-semibold text-[#9AA5B8]">Matching…</p>}
      {error && <p className="mt-3 text-xs font-bold text-[#B91C1C]">{(error as Error).message}</p>}
      {matches && (
        <>
          <ol className="mt-3 space-y-2">
            {matches.matches.map((m, i) => (
              <li key={m.person.employee_id} className="rounded-2xl border border-[#E8EAEF] p-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="text-xs font-extrabold text-[#38455D]">
                    {i + 1}. {m.person.full_name}
                    <span className="ml-1 font-semibold text-[#9AA5B8]">
                      {m.person.position} · {m.person.department}
                    </span>
                  </div>
                  <MatchBar score={m.match.score} />
                </div>
                <div className="mt-1.5">
                  <MissingChips match={m.match} />
                </div>
              </li>
            ))}
          </ol>
          {matches.matches.length === 0 && <p className="mt-3 text-xs font-semibold text-[#9AA5B8]">No internal candidates.</p>}
          <p className="mt-2 text-[11px] font-semibold text-[#64728C]">
            {matches.strong_matches} internal {matches.strong_matches === 1 ? "person matches" : "people match"} 80% or more.
          </p>
        </>
      )}
    </Card>
  );
}

function PersonExplorer({ data }: { data: SkillsOverview }) {
  const [personId, setPersonId] = useState<number>(data.people[0]?.employee_id ?? 0);
  const { data: person, isLoading, error } = useQuery({
    queryKey: ["analytics", "skills", "person", personId],
    queryFn: () => analyticsApi.getPersonSkills(personId),
    enabled: personId > 0,
  });
  return (
    <Card title="Person → roles" subtitle="Best-fitting next roles and what to learn" icon={<UserRound className="h-4 w-4 text-[#FF7B1D]" />}>
      <select aria-label="Employee" value={personId} onChange={(e) => setPersonId(Number(e.target.value))} className="hrm-input w-full text-xs">
        {data.people.map((p) => (
          <option key={p.employee_id} value={p.employee_id}>
            {p.full_name} · {p.position}
          </option>
        ))}
      </select>
      {isLoading && <p className="mt-3 text-xs font-semibold text-[#9AA5B8]">Loading…</p>}
      {error && <p className="mt-3 text-xs font-bold text-[#B91C1C]">{(error as Error).message}</p>}
      {person && <PersonDetail person={person} showSimilar />}
    </Card>
  );
}

function PersonDetail({ person, showSimilar }: { person: PersonSkills; showSimilar: boolean }) {
  return (
    <div className="mt-3 space-y-4">
      <div className="flex flex-wrap gap-1">
        {person.skills.map((s) => (
          <span key={s.skill} className="rounded-full bg-[#FFF3E8] px-2 py-0.5 text-[11px] font-bold text-[#38455D]">
            {s.skill} <span className="text-[#FF7B1D]">{"●".repeat(s.level)}</span>
            <span className="text-[#E8EAEF]">{"●".repeat(5 - s.level)}</span>
          </span>
        ))}
      </div>
      {person.current_role && (
        <div className="rounded-2xl bg-[#F6F5FB] p-3">
          <div className="flex items-center justify-between gap-2 text-xs font-extrabold text-[#38455D]">
            Current role: {person.person.position}
            <MatchBar score={person.current_role.score} />
          </div>
          <div className="mt-1.5">
            <MissingChips match={person.current_role} />
          </div>
        </div>
      )}
      <section>
        <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Best next roles</h3>
        <ul className="mt-1.5 space-y-2">
          {person.best_roles.map((f) => (
            <li key={f.role.position_id} className="rounded-2xl border border-[#E8EAEF] p-3">
              <div className="flex items-center justify-between gap-2 text-xs font-extrabold text-[#38455D]">
                <span>
                  {f.role.title} <span className="font-semibold text-[#9AA5B8]">· {f.role.department}</span>
                </span>
                <MatchBar score={f.match.score} />
              </div>
              <div className="mt-1.5">
                <MissingChips match={f.match} />
              </div>
            </li>
          ))}
        </ul>
      </section>
      <LearnList person={person} />
      {showSimilar && person.similar.length > 0 && (
        <section>
          <h3 className="text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">Most similar colleagues (backup / succession)</h3>
          <div className="mt-1.5 flex flex-wrap gap-1">
            {person.similar.map((s) => (
              <span key={s.employee_id} className="rounded-full bg-[#F6F5FB] px-2 py-0.5 text-[11px] font-semibold text-[#38455D]">
                {s.full_name} · {s.position}
              </span>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

function LearnList({ person }: { person: PersonSkills }) {
  return (
    <section>
      <h3 className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wider text-[#64728C]">
        <GraduationCap className="h-3.5 w-3.5" />
        Recommended to learn
      </h3>
      {person.learn_next.length === 0 ? (
        <p className="mt-1.5 text-xs font-semibold text-[#9AA5B8]">Nothing missing for the closest roles.</p>
      ) : (
        <ul className="mt-1.5 space-y-1.5">
          {person.learn_next.map((l) => (
            <li key={l.skill} className="flex items-start gap-2 text-xs">
              <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#4E8A12]" />
              <div>
                <span className="font-extrabold text-[#38455D]">{l.skill}</span>
                <span className="font-semibold text-[#64728C]">
                  {" "}
                  · level {l.from_level} → {l.to_level} · for {l.for_roles.join(", ")}
                </span>
                <div className="text-[10.5px] font-semibold text-[#9AA5B8]">
                  {l.course ?? "Course link will come from the Learning module (2.2.4)."}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// ---------------------------------------------------------------------------
// Employee view: only their own data
// ---------------------------------------------------------------------------

function MySkillsView() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["analytics", "skills", "me"],
    queryFn: () => analyticsApi.getMySkills(),
  });
  return (
    <div className="space-y-6">
      <Header subtitle="Your skills, the roles you fit best, and what to learn next. Only you and HR can see this." />
      {isLoading && <Loading />}
      {error && <Failure error={error} />}
      {data && (
        <Card title="My career map" icon={<Sparkles className="h-4 w-4 text-[#FF7B1D]" />}>
          <PersonDetail person={data} showSimilar={false} />
        </Card>
      )}
    </div>
  );
}
