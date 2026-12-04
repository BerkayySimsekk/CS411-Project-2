"""1.2.4 Payroll & Benefits Administration Service Layer."""

import calendar
import csv
from datetime import date, timedelta
import io

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import EmploymentStatus
from app.core.events import event_bus
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_self, record_audit_log
from app.modules.core_hr.models import (
    AttendanceLog,
    BenefitPlan,
    Employee,
    EmployeeBenefit,
    PayrollRecord,
)
from app.modules.core_hr.schemas import (
    BenefitPlanCreate,
    BenefitPlanOut,
    DepartmentStatutoryBreakdown,
    EmployeeBenefitCreate,
    EmployeeBenefitOut,
    PayrollRecordOut,
    PayrollRunRequest,
    PayrollRunResultOut,
    StatutoryReportOut,
)


def _calculate_progressive_monthly_tax(gross_monthly: float) -> float:
    """Progressive monthly income tax brackets for realistic payroll computation."""
    if gross_monthly <= 0:
        return 0.0
    tax = 0.0
    bracket_1 = min(gross_monthly, 5_000.0)
    tax += bracket_1 * 0.12
    if gross_monthly > 5_000.0:
        bracket_2 = min(gross_monthly - 5_000.0, 5_000.0)
        tax += bracket_2 * 0.18
    if gross_monthly > 10_000.0:
        tax += (gross_monthly - 10_000.0) * 0.24
    return round(tax, 2)


def _calculate_social_security(gross_monthly: float) -> float:
    """6.2% statutory social security contribution capped at $14,000/month taxable wages."""
    return round(min(max(gross_monthly, 0.0), 14_000.0) * 0.062, 2)


def _period_date_bounds(pay_period: str) -> tuple[date, date]:
    year_str, month_str = pay_period.split("-")
    year, month = int(year_str), int(month_str)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def _payroll_to_out(rec: PayrollRecord, emp: Employee) -> PayrollRecordOut:
    gross = (
        rec.gross_pay
        if rec.gross_pay is not None
        else round(rec.base_pay + rec.overtime_pay + rec.bonus, 2)
    )
    return PayrollRecordOut(
        id=rec.id,
        employee_id=rec.employee_id,
        employee_code=emp.employee_code,
        employee_name=f"{emp.first_name} {emp.last_name}",
        department_name=emp.department.name if emp.department else "Unknown",
        position_title=emp.position.title if emp.position else "Unknown",
        pay_period=rec.pay_period,
        base_pay=rec.base_pay,
        overtime_pay=rec.overtime_pay,
        bonus=rec.bonus,
        gross_pay=gross,
        tax_withheld=rec.tax_withheld,
        social_security=rec.social_security,
        benefit_deductions=rec.benefit_deductions,
        employer_benefit_cost=rec.employer_benefit_cost,
        deductions=rec.deductions,
        net_pay=rec.net_pay,
        paid_date=rec.paid_date,
        status=rec.status,
    )


def list_benefit_plans(db: Session, *, active_only: bool = False) -> list[BenefitPlanOut]:
    stmt = select(BenefitPlan).order_by(BenefitPlan.category.asc(), BenefitPlan.name.asc())
    if active_only:
        stmt = stmt.where(BenefitPlan.is_active.is_(True))
    plans = db.scalars(stmt).all()

    enrolled_rows = db.execute(
        select(EmployeeBenefit.benefit_plan_id, func.count(EmployeeBenefit.id).label("cnt"))
        .where(EmployeeBenefit.status == "ACTIVE")
        .group_by(EmployeeBenefit.benefit_plan_id)
    ).all()
    enrolled_map = {r.benefit_plan_id: int(r.cnt) for r in enrolled_rows}

    return [
        BenefitPlanOut(
            id=p.id,
            code=p.code,
            name=p.name,
            category=p.category,
            description=p.description,
            employer_monthly_cost=p.employer_monthly_cost,
            employee_monthly_cost=p.employee_monthly_cost,
            is_active=p.is_active,
            enrolled_count=enrolled_map.get(p.id, 0),
        )
        for p in plans
    ]


