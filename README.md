# EasyHRM

## 1. Quick Start

### Step 1: Setup, Seed & Start Backend
```powershell
cd backend
python -m venv .venv

# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt

# Seed sample HR dataset into backend/hrm_dev.db:
python -m scripts.seed

# Start FastAPI server (http://127.0.0.1:8000 | Swagger UI: http://127.0.0.1:8000/docs):
uvicorn app.main:app --reload --port 8000
```

### Step 2: Start Frontend
Open a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**.

---

## 2. Module Ownership

Each developer works inside their own Backend + Frontend module directories. `app/main.py`, `App.tsx`, and `Sidebar.tsx` automatically load every module.

| Developer | Module | Backend Workspace | Frontend Workspace | API Prefix |
| :--- | :--- | :--- | :--- | :--- |
| **Person 1** | **1. Core HR & Workforce Admin** | `backend/app/modules/core_hr/` | `frontend/src/modules/core-hr/` | `/api/v1/core-hr` |
| **Person 2** | **2. Talent Acquisition & Dev** | `backend/app/modules/talent/` | `frontend/src/modules/talent/` | `/api/v1/talent` |
| **Person 3** | **3. People Analytics & Intelligence** | `backend/app/modules/analytics/` | `frontend/src/modules/analytics/` | `/api/v1/analytics` |
| **Person 4** | **4. AI Experience & Automation** | `backend/app/modules/ai_automation/` | `frontend/src/modules/ai-automation/` | `/api/v1/ai` |

### Adding Pages to a Module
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


## 3. Person 2 — Talent & Growth use cases

For the browser walkthrough, follow the Quick Start and use a freshly seeded
local demo database. Use a test employee for the termination scenario.

| Role | Demo account |
| --- | --- |
| Employee | `alex.rivera@enterprise-hrm.local` |
| Engineering manager and department head | `sarah.chen@enterprise-hrm.local` |
| HR administrator | `marcus.vance@enterprise-hrm.local` |

All three demo accounts use the password `Password123!`.

### 2.2.1 Recruitment and applicant tracking

1. As **Marcus**, open **Talent & Growth → Job Requisitions** and create an
   Engineering requisition with an available opening. Open its pipeline.
2. Add an applicant using a unique email and upload a readable CV. For a
   predictable automatic match, include exact skill names from **Position
   info** in the CV. Verify the score and download the CV from the profile.
   An unreadable CV lets the reviewer select matching skills manually.
3. Move the applicant through Screening, Interview, and Offer. Add an
   interview scorecard and hire the candidate with Sarah as the manager. The
   employee should appear in Core HR with status Onboarding.
4. As **Sarah**, verify that Engineering requisitions are visible. As
   **Alex**, verify that the ATS menu is unavailable.

### 2.2.2 Onboarding and offboarding

1. As **Marcus**, open the new hire's checklist. Confirm the HR, IT, and
   Department groups each have three steps. **Sarah** can mark her assigned
   department steps done. **Marcus** can complete every group.
2. Complete the checklist and check that the employee's Core HR status is
   still Onboarding.
3. As **Alex**, open **My Onboarding**. The screen is read-only and shows a
   checklist only if one exists for Alex. An empty state is expected for a
   seed employee who has no onboarding event.
4. As **Marcus**, use Core HR to terminate the new test employee with an
   effective date on or after the hire date. In **Onboarding & Offboarding**,
   verify that an offboarding checklist opens with separate HR, IT, and
   Department steps. Sarah can view the Engineering checklist.

### 2.2.3 Performance, goals, and 360 feedback

1. As **Alex**, choose a period in **Performance & Goals** and add a goal
   with a numeric target of 10 and current value 4. The card should show
   40% progress.
2. As **Sarah**, select Alex and the same period. Save performance **4.2**
   and potential **3.8** in **Reviews**. Add a score and comment under
   **360 feedback**.
3. As **Alex**, view the review and feedback. Increase the goal to 5 of 10
   and verify that OKR completion recalculates across all of Alex's goals
   for that period. Keep the review for the 9-box walkthrough.

### 2.2.4 Learning, assessment, and certification

1. As **Sarah**, open **Learning & Development → Course authoring**. Create
   a course with a unique code and select a skill shown in Alex's
   **Position skill requirements**. Add a two-option assessment question,
   choose the correct answer, set the pass mark to 100%, and submit the
   course for review.
2. As **Marcus**, return the course with an edit note. As **Sarah**, edit and
   resubmit it. As **Marcus**, enter the certificate issuer, publish the
   course, and then publish the assessment from the course catalog.
3. As **Alex**, enroll and open the assessment in **My Learning**. Submit a
   wrong answer first and check **Failed** with the course still **Enrolled**.
   Retake with the correct answer and check **Completed**.
4. As **Sarah**, select Alex and approve the verified skill level under
   **Completion review & certificate**. As Alex, verify the current skill
   level and gap, then download the PDF and check the recipient, issuer,
   course, date, and reference. A lower training assessment preserves a
   higher current skill level.

### 2.2.5 Career paths, 9-box, and succession

1. As **Sarah**, open **9-box Talent Review** for the period from 2.2.3.
   Alex should appear in **High performance / Medium potential**. Check the
   cell list and the unreviewed group. As **Marcus**, try the department filter.
2. As **Marcus**, open **My Career Paths** and create a path from
   **Software Engineer** to **Senior Software Engineer**. As **Alex**, open
   **Compare my skills** and verify target requirements, assessed levels,
   gaps, and matching courses.
3. As **Marcus**, open **Succession Planning**, choose **VP of Engineering**,
   create a plan, and search for Alex. Add him with priority 1 and readiness
   Developing, then edit the readiness. **Sarah** can read the Engineering
   plan. **Alex** can access his own career path and has no 9-box or
   succession menu. Adding a successor leaves their Core HR position unchanged.

### Automated tests

From the repository root, with the backend virtual environment activated:

```powershell
cd backend
python -m pip install -r requirements.txt
python -m pytest -q tests -k talent
```

The Person 2 tests cover the API workflows, role restrictions, concurrent
duplicate protection, PDF output, and upgrading an existing SQLite schema
while preserving its course data. Their fixtures seed temporary SQLite
databases and redirect test uploads to temporary directories. Use the manual
walkthrough to check the role-specific menus and other browser behavior.