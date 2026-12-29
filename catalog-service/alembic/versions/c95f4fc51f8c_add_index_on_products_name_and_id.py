"""add index on products name and id

Revision ID: c95f4fc51f8c
Revises: d1bfd4b35c6e
Create Date: 2026-12-29 20:27:15.474630

"""

from collections.abc import Sequence

from alembic import op

revision: str = "c95f4fc51f8c"
down_revision: str | Sequence[str] | None = "d1bfd4b35c6e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index("ix_products_name_id", "products", ["name", "id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_products_name_id", table_name="products")
