"""Keep an already-created SQLite file aligned with the 2.2.1 columns.

`create_all` adds new tables and skips new columns on tables that already exist.
Local dev databases were created before `hired_employee_id`, so startup adds it.
"""

from sqlalchemy import inspect, text

from app.core.database import engine
from app.modules.talent.models import InterviewScorecard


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
    if not statements:
        return
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))
