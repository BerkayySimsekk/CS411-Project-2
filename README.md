# EasyHRM — Modular Enterprise HRM Platform

EasyHRM is an API-first **Human Resources Management (HRM)** platform built as a **Modular Monolith**. It combines a **FastAPI + SQLAlchemy 2.0** backend with a **React 18 + TypeScript + Vite + Tailwind CSS** frontend, organized into four domain modules (**Core HR**, **Talent & Growth**, **People Analytics**, and **AI & Automation**) plus shared authentication and workflow infrastructure.

### Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, PyJWT |
| **Database & ORM** | SQLAlchemy 2.0, Alembic migrations, SQLite (default zero-config) or PostgreSQL 16 (Docker) |
| **Document & PDF Utilities** | `pypdf`, `python-docx`, `reportlab` |
| **Frontend SPA** | React 18, TypeScript, Vite 6, React Router v6, TanStack React Query, Tailwind CSS, Recharts, Lucide Icons |
| **Local AI (Optional)** | Ollama (`qwen3.5:9b`) for HR Copilot policy Q&A, recommendation explanations, and survey comment sentiment |
| **Testing** | Pytest + FastAPI `TestClient` (`146` automated backend tests) |

---

## 1. Project Structure

```text
CS411-Project-2-main/
├── docker-compose.yml              # Optional PostgreSQL 16 service (port 5432)
├── README.md                       # Project structure & run instructions
│
├── backend/                        # FastAPI modular-monolith backend
│   ├── .env.example                # Sample backend environment configuration
│   ├── alembic.ini                 # Alembic migration runner configuration
│   ├── pyproject.toml              # Python project metadata & pytest configuration
│   ├── requirements.txt            # Python dependencies
│   ├── alembic/
│   │   ├── env.py                  # Migration environment (auto-detects PostgreSQL / SQLite)
│   │   └── versions/               # Schema migrations across Core HR, Talent, Analytics & AI
│   ├── app/
│   │   ├── main.py                 # FastAPI app entrypoint, CORS, /api/v1/health & router mounting
│   │   ├── core/                   # Shared backend infrastructure
│   │   │   ├── config.py           # Environment settings (Pydantic Settings)
│   │   │   ├── database.py         # Engine/session setup & PostgreSQL -> SQLite auto-fallback
│   │   │   ├── enums.py            # Shared domain enums (Role, EmploymentStatus, LeaveStatus, etc.)
│   │   │   ├── events.py           # In-process domain event bus
│   │   │   ├── model_registry.py   # Imports all SQLAlchemy models for Alembic & metadata discovery
│   │   │   ├── security.py         # Password hashing, JWT creation/verification & RBAC dependencies
│   │   │   └── workflow_hook.py    # Cross-module approval workflow bridge
│   │   └── modules/                # Isolated domain modules
│   │       ├── auth/               # JWT login, current-user endpoint & demo persona switcher
│   │       ├── core_hr/            # Module 1: HRIS profiles, org tree, time/leave, payroll & ESS
│   │       ├── talent/             # Module 2: ATS, checklists, OKRs/360, L&D courses/PDFs, 9-box & succession
│   │       ├── analytics/          # Module 3: HR KPI dashboard, forecasting, ML attrition, skills & scenarios
│   │       └── ai_automation/      # Module 4: HR Copilot, approval workflows, notifications, AI decisions & surveys
│   ├── scripts/
│   │   └── seed.py                 # Deterministic demo dataset seeder (~150 employees, 6 depts, 24-mo history)
│   ├── tests/                      # Pytest suites covering foundation, Core HR, Talent, Analytics & AI
│   └── uploads/                    # Runtime storage for employee documents & candidate CVs (git-ignored)
│
└── frontend/                       # React 18 + TypeScript + Vite single-page application
    ├── index.html                  # HTML entry shell
    ├── package.json                # Scripts (dev, build, preview) & npm dependencies
    ├── vite.config.ts              # Dev server on port 5173 with /api proxy -> http://127.0.0.1:8000
    ├── tailwind.config.js          # Tailwind CSS styling configuration
    ├── tsconfig.json               # TypeScript compiler configuration
    └── src/
        ├── main.tsx                # React root & QueryClient provider
        ├── App.tsx                 # Top-level router dynamically mounting registered module routes
        ├── core/                   # Shared frontend shell & utilities
        │   ├── api/client.ts       # Fetch wrapper with Bearer JWT handling & error normalization
        │   ├── auth/               # AuthContext & role-checked ProtectedRoute
        │   ├── components/         # Shared UI components (logo, home summary strip, starter views)
        │   ├── layout/             # AppShell, role-aware Sidebar & Topbar
        │   ├── pages/              # LoginPage (credentials + 1-click demo personas) & WorkspaceHomePage
        │   └── types/              # Shared TypeScript contracts (Role, User, ModuleManifest)
        └── modules/                # Isolated frontend feature modules
            ├── registry.ts         # Central module manifest registry loaded by App.tsx & Sidebar.tsx
            ├── core-hr/            # Module 1 pages, components & API client
            ├── talent/             # Module 2 pages, components & API clients
            ├── analytics/          # Module 3 pages, components & API client
            └── ai-automation/      # Module 4 pages & home widget
```

