"""add products check constraints

Revision ID: d1bfd4b35c6e
Revises: 0bf4a0f2437c
Create Date: 2026-12-29 20:09:16.755220

"""

from collections.abc import Sequence

from alembic import op

revision: str = "d1bfd4b35c6e"
down_revision: str | Sequence[str] | None = "0bf4a0f2437c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        constraint_name="ck_products_name_range",
        table_name="products",
        condition="char_length(name) > 0 and char_length(name) <= 255",
    )
    op.create_check_constraint(
        constraint_name="ck_products_description_range",
        table_name="products",
        condition="char_length(description) <= 5000",
    )
    op.create_check_constraint(
        constraint_name="ck_products_image_range",
        table_name="products",
        condition="char_length(image) > 0 and char_length(image) <= 2048",
    )
    op.create_check_constraint(
        constraint_name="ck_products_category_range",
        table_name="products",
        condition="char_length(category) > 0 and char_length(category) <= 128",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        constraint_name="ck_products_name_range",
        table_name="products",
        type_="check",
    )
    op.drop_constraint(
        constraint_name="ck_products_description_range",
        table_name="products",
        type_="check",
    )
    op.drop_constraint(
        constraint_name="ck_products_image_range",
        table_name="products",
        type_="check",
    )
    op.drop_constraint(
        constraint_name="ck_products_category_range",
        table_name="products",
        type_="check",
    )
