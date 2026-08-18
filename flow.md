# Project Flow Guide

## What this project is

**Focus Flow** is an API-first personal productivity app. Its current client is a React web UI, with the backend designed so future Telegram and mobile clients can use the same business rules.

The MVP is organized around three product flows:

1. **Identity and tasks** - register, log in, create/update/archive tasks, then filter or sort them.
2. **Kanban** - group the same tasks into persistent workflow columns and move a task between them.
3. **Focus** - create a server-owned Pomodoro session linked to an optional task.

The intended deployment shape is PostgreSQL + FastAPI API + React/Vite UI. `docker-compose.yml` currently brings up the database and API; the UI is run separately through Vite during development.

## Current status

| Area | Current state |
| --- | --- |
| Authentication | Implemented in API and web UI. A dedicated login/create-account page gates the protected workspace. Access tokens are JWTs; refresh tokens are opaque, hashed, and rotated. |
| Tasks | API and basic UI implemented: task creation with description, editable task-detail view, CRUD-style update, complete, archive/restore, text/status/priority filters, and sorting. |
| Projects and labels | Database models, migration, REST endpoints, and protected-dashboard creation/assignment controls are implemented. Editing and archive controls are still pending. |
| Kanban | Database columns, board API, persisted moves, and accessible drag interaction implemented. Column names and advisory WIP limits can now be configured through the API; UI settings and stored view preferences are pending. |
| Pomodoro | Database model, migration, state-machine API, and a reusable React timer component are implemented and mounted in the protected dashboard. Session history is still pending. |
| Telegram, reminders, operations hardening | Planned, not yet implemented. |

## Repository map

```text
Boost Productivity/
├── docker-compose.yml                 # Local PostgreSQL + API runtime
├── .env.example                       # Required environment variables
├── README.md                          # Startup instructions
├── flow.md                            # This guide
├── apps/
│   ├── api/
│   │   ├── Dockerfile                 # Installs Python dependencies, migrates, starts Uvicorn
│   │   ├── requirements.txt            # API dependency versions
│   │   ├── tests/test_tasks.py          # Auth, task-description, and ownership integration checks
│   │   ├── alembic.ini                 # Alembic migration configuration
│   │   ├── alembic/
│   │   │   ├── env.py                  # Connects Alembic to app settings and metadata
│   │   │   └── versions/               # Ordered, reversible schema changes
│   │   └── app/
│   │       ├── main.py                 # FastAPI app, CORS, router mounting, /health
│   │       ├── api.py                  # HTTP endpoints and application-level workflows
│   │       ├── db.py                   # SQLAlchemy engine, session dependency, Base
│   │       ├── models.py               # Database tables and domain enums
│   │       ├── schemas.py              # Pydantic request/response contracts
│   │       ├── dependencies.py         # Current-user authorization dependency
│   │       └── core/
│   │           ├── config.py           # Environment settings
│   │           └── security.py         # Password, JWT, and refresh-token primitives
│   └── web/
│       ├── package.json                # React/Vite/development dependencies
│       ├── pnpm-workspace.yaml         # Explicitly permits esbuild's local build step
│       ├── vite.config.ts              # Vite server configuration (port 5174)
│       └── src/
│           ├── main.tsx                # Auth gate plus protected dashboard: tasks, filters, Kanban, Pomodoro
│           ├── api.ts                  # Typed browser client for the FastAPI REST contract
│           ├── Kanban.tsx              # dnd-kit board presentation and move callback
│           ├── PomodoroTimer.tsx       # Reusable Pomodoro countdown/panel (not mounted yet)
│           └── styles.css              # Responsive visual system and component styles
└── personal-productivity-architecture.* # Source architecture documents
```

## Runtime startup flow

```mermaid
flowchart LR
    Browser["Browser: localhost:5174"] --> Vite["Vite / React UI"]
    Vite -->|"HTTP JSON /api/v1"| API["FastAPI: localhost:8000"]
    API --> DB["PostgreSQL: db:5432"]
    Compose["docker compose up --build"] --> DB
    Compose --> API
```

### Local development commands

```powershell
# Terminal 1: API and database (requires Docker)
docker compose up --build

# Terminal 2: web UI
cd apps/web
pnpm install
pnpm dev --host 127.0.0.1 --port 5174
```

Open `http://127.0.0.1:5174`. The UI calls `http://localhost:8000/api/v1` unless `VITE_API_URL` overrides it.

## Configuration flow

