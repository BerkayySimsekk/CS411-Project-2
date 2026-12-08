"""
3.2.4 -> what skills we have, what's missing, who fits which job

reads (only reading):
- Ilayda -> skills, skills per role (+ level 1-5), skills per person (+ level 1-5)
- Berkay -> roles, depts
- 3.2.3 -> risk level (HR only)

1. clean names -> "python", "Python 3" -> "Python"
2. match % (person <-> role)
   -> like Ilayda's CV match + 2 extras:
   - must-have skill -> counts x2, nice-to-have -> x1
   - lower level -> part points (level 2 of 4 -> half)
   nice-to-have not in the data -> skills half the dept uses
3. gap = seats that need it - people who have it
4. only 1 person has a skill -> warning
   + that person may leave (high risk) -> red warning
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import Role
from app.modules.analytics.dashboard_service import _build_people, _Person
from app.modules.analytics.schemas import (
    DepartmentRef,
    ExpertiseRiskOut,
    HeatCell,
    HeatRow,
    LearnItem,
    MatchOut,
    MissingSkill,
    OpenJobMatch,
    PersonRef,
    PersonSkill,
    PersonSkillsOut,
    RoleFit,
    RoleMatchesOut,
    RoleMatchRow,
    RoleRef,
    SingleExpertOut,
    SkillGapOut,
    SkillsOverviewOut,
)
from app.modules.auth.models import User
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.talent.models import (
    EmployeeSkill,
    JobRequisition,
    PositionSkill,
    Skill,
    TrainingCourse,
    TrainingCourseSkill,
)

REQUIRED_WEIGHT = 2.0  # must-have -> x2
NICE_WEIGHT = 1.0  # nice-to-have -> x1
NICE_TO_HAVE_SHARE = 0.5  # half the dept uses it -> nice-to-have
NICE_TO_HAVE_LEVEL = 3
DEFAULT_REQUIRED_LEVEL = 3
EXPERT_LEVEL = 4  # 4-5 -> expert
STRONG_MATCH = 80.0  # 80%+ -> strong match
TOP_MATCHES = 5
LEARN_FROM_SCORE = 50.0  # under 50% -> role too far, no learning tips
# role levels -> only same level or higher (no step down)
LEVEL_RANK = {"JUNIOR": 0, "MID": 1, "SENIOR": 2, "MGR": 3, "EXEC": 4}


# 1. Clean skill names

STANDARD_SKILLS: dict[str, tuple[str, list[str]]] = {
    # real name: (group, other spellings)
    "Python": ("Technical", ["py", "python programming"]),
    "TypeScript & React": ("Technical", ["typescript", "react", "reactjs", "react js", "ts", "typescript and react"]),
    "SQL & Data Modeling": ("Technical", ["sql", "data modeling", "data modelling", "postgresql", "postgres", "mysql"]),
    "System Architecture": ("Technical", ["architecture", "system design", "software architecture"]),
    "Cloud & DevOps": ("Technical", ["cloud", "devops", "aws", "azure", "gcp", "kubernetes", "k8s", "docker"]),
    "Product Strategy": ("Product", ["product management", "product strategy and roadmap", "roadmapping"]),
    "UX & Prototyping": ("Product", ["ux", "ui ux", "ux design", "prototyping", "figma"]),
    "Enterprise Sales": ("Commercial", ["sales", "b2b sales", "enterprise selling"]),
    "Negotiation": ("Commercial", ["negotiation skills", "negotiating"]),
    "People Leadership": ("Leadership", ["leadership", "people management", "team leadership", "team management"]),
    "Stakeholder Communication": ("Leadership", ["communication", "stakeholder management"]),
    "Project Execution": ("Operations", ["project management", "pmp", "delivery management"]),
    "Financial Modeling": ("Finance", ["financial modelling", "fp a", "fp&a", "financial analysis"]),
    "HR Compliance & Payroll": ("HR", ["payroll", "hr compliance", "labor law"]),
    "Talent Sourcing": ("HR", ["recruiting", "recruitment", "sourcing", "talent acquisition"]),
    "People Analytics": ("HR", ["hr analytics", "workforce analytics"]),
}


# name -> simple key: small letters, no symbols, no version
# ex. "Python 3.11" -> "python", "TypeScript & React" -> "typescript and react"
def _key(name: str) -> str:
    k = name.lower().replace("&", " and ")
    k = re.sub(r"[^a-z0-9+#]+", " ", k).strip()
    k = re.sub(r"(?<=[a-z])\s*\d+(\s\d+)*$", "", k).strip()  # drop the version number
    return re.sub(r"\s+", " ", k)


# every spelling -> real name (1 lookup table)
_ALIASES: dict[str, str] = {}
for _canon, (_cat, _aliases) in STANDARD_SKILLS.items():
    _ALIASES[_key(_canon)] = _canon
    for _a in _aliases:
        _ALIASES[_key(_a)] = _canon


def canonical_skill(name: str) -> str:
    # any spelling -> real name
    # unknown skill -> keep it, just tidy
    k = _key(name)
    if k in _ALIASES:
        return _ALIASES[k]
    return " ".join(w.capitalize() if w.islower() else w for w in name.strip().split()) or name


# skill -> group (Technical, HR, ...)
def skill_category(name: str, fallback: str | None = None) -> str:
    entry = STANDARD_SKILLS.get(canonical_skill(name))
    return entry[0] if entry else (fallback or "Other")


# 2. Match + 3. gaps (tested on their own)


# match % for 1 person + 1 role
# each skill -> level they have / level needed (max 1)
# must-have x2, nice x1 -> add up -> %
# also -> list of missing skills (must-have first)
def match_score(required: dict[str, int], nice: dict[str, int], have: dict[str, int]) -> MatchOut:
    total = 0.0
    earned = 0.0
    missing: list[MissingSkill] = []
    for kind, skills, weight in (("required", required, REQUIRED_WEIGHT), ("nice", nice, NICE_WEIGHT)):
        for skill, need in skills.items():
            level = have.get(skill, 0)
            total += weight
            earned += weight * min(level / need, 1.0) if need > 0 else weight
            if level < need:
                missing.append(MissingSkill(skill=skill, kind=kind, have_level=level, need_level=need))  # type: ignore[arg-type]
    missing.sort(key=lambda m: (m.kind != "required", -(m.need_level - m.have_level), m.skill))
    return MatchOut(score=round(100.0 * earned / total, 1) if total else 0.0, missing=missing)


def skill_gaps(demand: dict[str, int], supply: dict[str, int]) -> list[tuple[str, int, int, int]]:
    # gap = need - have, biggest first
    names = set(demand) | set(supply)
    rows = [(s, demand.get(s, 0), supply.get(s, 0), demand.get(s, 0) - supply.get(s, 0)) for s in names]
    return sorted(rows, key=lambda r: (-r[3], -r[1], r[0]))


def single_expert_skills(holders: dict[str, list[int]]) -> dict[str, int]:
    # skills only 1 person has -> {skill: who}
    return {s: ids[0] for s, ids in holders.items() if len(ids) == 1}


# how alike 2 people's skills are (0-1)
# -> "similar colleagues" list
def cosine(a: dict[str, int], b: dict[str, int]) -> float:
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


# Load data


# 1 role + must-have skills + nice-to-have skills
@dataclass
class _Role:
    position: Position
    department: Department
    required: dict[str, int]
    nice: dict[str, int] = field(default_factory=dict)

    def ref(self) -> RoleRef:
        return RoleRef(
            position_id=self.position.id,
            title=self.position.title,
            department=self.department.name,
            required=sorted(self.required),
            nice_to_have=sorted(self.nice),
        )


# everything read from the db
@dataclass
class _Data:
    today: date
    departments: dict[int, Department]
    roles: dict[int, _Role]
    staff: list[_Person]  # people working now
    dept_of: dict[int, int]  # person -> dept today
    skills_of: dict[int, dict[str, int]]  # person -> {skill: level}
    categories: dict[str, str]
    open_reqs: list[JobRequisition]
    course_for: dict[str, str] = field(default_factory=dict)  # skill -> catalog course title (2.2.4)

    # person -> name, dept, role (for the page)
    def person_ref(self, p: _Person) -> PersonRef:
        emp = p.employee
        role = self.roles.get(emp.position_id)
        dept = self.departments.get(self.dept_of.get(emp.id, -1))
        return PersonRef(
            employee_id=emp.id,
            full_name=f"{emp.first_name} {emp.last_name}",
            employee_code=emp.employee_code,
            department=dept.name if dept else "—",
            position=role.position.title if role else "—",
        )


# read everything once
# all skill names go through canonical_skill()
def _load(db: Session, today: date) -> _Data:
    departments = {d.id: d for d in db.scalars(select(Department)).all()}
    skill_rows = db.scalars(select(Skill)).all()
    canon_of = {s.id: canonical_skill(s.name) for s in skill_rows}
    categories = {canon_of[s.id]: skill_category(s.name, s.category) for s in skill_rows}

    people = [p for p in _build_people(db) if p.employed_on(today)]
    dept_of = {p.employee.id: p.department_on(today) or p.employee.department_id for p in people}
    staff_ids = set(dept_of)
    skills_of: dict[int, dict[str, int]] = {i: {} for i in staff_ids}
    for es in db.scalars(select(EmployeeSkill)).all():
        if es.employee_id in staff_ids:
            name = canon_of.get(es.skill_id)
            if name:
                cur = skills_of[es.employee_id]
                cur[name] = max(cur.get(name, 0), es.proficiency_level)

    roles: dict[int, _Role] = {}
    for pos in db.scalars(select(Position)).all():
        dept = departments.get(pos.department_id)
        if dept is not None:
            roles[pos.id] = _Role(position=pos, department=dept, required={})
    for ps in db.scalars(select(PositionSkill)).all():
        role = roles.get(ps.position_id)
        name = canon_of.get(ps.skill_id)
        if role and name:
            role.required[name] = max(role.required.get(name, 0), ps.required_level or DEFAULT_REQUIRED_LEVEL)

    # nice-to-have -> half the dept has it, but the role doesn't need it
    for dept_id in departments:
        members = [i for i, d in dept_of.items() if d == dept_id]
        if not members:
            continue
        counts: dict[str, int] = {}
        for i in members:
            for s in skills_of[i]:
                counts[s] = counts.get(s, 0) + 1
        common = {s for s, n in counts.items() if n / len(members) >= NICE_TO_HAVE_SHARE}
        for role in roles.values():
            if role.department.id == dept_id:
                role.nice = {s: NICE_TO_HAVE_LEVEL for s in sorted(common - set(role.required))}

    open_reqs = list(db.scalars(select(JobRequisition).where(JobRequisition.status == "OPEN")).all())

    # published catalog courses (active = published in 2.2.4) -> first by title for each skill
    course_for: dict[str, str] = {}
    course_rows = db.execute(
        select(TrainingCourseSkill.skill_id, TrainingCourse.title)
        .join(TrainingCourse, TrainingCourse.id == TrainingCourseSkill.course_id)
        .where(TrainingCourse.is_active.is_(True))
        .order_by(TrainingCourse.title, TrainingCourse.id)
    )
    for skill_id, title in course_rows:
        name = canon_of.get(skill_id)
        if name:
            course_for.setdefault(name, title)
    return _Data(today, departments, roles, people, dept_of, skills_of, categories, open_reqs, course_for)


# Who sees what


# which dept does this manager run?
def _manager_dept(db: Session, user: User, data: _Data) -> int:
    if user.employee_id and user.employee_id in data.dept_of:
        return data.dept_of[user.employee_id]
    emp = db.get(Employee, user.employee_id) if user.employee_id else None
    if emp is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account is not linked to a department.")
    return emp.department_id


def _scope(db: Session, user: User, data: _Data) -> int | None:
    # HR -> None (whole company), manager -> their dept, employee -> blocked
    if user.role == Role.HR_ADMIN.value:
        return None
    if user.role == Role.MANAGER.value:
        return _manager_dept(db, user, data)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


# person -> HIGH / MEDIUM / LOW from 3.2.3 (HR only)
def _risk_levels(db: Session) -> dict[int, str]:
    from app.modules.analytics.attrition_service import _Scorer, latest_model

    scorer = _Scorer.build(db, latest_model(db))
    return {p.employee.id: scorer.row(p, f).level for p, f in scorer.current()}


# Main page


# role level -> number (MID 1, SENIOR 2...)
def _rank(level: str | None) -> int:
    return LEVEL_RANK.get((level or "").upper(), 1)


# same level or higher? (manager -> engineer = step down = no)
def _is_move_up_or_across(data: _Data, current_position_id: int, role: _Role) -> bool:
    current = data.roles.get(current_position_id)
    return current is None or _rank(current.position.level) <= _rank(role.position.level)


def _depth(role: _Role, have: dict[str, int]) -> float:
    # avg level on the role's skills -> who wins a tie
    skills = [*role.required, *role.nice]
    return sum(have.get(s, 0) for s in skills) / len(skills) if skills else 0.0


# best people for a role, best first
def _ranked_for_role(data: _Data, role: _Role, people: list[_Person]) -> list[RoleMatchRow]:
    scored = []
    for p in people:
        emp = p.employee
        if emp.position_id == role.position.id or not _is_move_up_or_across(data, emp.position_id, role):
            continue  # already in it / step down -> skip
        have = data.skills_of.get(emp.id, {})
        scored.append((match_score(role.required, role.nice, have), _depth(role, have), p))
    scored.sort(key=lambda t: (-t[0].score, -t[1], t[2].employee.last_name, t[2].employee.first_name))
    return [RoleMatchRow(person=data.person_ref(p), match=m) for m, _d, p in scored]


# GET /skills -> the whole page (HR all, manager their dept)
def overview(db: Session, user: User, today: date | None = None) -> SkillsOverviewOut:
    data = _load(db, today or date.today())
    dept_id = _scope(db, user, data)
    is_hr = dept_id is None
    staff = [p for p in data.staff if dept_id is None or data.dept_of[p.employee.id] == dept_id]
    roles = [r for r in data.roles.values() if dept_id is None or r.department.id == dept_id]

    # need vs have -> gaps
    # need = seats in roles that need the skill
    # have = people at the needed level or higher
    demand: dict[str, int] = {}
    min_level: dict[str, int] = {}
    for r in roles:
        for s, lvl in r.required.items():
            demand[s] = demand.get(s, 0) + r.position.approved_headcount
            min_level[s] = min(min_level.get(s, lvl), lvl)
    holders: dict[str, list[int]] = {}
    supply: dict[str, int] = {}
    experts: dict[str, list[int]] = {}
    for p in staff:
        for s, lvl in data.skills_of.get(p.employee.id, {}).items():
            holders.setdefault(s, []).append(p.employee.id)
            if lvl >= min_level.get(s, DEFAULT_REQUIRED_LEVEL):
                supply[s] = supply.get(s, 0) + 1
            if lvl >= EXPERT_LEVEL:
                experts.setdefault(s, []).append(p.employee.id)
    for s in holders:
        supply.setdefault(s, 0)
    open_jobs: dict[str, int] = {}
    for req in data.open_reqs:
        role = data.roles.get(req.position_id)
        if role and (dept_id is None or role.department.id == dept_id):
            for s in role.required:
                open_jobs[s] = open_jobs.get(s, 0) + req.openings
    gaps = [
        SkillGapOut(
            skill=s,
            category=data.categories.get(s, skill_category(s)),
            demand=d,
            supply=sup,
            gap=g,
            holders=len(holders.get(s, [])),
            experts=len(experts.get(s, [])),
            open_jobs=open_jobs.get(s, 0),
        )
        for s, d, sup, g in skill_gaps(demand, supply)
    ]

    # only-1-person skills + experts who may leave (HR only)
    risk = _risk_levels(db) if is_hr else {}
    by_id = {p.employee.id: p for p in staff}
    singles = []
    for s, emp_id in sorted(single_expert_skills(holders).items()):
        level = risk.get(emp_id) if is_hr else None
        singles.append(
            SingleExpertOut(
                skill=s,
                holder=data.person_ref(by_id[emp_id]),
                level=data.skills_of[emp_id][s],
                risk_level=level,  # type: ignore[arg-type]
                critical=level == "HIGH",
            )
        )
    expertise_risk = []
    if is_hr:
        for s, ids in sorted(experts.items()):
            high = sum(1 for i in ids if risk.get(i) == "HIGH")
            if high:
                left = len(ids) - high
                expertise_risk.append(
                    ExpertiseRiskOut(
                        skill=s,
                        experts=len(ids),
                        high_risk_experts=high,
                        experts_left_if_they_leave=left,
                        critical=left <= 1,
                    )
                )
        expertise_risk.sort(key=lambda e: (-e.high_risk_experts / e.experts, e.experts_left_if_they_leave))

    # heatmap -> dept x skill, % of people who have it
    # coverage -> avg match of people to their own role
    skill_names = sorted({*holders, *demand}, key=lambda s: (data.categories.get(s, "Other"), s))
    heat = []
    for d in sorted(data.departments.values(), key=lambda x: x.name):
        if dept_id is not None and d.id != dept_id:
            continue
        members = [p for p in data.staff if data.dept_of[p.employee.id] == d.id]
        cells = []
        for s in skill_names:
            levels = [data.skills_of[p.employee.id][s] for p in members if s in data.skills_of[p.employee.id]]
            cells.append(
                HeatCell(
                    skill=s,
                    count=len(levels),
                    share=round(len(levels) / len(members), 3) if members else 0.0,
                    avg_level=round(sum(levels) / len(levels), 1) if levels else None,
                )
            )
        own = [
            match_score(data.roles[p.employee.position_id].required, {}, data.skills_of[p.employee.id]).score
            for p in members
            if p.employee.position_id in data.roles and data.roles[p.employee.position_id].required
        ]
        heat.append(
            HeatRow(
                department_id=d.id,
                department=d.name,
                headcount=len(members),
                coverage_pct=round(sum(own) / len(own), 1) if own else None,
                cells=cells,
            )
        )

    # open jobs -> look inside the company first
    jobs = []
    for req in data.open_reqs:
        role = data.roles.get(req.position_id)
        if role is None or (dept_id is not None and role.department.id != dept_id):
            continue
        ranked = _ranked_for_role(data, role, staff)
        jobs.append(
            OpenJobMatch(
                requisition_title=req.title,
                role=role.ref(),
                openings=req.openings,
                strong_internal=sum(1 for r in ranked if r.match.score >= STRONG_MATCH),
                top=ranked[:3],
            )
        )

    notes = [
        "Nice-to-have skills are not stored per role; they are the skills at least half of the role's "
        "department uses but the role does not require.",
        "Demand counts approved seats (filled and open) in roles that require the skill; supply counts "
        "current people at or above the required level.",
    ]
    thinnest = min(holders.items(), key=lambda kv: len(kv[1]), default=None)
    if not singles and thinnest:
        notes.append(
            f"No single-expert skills right now: every skill is held by at least {len(thinnest[1])} people "
            f"({thinnest[0]} is the thinnest)."
        )
    if not is_hr:
        notes.append("Attrition-risk warnings are visible to HR only.")

    critical = sum(1 for s in singles if s.critical) + sum(1 for e in expertise_risk if e.critical)
    scope_dept = data.departments.get(dept_id) if dept_id is not None else None
    return SkillsOverviewOut(
        scope=DepartmentRef(id=scope_dept.id, code=scope_dept.code, name=scope_dept.name) if scope_dept else None,
        is_hr=is_hr,
        skills_tracked=len(skill_names),
        categories=sorted({data.categories.get(s, "Other") for s in skill_names}),
        gaps=gaps,
        single_experts=singles,
        expertise_risk=expertise_risk,
        critical_warnings=critical,
        heatmap=heat,
        roles=[r.ref() for r in sorted(roles, key=lambda r: (r.department.name, r.position.title))],
        people=sorted((data.person_ref(p) for p in staff), key=lambda r: r.full_name),
        open_jobs=jobs,
        notes=notes,
    )


# GET /skills/roles/{id} -> top 5 people for that role
def role_matches(db: Session, user: User, position_id: int, today: date | None = None) -> RoleMatchesOut:
    data = _load(db, today or date.today())
    dept_id = _scope(db, user, data)
    role = data.roles.get(position_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
    staff = [p for p in data.staff if dept_id is None or data.dept_of[p.employee.id] == dept_id]
    ranked = _ranked_for_role(data, role, staff)
    return RoleMatchesOut(
        role=role.ref(),
        matches=ranked[:TOP_MATCHES],
        strong_matches=sum(1 for r in ranked if r.match.score >= STRONG_MATCH),
    )


# Person -> roles (HR, manager's team, or yourself)


# 1 person -> their skills, best next roles, what to learn
def _person_view(data: _Data, person: _Person, with_similar: bool) -> PersonSkillsOut:
    emp = person.employee
    have = data.skills_of.get(emp.id, {})
    current = data.roles.get(emp.position_id)
    fits = []
    for role in data.roles.values():
        if role.position.id == emp.position_id or not role.required:
            continue
        if not _is_move_up_or_across(data, emp.position_id, role):
            continue
        fits.append(RoleFit(role=role.ref(), match=match_score(role.required, role.nice, have)))
    fits.sort(key=lambda f: (-f.match.score, f.role.title))
    best = fits[:TOP_MATCHES]

    learn: dict[str, LearnItem] = {}
    for f in best:
        if f.match.score < LEARN_FROM_SCORE:
            continue  # role too far -> no tips
        for m in f.match.missing:
            item = learn.setdefault(
                m.skill, LearnItem(skill=m.skill, from_level=m.have_level, to_level=m.need_level, for_roles=[], course=data.course_for.get(m.skill))
            )
            item.to_level = max(item.to_level, m.need_level)
            item.for_roles.append(f.role.title)
    current_match = match_score(current.required, current.nice, have) if current else None
    if current_match:
        for m in current_match.missing:
            item = learn.setdefault(
                m.skill, LearnItem(skill=m.skill, from_level=m.have_level, to_level=m.need_level, for_roles=[], course=data.course_for.get(m.skill))
            )
            item.to_level = max(item.to_level, m.need_level)
            item.for_roles.insert(0, f"{current.position.title} (current role)")
    learn_next = sorted(learn.values(), key=lambda i: (-len(i.for_roles), -(i.to_level - i.from_level), i.skill))

    similar: list[PersonRef] = []
    if with_similar:
        scored = [
            (cosine(have, data.skills_of.get(p.employee.id, {})), p)
            for p in data.staff
            if p.employee.id != emp.id
        ]
        scored.sort(key=lambda t: -t[0])
        similar = [data.person_ref(p) for s, p in scored[:TOP_MATCHES] if s > 0]

    return PersonSkillsOut(
        person=data.person_ref(person),
        skills=sorted(
            (PersonSkill(skill=s, category=data.categories.get(s, "Other"), level=lvl) for s, lvl in have.items()),
            key=lambda x: (-x.level, x.skill),
        ),
        current_role=current_match,
        best_roles=best,
        learn_next=learn_next,
        similar=similar,
    )


# GET /skills/people/{id} (HR, or manager for own team)
def person_skills(db: Session, user: User, employee_id: int, today: date | None = None) -> PersonSkillsOut:
    data = _load(db, today or date.today())
    dept_id = _scope(db, user, data)
    person = next((p for p in data.staff if p.employee.id == employee_id), None)
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No current employee with this id.")
    if dept_id is not None and data.dept_of[employee_id] != dept_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Managers can only view their own team.")
    view = _person_view(data, person, with_similar=True)
    if dept_id is not None:
        view.similar = [s for s in view.similar if s.department == data.departments[dept_id].name]
    return view


# GET /skills/me -> employee sees only themselves
# no "similar colleagues" -> no other people
def my_skills(db: Session, user: User, today: date | None = None) -> PersonSkillsOut:
    data = _load(db, today or date.today())
    person = next((p for p in data.staff if p.employee.id == user.employee_id), None)
    if person is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Your account is not linked to a current employee.")
    return _person_view(data, person, with_similar=False)