---

## 2. How to Run the Code

### 2.1 Prerequisites

- **Python 3.11+** (`python --version`)
- **Node.js 18+** and **npm** (`node --version`, `npm --version`)
- *(Optional)* **Ollama** with `qwen3.5:9b` for local LLM features in Module 4 (HR Copilot policy answers, recommendation explanations, and survey comment analysis). All other platform features work without Ollama.
- *(Optional)* **Docker Desktop** if you want to run PostgreSQL 16 instead of the default local SQLite database.

---

### 2.2 Step 1 — Set Up, Migrate, Seed & Start the Backend

From the repository root, open a terminal:

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt

# Apply all Alembic database migrations (creates/updates backend/hrm_dev.db by default):
alembic upgrade head

# Seed the sample HR dataset (~150 employees, 6 departments, 24-month history & demo users):
python -m scripts.seed

# Start the FastAPI server on http://127.0.0.1:8000:
uvicorn app.main:app --reload --port 8000
```

**macOS / Linux (Bash / Zsh):**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

- **API Base URL:** `http://127.0.0.1:8000/api/v1`
- **Health Check:** `http://127.0.0.1:8000/api/v1/health`
- **Interactive Swagger Docs:** `http://127.0.0.1:8000/docs`
- **Resetting Demo Data:** To wipe and re-seed a fresh demo database at any time, run:
  ```bash
  python -m scripts.seed --reset
  ```

---

### 2.3 Step 2 — Install & Start the Frontend

Open a **second terminal** from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.  
*(During development, Vite automatically proxies `/api` requests from `http://localhost:5173` to `http://127.0.0.1:8000`, so make sure the backend server is running.)*

To create and preview a production frontend build:
```bash
cd frontend
npm run build
npm run preview   # Serves production bundle at http://localhost:4173
```

---

### 2.4 Demo Accounts

All seeded demo accounts use the password **`Password123!`**.  
When `DEV_DEMO_MODE=true` (enabled by default), you can also sign in with **1 click** using the **Demo Personas** buttons on the login screen.

| Persona | Email | Role | Position & Department |
| :--- | :--- | :--- | :--- |
| **Alex Rivera** | `alex.rivera@enterprise-hrm.local` | `EMPLOYEE` | Software Engineer (Engineering) |
| **Sarah Chen** | `sarah.chen@enterprise-hrm.local` | `MANAGER` | Engineering Manager & Department Head (Engineering) |
| **Marcus Vance** | `marcus.vance@enterprise-hrm.local` | `HR_ADMIN` | HR Director (People & Culture) |

---

### 2.5 Optional: Database & Environment Configuration (SQLite vs. PostgreSQL)

By default, no `.env` file or Docker container is required:
- On startup, `backend/app/core/database.py` checks whether the project PostgreSQL container (`localhost:5432`, database `hrm_db`, user `hrm_user`) is reachable.
- If Docker PostgreSQL is not running (or if port `5432` belongs to a different local PostgreSQL instance), it **automatically falls back to SQLite** at `backend/hrm_dev.db`.

**To run against PostgreSQL 16 via Docker instead of SQLite:**
```bash
# From the repository root:
docker compose up -d

# Then in backend/ (with virtual environment activated):
cd backend
alembic upgrade head
python -m scripts.seed
uvicorn app.main:app --reload --port 8000
```

**Customizing settings (`backend/.env`):**  
Copy `backend/.env.example` to `backend/.env` to override defaults (`DATABASE_URL`, `AUTO_FALLBACK_SQLITE`, `SQLITE_PATH`, `JWT_SECRET_KEY`, `DEV_DEMO_MODE`, `CORS_ORIGINS`). On the frontend, `VITE_API_BASE_URL` defaults to `/api/v1` and can be overridden in `frontend/.env.local` if hosting the API separately.

---

### 2.6 Optional: Local LLM Setup with Ollama (Module 4 — AI & Automation)

To enable live LLM generation for **HR Copilot**, **Training & Decision Support explanations**, and **Pulse Survey comment analysis**:

```bash
ollama pull qwen3.5:9b
ollama serve
```

The backend connects to `http://127.0.0.1:11434` with model `qwen3.5:9b` by default. You can override these via environment variables before starting `uvicorn`:
- `OLLAMA_BASE_URL` (default: `http://127.0.0.1:11434`)
- `OLLAMA_MODEL` (default: `qwen3.5:9b`)

---

### 2.7 Running Automated Tests

With the backend virtual environment activated:

```bash
cd backend

# Run the entire backend test suite (146 tests):
python -m pytest -q tests

# Or run tests for a specific module:
python -m pytest -q tests -k core_hr
python -m pytest -q tests -k talent
python -m pytest -q tests -k analytics
python -m pytest -q tests -k ai
```

Tests run against isolated temporary SQLite databases and temporary upload directories, leaving your local `backend/hrm_dev.db` untouched.
