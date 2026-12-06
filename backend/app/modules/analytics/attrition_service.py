"""
3.2.3 -> who may leave, why, what HR can do

steps
1. 1 row per person
   - left by own choice -> 1
   - still here -> 0
   - fired (PerformanceSeparation) -> left out, they didn't choose
2. data "as of" a date
   - leavers -> their last day
   - stayers -> today
   -> never use info from after that date (no cheating)
3. train -> attrition_ml.py, check with 5 groups
4. save the model -> score everyone still here
   -> each score + the top reasons

overtime, absence, unused leave, no promotion
-> not in the model (no old data / backwards result)
-> shown as warning signs instead

score -> only helps HR, never does anything by itself
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from statistics import mean, pstdev

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LeaveStatus, LeaveType
from app.modules.analytics.attrition_ml import (
    LogisticModel,
    fit_logistic,
    precision_recall,
    roc_auc,
    stratified_folds,
)
from app.modules.analytics.dashboard_service import (
    _EXIT_KIND,
    _HIRE_KINDS,
    _build_people,
    _exit_reason,
    _Person,
    _reason_category,
)
from app.modules.analytics.models import AttritionModelRun
from app.modules.analytics.schemas import (
    AttritionOverviewOut,
    DepartmentRisk,
    DepartmentRiskSummaryOut,
    FeatureValue,
    LevelCounts,
    ModelFeatureOut,
    ModelInfoOut,
    RiskDetailOut,
    RiskReason,
    RiskRow,
    ThresholdMetric,
    WarningSignal,
)
from app.modules.auth.models import User
from app.modules.core_hr.models import (
    AttendanceLog,
    Department,
    Employee,
    JobHistory,
    LeaveRequest,
    Position,
)
from app.modules.talent.models import PerformanceReview

# shown on the page
DISCLAIMER = "Predictions support HR decisions. They do not replace them."

# above 0.6 -> high, 0.3-0.6 -> medium, below -> low
HIGH_THRESHOLD = 0.6
MEDIUM_THRESHOLD = 0.3
FOLDS = 5  # 5 groups for checking
L2 = 1.0  # keeps weights small
REASON_MIN_IMPACT = 0.2  # smaller push -> not worth showing
MAX_REASONS = 3  # top 3 reasons per person

# warning sign rules (not in the score)
OVERTIME_WINDOW_DAYS = 30  # last 30 days
OVERTIME_HOURS_PER_DAY = 2.0  # 2h+ a day -> too much
NO_PROMOTION_YEARS = 3.0  # 3+ years same level
ABSENCE_WINDOW_DAYS = 90
ABSENCE_DAYS = 5  # 5+ days off in 90 days
UNUSED_LEAVE_DAYS = 20.0  # more than a year's holiday unused

# what the model looks at (+ department)
NUMERIC_FEATURES = {
    "tenure_years": "Years at the company",
    "pay_vs_role": "Pay vs middle of role's pay range",
    "performance": "Performance rating",
}


# Load data


# 1 job_history row -> salary + role on that day
@dataclass
class _History:
    day: date
    salary: float
    position_id: int


# everything read from the db, once per request
@dataclass
class _Data:
    today: date
    people: list[_Person]
    by_id: dict[int, _Person]
    history: dict[int, list[_History]]
    positions: dict[int, Position]
    departments: dict[int, Department]
    reviews: dict[int, list[tuple[date, float]]]  # person -> (review end date, score)
    attendance: dict[int, list[AttendanceLog]]
    unplanned_leave: dict[int, list[LeaveRequest]]


def _review_period_end(period: str) -> date | None:
    # "2026-H1" -> 30 Jun 2026, "2026-H2" -> 31 Dec, "2026-Q3" -> 30 Sep
    try:
        year = int(period[:4])
    except ValueError:
        return None
    rest = period[4:].lstrip("-").upper()
    if rest == "H1":
        return date(year, 6, 30)
    if rest in ("H2", ""):
        return date(year, 12, 31)
    if rest.startswith("Q") and rest[1:].isdigit() and 1 <= int(rest[1:]) <= 4:
        q = int(rest[1:])
        return (date(year, 3 * q, 1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    return None


# read all tables once -> put in _Data
def _load(db: Session, today: date) -> _Data:
    people = _build_people(db)
    history: dict[int, list[_History]] = {}
    for row in db.scalars(select(JobHistory).order_by(JobHistory.effective_date, JobHistory.id)).all():
        history.setdefault(row.employee_id, []).append(
            _History(row.effective_date, row.base_salary, row.position_id)
        )
    reviews: dict[int, list[tuple[date, float]]] = {}
    for r in db.scalars(select(PerformanceReview)).all():
        end = _review_period_end(r.review_period)
        if end is not None:
            reviews.setdefault(r.employee_id, []).append((end, r.performance_score))
    attendance: dict[int, list[AttendanceLog]] = {}
    since = today - timedelta(days=max(OVERTIME_WINDOW_DAYS, ABSENCE_WINDOW_DAYS))
    for log in db.scalars(select(AttendanceLog).where(AttendanceLog.work_date >= since)).all():
        attendance.setdefault(log.employee_id, []).append(log)
    leave: dict[int, list[LeaveRequest]] = {}
    for lr in db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.status == LeaveStatus.APPROVED.value,
            LeaveRequest.leave_type.in_([LeaveType.SICK.value, LeaveType.UNPAID.value]),
        )
    ).all():
        leave.setdefault(lr.employee_id, []).append(lr)
    return _Data(
        today=today,
        people=people,
        by_id={p.employee.id: p for p in people},
        history=history,
        positions={p.id: p for p in db.scalars(select(Position)).all()},
        departments={d.id: d for d in db.scalars(select(Department)).all()},
        reviews=reviews,
        attendance=attendance,
        unplanned_leave=leave,
    )


# What the model sees, on a date


# last event of that type, on or before the date
def _last_event(person: _Person, kinds: set[str], as_of: date):
    found = None
    for ev in person.events:
        if ev.day > as_of:
            break
        if ev.kind in kinds:
            found = ev
    return found


# salary + role on that date (not today's!)
def _salary_position(data: _Data, person: _Person, as_of: date) -> tuple[float, Position | None]:
    salary, position_id = person.employee.base_salary, person.employee.position_id
    for h in data.history.get(person.employee.id, []):
        if h.day > as_of:
            break
        salary, position_id = h.salary, h.position_id
    return salary, data.positions.get(position_id)


# what the model sees for 1 person on 1 date
@dataclass
class _Features:
    as_of: date
    tenure_years: float
    pay_vs_role: float | None
    performance: float | None
    department_id: int | None
    years_since_promotion: float  # only for warning signs


# build the features for 1 person on 1 date
# - tenure -> years since joined
# - pay_vs_role -> salary / middle of the role's pay range (1.0 = middle, 0.9 = 10% under)
# - rating -> only reviews that ENDED before the date
# - dept -> dept on that date
def features_as_of(data: _Data, person: _Person, as_of: date) -> _Features:
    hire = _last_event(person, _HIRE_KINDS, as_of)
    hire_day = hire.day if hire else person.employee.hire_date
    promo = _last_event(person, {"PROMOTION"}, as_of)
    salary, position = _salary_position(data, person, as_of)
    pay_vs_role = None
    if position and position.max_salary > 0:
        pay_vs_role = salary / ((position.min_salary + position.max_salary) / 2.0)
    ratings = [score for end, score in data.reviews.get(person.employee.id, []) if end <= as_of]
    performance = None
    if ratings:
        latest_end = max(end for end, _s in data.reviews[person.employee.id] if end <= as_of)
        performance = next(s for end, s in data.reviews[person.employee.id] if end == latest_end)
    return _Features(
        as_of=as_of,
        tenure_years=max(0.0, (as_of - hire_day).days / 365.25),
        pay_vs_role=pay_vs_role,
        performance=performance,
        department_id=person.department_on(as_of),
        years_since_promotion=max(0.0, (as_of - (promo.day if promo else hire_day)).days / 365.25),
    )


# 1 training row -> person + 1 (left) or 0 (stayed) + features
@dataclass
class TrainingRow:
    employee_id: int
    label: int
    features: _Features


@dataclass
class TrainingSet:
    rows: list[TrainingRow]
    excluded_ids: list[int]


# make the training rows
# last event = exit -> fired? skip. else -> leaver (features on last day)
# still here -> stayer (features today)
def build_training_set(data: _Data) -> TrainingSet:
    rows: list[TrainingRow] = []
    excluded: list[int] = []
    for person in data.people:
        last = _last_event(person, _HIRE_KINDS | {_EXIT_KIND}, data.today)
        if last is None:
            continue
        if last.kind == _EXIT_KIND:
            if _reason_category(_exit_reason(person, last)) == "involuntary":
                excluded.append(person.employee.id)
                continue
            rows.append(TrainingRow(person.employee.id, 1, features_as_of(data, person, last.day)))
        else:
            rows.append(TrainingRow(person.employee.id, 0, features_as_of(data, person, data.today)))
    return TrainingSet(rows, excluded)


# Turn features into numbers for the model


# features -> list of numbers the model can use
# - missing value -> fill with the average
# - dept -> 1 column per dept (1 = yes, 0 = no)
# - then scale -> 0 = average, 1 = one "step" above
#   -> so years and % can be compared fairly
@dataclass
class Encoder:
    names: list[str]  # number features, then dept:<id>
    means: list[float]
    stds: list[float]
    impute: dict[str, float]

    # learn the averages + spreads from the training rows
    @classmethod
    def fit(cls, feats: list[_Features], department_ids: list[int]) -> "Encoder":
        impute = {}
        for key in NUMERIC_FEATURES:
            vals = [getattr(f, key) for f in feats if getattr(f, key) is not None]
            impute[key] = mean(vals) if vals else 0.0
        names = list(NUMERIC_FEATURES) + [f"dept:{d}" for d in sorted(department_ids)]
        enc = cls(names, [], [], impute)
        raw = [enc.raw(f) for f in feats]
        enc.means = [mean(col) for col in zip(*raw)]
        enc.stds = [pstdev(col) or 1.0 for col in zip(*raw)]
        return enc

    # features -> plain numbers (no scaling yet)
    def raw(self, f: _Features) -> list[float]:
        out = []
        for name in self.names:
            if name.startswith("dept:"):
                out.append(1.0 if f.department_id == int(name[5:]) else 0.0)
            else:
                v = getattr(f, name)
                out.append(self.impute[name] if v is None else float(v))
        return out

    # numbers -> scaled (value - avg) / spread
    def transform(self, f: _Features) -> list[float]:
        return [(v - m) / s for v, m, s in zip(self.raw(f), self.means, self.stds)]

    # save / load -> stored with the model in the db
    def to_json(self) -> dict:
        return {"names": self.names, "means": self.means, "stds": self.stds, "impute": self.impute}

    @classmethod
    def from_json(cls, d: dict) -> "Encoder":
        return cls(d["names"], d["means"], d["stds"], d["impute"])


# Train


# train + check + save (Retrain button)
def train_model(db: Session, user: User | None = None, today: date | None = None) -> AttritionModelRun:
    data = _load(db, today or date.today())
    ts = build_training_set(data)
    y = [r.label for r in ts.rows]
    n_leavers = sum(y)
    if n_leavers < FOLDS or len(y) - n_leavers < FOLDS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Not enough history to train: {n_leavers} voluntary leavers, {len(y) - n_leavers} stayers.",
        )
    feats = [r.features for r in ts.rows]
    dept_ids = sorted({f.department_id for f in feats if f.department_id is not None})

    # check: train on 4 groups -> score the 5th, x5
    # the scaling is also learned from the 4 only -> fair test
    oof = [0.0] * len(y)
    fold_aucs: list[float] = []
    for fold in stratified_folds(y, FOLDS):
        held = set(fold)
        train_idx = [i for i in range(len(y)) if i not in held]
        enc = Encoder.fit([feats[i] for i in train_idx], dept_ids)
        model = fit_logistic([enc.transform(feats[i]) for i in train_idx], [y[i] for i in train_idx], l2=L2)
        for i in fold:
            oof[i] = model.predict_proba(enc.transform(feats[i]))
        auc = roc_auc([y[i] for i in fold], [oof[i] for i in fold])
        if auc is not None:
            fold_aucs.append(round(auc, 3))

    thresholds = []
    for t in (0.5, HIGH_THRESHOLD):
        p, r = precision_recall(y, oof, t)
        thresholds.append(
            {
                "threshold": t,
                "precision": None if p is None else round(p, 3),
                "recall": None if r is None else round(r, 3),
                "flagged": sum(1 for s in oof if s >= t),
            }
        )
    overall_auc = roc_auc(y, oof)

    # final model -> trained on all rows
    enc = Encoder.fit(feats, dept_ids)
    model = fit_logistic([enc.transform(f) for f in feats], y, l2=L2)

    run = AttritionModelRun(
        trained_at=datetime.now(timezone.utc),
        trained_by_user_id=user.id if user else None,
        n_samples=len(y),
        n_leavers=n_leavers,
        n_excluded=len(ts.excluded_ids),
        roc_auc=None if overall_auc is None else round(overall_auc, 3),
        model_json={
            "encoder": enc.to_json(),
            "weights": model.weights,
            "intercept": model.intercept,
            "as_of": data.today.isoformat(),
        },
        metrics_json={
            "folds": FOLDS,
            "fold_aucs": fold_aucs,
            "thresholds": thresholds,
            "excluded_ids": ts.excluded_ids,
            "training_ids": [r.employee_id for r in ts.rows],
        },
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


# newest saved model. none yet -> train one now
def latest_model(db: Session, user: User | None = None) -> AttritionModelRun:
    run = db.scalars(select(AttritionModelRun).order_by(AttritionModelRun.id.desc()).limit(1)).first()
    return run or train_model(db, user)


# Scores + reasons


def _utc(dt: datetime) -> datetime:
    # SQLite forgets the time zone -> add UTC back
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# score -> HIGH / MEDIUM / LOW
def _level(score: float) -> str:
    if score > HIGH_THRESHOLD:
        return "HIGH"
    if score >= MEDIUM_THRESHOLD:
        return "MEDIUM"
    return "LOW"


# saved model + fresh data -> scores for people
@dataclass
class _Scorer:
    run: AttritionModelRun
    encoder: Encoder
    model: LogisticModel
    data: _Data

    # load the saved model from the db
    @classmethod
    def build(cls, db: Session, run: AttritionModelRun, today: date | None = None) -> "_Scorer":
        mj = run.model_json
        return cls(
            run=run,
            encoder=Encoder.from_json(mj["encoder"]),
            model=LogisticModel(weights=list(mj["weights"]), intercept=float(mj["intercept"])),
            data=_load(db, today or date.today()),
        )

    def score(self, f: _Features) -> float:
        # round here -> shown score + level always match
        return round(self.model.predict_proba(self.encoder.transform(f)), 3)

    def contributions(self, f: _Features) -> dict[str, float]:
        # how much each feature pushes the score up / down
        # = weight x (how far from average)
        # all dept columns -> added up as 1 "department" push
        z = self.encoder.transform(f)
        groups: dict[str, float] = {}
        for name, w, v in zip(self.encoder.names, self.model.weights, z):
            key = "department" if name.startswith("dept:") else name
            groups[key] = groups.get(key, 0.0) + w * v
        return groups

    # top 3 biggest "up" pushes -> reasons
    def reasons(self, f: _Features) -> list[RiskReason]:
        contrib = self.contributions(f)
        out: list[RiskReason] = []
        for key, impact in sorted(contrib.items(), key=lambda kv: -kv[1]):
            if impact < REASON_MIN_IMPACT or len(out) >= MAX_REASONS:
                break
            label, action = self._explain(key, f)
            out.append(RiskReason(key=key, label=label, action=action, impact=round(impact, 2)))
        return out

    # push -> sentence + action
    # ex. pay -> "Paid 8% below the middle..." -> "Salary review"
    def _explain(self, key: str, f: _Features) -> tuple[str, str]:
        avg = self.encoder.impute
        if key == "tenure_years":
            if f.tenure_years < avg["tenure_years"]:
                return (
                    f"Short time at the company ({f.tenure_years:.1f} years)",
                    "Early check-in: onboarding support, buddy and first career goals",
                )
            return (f"Long time at the company ({f.tenure_years:.1f} years)", "Career talk about the next step")
        if key == "pay_vs_role" and f.pay_vs_role is not None:
            diff = (1.0 - f.pay_vs_role) * 100
            if diff > 0:
                return (f"Paid {diff:.0f}% below the middle of the role's pay range", "Salary review")
            return (f"Paid {-diff:.0f}% above the middle of the role's pay range", "Check role scope matches pay")
        if key == "performance":
            if f.performance is None:
                return ("No performance review yet", "Hold a first performance conversation")
            if f.performance < avg["performance"]:
                return (f"Low performance rating ({f.performance:.1f} / 5)", "Coaching and clear goals with the manager")
            return (
                f"High performance rating ({f.performance:.1f} / 5): attractive to other employers",
                "Recognition and a growth plan",
            )
        dept = self.data.departments.get(f.department_id or -1)
        name = dept.name if dept else "their department"
        return (f"Works in {name}, where more people left", "Review team workload and management")

    # warning signs (simple rules, not the model)
    # overtime, no promotion, absence, unused holiday
    def signals(self, person: _Person, f: _Features) -> list[WarningSignal]:
        out: list[WarningSignal] = []
        today = self.data.today
        logs = [
            log
            for log in self.data.attendance.get(person.employee.id, [])
            if log.work_date > today - timedelta(days=OVERTIME_WINDOW_DAYS)
        ]
        if logs:
            ot = sum(log.overtime_hours for log in logs) / len(logs)
            if ot >= OVERTIME_HOURS_PER_DAY:
                out.append(
                    WarningSignal(
                        key="overtime",
                        label=f"High overtime: {ot:.1f} h per day over {len(logs)} recent workdays",
                        action="Reduce workload or rebalance tasks",
                    )
                )
        if f.years_since_promotion >= NO_PROMOTION_YEARS:
            out.append(
                WarningSignal(
                    key="no_promotion",
                    label=f"No promotion for {f.years_since_promotion:.1f} years",
                    action="Career development talk",
                )
            )
        since = today - timedelta(days=ABSENCE_WINDOW_DAYS)
        absent = sum(
            1
            for log in self.data.attendance.get(person.employee.id, [])
            if log.status == "ABSENT" and log.work_date >= since
        )
        for lr in self.data.unplanned_leave.get(person.employee.id, []):
            start, end = max(lr.start_date, since), min(lr.end_date, today)
            if start <= end:
                absent += sum(1 for i in range((end - start).days + 1) if (start + timedelta(days=i)).weekday() < 5)
        if absent >= ABSENCE_DAYS:
            out.append(
                WarningSignal(
                    key="absence",
                    label=f"{absent} unplanned absence days in the last {ABSENCE_WINDOW_DAYS} days",
                    action="Wellbeing check-in",
                )
            )
        if person.employee.annual_leave_balance > UNUSED_LEAVE_DAYS:
            out.append(
                WarningSignal(
                    key="unused_leave",
                    label=f"{person.employee.annual_leave_balance:.0f} days of annual leave unused (more than a year's allowance)",
                    action="Encourage time off",
                )
            )
        return out

    # everyone working today + their features today
    def current(self) -> list[tuple[_Person, _Features]]:
        today = self.data.today
        return [(p, features_as_of(self.data, p, today)) for p in self.data.people if p.employed_on(today)]

    # 1 line of the risk table
    def row(self, person: _Person, f: _Features) -> RiskRow:
        emp = person.employee
        score = self.score(f)
        level = _level(score)
        dept = self.data.departments.get(f.department_id or -1)
        _salary, position = _salary_position(self.data, person, self.data.today)
        return RiskRow(
            employee_id=emp.id,
            employee_code=emp.employee_code,
            full_name=f"{emp.first_name} {emp.last_name}",
            department_id=f.department_id,
            department_name=dept.name if dept else "—",
            position_title=position.title if position else "—",
            score=score,
            level=level,
            # low risk -> no reasons needed
            reasons=[] if level == "LOW" else self.reasons(f),
            signals=self.signals(person, f),
        )


# how many high / medium / low
def _counts(levels: list[str]) -> LevelCounts:
    return LevelCounts(
        high=levels.count("HIGH"),
        medium=levels.count("MEDIUM"),
        low=levels.count("LOW"),
    )


# weight -> easy sentence, ex. "Lower pay -> higher risk"
def _effect_text(key: str, weight: float, dept_name: str | None = None) -> str:
    up = weight > 0
    if key == "tenure_years":
        return "Longer time at the company → higher risk" if up else "Shorter time at the company → higher risk"
    if key == "pay_vs_role":
        return "Higher pay in role range → higher risk" if up else "Lower pay in role range → higher risk"
    if key == "performance":
        return "Higher rating → higher risk" if up else "Lower rating → higher risk"
    return f"Working in {dept_name} → {'higher' if up else 'lower'} risk"


# everything for the "About the model" box
def model_info(db: Session, run: AttritionModelRun) -> ModelInfoOut:
    enc = Encoder.from_json(run.model_json["encoder"])
    weights = run.model_json["weights"]
    departments = {d.id: d for d in db.scalars(select(Department)).all()}
    trainer = db.get(User, run.trained_by_user_id) if run.trained_by_user_id else None

    features: list[ModelFeatureOut] = []
    for name, w in zip(enc.names, weights):
        if name.startswith("dept:"):
            d = departments.get(int(name[5:]))
            dname = d.name if d else name
            features.append(ModelFeatureOut(key=name, label=f"Department: {dname}", weight=round(w, 3), effect=_effect_text(name, w, dname)))
        else:
            features.append(ModelFeatureOut(key=name, label=NUMERIC_FEATURES[name], weight=round(w, 3), effect=_effect_text(name, w)))
    features.sort(key=lambda x: -abs(x.weight))

    metrics = run.metrics_json
    n_stayers = run.n_samples - run.n_leavers
    return ModelInfoOut(
        id=run.id,
        trained_at=_utc(run.trained_at),
        trained_by=trainer.email if trainer else "Automatic (first use)",
        n_samples=run.n_samples,
        n_leavers=run.n_leavers,
        n_stayers=n_stayers,
        n_excluded=run.n_excluded,
        excluded_reason="Performance separations: the company ended employment, the employee did not choose to leave.",
        folds=metrics.get("folds", FOLDS),
        roc_auc=run.roc_auc,
        roc_auc_folds=metrics.get("fold_aucs", []),
        at_thresholds=[ThresholdMetric(**t) for t in metrics.get("thresholds", [])],
        features=features,
        not_in_model=[
            "Overtime, absence and unused leave: recorded only for current employees, so there is no value "
            "at the leaving date of past leavers. Shown as warning signals instead.",
            "Time since last promotion: in this data it moves almost exactly with tenure and the model learned "
            "a backwards effect. Shown as a warning signal (no promotion for 3+ years) instead.",
            "Gender, age and nationality are never used.",
        ],
        caveats=[
            f"Only {run.n_leavers} voluntary leavers: metrics can move a lot with a few people.",
            "Balanced class weights make scores higher than the real chance of leaving; read them as a ranking.",
            "Performance ratings only count from review cycles that ended before the date being scored.",
            "Pay is compared with the middle of the employee's role pay range, not the department average, "
            "so seniors are not compared with juniors.",
        ],
    )


def _scorer_for(db: Session, user: User | None) -> _Scorer:
    return _Scorer.build(db, latest_model(db, user))


# GET /attrition (HR) -> cards, chart, table
def overview(db: Session, user: User) -> AttritionOverviewOut:
    scorer = _scorer_for(db, user)
    rows = sorted((scorer.row(p, f) for p, f in scorer.current()), key=lambda r: -r.score)
    by_dept: dict[int, list[str]] = {}
    for r in rows:
        if r.department_id is not None:
            by_dept.setdefault(r.department_id, []).append(r.level)
    departments = [
        DepartmentRisk(
            department_id=d.id,
            code=d.code,
            name=d.name,
            headcount=len(by_dept.get(d.id, [])),
            counts=_counts(by_dept.get(d.id, [])),
        )
        for d in sorted(scorer.data.departments.values(), key=lambda d: d.name)
    ]
    return AttritionOverviewOut(
        model=model_info(db, scorer.run),
        counts=_counts([r.level for r in rows]),
        departments=departments,
        employees=rows,
        disclaimer=DISCLAIMER,
    )


# GET /attrition/employees/{id} (HR) -> side panel
def employee_detail(db: Session, user: User, employee_id: int) -> RiskDetailOut:
    scorer = _scorer_for(db, user)
    person = scorer.data.by_id.get(employee_id)
    if person is None or not person.employed_on(scorer.data.today):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No current employee with this id.")
    f = features_as_of(scorer.data, person, scorer.data.today)
    current = [cf for _p, cf in scorer.current()]

    def avg(key: str) -> float | None:
        vals = [getattr(cf, key) for cf in current if getattr(cf, key) is not None]
        return mean(vals) if vals else None

    def fmt(v: float | None, kind: str) -> str:
        if v is None:
            return "—"
        if kind == "years":
            return f"{v:.1f} years"
        if kind == "ratio":
            return f"{v * 100:.0f}% of mid-range"
        return f"{v:.1f} / 5"

    features = [
        FeatureValue(label="Years at the company", value=fmt(f.tenure_years, "years"), company_average=fmt(avg("tenure_years"), "years")),
        FeatureValue(label="Pay vs role pay range", value=fmt(f.pay_vs_role, "ratio"), company_average=fmt(avg("pay_vs_role"), "ratio")),
        FeatureValue(label="Performance rating", value=fmt(f.performance, "score"), company_average=fmt(avg("performance"), "score")),
        FeatureValue(
            label="Years since last promotion (signal only)",
            value=fmt(f.years_since_promotion, "years"),
            company_average=fmt(avg("years_since_promotion"), "years"),
        ),
    ]
    return RiskDetailOut(
        employee=scorer.row(person, f),
        features=features,
        model_trained_at=_utc(scorer.run.trained_at),
        disclaimer=DISCLAIMER,
    )


# GET /attrition/my-department (managers)
# -> only counts for their dept, no names, no scores
def manager_summary(db: Session, user: User) -> DepartmentRiskSummaryOut:
    scorer = _scorer_for(db, None)
    dept_id = None
    if user.employee_id:
        me = scorer.data.by_id.get(user.employee_id)
        dept_id = me.department_on(scorer.data.today) if me else None
        if dept_id is None:
            emp = db.get(Employee, user.employee_id)
            dept_id = emp.department_id if emp else None
    dept = scorer.data.departments.get(dept_id or -1)
    summary = None
    if dept:
        levels = [
            _level(scorer.score(f))
            for _p, f in scorer.current()
            if f.department_id == dept.id
        ]
        summary = DepartmentRisk(
            department_id=dept.id, code=dept.code, name=dept.name, headcount=len(levels), counts=_counts(levels)
        )
    return DepartmentRiskSummaryOut(
        department=summary, model_trained_at=_utc(scorer.run.trained_at), disclaimer=DISCLAIMER
    )
