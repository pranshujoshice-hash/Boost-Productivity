from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, desc, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import (
    create_access_token, hash_password, hash_refresh_token, new_refresh_token, verify_password,
)
from app.db import get_db
from app.dependencies import get_current_user
from app.models import BoardColumn, Label, PomodoroSession, PomodoroStatus, Priority, Project, RefreshToken, Task, TaskStatus, User, task_labels
from app.schemas import BoardColumnRead, BoardColumnUpdate, LabelCreate, LabelRead, LoginRequest, PomodoroCreate, PomodoroRead, ProjectCreate, ProjectRead, RefreshRequest, TaskCreate, TaskMove, TaskRead, TaskUpdate, TokenPair, UserCreate, UserRead

router = APIRouter(prefix="/api/v1")
DEFAULT_COLUMNS = [("Backlog", TaskStatus.BACKLOG, False), ("To Do", TaskStatus.TODO, False), ("In Progress", TaskStatus.IN_PROGRESS, False), ("Blocked", TaskStatus.BLOCKED, False), ("Done", TaskStatus.DONE, True)]


def issue_tokens(user: User, db: Session) -> TokenPair:
    settings = get_settings()
    refresh = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hash_refresh_token(refresh), expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days)))
    return TokenPair(access_token=create_access_token(user.id), refresh_token=refresh)


@router.post("/auth/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password), display_name=payload.display_name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=TokenPair)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenPair:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    tokens = issue_tokens(user, db)
    db.commit()
    return tokens


@router.post("/auth/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(payload.refresh_token)))
    if token is None or token.revoked_at is not None or token.expires_at < datetime.now(UTC):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
    user = db.get(User, token.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is unavailable")
    token.revoked_at = datetime.now(UTC)
    tokens = issue_tokens(user, db)
    db.commit()
    return tokens


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, db: Session = Depends(get_db)) -> None:
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(payload.refresh_token)))
    if token is not None:
        token.revoked_at = datetime.now(UTC)
        db.commit()


@router.get("/tasks", response_model=list[TaskRead])
def list_tasks(
    task_status: TaskStatus | None = Query(default=None, alias="status"),
    priority: Priority | None = None,
    project_id: str | None = None,
    label_id: str | None = None,
    query: str | None = Query(default=None, min_length=1, max_length=200),
    sort: str = Query(default="created_at", pattern="^(created_at|updated_at|due_at|priority|title|position)$"),
    direction: str = Query(default="desc", pattern="^(asc|desc)$"),
    include_archived: bool = False,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> list[Task]:
    statement = select(Task).where(Task.user_id == user.id).options(selectinload(Task.labels))
    if not include_archived:
        statement = statement.where(Task.archived_at.is_(None))
    if task_status:
        statement = statement.where(Task.status == task_status)
    if priority:
        statement = statement.where(Task.priority == priority)
    if project_id:
        statement = statement.where(Task.project_id == project_id)
    if label_id:
        statement = statement.join(task_labels).where(task_labels.c.label_id == label_id)
    if query:
        pattern = f"%{query.strip()}%"
        statement = statement.where(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    column = getattr(Task, sort)
    statement = statement.order_by(asc(column) if direction == "asc" else desc(column), desc(Task.created_at))
    return list(db.scalars(statement).unique())


@router.post("/tasks", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Task:
    data = payload.model_dump(exclude={"label_ids"})
    label_ids = payload.label_ids
    if data["project_id"] is not None and not db.scalar(select(Project).where(Project.id == data["project_id"], Project.user_id == user.id)):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Project not found")
    labels = list(db.scalars(select(Label).where(Label.id.in_(label_ids), Label.user_id == user.id))) if label_ids else []
    if len(labels) != len(set(label_ids)):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="One or more labels were not found")
    max_position = db.scalar(select(Task.position).where(Task.user_id == user.id).order_by(Task.position.desc()).limit(1))
    task = Task(user_id=user.id, position=(max_position or 0) + 1, labels=labels, **data)
    db.add(task)
    db.commit()
    db.refresh(task)
    return db.scalar(select(Task).where(Task.id == task.id).options(selectinload(Task.labels)))


def owned_task(task_id: str, user: User, db: Session) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user.id).options(selectinload(Task.labels)))
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


def ensure_default_columns(user: User, db: Session) -> list[BoardColumn]:
    columns = list(db.scalars(select(BoardColumn).where(BoardColumn.user_id == user.id).order_by(BoardColumn.position)))
    if not columns:
        columns = [BoardColumn(user_id=user.id, name=name, key=key.value, position=index, is_done=is_done) for index, (name, key, is_done) in enumerate(DEFAULT_COLUMNS)]
        db.add_all(columns)
        db.commit()
    return columns


@router.patch("/tasks/{task_id}", response_model=TaskRead)
def update_task(task_id: str, payload: TaskUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Task:
    task = owned_task(task_id, user, db)
    values = payload.model_dump(exclude_unset=True)
    if "project_id" in values and values["project_id"] is not None and not db.scalar(select(Project).where(Project.id == values["project_id"], Project.user_id == user.id)):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Project not found")
    if "label_ids" in values:
        label_ids = values.pop("label_ids") or []
        labels = list(db.scalars(select(Label).where(Label.id.in_(label_ids), Label.user_id == user.id))) if label_ids else []
        if len(labels) != len(set(label_ids)):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="One or more labels were not found")
        task.labels = labels
    for field, value in values.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.post("/tasks/{task_id}/complete", response_model=TaskRead)
def complete_task(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Task:
    task = owned_task(task_id, user, db)
    task.status = TaskStatus.DONE
    db.commit()
    db.refresh(task)
    return task


@router.get("/board", response_model=list[BoardColumnRead])
def get_board(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[BoardColumn]:
    return ensure_default_columns(user, db)


@router.patch("/board/columns/{column_id}", response_model=BoardColumnRead)
def update_board_column(column_id: str, payload: BoardColumnUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> BoardColumn:
    column = db.scalar(select(BoardColumn).where(BoardColumn.id == column_id, BoardColumn.user_id == user.id))
    if column is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Board column not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(column, field, value)
    db.commit()
    db.refresh(column)
    return column


@router.post("/tasks/{task_id}/move", response_model=TaskRead)
def move_task(task_id: str, payload: TaskMove, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Task:
    task = owned_task(task_id, user, db)
    ensure_default_columns(user, db)
    target_tasks = list(db.scalars(select(Task).where(Task.user_id == user.id, Task.status == payload.status, Task.archived_at.is_(None)).order_by(Task.position)))
    if task.status == payload.status:
        target_tasks = [item for item in target_tasks if item.id != task.id]
    else:
        source_tasks = list(db.scalars(select(Task).where(Task.user_id == user.id, Task.status == task.status, Task.archived_at.is_(None)).order_by(Task.position)))
        for index, item in enumerate(source_tasks):
            item.position = index
    target_tasks.insert(min(payload.position, len(target_tasks)), task)
    task.status = payload.status
    for index, item in enumerate(target_tasks):
        item.position = index
    db.commit()
    db.refresh(task)
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_task(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    task = owned_task(task_id, user, db)
    task.archived_at = datetime.now(UTC)
    db.commit()


@router.post("/tasks/{task_id}/restore", response_model=TaskRead)
def restore_task(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Task:
    task = owned_task(task_id, user, db)
    task.archived_at = None
    db.commit()
    db.refresh(task)
    return task


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Project]:
    return list(db.scalars(select(Project).where(Project.user_id == user.id, Project.archived_at.is_(None)).order_by(Project.name)))


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Project:
    project = Project(user_id=user.id, **payload.model_dump())
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/labels", response_model=list[LabelRead])
def list_labels(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Label]:
    return list(db.scalars(select(Label).where(Label.user_id == user.id).order_by(Label.name)))


@router.post("/labels", response_model=LabelRead, status_code=status.HTTP_201_CREATED)
def create_label(payload: LabelCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Label:
    label = Label(user_id=user.id, **payload.model_dump())
    db.add(label)
    db.commit()
    db.refresh(label)
    return label


def owned_pomodoro(session_id: str, user: User, db: Session) -> PomodoroSession:
    session = db.scalar(select(PomodoroSession).where(PomodoroSession.id == session_id, PomodoroSession.user_id == user.id))
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pomodoro session not found")
    return session


def checkpoint_running_session(session: PomodoroSession, now: datetime) -> None:
    if session.status == PomodoroStatus.RUNNING and session.started_at is not None:
        session.actual_seconds = min(session.planned_seconds, session.actual_seconds + max(0, int((now - session.started_at).total_seconds())))
        session.started_at = now


@router.get("/pomodoros", response_model=list[PomodoroRead])
def list_pomodoros(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[PomodoroSession]:
    return list(db.scalars(select(PomodoroSession).where(PomodoroSession.user_id == user.id).order_by(PomodoroSession.ended_at.desc(), PomodoroSession.started_at.desc())))


@router.post("/pomodoros", response_model=PomodoroRead, status_code=status.HTTP_201_CREATED)
def start_pomodoro(payload: PomodoroCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PomodoroSession:
    if payload.task_id is not None:
        owned_task(str(payload.task_id), user, db)
    active = db.scalar(select(PomodoroSession).where(PomodoroSession.user_id == user.id, PomodoroSession.status.in_([PomodoroStatus.RUNNING, PomodoroStatus.PAUSED])))
    if active is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Pause, complete, or cancel the active Pomodoro first")
    now = datetime.now(UTC)
    session = PomodoroSession(user_id=user.id, task_id=payload.task_id, kind=payload.kind, status=PomodoroStatus.RUNNING, started_at=now, planned_seconds=payload.planned_seconds)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.post("/pomodoros/{session_id}/pause", response_model=PomodoroRead)
def pause_pomodoro(session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PomodoroSession:
    session = owned_pomodoro(session_id, user, db)
    if session.status != PomodoroStatus.RUNNING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only running sessions can be paused")
    now = datetime.now(UTC)
    checkpoint_running_session(session, now)
    session.status, session.paused_at = PomodoroStatus.PAUSED, now
    db.commit()
    db.refresh(session)
    return session


@router.post("/pomodoros/{session_id}/resume", response_model=PomodoroRead)
def resume_pomodoro(session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PomodoroSession:
    session = owned_pomodoro(session_id, user, db)
    if session.status != PomodoroStatus.PAUSED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only paused sessions can be resumed")
    session.status, session.started_at, session.paused_at = PomodoroStatus.RUNNING, datetime.now(UTC), None
    db.commit()
    db.refresh(session)
    return session


@router.post("/pomodoros/{session_id}/complete", response_model=PomodoroRead)
def complete_pomodoro(session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PomodoroSession:
    session = owned_pomodoro(session_id, user, db)
    if session.status not in [PomodoroStatus.RUNNING, PomodoroStatus.PAUSED]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only active sessions can be completed")
    now = datetime.now(UTC)
    checkpoint_running_session(session, now)
    session.status, session.ended_at = PomodoroStatus.COMPLETED, now
    db.commit()
    db.refresh(session)
    return session


@router.post("/pomodoros/{session_id}/cancel", response_model=PomodoroRead)
def cancel_pomodoro(session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> PomodoroSession:
    session = owned_pomodoro(session_id, user, db)
    if session.status not in [PomodoroStatus.RUNNING, PomodoroStatus.PAUSED]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only active sessions can be cancelled")
    now = datetime.now(UTC)
    checkpoint_running_session(session, now)
    session.status, session.ended_at = PomodoroStatus.CANCELLED, now
    db.commit()
    db.refresh(session)
    return session
