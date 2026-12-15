"""Built-in static assets (默认占位图等，无鉴权)."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter(prefix="/assets", tags=["assets"])

_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"


@router.get("/default-product.png")
async def default_product_image():
    return FileResponse(
        _ASSET_DIR / "default-product.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )
