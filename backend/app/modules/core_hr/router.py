"""Module 1 (Core HR & Workforce Administration) FastAPI Router."""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.security import get_current_user, require_roles
from app.modules.auth.models import User
from app.modules.core_hr import (
    ess_service,
    hris_service,
    org_service,
    payroll_service,
    time_leave_service,
)
from app.modules.core_hr.schemas import (
    AttendanceClockInRequest,
    AttendanceClockOutRequest,
    AttendanceLogOut,
    AttendanceManualCreate,
    AttendanceSummaryOut,
    BenefitPlanCreate,
    BenefitPlanOut,
    CoreHrAuditLogOut,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    EmployeeBenefitCreate,
    EmployeeBenefitOut,
    EmployeeCreate,
    EmployeeDocumentOut,
    EmployeeProfileOut,
    EmployeeUpdate,
    EmploymentContractCreate,
    EmploymentContractOut,
    EssDashboardOut,
    EssRequestCreate,
    EssRequestDecision,
    EssRequestOut,
    EssSelfProfileUpdate,
    JobHistoryCreate,
    JobHistoryOut,
    LeaveBalanceOut,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestOut,
    ModuleStarterSummaryOut,
    OrgChartResponse,
    PaginatedEmployeesOut,
    PayrollRecordOut,
    PayrollRunRequest,
    PayrollRunResultOut,
    PositionCreate,
    PositionOut,
    PositionUpdate,
    QualificationCreate,
    QualificationOut,
    StatutoryReportOut,
)
from app.modules.core_hr.service import get_core_hr_starter_summary
from app.modules.core_hr.workflow_sync import register_core_hr_event_subscribers

register_core_hr_event_subscribers()

router = APIRouter(prefix="/core-hr", tags=["Module 1: Core HR & Workforce Administration"])


# ---------------------------------------------------------------------------
# Phase 0 Starter Summary (Preserved contract for WorkspaceHomePage & tests)
# ---------------------------------------------------------------------------
@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_core_hr_starter_summary(db, current_user)


