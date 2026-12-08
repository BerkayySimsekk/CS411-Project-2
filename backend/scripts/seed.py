"""
Deterministic Phase 0 Seed Generator (`python -m scripts.seed` or `python -m scripts.seed --reset`).

Populates a realistic medium-enterprise HR dataset (~150 employees, 6 departments,
24 months of hires & exits, attendance, payroll, leave workflows, skills, ATS candidates,
performance reviews, pulse surveys, and Markdown HR policies) so all 4 teammates
can develop and test their modules on Day 1 without waiting on upstream CRUD forms.
"""

import argparse
from datetime import date, timedelta
import math
from pathlib import Path
import random

from sqlalchemy import select

from app.core.config import BACKEND_DIR
from app.core.database import ACTIVE_DATABASE_URL, Base, SessionLocal, engine
from app.core.enums import (
    CandidateStage,
    EmploymentStatus,
    LeaveStatus,
    LeaveType,
    RequisitionStatus,
    Role,
    SentimentLabel,
    WorkArrangement,
)
import app.core.model_registry  # noqa: F401
from app.core.security import hash_password
from app.core.workflow_hook import workflow_hook
from app.modules.ai_automation.models import PolicyDocument, PulseSurvey, PulseSurveyResponse
from app.modules.analytics.models import SavedScenario
from app.modules.auth.models import User
from app.modules.core_hr.models import (
    AttendanceLog,
    BenefitPlan,
    CoreHrAuditLog,
    Department,
    Employee,
    EmployeeBenefit,
    EmployeeDocument,
    EmployeeQualification,
    EmploymentContract,
    EssRequest,
    JobHistory,
    LeaveRequest,
    PayrollRecord,
    Position,
)
from app.modules.core_hr.payroll_service import (
    _calculate_progressive_monthly_tax,
    _calculate_social_security,
)
from app.modules.talent.models import (
    Candidate,
    EmployeeSkill,
    JobRequisition,
    PerformanceReview,
    PositionSkill,
    Skill,
    TrainingCourse,
    TrainingCourseSkill,
)

DEMO_PASSWORD = "Password123!"

FIRST_NAMES = [
    "Liam", "Olivia", "Noah", "Emma", "Lucas", "Ava", "Ethan", "Sophia",
    "Mason", "Isabella", "Logan", "Mia", "James", "Charlotte", "Benjamin", "Amelia",
    "julian", "Harper", "Leo", "Evelyn", "Daniel", "Abigail", "Mateo", "Emily",
    "Jack", "Aria", "Owen", "Scarlett", "gabriel", "Grace", "Chloe", "Zoe",
    "Nora", "Riley", "Layla", "Hannah", "Caleb", "Nathan", "Isaac", "Ryan",
]

LAST_NAMES = [
    "Patel", "Kim", "Nguyen", "Garcia", "Martinez", "Robinson", "Clark", "Lewis",
    "Walker", "Hall", "Allen", "Young", "King", "Wright", "Lopez", "Hill",
    "Scott", "Green", "Adams", "Baker", "Nelson", "Carter", "Mitchell", "Perez",
    "Roberts", "Turner", "Phillips", "Campbell", "Parker", "Evans", "Edwards", "Collins",
]


