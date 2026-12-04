"""module1_core_hr_extensions

Revision ID: 9c4a2e71b801
Revises: 5f71243dc0c3
Create Date: 2026-12-04 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "9c4a2e71b801"
down_revision: Union[str, None] = "5f71243dc0c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Extend anchor tables with nullable/defaulted columns
    with op.batch_alter_table("departments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("parent_department_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("head_employee_id", sa.Integer(), nullable=True))
        batch_op.create_index(batch_op.f("ix_departments_parent_department_id"), ["parent_department_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_departments_head_employee_id"), ["head_employee_id"], unique=False)
        batch_op.create_foreign_key("fk_departments_parent_department_id", "departments", ["parent_department_id"], ["id"])
        batch_op.create_foreign_key("fk_departments_head_employee_id", "employees", ["head_employee_id"], ["id"])

    with op.batch_alter_table("positions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False))

    with op.batch_alter_table("employees", schema=None) as batch_op:
        batch_op.add_column(sa.Column("date_of_birth", sa.Date(), nullable=True))
        batch_op.add_column(sa.Column("address", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("emergency_contact_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("emergency_contact_phone", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("national_id_masked", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("sick_leave_balance", sa.Float(), server_default="10.0", nullable=False))

    with op.batch_alter_table("leave_requests", schema=None) as batch_op:
        batch_op.add_column(sa.Column("reviewed_by_employee_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("review_comment", sa.Text(), nullable=True))
        batch_op.create_foreign_key("fk_leave_requests_reviewed_by", "employees", ["reviewed_by_employee_id"], ["id"])

    with op.batch_alter_table("attendance_logs", schema=None) as batch_op:
        batch_op.add_column(sa.Column("clock_in_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("clock_out_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("work_arrangement", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("notes", sa.String(length=255), nullable=True))

    with op.batch_alter_table("payroll_records", schema=None) as batch_op:
        batch_op.add_column(sa.Column("gross_pay", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("tax_withheld", sa.Float(), server_default="0.0", nullable=False))
        batch_op.add_column(sa.Column("social_security", sa.Float(), server_default="0.0", nullable=False))
        batch_op.add_column(sa.Column("benefit_deductions", sa.Float(), server_default="0.0", nullable=False))
        batch_op.add_column(sa.Column("employer_benefit_cost", sa.Float(), server_default="0.0", nullable=False))
        batch_op.add_column(sa.Column("status", sa.String(length=24), server_default="PAID", nullable=False))
        batch_op.create_index(batch_op.f("ix_payroll_records_status"), ["status"], unique=False)

    # 2. New Module 1 domain tables
    op.create_table(
        "employment_contracts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("contract_type", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("probation_end_date", sa.Date(), nullable=True),
        sa.Column("weekly_hours", sa.Float(), nullable=False),
        sa.Column("annual_salary", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("employment_contracts", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_employment_contracts_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employment_contracts_employee_id"), ["employee_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employment_contracts_status"), ["status"], unique=False)

    op.create_table(
        "job_history",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("department_id", sa.Integer(), nullable=False),
        sa.Column("position_id", sa.Integer(), nullable=False),
        sa.Column("manager_id", sa.Integer(), nullable=True),
        sa.Column("base_salary", sa.Float(), nullable=False),
        sa.Column("change_type", sa.String(length=32), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["manager_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["position_id"], ["positions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("job_history", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_job_history_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_job_history_employee_id"), ["employee_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_job_history_effective_date"), ["effective_date"], unique=False)

    op.create_table(
        "employee_qualifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("qualification_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("institution", sa.String(length=160), nullable=False),
        sa.Column("issued_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("credential_id", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("employee_qualifications", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_employee_qualifications_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_qualifications_employee_id"), ["employee_id"], unique=False)

    op.create_table(
        "employee_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("stored_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("is_confidential", sa.Boolean(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.Integer(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("employee_documents", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_employee_documents_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_documents_employee_id"), ["employee_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_documents_category"), ["category"], unique=False)

    op.create_table(
        "benefit_plans",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("employer_monthly_cost", sa.Float(), nullable=False),
        sa.Column("employee_monthly_cost", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("name"),
    )
    with op.batch_alter_table("benefit_plans", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_benefit_plans_id"), ["id"], unique=False)

    op.create_table(
        "employee_benefits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("benefit_plan_id", sa.Integer(), nullable=False),
        sa.Column("coverage_tier", sa.String(length=32), nullable=False),
        sa.Column("enrolled_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["benefit_plan_id"], ["benefit_plans.id"]),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("employee_benefits", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_employee_benefits_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_benefits_employee_id"), ["employee_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_benefits_benefit_plan_id"), ["benefit_plan_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_employee_benefits_status"), ["status"], unique=False)

    op.create_table(
        "ess_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("request_type", sa.String(length=48), nullable=False),
        sa.Column("subject", sa.String(length=180), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("requested_value", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("workflow_request_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_by_employee_id", sa.Integer(), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["reviewed_by_employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("ess_requests", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_ess_requests_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_ess_requests_employee_id"), ["employee_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_ess_requests_request_type"), ["request_type"], unique=False)
        batch_op.create_index(batch_op.f("ix_ess_requests_status"), ["status"], unique=False)

    op.create_table(
        "core_hr_audit_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("actor_email", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("core_hr_audit_logs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_core_hr_audit_logs_id"), ["id"], unique=False)
        batch_op.create_index(batch_op.f("ix_core_hr_audit_logs_actor_user_id"), ["actor_user_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_core_hr_audit_logs_action"), ["action"], unique=False)
        batch_op.create_index(batch_op.f("ix_core_hr_audit_logs_entity_type"), ["entity_type"], unique=False)


def downgrade() -> None:
    op.drop_table("core_hr_audit_logs")
    op.drop_table("ess_requests")
    op.drop_table("employee_benefits")
    op.drop_table("benefit_plans")
    op.drop_table("employee_documents")
    op.drop_table("employee_qualifications")
    op.drop_table("job_history")
    op.drop_table("employment_contracts")

    with op.batch_alter_table("payroll_records", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_payroll_records_status"))
        batch_op.drop_column("status")
        batch_op.drop_column("employer_benefit_cost")
        batch_op.drop_column("benefit_deductions")
        batch_op.drop_column("social_security")
        batch_op.drop_column("tax_withheld")
        batch_op.drop_column("gross_pay")

    with op.batch_alter_table("attendance_logs", schema=None) as batch_op:
        batch_op.drop_column("notes")
        batch_op.drop_column("work_arrangement")
        batch_op.drop_column("clock_out_at")
        batch_op.drop_column("clock_in_at")

    with op.batch_alter_table("leave_requests", schema=None) as batch_op:
        batch_op.drop_constraint("fk_leave_requests_reviewed_by", type_="foreignkey")
        batch_op.drop_column("review_comment")
        batch_op.drop_column("reviewed_at")
        batch_op.drop_column("reviewed_by_employee_id")

    with op.batch_alter_table("employees", schema=None) as batch_op:
        batch_op.drop_column("sick_leave_balance")
        batch_op.drop_column("national_id_masked")
        batch_op.drop_column("emergency_contact_phone")
        batch_op.drop_column("emergency_contact_name")
        batch_op.drop_column("address")
        batch_op.drop_column("date_of_birth")

    with op.batch_alter_table("positions", schema=None) as batch_op:
        batch_op.drop_column("is_active")
        batch_op.drop_column("description")

    with op.batch_alter_table("departments", schema=None) as batch_op:
        batch_op.drop_constraint("fk_departments_head_employee_id", type_="foreignkey")
        batch_op.drop_constraint("fk_departments_parent_department_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_departments_head_employee_id"))
        batch_op.drop_index(batch_op.f("ix_departments_parent_department_id"))
        batch_op.drop_column("head_employee_id")
        batch_op.drop_column("parent_department_id")
