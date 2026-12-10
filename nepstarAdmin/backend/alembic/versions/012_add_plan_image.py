"""Add plan image URL to sa_plan in nepstar only.

Revision ID: 012
Revises: 011

Do not run through the repository's default alembic.ini: its sample URL targets
another database. This revision checks the configured and current database
before issuing any DDL; the migration runner must use nepstar itself.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "nepstar"


def _assert_nepstar_target() -> None:
    bind = op.get_bind()
    configured_database = getattr(getattr(bind.engine, "url", None), "database", None)
    if configured_database != SCHEMA:
        raise RuntimeError("Plan image migration requires a nepstar connection URL")
    if bind.exec_driver_sql("SELECT DATABASE()").scalar() != SCHEMA:
        raise RuntimeError("Plan image migration requires nepstar as the current database")


def _column_exists() -> bool:
    return bool(
        op.get_bind()
        .exec_driver_sql(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = 'nepstar' AND TABLE_NAME = 'sa_plan' "
            "AND COLUMN_NAME = 'image_url'"
        )
        .scalar()
    )


def upgrade() -> None:
    _assert_nepstar_target()
    if not _column_exists():
        op.add_column(
            "sa_plan",
            sa.Column("image_url", sa.String(500), nullable=True, comment="方案展示图片"),
            schema=SCHEMA,
        )


def downgrade() -> None:
    _assert_nepstar_target()
    if _column_exists():
        op.drop_column("sa_plan", "image_url", schema=SCHEMA)
