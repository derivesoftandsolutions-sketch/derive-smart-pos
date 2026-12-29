# Derive POS

Two folders, two terminals.

## First time only

Backend (Python 3.12 or newer):
```
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
```

Frontend (Node 20 or newer):
```
cd frontend
npm install
```

## Every day

Terminal 1:
```
cd backend
source .venv/bin/activate
python manage.py runserver
```

Terminal 2:
```
cd frontend
npm run dev
```

Open http://localhost:3000

- First start: the page asks you to create the owner account (the shop's admin).
- Developer door: "Sign in as a developer" (developer@dev.test / Developer pass 1) has full access for testing. It exists only
  while `DSP_DEVELOPER_MODE=1` (the default in development). In a shop set `DSP_DEVELOPER_MODE=0`.
- "Sign in as a user" is for owner, admins, managers and cashiers.

## Tests
```
cd backend && python manage.py test dsp_accounts dsp_audit dsp_catalog
```

## Layout
- `backend/config` settings, URLs and the route-permission table (`auth_rules.py`: every endpoint needs a line there).
- `backend/modules/<name>` plug-and-play modules (accounts, audit, catalog), each with README, API and CHANGELOG.
- `backend/data` the database and secret key (SQLite). Change with `DSP_DATA_DIR`.
- `frontend/src/app` pages: `(auth)/auth`, `(admin)/admin/*`, `(cashier)/cashier/*`.
- `frontend/src/lib/motion.ts` the only place animation is defined. `components/ui` is shadcn (new-york, neutral).
- The browser talks to port 3000 only; `/api` is forwarded to Django on port 8000 (`next.config.mjs`).


<!-- Backend -->
cd /home/rs/Pictures/derive-pos/backend && source .venv/bin/activate && DSP_DEVELOPER_MODE=1 DSP_MODE=control DSP_DATA_DIR=$HOME/derive-control-data python manage.py runserver 8100

<!-- Frontned -->
source ~/.nvm/nvm.sh && nvm use 20 && cd /home/rs/Pictures/derive-pos/frontend && BACKEND_URL=http://127.0.0.1:8100 npm run dev:https