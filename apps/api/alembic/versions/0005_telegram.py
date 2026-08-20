"""Retained Alembic revision for databases that previously applied Telegram setup.

The Telegram feature was reverted from the application, but some local databases
were already recorded at this revision. Keeping the revision lets Alembic read
that history without applying Telegram functionality again.
"""

from alembic import op

revision = "0005_telegram"
down_revision = "0004_pomodoros"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """No-op compatibility revision."""


def downgrade() -> None:
    """No-op compatibility revision."""
