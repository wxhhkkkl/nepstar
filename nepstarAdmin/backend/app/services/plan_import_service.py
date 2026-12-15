"""方案 Excel 批量导入（图片按素材库文件名匹配；商品按名称/ID，指标按编码/名称/ID）。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models.new.sa_indicator import SAIndicator
from ..models.new.sa_plan import SAPlan, SAPlanIndicator, SAPlanProduct, SAPlanTcmProduct
from ..models.new.sa_product import SAProduct
from . import material_service
from .excel_utils import cell, header_map, load_rows, parse_int, parse_status, split_tokens
from .plan_service import dedup_ids

ALIASES = {
    "name": ["方案名称", "名称", "name", "plan_name"],
    "description": ["方案描述", "描述", "description"],
    "image": ["方案图片文件名", "方案图片", "图片文件名", "图片", "image", "image_url"],
    "trigger_score_below": ["触发分数", "分数", "trigger_score_below"],
    "nutrition_description": ["营养保健方案描述", "营养描述", "nutrition_description"],
    "product_names": ["营养保健产品", "营养保健方案产品", "关联商品", "products"],
    "tcm_description": ["中医调理方案描述", "中医描述", "tcm_description"],
    "tcm_product_names": ["中医调理产品", "中医调理商品", "中医商品", "tcm_products"],
    "indicator_names": ["关联指标", "指标", "indicators"],
    "sort_order": ["排序", "sort_order"],
    "status": ["状态", "status"],
}
REQUIRED = ("name",)


def _map_header(rows):
    try:
        return header_map(rows, ALIASES, REQUIRED)
    except ValueError as exc:
        key = str(exc)
        if key == "import.missing_columns":
            raise ValueError("plan.import_missing_name_column") from exc
        raise ValueError(f"plan.{key}") from exc


def _name_index(rows) -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for row_id, name in rows:
        key = (name or "").strip().lower()
        if key:
            index.setdefault(key, []).append(int(row_id))
    return index


def resolve_entity_ids(
    raw: str,
    name_map: dict[str, list[int]],
    code_map: dict[str, int],
    id_set: set[int],
) -> tuple[list[int], list[str]]:
    """Match tokens by code, then unique name, then numeric ID."""
    ids: list[int] = []
    unmatched: list[str] = []
    for token in split_tokens(raw):
        key = token.strip().lower()
        candidates: list[int] = []
        if key in code_map:
            candidates = [code_map[key]]
        elif key in name_map:
            candidates = name_map[key]
        elif token.strip().isdigit() and int(token.strip()) in id_set:
            candidates = [int(token.strip())]
        if len(candidates) == 1:
            if candidates[0] not in ids:
                ids.append(candidates[0])
        else:
            unmatched.append(token)
    return ids, unmatched


def resolve_plan_image(
    raw: str,
    exact: dict[str, str],
    by_stem: dict[str, str],
    default_url: str,
) -> tuple[str | None, bool]:
    """Return (image_url, used_default). Empty cell keeps no image."""
    tokens = split_tokens(raw)
    if not tokens:
        return None, False
    for token in tokens:
        if token.lower().startswith(("http://", "https://")):
            return token, False
        url = material_service.match_material_name(token, exact, by_stem)
        if url:
            return url, False
    return default_url, True


async def import_plans(db: AsyncSession, data: bytes) -> dict:
    rows = load_rows(data)
    mapping, data_rows = _map_header(rows)
    exact, by_stem = await material_service.material_index(db)
    existing_names = set((await db.execute(select(SAPlan.plan_name))).scalars().all())

    product_rows = (await db.execute(select(SAProduct.id, SAProduct.product_name))).all()
    product_name_map = _name_index(product_rows)
    product_ids = {int(product_id) for product_id, _ in product_rows}

    indicator_rows = (
        await db.execute(select(SAIndicator.id, SAIndicator.ind_code, SAIndicator.ind_name))
    ).all()
    indicator_name_map = _name_index([(iid, name) for iid, _, name in indicator_rows])
    indicator_code_map = {
        (code or "").strip().lower(): int(iid)
        for iid, code, _ in indicator_rows
        if (code or "").strip()
    }
    indicator_ids = {int(iid) for iid, _, _ in indicator_rows}

    seen_names: set[str] = set()
    results: list[dict] = []
    imported = skipped = failed = 0

    for row_number, row in data_rows:
        name = cell(row, mapping, "name")
        base = {"row": row_number, "name": name}
        if not name:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_name_required"}
            )
            continue
        if len(name) > 100:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_name_too_long"}
            )
            continue
        if name in existing_names:
            skipped += 1
            results.append({**base, "status": "skipped", "message": "plan.import_exists"})
            continue
        if name in seen_names:
            skipped += 1
            results.append(
                {**base, "status": "skipped", "message": "plan.import_duplicate_in_file"}
            )
            continue

        description = cell(row, mapping, "description") or None
        nutrition_description = cell(row, mapping, "nutrition_description") or None
        tcm_description = cell(row, mapping, "tcm_description") or None
        if any(
            value and len(value) > 500
            for value in (description, nutrition_description, tcm_description)
        ):
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_field_too_long"}
            )
            continue
        try:
            trigger_score_below = parse_int(
                cell(row, mapping, "trigger_score_below"), 80
            )
        except ValueError:
            trigger_score_below = -1
        if not 0 <= trigger_score_below <= 100:
            failed += 1
            results.append(
                {
                    **base,
                    "status": "failed",
                    "message": "plan.import_invalid_trigger_score",
                }
            )
            continue
        try:
            status = parse_status(cell(row, mapping, "status"), 1)
        except ValueError:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_invalid_status"}
            )
            continue
        try:
            sort_order = parse_int(cell(row, mapping, "sort_order"), 0)
        except ValueError:
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_invalid_sort_order"}
            )
            continue

        image_url, used_default = resolve_plan_image(
            cell(row, mapping, "image"), exact, by_stem, settings.DEFAULT_IMAGE_URL
        )
        product_ids_selected, unmatched_products = resolve_entity_ids(
            cell(row, mapping, "product_names"),
            product_name_map,
            {},
            product_ids,
        )
        tcm_product_ids, unmatched_tcm_products = resolve_entity_ids(
            cell(row, mapping, "tcm_product_names"),
            product_name_map,
            {},
            product_ids,
        )
        indicator_ids_selected, unmatched_indicators = resolve_entity_ids(
            cell(row, mapping, "indicator_names"),
            indicator_name_map,
            indicator_code_map,
            indicator_ids,
        )

        try:
            plan = SAPlan(
                plan_name=name,
                description=description,
                image_url=image_url,
                nutrition_description=nutrition_description,
                tcm_description=tcm_description,
                trigger_score_below=trigger_score_below,
                status=status,
                sort_order=sort_order,
            )
            db.add(plan)
            await db.flush()
            for index, product_id in enumerate(dedup_ids(product_ids_selected)):
                db.add(
                    SAPlanProduct(
                        plan_id=plan.id, product_id=product_id, sort_order=index
                    )
                )
            for index, product_id in enumerate(dedup_ids(tcm_product_ids)):
                db.add(
                    SAPlanTcmProduct(
                        plan_id=plan.id, product_id=product_id, sort_order=index
                    )
                )
            for indicator_id in dedup_ids(indicator_ids_selected):
                db.add(SAPlanIndicator(plan_id=plan.id, indicator_id=indicator_id))
            await db.commit()
        except Exception:  # noqa: BLE001 - one bad row must not abort the batch
            await db.rollback()
            failed += 1
            results.append(
                {**base, "status": "failed", "message": "plan.import_row_failed"}
            )
            continue

        imported += 1
        seen_names.add(name)
        results.append(
            {
                **base,
                "status": "imported",
                "message": None,
                "used_default_image": used_default,
                "unmatched_products": unmatched_products,
                "unmatched_tcm_products": unmatched_tcm_products,
                "unmatched_indicators": unmatched_indicators,
            }
        )

    return {
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
        "rows": results,
    }


def template_headers() -> tuple[list[str], list[str]]:
    headers = [
        "方案名称",
        "方案描述",
        "方案图片文件名",
        "触发分数",
        "营养保健方案描述",
        "营养保健产品",
        "中医调理方案描述",
        "中医调理产品",
        "关联指标",
        "排序",
        "状态",
    ]
    example = [
        "示例方案（可删除）",
        "方案描述示例",
        "plan.jpg",
        "80",
        "营养保健说明示例",
        "商品A,商品B",
        "中医调理说明示例",
        "商品C",
        "HT001,HT002",
        "0",
        "1",
    ]
    return headers, example
