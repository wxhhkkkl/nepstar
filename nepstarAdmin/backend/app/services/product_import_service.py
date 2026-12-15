"""商品 Excel 批量导入（图片按素材库文件名自动关联，未匹配使用默认图片）。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models.new.sa_product import SAProduct, SAProductImage
from . import material_service
from .excel_utils import cell, header_map, load_rows, parse_int, parse_status, split_tokens

ALIASES = {
    "name": ["商品名称", "名称", "name", "product_name"],
    "description": ["商品描述", "描述", "description"],
    "images": ["图片文件名", "图片", "images", "image"],
    "detail_html": ["图文详情", "详情", "detail_html"],
    "sort_order": ["排序", "sort_order"],
    "status": ["状态", "status"],
}
REQUIRED = ("name",)


def resolve_images(
    raw: str,
    exact: dict[str, str],
    by_stem: dict[str, str],
    default_url: str,
    max_count: int,
) -> tuple[list[str], list[str], list[str], bool, bool]:
    """Map filename tokens to OSS URLs; fall back to the default image when none match."""
    tokens = split_tokens(raw)
    urls: list[str] = []
    matched_names: list[str] = []
    unmatched: list[str] = []
    for token in tokens:
        if token.lower().startswith(("http://", "https://")):
            url = token
        else:
            url = material_service.match_material_name(token, exact, by_stem)
        if url:
            matched_names.append(token)
            if url not in urls:
                urls.append(url)
        else:
            unmatched.append(token)
    truncated = len(urls) > max_count
    if truncated:
        urls = urls[:max_count]
    used_default = not urls
    if used_default:
        urls = [default_url]
    return urls, matched_names, unmatched, used_default, truncated


def _map_header(rows):
    try:
        return header_map(rows, ALIASES, REQUIRED)
    except ValueError as exc:
        key = str(exc)
        if key == "import.missing_columns":
            raise ValueError("product.import_missing_name_column") from exc
        raise ValueError(f"product.{key}") from exc


async def import_products(db: AsyncSession, data: bytes) -> dict:
    rows = load_rows(data)
    mapping, data_rows = _map_header(rows)
    exact, by_stem = await material_service.material_index(db)
    existing_names = set(
        (await db.execute(select(SAProduct.product_name))).scalars().all()
    )
    seen_names: set[str] = set()
    default_url = settings.DEFAULT_IMAGE_URL
    results: list[dict] = []
    imported = skipped = failed = 0

    for row_number, row in data_rows:
        name = cell(row, mapping, "name")
        base = {"row": row_number, "name": name}
        if not name:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_name_required"}
            )
            continue
        if len(name) > 100:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_name_too_long"}
            )
            continue
        if name in existing_names:
            skipped += 1
            results.append(
                {**base, "status": "skipped", "message": "product.import_exists"}
            )
            continue
        if name in seen_names:
            skipped += 1
            results.append(
                {**base, "status": "skipped", "message": "product.import_duplicate_in_file"}
            )
            continue

        description = cell(row, mapping, "description") or None
        if description and len(description) > 500:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_desc_too_long"}
            )
            continue
        try:
            status = parse_status(cell(row, mapping, "status"), 1)
        except ValueError:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_invalid_status"}
            )
            continue
        try:
            sort_order = parse_int(cell(row, mapping, "sort_order"), 0)
        except ValueError:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_invalid_sort_order"}
            )
            continue

        urls, matched_names, unmatched, used_default, truncated = resolve_images(
            cell(row, mapping, "images"),
            exact,
            by_stem,
            default_url,
            settings.PRODUCT_MAX_IMAGE_COUNT,
        )
        try:
            product = SAProduct(
                product_name=name,
                description=description,
                detail_html=cell(row, mapping, "detail_html") or None,
                cover_url=urls[0],
                status=status,
                sort_order=sort_order,
            )
            db.add(product)
            await db.flush()
            for index, url in enumerate(urls):
                db.add(
                    SAProductImage(
                        product_id=product.id, image_url=url, sort_order=index
                    )
                )
            await db.commit()
        except Exception:  # noqa: BLE001 - one bad row must not abort the batch
            await db.rollback()
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "product.import_row_failed"}
            )
            continue

        imported += 1
        seen_names.add(name)
        results.append(
            {
                **base,
                "status": "imported",
                "message": None,
                "matched_images": matched_names,
                "unmatched_images": unmatched,
                "used_default_image": used_default,
                "images_truncated": truncated,
            }
        )

    return {
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
        "rows": results,
    }


def template_headers() -> tuple[list[str], list[str]]:
    headers = ["商品名称", "商品描述", "图片文件名", "图文详情", "排序", "状态"]
    example = [
        "示例商品（可删除）",
        "商品描述示例",
        "example.jpg",
        "<p>图文详情HTML</p>",
        "0",
        "1",
    ]
    return headers, example
