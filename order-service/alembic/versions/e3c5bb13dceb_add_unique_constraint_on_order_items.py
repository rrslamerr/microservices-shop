"""add unique constraint on order_items

Revision ID: e3c5bb13dceb
Revises: 186f8aeded08
Create Date: 2026-12-30 22:19:51.073436

"""

from collections.abc import Sequence

from alembic import op

revision: str = "e3c5bb13dceb"
down_revision: str | Sequence[str] | None = "186f8aeded08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_unique_constraint(
        "uq_order_items_order_product", "order_items", ["order_id", "product_id"]
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_order_items_order_product", "order_items", type_="unique")
