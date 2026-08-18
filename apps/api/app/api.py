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
from app.models import Label, Priority, Project, RefreshToken, Task, TaskStatus, User, task_labels
from app.schemas import LabelCreate, LabelRead, LoginRequest, ProjectCreate, ProjectRead, RefreshRequest, TaskCreate, TaskRead, TaskUpdate, TokenPair, UserCreate, UserRead

router = APIRouter(prefix="/api/v1")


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
