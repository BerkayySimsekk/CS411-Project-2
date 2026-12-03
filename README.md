# EasyHRM — Modular Enterprise HRM Platform (Phase 0 Base)

A modular, API-first **Human Resources Management (HRM)** platform built as a **Modular Monolith** (`FastAPI` + `SQLAlchemy 2.0` + `PostgreSQL / SQLite` + `React 18 / TypeScript / Tailwind CSS`) designed for **4 teammates working in parallel** without Git merge conflicts or Day-1 data blockers.

---

## 1. Quick Start (Under 2 Minutes)

### Option A: Start PostgreSQL 16 with Docker (Recommended)
```bash
docker compose up -d
```
*(Don't have Docker running right now? Skip straight to Step 2 — the backend automatically falls back to local SQLite `backend/hrm_dev.db`!)*

### Step 2: Setup & Seed Backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Seed 150+ employees, 6 departments, 24-month HR history & 3 demo personas:
python -m scripts.seed

# Start FastAPI server (http://localhost:8000 | Swagger UI: http://localhost:8000/docs):
uvicorn app.main:app --reload --port 8000
```

### Step 3: Start Frontend
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**.

---

## 2. Seeded Demo Accounts & 1-Click Persona Switcher

All demo accounts share password: **`Password123!`**  
When `DEV_DEMO_MODE=true` (default), you can also sign into any persona in 1 click from the **Login Page Demo Personas** panel (issues a real JWT for the selected database user; use Topbar → **Logout** to switch).

| Persona | Email | Role | Linked Employee Profile |
| :--- | :--- | :--- | :--- |
| **Alex Rivera** | `alex.rivera@enterprise-hrm.local` | `EMPLOYEE` | Software Engineer (Engineering) |
| **Sarah Chen** | `sarah.chen@enterprise-hrm.local` | `MANAGER` | Engineering Manager — 8 direct reports |
| **Marcus Vance** | `marcus.vance@enterprise-hrm.local` | `HR_ADMIN` | HR Director (People & Culture) |

---

## 3. 4-Person Module Ownership & Zero-Merge-Conflict Rules

Each developer works exclusively inside their isolated Backend + Frontend module directories. **`app/main.py`, `App.tsx`, and `Sidebar.tsx` automatically load every module—do NOT edit shared files unless syncing with the team.**

| Developer | Module | Backend Workspace | Frontend Workspace | API Prefix |
| :--- | :--- | :--- | :--- | :--- |
| **Person 1** | **1. Core HR & Workforce Admin** | `backend/app/modules/core_hr/` | `frontend/src/modules/core-hr/` | `/api/v1/core-hr` |
| **Person 2** | **2. Talent Acquisition & Dev** | `backend/app/modules/talent/` | `frontend/src/modules/talent/` | `/api/v1/talent` |
| **Person 3** | **3. People Analytics & Intelligence** | `backend/app/modules/analytics/` | `frontend/src/modules/analytics/` | `/api/v1/analytics` |
| **Person 4** | **4. AI Experience & Automation** | `backend/app/modules/ai_automation/` | `frontend/src/modules/ai-automation/` | `/api/v1/ai` |

### How to Add Pages Without Touching `App.tsx` or `Sidebar.tsx`
Open your module's `frontend/src/modules/<your-module>/index.tsx` and append entries to `navItems` and `routes`:
```tsx
navItems: [
  {
    label: "Employee Directory",
    path: "/core-hr/employees",
    icon: Users,
    allowedRoles: ["MANAGER", "HR_ADMIN"],
  },
],
routes: [
  {
    path: "/core-hr/employees",
    element: <EmployeeDirectoryPage />,
    allowedRoles: ["MANAGER", "HR_ADMIN"],
  },
],
```

### Cross-Module Communication Rules
1. **Anchor Schema Rule**: Anchor columns created in `Phase 0` (`employees`, `departments`, `positions`, `skills`, `leave_requests`, `payroll_records`, `job_requisitions`, `candidates`, `performance_reviews`) are **append-only**. Add new nullable/defaulted columns or new sub-tables freely; never rename/drop anchor columns without notifying Persons 3 & 4.
2. **Domain Events (`app/core/events.py`)**: Publish decoupled events (`event_bus.publish("candidate.hired", payload)`) so downstream modules react cleanly.
3. **Approval Workflows (`app/core/workflow_hook.py`)**: Call `workflow_hook.submit_request(...)` for approvals (Leave, Compensation, Onboarding). In `Phase 0` it records a baseline `WorkflowRequest`; Person 4 upgrades the engine behind the same contract.
4. **Git Branches**: Use `feat/mod1-<feature>`, `feat/mod2-<feature>`, `feat/mod3-<feature>`, `feat/mod4-<feature>` and merge via Pull Request.
