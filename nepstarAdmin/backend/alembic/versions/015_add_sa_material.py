"""add sa_material table for the material library (素材库).

Revision ID: 015
Revises: 014

商品/方案批量导入按 Excel 中的图片文件名在素材库匹配；表建在 nepstar。
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "nepstar"


def _assert_nepstar_target() -> None:
    bind = op.get_bind()
    configured_database = getattr(getattr(bind.engine, "url", None), "database", None)
    if configured_database != SCHEMA:
        raise RuntimeError("Material migration requires a nepstar connection URL")
    if bind.exec_driver_sql("SELECT DATABASE()").scalar() != SCHEMA:
        raise RuntimeError("Material migration requires nepstar as the current database")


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
    if not _table_exists("sa_material"):
        op.create_table(
            "sa_material",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("file_name", sa.String(255), nullable=False, comment="原始文件名"),
            sa.Column("url", sa.String(500), nullable=False, comment="OSS 图片 URL"),
            sa.Column("content_type", sa.String(100), nullable=True),
            sa.Column("size_bytes", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("file_name", name="uk_material_file_name"),
            schema=SCHEMA,
            comment="素材库图片",
        )


def downgrade() -> None:
    _assert_nepstar_target()
    if _table_exists("sa_material"):
        op.drop_table("sa_material", schema=SCHEMA)
