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
