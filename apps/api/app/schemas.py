from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import PomodoroKind, PomodoroStatus, Priority, TaskStatus


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: EmailStr
    display_name: str | None
    timezone: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    priority: Priority = Priority.MEDIUM
    due_at: datetime | None = None
    estimate_minutes: int | None = Field(default=None, ge=1, le=1440)
    project_id: UUID | None = None
    label_ids: list[UUID] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    description: str | None = None
    status: TaskStatus | None = None
    priority: Priority | None = None
    due_at: datetime | None = None
    estimate_minutes: int | None = Field(default=None, ge=1, le=1440)
    project_id: UUID | None = None
    label_ids: list[UUID] | None = None


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: Priority
    due_at: datetime | None
    estimate_minutes: int | None
    position: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    project_id: UUID | None
    label_ids: list[UUID] = Field(default_factory=list)
    label_colors: dict[str, str | None] = Field(default_factory=dict)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    color: str | None = Field(default=None, max_length=16)


class ProjectRead(ProjectCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class LabelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    color: str | None = Field(default=None, max_length=16)


class LabelRead(LabelCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class BoardColumnRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    key: str
    position: int
    wip_limit: int | None
    is_done: bool


class BoardColumnUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    wip_limit: int | None = Field(default=None, ge=1)


class TaskMove(BaseModel):
    status: TaskStatus
    position: int = Field(ge=0)


class PomodoroCreate(BaseModel):
    task_id: UUID | None = None
    kind: PomodoroKind = PomodoroKind.WORK
    planned_seconds: int = Field(default=1500, ge=60, le=14400)


class PomodoroRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    task_id: UUID | None
    kind: PomodoroKind
    status: PomodoroStatus
    started_at: datetime | None
    paused_at: datetime | None
    ended_at: datetime | None
    planned_seconds: int
    actual_seconds: int


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    entity_type: str
    entity_id: UUID
    action: str
    payload_json: dict
    created_at: datetime


class PreferenceUpdate(BaseModel):
    view: str = Field(pattern="^(board|list|pomodoro)$")
    filters_json: dict = Field(default_factory=dict)
    sort: str = Field(default="created_at", pattern="^(created_at|updated_at|due_at|priority|title|position)$")
    direction: str = Field(default="desc", pattern="^(asc|desc)$")


class PreferenceRead(PreferenceUpdate):
    model_config = ConfigDict(from_attributes=True)
