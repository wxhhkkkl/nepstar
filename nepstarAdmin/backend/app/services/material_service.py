"""素材库（sa_material）业务：批量上传、列表、删除、按文件名建立索引。"""

import os
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.new.sa_material import SAMaterial
from . import oss_service


def basename(name: str) -> str:
    return os.path.basename((name or "").replace("\\", "/")).strip()


def _row(row: SAMaterial) -> dict:
    return {
        "id": row.id,
        "file_name": row.file_name,
        "url": row.url,
        "content_type": row.content_type,
        "size_bytes": row.size_bytes,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def build_material_index(rows: list[tuple[str, str]]) -> tuple[dict[str, str], dict[str, str]]:
    """Build case-insensitive maps: full filename -> url and stem -> url."""
    exact: dict[str, str] = {}
    by_stem: dict[str, str] = {}
    for file_name, url in rows:
        key = basename(file_name).lower()
        if not key:
            continue
        exact.setdefault(key, url)
        by_stem.setdefault(os.path.splitext(key)[0], url)
    return exact, by_stem


def match_material_name(
    name: str, exact: dict[str, str], by_stem: dict[str, str]
) -> str | None:
    """Match 'abc.jpg' or extension-less 'abc' against the material library."""
    cleaned = basename(name).lower()
    if not cleaned:
        return None
    if cleaned in exact:
        return exact[cleaned]
    return by_stem.get(os.path.splitext(cleaned)[0])


async def material_index(db: AsyncSession) -> tuple[dict[str, str], dict[str, str]]:
    rows = (await db.execute(select(SAMaterial.file_name, SAMaterial.url))).all()
    return build_material_index([(row[0], row[1]) for row in rows])


async def list_materials(
    db: AsyncSession, page: int = 1, page_size: int = 20, keyword: str = ""
) -> dict:
    stmt = select(SAMaterial)
    count_stmt = select(func.count()).select_from(SAMaterial)
    if keyword:
        cond = or_(SAMaterial.file_name.contains(keyword), SAMaterial.url.contains(keyword))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    total = (await db.execute(count_stmt)).scalar() or 0
    rows = (
        (
            await db.execute(
                stmt.order_by(SAMaterial.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return {
        "records": [_row(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


async def save_material(
    db: AsyncSession, file_name: str, data: bytes, content_type: str | None
) -> dict:
    """Upload image to OSS and upsert sa_material by (case-insensitive) file_name."""
    cleaned = basename(file_name)
    if not cleaned:
        raise ValueError("material.invalid_name")
    ext = os.path.splitext(cleaned)[1].lower() or ".jpg"
    url = oss_service.upload_image(data, ext, content_type)
    existing = (
        await db.execute(
            select(SAMaterial).where(func.lower(SAMaterial.file_name) == cleaned.lower())
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.file_name = cleaned
        existing.url = url
        existing.content_type = content_type
        existing.size_bytes = len(data)
        existing.updated_at = datetime.utcnow()
        status = "replaced"
        row = existing
    else:
        row = SAMaterial(
            file_name=cleaned,
            url=url,
            content_type=content_type,
            size_bytes=len(data),
        )
        db.add(row)
        status = "uploaded"
    await db.commit()
    return {"id": row.id, "file_name": row.file_name, "url": url, "status": status}


async def delete_material(db: AsyncSession, material_id: int) -> None:
    row = (
        await db.execute(select(SAMaterial).where(SAMaterial.id == material_id))
    ).scalar_one_or_none()
    if row is None:
        raise ValueError("material.not_found")
    await db.delete(row)
    await db.commit()
