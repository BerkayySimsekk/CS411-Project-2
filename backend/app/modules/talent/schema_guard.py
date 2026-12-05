"""Keep an already-created SQLite file aligned with the 2.2.1 columns.

`create_all` adds new tables and skips new columns on tables that already exist.
Local dev databases were created before `hired_employee_id`, so startup adds it.
"""

from sqlalchemy import inspect, text

from app.core.database import engine
from app.modules.talent.models import (
    Feedback360,
    GoalOKR,
    InterviewScorecard,
    OffboardingChecklist,
    OffboardingTask,
    OffboardingTaskItem,
    OnboardingChecklist,
    OnboardingTask,
    OnboardingTaskItem,
)


def ensure_talent_ats_schema() -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "candidates" not in tables:
        return
    if "interview_scorecards" not in tables:
        InterviewScorecard.__table__.create(bind=engine, checkfirst=True)
    columns = {col["name"] for col in inspector.get_columns("candidates")}
    statements: list[str] = []
    if "hired_employee_id" not in columns:
        statements.append("ALTER TABLE candidates ADD COLUMN hired_employee_id INTEGER")
        statements.append(
            "CREATE INDEX IF NOT EXISTS ix_candidates_hired_employee_id "
            "ON candidates (hired_employee_id)"
        )
    additions = {
        "phone": "ALTER TABLE candidates ADD COLUMN phone VARCHAR(40)",
        "cv_filename": "ALTER TABLE candidates ADD COLUMN cv_filename VARCHAR(255)",
        "cv_storage_path": "ALTER TABLE candidates ADD COLUMN cv_storage_path VARCHAR(500)",
        "cv_mime": "ALTER TABLE candidates ADD COLUMN cv_mime VARCHAR(120)",
        "score_source": "ALTER TABLE candidates ADD COLUMN score_source VARCHAR(16)",
    }
    for name, ddl in additions.items():
        if name not in columns:
            statements.append(ddl)
    if statements:
        with engine.begin() as conn:
            for statement in statements:
                conn.execute(text(statement))
    if "employees" not in tables:
        return
    for model in (
        OnboardingChecklist,
        OnboardingTask,
        OnboardingTaskItem,
        OffboardingChecklist,
        OffboardingTask,
        OffboardingTaskItem,
        GoalOKR,
        Feedback360,
    ):
        if model.__tablename__ not in tables:
            model.__table__.create(bind=engine, checkfirst=True)
    inspector = inspect(engine)
    if "goal_okrs" in set(inspector.get_table_names()):
        goal_cols = {col["name"] for col in inspector.get_columns("goal_okrs")}
        goal_adds = {
            "metric_label": "ALTER TABLE goal_okrs ADD COLUMN metric_label VARCHAR(80)",
            "metric_target": "ALTER TABLE goal_okrs ADD COLUMN metric_target FLOAT",
            "metric_current": "ALTER TABLE goal_okrs ADD COLUMN metric_current FLOAT",
            "due_date": "ALTER TABLE goal_okrs ADD COLUMN due_date DATE",
            "scope": "ALTER TABLE goal_okrs ADD COLUMN scope VARCHAR(16) DEFAULT 'PERSONAL'",
            "shared_group_id": "ALTER TABLE goal_okrs ADD COLUMN shared_group_id VARCHAR(36)",
        }
        goal_statements = [ddl for name, ddl in goal_adds.items() if name not in goal_cols]
        if goal_statements:
            with engine.begin() as conn:
                for statement in goal_statements:
                    conn.execute(text(statement))
