"""
3.2.2 Workforce Planning & Forecasting.

Formula, per department d, month by month (fractions kept, rounded only for display):

    headcount[t] = headcount[t-1] + hires_d - exit_rate_d * headcount[t-1]

- hires_d: average hires per month in the last LOOKBACK_MONTHS complete months.
- exit_rate_d = company_rate * risk_multiplier_d
    company_rate      = exits / month-start headcount over the lookback (history = HOW MANY)
    risk_multiplier_d = department's average attrition score / company average
                        (3.2.3 model = WHERE). The multipliers are weighted so that,
                        at the start, department exits add up to company_rate * headcount.
- The company forecast is the sum of the department forecasts, so they always add up.
- Uncertainty band: exit rate AND hiring rate +/- UNCERTAINTY
  (low = more exits and fewer hires, high = fewer exits and more hires).
- Capacity = headcount x (contract hours per month - leave allowance hours per month).
  Attendance history is one week long, so it is not used.
- Cost = headcount x current average monthly cost per employee x (1 + raise %).
  Payroll has only a few months, so the cost base is current salaries + employer benefits.

Targets (HR objectives) per department:
    growth needed  = target - current headcount
    replacement    = expected exits on the way to the target
    hires needed   = growth + replacement
The constant monthly hiring h that reaches the target in T months solves
    target = hc0 * (1-r)^T + h * (1 - (1-r)^T) / r
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import Role
from app.modules.analytics.attrition_service import _Scorer, latest_model
from app.modules.analytics.dashboard_service import (
    _EXIT_KIND,
    _HIRE_KINDS,
    _add_months,
    _load as _load_snapshot,
    _month_last_day,
    _Slice,
    _Snapshot,
    _Window,
)
from app.modules.analytics.models import WorkforceTarget
from app.modules.analytics.schemas import (
    BacktestOut,
    BacktestPoint,
    DepartmentPlan,
    DepartmentRef,
    ForecastPoint,
    HistoryPoint,
    PlanAssumptions,
    PlanCards,
    TargetIn,
    TargetOut,
    WorkforcePlanOut,
)
from app.modules.auth.models import User
from app.modules.core_hr.models import (
    BenefitPlan,
    Department,
    Employee,
    EmployeeBenefit,
    EmploymentContract,
    PayrollRecord,
)
from app.modules.talent.models import Candidate

ALLOWED_HORIZONS = (6, 12)
HISTORY_MONTHS = 24
LOOKBACK_MONTHS = 12
BACKTEST_MONTHS = 6
UNCERTAINTY = 0.30
LEAVE_DAYS_PER_YEAR = 20.0  # Core HR default annual leave allowance
DEFAULT_WEEKLY_HOURS = 40.0
DEFAULT_TIME_TO_HIRE_DAYS = 30.0
MIN_HIRES_FOR_TIME_TO_HIRE = 3


# ---------------------------------------------------------------------------
# Pure forecasting maths (unit-tested directly)
# ---------------------------------------------------------------------------


def project(
    hc0: float, hires_per_month: float | list[float], exit_rate: float, months: int
) -> list[tuple[float, float]]:
    """[(headcount at month end, exits in month)] for months 1..n.

    `hires_per_month` is one number for every month, or one number per month
    (used by 3.2.5 scenarios for freezes and one-off hiring pushes).
    """
    hires = hires_per_month if isinstance(hires_per_month, list) else [hires_per_month] * months
    out = []
    hc = hc0
    for i in range(months):
        exits = exit_rate * hc
        hc = hc + hires[i] - exits
        out.append((hc, exits))
    return out


@dataclass(frozen=True)
class HiringPlan:
    hires_per_month: float
    growth: int
    replacement: int
    hires_needed: int


def hiring_plan(hc0: float, target: float, exit_rate: float, months: int) -> HiringPlan:
    """Constant monthly hiring that reaches `target` after `months` months."""
    months = max(1, months)
    keep = (1.0 - exit_rate) ** months
    if exit_rate > 0:
        h = (target - hc0 * keep) * exit_rate / (1.0 - keep)
    else:
        h = (target - hc0) / months
    h = max(0.0, h)
    growth = target - hc0
    if h > 0:
        replacement = h * months - growth  # exits along the planned path
    else:
        replacement = hc0 * (1.0 - keep)  # shrinking through attrition only
    hires_needed = max(0, round(growth + replacement)) if h > 0 else 0
    growth_hires = max(0, round(growth))
    return HiringPlan(
        hires_per_month=h,
        growth=min(growth_hires, hires_needed),
        replacement=hires_needed - min(growth_hires, hires_needed),
        hires_needed=hires_needed,
    )


def linear_trend(values: list[float], ahead: int) -> tuple[list[float], list[float]]:
    """Least-squares line through `values`; returns (fitted, next `ahead` points)."""
    n = len(values)
    if n == 0:
        return [], [0.0] * ahead
    xs = list(range(n))
    mx, my = sum(xs) / n, sum(values) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, values)) / sxx if sxx else 0.0
    icpt = my - slope * mx
    return [icpt + slope * x for x in xs], [icpt + slope * (n + i) for i in range(ahead)]


def band(
    hc0: float, hires_per_month: float | list[float], exit_rate: float, months: int
) -> dict[str, list[tuple[float, float]]]:
    """Expected, low and high projections. Low <= expected <= high for every month."""
    u = UNCERTAINTY
    hires = hires_per_month if isinstance(hires_per_month, list) else [hires_per_month] * months
    return {
        "mid": project(hc0, hires, exit_rate, months),
        "low": project(hc0, [h * (1 - u) for h in hires], min(0.5, exit_rate * (1 + u)), months),
        "high": project(hc0, [h * (1 + u) for h in hires], exit_rate * (1 - u), months),
    }


def mape(actual: list[float], forecast: list[float]) -> float:
    pairs = [(a, f) for a, f in zip(actual, forecast) if a]
    return 100.0 * sum(abs(f - a) / a for a, f in pairs) / len(pairs) if pairs else 0.0


# ---------------------------------------------------------------------------
# Inputs from Core HR / Talent / 3.2.3 (read-only)
# ---------------------------------------------------------------------------


def _months_between(first: date, later: date) -> int:
    return (later.year - first.year) * 12 + (later.month - first.month)


@dataclass
class _DeptInputs:
    dept: Department
    hc0: int
    hires_per_month: float
    risk_multiplier: float
    exit_rate: float
    cost_per_employee: float
    weekly_hours: float
    target: WorkforceTarget | None
    raise_pct: float
    budget: float | None
    budget_source: str


@dataclass
class _Context:
    snap: _Snapshot
    as_of: date  # last day of the last complete month
    first_forecast_month: date
    company_rate: float
    departments: list[_DeptInputs] = field(default_factory=list)


def _lookback(as_of: date, months: int = LOOKBACK_MONTHS) -> _Window:
    end_first = as_of.replace(day=1)
    return _Window(_add_months(end_first, -(months - 1)), as_of)


def _rate(sl: _Slice, window: _Window) -> float:
    exits = len(sl.events(window, {_EXIT_KIND}))
    exposure = sum(sl.headcount(m - timedelta(days=1)) for m in window.months())
    return exits / exposure if exposure else 0.0


def _risk_multipliers(db: Session, snap: _Snapshot) -> dict[int, float]:
    scorer = _Scorer.build(db, latest_model(db), today=snap.today)
    scores: dict[int, list[float]] = {}
    for _person, f in scorer.current():
        if f.department_id is not None:
            scores.setdefault(f.department_id, []).append(scorer.score(f))
    all_scores = [s for v in scores.values() for s in v]
    avg_all = sum(all_scores) / len(all_scores) if all_scores else 0.0
    if avg_all <= 0:
        return {}
    return {d: (sum(v) / len(v)) / avg_all for d, v in scores.items() if v}


@dataclass(frozen=True)
class PersonCost:
    salary_monthly: float  # annual contract salary / 12
    benefits_monthly: float  # employer benefit cost
    weekly_hours: float

    @property
    def total(self) -> float:
        return self.salary_monthly + self.benefits_monthly


def person_costs(db: Session, snap: _Snapshot) -> dict[int, PersonCost]:
    """Monthly cost and contract hours for every current employee (also used by 3.2.5)."""
    contracts = {
        c.employee_id: c
        for c in db.scalars(select(EmploymentContract).where(EmploymentContract.status == "ACTIVE")).all()
    }
    benefits: dict[int, float] = {}
    rows = db.execute(
        select(EmployeeBenefit.employee_id, BenefitPlan.employer_monthly_cost)
        .join(BenefitPlan, BenefitPlan.id == EmployeeBenefit.benefit_plan_id)
        .where(EmployeeBenefit.status == "ACTIVE")
    ).all()
    for emp_id, cost in rows:
        benefits[emp_id] = benefits.get(emp_id, 0.0) + cost
    out: dict[int, PersonCost] = {}
    for p in snap.people:
        if not p.employed_on(snap.today):
            continue
        c = contracts.get(p.employee.id)
        salary = c.annual_salary if c else p.employee.base_salary
        out[p.employee.id] = PersonCost(
            salary_monthly=salary / 12.0,
            benefits_monthly=benefits.get(p.employee.id, 0.0),
            weekly_hours=c.weekly_hours if c else DEFAULT_WEEKLY_HOURS,
        )
    return out


def _cost_and_hours(db: Session, snap: _Snapshot) -> tuple[dict[int, float], dict[int, float]]:
    """Current average monthly cost (salary/12 + employer benefits) and contract hours, per department."""
    costs = person_costs(db, snap)
    cost: dict[int, list[float]] = {}
    hours: dict[int, list[float]] = {}
    for p in snap.people:
        pc = costs.get(p.employee.id)
        d = p.department_on(snap.today)
        if pc is None or d is None:
            continue
        cost.setdefault(d, []).append(pc.total)
        hours.setdefault(d, []).append(pc.weekly_hours)
    avg = lambda v: sum(v) / len(v) if v else 0.0  # noqa: E731
    return {d: avg(v) for d, v in cost.items()}, {d: avg(v) for d, v in hours.items()}


def _context(db: Session, today: date) -> _Context:
    snap = _load_snapshot(db, today)
    as_of = today.replace(day=1) - timedelta(days=1)
    lookback = _lookback(as_of)
    company_rate = _rate(_Slice(snap, None), lookback)
    multipliers = _risk_multipliers(db, snap)
    costs, hours = _cost_and_hours(db, snap)
    targets = {t.department_id: t for t in db.scalars(select(WorkforceTarget)).all()}

    ctx = _Context(snap=snap, as_of=as_of, first_forecast_month=today.replace(day=1), company_rate=company_rate)
    for d in sorted(snap.departments, key=lambda x: x.name):
        sl = _Slice(snap, d.id)
        t = targets.get(d.id)
        m = multipliers.get(d.id, 1.0)
        if t and t.monthly_budget is not None:
            budget, source = t.monthly_budget, "target"
        elif d.annual_budget:
            budget, source = d.annual_budget / 12.0, "core_hr"
        else:
            budget, source = None, "none"
        ctx.departments.append(
            _DeptInputs(
                dept=d,
                hc0=sl.headcount(as_of),
                hires_per_month=len(sl.events(lookback, _HIRE_KINDS)) / LOOKBACK_MONTHS,
                risk_multiplier=m,
                exit_rate=min(0.5, company_rate * m),
                cost_per_employee=costs.get(d.id, 0.0),
                weekly_hours=hours.get(d.id, DEFAULT_WEEKLY_HOURS),
                target=t,
                raise_pct=t.raise_pct if t else 0.0,
                budget=budget,
                budget_source=source,
            )
        )
    return ctx


def _time_to_hire(db: Session) -> tuple[float, str]:
    hired = [
        (c.hired_date - c.applied_date).days
        for c in db.scalars(select(Candidate).where(Candidate.hired_date.is_not(None))).all()
        if c.applied_date and c.hired_date >= c.applied_date
    ]
    if len(hired) >= MIN_HIRES_FOR_TIME_TO_HIRE:
        return sum(hired) / len(hired), f"Average of {len(hired)} hires in recruitment (Talent module)"
    return (
        DEFAULT_TIME_TO_HIRE_DAYS,
        f"Default {DEFAULT_TIME_TO_HIRE_DAYS:.0f} days: only {len(hired)} hire(s) recorded in recruitment so far",
    )


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------


def _target_out(db: Session, t: WorkforceTarget) -> TargetOut:
    who = db.get(User, t.updated_by_user_id) if t.updated_by_user_id else None
    updated = t.updated_at if t.updated_at.tzinfo else t.updated_at.replace(tzinfo=timezone.utc)
    return TargetOut(
        department_id=t.department_id,
        target_headcount=t.target_headcount,
        target_month=t.target_month,
        monthly_budget=t.monthly_budget,
        raise_pct=t.raise_pct,
        updated_at=updated,
        updated_by=who.email if who else None,
    )


def _manager_department(db: Session, user: User, snap: _Snapshot) -> int:
    if user.employee_id:
        person = next((p for p in snap.people if p.employee.id == user.employee_id), None)
        dept = person.department_on(snap.today) if person else None
        if dept is None:
            emp = db.get(Employee, user.employee_id)
            dept = emp.department_id if emp else None
        if dept is not None:
            return dept
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account is not linked to a department.")


def build_plan(
    db: Session,
    user: User,
    months: int = 12,
    department_id: int | None = None,
    today: date | None = None,
) -> WorkforcePlanOut:
    today = today or date.today()
    ctx = _context(db, today)
    is_hr = user.role == Role.HR_ADMIN.value
    if not is_hr:
        own = _manager_department(db, user, ctx.snap)
        if department_id not in (None, own):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Managers can only plan their own department.")
        department_id = own
    visible = [d for d in ctx.departments if is_hr or d.dept.id == department_id]
    scope = [d for d in visible if department_id is None or d.dept.id == department_id]
    if department_id is not None and not scope:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
    scope_ids = {d.dept.id for d in scope}
    scope_dept = scope[0].dept if department_id is not None else None
    tth_days, tth_source = _time_to_hire(db)

    # --- Department projections (expected / low / high) -----------------------
    proj: dict[int, dict[str, list[tuple[float, float]]]] = {}
    for d in visible:
        proj[d.dept.id] = band(d.hc0, d.hires_per_month, d.exit_rate, months)

    # --- Scope series -----------------------------------------------------------
    sl_scope = _Slice(ctx.snap, department_id)
    hist_months = [_add_months(ctx.as_of.replace(day=1), -(HISTORY_MONTHS - 1 - i)) for i in range(HISTORY_MONTHS)]
    history = []
    for m in hist_months:
        w = _Window(m, _month_last_day(m))
        start_hc = sl_scope.headcount(m - timedelta(days=1))
        exits = len(sl_scope.events(w, {_EXIT_KIND}))
        history.append(
            HistoryPoint(
                month=m.strftime("%Y-%m"),
                headcount=sl_scope.headcount(w.end),
                hires=len(sl_scope.events(w, _HIRE_KINDS)),
                exits=exits,
                turnover_pct=round(100.0 * exits / start_hc, 2) if start_hc else None,
            )
        )
    _fit, trend_ahead = linear_trend([h.headcount for h in history[-LOOKBACK_MONTHS:]], months)

    weekly = sum(d.weekly_hours * d.hc0 for d in scope) / max(1, sum(d.hc0 for d in scope)) if scope else DEFAULT_WEEKLY_HOURS
    std_hours = weekly * 52.0 / 12.0
    leave_hours = LEAVE_DAYS_PER_YEAR * (weekly / 5.0) / 12.0
    net_hours = std_hours - leave_hours

    forecast: list[ForecastPoint] = []
    for i in range(months):
        month = _add_months(ctx.first_forecast_month, i)
        hc = sum(proj[d.dept.id]["mid"][i][0] for d in scope)
        lo = sum(proj[d.dept.id]["low"][i][0] for d in scope)
        hi = sum(proj[d.dept.id]["high"][i][0] for d in scope)
        exits = sum(proj[d.dept.id]["mid"][i][1] for d in scope)
        cost = lambda key: sum(  # noqa: E731
            proj[d.dept.id][key][i][0] * d.cost_per_employee * (1 + d.raise_pct / 100.0) for d in scope
        )
        budgets = [d.budget for d in scope]
        forecast.append(
            ForecastPoint(
                month=month.strftime("%Y-%m"),
                headcount=round(hc, 2),
                low=round(lo, 2),
                high=round(hi, 2),
                trend=round(trend_ahead[i], 2),
                hires=round(sum(d.hires_per_month for d in scope), 2),
                exits=round(exits, 2),
                capacity_hours=round(hc * net_hours, 0),
                capacity_low=round(lo * net_hours, 0),
                capacity_high=round(hi * net_hours, 0),
                cost=round(cost("mid"), 0),
                cost_low=round(cost("low"), 0),
                cost_high=round(cost("high"), 0),
                budget=None if any(b is None for b in budgets) or not budgets else round(sum(budgets), 0),
            )
        )

    # --- Department rows ------------------------------------------------------------
    rows: list[DepartmentPlan] = []
    for d in visible:
        p = proj[d.dept.id]
        end_cost = p["mid"][-1][0] * d.cost_per_employee * (1 + d.raise_pct / 100.0)
        row = DepartmentPlan(
            department_id=d.dept.id,
            code=d.dept.code,
            name=d.dept.name,
            current=d.hc0,
            forecast_end=round(p["mid"][-1][0], 1),
            forecast_low=round(p["low"][-1][0], 1),
            forecast_high=round(p["high"][-1][0], 1),
            expected_exits=round(sum(e for _hc, e in p["mid"]), 1),
            risk_multiplier=round(d.risk_multiplier, 2),
            hires_per_month_baseline=round(d.hires_per_month, 2),
            target=_target_out(db, d.target) if d.target else None,
            months_to_target=None,
            growth_hires=None,
            replacement_hires=None,
            hires_needed=None,
            hires_per_month_needed=None,
            shortfall_vs_baseline=None,
            start_recruiting_by=None,
            cost_now=round(d.hc0 * d.cost_per_employee, 0),
            cost_end=round(end_cost, 0),
            budget=None if d.budget is None else round(d.budget, 0),
            budget_source=d.budget_source,  # type: ignore[arg-type]
            over_budget=None if d.budget is None else end_cost > d.budget,
        )
        if d.target:
            t_first = date(int(d.target.target_month[:4]), int(d.target.target_month[5:7]), 1)
            months_to = _months_between(ctx.first_forecast_month, t_first) + 1
            if months_to >= 1:
                plan = hiring_plan(d.hc0, d.target.target_headcount, d.exit_rate, months_to)
                baseline_at_target = project(d.hc0, d.hires_per_month, d.exit_rate, months_to)[-1][0]
                row.months_to_target = months_to
                row.growth_hires = plan.growth
                row.replacement_hires = plan.replacement
                row.hires_needed = plan.hires_needed
                row.hires_per_month_needed = round(plan.hires_per_month, 2)
                row.shortfall_vs_baseline = round(d.target.target_headcount - baseline_at_target, 1)
                if plan.hires_needed > 0:
                    first_join = _month_last_day(ctx.first_forecast_month)
                    row.start_recruiting_by = max(today, first_join - timedelta(days=round(tth_days)))
        rows.append(row)

    scope_rows = [r for r in rows if r.department_id in scope_ids]
    with_target = [r for r in scope_rows if r.hires_needed is not None]
    budget_end = forecast[-1].budget if forecast else None
    cards = PlanCards(
        current_headcount=sum(d.hc0 for d in scope),
        forecast_headcount=forecast[-1].headcount if forecast else 0,
        forecast_low=forecast[-1].low if forecast else 0,
        forecast_high=forecast[-1].high if forecast else 0,
        expected_exits=round(sum(f.exits for f in forecast), 1),
        hires_needed=sum(r.hires_needed or 0 for r in with_target) if with_target else None,
        targets_set=len(with_target),
        cost_end=forecast[-1].cost if forecast else 0,
        budget_end=budget_end,
        over_budget=None if budget_end is None or not forecast else forecast[-1].cost > budget_end,
    )

    # --- Assumptions ---------------------------------------------------------------------
    hc_scope = sum(d.hc0 for d in scope) or 1
    scope_rate = sum(d.exit_rate * d.hc0 for d in scope) / hc_scope
    cost_now = sum(d.hc0 * d.cost_per_employee for d in scope)
    raise_scope = (
        sum(d.hc0 * d.cost_per_employee * d.raise_pct for d in scope) / cost_now if cost_now else 0.0
    )
    payroll_months = db.scalar(select(func.count(func.distinct(PayrollRecord.pay_period)))) or 0
    last_hire = max(
        (ev.day for p in ctx.snap.people for ev in p.events if ev.kind in _HIRE_KINDS and ev.day <= ctx.as_of),
        default=None,
    )
    notes = [
        "History = how many leave: the exit rate comes from the last 12 complete months. "
        "Attrition model (3.2.3) = where: departments with riskier people get a larger share of the exits.",
        "Attendance history covers about one week, so capacity uses contract hours and the "
        f"{LEAVE_DAYS_PER_YEAR:.0f}-day leave allowance, not past attendance.",
        f"Payroll exists for {payroll_months} month(s), so cost uses current salaries plus employer benefit cost.",
        "No seasonality: hires and exits are spread evenly over the months.",
    ]
    if last_hire and _months_between(last_hire, ctx.as_of) >= 2:
        notes.append(
            f"The last recorded hire was on {last_hire.isoformat()}, so the recent months show no hires; "
            "the hiring rate is the 12-month average."
        )

    return WorkforcePlanOut(
        months=months,
        as_of=ctx.as_of,
        department=DepartmentRef(id=scope_dept.id, code=scope_dept.code, name=scope_dept.name) if scope_dept else None,
        departments=[DepartmentRef(id=d.dept.id, code=d.dept.code, name=d.dept.name) for d in visible],
        can_edit_targets=is_hr,
        cards=cards,
        history=history,
        forecast=forecast,
        department_rows=rows,
        assumptions=PlanAssumptions(
            lookback_months=LOOKBACK_MONTHS,
            monthly_turnover_pct=round(scope_rate * 100, 3),
            annual_turnover_pct=round((1 - (1 - scope_rate) ** 12) * 100, 1),
            hires_per_month=round(sum(d.hires_per_month for d in scope), 2),
            uncertainty_pct=UNCERTAINTY * 100,
            raise_pct=round(raise_scope, 2),
            standard_hours_per_month=round(std_hours, 1),
            leave_hours_per_month=round(leave_hours, 1),
            avg_monthly_cost_per_employee=round(cost_now / hc_scope, 0),
            payroll_months_available=payroll_months,
            time_to_hire_days=round(tth_days, 1),
            time_to_hire_source=tth_source,
            notes=notes,
        ),
        backtest=_backtest(ctx.snap, department_id, ctx.as_of),
    )


def _backtest(snap: _Snapshot, department_id: int | None, as_of: date) -> BacktestOut | None:
    """Hide the last BACKTEST_MONTHS months, forecast them from older data, compare."""
    sl = _Slice(snap, department_id)
    cutoff = _month_last_day(_add_months(as_of.replace(day=1), -BACKTEST_MONTHS))
    lookback = _lookback(cutoff)
    hc0 = sl.headcount(cutoff)
    if hc0 == 0:
        return None
    rate = _rate(sl, lookback)
    hires = len(sl.events(lookback, _HIRE_KINDS)) / LOOKBACK_MONTHS
    fc = band(hc0, hires, rate, BACKTEST_MONTHS)
    past = [sl.headcount(_month_last_day(m)) for m in lookback.months()]
    _fit, trend = linear_trend(past, BACKTEST_MONTHS)
    points = []
    for i in range(BACKTEST_MONTHS):
        m = _add_months(cutoff.replace(day=1), i + 1)
        points.append(
            BacktestPoint(
                month=m.strftime("%Y-%m"),
                actual=sl.headcount(_month_last_day(m)),
                forecast=round(fc["mid"][i][0], 2),
                low=round(fc["low"][i][0], 2),
                high=round(fc["high"][i][0], 2),
                trend=round(trend[i], 2),
            )
        )
    actual = [float(p.actual) for p in points]
    err = mape(actual, [p.forecast for p in points])
    final = abs(points[-1].forecast - points[-1].actual) / points[-1].actual * 100 if points[-1].actual else 0.0
    return BacktestOut(
        months=BACKTEST_MONTHS,
        cutoff_month=cutoff.strftime("%Y-%m"),
        points=points,
        mape_pct=round(err, 1),
        final_error_pct=round(final, 1),
        trend_mape_pct=round(mape(actual, [p.trend for p in points]), 1),
        months_within_band=sum(1 for p in points if p.low - 0.5 <= p.actual <= p.high + 0.5),
        note=(
            "Uses the same formula with the rate observed before the cutoff. The department split from the "
            "attrition model is not used here, because that model was trained on data that includes these months."
        ),
    )


# ---------------------------------------------------------------------------
# Targets (HR only)
# ---------------------------------------------------------------------------


def save_target(db: Session, user: User, department_id: int, payload: TargetIn) -> TargetOut:
    if db.get(Department, department_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
    first = date.today().replace(day=1)
    target_first = date(int(payload.target_month[:4]), int(payload.target_month[5:7]), 1)
    if not 0 <= _months_between(first, target_first) <= 35:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target month must be between this month and 3 years ahead.",
        )
    t = db.scalars(select(WorkforceTarget).where(WorkforceTarget.department_id == department_id)).first()
    if t is None:
        t = WorkforceTarget(department_id=department_id)
        db.add(t)
    t.target_headcount = payload.target_headcount
    t.target_month = payload.target_month
    t.monthly_budget = payload.monthly_budget
    t.raise_pct = payload.raise_pct
    t.updated_by_user_id = user.id
    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    return _target_out(db, t)


def delete_target(db: Session, department_id: int) -> None:
    t = db.scalars(select(WorkforceTarget).where(WorkforceTarget.department_id == department_id)).first()
    if t is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No target for this department.")
    db.delete(t)
    db.commit()
