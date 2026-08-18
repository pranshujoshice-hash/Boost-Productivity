"""board columns"""
from alembic import op
import sqlalchemy as sa

revision = "0003_board_columns"
down_revision = "0002_projects_labels"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("board_columns", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("name", sa.String(80), nullable=False), sa.Column("key", sa.String(32), nullable=False), sa.Column("position", sa.Integer(), nullable=False), sa.Column("wip_limit", sa.Integer()), sa.Column("is_done", sa.Boolean(), nullable=False))
    op.create_index("ix_board_columns_user_id", "board_columns", ["user_id"])


def downgrade() -> None:
    op.drop_table("board_columns")
