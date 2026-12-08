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

## 4. Person 3 — People Analytics Use Cases

Follow the Quick Start and use a freshly seeded local demo database. Module 3 only reads Core HR and Talent data. Running a scenario never changes real records.

| Role | Demo account |
|---|---|
| Employee | `alex.rivera@enterprise-hrm.local` |
| Engineering manager and department head | `sarah.chen@enterprise-hrm.local` |
| HR administrator | `marcus.vance@enterprise-hrm.local` |

All three demo accounts use the password `Password123!`.

### 3.2.1 HR Analytics Dashboard

1. As **Marcus**, open **People Analytics → HR Dashboard**. Switch the period between 3, 6, 12, and 24 months. The six KPI cards should update and show the difference from the previous period in green or red.
2. Click **Engineering** in the department table. Every card and chart should now show Engineering only, and the cards should match the Engineering row. Click **All departments** to return to the full company view.
3. Check **Why People Leave**. Bars should be split into "Chose to leave" and "Company decision". Also check the recruitment funnel and the times to hire and fill.
4. Press **Export CSV** and open the downloaded file. It should contain aggregate totals only, with no employee names.
5. As **Sarah** and **Alex**, verify that the HR Dashboard menu is not shown.

### 3.2.2 Workforce Planning & Forecasting

1. As **Marcus**, open **People Analytics → Workforce Planning** and choose 12 months. Check the headcount chart for actual history, the forecast, the low–high band, and the trend line.
2. Set a target for **Engineering**, for example, 6 additional people in 6 months. The table should show **Hires Needed** (growth + replacement), **Gap**, and **Start Recruiting By**. Check the estimated cost against the budget.
3. Change the department filter and compare the **Backtest** box. It should show the average error, final error, and number of months inside the band.
4. As **Sarah**, open the page. Only Engineering should be shown and the target editor should be hidden. As **Alex**, verify that the menu is not shown.

### 3.2.3 Retention & Attrition Prediction

1. As **Marcus**, open **People Analytics → Attrition Risk**. On the first visit, the model should be trained automatically. The table should be sorted by risk score, with HIGH, MEDIUM, and LOW levels.
2. Open a HIGH or MEDIUM risk employee. The side panel should show up to three reasons, a suggested action for each, warning signals, and employee features compared with the company average.
3. Read the **About the Model** box. Check the number of leavers and stayers, ROC-AUC per fold, precision, and recall. Press **Retrain** and verify that the training date changes.
4. As **Sarah**, open the page. Only HIGH / MEDIUM / LOW totals for Engineering should be shown, with no employee names or individual risk scores.

### 3.2.4 Skills & Talent Intelligence

1. As **Marcus**, open **People Analytics → Skills Intelligence**. Check the skill gaps chart, the key-person risk list, and the department × skill heatmap.
2. In the **Role Matcher**, select a role such as **Senior Software Engineer**. The top 5 internal matches should appear. No one should be recommended for a role below their current level.
3. Check **Open Jobs**. Each open requisition should show its top 3 internal matches.
4. As **Sarah**, open the page. Only Engineering should be shown and risk data should be hidden. As **Alex**, only **My Career Map** should be shown, with Alex's skills, best next roles, and skills to learn.

### 3.2.5 Scenario Analysis & Decision Support

1. As **Marcus**, open **People Analytics → Scenario Analysis** and run the **Hiring Freeze (6 mo)** template. Headcount should end below the baseline, and no savings from exits should be counted.
2. Run **+8% for Underpaid**. High-risk employees should decrease, and exits avoided and the net effect should be shown in the summary sentence.
3. Run **Cost Cut 10%**. Check the skills impact and any critical warning for a lost expert.
4. Save two scenarios, duplicate one, and open **Compare** to see them side by side. Run the **Break-even Finder** for one department.
5. Open Core HR and verify that no employee, salary, or department has changed. As **Sarah** and **Alex**, verify that the Scenario Analysis menu is not shown.

### Automated Tests

From the repository root, with the backend virtual environment activated:

```bash
cd backend
python -m pip install -r requirements.txt
python -m pytest -q tests -k analytics
```

The 70 Person 3 tests cover role restrictions, dashboard formulas, the attrition model (training, cross-validation, and no future data), forecasting and hiring plans, skill matching, and the scenario engine.


## 5. Person 4 - AI & Automation use cases

Follow the Quick Start, apply the latest Alembic migrations, and use a freshly seeded local demo database with the training catalog and skill mappings loaded. Start Ollama with `qwen3.5:9b` for policy answers, recommendation explanations, and survey comment analysis.

