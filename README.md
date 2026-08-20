# Personal Productivity Platform

API-first task management with a React web client, planned Kanban board, Pomodoro sessions, and Telegram companion.

## Start the API

1. Copy `.env.example` to `.env` and replace the secrets.
2. Run `docker compose up --build`.
3. Open `http://localhost:8000/docs` for the API contract and `http://localhost:8000/health` for health status.

## Start the full application

`docker compose up --build` starts PostgreSQL, the API, and the Vite web client. Open `http://localhost:5174`.

## Run the web client separately (optional)

```powershell
cd apps/web
pnpm install
pnpm dev
```

Open `http://localhost:5174`. The web client uses `VITE_API_URL` when provided; otherwise it connects to the local API at `http://localhost:8000/api/v1`.

The current vertical slice provides account registration, login, refresh-token rotation, logout, and protected task CRUD.
