"""Run the Talent migration chain against a disposable SQLite database."""

import os
from pathlib import Path
import sqlite3
import subprocess
import sys


def test_talent_demo_schema_upgrades_from_performance_to_current_head(tmp_path):
    backend = Path(__file__).resolve().parents[1]
    database = tmp_path / "migration.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database.as_posix()}"}

    def upgrade(revision):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", revision],
            cwd=backend, env=env, capture_output=True, text=True, timeout=60,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    upgrade("c4d5e6f70819")
    with sqlite3.connect(database) as connection:
        # An existing catalog row must survive the new feature migrations.
        connection.execute("INSERT INTO training_courses (code, title, is_active) VALUES ('LEGACY', 'Existing course', 1)")
    upgrade("head")
    with sqlite3.connect(database) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert {
            "course_enrollments", "course_publications", "course_assessments", "assessment_attempts",
            "completion_approvals", "course_certificate_policies", "career_paths",
            "succession_plans", "succession_candidates",
        } <= tables
        assert connection.execute("SELECT code, is_active FROM training_courses").fetchall() == [("LEGACY", 1)]
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
