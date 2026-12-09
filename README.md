# Branch_IQ

Multi-tenant franchise management and business-intelligence platform. React + Vite frontend, **FastAPI + PostgreSQL backend** (`backend/`). Salon franchise is the demo business.

**Status:** Phases 1–4 done (landing, registration, login, role-based dashboards, team management, branches, sales, customers, inventory, employees, appointments, AI agent workspace, ML analytics). Reports, Notifications and Settings are built (database-backed).


## Run with the real database (demo)
1. **PostgreSQL** (pick one): `docker compose up -d`, or create a free Neon/Supabase database and copy its connection string.
2. **Backend**
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # set DATABASE_URL (and a long random JWT_SECRET)
alembic upgrade head        # creates all tables
python -m app.seed          # demo business FAI-DEMO01 with sample records
uvicorn app.main:app --reload --port 8000
```
Check http://localhost:8000/health (should say `database: connected`) and http://localhost:8000/docs.
3. **Frontend** (new terminal): `cd frontend && npm install && npm run dev`, open http://localhost:5173. `.env` already has `VITE_USE_MOCK=false`.
4. Log in with Business ID `FAI-DEMO01`, `owner@demo.com` / `Demo@123` (managers: `manager@demo.com`, `rahul@demo.com`, `priya@demo.com`), or register a brand-new business.
5. Tests: `cd backend && pytest` (uses `TEST_DATABASE_URL` if set, otherwise an embedded PostgreSQL).

**AI Agents and analytics read the real database** through tenant- and branch-scoped backend endpoints. Analytics forecasts use statistical baselines over recorded sales and bookings; they are estimates and improve as clean history accumulates. Each agent question is logged in `ai_agent_runs`.

## Requirements (frontend)
- Node.js 18 or newer (check with `node -v`)
- npm
- Internet for the Inter font (falls back to a system font offline)

## Run
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

## Other commands (run inside `frontend/`)
```bash
npm run build     # production build into dist/
npm run preview   # serve the build at http://localhost:4173
```

## Demo accounts
Log in at `/login`. Business ID `FAI-DEMO01`, password `Demo@123` for all.

| Role | Email | Access |
|---|---|---|
| Owner | owner@demo.com | All branches, team management |
| Manager | manager@demo.com | Modinagar only |
| Manager | rahul@demo.com | Meerut only |
| Manager | priya@demo.com | Hapur only |

The login page has one-click buttons for the owner and the first manager.

## Try these flows
1. **Register a business:** `/register`. A 6-digit code is sent to the owner email. Registration supports Gmail, Outlook/Hotmail, Yahoo, iCloud, Proton, and AOL addresses. Verify the code to receive a unique Business ID (e.g. `FAI-7K2M9Q`).
2. **Invite a manager:** log in as owner, open Settings → Team (`/settings/users`), Add manager. Copy the invitation link, open it, set a password, then log in as that manager.
3. **Check role limits:** as a manager, try `/dashboard`, `/settings/users` or another branch's page. You are redirected or blocked.
4. **Complete an appointment:** Appointments → mark completed. A sale is recorded automatically.
5. **Export:** every list page has Export CSV.
6. **AI agents:** open AI Agents. In *Supervisor* mode the question is routed to a specialist (you see the routing step). Pick a specific agent to talk to it directly. Ask a stock question to the Sales agent and it offers a hand-off. Conversations are saved per user in localStorage.
7. **Analytics:** business overview, revenue forecast, customer segments, churn risk and demand prediction. The live API uses the business records in the database; mock mode uses demonstration records.

## Resetting data
In mock mode, data lives in localStorage and can be reset by clearing site data for `localhost:5173`. With the real API, business data is stored in PostgreSQL; reset or seed it through the backend tools.

## Mock mode vs real API
`.env`:
```
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_USE_MOCK=true
```
Set `VITE_USE_MOCK=false` to send requests to a real backend at the base URL. Pages only call `src/services/*`, so no page code changes. Mock handlers live in `src/mocks/` and define the endpoint paths and payloads a backend should match.

## Structure
```
frontend/   React + Vite app (everything below lives in frontend/src)
backend/    FastAPI + PostgreSQL API (app/, alembic/, tests/)
docs/       ER diagram
render.yaml docker-compose.yml

frontend/src/
  pages/        Landing, Register, Login, Dashboard, ManagerDashboard, Branches, Sales,
                Customers, Inventory, Employees, Appointments, Settings, InviteAccept ...
  components/   common/ (tables, modals, forms), layout/, charts/
  services/     axios client + one service per domain (mock adapter built in), incl. agentService and analyticsService
  mocks/        localStorage "database", seed data, mock endpoint handlers
  config/       business types, permissions, navigation, service catalogs
  context/      BusinessContext (current user, business, role, branches)
  stores/       auth store (Zustand)
  schemas/      Zod validation
```

## Notes
- Authentication and permissions are **frontend simulations** for demonstration. A real backend must enforce them.
- AI agents are simulated: `src/mocks/agentEngine.js` holds six separate handlers plus the supervisor router. A real backend (LLM / LangGraph) replaces it behind `agentService`.
- Record counts on list pages come from seeded demo records and will not match the aggregate dashboard totals.
- Managers can view sales but not add them, and can view employees but not edit them (per the spec).

## Troubleshooting
- **`npm install` fails:** confirm Node 18+, delete `node_modules` and `package-lock.json`, retry.
- **Port in use:** `npm run dev -- --port 3000`
- **Blank page or stale data after updating the code:** clear site data for localhost.

## AI agents: Gemini chat and business actions
- **Online:** put `GEMINI_API_KEY` in `backend/.env` (or Render's environment). Gemini answers each message directly using the caller's allowed, branch-scoped business data, so greetings get a short greeting and data questions get a specific answer. Contact details are excluded. Employee names and salary are sent only in the owner-scoped Staff conversation.
- **Offline fallback:** if the key is missing, the internet is down or Gemini errors, the existing fixed-query analysis engine answers instead. The AI page has an Online/Offline toggle.
- **Supported action:** an owner can ask Gemini to add a staff member. Gemini must extract the name, role, salary (optional), and branch from the request; the server validates the branch and fields before writing the employee row. Other roles cannot write employees. A migration adds the optional salary field.
- **Roles** (enforced on the server, in `backend/app/access.py` and `deps.py`):

| | Owner | Manager | Staff |
|---|---|---|---|
| Branches | all | assigned only | assigned only |
| Sales, revenue, branch dashboard | yes | yes (own branches) | no |
| Customer lifetime spend, revenue-at-risk, VIP lists | yes | only if owner grants "Confidential finance" | no |
| Employee performance | yes | yes (own branches) | no |
| Inventory and appointments | yes | yes | yes (no purchasing costs in AI) |
| AI agents | all six | per permission | Inventory and Demand only |
| Team and settings | yes | no | no |

Demo staff login: `staff@demo.com` / `Demo@123`. After updating, run `alembic upgrade head` to apply all pending schema changes.

## Email verification and password reset
- Configure SMTP in `backend/.env` or your deployment environment: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM_EMAIL`. STARTTLS on port 587 is the default; use `SMTP_SSL=true` for an SSL SMTP endpoint such as port 465. Use your mail provider's SMTP credentials or app password.
- Signup and password reset codes expire after 10 minutes and allow up to five verification attempts. Password reset creates a short-lived, one-use reset session; completing a reset invalidates existing login sessions.
- Run `alembic upgrade head` to add verification-code storage and token versioning.

## Attendance and saved AI insights
- **Attendance** (sidebar, owners and managers): a daily sheet to mark Present / Late / Half-day / Absent / On leave with optional check-in and check-out, and a 30-day summary with attendance rates (CSV export). One record per employee per day; the branch always comes from the employee. Rate = (present + late + half a half-day) / (present + late + half-day + absent); leave days are excluded. The Staff Performance agent now includes attendance.
- **Saved AI insights** (AI Agents, "Saved insights"): Gemini-generated insights are stored automatically; any answer can be saved with "Save insight". The owner sees all of the business's insights; everyone else sees only their own, and only while they still have access to that agent and (for confidential answers) the Confidential finance permission.
- After updating, run `alembic upgrade head` (adds `attendance` and `ai_insights`), and `python -m app.seed --reset` to get 30 days of demo attendance.