def create_benefit_plan(
    db: Session, payload: BenefitPlanCreate, current_user: User
) -> BenefitPlanOut:
    code = payload.code.strip().upper()
    name = payload.name.strip()
    if db.scalar(select(BenefitPlan.id).where(BenefitPlan.code == code)) is not None:
        raise HTTPException(status_code=409, detail=f"Benefit plan code '{code}' already exists.")
    if db.scalar(select(BenefitPlan.id).where(BenefitPlan.name == name)) is not None:
        raise HTTPException(status_code=409, detail=f"Benefit plan name '{name}' already exists.")

    plan = BenefitPlan(
        code=code,
        name=name,
        category=payload.category,
        description=payload.description,
        employer_monthly_cost=payload.employer_monthly_cost,
        employee_monthly_cost=payload.employee_monthly_cost,
        is_active=payload.is_active,
    )
    db.add(plan)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        action="BENEFIT_PLAN_CREATED",
        entity_type="BenefitPlan",
        entity_id=plan.id,
        summary=f"Created benefit plan {plan.code} ({plan.name}).",
    )
    db.commit()
    return next(p for p in list_benefit_plans(db) if p.id == plan.id)


def list_employee_benefits(
    db: Session,
    current_user: User,
    *,
    employee_id: int | None = None,
) -> list[EmployeeBenefitOut]:
    if not is_hr_admin(current_user):
        if employee_id is not None and not is_self(current_user, employee_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own benefit enrollments.",
            )
        employee_id = current_user.employee_id

    stmt = (
        select(EmployeeBenefit, Employee, BenefitPlan)
        .join(Employee, EmployeeBenefit.employee_id == Employee.id)
        .join(BenefitPlan, EmployeeBenefit.benefit_plan_id == BenefitPlan.id)
        .where(EmployeeBenefit.status == "ACTIVE")
    )
    if employee_id is not None:
        stmt = stmt.where(EmployeeBenefit.employee_id == employee_id)

    rows = db.execute(stmt.order_by(Employee.employee_code.asc(), BenefitPlan.name.asc())).all()
    return [
        EmployeeBenefitOut(
            id=eb.id,
            employee_id=eb.employee_id,
            employee_name=f"{emp.first_name} {emp.last_name}",
            benefit_plan_id=eb.benefit_plan_id,
            plan_code=bp.code,
            plan_name=bp.name,
            category=bp.category,
            coverage_tier=eb.coverage_tier,
            employer_monthly_cost=bp.employer_monthly_cost,
            employee_monthly_cost=bp.employee_monthly_cost,
            enrolled_date=eb.enrolled_date,
            status=eb.status,
        )
        for eb, emp, bp in rows
    ]


