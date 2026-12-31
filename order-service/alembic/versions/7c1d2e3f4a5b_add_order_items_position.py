"""add order items position

Revision ID: 7c1d2e3f4a5b
Revises: e3c5bb13dceb
Create Date: 2026-12-30 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7c1d2e3f4a5b"
down_revision: str | Sequence[str] | None = "e3c5bb13dceb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("order_items", sa.Column("position", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE order_items
        SET position = ranked.rn - 1
        FROM (
            SELECT id, row_number() OVER (PARTITION BY order_id ORDER BY id) AS rn
            FROM order_items
        ) AS ranked
        WHERE order_items.id = ranked.id
        """
    )
    op.alter_column("order_items", "position", nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("order_items", "position")
