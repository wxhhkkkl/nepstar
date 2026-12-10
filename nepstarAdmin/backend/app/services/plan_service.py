"""Health plan business logic (关联商品有序；指标严格精确关联)."""

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.new.sa_indicator import SAIndicator
from ..models.new.sa_plan import SAPlan, SAPlanIndicator, SAPlanProduct, SAPlanTcmProduct
from ..models.new.sa_product import SAProduct
from ..schemas.plan import PlanCreate, PlanUpdate


def dedup_ids(ids: list[int]) -> list[int]:
    """Ordered de-duplication, preserving first-seen order (FR-304)."""
    seen: set[int] = set()
    out: list[int] = []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def _list_row(row: SAPlan) -> dict:
    return {
        "id": row.id,
        "name": row.plan_name,
        "description": row.description,
        "image_url": row.image_url,
        "nutrition_description": row.nutrition_description,
        "tcm_description": row.tcm_description,
        "trigger_score_below": row.trigger_score_below,
        "status": row.status,
        "sort_order": row.sort_order,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


async def _counts(db: AsyncSession, plan_ids: list[int]) -> tuple[dict, dict]:
    if not plan_ids:
        return {}, {}
    pc = dict(
        (
            await db.execute(
                select(SAPlanProduct.plan_id, func.count())
                .where(SAPlanProduct.plan_id.in_(plan_ids))
                .group_by(SAPlanProduct.plan_id)
            )
        ).all()
    )
    ic = dict(
        (
            await db.execute(
                select(SAPlanIndicator.plan_id, func.count())
                .where(SAPlanIndicator.plan_id.in_(plan_ids))
                .group_by(SAPlanIndicator.plan_id)
            )
        ).all()
    )
    return pc, ic


async def list_plans(
    db: AsyncSession, page: int = 1, page_size: int = 10, keyword: str = ""
) -> dict:
    stmt = select(SAPlan)
    count_stmt = select(func.count()).select_from(SAPlan)
    if keyword:
        cond = or_(SAPlan.plan_name.contains(keyword), SAPlan.description.contains(keyword))
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)
    total = (await db.execute(count_stmt)).scalar() or 0
    rows = (
        (
            await db.execute(
                stmt.order_by(SAPlan.sort_order, SAPlan.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    pc, ic = await _counts(db, [r.id for r in rows])
    records = []
    for r in rows:
        item = _list_row(r)
        item["product_count"] = pc.get(r.id, 0)
        item["indicator_count"] = ic.get(r.id, 0)
        records.append(item)
    return {"records": records, "total": total, "page": page, "page_size": page_size}


async def get_plan_detail(db: AsyncSession, plan_id: int) -> dict:
    row = (await db.execute(select(SAPlan).where(SAPlan.id == plan_id))).scalar_one_or_none()
    if row is None:
        raise ValueError("plan.not_found")
    detail = _list_row(row)

    product_rows = (
        await db.execute(
            select(SAPlanProduct, SAProduct)
            .join(SAProduct, SAProduct.id == SAPlanProduct.product_id)
            .where(SAPlanProduct.plan_id == plan_id)
            .order_by(SAPlanProduct.sort_order, SAPlanProduct.id)
        )
    ).all()
    detail["products"] = [
        {
            "product_id": p.product_id,
            "name": prod.product_name,
            "cover_url": prod.cover_url,
            "sort_order": p.sort_order,
        }
        for p, prod in product_rows
    ]

    tcm_rows = (
        await db.execute(
            select(SAPlanTcmProduct, SAProduct)
            .join(SAProduct, SAProduct.id == SAPlanTcmProduct.product_id)
            .where(SAPlanTcmProduct.plan_id == plan_id)
            .order_by(SAPlanTcmProduct.sort_order, SAPlanTcmProduct.id)
        )
    ).all()
    detail["tcm_products"] = [
        {
            "product_id": p.product_id,
            "name": prod.product_name,
            "cover_url": prod.cover_url,
            "sort_order": p.sort_order,
        }
        for p, prod in tcm_rows
    ]

    ind_rows = (
        await db.execute(
            select(SAPlanIndicator, SAIndicator)
            .join(SAIndicator, SAIndicator.id == SAPlanIndicator.indicator_id)
            .where(SAPlanIndicator.plan_id == plan_id)
        )
    ).all()
    # Deterministic, grouped ordering (FR-305): each level-1 category first (by its
    # sort_order), then its level-2 children (by their sort_order), then the next category.
    parent_names: dict[int, str] = {
        ind.id: ind.ind_name for _, ind in ind_rows if ind.parent_id is None
    }
    parent_rank: dict[int, tuple[int, int]] = {
        ind.id: (ind.sort_order, ind.id) for _, ind in ind_rows if ind.parent_id is None
    }
    missing_parents = [
        ind.parent_id
        for _, ind in ind_rows
        if ind.parent_id is not None and ind.parent_id not in parent_rank
    ]
    if missing_parents:
        for pid, pname, psort in (
            await db.execute(
                select(SAIndicator.id, SAIndicator.ind_name, SAIndicator.sort_order).where(
                    SAIndicator.id.in_(missing_parents)
                )
            )
        ).all():
            parent_names[pid] = pname
            parent_rank[pid] = (psort, pid)

    items = [
        {
            "indicator_id": ind.id,
            "level": 1 if ind.parent_id is None else 2,
            "code": ind.ind_code,
            "name": ind.ind_name,
            "parent_id": ind.parent_id,
            "parent_name": parent_names.get(ind.parent_id) if ind.parent_id else None,
            "status": ind.status,
            "sort_order": ind.sort_order,
        }
        for _, ind in ind_rows
    ]

    def _key(item: dict) -> tuple:
        if item["parent_id"] is None:
            category = (item["sort_order"], item["indicator_id"])
            depth = 0
        else:
            category = parent_rank.get(item["parent_id"], (10**9, item["parent_id"]))
            depth = 1
        return (category, depth, item["sort_order"], item["indicator_id"])

    detail["indicators"] = [
        {k: v for k, v in item.items() if k != "sort_order"} for item in sorted(items, key=_key)
    ]
    return detail


async def _replace_products(db: AsyncSession, plan_id: int, ids: list[int]) -> None:
    ordered = dedup_ids(ids)
    if ordered:
        found = set(
            (await db.execute(select(SAProduct.id).where(SAProduct.id.in_(ordered))))
            .scalars()
            .all()
        )
        for pid in ordered:
            if pid not in found:
                raise ValueError("plan.product_not_found")
    for row in (
        (await db.execute(select(SAPlanProduct).where(SAPlanProduct.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(row)
    await db.flush()
    for idx, pid in enumerate(ordered):
        db.add(SAPlanProduct(plan_id=plan_id, product_id=pid, sort_order=idx))


async def _replace_tcm_products(db: AsyncSession, plan_id: int, ids: list[int]) -> None:
    ordered = dedup_ids(ids)
    if ordered:
        found = set(
            (await db.execute(select(SAProduct.id).where(SAProduct.id.in_(ordered))))
            .scalars()
            .all()
        )
        for pid in ordered:
            if pid not in found:
                raise ValueError("plan.product_not_found")
    for row in (
        (await db.execute(select(SAPlanTcmProduct).where(SAPlanTcmProduct.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(row)
    await db.flush()
    for idx, pid in enumerate(ordered):
        db.add(SAPlanTcmProduct(plan_id=plan_id, product_id=pid, sort_order=idx))


async def _replace_indicators(db: AsyncSession, plan_id: int, ids: list[int]) -> None:
    ordered = dedup_ids(ids)
    if ordered:
        found = set(
            (await db.execute(select(SAIndicator.id).where(SAIndicator.id.in_(ordered))))
            .scalars()
            .all()
        )
        for iid in ordered:
            if iid not in found:
                raise ValueError("plan.indicator_not_found")
    for row in (
        (await db.execute(select(SAPlanIndicator).where(SAPlanIndicator.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(row)
    await db.flush()
    for iid in ordered:
        db.add(SAPlanIndicator(plan_id=plan_id, indicator_id=iid))


async def create_plan(db: AsyncSession, data: PlanCreate) -> dict:
    row = SAPlan(
        plan_name=data.name,
        description=data.description,
        image_url=data.image_url or None,
        nutrition_description=data.nutrition_description or None,
        tcm_description=data.tcm_description or None,
        trigger_score_below=data.trigger_score_below,
        status=data.status,
        sort_order=data.sort_order,
    )
    db.add(row)
    await db.flush()
    await _replace_products(db, row.id, data.product_ids)
    await _replace_tcm_products(db, row.id, data.tcm_product_ids)
    await _replace_indicators(db, row.id, data.indicator_ids)
    await db.commit()
    return await get_plan_detail(db, row.id)


async def update_plan(db: AsyncSession, plan_id: int, data: PlanUpdate) -> dict:
    row = (await db.execute(select(SAPlan).where(SAPlan.id == plan_id))).scalar_one_or_none()
    if row is None:
        raise ValueError("plan.not_found")
    if data.name is not None:
        row.plan_name = data.name
    if data.description is not None:
        row.description = data.description
    if data.image_url is not None:
        row.image_url = data.image_url or None
    if data.nutrition_description is not None:
        row.nutrition_description = data.nutrition_description or None
    if data.tcm_description is not None:
        row.tcm_description = data.tcm_description or None
    if data.trigger_score_below is not None:
        row.trigger_score_below = data.trigger_score_below
    if data.status is not None:
        row.status = data.status
    if data.sort_order is not None:
        row.sort_order = data.sort_order
    if data.product_ids is not None:
        await _replace_products(db, plan_id, data.product_ids)
    if data.tcm_product_ids is not None:
        await _replace_tcm_products(db, plan_id, data.tcm_product_ids)
    if data.indicator_ids is not None:
        await _replace_indicators(db, plan_id, data.indicator_ids)
    await db.commit()
    return await get_plan_detail(db, plan_id)


async def delete_plan(db: AsyncSession, plan_id: int) -> None:
    row = (await db.execute(select(SAPlan).where(SAPlan.id == plan_id))).scalar_one_or_none()
    if row is None:
        raise ValueError("plan.not_found")
    for jrow in (
        (await db.execute(select(SAPlanProduct).where(SAPlanProduct.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(jrow)
    for jrow in (
        (await db.execute(select(SAPlanTcmProduct).where(SAPlanTcmProduct.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(jrow)
    for jrow in (
        (await db.execute(select(SAPlanIndicator).where(SAPlanIndicator.plan_id == plan_id)))
        .scalars()
        .all()
    ):
        await db.delete(jrow)
    await db.delete(row)
    await db.commit()
