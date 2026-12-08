"""
3.2.5 -> "what if" plans, before HR decides

scenario = 3.2.2 forecast (baseline) + changes
-> nothing real changes!
   read data -> copy in memory -> change the copy
   only the settings are saved (saved_scenarios)

order of changes:
    merges -> moves -> cuts -> raises / bonus -> hiring -> turnover
then:
    new risk scores (3.2.3) -> new exit rate -> forecast (3.2.2)
    -> raise lowers risk -> fewer people leave
no changes -> same as the 3.2.2 forecast
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.analytics import skills_service, workforce_service
from app.modules.analytics.attrition_service import HIGH_THRESHOLD, _Features, _Scorer, latest_model
from app.modules.analytics.dashboard_service import _add_months, _Person
from app.modules.analytics.models import SavedScenario
from app.modules.analytics.schemas import (
    BreakEvenIn,
    BreakEvenOut,
    BreakEvenStep,
    CompareItem,
    CompareOut,
    RaiseChange,
    RecruitmentChange,
    SavedScenarioOut,
    ScenarioDeptRow,
    ScenarioIn,
    ScenarioMetrics,
    ScenarioParams,
    ScenarioResultOut,
    ScenarioSeriesPoint,
    ScenarioWarning,
    SkillImpactOut,
)
from app.modules.auth.models import User

REPLACEMENT_COST_SHARE = 0.30  # replacing 1 leaver -> ~30% of a yearly salary
UNDERPAID_BELOW = 1.0  # under the middle of the pay range -> underpaid
EXPERT_LEVEL = skills_service.EXPERT_LEVEL
MAX_COMPARE = 4  # compare max 4 scenarios
MIN_EXITS_SHOWN = 0.25  # tiny change -> don't mention it

# shown in the "Assumptions" box
ASSUMPTIONS = [
    "Every scenario starts from the Workforce Planning forecast (same rates, costs and budgets).",
    f"Replacing a leaver costs about {REPLACEMENT_COST_SHARE:.0%} of an average annual salary.",
    "Raises and bonuses start in the first forecast month; bonuses are paid once.",
    "A general raise is assumed to keep pace with the market, so relative pay and attrition risk "
    "do not change. Targeted raises for underpaid people (or raises marked above market) raise "
    "relative pay and lower risk, which also lowers expected exits.",
    "Cuts take effect immediately and pick people by the chosen rule; new hires cost the department's current average.",
    "Exits avoided only count when the exit RATE falls (people are kept); fewer exits because there are "
    "fewer people (freeze, cuts) are not counted as savings.",
    "Risk effects come from the 3.2.3 model, which learned pay as its strongest driver from only a few leavers; "
    "treat large drops in risk and exits as optimistic.",
    "Simulation only: no employee, payroll or department data is changed.",
]


# 1500 -> "$2k", 1200000 -> "$1.20M"
def _money(v: float) -> str:
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1_000_000:
        return f"{sign}${v / 1_000_000:.2f}M"
    if v >= 1_000:
        return f"{sign}${v / 1_000:.0f}k"
    return f"{sign}${v:.0f}"


# Load data (once)


# everything read once: forecast inputs, risk model, costs, skills
@dataclass
class _World:
    ctx: workforce_service._Context
    scorer: _Scorer
    current: list[tuple[_Person, _Features]]
    costs: dict[int, workforce_service.PersonCost]
    skills_of: dict[int, dict[str, int]]
    ratings: dict[int, float | None]
    avg_score_all: float
    dept_names: dict[int, str]

    # read it all from the db
    @classmethod
    def load(cls, db: Session, today: date | None = None) -> "_World":
        today = today or date.today()
        ctx = workforce_service._context(db, today)
        scorer = _Scorer.build(db, latest_model(db), today=today)
        current = scorer.current()
        scores = [scorer.score(f) for _p, f in current if f.department_id is not None]
        skills = skills_service._load(db, today)
        return cls(
            ctx=ctx,
            scorer=scorer,
            current=current,
            costs=workforce_service.person_costs(db, ctx.snap),
            skills_of=skills.skills_of,
            ratings={p.employee.id: f.performance for p, f in current},
            avg_score_all=sum(scores) / len(scores) if scores else 0.0,
            dept_names={d.dept.id: d.dept.name for d in ctx.departments},
        )


# 1 person inside the scenario (copy, can change)
@dataclass
class _Member:
    person: _Person
    features: _Features
    salary_m: float
    benefits_m: float


# 1 dept inside the scenario (copy, can change)
@dataclass
class _Dept:
    id: int
    name: str
    hc0: float
    hires: list[float]
    budget: float | None
    target_raise_pct: float
    base_avg_cost: float  # cost before changes -> for new hires
    weekly_hours: float
    members: dict[int, _Member] = field(default_factory=dict)
    turnover_factor: float = 1.0
    merged_into: int | None = None


# bad input -> error 400 + clear message
def _bad(msg: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)


# Run the scenario


# result of 1 run
@dataclass
class _Outcome:
    metrics: ScenarioMetrics
    scores: dict[int, float]  # person -> new risk score
    removed: list[int]  # people cut
    dept_paths: dict[int, list[float]]  # dept -> people each month
    exposure: float  # people at each month start, added up


# check inputs -> clear error if wrong
# ex. negative hires, raise -100% or lower, unknown dept
def _validate(params: ScenarioParams, world: _World) -> None:
    if params.months not in workforce_service.ALLOWED_HORIZONS:
        raise _bad("Forecast length must be 6 or 12 months.")
    known = set(world.dept_names)

    def dept(d: int | None, what: str) -> None:
        if d is not None and d not in known:
            raise _bad(f"{what}: unknown department id {d}.")

    for t in params.turnover:
        dept(t.department_id, "Turnover change")
        if t.change_pct < -100:
            raise _bad("Turnover can drop by at most 100%.")
    for r in params.recruitment:
        dept(r.department_id, "Recruitment")
        if r.hires_per_month is not None and r.hires_per_month < 0:
            raise _bad("Hires per month cannot be negative.")
        if r.extra_hires < 0:
            raise _bad("Extra hires cannot be negative.")
        if not 0 <= r.freeze_months <= params.months:
            raise _bad(f"A hiring freeze must last between 0 and {params.months} months.")
        if r.extra_hires and not 1 <= r.extra_hires_months <= params.months:
            raise _bad(f"Extra hires must be spread over 1 to {params.months} months.")
    for m in params.moves:
        dept(m.from_department_id, "Move")
        dept(m.to_department_id, "Move")
        if m.from_department_id == m.to_department_id:
            raise _bad("A move needs two different departments.")
        if m.count < 1:
            raise _bad("Move at least one person.")
    for m in params.merges:
        dept(m.from_department_id, "Merge")
        dept(m.into_department_id, "Merge")
        if m.from_department_id == m.into_department_id:
            raise _bad("A department cannot merge into itself.")
    for c in params.cuts:
        dept(c.department_id, "Cut")
        if c.count < 1:
            raise _bad("Cut at least one position.")
    for r in params.raises:
        dept(r.department_id, "Raise")
        if r.pct <= -100:
            raise _bad("A raise cannot be -100% or lower.")
        if r.pct > 100:
            raise _bad("A raise above 100% is not supported.")
    for b in params.bonuses:
        dept(b.department_id, "Bonus")
        if not 0 <= b.pct_of_annual_salary <= 100:
            raise _bad("A bonus must be between 0% and 100% of annual salary.")


# starting point = baseline (no changes yet)
def _initial_depts(world: _World, months: int) -> dict[int, _Dept]:
    depts: dict[int, _Dept] = {}
    for d in world.ctx.departments:
        depts[d.dept.id] = _Dept(
            id=d.dept.id,
            name=d.dept.name,
            hc0=float(d.hc0),
            hires=[d.hires_per_month] * months,
            budget=d.budget,
            target_raise_pct=d.raise_pct,
            base_avg_cost=d.cost_per_employee,
            weekly_hours=d.weekly_hours,
        )
    for person, f in world.current:
        if f.department_id in depts:
            pc = world.costs.get(person.employee.id)
            depts[f.department_id].members[person.employee.id] = _Member(
                person=person,
                features=f,
                salary_m=pc.salary_monthly if pc else 0.0,
                benefits_m=pc.benefits_monthly if pc else 0.0,
            )
    return depts


# dept still exists? merged away -> error
def _live(depts: dict[int, _Dept], dept_id: int, what: str) -> _Dept:
    d = depts[dept_id]
    if d.merged_into is not None:
        raise _bad(f"{what}: {d.name} is merged into {depts[d.merged_into].name} in this scenario; use that department.")
    return d


# None -> all depts, else -> that 1 dept
def _scope(depts: dict[int, _Dept], dept_id: int | None, what: str) -> list[_Dept]:
    if dept_id is None:
        return [d for d in depts.values() if d.merged_into is None]
    return [_live(depts, dept_id, what)]


# move 1 person to another dept (in the copy)
def _move_member(m: _Member, dst: _Dept) -> None:
    m.features = replace(m.features, department_id=dst.id)
    dst.members[m.person.employee.id] = m


# apply all changes in order -> forecast
def _simulate(world: _World, params: ScenarioParams) -> _Outcome:
    months = params.months
    depts = _initial_depts(world, months)
    removed: list[int] = []
    bonus_cost = 0.0

    # merge -> all people, hires, budget -> into the other dept
    for mg in params.merges:
        src, dst = _live(depts, mg.from_department_id, "Merge"), _live(depts, mg.into_department_id, "Merge")
        for m in list(src.members.values()):
            _move_member(m, dst)
        src.members.clear()
        dst.hc0 += src.hc0
        dst.hires = [a + b for a, b in zip(dst.hires, src.hires)]
        if src.budget is not None or dst.budget is not None:
            dst.budget = (dst.budget or 0.0) + (src.budget or 0.0)
        total = dst.hc0 or 1.0
        dst.base_avg_cost = (dst.base_avg_cost * (dst.hc0 - src.hc0) + src.base_avg_cost * src.hc0) / total
        src.hc0, src.hires, src.budget, src.merged_into = 0.0, [0.0] * months, None, dst.id

    # move -> newest people first
    for mv in params.moves:
        src, dst = _live(depts, mv.from_department_id, "Move"), _live(depts, mv.to_department_id, "Move")
        if mv.count > len(src.members):
            raise _bad(f"Cannot move {mv.count} people: {src.name} has {len(src.members)}.")
        newest = sorted(src.members.values(), key=lambda m: m.person.employee.hire_date, reverse=True)[: mv.count]
        for m in newest:
            del src.members[m.person.employee.id]
            _move_member(m, dst)
        src.hc0 -= mv.count
        dst.hc0 += mv.count

    # cut -> pick by rule (lowest rating / newest / most expensive)
    for cut in params.cuts:
        d = _live(depts, cut.department_id, "Cut")
        if cut.count > len(d.members):
            raise _bad(f"Cannot cut {cut.count} positions: {d.name} has {len(d.members)} people.")
        if cut.rule == "lowest_rating":
            key = lambda m: (world.ratings.get(m.person.employee.id) or 0.0, m.person.employee.id)  # noqa: E731
            chosen = sorted(d.members.values(), key=key)[: cut.count]
        elif cut.rule == "most_recent":
            chosen = sorted(d.members.values(), key=lambda m: m.person.employee.hire_date, reverse=True)[: cut.count]
        else:
            chosen = sorted(d.members.values(), key=lambda m: -(m.salary_m + m.benefits_m))[: cut.count]
        for m in chosen:
            del d.members[m.person.employee.id]
            removed.append(m.person.employee.id)
        d.hc0 = max(0.0, d.hc0 - cut.count)

    # raise
    for r in params.raises:
        _apply_raise(_scope(depts, r.department_id, "Raise"), r)

    # bonus -> paid once
    for b in params.bonuses:
        for d in _scope(depts, b.department_id, "Bonus"):
            bonus_cost += sum(m.salary_m * 12 for m in d.members.values()) * b.pct_of_annual_salary / 100.0

    # hiring -> new rate / freeze / extra hires
    for rc in params.recruitment:
        for d in _scope(depts, rc.department_id, "Recruitment"):
            _apply_recruitment(d, rc, months)

    # turnover -> ex. -20 -> x0.8
    for t in params.turnover:
        for d in _scope(depts, t.department_id, "Turnover change"):
            d.turnover_factor *= 1.0 + t.change_pct / 100.0

    return _project(world, depts, months, bonus_cost, removed)


# raise salaries
# underpaid only -> skip people at / above the middle
def _apply_raise(depts: list[_Dept], r: RaiseChange) -> None:
    factor = 1.0 + r.pct / 100.0
    for d in depts:
        for m in d.members.values():
            pay = m.features.pay_vs_role
            if r.target == "underpaid" and (pay is None or pay >= UNDERPAID_BELOW):
                continue
            m.salary_m *= factor
            # risk only changes if targeted or above market
            # (raise for all -> market moves too -> same relative pay)
            if pay is not None and (r.target == "underpaid" or r.above_market):
                m.features = replace(m.features, pay_vs_role=pay * factor)


# new hiring per month
# freeze -> 0 for first N months
# extra hires -> spread over N months, after the freeze
def _apply_recruitment(d: _Dept, rc: RecruitmentChange, months: int) -> None:
    if rc.hires_per_month is not None:
        d.hires = [rc.hires_per_month] * months
    for i in range(rc.freeze_months):
        d.hires[i] = 0.0
    if rc.extra_hires:
        start = rc.freeze_months
        span = max(1, min(rc.extra_hires_months, months - start)) if start < months else 0
        for i in range(start, start + span):
            d.hires[i] += rc.extra_hires / span


# changed depts -> new scores -> new exit rate -> forecast (3.2.2 engine)
def _project(world: _World, depts: dict[int, _Dept], months: int, bonus_cost: float, removed: list[int]) -> _Outcome:
    ctx = world.ctx
    scorer = world.scorer
    scores: dict[int, float] = {}
    paths: dict[int, dict[str, list[tuple[float, float]]]] = {}
    avg_cost: dict[int, tuple[float, float]] = {}
    for d in depts.values():
        if d.merged_into is not None:
            continue
        member_scores = [scorer.score(m.features) for m in d.members.values()]
        for m, s in zip(d.members.values(), member_scores):
            scores[m.person.employee.id] = s
        if member_scores and world.avg_score_all > 0:
            multiplier = (sum(member_scores) / len(member_scores)) / world.avg_score_all
        else:
            multiplier = 1.0
        rate = min(0.5, ctx.company_rate * multiplier) * d.turnover_factor
        paths[d.id] = workforce_service.band(max(0.0, d.hc0), d.hires, max(0.0, min(0.5, rate)), months)
        if d.members:
            n = len(d.members)
            avg_cost[d.id] = (
                sum(m.salary_m for m in d.members.values()) / n,
                sum(m.benefits_m for m in d.members.values()) / n,
            )
        else:
            # nobody left -> new hires cost the old avg
            pcs = [world.costs[i] for i in (p.employee.id for p, f in world.current if f.department_id == d.id) if i in world.costs]
            avg_cost[d.id] = (
                (sum(p.salary_monthly for p in pcs) / len(pcs), sum(p.benefits_monthly for p in pcs) / len(pcs))
                if pcs
                else (d.base_avg_cost, 0.0)
            )

    live = [d for d in depts.values() if d.merged_into is None]
    net_hours = {
        d.id: d.weekly_hours * 52.0 / 12.0 - workforce_service.LEAVE_DAYS_PER_YEAR * (d.weekly_hours / 5.0) / 12.0
        for d in live
    }
    series: list[ScenarioSeriesPoint] = []
    salary_total = benefits_total = 0.0
    for i in range(months):
        hc = sum(paths[d.id]["mid"][i][0] for d in live)
        salary = sum(paths[d.id]["mid"][i][0] * avg_cost[d.id][0] * (1 + d.target_raise_pct / 100) for d in live)
        benefits = sum(paths[d.id]["mid"][i][0] * avg_cost[d.id][1] * (1 + d.target_raise_pct / 100) for d in live)
        salary_total += salary
        benefits_total += benefits
        series.append(
            ScenarioSeriesPoint(
                month=_add_months(ctx.first_forecast_month, i).strftime("%Y-%m"),
                headcount=round(hc, 2),
                low=round(sum(paths[d.id]["low"][i][0] for d in live), 2),
                high=round(sum(paths[d.id]["high"][i][0] for d in live), 2),
                cost=round(salary + benefits + (bonus_cost if i == 0 else 0.0), 0),
                capacity_hours=round(sum(paths[d.id]["mid"][i][0] * net_hours[d.id] for d in live), 0),
                exits=round(sum(paths[d.id]["mid"][i][1] for d in live), 2),
            )
        )
    budgets = [d.budget for d in live]
    period_budget = None if any(b is None for b in budgets) else sum(budgets) * months  # type: ignore[misc]
    period_cost = salary_total + benefits_total + bonus_cost
    rows = []
    for d in sorted(live, key=lambda x: x.name):
        d_cost = sum(paths[d.id]["mid"][i][0] * sum(avg_cost[d.id]) * (1 + d.target_raise_pct / 100) for i in range(months))
        rows.append(
            ScenarioDeptRow(
                department_id=d.id,
                name=d.name,
                start_headcount=round(d.hc0, 1),
                end_headcount=round(paths[d.id]["mid"][-1][0], 1),
                period_cost=round(d_cost, 0),
                period_budget=None if d.budget is None else round(d.budget * months, 0),
                high_risk=sum(1 for i in d.members if scores.get(i, 0) > HIGH_THRESHOLD),
            )
        )
    metrics = ScenarioMetrics(
        end_headcount=series[-1].headcount,
        period_cost=round(period_cost, 0),
        salary_cost=round(salary_total, 0),
        benefits_cost=round(benefits_total, 0),
        bonus_cost=round(bonus_cost, 0),
        period_budget=None if period_budget is None else round(period_budget, 0),
        over_budget=None if period_budget is None else period_cost > period_budget,
        capacity_hours_end=series[-1].capacity_hours,
        expected_exits=round(sum(p.exits for p in series), 1),
        high_risk=sum(1 for s in scores.values() if s > HIGH_THRESHOLD),
        avg_risk=round(sum(scores.values()) / len(scores), 3) if scores else 0.0,
        series=series,
        departments=rows,
    )
    return _Outcome(
        metrics=metrics,
        scores=scores,
        removed=removed,
        dept_paths={d.id: [hc for hc, _e in paths[d.id]["mid"]] for d in live},
        exposure=sum(max(0.0, d.hc0) + sum(hc for hc, _e in paths[d.id]["mid"][:-1]) for d in live),
    )


# Results, warnings, summary


# cuts -> which skills get lost (3.2.4 link)
def _skills_impact(world: _World, removed: list[int]) -> list[SkillImpactOut]:
    if not removed:
        return []
    staff = [p.employee.id for p, _f in world.current]
    gone = set(removed)
    out = []
    names = {s for i in removed for s in world.skills_of.get(i, {})}
    for s in sorted(names):
        before = [i for i in staff if s in world.skills_of.get(i, {})]
        after = [i for i in before if i not in gone]
        exp_b = [i for i in before if world.skills_of[i][s] >= EXPERT_LEVEL]
        exp_a = [i for i in exp_b if i not in gone]
        out.append(
            SkillImpactOut(
                skill=s,
                holders_before=len(before),
                holders_after=len(after),
                experts_before=len(exp_b),
                experts_after=len(exp_a),
                lost_entirely=bool(before) and not after,
                last_expert_lost=bool(exp_b) and not exp_a,
            )
        )
    out.sort(key=lambda x: (not x.lost_entirely, not x.last_expert_lost, x.holders_after - x.holders_before))
    return out


# POST /scenarios/run -> baseline vs scenario
def run(db: Session, params: ScenarioParams, today: date | None = None, world: _World | None = None) -> ScenarioResultOut:
    world = world or _World.load(db, today)
    _validate(params, world)
    base = _simulate(world, ScenarioParams(months=params.months))
    scen = _simulate(world, params)
    b, s = base.metrics, scen.metrics

    avg_salary_year = (
        sum(c.salary_monthly for c in world.costs.values()) / len(world.costs) * 12 if world.costs else 0.0
    )
    replacement = REPLACEMENT_COST_SHARE * avg_salary_year
    # money saved -> only if the exit RATE drops (people kept)
    # fewer exits bc fewer people (freeze, cuts) -> not a saving
    base_rate = b.expected_exits / base.exposure if base.exposure else 0.0
    scen_rate = s.expected_exits / scen.exposure if scen.exposure else 0.0
    exits_avoided = (base_rate - scen_rate) * scen.exposure
    money = exits_avoided * replacement
    cost_delta = s.period_cost - b.period_cost
    net = money - cost_delta

    lower = sum(1 for i, v in scen.scores.items() if v < base.scores.get(i, v) - 1e-9)
    higher = sum(1 for i, v in scen.scores.items() if v > base.scores.get(i, v) + 1e-9)

    skills = _skills_impact(world, scen.removed)
    warnings = _warnings(world, params, scen, b, s, skills)
    summary = _summary(params.months, cost_delta, exits_avoided, money, net, b, s)
    return ScenarioResultOut(
        months=params.months,
        baseline=b,
        scenario=s,
        risk_lower=lower,
        risk_higher=higher,
        replacement_cost_per_exit=round(replacement, 0),
        exits_avoided=round(exits_avoided, 2),
        money_from_exits=round(money, 0),
        cost_delta=round(cost_delta, 0),
        net_effect=round(net, 0),
        skills=skills,
        warnings=warnings,
        summary=summary,
        assumptions=ASSUMPTIONS,
    )


# warnings: skills lost, over budget, under target, more high risk, fewer hours
def _warnings(
    world: _World,
    params: ScenarioParams,
    scen: _Outcome,
    b: ScenarioMetrics,
    s: ScenarioMetrics,
    skills: list[SkillImpactOut],
) -> list[ScenarioWarning]:
    out: list[ScenarioWarning] = []
    for sk in skills:
        if sk.lost_entirely:
            out.append(ScenarioWarning(level="critical", text=f"This plan removes everyone who knows {sk.skill}."))
        elif sk.last_expert_lost:
            out.append(
                ScenarioWarning(
                    level="critical",
                    text=f"This plan removes the only {sk.skill} expert(s) (level 4-5); "
                    f"{sk.holders_after} people keep basic knowledge.",
                )
            )
    if s.over_budget and s.period_budget:
        over = s.period_cost - s.period_budget
        out.append(
            ScenarioWarning(
                level="warning",
                text=f"Over budget by {_money(over)} ({over / s.period_budget:.1%}) over {params.months} months.",
            )
        )
    month_index = {p.month: i for i, p in enumerate(s.series)}
    for d in world.ctx.departments:
        t = d.target
        path = scen.dept_paths.get(d.dept.id)
        if t is None or path is None or t.target_month not in month_index:
            continue  # no target / merged / outside the period
        reached = path[month_index[t.target_month]]
        if reached < t.target_headcount - 0.5:
            out.append(
                ScenarioWarning(
                    level="warning",
                    text=f"{d.dept.name} reaches {reached:.0f} by {t.target_month}, below its target of {t.target_headcount}.",
                )
            )
    if s.high_risk > b.high_risk:
        out.append(ScenarioWarning(level="warning", text=f"High-risk people rise from {b.high_risk} to {s.high_risk}."))
    if s.end_headcount < b.end_headcount * 0.9:
        out.append(
            ScenarioWarning(
                level="info",
                text=f"Headcount ends {b.end_headcount - s.end_headcount:.0f} below the baseline: check the work can "
                f"still be done (capacity {s.capacity_hours_end:,.0f} h vs {b.capacity_hours_end:,.0f} h a month).",
            )
        )
    return out


# the 1-2 sentence "so what" at the top
def _summary(months: int, cost_delta: float, exits_avoided: float, money: float, net: float, b: ScenarioMetrics, s: ScenarioMetrics) -> str:
    if abs(cost_delta) < 1 and abs(exits_avoided) < MIN_EXITS_SHOWN and abs(s.end_headcount - b.end_headcount) < 0.05:
        return "No changes yet: this is the baseline forecast."
    parts = [
        f"Over the next {months} months this scenario costs {_money(abs(cost_delta))} "
        f"{'more' if cost_delta >= 0 else 'less'} than the baseline"
    ]
    if abs(exits_avoided) >= MIN_EXITS_SHOWN:
        verb = "avoids" if exits_avoided > 0 else "adds"
        parts.append(f" and {verb} about {abs(exits_avoided):.1f} exits ({_money(abs(money))} replacement cost)")
    text = "".join(parts) + "."
    if abs(exits_avoided) >= MIN_EXITS_SHOWN:
        text += f" Net effect: about {_money(abs(net))} {'saved' if net >= 0 else 'extra cost'}."
    delta_hc = s.end_headcount - b.end_headcount
    text += f" Headcount ends at {s.end_headcount:.0f} ({delta_hc:+.0f} vs baseline)."
    return text


# Saved scenarios


def _from_legacy(raw: dict, world: _World) -> ScenarioParams:
    # old seed format -> new format, so it still opens
    code = raw.get("target_department")
    dept = next((d for d in world.ctx.departments if d.dept.code == code), None)
    dept_id = dept.dept.id if dept else None
    hc = dept.hc0 if dept else sum(d.hc0 for d in world.ctx.departments)
    params = ScenarioParams(months=12)
    growth = float(raw.get("headcount_growth_pct") or 0)
    if growth:
        params.recruitment.append(
            RecruitmentChange(department_id=dept_id, extra_hires=round(hc * growth / 100), extra_hires_months=12)
        )
    raise_pct = float(raw.get("salary_adjustment_pct") or 0)
    if raise_pct:
        params.raises.append(RaiseChange(department_id=dept_id, pct=raise_pct, target="all"))
    return params


# db row -> API shape
def _to_out(db: Session, row: SavedScenario, world: _World | None) -> SavedScenarioOut:
    raw = row.parameters_json or {}
    legacy = "headcount_growth_pct" in raw or "salary_adjustment_pct" in raw
    if legacy:
        params = _from_legacy(raw, world) if world else ScenarioParams()
    else:
        params = ScenarioParams.model_validate(raw)
    who = db.get(User, row.created_by_user_id) if row.created_by_user_id else None
    created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
    headline = row.results_json or None
    if headline is not None and "cost_delta" not in headline:
        # old seed results use another shape -> rerun the converted params so the list shows real numbers
        headline = _headline(run(db, params, world=world)) if legacy and world else None
    return SavedScenarioOut(
        id=row.id,
        name=row.name,
        description=row.description,
        params=params,
        created_by=who.email if who else None,
        created_at=created,
        headline=headline,
        converted_from_legacy=legacy,
    )


# Module 4 keeps its weekly allocation demos in this table too -> not what-if scenarios
def _is_allocation(row: SavedScenario) -> bool:
    return "allocation" in (row.parameters_json or {})


# short result saved with it -> shown in the list
def _headline(result: ScenarioResultOut) -> dict:
    return {
        "end_headcount": result.scenario.end_headcount,
        "period_cost": result.scenario.period_cost,
        "cost_delta": result.cost_delta,
        "net_effect": result.net_effect,
        "months": result.months,
        "run_at": datetime.now(timezone.utc).isoformat(),
    }


# find 1 saved scenario, or 404
def _get(db: Session, scenario_id: int) -> SavedScenario:
    row = db.get(SavedScenario, scenario_id)
    if row is None or row.is_workforce_allocation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found.")
    return row


# all saved, newest first
def list_saved(db: Session) -> list[SavedScenarioOut]:
    rows = [
        row for row in db.scalars(
            select(SavedScenario).order_by(SavedScenario.created_at.desc(), SavedScenario.id.desc())
        )
        if not row.is_workforce_allocation
    ]
    world = _World.load(db) if any("headcount_growth_pct" in (r.parameters_json or {}) for r in rows) else None
    return [_to_out(db, r, world) for r in rows]


def get_saved(db: Session, scenario_id: int) -> SavedScenarioOut:
    row = _get(db, scenario_id)
    legacy = "headcount_growth_pct" in (row.parameters_json or {})
    return _to_out(db, row, _World.load(db) if legacy else None)


# save new / update -> runs it first (checks inputs)
def save(db: Session, user: User, payload: ScenarioIn, scenario_id: int | None = None) -> SavedScenarioOut:
    name = payload.name.strip()
    if not name:
        raise _bad("Give the scenario a name.")
    if len(name) > 140:
        raise _bad("Scenario names can be at most 140 characters.")
    world = _World.load(db)
    result = run(db, payload.params, world=world)  # check + get the headline
    row = _get(db, scenario_id) if scenario_id else SavedScenario(created_by_user_id=user.id)
    row.name = name
    row.description = (payload.description or "").strip() or None
    row.parameters_json = payload.params.model_dump()
    row.results_json = _headline(result)
    if scenario_id is None:
        db.add(row)
    db.commit()
    db.refresh(row)
    return _to_out(db, row, world)


# copy -> "name (copy)"
def duplicate(db: Session, user: User, scenario_id: int) -> SavedScenarioOut:
    src = get_saved(db, scenario_id)
    return save(db, user, ScenarioIn(name=f"{src.name} (copy)"[:140], description=src.description, params=src.params))


def delete(db: Session, scenario_id: int) -> None:
    db.delete(_get(db, scenario_id))
    db.commit()


# run up to 4 saved ones -> side by side
def compare(db: Session, ids: list[int]) -> CompareOut:
    unique = list(dict.fromkeys(ids))
    if not 1 <= len(unique) <= MAX_COMPARE:
        raise _bad(f"Pick between 1 and {MAX_COMPARE} scenarios to compare.")
    world = _World.load(db)
    saved = [_to_out(db, _get(db, i), world) for i in unique]
    months = max(s.params.months for s in saved)
    items = []
    for s in saved:
        params = s.params.model_copy(update={"months": months})
        items.append(CompareItem(id=s.id, name=s.name, result=run(db, params, world=world)))
    return CompareOut(months=months, baseline=items[0].result.baseline, scenarios=items)


# Break-even finder


# try 0%, 1%, 2%... raise
# -> smallest one that makes dept high risk = 0
def break_even(db: Session, payload: BreakEvenIn) -> BreakEvenOut:
    if not 1 <= payload.max_pct <= 50:
        raise _bad("Search up to between 1% and 50%.")
    world = _World.load(db)
    if payload.department_id not in world.dept_names:
        raise _bad(f"Unknown department id {payload.department_id}.")
    members = [(p, f) for p, f in world.current if f.department_id == payload.department_id]
    steps: list[BreakEvenStep] = []
    smallest = None
    for pct in range(0, payload.max_pct + 1):
        factor = 1 + pct / 100
        high = 0
        for _p, f in members:
            pay = f.pay_vs_role
            targeted = pay is not None and (payload.target == "all" or pay < UNDERPAID_BELOW)
            g = replace(f, pay_vs_role=pay * factor) if targeted else f
            high += world.scorer.score(g) > HIGH_THRESHOLD
        steps.append(BreakEvenStep(pct=pct, high_risk=high))
        if high == 0:
            smallest = pct
            break
    name = world.dept_names[payload.department_id]
    who = "underpaid people" if payload.target == "underpaid" else "everyone (above market)"
    if steps[0].high_risk == 0:
        msg = f"{name} has no high-risk people today."
    elif smallest is not None:
        msg = f"A {smallest}% raise for {who} in {name} brings its high-risk count from {steps[0].high_risk} to 0."
    else:
        msg = (
            f"Even {payload.max_pct}% for {who} leaves {steps[-1].high_risk} high-risk people in {name}: "
            "pay is not their main driver (see tenure and rating in Attrition Risk)."
        )
    return BreakEvenOut(
        department=name,
        target=payload.target,
        high_risk_now=steps[0].high_risk,
        smallest_pct=smallest,
        steps=steps,
        message=msg,
    )
