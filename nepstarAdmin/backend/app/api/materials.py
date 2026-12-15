"""Material library API routes (素材库)."""

import os

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..schemas.response import ApiResponse
from ..security.rbac import get_current_user
from ..services import material_service

router = APIRouter(prefix="/materials", tags=["materials"])


@router.get("")
async def list_materials(
    page: int = 1,
    page_size: int = 20,
    keyword: str = "",
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
):
    data = await material_service.list_materials(db, page, page_size, keyword)
    return ApiResponse(data=data)


@router.post("/batch-upload")
async def batch_upload_materials(
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    user=Depends(get_current_user),
):
    results: list[dict] = []
    uploaded = replaced = failed = 0
    for upload in files:
        file_name = os.path.basename((upload.filename or "").replace("\\", "/")).strip()
        content_type = (upload.content_type or "").lower()
        if not file_name:
            failed += 1
            results.append(
                {"file_name": "", "status": "failed", "message": "material.invalid_name"}
            )
            continue
        if not content_type.startswith("image/"):
            failed += 1
            results.append(
                {
                    "file_name": file_name,
                    "status": "failed",
                    "message": "material.upload_invalid_type",
                }
            )
            continue
        data = await upload.read()
        if len(data) > settings.OSS_UPLOAD_MAX_BYTES:
            failed += 1
            results.append(
                {
                    "file_name": file_name,
                    "status": "failed",
                    "message": "material.upload_too_large",
                }
            )
            continue
        try:
            saved = await material_service.save_material(db, file_name, data, content_type)
        except ValueError as exc:
            key = str(exc)
            if key.startswith("product.upload_"):
                key = key.replace("product.upload_", "material.upload_", 1)
            failed += 1
            results.append({"file_name": file_name, "status": "failed", "message": key})
            continue
        except Exception:  # noqa: BLE001 - keep the rest of the batch going
            await db.rollback()
            failed += 1
            results.append(
                {
                    "file_name": file_name,
                    "status": "failed",
                    "message": "material.upload_failed",
                }
            )
            continue
        if saved["status"] == "replaced":
            replaced += 1
        else:
            uploaded += 1
        results.append(saved)
    return ApiResponse(
        data={"uploaded": uploaded, "replaced": replaced, "failed": failed, "results": results}
    )


@router.delete("/{material_id}")
async def delete_material(
    material_id: int, db: AsyncSession = Depends(get_db), user=Depends(get_current_user)
):
    try:
        await material_service.delete_material(db, material_id)
    except ValueError as exc:
        return ApiResponse(code=404, message=str(exc))
    return ApiResponse()