def enroll_employee_benefit(
    db: Session, payload: EmployeeBenefitCreate, current_user: User
) -> EmployeeBenefitOut:
    if not is_hr_admin(current_user) and not is_self(current_user, payload.employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR Admins or the employee themselves can enroll in benefit plans.",
        )

    emp = db.get(Employee, payload.employee_id)
    plan = db.get(BenefitPlan, payload.benefit_plan_id)
    if emp is None or plan is None:
        raise HTTPException(status_code=404, detail="Employee or Benefit Plan not found.")
    if not plan.is_active:
        raise HTTPException(status_code=400, detail="Cannot enroll in an inactive benefit plan.")

    existing = db.scalar(
        select(EmployeeBenefit).where(
            EmployeeBenefit.employee_id == payload.employee_id,
            EmployeeBenefit.benefit_plan_id == payload.benefit_plan_id,
            EmployeeBenefit.status == "ACTIVE",
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee is already enrolled in this benefit plan.",
        )

    eb = EmployeeBenefit(
        employee_id=payload.employee_id,
        benefit_plan_id=payload.benefit_plan_id,
        coverage_tier=payload.coverage_tier,
        enrolled_date=payload.enrolled_date or date.today(),
        status="ACTIVE",
    )
    db.add(eb)
    record_audit_log(
        db,
        user=current_user,
        action="BENEFIT_ENROLLED",
        entity_type="EmployeeBenefit",
        entity_id=emp.id,
        summary=f"Enrolled {emp.employee_code} in {plan.code} ({payload.coverage_tier}).",
    )
    db.commit()
    db.refresh(eb)

    return EmployeeBenefitOut(
        id=eb.id,
        employee_id=eb.employee_id,
        employee_name=f"{emp.first_name} {emp.last_name}",
        benefit_plan_id=eb.benefit_plan_id,
        plan_code=plan.code,
        plan_name=plan.name,
        category=plan.category,
        coverage_tier=eb.coverage_tier,
        employer_monthly_cost=plan.employer_monthly_cost,
        employee_monthly_cost=plan.employee_monthly_cost,
        enrolled_date=eb.enrolled_date,
        status=eb.status,
    )


def cancel_employee_benefit(
    db: Session, enrollment_id: int, current_user: User
) -> None:
    eb = db.get(EmployeeBenefit, enrollment_id)
    if eb is None:
        raise HTTPException(status_code=404, detail="Benefit enrollment not found.")
    if not is_hr_admin(current_user) and not is_self(current_user, eb.employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to cancel this enrollment.",
        )
    eb.status = "CANCELLED"
    record_audit_log(
        db,
        user=current_user,
        action="BENEFIT_CANCELLED",
        entity_type="EmployeeBenefit",
        entity_id=eb.employee_id,
        summary=f"Cancelled benefit enrollment #{eb.id}.",
    )
    db.commit()


def run_payroll(
    db: Session, payload: PayrollRunRequest, current_user: User
) -> PayrollRunResultOut:
    period_start, period_end = _period_date_bounds(payload.pay_period)
    today = date.today()
    current_month_start = date(today.year, today.month, 1)
    next_month_start = (current_month_start + timedelta(days=32)).replace(day=1)
    if period_start > next_month_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payroll period {payload.pay_period} is too far in the future. You can preview up to {next_month_start:%Y-%m}.",
        )
    if not payload.dry_run and period_start > current_month_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payroll period {payload.pay_period} has not started yet and cannot be finalized. Use Preview Dry-Run instead.",
        )
    if payload.paid_date is not None and payload.finalize and payload.paid_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A finalized payroll cannot be marked as paid on a future date.",
        )
    scheduled_pay_date = date(period_start.year, period_start.month, min(28, period_end.day))
    # Finalized runs are disbursed now, so they can never carry a future paid date.
    paid_date = payload.paid_date or (
        min(scheduled_pay_date, today) if payload.finalize else scheduled_pay_date
    )

    existing_finalized = db.scalar(
        select(func.count(PayrollRecord.id)).where(
            PayrollRecord.pay_period == payload.pay_period,
            PayrollRecord.status.in_(["FINALIZED", "PAID"]),
        )
    ) or 0
    if existing_finalized > 0 and not payload.dry_run:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Payroll period {payload.pay_period} has already been finalized ({existing_finalized} records). Duplicate payroll runs are blocked.",
        )

    employees = db.scalars(
        select(Employee)
        .options(joinedload(Employee.department), joinedload(Employee.position))
        .where(
            Employee.status.in_(
                [EmploymentStatus.ACTIVE.value, EmploymentStatus.ON_LEAVE.value]
            )
        )
        .order_by(Employee.employee_code.asc())
    ).all()

    # Aggregate overtime hours per employee in this pay period
    ot_rows = db.execute(
        select(
            AttendanceLog.employee_id,
            func.coalesce(func.sum(AttendanceLog.overtime_hours), 0.0).label("ot"),
        )
        .where(
            AttendanceLog.work_date >= period_start,
            AttendanceLog.work_date <= period_end,
        )
        .group_by(AttendanceLog.employee_id)
    ).all()
    ot_map = {r.employee_id: float(r.ot) for r in ot_rows}

    # Aggregate active benefit costs per employee
    ben_rows = db.execute(
        select(
            EmployeeBenefit.employee_id,
            func.coalesce(func.sum(BenefitPlan.employee_monthly_cost), 0.0).label("emp_cost"),
            func.coalesce(func.sum(BenefitPlan.employer_monthly_cost), 0.0).label("empr_cost"),
        )
        .join(BenefitPlan, EmployeeBenefit.benefit_plan_id == BenefitPlan.id)
        .where(EmployeeBenefit.status == "ACTIVE")
        .group_by(EmployeeBenefit.employee_id)
    ).all()
    emp_ben_map = {r.employee_id: float(r.emp_cost) for r in ben_rows}
    empr_ben_map = {r.employee_id: float(r.empr_cost) for r in ben_rows}

    if not payload.dry_run:
        # Clean up any prior DRAFT rows for the period before persisting
        drafts = db.scalars(
            select(PayrollRecord).where(
                PayrollRecord.pay_period == payload.pay_period,
                PayrollRecord.status == "DRAFT",
            )
        ).all()
        for d in drafts:
            db.delete(d)
        db.flush()

    target_status = "PAID" if payload.finalize else "DRAFT"
    computed_out: list[PayrollRecordOut] = []

    for emp in employees:
        base_pay = round(emp.base_salary / 12.0, 2)
        hourly_rate = emp.base_salary / 2080.0
        ot_hours = ot_map.get(emp.id, 0.0)
        overtime_pay = round(ot_hours * hourly_rate * 1.5, 2)
        explicit_bonus = float(payload.bonus_by_employee.get(emp.id, 0.0))
        pct_bonus = base_pay * (payload.default_bonus_pct / 100.0)
        bonus = round(explicit_bonus + pct_bonus, 2)

        gross_pay = round(base_pay + overtime_pay + bonus, 2)
        tax_withheld = _calculate_progressive_monthly_tax(gross_pay)
        social_security = _calculate_social_security(gross_pay)
        benefit_ded = round(emp_ben_map.get(emp.id, 0.0), 2)
        employer_ben = round(empr_ben_map.get(emp.id, 0.0), 2)
        total_ded = round(tax_withheld + social_security + benefit_ded, 2)
        net_pay = round(max(gross_pay - total_ded, 0.0), 2)

        rec_id: int | None = None
        if not payload.dry_run:
            rec = PayrollRecord(
                employee_id=emp.id,
                pay_period=payload.pay_period,
                base_pay=base_pay,
                overtime_pay=overtime_pay,
                bonus=bonus,
                deductions=total_ded,
                net_pay=net_pay,
                paid_date=paid_date,
                gross_pay=gross_pay,
                tax_withheld=tax_withheld,
                social_security=social_security,
                benefit_deductions=benefit_ded,
                employer_benefit_cost=employer_ben,
                status=target_status,
            )
            db.add(rec)
            db.flush()
            rec_id = rec.id

        computed_out.append(
            PayrollRecordOut(
                id=rec_id,
                employee_id=emp.id,
                employee_code=emp.employee_code,
                employee_name=f"{emp.first_name} {emp.last_name}",
                department_name=emp.department.name if emp.department else "Unknown",
                position_title=emp.position.title if emp.position else "Unknown",
                pay_period=payload.pay_period,
                base_pay=base_pay,
                overtime_pay=overtime_pay,
                bonus=bonus,
                gross_pay=gross_pay,
                tax_withheld=tax_withheld,
                social_security=social_security,
                benefit_deductions=benefit_ded,
                employer_benefit_cost=employer_ben,
                deductions=total_ded,
                net_pay=net_pay,
                paid_date=paid_date,
                status="PREVIEW" if payload.dry_run else target_status,
            )
        )

    total_gross = round(sum(r.gross_pay for r in computed_out), 2)
    total_tax = round(sum(r.tax_withheld for r in computed_out), 2)
    total_ss = round(sum(r.social_security for r in computed_out), 2)
    total_ben_ded = round(sum(r.benefit_deductions for r in computed_out), 2)
    total_empr_ben = round(sum(r.employer_benefit_cost for r in computed_out), 2)
    total_net = round(sum(r.net_pay for r in computed_out), 2)

    if not payload.dry_run:
        record_audit_log(
            db,
            user=current_user,
            action="PAYROLL_RUN",
            entity_type="PayrollRecord",
            entity_id=None,
            summary=f"Executed payroll run for {payload.pay_period} ({target_status}): {len(computed_out)} employees, gross ${total_gross:,.2f}, net ${total_net:,.2f}.",
        )
        db.commit()
        event_bus.publish(
            "payroll.run_completed",
            {
                "pay_period": payload.pay_period,
                "employee_count": len(computed_out),
                "total_gross_pay": total_gross,
                "total_net_pay": total_net,
                "status": target_status,
            },
            db=db,
        )

    return PayrollRunResultOut(
        pay_period=payload.pay_period,
        dry_run=payload.dry_run,
        employee_count=len(computed_out),
        total_gross_pay=total_gross,
        total_tax_withheld=total_tax,
        total_social_security=total_ss,
        total_benefit_deductions=total_ben_ded,
        total_employer_benefit_cost=total_empr_ben,
        total_net_pay=total_net,
        records=computed_out,
    )


