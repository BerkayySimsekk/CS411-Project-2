"""
3.2.1 HR Analytics Dashboard.

Reads Core HR and Talent tables (read-only) and returns aggregates for one period
and, optionally, one department. Nothing here returns employee names or ids.

Definitions used throughout:
- Headcount on a day: employees whose latest HIRE/REHIRE/TERMINATION event on or
  before that day is a hire. Events come from `job_history`, so a rehire does not
  erase an earlier exit. ONBOARDING and ON_LEAVE employees count as employed.
- Department on a day: the department of the employee's latest job_history row
  on or before that day, so transfers and exits are counted where they happened.
- Turnover: exits in the period / average month-end headcount in the period.
- Absence rate: unplanned absence days (ABSENT attendance + approved SICK/UNPAID
  leave, weekdays only) / scheduled weekdays (month-end headcount x weekdays).
- Labor cost: gross pay + employer benefit cost from non-draft payroll records.
"""

from __future__ import annotations

import calendar
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import CandidateStage, EmploymentStatus, LeaveStatus, LeaveType
from app.modules.analytics.schemas import (
    DashboardOut,
    DashboardPeriod,
    DepartmentRef,
    DepartmentRow,
    ExitReasonOut,
    FunnelStage,
    KpiOut,
    MonthPoint,
    RecruitmentOut,
)
from app.modules.core_hr.models import (
    AttendanceLog,
    Department,
    Employee,
    JobHistory,
    LeaveRequest,
    PayrollRecord,
)
from app.modules.talent.models import Candidate, JobRequisition, PerformanceReview

ALLOWED_MONTHS = (3, 6, 12, 24)

_HIRE_KINDS = {"HIRE", "REHIRE"}
_EXIT_KIND = "TERMINATION"
_UNPLANNED_LEAVE = {LeaveType.SICK.value, LeaveType.UNPAID.value}
_INVOLUNTARY_WORDS = ("performance", "dismiss", "misconduct", "layoff", "redundan", "for cause")
_AUTOMATED_NOTE = "automated history record"

_FUNNEL = [
    (CandidateStage.APPLIED.value, "Applied"),
    (CandidateStage.SCREENING.value, "Screening"),
    (CandidateStage.INTERVIEW.value, "Interview"),
    (CandidateStage.OFFER.value, "Offer"),
    (CandidateStage.HIRED.value, "Hired"),
]
_STAGE_RANK = {stage: i for i, (stage, _label) in enumerate(_FUNNEL)}


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------