```text
.env
  ├─ DATABASE_URL ───────────────────> app/core/config.py ─> app/db.py
  ├─ JWT_SECRET / expiry values ─────> app/core/config.py ─> app/core/security.py
  └─ WEB_ORIGINS=http://localhost:5174 ───────────────────> app/main.py CORS middleware
```

`docker-compose.yml` passes these settings into the API container. Its default database hostname is `db`, which is correct inside Docker. When running the API directly on the host, use a host-reachable PostgreSQL URL instead.

## Backend request flow

```mermaid
flowchart LR
    Request --> Router["app/api.py route"]
    Router --> Auth["get_current_user dependency"]
    Auth --> Security["JWT decode in core/security.py"]
    Router --> Schema["Pydantic schema validation"]
    Router --> Models["SQLAlchemy models"]
    Models --> Database[(PostgreSQL)]
    Database --> Router
    Router --> Response["Pydantic response schema"]
```

### File responsibilities and connections

| File | Depends on | Used by | Why it exists |
| --- | --- | --- | --- |
| `app/core/config.py` | Environment variables | `db.py`, `main.py`, `security.py`, Alembic | Keeps configuration out of source code. |
| `app/db.py` | `config.py` | Models, endpoint dependency, Alembic metadata | Creates the SQLAlchemy database engine and per-request session. |
| `app/models.py` | `db.Base` | `api.py`, `schemas.py`, Alembic | Defines database tables, relationships, and stable enums. |
| `app/schemas.py` | Models' enums | `api.py`, OpenAPI, web client | Separates public API payloads from database objects. |
| `app/core/security.py` | `config.py`, `pwdlib`, `PyJWT` | `api.py`, `dependencies.py` | Hashes passwords and refresh tokens; signs/verifies access JWTs. |
| `app/dependencies.py` | `db.py`, `security.py`, `models.py` | Protected routes in `api.py` | Resolves the authenticated user and blocks unauthenticated access. |
| `app/api.py` | All modules above | `main.py` router mount | Implements HTTP behavior and enforces user ownership. |
| `app/main.py` | `api.py`, `config.py` | Uvicorn | Creates FastAPI, configures CORS, exposes health checks. |

## Database and migration flow

The API does **not** create production tables at startup. Alembic applies every migration before Uvicorn starts:

```text
Dockerfile command
  -> alembic upgrade head
  -> alembic/env.py reads app settings + Base.metadata
  -> 0001 initial schema
  -> 0002 projects and labels
  -> 0003 board columns
  -> 0004 Pomodoro sessions
  -> uvicorn app.main:app
```

| Migration | Tables/changes |
| --- | --- |
| `0001_initial_schema.py` | `users`, `refresh_tokens`, `tasks` |
| `0002_projects_labels.py` | `projects`, `labels`, `task_labels`, `tasks.project_id` |
| `0003_board_columns.py` | `board_columns` |
| `0004_pomodoros.py` | `pomodoro_sessions` |

All resource queries are scoped with `user_id`. For example, task lookup uses both `task.id` and the authenticated `user.id`; a client cannot supply an ownership field to reach another account's data.

## Feature flows

### 1. Register and authenticate

```mermaid
sequenceDiagram
    participant W as React UI
    participant A as FastAPI
    participant D as PostgreSQL
    W->>A: POST /auth/register
    A->>A: Argon2 password hash
    A->>D: insert user
    W->>A: POST /auth/login
    A->>D: load user
    A->>A: verify hash, create JWT + opaque refresh token
    A->>D: save refresh-token hash
    A-->>W: access_token + refresh_token
```

The current UI keeps the access token in memory. `AuthPage` passes a successful session to `App`, which conditionally mounts `HomePage`; logging out clears that memory-only session and returns to the auth page. The API is ready for refresh-token rotation; moving the refresh token into an HttpOnly cookie is a later browser-security refinement.

### 2. Task flow

```text
main.tsx quick-capture form
  -> api.ts createTask()
  -> POST /api/v1/tasks
  -> api.py create_task()
  -> Task model + PostgreSQL
  -> TaskRead JSON response
  -> main.tsx reloads/render task list and Kanban
```

Selecting a task in the home task list opens its detail dialog. It exposes the title, description, status, priority, due date, creation time, and archive time. Editable fields are saved through `PATCH /api/v1/tasks/{id}`; archive state is represented by `archived_at` and is handled through the archive/restore endpoints.

