"""pomodoro sessions"""
from alembic import op
import sqlalchemy as sa

revision = "0004_pomodoros"
down_revision = "0003_board_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("pomodoro_sessions", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("task_id", sa.Uuid(), sa.ForeignKey("tasks.id", ondelete="SET NULL")), sa.Column("kind", sa.String(24), nullable=False), sa.Column("status", sa.String(16), nullable=False), sa.Column("started_at", sa.DateTime(timezone=True)), sa.Column("paused_at", sa.DateTime(timezone=True)), sa.Column("ended_at", sa.DateTime(timezone=True)), sa.Column("planned_seconds", sa.Integer(), nullable=False), sa.Column("actual_seconds", sa.Integer(), nullable=False))
    op.create_index("ix_pomodoro_sessions_user_id", "pomodoro_sessions", ["user_id"])
    op.create_index("ix_pomodoro_sessions_task_id", "pomodoro_sessions", ["task_id"])
    op.create_index("ix_pomodoro_sessions_status", "pomodoro_sessions", ["status"])


def downgrade() -> None:
    op.drop_table("pomodoro_sessions")