def _add_months(first_of_month: date, delta: int) -> date:
    idx = first_of_month.year * 12 + (first_of_month.month - 1) + delta
    return date(idx // 12, idx % 12 + 1, 1)


def _month_last_day(first_of_month: date) -> date:
    return first_of_month.replace(day=calendar.monthrange(first_of_month.year, first_of_month.month)[1])


def _weekdays(start: date, end: date) -> int:
    if end < start:
        return 0
    days = (end - start).days + 1
    full_weeks, rest = divmod(days, 7)
    count = full_weeks * 5
    for i in range(rest):
        if (start + timedelta(days=full_weeks * 7 + i)).weekday() < 5:
            count += 1
    return count


@dataclass(frozen=True)
class _Window:
    start: date
    end: date

    def months(self) -> list[date]:
        out: list[date] = []
        cur = self.start.replace(day=1)
        while cur <= self.end:
            out.append(cur)
            cur = _add_months(cur, 1)
        return out

    def month_end(self, first_of_month: date) -> date:
        return min(_month_last_day(first_of_month), self.end)

    def contains(self, day: date | None) -> bool:
        return day is not None and self.start <= day <= self.end


# ---------------------------------------------------------------------------
# Employee timelines
# ---------------------------------------------------------------------------


@dataclass
class _Event:
    day: date
    kind: str
    department_id: int
    notes: str | None


@dataclass
class _Person:
    employee: Employee
    events: list[_Event] = field(default_factory=list)

    def employed_on(self, day: date) -> bool:
        employed = False
        for ev in self.events:
            if ev.day > day:
                break
            if ev.kind in _HIRE_KINDS:
                employed = True
            elif ev.kind == _EXIT_KIND:
                employed = False
        return employed

    def department_on(self, day: date) -> int | None:
        dept: int | None = None
        for ev in self.events:
            if ev.day > day:
                break
            dept = ev.department_id
        return dept


def _build_people(db: Session) -> list[_Person]:
    employees = db.scalars(select(Employee)).unique().all()
    people = {emp.id: _Person(employee=emp) for emp in employees}
    rows = db.scalars(select(JobHistory).order_by(JobHistory.effective_date, JobHistory.id)).all()
    for row in rows:
        person = people.get(row.employee_id)
        if person is not None:
            person.events.append(_Event(row.effective_date, row.change_type, row.department_id, row.notes))

    for person in people.values():
        emp = person.employee
        kinds = {ev.kind for ev in person.events}
        # Fallbacks for records created outside the normal Core HR flow.
        if not kinds & _HIRE_KINDS:
            first_dept = person.events[0].department_id if person.events else emp.department_id
            person.events.insert(0, _Event(emp.hire_date, "HIRE", first_dept, None))
        if (
            emp.status == EmploymentStatus.TERMINATED.value
            and emp.termination_date is not None
            and not any(ev.kind == _EXIT_KIND and ev.day == emp.termination_date for ev in person.events)
        ):
            person.events.append(_Event(emp.termination_date, _EXIT_KIND, emp.department_id, None))
        person.events.sort(key=lambda ev: ev.day)  # stable: keeps job_history id order within a day
    return list(people.values())


def _pretty_reason(raw: str) -> str:
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", raw.strip())
    return spaced[:1].upper() + spaced[1:].lower() if spaced else spaced


def _exit_reason(person: _Person, event: _Event) -> str:
    emp = person.employee
    if (
        emp.status == EmploymentStatus.TERMINATED.value
        and emp.termination_date == event.day
        and emp.termination_reason
    ):
        return _pretty_reason(emp.termination_reason)
    if event.notes and not event.notes.lower().startswith(_AUTOMATED_NOTE):
        return _pretty_reason(event.notes)
    return "Not recorded"


def _reason_category(reason: str) -> str:
    low = reason.lower()
    if low == "not recorded":
        return "unknown"
    if any(word in low for word in _INVOLUNTARY_WORDS):
        return "involuntary"
    return "voluntary"


# ---------------------------------------------------------------------------
# Data snapshot (loaded once per request; tables are small)
# ---------------------------------------------------------------------------


@dataclass
class _Snapshot:
    today: date
    departments: list[Department]
    people: list[_Person]
    by_employee: dict[int, _Person]
    payroll: list[PayrollRecord]
    attendance_absent: list[AttendanceLog]
    unplanned_leave: list[LeaveRequest]
    reviews: list[PerformanceReview]
    requisitions: list[JobRequisition]
    candidates: list[Candidate]


def _load(db: Session, today: date) -> _Snapshot:
    people = _build_people(db)
    return _Snapshot(
        today=today,
        departments=list(db.scalars(select(Department).order_by(Department.name)).all()),
        people=people,
        by_employee={p.employee.id: p for p in people},
        payroll=list(db.scalars(select(PayrollRecord).where(PayrollRecord.status != "DRAFT")).all()),
        attendance_absent=list(
            db.scalars(select(AttendanceLog).where(AttendanceLog.status == "ABSENT")).all()
        ),
        unplanned_leave=list(
            db.scalars(
                select(LeaveRequest).where(
                    LeaveRequest.status == LeaveStatus.APPROVED.value,
                    LeaveRequest.leave_type.in_(_UNPLANNED_LEAVE),
                )
            ).all()
        ),
        reviews=list(db.scalars(select(PerformanceReview)).all()),
        requisitions=list(db.scalars(select(JobRequisition)).all()),
        candidates=list(db.scalars(select(Candidate)).all()),
    )


# ---------------------------------------------------------------------------
# Metrics for one (window, department) slice
# ---------------------------------------------------------------------------


class _Slice:
    def __init__(self, snap: _Snapshot, dept_id: int | None):
        self.snap = snap
        self.dept_id = dept_id

    def _in_dept(self, person: _Person, day: date) -> bool:
        return self.dept_id is None or person.department_on(day) == self.dept_id

    def headcount(self, day: date) -> int:
        return sum(1 for p in self.snap.people if p.employed_on(day) and self._in_dept(p, day))

    def events(self, window: _Window, kinds: set[str]) -> list[tuple[_Person, _Event]]:
        out = []
        for p in self.snap.people:
            for ev in p.events:
                if ev.kind in kinds and window.contains(ev.day):
                    if self.dept_id is None or ev.department_id == self.dept_id:
                        out.append((p, ev))
        return out

    def avg_headcount(self, window: _Window) -> float:
        points = [self.headcount(window.month_end(m)) for m in window.months()]
        return sum(points) / len(points) if points else 0.0

    def turnover_pct(self, window: _Window) -> float | None:
        avg = self.avg_headcount(window)
        if avg <= 0:
            return None
        return 100.0 * len(self.events(window, {_EXIT_KIND})) / avg

    def absence_rate_pct(self, window: _Window) -> float | None:
        scheduled = 0
        for m in window.months():
            seg_start = max(m, window.start)
            seg_end = window.month_end(m)
            scheduled += self.headcount(seg_end) * _weekdays(seg_start, seg_end)
        if scheduled <= 0:
            return None
        absent = 0
        for log in self.snap.attendance_absent:
            person = self.snap.by_employee.get(log.employee_id)
            if person and window.contains(log.work_date) and log.work_date.weekday() < 5:
                if self._in_dept(person, log.work_date):
                    absent += 1
        for leave in self.snap.unplanned_leave:
            person = self.snap.by_employee.get(leave.employee_id)
            if person is None:
                continue
            ov_start, ov_end = max(leave.start_date, window.start), min(leave.end_date, window.end)
            if ov_start <= ov_end and self._in_dept(person, ov_start):
                absent += _weekdays(ov_start, ov_end)
        return 100.0 * absent / scheduled

    def labor_cost_by_month(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for rec in self.snap.payroll:
            person = self.snap.by_employee.get(rec.employee_id)
            if person is None:
                continue
            try:
                first = date(int(rec.pay_period[:4]), int(rec.pay_period[5:7]), 1)
            except (ValueError, IndexError):
                continue
            if not self._in_dept(person, min(_month_last_day(first), self.snap.today)):
                continue
            gross = rec.gross_pay if rec.gross_pay is not None else rec.base_pay + rec.overtime_pay + rec.bonus
            totals[rec.pay_period] = totals.get(rec.pay_period, 0.0) + gross + rec.employer_benefit_cost
        return totals

    def latest_labor_cost(self, window: _Window) -> tuple[str | None, float | None, str | None, float | None]:
        """(latest month in window, its cost, the month before it with data, that cost)."""
        costs = self.labor_cost_by_month()
        first_key, last_key = window.start.strftime("%Y-%m"), window.end.strftime("%Y-%m")
        in_window = sorted(k for k in costs if first_key <= k <= last_key)
        if not in_window:
            return None, None, None, None
        latest = in_window[-1]
        earlier = sorted(k for k in costs if k < latest)
        prev = earlier[-1] if earlier else None
        return latest, costs[latest], prev, (costs[prev] if prev else None)

    def rating(self, review_period: str, as_of: date) -> float | None:
        scores = []
        for r in self.snap.reviews:
            if r.review_period != review_period:
                continue
            person = self.snap.by_employee.get(r.employee_id)
            if person and person.employed_on(as_of) and self._in_dept(person, as_of):
                scores.append(r.performance_score)
        return sum(scores) / len(scores) if scores else None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _round(value: float | None, digits: int = 1) -> float | None:
    return None if value is None else round(value, digits)


def _month_label(yyyy_mm: str) -> str:
    return date(int(yyyy_mm[:4]), int(yyyy_mm[5:7]), 1).strftime("%b %Y")


def build_dashboard(
    db: Session, months: int = 12, department_id: int | None = None, today: date | None = None
) -> DashboardOut:
    today = today or date.today()
    months = months if months in ALLOWED_MONTHS else 12
    current_first = today.replace(day=1)
    start = _add_months(current_first, -(months - 1))
    window = _Window(start, today)
    prev_window = _Window(_add_months(start, -months), start - timedelta(days=1))

    snap = _load(db, today)
    dept = next((d for d in snap.departments if d.id == department_id), None)
    sl = _Slice(snap, dept.id if dept else None)
    span = f"{months} mo"
    prev_label = f"vs previous {span}"

    # --- KPIs -------------------------------------------------------------
    hc_now = sl.headcount(today)
    hc_start = sl.headcount(start - timedelta(days=1))
    hires = sl.events(window, _HIRE_KINDS)
    exits = sl.events(window, {_EXIT_KIND})
    prev_hires = sl.events(prev_window, _HIRE_KINDS)

    cost_month, cost, cost_prev_month, cost_prev = sl.latest_labor_cost(window)

    review_periods = sorted({r.review_period for r in snap.reviews})
    rating_now = sl.rating(review_periods[-1], today) if review_periods else None
    rating_prev = (
        sl.rating(review_periods[-2], today) if len(review_periods) >= 2 else None
    )

    kpis = [
        KpiOut(
            key="headcount",
            label="Headcount",
            value=hc_now,
            unit="count",
            previous=hc_start,
            comparison_label=f"vs {start.strftime('%b %Y')} start",
            higher_is="neutral",
            hint="Includes onboarding and on-leave employees",
        ),
        KpiOut(
            key="turnover",
            label=f"Turnover, {span}",
            value=_round(sl.turnover_pct(window)),
            unit="percent",
            previous=_round(sl.turnover_pct(prev_window)),
            comparison_label=prev_label,
            higher_is="bad",
            hint=f"{len(exits)} exits / avg month-end headcount",
        ),
        KpiOut(
            key="hires",
            label=f"New hires, {span}",
            value=len(hires),
            unit="count",
            previous=len(prev_hires),
            comparison_label=prev_label,
            higher_is="neutral",
        ),
        KpiOut(
            key="absence",
            label=f"Absence rate, {span}",
            value=_round(sl.absence_rate_pct(window), 2),
            unit="percent",
            previous=_round(sl.absence_rate_pct(prev_window), 2),
            comparison_label=prev_label,
            higher_is="bad",
            hint="Unplanned: absent days + approved sick/unpaid leave",
        ),
        KpiOut(
            key="labor_cost",
            label="Monthly labor cost",
            value=_round(cost, 0),
            unit="currency",
            previous=_round(cost_prev, 0),
            comparison_label=f"vs {_month_label(cost_prev_month)}" if cost_prev_month else "No earlier payroll",
            higher_is="neutral",
            hint=f"Payroll {_month_label(cost_month)}: gross pay + employer benefits"
            if cost_month
            else "No payroll run in this period",
        ),
        KpiOut(
            key="rating",
            label="Avg performance rating",
            value=_round(rating_now, 2),
            unit="score",
            previous=_round(rating_prev, 2),
            comparison_label=f"vs {review_periods[-2]}" if len(review_periods) >= 2 else "No earlier review cycle",
            higher_is="good",
            hint=f"Review cycle {review_periods[-1]}, current staff, scale 1-5" if review_periods else None,
        ),
    ]

    # --- Monthly trend ----------------------------------------------------
    costs = sl.labor_cost_by_month()
    monthly: list[MonthPoint] = []
    for m in window.months():
        key = m.strftime("%Y-%m")
        mwin = _Window(m, window.month_end(m))
        monthly.append(
            MonthPoint(
                month=key,
                headcount=sl.headcount(mwin.end),
                hires=len(sl.events(mwin, _HIRE_KINDS)),
                exits=len(sl.events(mwin, {_EXIT_KIND})),
                labor_cost=_round(costs.get(key), 0),
            )
        )

    # --- Exit reasons -----------------------------------------------------
    reason_counts: dict[str, int] = {}
    for person, ev in exits:
        reason = _exit_reason(person, ev)
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
    exit_reasons = sorted(
        (ExitReasonOut(reason=r, category=_reason_category(r), count=n) for r, n in reason_counts.items()),
        key=lambda x: (-x.count, x.reason),
    )

    # --- Recruitment --------------------------------------------------------
    reqs = [r for r in snap.requisitions if dept is None or r.department_id == dept.id]
    req_ids = {r.id for r in reqs}
    applicants = [c for c in snap.candidates if c.requisition_id in req_ids and window.contains(c.applied_date)]
    funnel = [
        FunnelStage(
            stage=stage,
            label=label,
            # Reached this stage or a later one. Rejected candidates have no stage
            # history, so they only count as Applied.
            count=sum(1 for c in applicants if _STAGE_RANK.get(c.stage, -1) >= rank or rank == 0),
        )
        for rank, (stage, label) in enumerate(_FUNNEL)
    ]
    hired = [
        c
        for c in snap.candidates
        if c.requisition_id in req_ids and window.contains(c.hired_date) and c.applied_date
    ]
    closed = [r for r in reqs if window.contains(r.closed_date)]
    recruitment = RecruitmentOut(
        open_requisitions=sum(1 for r in reqs if r.status == "OPEN"),
        applicants=len(applicants),
        funnel=funnel,
        hires_measured=len(hired),
        avg_time_to_hire_days=_round(
            sum((c.hired_date - c.applied_date).days for c in hired) / len(hired) if hired else None
        ),
        requisitions_closed=len(closed),
        avg_time_to_fill_days=_round(
            sum((r.closed_date - r.opened_date).days for r in closed) / len(closed) if closed else None
        ),
    )

    # --- Department table (always all departments, so rows can be clicked) --
    def _row(dept_id: int | None, code: str, name: str) -> DepartmentRow:
        ds = _Slice(snap, dept_id)
        _m, d_cost, _pm, _pc = ds.latest_labor_cost(window)
        return DepartmentRow(
            department_id=dept_id or 0,
            code=code,
            name=name,
            headcount=ds.headcount(today),
            hires=len(ds.events(window, _HIRE_KINDS)),
            exits=len(ds.events(window, {_EXIT_KIND})),
            turnover_pct=_round(ds.turnover_pct(window)),
            absence_rate_pct=_round(ds.absence_rate_pct(window), 2),
            monthly_labor_cost=_round(d_cost, 0),
            avg_rating=_round(ds.rating(review_periods[-1], today), 2) if review_periods else None,
        )

    rows = [_row(d.id, d.code, d.name) for d in snap.departments]
    company_row = _row(None, "ALL", "All departments")

    # --- Data caveats shown under the page -----------------------------------
    notes: list[str] = []
    if len(costs) < len(monthly):
        notes.append(
            f"Payroll exists for {len(costs)} month(s); labor cost is blank for months without a payroll run."
        )
    if len(review_periods) < 2:
        notes.append("Only one review cycle exists, so the rating has no earlier cycle to compare with.")
    if recruitment.hires_measured < 3:
        notes.append(
            f"Time to hire is based on {recruitment.hires_measured} hire(s) in this period; treat it as indicative."
        )

    return DashboardOut(
        period=DashboardPeriod(
            months=months,
            start=window.start,
            end=window.end,
            previous_start=prev_window.start,
            previous_end=prev_window.end,
        ),
        department=DepartmentRef(id=dept.id, code=dept.code, name=dept.name) if dept else None,
        departments=[DepartmentRef(id=d.id, code=d.code, name=d.name) for d in snap.departments],
        kpis=kpis,
        monthly=monthly,
        exit_reasons=exit_reasons,
        recruitment=recruitment,
        department_rows=rows,
        company_row=company_row,
        notes=notes,
    )


def dashboard_csv(dashboard: DashboardOut) -> str:
    """Flatten the dashboard into one CSV with a section column. Aggregates only."""
    buf = io.StringIO()
    w = csv.writer(buf)
    scope = dashboard.department.name if dashboard.department else "All departments"
    w.writerow(["section", "item", "value", "previous", "detail"])
    w.writerow(["period", "range", f"{dashboard.period.start} to {dashboard.period.end}", "", scope])
    for k in dashboard.kpis:
        w.writerow(["kpi", k.label, _csv(k.value), _csv(k.previous), k.comparison_label])
    for m in dashboard.monthly:
        w.writerow(["monthly_headcount", m.month, m.headcount, "", ""])
        w.writerow(["monthly_hires", m.month, m.hires, "", ""])
        w.writerow(["monthly_exits", m.month, m.exits, "", ""])
        w.writerow(["monthly_labor_cost", m.month, _csv(m.labor_cost), "", ""])
    for r in dashboard.exit_reasons:
        w.writerow(["exit_reason", r.reason, r.count, "", r.category])
    rec = dashboard.recruitment
    for f in rec.funnel:
        w.writerow(["recruitment_funnel", f.label, f.count, "", ""])
    w.writerow(["recruitment", "Open requisitions", rec.open_requisitions, "", ""])
    w.writerow(["recruitment", "Avg time to hire (days)", _csv(rec.avg_time_to_hire_days), "", f"{rec.hires_measured} hires"])
    w.writerow(["recruitment", "Avg time to fill (days)", _csv(rec.avg_time_to_fill_days), "", f"{rec.requisitions_closed} closed"])
    w.writerow([])
    w.writerow(["department", "headcount", "hires", "exits", "turnover_pct", "absence_rate_pct", "monthly_labor_cost", "avg_rating"])
    for d in [*dashboard.department_rows, dashboard.company_row]:
        w.writerow([
            d.name, d.headcount, d.hires, d.exits, _csv(d.turnover_pct),
            _csv(d.absence_rate_pct), _csv(d.monthly_labor_cost), _csv(d.avg_rating),
        ])
    return buf.getvalue()


def _csv(value: float | int | None) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)
