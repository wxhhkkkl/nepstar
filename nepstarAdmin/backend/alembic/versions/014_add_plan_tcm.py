"""Add TCM description and product association to sa_plan in nepstar only.

Revision ID: 014
Revises: 013

Do not run through the repository's default alembic.ini: its sample URL targets
another database. This revision checks the configured and current database
before issuing any DDL; the migration runner must use nepstar itself.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "nepstar"


def _assert_nepstar_target() -> None:
    bind = op.get_bind()
    configured_database = getattr(getattr(bind.engine, "url", None), "database", None)
    if configured_database != SCHEMA:
        raise RuntimeError("Plan TCM migration requires a nepstar connection URL")
    if bind.exec_driver_sql("SELECT DATABASE()").scalar() != SCHEMA:
        raise RuntimeError("Plan TCM migration requires nepstar as the current database")


def _column_exists(name: str) -> bool:
    return bool(
        op.get_bind()
        .exec_driver_sql(
            "SELECT COUNT(*) FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = 'nepstar' AND TABLE_NAME = 'sa_plan' "
            f"AND COLUMN_NAME = '{name}'"
        )
        .scalar()
    )


def _table_exists(name: str) -> bool:
    return bool(
        op.get_bind()
        .exec_driver_sql(
            "SELECT COUNT(*) FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = 'nepstar' AND TABLE_NAME = "
            f"'{name}'"
        )
        .scalar()
    )


def upgrade() -> None:
    _assert_nepstar_target()
    if not _column_exists("tcm_description"):
        op.add_column(
            "sa_plan",
            sa.Column(
                "tcm_description",
                sa.String(500),
                nullable=True,
                comment="中医调理方案描述",
            ),
            schema=SCHEMA,
        )
    if not _table_exists("sa_plan_tcm_product"):
        op.create_table(
            "sa_plan_tcm_product",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("plan_id", sa.BigInteger(), nullable=False),
            sa.Column("product_id", sa.BigInteger(), nullable=False),
            sa.Column("sort_order", sa.Integer(), server_default="0"),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.UniqueConstraint("plan_id", "product_id", name="uk_plan_tcm_product"),
            schema=SCHEMA,
            comment="方案-中医调理商品关联",
        )


def downgrade() -> None:
    _assert_nepstar_target()
    if _table_exists("sa_plan_tcm_product"):
        op.drop_table("sa_plan_tcm_product", schema=SCHEMA)
    if _column_exists("tcm_description"):
        op.drop_column("sa_plan", "tcm_description", schema=SCHEMA)