The task list endpoint supports `status`, `priority`, `project_id`, `label_id`, `query`, `sort`, `direction`, and `include_archived`. `api.ts` exposes the UI's task, project, and label operations. The protected home dashboard creates projects/labels and can assign a project to a task.

### 3. Kanban move flow

```mermaid
sequenceDiagram
    participant U as User
    participant K as Kanban.tsx
    participant C as api.ts
    participant A as api.py
    participant D as PostgreSQL
    U->>K: Drag card to a column
    K->>C: moveTask(taskId, targetStatus, targetPosition)
    C->>A: POST /tasks/{id}/move
    A->>D: Reindex source and target status groups
    A->>D: Commit transaction
    A-->>C: Updated task
    K-->>U: Task appears in its persisted column
```

`Kanban.tsx` uses `dnd-kit` pointer and keyboard sensors. The server is the authority for task status and `position`; a browser refresh always reloads the persisted arrangement. Current drops append a card to the target column; card-level reordering is a planned Kanban refinement.

### 4. Pomodoro flow

```text
PomodoroTimer.tsx
  -> api.ts startPomodoro() / pomodoroAction()
  -> POST /pomodoros or /pomodoros/{id}/{pause|resume|complete|cancel}
  -> api.py state transition checks
  -> PomodoroSession model
  -> PostgreSQL
```

The browser performs the display countdown, calculated from `started_at + actual_seconds`. The server checkpoints elapsed seconds during pause, completion, or cancellation, making it the canonical state even if the browser reloads. Only one `running` or `paused` session can exist per user.

## Frontend flow

| File | Depends on | Purpose |
| --- | --- | --- |
| `src/api.ts` | Browser `fetch`, `VITE_API_URL` | One typed place for every REST request. Components should not contain raw endpoint URLs. |
| `src/main.tsx` | `api.ts`, `Kanban.tsx`, `styles.css` | Owns the auth gate and protected workspace. After loading the workspace, it renders the Kanban board using the same task data as the task list. |
| `src/Kanban.tsx` | `@dnd-kit/core`, `api.ts` types | Renders board columns and emits a move intent to the dashboard. |
| `src/PomodoroTimer.tsx` | `api.ts` types/functions | Displays and controls a canonical server session from the protected dashboard. |
| `src/styles.css` | All UI components | Shared responsive styles and keyboard focus appearance. |

The protected workspace uses full-width layout tokens rather than a centered fixed-width content column. Its in-memory navigation separates **Home** (quick capture and task list) from **Kanban**; entering the Kanban page refreshes both tasks and board columns from the API.

Home now uses one reusable task dialog for task creation and editing. It maps the task-table fields to the task API payload: title, description, status, priority, due time, estimate, project, and labels. The Kanban page also exposes column-name and advisory WIP-limit settings through `PATCH /api/v1/board/columns/{column_id}`.

## API overview

| Area | Main endpoints |
| --- | --- |
| Health | `GET /health` |
| Auth | `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout` |
| Tasks | `GET/POST /api/v1/tasks`, `PATCH/DELETE /api/v1/tasks/{id}`, `POST /tasks/{id}/complete`, `/restore`, `/move` |
| Board | `GET /api/v1/board` |
| Projects | `GET/POST /api/v1/projects` |
| Labels | `GET/POST /api/v1/labels` |
| Pomodoro | `GET/POST /api/v1/pomodoros`, `POST /pomodoros/{id}/pause`, `/resume`, `/complete`, `/cancel` |

Protected routes require `Authorization: Bearer <access_token>`.

## Recommended next changes

1. Add a Pomodoro history view.
2. Finish task milestone: project/label UI and integration tests.
3. Finish Kanban milestone: column settings, WIP editing, per-user view preferences, and card-level reordering.
4. Add scheduler, reminders, Telegram account linking/commands, and webhook idempotency.
5. Add automated tests, CI, Nginx, backups, and deployment runbook.

## Safe change checklist

When adding a feature, follow this order:

1. Add/adjust a model in `apps/api/app/models.py`.
2. Create a new reversible Alembic migration under `apps/api/alembic/versions/`.
3. Add Pydantic request/response schemas in `schemas.py`.
4. Add ownership-scoped endpoints and business rules in `api.py`.
5. Add typed client functions to `apps/web/src/api.ts`.
6. Build the UI component, then connect it from `main.tsx`.
7. Add tests and verify API + UI against a clean migrated database.

The first API integration suite is `apps/api/tests/test_tasks.py`. It verifies task-description creation and updates, plus that a second account cannot update or archive another user's task.
