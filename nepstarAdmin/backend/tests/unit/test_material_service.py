"""Unit tests for material_service (index/matching + upload upsert, no DB/OSS)."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.new.sa_material import SAMaterial
from app.services import material_service, oss_service


def test_build_index_and_match_case_insensitive_without_extension():
    exact, by_stem = material_service.build_material_index(
        [("Product-A.JPG", "https://x/a.jpg"), ("b.png", "https://x/b.png")]
    )
    assert material_service.match_material_name("product-a.jpg", exact, by_stem) == "https://x/a.jpg"
    assert material_service.match_material_name("PRODUCT-A", exact, by_stem) == "https://x/a.jpg"
    assert material_service.match_material_name("C:\\pics\\b.PNG", exact, by_stem) == "https://x/b.png"
    assert material_service.match_material_name("missing.jpg", exact, by_stem) is None
    assert material_service.match_material_name("", exact, by_stem) is None


@pytest.mark.asyncio
async def test_save_material_creates_new_row(monkeypatch):
    db = AsyncMock(spec=AsyncSession)
    db.add = MagicMock()
    db.execute.return_value = MagicMock(scalar_one_or_none=MagicMock(return_value=None))
    monkeypatch.setattr(oss_service, "upload_image", lambda data, ext, ct: f"https://x/new{ext}")

    saved = await material_service.save_material(db, "C:\\pics\\a.PNG", b"bytes", "image/png")
    assert saved["status"] == "uploaded"
    assert saved["file_name"] == "a.PNG"
    assert saved["url"] == "https://x/new.png"
    row = db.add.call_args[0][0]
    assert isinstance(row, SAMaterial)
    assert row.file_name == "a.PNG"
    assert row.size_bytes == 5
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_save_material_replaces_existing_by_filename(monkeypatch):
    existing = SAMaterial(id=7, file_name="a.jpg", url="https://x/old.jpg")
    db = AsyncMock(spec=AsyncSession)
    db.add = MagicMock()
    db.execute.return_value = MagicMock(scalar_one_or_none=MagicMock(return_value=existing))
    monkeypatch.setattr(oss_service, "upload_image", lambda data, ext, ct: "https://x/new.jpg")

    saved = await material_service.save_material(db, "a.jpg", b"xx", "image/jpeg")
    assert saved["status"] == "replaced"
    assert existing.url == "https://x/new.jpg"
    assert existing.size_bytes == 2
    db.add.assert_not_called()


@pytest.mark.asyncio
async def test_delete_material_not_found():
    db = AsyncMock(spec=AsyncSession)
    db.execute.return_value = MagicMock(scalar_one_or_none=MagicMock(return_value=None))
    with pytest.raises(ValueError, match="material.not_found"):
        await material_service.delete_material(db, 99)