| **Role** | **Demo account** |
| --- | --- |
| Employee | `alex.rivera@enterprise-hrm.local` |
| Engineering manager and department head | `sarah.chen@enterprise-hrm.local` |
| HR administrator | `marcus.vance@enterprise-hrm.local` |

All three demo accounts use the password `Password123!`.

### 4.2.1 HR Copilot

1. As **Alex**, open **AI & Automation → HR Copilot** and ask “How many days of annual leave do full-time employees accrue per calendar year?” The answer should show **20 days** and cite **Annual, Sick & Parental Leave Policy**.
2. Ask “What employee benefits does the company offer?” Check that the answer cites **Health Benefits, Wellness & L&D Stipend**.
3. Ask “How many days of annual leave do I have left?” and “Show my latest payslip.” Compare the leave balance, payslip period, and gross and net amounts with Alex’s Core HR records. Both answers should show **Core HR** as the source.
4. Ask for another employee’s payslip. Copilot should decline the request. As **Sarah** and **Marcus**, repeat the general annual leave question to verify policy access for both roles.

### 4.2.2 Workflow automation

1. As **Alex**, submit two leave requests in **Core HR**. As **Sarah**, open **AI & Automation → Workflows**. Each assigned request should appear once. Approve one and reject the other.
2. As **Alex**, check both statuses in Core HR. The approved request should reduce the balance by the approved number of days. Open **Notifications** and check that each decision produced one notification. Mark one as read and refresh the page to verify that the read state is saved.
3. As **Marcus**, hire a test applicant through **Talent & Growth**. Open **Workflows** and check that Marcus has one onboarding document review task for the new employee.
4. Upload a readable `.txt` file under the new employee’s **Core HR → Documents** record. Attach it to the review task, select **Preview text**, and use **Mark reviewed** to complete the task. Before completing it, try attaching another employee’s document and verify that the request is rejected. The review can be completed with Ollama stopped.

### 4.2.3 AI decision support

1. As **Marcus**, open **AI & Automation → Training Recommendations**, select **Ryan Garcia (`EMP-0013`)**, and generate recommendations. Python and TypeScript & React should each show an assessed level of **2/5** and a required level of **4/5**. Check that **Applied Python Foundations** and **TypeScript and React Workshop** appear with explanations. Accept one recommendation, reject the other, and refresh to check that both decisions are saved.
2. Open **Decision Support → Recruitment** and evaluate **Liam Patel**. Check the met, unmet, and unknown criteria. Missing experience evidence should appear as **unknown**. Save an HR review decision and verify that the applicant’s pipeline stage stays the same.
3. Under **Talent Matching**, select **Alex Rivera (`EMP-0004`)** and click **Evaluate evidence**. Check the assessed skills, role requirements, and gaps. Save a review decision and verify that the reviewer and time are recorded. Alex should still have the same position in Core HR.
4. Under **Workforce Allocation**, run **Demo · Engineering weekly allocation**. The demo should suggest **Alex Rivera** for the **6-hour** scenario based on the recorded workload, skill requirements, and availability. Review the explanation and save a decision. If required capacity data is missing, the system should identify the missing inputs and withhold the recommendation.

The workforce allocation demo uses seeded commitment hours as its weekly workload input.

### 4.2.4 Employee engagement

1. As **Marcus**, open **AI & Automation → Employee Engagement** and publish a pulse survey named **Demo – Focus time**. Check the empty results before submitting a response.
2. As **Alex**, submit a **3/5** rating and a comment such as “Fewer afternoon meetings would help me focus.” Try submitting a second response to the same survey and verify that it is blocked.
3. As **Alex**, send kudos to a teammate in the same department. Sign in as the recipient and check that the message appears under received kudos.
4. As **Marcus**, reopen the survey. Verify that the rating distribution shows one response in the **3/5** category. Click **Analyze comments** and check that one comment is included in the analysis. If the model cannot determine the sentiment, the screen should show **Sentiment undetermined**. With Ollama stopped, the rating distribution should still be available.

### Automated tests

From the repository root, with the backend virtual environment activated:

```bash
cd backend
python -m pip install -r requirements.txt
python -m pytest -q tests
```

The backend suite covers role restrictions, duplicate workflow decisions and survey responses, document validation, recommendation reviews, and Ollama failure handling. During verification, **49 backend tests passed**, the frontend build succeeded, and the Alembic upgrade and rollback passed on a temporary SQLite database.
