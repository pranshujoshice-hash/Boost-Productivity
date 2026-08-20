"""audit events and user workspace preferences"""

import sqlalchemy as sa
from alembic import op

revision = "0006_audit_preferences"
down_revision = "0005_telegram"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("audit_events", sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("entity_type", sa.String(32), nullable=False), sa.Column("entity_id", sa.Uuid(), nullable=False), sa.Column("action", sa.String(64), nullable=False), sa.Column("payload_json", sa.JSON(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False))
    op.create_index("ix_audit_events_user_id", "audit_events", ["user_id"]); op.create_index("ix_audit_events_created_at", "audit_events", ["created_at"])
    op.create_table("user_preferences", sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True), sa.Column("view", sa.String(24), nullable=False), sa.Column("filters_json", sa.JSON(), nullable=False), sa.Column("sort", sa.String(32), nullable=False), sa.Column("direction", sa.String(4), nullable=False))


def downgrade() -> None:
    op.drop_table("user_preferences"); op.drop_index("ix_audit_events_created_at", table_name="audit_events"); op.drop_index("ix_audit_events_user_id", table_name="audit_events"); op.drop_table("audit_events")
