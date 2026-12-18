# ASHRAYA — Make Every Relief Decision Count.
Disaster-relief coordination + Relief Continuity Intelligence (RCI). Fictional, clearly-labelled demo data.

## Run
1. `cp .env.example .env` and edit values. (PostgreSQL: `docker compose up -d`. For a zero-setup try-out, delete DATABASE_URL and SQLite is used.)
2. Backend: `cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
   `set -a; source ../.env; set +a; python -m app.seed; uvicorn app.main:app --reload`  → API docs at http://localhost:8000/docs
3. Frontend: `cd frontend && npm install && npm run dev` → http://localhost:5173
   (Service worker/PWA install works on `npm run build && npm run preview` or HTTPS.)

Demo logins: `coordinator@ashraya.demo`, `field_worker@ashraya.demo`, `inventory@ashraya.demo`, `affected@ashraya.demo`, `admin@ashraya.demo` — password = your DEMO_PASSWORD.

Anyone can register through the app and log in with their own account. Public registrations are always assigned the affected-person role; staff access is not available through public signup.

## Judge demo (3-village flood)
1. Coordinator → RCI Lab → A: Village A 60, B 50, C 100 remaining (=210).
2. B: Centre North reported 100 vs 70 → see which allocations depend on it.
3. C: lower threshold to see Village C flagged silent (8h) → Create follow-up.
4. D: run "Reduce supply 20%" or "Block road to Village B"; compare plans.
5. E: Compare strategies → Approve one → Deliveries: Dispatch → Confirm receipt → Ledger drops only after confirmation.
6. Offline: log in as affected, DevTools → Network → Offline, submit request ("Saved Locally — Not Yet Sent"), go online → auto-sync, check Offline & Sync page; resubmitting the same ID is ignored.

## Known gaps (honest list)
Alembic is in requirements but no migration scripts are generated yet (tables auto-create at startup — run `alembic init` + autogenerate before production). No admin UI for users/settings/audit (APIs `/api/users`, `/api/audit` exist). Silence threshold is per-view / `SILENT_HOURS` env, not stored in DB. Map filters, language packs, SMS gateway, and automated tests are not built. Code was not executed in the build environment (no network), so expect small fixes on first run.