# ---------------------------------------------------------------------------
# 1.2.1 Employee Information Management (HRIS)
# ---------------------------------------------------------------------------
@router.get("/employees", response_model=PaginatedEmployeesOut)
def list_employees(
    search: str | None = Query(default=None),
    department_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    work_arrangement: str | None = Query(default=None),
    manager_id: int | None = Query(default=None),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> PaginatedEmployeesOut:
    return hris_service.list_employees(
        db,
        search=search,
        department_id=department_id,
        status_filter=status_filter,
        work_arrangement=work_arrangement,
        manager_id=manager_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/employees",
    response_model=EmployeeProfileOut,
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> EmployeeProfileOut:
    return hris_service.create_employee(db, payload, current_user)


@router.get("/employees/{employee_id}", response_model=EmployeeProfileOut)
def get_employee_profile(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EmployeeProfileOut:
    return hris_service.get_employee_profile(db, employee_id, current_user)


@router.patch("/employees/{employee_id}", response_model=EmployeeProfileOut)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> EmployeeProfileOut:
    return hris_service.update_employee(db, employee_id, payload, current_user)


@router.post(
    "/employees/{employee_id}/contracts",
    response_model=EmploymentContractOut,
    status_code=status.HTTP_201_CREATED,
)
def add_employee_contract(
    employee_id: int,
    payload: EmploymentContractCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> EmploymentContractOut:
    return hris_service.add_contract(db, employee_id, payload, current_user)


@router.post(
    "/employees/{employee_id}/job-history",
    response_model=JobHistoryOut,
    status_code=status.HTTP_201_CREATED,
)
def add_employee_job_history(
    employee_id: int,
    payload: JobHistoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> JobHistoryOut:
    return hris_service.add_job_history(db, employee_id, payload, current_user)


@router.post(
    "/employees/{employee_id}/qualifications",
    response_model=QualificationOut,
    status_code=status.HTTP_201_CREATED,
)
def add_employee_qualification(
    employee_id: int,
    payload: QualificationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QualificationOut:
    return hris_service.add_qualification(db, employee_id, payload, current_user)


@router.delete(
    "/employees/{employee_id}/qualifications/{qualification_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_employee_qualification(
    employee_id: int,
    qualification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    hris_service.delete_qualification(db, employee_id, qualification_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/employees/{employee_id}/documents",
    response_model=EmployeeDocumentOut,
    status_code=status.HTTP_201_CREATED,
)
def upload_employee_document(
    employee_id: int,
    title: str = Form(...),
    category: str = Form("OTHER"),
    is_confidential: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EmployeeDocumentOut:
    return hris_service.upload_employee_document(
        db,
        employee_id=employee_id,
        title=title,
        category=category,
        is_confidential=is_confidential,
        upload_file=file,
        current_user=current_user,
    )


@router.get("/documents/{document_id}/download")
def download_employee_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    doc, abs_path = hris_service.get_document_for_download(db, document_id, current_user)
    return FileResponse(
        path=str(abs_path),
        media_type=doc.mime_type,
        filename=doc.file_name,
    )


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_employee_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    hris_service.delete_employee_document(db, document_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 1.2.2 Organization & Position Management
# ---------------------------------------------------------------------------
@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DepartmentOut]:
    return org_service.list_departments(db, current_user)


@router.post(
    "/departments",
    response_model=DepartmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> DepartmentOut:
    return org_service.create_department(db, payload, current_user)


@router.patch("/departments/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> DepartmentOut:
    return org_service.update_department(db, department_id, payload, current_user)


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> Response:
    org_service.delete_department(db, department_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/positions", response_model=list[PositionOut])
def list_positions(
    department_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PositionOut]:
    return org_service.list_positions(db, current_user, department_id=department_id)


@router.post(
    "/positions",
    response_model=PositionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_position(
    payload: PositionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> PositionOut:
    return org_service.create_position(db, payload, current_user)


@router.patch("/positions/{position_id}", response_model=PositionOut)
def update_position(
    position_id: int,
    payload: PositionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> PositionOut:
    return org_service.update_position(db, position_id, payload, current_user)


@router.delete("/positions/{position_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_position(
    position_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> Response:
    org_service.delete_position(db, position_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/org-chart", response_model=OrgChartResponse)
def get_org_chart(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrgChartResponse:
    return org_service.get_org_chart(db, current_user)


# ---------------------------------------------------------------------------
# 1.2.3 Time, Attendance & Leave Management
# ---------------------------------------------------------------------------
@router.post(
    "/attendance/clock-in",
    response_model=AttendanceLogOut,
    status_code=status.HTTP_201_CREATED,
)
def attendance_clock_in(
    payload: AttendanceClockInRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceLogOut:
    return time_leave_service.clock_in(db, payload, current_user)


@router.post("/attendance/clock-out", response_model=AttendanceLogOut)
def attendance_clock_out(
    payload: AttendanceClockOutRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceLogOut:
    return time_leave_service.clock_out(db, payload, current_user)


@router.post(
    "/attendance",
    response_model=AttendanceLogOut,
    status_code=status.HTTP_201_CREATED,
)
def log_manual_attendance(
    payload: AttendanceManualCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER, Role.HR_ADMIN)),
) -> AttendanceLogOut:
    return time_leave_service.log_manual_attendance(db, payload, current_user)


@router.get("/attendance", response_model=list[AttendanceLogOut])
def list_attendance(
    employee_id: int | None = Query(default=None),
    department_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[AttendanceLogOut]:
    return time_leave_service.list_attendance(
        db,
        current_user,
        employee_id=employee_id,
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )


@router.get("/attendance/summary", response_model=AttendanceSummaryOut)
def get_attendance_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AttendanceSummaryOut:
    return time_leave_service.get_attendance_summary(db, current_user)


@router.get("/leaves", response_model=list[LeaveRequestOut])
def list_leaves(
    scope: str = Query(default="visible", pattern="^(mine|team|visible)$"),
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LeaveRequestOut]:
    return time_leave_service.list_leave_requests(
        db, current_user, scope=scope, status_filter=status_filter
    )


@router.get("/leaves/balance/{employee_id}", response_model=LeaveBalanceOut)
def get_leave_balance(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeaveBalanceOut:
    return time_leave_service.get_leave_balance(db, employee_id, current_user)


@router.post(
    "/leaves",
    response_model=LeaveRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_leave(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeaveRequestOut:
    return time_leave_service.submit_leave_request(db, payload, current_user)


@router.post("/leaves/{leave_id}/decide", response_model=LeaveRequestOut)
def decide_leave(
    leave_id: int,
    payload: LeaveDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER, Role.HR_ADMIN)),
) -> LeaveRequestOut:
    return time_leave_service.decide_leave_request(db, leave_id, payload, current_user)


@router.delete("/leaves/{leave_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    time_leave_service.cancel_leave_request(db, leave_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# 1.2.4 Payroll & Benefits Administration
# ---------------------------------------------------------------------------
@router.get("/benefits/plans", response_model=list[BenefitPlanOut])
def list_benefit_plans(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> list[BenefitPlanOut]:
    return payroll_service.list_benefit_plans(db, active_only=active_only)


@router.post(
    "/benefits/plans",
    response_model=BenefitPlanOut,
    status_code=status.HTTP_201_CREATED,
)
def create_benefit_plan(
    payload: BenefitPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> BenefitPlanOut:
    return payroll_service.create_benefit_plan(db, payload, current_user)


@router.get("/benefits/enrollments", response_model=list[EmployeeBenefitOut])
def list_benefit_enrollments(
    employee_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[EmployeeBenefitOut]:
    return payroll_service.list_employee_benefits(db, current_user, employee_id=employee_id)


@router.post(
    "/benefits/enrollments",
    response_model=EmployeeBenefitOut,
    status_code=status.HTTP_201_CREATED,
)
def enroll_benefit(
    payload: EmployeeBenefitCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EmployeeBenefitOut:
    return payroll_service.enroll_employee_benefit(db, payload, current_user)


@router.delete(
    "/benefits/enrollments/{enrollment_id}", status_code=status.HTTP_204_NO_CONTENT
)
def cancel_benefit(
    enrollment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    payroll_service.cancel_employee_benefit(db, enrollment_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/payroll/periods", response_model=list[str])
def list_payroll_periods(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> list[str]:
    return payroll_service.list_payroll_periods(db)


@router.get("/payroll/records", response_model=list[PayrollRecordOut])
def list_payroll_records(
    pay_period: str | None = Query(default=None),
    employee_id: int | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PayrollRecordOut]:
    return payroll_service.list_payroll_records(
        db, current_user, pay_period=pay_period, employee_id=employee_id, limit=limit
    )


@router.get("/payroll/records/{record_id}", response_model=PayrollRecordOut)
def get_payslip(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PayrollRecordOut:
    return payroll_service.get_payslip(db, record_id, current_user)


@router.post("/payroll/run", response_model=PayrollRunResultOut)
def run_payroll(
    payload: PayrollRunRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> PayrollRunResultOut:
    return payroll_service.run_payroll(db, payload, current_user)


@router.get("/payroll/statutory-report", response_model=StatutoryReportOut)
def get_statutory_report(
    pay_period: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> StatutoryReportOut:
    return payroll_service.get_statutory_report(db, pay_period)


@router.get("/payroll/statutory-report/csv")
def export_statutory_report_csv(
    pay_period: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> Response:
    csv_body = payroll_service.export_statutory_report_csv(db, pay_period)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="statutory_payroll_{pay_period}.csv"'
        },
    )


# ---------------------------------------------------------------------------
# 1.2.5 Employee Self-Service (ESS) & Security Audit Log
# ---------------------------------------------------------------------------
@router.get("/ess/dashboard", response_model=EssDashboardOut)
def get_ess_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EssDashboardOut:
    return ess_service.get_ess_dashboard(db, current_user)


@router.patch("/ess/profile", response_model=EmployeeProfileOut)
def update_my_ess_profile(
    payload: EssSelfProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EmployeeProfileOut:
    return ess_service.update_my_profile(db, payload, current_user)


@router.get("/ess/requests", response_model=list[EssRequestOut])
def list_ess_requests(
    scope: str = Query(default="mine", pattern="^(mine|team|all)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[EssRequestOut]:
    return ess_service.list_ess_requests(db, current_user, scope=scope)


@router.post(
    "/ess/requests",
    response_model=EssRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def submit_ess_request(
    payload: EssRequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EssRequestOut:
    return ess_service.submit_ess_request(db, payload, current_user)


@router.post("/ess/requests/{request_id}/decide", response_model=EssRequestOut)
def decide_ess_request(
    request_id: int,
    payload: EssRequestDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER, Role.HR_ADMIN)),
) -> EssRequestOut:
    return ess_service.decide_ess_request(db, request_id, payload, current_user)


@router.get("/audit-logs", response_model=list[CoreHrAuditLogOut])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> list[CoreHrAuditLogOut]:
    return ess_service.list_audit_logs(db, limit=limit)