def list_payroll_records(
    db: Session,
    current_user: User,
    *,
    pay_period: str | None = None,
    employee_id: int | None = None,
    limit: int = 200,
) -> list[PayrollRecordOut]:
    if not is_hr_admin(current_user):
        if employee_id is not None and not is_self(current_user, employee_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees and managers can only view their own payslips.",
            )
        employee_id = current_user.employee_id

    stmt = (
        select(PayrollRecord, Employee)
        .join(Employee, PayrollRecord.employee_id == Employee.id)
        .options(joinedload(Employee.department), joinedload(Employee.position))
    )
    if pay_period:
        stmt = stmt.where(PayrollRecord.pay_period == pay_period)
    if employee_id is not None:
        stmt = stmt.where(PayrollRecord.employee_id == employee_id)

    rows = db.execute(
        stmt.order_by(PayrollRecord.pay_period.desc(), Employee.employee_code.asc()).limit(limit)
    ).all()
    return [_payroll_to_out(rec, emp) for rec, emp in rows]


def get_payslip(
    db: Session, record_id: int, current_user: User
) -> PayrollRecordOut:
    row = db.execute(
        select(PayrollRecord, Employee)
        .join(Employee, PayrollRecord.employee_id == Employee.id)
        .options(joinedload(Employee.department), joinedload(Employee.position))
        .where(PayrollRecord.id == record_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Payslip record not found.")

    rec, emp = row
    if not is_hr_admin(current_user) and not is_self(current_user, rec.employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view another employee's payslip.",
        )
    return _payroll_to_out(rec, emp)


def list_payroll_periods(db: Session) -> list[str]:
    periods = db.scalars(
        select(PayrollRecord.pay_period)
        .distinct()
        .order_by(PayrollRecord.pay_period.desc())
    ).all()
    return list(periods)


def get_statutory_report(db: Session, pay_period: str) -> StatutoryReportOut:
    rows = db.execute(
        select(PayrollRecord, Employee)
        .join(Employee, PayrollRecord.employee_id == Employee.id)
        .options(joinedload(Employee.department))
        .where(PayrollRecord.pay_period == pay_period)
    ).all()
    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No payroll records found for period '{pay_period}'.",
        )

    dept_buckets: dict[int, dict[str, float | int | str]] = {}
    for rec, emp in rows:
        d_id = emp.department_id
        d_name = emp.department.name if emp.department else "Unknown"
        gross = (
            rec.gross_pay
            if rec.gross_pay is not None
            else round(rec.base_pay + rec.overtime_pay + rec.bonus, 2)
        )
        bucket = dept_buckets.setdefault(
            d_id,
            {
                "department_id": d_id,
                "department_name": d_name,
                "employee_count": 0,
                "total_gross": 0.0,
                "total_tax": 0.0,
                "total_social_security": 0.0,
                "total_benefit_deductions": 0.0,
                "total_employer_benefits": 0.0,
                "total_net": 0.0,
            },
        )
        bucket["employee_count"] = int(bucket["employee_count"]) + 1
        bucket["total_gross"] = float(bucket["total_gross"]) + gross
        bucket["total_tax"] = float(bucket["total_tax"]) + rec.tax_withheld
        bucket["total_social_security"] = (
            float(bucket["total_social_security"]) + rec.social_security
        )
        bucket["total_benefit_deductions"] = (
            float(bucket["total_benefit_deductions"]) + rec.benefit_deductions
        )
        bucket["total_employer_benefits"] = (
            float(bucket["total_employer_benefits"]) + rec.employer_benefit_cost
        )
        bucket["total_net"] = float(bucket["total_net"]) + rec.net_pay

    dept_out = [
        DepartmentStatutoryBreakdown(
            department_id=int(b["department_id"]),
            department_name=str(b["department_name"]),
            employee_count=int(b["employee_count"]),
            total_gross=round(float(b["total_gross"]), 2),
            total_tax=round(float(b["total_tax"]), 2),
            total_social_security=round(float(b["total_social_security"]), 2),
            total_benefit_deductions=round(float(b["total_benefit_deductions"]), 2),
            total_employer_benefits=round(float(b["total_employer_benefits"]), 2),
            total_net=round(float(b["total_net"]), 2),
        )
        for b in sorted(dept_buckets.values(), key=lambda x: str(x["department_name"]))
    ]

    return StatutoryReportOut(
        pay_period=pay_period,
        employee_count=sum(d.employee_count for d in dept_out),
        total_gross_payroll=round(sum(d.total_gross for d in dept_out), 2),
        total_income_tax_withheld=round(sum(d.total_tax for d in dept_out), 2),
        total_social_security=round(sum(d.total_social_security for d in dept_out), 2),
        total_employee_benefits=round(sum(d.total_benefit_deductions for d in dept_out), 2),
        total_employer_benefits=round(sum(d.total_employer_benefits for d in dept_out), 2),
        total_net_disbursed=round(sum(d.total_net for d in dept_out), 2),
        departments=dept_out,
    )


def export_statutory_report_csv(db: Session, pay_period: str) -> str:
    report = get_statutory_report(db, pay_period)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Pay Period",
            "Department",
            "Employee Count",
            "Gross Payroll",
            "Income Tax Withheld",
            "Social Security",
            "Employee Benefit Deductions",
            "Employer Benefit Contributions",
            "Net Disbursed",
        ]
    )
    for d in report.departments:
        writer.writerow(
            [
                report.pay_period,
                d.department_name,
                d.employee_count,
                f"{d.total_gross:.2f}",
                f"{d.total_tax:.2f}",
                f"{d.total_social_security:.2f}",
                f"{d.total_benefit_deductions:.2f}",
                f"{d.total_employer_benefits:.2f}",
                f"{d.total_net:.2f}",
            ]
        )
    writer.writerow(
        [
            report.pay_period,
            "TOTAL",
            report.employee_count,
            f"{report.total_gross_payroll:.2f}",
            f"{report.total_income_tax_withheld:.2f}",
            f"{report.total_social_security:.2f}",
            f"{report.total_employee_benefits:.2f}",
            f"{report.total_employer_benefits:.2f}",
            f"{report.total_net_disbursed:.2f}",
        ]
    )
    return buf.getvalue()
