"""Module 3 feature 3.2.2 — workforce planning: forecast maths, targets, access."""

import os
from pathlib import Path
import tempfile

_TEST_DB = Path(tempfile.gettempdir()) / "hrm_test_analytics_workforce.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"

from datetime import date  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.modules.analytics.workforce_service import (  # noqa: E402
    band,
    hiring_plan,
    linear_trend,
    mape,
    project,
)
from scripts.seed import DEMO_PASSWORD, seed_database  # noqa: E402

import pytest  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _prepare_seeded_db():
    seed_database(reset=True)
    yield


client = TestClient(app)

ADMIN = "marcus.vance@enterprise-hrm.local"
MANAGER = "sarah.chen@enterprise-hrm.local"
EMPLOYEE = "alex.rivera@enterprise-hrm.local"
URL = "/api/v1/analytics/workforce-plan"


def _headers(email: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _month(offset: int) -> str:
    first = date.today().replace(day=1)
    idx = first.year * 12 + first.month - 1 + offset
    return f"{idx // 12}-{idx % 12 + 1:02d}"


# --- Forecast maths -------------------------------------------------------------


def test_no_hires_and_no_exits_stays_flat():
    assert [hc for hc, _e in project(50, 0.0, 0.0, 12)] == [50] * 12


def test_turnover_without_hires_goes_down():
    path = [hc for hc, _e in project(100, 0.0, 0.02, 12)]
    assert all(b < a for a, b in zip([100, *path], path))
    assert path[-1] == pytest.approx(100 * 0.98**12)


def test_hires_needed_is_growth_plus_expected_exits():
    # No exits: grow 10 -> 14 in 4 months = 1 hire a month, all growth.
    p = hiring_plan(10, 14, 0.0, 4)
    assert (p.hires_needed, p.growth, p.replacement) == (4, 4, 0)
    assert p.hires_per_month == pytest.approx(1.0)
    # Stay at 100 with 1% monthly exits for 12 months: replace exactly 1 a month.
    p = hiring_plan(100, 100, 0.01, 12)
    assert p.hires_per_month == pytest.approx(1.0)
    assert (p.hires_needed, p.growth, p.replacement) == (12, 0, 12)
    # Grow and replace: the plan really reaches the target.
    p = hiring_plan(40, 50, 0.02, 6)
    assert project(40, p.hires_per_month, 0.02, 6)[-1][0] == pytest.approx(50)
    assert p.hires_needed == p.growth + p.replacement
    assert p.growth == 10 and p.replacement > 0


def test_shrinking_target_needs_no_hires():
    assert hiring_plan(20, 15, 0.02, 6).hires_needed == 0


def test_low_expected_high_are_ordered():
    for hc0, hires, rate in [(10, 0, 0), (128, 3.2, 0.009), (5, 0.1, 0.2), (300, 0, 0.05)]:
        b = band(hc0, hires, rate, 12)
        for lo, mid, hi in zip(b["low"], b["mid"], b["high"]):
            assert lo[0] <= mid[0] <= hi[0]


def test_trend_and_error_helpers():
    _fit, ahead = linear_trend([1, 2, 3, 4], 2)
    assert ahead == pytest.approx([5, 6])
    assert mape([100, 200], [110, 180]) == pytest.approx(10.0)


# --- API ---------------------------------------------------------------------------


def test_departments_add_up_to_company_total():
    body = client.get(f"{URL}?months=12", headers=_headers(ADMIN)).json()
    rows = body["department_rows"]
    assert body["cards"]["current_headcount"] == sum(r["current"] for r in rows)
    assert body["cards"]["forecast_headcount"] == pytest.approx(sum(r["forecast_end"] for r in rows), abs=0.5)
    assert body["cards"]["expected_exits"] == pytest.approx(sum(r["expected_exits"] for r in rows), abs=0.5)
    assert len(body["forecast"]) == 12 and len(body["history"]) == 24
    # Forecast continues from the last real month without a jump bigger than one month's flow.
    last = body["history"][-1]["headcount"]
    first = body["forecast"][0]
    assert abs(first["headcount"] - last) <= first["hires"] + first["exits"] + 1
    for f in body["forecast"]:
        assert f["low"] <= f["headcount"] <= f["high"]
        assert f["capacity_low"] <= f["capacity_hours"] <= f["capacity_high"]
        assert f["cost_low"] <= f["cost"] <= f["cost_high"]
    assert body["backtest"]["months"] == 6


def test_raise_increases_cost_by_exactly_that_percent():
    headers = _headers(ADMIN)
    eng = next(d for d in client.get(URL, headers=headers).json()["department_rows"] if d["code"] == "ENG")
    dept = eng["department_id"]
    url = f"{URL}?months=12&department_id={dept}"
    body = {"target_headcount": eng["current"], "target_month": _month(6), "raise_pct": 0}
    assert client.put(f"{URL}/targets/{dept}", json=body, headers=headers).status_code == 200
    before = client.get(url, headers=headers).json()["forecast"]
    body["raise_pct"] = 5
    assert client.put(f"{URL}/targets/{dept}", json=body, headers=headers).status_code == 200
    after = client.get(url, headers=headers).json()["forecast"]
    for b, a in zip(before, after):
        assert a["cost"] == pytest.approx(b["cost"] * 1.05, rel=1e-4)
        assert a["headcount"] == b["headcount"]
    client.delete(f"{URL}/targets/{dept}", headers=headers)


def test_target_produces_hiring_plan_and_budget_check():
    headers = _headers(ADMIN)
    rows = client.get(URL, headers=headers).json()["department_rows"]
    ops = next(d for d in rows if d["code"] == "OPS")
    dept = ops["department_id"]
    target = {"target_headcount": ops["current"] + 5, "target_month": _month(5), "monthly_budget": 1.0, "raise_pct": 0}
    res = client.put(f"{URL}/targets/{dept}", json=target, headers=headers)
    assert res.status_code == 200, res.text
    row = next(d for d in client.get(URL, headers=headers).json()["department_rows"] if d["department_id"] == dept)
    assert row["months_to_target"] == 6
    assert row["growth_hires"] == 5
    assert row["hires_needed"] == row["growth_hires"] + row["replacement_hires"]
    assert row["replacement_hires"] >= 1  # OPS has exits, so some hires are replacements
    assert row["budget_source"] == "target" and row["over_budget"] is True
    assert row["start_recruiting_by"] is not None
    assert client.delete(f"{URL}/targets/{dept}", headers=headers).status_code == 204


def test_rejects_bad_targets_and_horizons():
    headers = _headers(ADMIN)
    assert client.get(f"{URL}?months=9", headers=headers).status_code == 400
    bad = {"target_headcount": 10, "target_month": _month(-2), "raise_pct": 0}
    assert client.put(f"{URL}/targets/1", json=bad, headers=headers).status_code == 400
    assert client.put(f"{URL}/targets/1", json={**bad, "target_month": "2027-13"}, headers=headers).status_code == 422


# --- Access ---------------------------------------------------------------------------


def test_employee_cannot_open_workforce_plan():
    headers = _headers(EMPLOYEE)
    assert client.get(URL, headers=headers).status_code == 403
    assert client.put(f"{URL}/targets/1", json={"target_headcount": 1, "target_month": _month(1)}, headers=headers).status_code == 403


def test_manager_sees_only_own_department_and_cannot_edit():
    headers = _headers(MANAGER)
    res = client.get(URL, headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["department"]["code"] == "ENG"
    assert [d["code"] for d in body["departments"]] == ["ENG"]
    assert [r["code"] for r in body["department_rows"]] == ["ENG"]
    assert body["can_edit_targets"] is False
    other = 2 if body["department"]["id"] != 2 else 3
    assert client.get(f"{URL}?department_id={other}", headers=headers).status_code == 403
    assert client.put(f"{URL}/targets/{body['department']['id']}", json={"target_headcount": 1, "target_month": _month(1)}, headers=headers).status_code == 403