def seed_database(*, reset: bool = False) -> None:
    rng = random.Random(42)
    today = date(2026, 12, 1)

    if reset:
        if ACTIVE_DATABASE_URL.startswith("sqlite"):
            with engine.begin() as conn:
                conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
                Base.metadata.drop_all(bind=conn)
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        else:
            Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        existing_user = db.scalar(select(User.id).limit(1))
        if existing_user is not None and not reset:
            print(
                f"[seed] Database ({ACTIVE_DATABASE_URL}) is already seeded. "
                "Pass --reset to drop and re-seed."
            )
            return

        shared_pw_hash = hash_password(DEMO_PASSWORD)

        # 1. Departments (annual budgets are sized from the seeded payroll in step 5c)
        dept_specs = [
            ("ENG", "Engineering", "Platform, backend, frontend, and infrastructure engineering."),
            ("PRD", "Product & Design", "Product management, UX research, and design systems."),
            ("REV", "Revenue & Sales", "Enterprise account executives, solutions, and customer growth."),
            ("OPS", "Operations", "Business operations, workplace IT, and vendor delivery."),
            ("FIN", "Finance & Legal", "FP&A, accounting, payroll compliance, and corporate legal."),
            ("HR", "People & Culture", "Core HR operations, talent acquisition, L&D, and people analytics."),
        ]
        departments: dict[str, Department] = {}
        for code, name, desc in dept_specs:
            d = Department(code=code, name=name, description=desc, annual_budget=0.0)
            db.add(d)
            departments[code] = d
        db.flush()

        # 2. Positions
        pos_specs = [
            ("ENG-VP", "VP of Engineering", "ENG", "EXEC", 185_000, 235_000, 1, True),
            ("ENG-MGR", "Engineering Manager", "ENG", "MGR", 140_000, 175_000, 5, True),
            ("ENG-SR", "Senior Software Engineer", "ENG", "SENIOR", 125_000, 160_000, 18, True),
            ("ENG-SWE", "Software Engineer", "ENG", "MID", 92_000, 122_000, 26, False),
            ("PRD-DIR", "Director of Product", "PRD", "EXEC", 165_000, 205_000, 1, True),
            ("PRD-PM", "Product Manager", "PRD", "SENIOR", 115_000, 148_000, 10, False),
            ("PRD-UX", "Product Designer", "PRD", "MID", 95_000, 125_000, 10, False),
            ("REV-VP", "VP of Revenue", "REV", "EXEC", 175_000, 220_000, 1, True),
            ("REV-MGR", "Sales Manager", "REV", "MGR", 125_000, 155_000, 4, False),
            ("REV-AE", "Account Executive", "REV", "MID", 85_000, 118_000, 24, False),
            ("OPS-VP", "VP of Operations", "OPS", "EXEC", 175_000, 220_000, 1, True),
            ("OPS-MGR", "Operations Manager", "OPS", "MGR", 110_000, 140_000, 3, False),
            ("OPS-SPC", "Operations Specialist", "OPS", "MID", 72_000, 96_000, 16, False),
            ("FIN-DIR", "Finance Director", "FIN", "EXEC", 160_000, 198_000, 1, True),
            ("FIN-ANL", "Financial Analyst", "FIN", "MID", 82_000, 110_000, 12, False),
            ("HR-DIR", "HR Director", "HR", "EXEC", 155_000, 190_000, 1, True),
            ("HR-BP", "HR Business Partner", "HR", "SENIOR", 96_000, 124_000, 6, False),
            ("HR-REC", "Talent Acquisition Partner", "HR", "MID", 78_000, 104_000, 8, False),
        ]
        positions: dict[str, Position] = {}
        dept_positions: dict[str, list[Position]] = {k: [] for k in departments}
        for code, title, dept_code, level, min_s, max_s, hc, crit in pos_specs:
            p = Position(
                code=code,
                title=title,
                department_id=departments[dept_code].id,
                level=level,
                min_salary=float(min_s),
                max_salary=float(max_s),
                approved_headcount=hc,
                is_critical_role=crit,
                description="Demo criteria.\nMinimum relevant experience: 3 years" if code == "ENG-SR" else None,
            )
            db.add(p)
            positions[code] = p
            dept_positions[dept_code].append(p)
        db.flush()

        # 3. Skills & PositionSkill requirements
        skill_specs = [
            ("Python", "Technical"),
            ("TypeScript & React", "Technical"),
            ("SQL & Data Modeling", "Technical"),
            ("System Architecture", "Technical"),
            ("Cloud & DevOps", "Technical"),
            ("Product Strategy", "Product"),
            ("UX & Prototyping", "Product"),
            ("Enterprise Sales", "Commercial"),
            ("Negotiation", "Commercial"),
            ("People Leadership", "Leadership"),
            ("Stakeholder Communication", "Leadership"),
            ("Project Execution", "Operations"),
            ("Financial Modeling", "Finance"),
            ("HR Compliance & Payroll", "HR"),
            ("Talent Sourcing", "HR"),
            ("People Analytics", "HR"),
        ]
        skills: dict[str, Skill] = {}
        for name, cat in skill_specs:
            s = Skill(name=name, category=cat)
            db.add(s)
            skills[name] = s
        db.flush()

        demo_courses = [
            ("PY-FOUND", "Applied Python Foundations", ("Python",)),
            ("WEB-REACT", "TypeScript and React Workshop", ("TypeScript & React",)),
            ("DATA-SQL", "SQL and Data Modeling Lab", ("SQL & Data Modeling",)),
            ("LEAD-TEAM", "Practical People Leadership", ("People Leadership", "Stakeholder Communication")),
            ("HR-COMPLY", "HR Compliance and Payroll Fundamentals", ("HR Compliance & Payroll",)),
        ]
        for code, title, skill_names in demo_courses:
            course = TrainingCourse(code=code, title=title)
            db.add(course)
            db.flush()
            db.add_all(
                TrainingCourseSkill(course_id=course.id, skill_id=skills[name].id)
                for name in skill_names
            )

        dept_skill_map = {
            "ENG": ["Python", "TypeScript & React", "SQL & Data Modeling", "System Architecture", "Cloud & DevOps"],
            "PRD": ["Product Strategy", "UX & Prototyping", "Stakeholder Communication", "SQL & Data Modeling"],
            "REV": ["Enterprise Sales", "Negotiation", "Stakeholder Communication"],
            "OPS": ["Project Execution", "Stakeholder Communication", "SQL & Data Modeling"],
            "FIN": ["Financial Modeling", "SQL & Data Modeling", "HR Compliance & Payroll"],
            "HR": ["HR Compliance & Payroll", "Talent Sourcing", "People Analytics", "People Leadership"],
        }
        for dept_code, pos_list in dept_positions.items():
            for p in pos_list:
                req_level = 4 if p.level in ("EXEC", "MGR", "SENIOR") else 3
                for s_name in dept_skill_map[dept_code][:3]:
                    db.add(
                        PositionSkill(
                            position_id=p.id,
                            skill_id=skills[s_name].id,
                            required_level=req_level,
                        )
                    )
                if p.level in ("EXEC", "MGR"):
                    db.add(
                        PositionSkill(
                            position_id=p.id,
                            skill_id=skills["People Leadership"].id,
                            required_level=4,
                        )
                    )

        # 4. Primary Leadership & Demo Persona Employees (linked to real Employee rows)
        elena = Employee(
            employee_code="EMP-0001",
            first_name="Elena",
            last_name="Rostova",
            email="elena.rostova@enterprise-hrm.local",
            phone="+1-555-0101",
            date_of_birth=date(1984, 7, 19),
            address="410 Market St, Suite 12, San Francisco, CA",
            emergency_contact_name="Victor Rostova",
            emergency_contact_phone="+1-555-9101",
            national_id_masked="***-**-4821",
            hire_date=date(2022, 3, 14),
            last_promotion_date=date(2025, 1, 15),
            status=EmploymentStatus.ACTIVE.value,
            work_arrangement=WorkArrangement.HYBRID.value,
            department_id=departments["OPS"].id,
            position_id=positions["OPS-VP"].id,
            manager_id=None,
            base_salary=205_000.0,
            annual_leave_balance=18.0,
            sick_leave_balance=10.0,
        )
        marcus = Employee(
            employee_code="EMP-0002",
            first_name="Marcus",
            last_name="Vance",
            email="marcus.vance@enterprise-hrm.local",
            phone="+1-555-0102",
            date_of_birth=date(1986, 11, 4),
            address="880 Mission Ave, Apt 6B, San Francisco, CA",
            emergency_contact_name="Claire Vance",
            emergency_contact_phone="+1-555-9102",
            national_id_masked="***-**-7734",
            hire_date=date(2022, 6, 1),
            last_promotion_date=date(2024, 9, 1),
            status=EmploymentStatus.ACTIVE.value,
            work_arrangement=WorkArrangement.HYBRID.value,
            department_id=departments["HR"].id,
            position_id=positions["HR-DIR"].id,
            manager_id=None,
            base_salary=176_000.0,
            annual_leave_balance=16.5,
            sick_leave_balance=9.0,
        )
        db.add_all([elena, marcus])
        db.flush()

        sarah = Employee(
            employee_code="EMP-0003",
            first_name="Sarah",
            last_name="Chen",
            email="sarah.chen@enterprise-hrm.local",
            phone="+1-555-0103",
            date_of_birth=date(1990, 2, 22),
            address="245 Valencia St, San Francisco, CA",
            emergency_contact_name="David Chen",
            emergency_contact_phone="+1-555-9103",
            national_id_masked="***-**-3190",
            hire_date=date(2023, 2, 10),
            last_promotion_date=date(2025, 4, 1),
            status=EmploymentStatus.ACTIVE.value,
            work_arrangement=WorkArrangement.HYBRID.value,
            department_id=departments["ENG"].id,
            position_id=positions["ENG-MGR"].id,
            manager_id=elena.id,
            base_salary=158_000.0,
            annual_leave_balance=15.0,
            sick_leave_balance=8.5,
        )
        db.add(sarah)
        db.flush()

        alex = Employee(
            employee_code="EMP-0004",
            first_name="Alex",
            last_name="Rivera",
            email="alex.rivera@enterprise-hrm.local",
            phone="+1-555-0104",
            date_of_birth=date(1995, 9, 12),
            address="1205 Congress Ave, Austin, TX",
            emergency_contact_name="Maria Rivera",
            emergency_contact_phone="+1-555-9104",
            national_id_masked="***-**-6042",
            hire_date=date(2024, 5, 20),
            last_promotion_date=None,
            status=EmploymentStatus.ACTIVE.value,
            work_arrangement=WorkArrangement.REMOTE.value,
            department_id=departments["ENG"].id,
            position_id=positions["ENG-SWE"].id,
            manager_id=sarah.id,
            base_salary=108_000.0,
            annual_leave_balance=14.0,
            sick_leave_balance=10.0,
        )
        db.add(alex)
        db.flush()

        # Assign department heads and optional org hierarchy
        departments["OPS"].head_employee_id = elena.id
        departments["HR"].head_employee_id = marcus.id
        departments["ENG"].head_employee_id = sarah.id
        departments["PRD"].parent_department_id = departments["ENG"].id
        departments["FIN"].parent_department_id = departments["OPS"].id

        demo_users = [
            User(
                email=alex.email,
                password_hash=shared_pw_hash,
                role=Role.EMPLOYEE.value,
                is_demo_persona=True,
                persona_label="Alex Rivera · Employee (Self-Service)",
                employee_id=alex.id,
            ),
            User(
                email=sarah.email,
                password_hash=shared_pw_hash,
                role=Role.MANAGER.value,
                is_demo_persona=True,
                persona_label="Sarah Chen · Engineering Manager",
                employee_id=sarah.id,
            ),
            User(
                email=marcus.email,
                password_hash=shared_pw_hash,
                role=Role.HR_ADMIN.value,
                is_demo_persona=True,
                persona_label="Marcus Vance · HR Admin",
                employee_id=marcus.id,
            ),
        ]
        db.add_all(demo_users)
        db.flush()

        # 5. Generate 148 Additional Realistic Workforce Employees (~124 active + 24 historical exits)
        all_employees: list[Employee] = [elena, marcus, sarah, alex]
        dept_weights = [
            ("ENG", 0.34),
            ("REV", 0.22),
            ("OPS", 0.14),
            ("PRD", 0.12),
            ("FIN", 0.09),
            ("HR", 0.09),
        ]
        dept_codes = [d for d, _ in dept_weights]
        dept_probs = [w for _, w in dept_weights]
        exit_reasons = [
            "Compensation & Market Offer",
            "Career Growth Opportunity",
            "Workload & Burnout",
            "Relocation",
            "PerformanceSeparation",
        ]

        # Active employees never exceed a position's approved headcount.
        active_fill: dict[int, int] = {p.id: 0 for p in positions.values()}
        for persona in (elena, marcus, sarah, alex):
            active_fill[persona.position_id] += 1

        def _open_positions(code: str) -> list[Position]:
            return [
                p
                for p in dept_positions[code]
                if p.level in ("MID", "SENIOR", "MGR")
                and active_fill[p.id] < p.approved_headcount
            ]

        for idx in range(5, 153):
            is_terminated = idx > 128  # 24 historical exits over past 24 months
            dept_code = rng.choices(dept_codes, weights=dept_probs, k=1)[0]
            if is_terminated:
                ic_positions = [
                    p for p in dept_positions[dept_code] if p.level in ("MID", "SENIOR", "MGR")
                ]
                pos = rng.choice(ic_positions)
            else:
                candidates = _open_positions(dept_code)
                if not candidates:
                    dept_code = rng.choice([c for c in dept_codes if _open_positions(c)])
                    candidates = _open_positions(dept_code)
                pos = rng.choices(
                    candidates,
                    weights=[p.approved_headcount - active_fill[p.id] for p in candidates],
                    k=1,
                )[0]
                active_fill[pos.id] += 1

            first = FIRST_NAMES[(idx * 3) % len(FIRST_NAMES)].capitalize()
            last = LAST_NAMES[(idx * 5 + 2) % len(LAST_NAMES)]
            email = f"{first.lower()}.{last.lower()}.{idx}@enterprise-hrm.local"

            days_ago_hired = rng.randint(60, 1200)
            hire_dt = today - timedelta(days=days_ago_hired)

            term_dt = None
            term_reason = None
            emp_status = EmploymentStatus.ACTIVE.value
            if is_terminated:
                exit_days_ago = rng.randint(10, min(days_ago_hired - 30, 700))
                term_dt = today - timedelta(days=exit_days_ago)
                term_reason = rng.choice(exit_reasons)
                emp_status = EmploymentStatus.TERMINATED.value

            # Assign realistic salaries (terminated & at-risk skew slightly lower in band)
            band_span = pos.max_salary - pos.min_salary
            ratio = rng.uniform(0.08, 0.45) if is_terminated else rng.uniform(0.22, 0.92)
            salary = round((pos.min_salary + band_span * ratio) / 500.0) * 500.0

            promo_dt = (
                hire_dt + timedelta(days=420)
                if days_ago_hired > 650 and rng.random() < 0.42
                else None
            )

            emp = Employee(
                employee_code=f"EMP-{idx:04d}",
                first_name=first,
                last_name=last,
                email=email,
                phone=f"+1-555-{1000 + idx:04d}",
                hire_date=hire_dt,
                termination_date=term_dt,
                termination_reason=term_reason,
                last_promotion_date=promo_dt,
                status=emp_status,
                work_arrangement=rng.choice(
                    [
                        WorkArrangement.HYBRID.value,
                        WorkArrangement.REMOTE.value,
                        WorkArrangement.ONSITE.value,
                    ]
                ),
                department_id=departments[dept_code].id,
                position_id=pos.id,
                manager_id=None,  # assigned in 5b once every team member exists
                base_salary=salary,
                annual_leave_balance=float(rng.choice([8.0, 11.5, 14.0, 17.0, 20.0, 22.0])),
            )
            db.add(emp)
            all_employees.append(emp)

        db.flush()

        # 5b. Reporting hierarchy: team leads manage their department, leads report to the
        # executive layer (Elena acts as COO while VP seats are vacant), HR reports to Marcus.
        pos_code_by_id = {p.id: code for code, p in positions.items()}
        workforce = all_employees[4:]

        def _team(code: str) -> list[Employee]:
            return [e for e in workforce if e.department_id == departments[code].id]

        def _assign_round_robin(members: list[Employee], leads: list[Employee]) -> None:
            for i, member in enumerate(members):
                member.manager_id = leads[i % len(leads)].id

        # Engineering: Sarah leads 8 engineers (Alex + 7); other engineering managers split the rest.
        eng_team = _team("ENG")
        eng_managers = [
            e for e in eng_team
            if pos_code_by_id[e.position_id] == "ENG-MGR" and e.status == EmploymentStatus.ACTIVE.value
        ]
        eng_ics = [e for e in eng_team if e not in eng_managers]
        sarah_team = [e for e in eng_ics if e.status == EmploymentStatus.ACTIVE.value][:7]
        for e in sarah_team:
            e.manager_id = sarah.id
        for m in eng_managers:
            m.manager_id = elena.id
        _assign_round_robin(
            [e for e in eng_ics if e not in sarah_team], eng_managers or [sarah]
        )

        # Revenue & Operations: managers report to Elena, individual contributors to managers.
        for code, mgr_pos in (("REV", "REV-MGR"), ("OPS", "OPS-MGR")):
            team = _team(code)
            leads = [
                e for e in team
                if pos_code_by_id[e.position_id] == mgr_pos and e.status == EmploymentStatus.ACTIVE.value
            ]
            for m in leads:
                m.manager_id = elena.id
            _assign_round_robin([e for e in team if e not in leads], leads or [elena])
            if code == "REV" and leads:
                departments["REV"].head_employee_id = leads[0].id

        # Product & Finance have no manager-level seats: the most senior active member leads.
        for code in ("PRD", "FIN"):
            team = _team(code)
            active_team = [e for e in team if e.status == EmploymentStatus.ACTIVE.value]
            lead = max(active_team, key=lambda e: (positions[pos_code_by_id[e.position_id]].level == "SENIOR", e.base_salary))
            lead.manager_id = elena.id
            for e in team:
                if e is not lead:
                    e.manager_id = lead.id
            departments[code].head_employee_id = lead.id

        for e in _team("HR"):
            e.manager_id = marcus.id

        # 5c. Department budgets sized so seeded payroll lands at 80–94% utilization.
        for code, dept in departments.items():
            spend = sum(
                e.base_salary
                for e in all_employees
                if e.department_id == dept.id and e.status != EmploymentStatus.TERMINATED.value
            )
            target_utilization = rng.uniform(0.80, 0.94)
            dept.annual_budget = float(math.ceil(spend / target_utilization / 50_000) * 50_000)

        db.flush()

        # 6. Core HR Sub-Tables (Benefit Plans, Contracts, Job History, Qualifications, Documents)
        benefit_specs = [
            (
                "MED-PREM",
                "Comprehensive Medical PPO",
                "HEALTH",
                "Nationwide medical coverage with $500 annual deductible and preventive care.",
                420.0,
                95.0,
            ),
            (
                "DEN-VIS",
                "Dental & Vision Plus",
                "DENTAL",
                "Full preventive dental, orthodontics allowance, and annual vision hardware credit.",
                65.0,
                20.0,
            ),
            (
                "RET-401K",
                "401(k) Retirement Plan (4% Match)",
                "RETIREMENT",
                "Tax-advantaged retirement plan with immediate 100% employer match up to 4%.",
                250.0,
                150.0,
            ),
            (
                "WELL-50",
                "Wellness & Fitness Stipend",
                "WELLNESS",
                "Monthly gym, mental health, and ergonomic workspace reimbursement.",
                50.0,
                0.0,
            ),
            (
                "LD-1500",
                "Annual Learning & Certification Stipend",
                "LEARNING",
                "$1,500/yr ($125/mo) budget for courses, conferences, and professional certifications.",
                125.0,
                0.0,
            ),
        ]
        benefit_plans: dict[str, BenefitPlan] = {}
        for b_code, b_name, b_cat, b_desc, emp_r_cost, emp_e_cost in benefit_specs:
            bp = BenefitPlan(
                code=b_code,
                name=b_name,
                category=b_cat,
                description=b_desc,
                employer_monthly_cost=emp_r_cost,
                employee_monthly_cost=emp_e_cost,
                is_active=True,
            )
            db.add(bp)
            benefit_plans[b_code] = bp
        db.flush()

        dept_qual_catalog = {
            "ENG": [
                ("DEGREE", "B.S. in Computer Science", "State University"),
                ("CERTIFICATION", "AWS Certified Solutions Architect", "Amazon Web Services"),
            ],
            "PRD": [
                ("DEGREE", "B.A. in Human-Computer Interaction", "Design Institute"),
                ("CERTIFICATION", "Pragmatic Product Management (PMC-III)", "Pragmatic Institute"),
            ],
            "REV": [
                ("DEGREE", "B.B.A. in Business Administration", "Metro Business School"),
                ("CERTIFICATION", "MEDDPICC Enterprise Sales Certification", "Force Management"),
            ],
            "OPS": [
                ("DEGREE", "B.S. in Industrial Engineering", "Technical University"),
                ("CERTIFICATION", "Project Management Professional (PMP)", "PMI"),
            ],
            "FIN": [
                ("DEGREE", "M.S. in Finance & Accounting", "School of Economics"),
                ("LICENSE", "Certified Public Accountant (CPA)", "State Board of Accountancy"),
            ],
            "HR": [
                ("DEGREE", "M.A. in Organizational Psychology", "National University"),
                ("CERTIFICATION", "SHRM Senior Certified Professional (SHRM-SCP)", "SHRM"),
            ],
        }

        # 7. Employee Skills, Performance Reviews, Contracts, History, Attendance & Payroll Summaries
        dept_id_to_code = {d.id: code for code, d in departments.items()}
        pay_periods = [
            ("2026-09", date(2026, 9, 28)),
            ("2026-10", date(2026, 10, 28)),
            ("2026-11", date(2026, 11, 28)),
        ]
        # Last 5 weekdays before `today` (no weekend attendance).
        recent_workdays: list[date] = []
        cursor = today - timedelta(days=1)
        while len(recent_workdays) < 5:
            if cursor.weekday() < 5:
                recent_workdays.append(cursor)
            cursor -= timedelta(days=1)

        for emp in all_employees:
            d_code = dept_id_to_code[emp.department_id]
            for s_name in dept_skill_map[d_code]:
                db.add(
                    EmployeeSkill(
                        employee_id=emp.id,
                        skill_id=skills[s_name].id,
                        proficiency_level=rng.randint(2, 5),
                        last_assessed_date=date(2026, 9, 15),
                    )
                )

            # Employment contract & job history baseline
            contract_status = (
                "TERMINATED" if emp.status == EmploymentStatus.TERMINATED.value else "ACTIVE"
            )
            db.add(
                EmploymentContract(
                    employee_id=emp.id,
                    contract_type="FULL_TIME",
                    start_date=emp.hire_date,
                    end_date=emp.termination_date,
                    probation_end_date=emp.hire_date + timedelta(days=90),
                    weekly_hours=40.0,
                    annual_salary=emp.base_salary,
                    status=contract_status,
                    notes="Standard full-time enterprise employment agreement.",
                )
            )
            initial_salary = (
                round(emp.base_salary * 0.90 / 500.0) * 500.0
                if emp.last_promotion_date
                else emp.base_salary
            )
            db.add(
                JobHistory(
                    employee_id=emp.id,
                    department_id=emp.department_id,
                    position_id=emp.position_id,
                    manager_id=emp.manager_id,
                    base_salary=initial_salary,
                    change_type="HIRE",
                    effective_date=emp.hire_date,
                    notes="Initial appointment upon hire.",
                )
            )
            if emp.last_promotion_date:
                db.add(
                    JobHistory(
                        employee_id=emp.id,
                        department_id=emp.department_id,
                        position_id=emp.position_id,
                        manager_id=emp.manager_id,
                        base_salary=emp.base_salary,
                        change_type="PROMOTION",
                        effective_date=emp.last_promotion_date,
                        notes="Merit & level progression adjustment.",
                    )
                )
            if emp.termination_date:
                db.add(
                    JobHistory(
                        employee_id=emp.id,
                        department_id=emp.department_id,
                        position_id=emp.position_id,
                        manager_id=emp.manager_id,
                        base_salary=emp.base_salary,
                        change_type="TERMINATION",
                        effective_date=emp.termination_date,
                        notes=emp.termination_reason or "Offboarding completed.",
                    )
                )

            # Qualifications (full set for demo personas, 1 degree/cert for workforce)
            qual_items = dept_qual_catalog[d_code]
            selected_quals = qual_items if emp.id <= 4 else [qual_items[emp.id % len(qual_items)]]
            for q_type, q_title, q_inst in selected_quals:
                db.add(
                    EmployeeQualification(
                        employee_id=emp.id,
                        qualification_type=q_type,
                        title=q_title,
                        institution=q_inst,
                        issued_date=emp.hire_date - timedelta(days=365),
                        expiry_date=(
                            date(2028, 12, 31) if q_type in ("CERTIFICATION", "LICENSE") else None
                        ),
                        credential_id=f"CRED-{emp.employee_code}-{q_type[:3]}",
                    )
                )

            perf_score = round(rng.uniform(2.8, 4.9), 1)
            pot_score = round(rng.uniform(2.5, 5.0), 1)
            db.add(
                PerformanceReview(
                    employee_id=emp.id,
                    review_period="2026-H1",
                    reviewer_id=emp.manager_id or elena.id,
                    performance_score=perf_score,
                    potential_score=pot_score,
                    okr_completion_pct=float(rng.randint(68, 100)),
                    summary="Consistent contributor aligned with departmental OKRs.",
                )
            )

            if emp.status == EmploymentStatus.ACTIVE.value:
                # Benefit enrollments for active employees
                enrolled_codes = ["MED-PREM", "WELL-50", "LD-1500"]
                if emp.id % 2 == 0:
                    enrolled_codes.append("DEN-VIS")
                if emp.id <= 4 or emp.id % 3 == 0:
                    enrolled_codes.append("RET-401K")

                emp_benefit_deduction = 0.0
                employer_benefit_cost = 0.0
                for b_code in enrolled_codes:
                    bp = benefit_plans[b_code]
                    emp_benefit_deduction += bp.employee_monthly_cost
                    employer_benefit_cost += bp.employer_monthly_cost
                    db.add(
                        EmployeeBenefit(
                            employee_id=emp.id,
                            benefit_plan_id=bp.id,
                            coverage_tier="FAMILY" if emp.id in (1, 2) else "EMPLOYEE_ONLY",
                            enrolled_date=emp.hire_date,
                            status="ACTIVE",
                        )
                    )

                # Seed recent attendance logs (with overtime variance for attrition modeling)
                high_overtime_flag = (emp.id % 9 == 0)
                for work_day in recent_workdays:
                    ot = rng.choice([2.5, 3.5, 4.0]) if high_overtime_flag else rng.choice([0.0, 0.0, 1.0])
                    db.add(
                        AttendanceLog(
                            employee_id=emp.id,
                            work_date=work_day,
                            hours_worked=8.0,
                            overtime_hours=ot,
                            status="PRESENT",
                            work_arrangement=emp.work_arrangement,
                        )
                    )

                monthly_base = round(emp.base_salary / 12.0, 2)
                for period_str, paid_dt in pay_periods:
                    ot_pay = 450.0 if high_overtime_flag else 0.0
                    gross = round(monthly_base + ot_pay, 2)
                    # Same progressive tax brackets & 6.2% social security as the payroll engine.
                    tax_withheld = _calculate_progressive_monthly_tax(gross)
                    social_sec = _calculate_social_security(gross)
                    total_deductions = round(tax_withheld + social_sec + emp_benefit_deduction, 2)
                    net = round(gross - total_deductions, 2)
                    db.add(
                        PayrollRecord(
                            employee_id=emp.id,
                            pay_period=period_str,
                            base_pay=monthly_base,
                            overtime_pay=ot_pay,
                            bonus=0.0,
                            deductions=total_deductions,
                            net_pay=net,
                            paid_date=paid_dt,
                            gross_pay=gross,
                            tax_withheld=tax_withheld,
                            social_security=social_sec,
                            benefit_deductions=round(emp_benefit_deduction, 2),
                            employer_benefit_cost=round(employer_benefit_cost, 2),
                            status="PAID",
                        )
                    )

        # Seed sample local personnel documents for demo personas
        uploads_dir = BACKEND_DIR / "uploads" / "core_hr"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        demo_doc_specs = [
            (
                alex,
                "CONTRACT",
                "Employment Agreement — Alex Rivera",
                "alex_rivera_employment_agreement.txt",
                False,
                "EasyHRM Employment Agreement\nEmployee: Alex Rivera (EMP-0004)\nRole: Software Engineer\nArrangement: REMOTE\nEffective: 2024-05-20\n",
            ),
            (
                alex,
                "POLICY_ACK",
                "Remote Work Policy Acknowledgement",
                "alex_rivera_remote_policy_ack.txt",
                False,
                "Signed acknowledgement of EasyHRM Flexible, Hybrid & Remote Work Policy.\nEmployee: Alex Rivera (EMP-0004)\n",
            ),
            (
                sarah,
                "CONTRACT",
                "Management Appointment Letter — Sarah Chen",
                "sarah_chen_appointment.txt",
                False,
                "EasyHRM Appointment Letter\nEmployee: Sarah Chen (EMP-0003)\nRole: Engineering Manager\nEffective: 2025-04-01\n",
            ),
            (
                marcus,
                "CERTIFICATE",
                "SHRM-SCP Certification Record",
                "marcus_vance_shrm_scp.txt",
                True,
                "SHRM Senior Certified Professional Credential Record\nHolder: Marcus Vance (EMP-0002)\nStatus: Active through 2028-12-31\n",
            ),
        ]
        for doc_emp, cat, doc_title, fname, is_conf, body_text in demo_doc_specs:
            fpath = uploads_dir / fname
            fpath.write_text(body_text, encoding="utf-8")
            db.add(
                EmployeeDocument(
                    employee_id=doc_emp.id,
                    category=cat,
                    title=doc_title,
                    file_name=fname,
                    stored_path=str(Path("uploads") / "core_hr" / fname),
                    mime_type="text/plain",
                    file_size_bytes=len(body_text.encode("utf-8")),
                    is_confidential=is_conf,
                    uploaded_by_user_id=demo_users[2].id,
                )
            )

        # Seed sample ESS requests routed through workflow_hook
        ess_wf_id = workflow_hook.submit_request(
            db,
            request_type="ESS_REQUEST",
            requester_employee_id=alex.id,
            approver_employee_id=sarah.id,
            title="Employment Verification Certificate — Alex Rivera",
            payload={
                "request_type": "EMPLOYMENT_CERTIFICATE",
                "requested_value": "Standard Verification Letter",
            },
        )
        db.add(
            EssRequest(
                employee_id=alex.id,
                request_type="EMPLOYMENT_CERTIFICATE",
                subject="Employment Verification Letter for Lease Application",
                details="Need an official employment verification letter confirming active full-time status.",
                requested_value="Standard Verification Letter",
                status="PENDING",
                workflow_request_id=ess_wf_id,
            )
        )

        db.add(
            CoreHrAuditLog(
                actor_user_id=demo_users[2].id,
                actor_email=marcus.email,
                action="SYSTEM_SEED",
                entity_type="CORE_HR",
                entity_id=None,
                summary="Initialized enterprise Core HR baseline dataset (employees, org, contracts, benefits, payroll).",
            )
        )

        # 8. Seed Leave Requests + Linked Workflow Requests (testing cross-module hook!)
        sample_requesters = [alex, all_employees[6], all_employees[10], all_employees[14]]
        for idx, req_emp in enumerate(sample_requesters, start=1):
            start_dt = today + timedelta(days=7 * idx)
            end_dt = start_dt + timedelta(days=3)
            wf_id = workflow_hook.submit_request(
                db,
                request_type="LEAVE_REQUEST",
                requester_employee_id=req_emp.id,
                approver_employee_id=req_emp.manager_id or sarah.id,
                title=f"Annual Leave ({req_emp.first_name} {req_emp.last_name} — 4 days)",
                payload={
                    "leave_type": LeaveType.ANNUAL.value,
                    "start_date": start_dt.isoformat(),
                    "end_date": end_dt.isoformat(),
                    "days": 4.0,
                },
            )
            db.add(
                LeaveRequest(
                    employee_id=req_emp.id,
                    leave_type=LeaveType.ANNUAL.value,
                    start_date=start_dt,
                    end_date=end_dt,
                    days=4.0,
                    reason="Planned family break",
                    status=LeaveStatus.PENDING.value,
                    workflow_request_id=wf_id,
                )
            )

        # 8. Seed ATS Job Requisitions & Candidates
        req_specs = [
            ("REQ-2026-01", "Senior Backend Engineer (Python)", "ENG", "ENG-SR", RequisitionStatus.OPEN, 2),
            ("REQ-2026-02", "Full-Stack Software Engineer", "ENG", "ENG-SWE", RequisitionStatus.OPEN, 3),
            ("REQ-2026-03", "Senior Product Manager", "PRD", "PRD-PM", RequisitionStatus.OPEN, 1),
            ("REQ-2026-04", "Enterprise Account Executive", "REV", "REV-AE", RequisitionStatus.OPEN, 2),
            ("REQ-2026-05", "HR Business Partner", "HR", "HR-BP", RequisitionStatus.OPEN, 1),
            ("REQ-2026-06", "Financial Analyst", "FIN", "FIN-ANL", RequisitionStatus.CLOSED, 1),
        ]
        stages_cycle = [
            CandidateStage.APPLIED,
            CandidateStage.SCREENING,
            CandidateStage.INTERVIEW,
            CandidateStage.OFFER,
            CandidateStage.REJECTED,
        ]
        for r_idx, (r_code, title, d_code, p_code, r_status, openings) in enumerate(req_specs):
            req = JobRequisition(
                req_code=r_code,
                title=title,
                department_id=departments[d_code].id,
                position_id=positions[p_code].id,
                status=r_status.value,
                openings=openings,
                opened_date=today - timedelta(days=45 - r_idx * 5),
                closed_date=today - timedelta(days=5) if r_status == RequisitionStatus.CLOSED else None,
            )
            db.add(req)
            db.flush()

            for c_idx in range(5):
                c_stage = (
                    CandidateStage.HIRED
                    if (r_status == RequisitionStatus.CLOSED and c_idx == 0)
                    else stages_cycle[(r_idx + c_idx) % len(stages_cycle)]
                )
                c_name = f"{FIRST_NAMES[(r_idx * 4 + c_idx) % len(FIRST_NAMES)].capitalize()} {LAST_NAMES[(r_idx * 3 + c_idx) % len(LAST_NAMES)]}"
                summary = f"Experienced specialist in {', '.join(dept_skill_map[d_code][:2])} with strong delivery track record."
                if r_idx == 0 and c_idx == 0:
                    summary += "\nPython: 4/5\nTypeScript & React: 2/5\nRelevant experience: 4 years"
                db.add(
                    Candidate(
                        requisition_id=req.id,
                        full_name=c_name,
                        email=f"candidate.{r_idx}.{c_idx}@talent-pool.example",
                        stage=c_stage.value,
                        match_score=float(rng.randint(62, 96)),
                        resume_summary=summary,
                        applied_date=today - timedelta(days=rng.randint(4, 35)),
                        hired_date=today - timedelta(days=6) if c_stage == CandidateStage.HIRED else None,
                    )
                )

        # 9. Seed HR Policy Markdown Documents (for Module 4 HR Copilot)
        policies = [
            (
                "annual-and-sick-leave-policy",
                "Annual, Sick & Parental Leave Policy",
                "Leave & Time Off",
                (
                    "## Annual Leave\nFull-time employees accrue **20 paid vacation days** per calendar year. "
                    "Up to 5 unused days may carry over into Q1 of the following year. Requests exceeding 5 consecutive "
                    "days require both Manager and HR Admin approval.\n\n"
                    "## Sick & Parental Leave\nEmployees receive up to **10 paid sick days** annually and **16 weeks of paid parental leave**."
                ),
            ),
            (
                "hybrid-and-remote-work-policy",
                "Flexible, Hybrid & Remote Work Policy",
                "Workplace",
                (
                    "## Work Arrangements\nRoles are classified as `ONSITE`, `HYBRID` (Tuesday–Thursday core collaboration days), "
                    "or `REMOTE`. Employees may request a work-arrangement change via Employee Self-Service after 90 days of tenure."
                ),
            ),
            (
                "payroll-and-compensation-guide",
                "Payroll Schedule, Overtime & Compensation Review",
                "Payroll & Benefits",
                (
                    "## Payroll Cycle\nSalaries are disbursed monthly on the **28th of each month** (or preceding business day). "
                    "Approved overtime is compensated at **1.5x** hourly equivalent. Annual merit & compa-ratio reviews occur every March."
                ),
            ),
            (
                "benefits-and-learning-stipend",
                "Health Benefits, Wellness & L&D Stipend",
                "Payroll & Benefits",
                (
                    "## Core Benefits & Learning Budget\nAll active employees receive comprehensive medical/dental coverage, "
                    "a **$1,500 annual Learning & Certification stipend**, and wellness reimbursement up to $50/month."
                ),
            ),
            (
                "code-of-conduct-and-ethics",
                "Workplace Code of Conduct & Equal Opportunity",
                "Compliance",
                (
                    "## Respectful Workplace\nWe maintain zero tolerance for harassment or retaliation. "
                    "All AI-assisted talent and compensation recommendations require explicit **human manager/HR review** before action."
                ),
            ),
        ]
        for slug, title, category, md in policies:
            db.add(
                PolicyDocument(
                    slug=slug,
                    title=title,
                    category=category,
                    content_markdown=md,
                )
            )

        # 10. Seed Pulse Survey Responses (for Module 4 Engagement & Sentiment)
        pulse = PulseSurvey(
            title="Q4 2026 Employee Engagement Pulse",
            question="How would you rate your employee experience this quarter?",
            published_by_user_id=demo_users[2].id,
        )
        db.add(pulse)
        db.flush()
        survey_samples = [
            (alex, 5, "Great engineering collaboration and remote flexibility this quarter!", SentimentLabel.POSITIVE),
            (sarah, 4, "Strong team velocity, though hiring for open backend roles is urgent.", SentimentLabel.POSITIVE),
            (all_employees[8], 2, "Heavy overtime over the past two months and unclear promotion timeline.", SentimentLabel.NEGATIVE),
            (all_employees[12], 3, "Tools and workflows are decent, looking forward to updated L&D courses.", SentimentLabel.NEUTRAL),
            (all_employees[18], 5, "Really appreciate the learning stipend and supportive leadership.", SentimentLabel.POSITIVE),
            (all_employees[22], 2, "Compensation feels behind market benchmarks for senior responsibilities.", SentimentLabel.NEGATIVE),
        ]
        for s_emp, rating, comment, label in survey_samples:
            db.add(
                PulseSurveyResponse(
                    survey_id=pulse.id,
                    employee_id=s_emp.id,
                    department_id=s_emp.department_id,
                    survey_title=pulse.title,
                    rating=rating,
                    comment=comment,
                    sentiment_label=label.value,
                )
            )

        # 11. Seed 1 Baseline What-If Scenario (for Module 3)
        db.add(
            SavedScenario(
                name="FY2027 Engineering Expansion (+10% Headcount, +4% Merit)",
                description="Baseline planning scenario seeded in Phase 0.",
                created_by_user_id=demo_users[2].id,  # Marcus (HR Admin)
                parameters_json={
                    "headcount_growth_pct": 10.0,
                    "salary_adjustment_pct": 4.0,
                    "target_department": "ENG",
                },
                results_json={
                    "projected_annual_cost_delta": 940_000.0,
                    "projected_new_hires": 8,
                },
            )
        )

        db.add(
            SavedScenario(
                name="Demo · Engineering weekly allocation",
                description="Example demand and existing commitments for a one-person demo roster.",
                created_by_user_id=demo_users[2].id,
                parameters_json={"allocation": {
                    "department_id": departments["ENG"].id,
                    "skill_id": skills["Python"].id,
                    "required_level": 3,
                    "hours": 6,
                    "week_start": "2026-12-07",
                    "committed_hours": {str(alex.id): 30},
                }},
            )
        )
        # Allocation request with capacity data missing -> Decision Support withholds a recommendation.
        db.add(
            SavedScenario(
                name="Demo · Incomplete allocation (missing capacity data)",
                description="Required skill, hours, week and current commitments are not recorded yet.",
                created_by_user_id=demo_users[2].id,
                parameters_json={"allocation": {
                    "department_id": departments["ENG"].id,
                    "required_level": 3,
                }},
            )
        )
        db.commit()
        print(
            f"[seed] Successfully seeded {len(all_employees)} employees, "
            f"{len(departments)} departments, {len(positions)} positions, "
            f"{len(skills)} skills, and 3 demo personas into {ACTIVE_DATABASE_URL}."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed HRM Phase 0 database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop existing tables and recreate fresh seeded data.",
    )
    args = parser.parse_args()
    seed_database(reset=args.reset)


if __name__ == "__main__":
    main()
