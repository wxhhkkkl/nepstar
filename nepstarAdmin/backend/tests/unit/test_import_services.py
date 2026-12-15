"""Unit tests for product/plan Excel import services (mocked DB, no live DB)."""

from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import pytest
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.new.sa_plan import SAPlan, SAPlanIndicator, SAPlanProduct, SAPlanTcmProduct
from app.models.new.sa_product import SAProduct, SAProductImage
from app.services import plan_import_service, product_import_service


def _xlsx(rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _scalar_result(values):
    result = MagicMock()
    result.scalars.return_value.all.return_value = values
    return result


def _rows_result(rows):
    result = MagicMock()
    result.all.return_value = rows
    return result


def _db():
    db = AsyncMock(spec=AsyncSession)
    db.add = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    return db


def test_resolve_images_matches_falls_back_and_truncates():
    exact = {"a.jpg": "https://x/a.jpg", "b.png": "https://x/b.png"}
    by_stem = {"a": "https://x/a.jpg", "b": "https://x/b.png"}
    urls, matched, unmatched, used_default, truncated = product_import_service.resolve_images(
        "a.jpg, B, missing.jpg, https://cdn/x.jpg", exact, by_stem, "/default.png", 10
    )
    assert urls == ["https://x/a.jpg", "https://x/b.png", "https://cdn/x.jpg"]
    assert matched == ["a.jpg", "B", "https://cdn/x.jpg"]
    assert unmatched == ["missing.jpg"]
    assert used_default is False
    assert truncated is False

    urls, _, unmatched, used_default, _ = product_import_service.resolve_images(
        "nope.jpg", exact, by_stem, "/default.png", 10
    )
    assert urls == ["/default.png"]
    assert unmatched == ["nope.jpg"]
    assert used_default is True

    urls, _, _, _, truncated = product_import_service.resolve_images(
        "a.jpg,b.png", exact, by_stem, "/default.png", 1
    )
    assert urls == ["https://x/a.jpg"]
    assert truncated is True


def test_resolve_entity_ids_code_name_id_and_unmatched():
    ids, unmatched = plan_import_service.resolve_entity_ids(
        "ht001,体脂率,21,missing,999",
        {"体脂率": [21]},
        {"ht001": 20},
        {20, 21},
    )
    assert ids == [20, 21]
    assert unmatched == ["missing", "999"]


def test_resolve_plan_image_uses_material_or_default():
    exact = {"plan.jpg": "https://x/plan.jpg"}
    by_stem = {"plan": "https://x/plan.jpg"}
    assert plan_import_service.resolve_plan_image("", exact, by_stem, "/default.png") == (
        None,
        False,
    )
    assert plan_import_service.resolve_plan_image(
        "plan.jpg", exact, by_stem, "/default.png"
    ) == ("https://x/plan.jpg", False)
    assert plan_import_service.resolve_plan_image(
        "missing.jpg", exact, by_stem, "/default.png"
    ) == ("/default.png", True)


@pytest.mark.asyncio
async def test_import_products_handles_match_default_skip_and_errors():
    data = _xlsx(
        [
            ["商品名称", "商品描述", "图片文件名", "排序", "状态"],
            ["商品A", "描述A", "a.jpg,b.png,missing.jpg", 1, "启用"],
            ["商品B", "描述B", "x.jpg", 0, "1"],
            ["商品A", "重复", "", 0, "1"],
            ["", "无名称", "", 0, "1"],
            ["商品C", "描述C", "", 0, "1"],
        ]
    )
    db = _db()
    db.execute = AsyncMock(
        side_effect=[
            _rows_result([("a.jpg", "https://x/a.jpg"), ("b.png", "https://x/b.png")]),
            _scalar_result(["商品B"]),
        ]
    )
    out = await product_import_service.import_products(db, data)
    assert out["imported"] == 2
    assert out["skipped"] == 2
    assert out["failed"] == 1

    rows = {r["row"]: r for r in out["rows"]}
    assert rows[2]["status"] == "imported"
    assert rows[2]["matched_images"] == ["a.jpg", "b.png"]
    assert rows[2]["unmatched_images"] == ["missing.jpg"]
    assert rows[2]["used_default_image"] is False
    assert rows[3]["status"] == "skipped"
    assert rows[3]["message"] == "product.import_exists"
    assert rows[4]["status"] == "skipped"
    assert rows[4]["message"] == "product.import_duplicate_in_file"
    assert rows[5]["status"] == "failed"
    assert rows[5]["message"] == "product.import_name_required"
    assert rows[6]["status"] == "imported"
    assert rows[6]["used_default_image"] is True

    products = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAProduct)]
    assert [p.product_name for p in products] == ["商品A", "商品C"]
    images = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAProductImage)]
    assert [i.image_url for i in images] == [
        "https://x/a.jpg",
        "https://x/b.png",
        settings.DEFAULT_IMAGE_URL,
    ]


@pytest.mark.asyncio
async def test_import_products_missing_name_column_returns_error():
    data = _xlsx([["商品描述"], ["只有描述"]])
    db = _db()
    with pytest.raises(ValueError, match="product.import_missing_name_column"):
        await product_import_service.import_products(db, data)


@pytest.mark.asyncio
async def test_import_plans_resolves_associations_and_warnings():
    data = _xlsx(
        [
            [
                "方案名称",
                "方案图片文件名",
                "触发分数",
                "营养保健产品",
                "中医调理产品",
                "关联指标",
                "排序",
                "状态",
            ],
            ["方案A", "plan.jpg", 70, "商品A,999", "商品B", "ht001,999", 2, "启用"],
            ["方案B", "nope.jpg", 150, "", "", "", 0, "1"],
            ["方案B", "missing.jpg", "", "", "", "", 0, "1"],
        ]
    )
    db = _db()
    db.execute = AsyncMock(
        side_effect=[
            _rows_result([("plan.jpg", "https://x/plan.jpg")]),
            _scalar_result([]),
            _rows_result([(10, "商品A"), (11, "商品B")]),
            _rows_result([(20, "HT001", "体重管理"), (21, "HT002", "体脂率")]),
        ]
    )
    out = await plan_import_service.import_plans(db, data)
    assert out["imported"] == 2
    assert out["failed"] == 1
    rows = {r["row"]: r for r in out["rows"]}
    assert rows[2]["status"] == "imported"
    assert rows[2]["unmatched_products"] == ["999"]
    assert rows[2]["unmatched_tcm_products"] == []
    assert rows[2]["unmatched_indicators"] == ["999"]
    assert rows[3]["status"] == "failed"
    assert rows[3]["message"] == "plan.import_invalid_trigger_score"
    assert rows[4]["status"] == "imported"
    assert rows[4]["used_default_image"] is True

    plans = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAPlan)]
    assert plans[0].plan_name == "方案A"
    assert plans[0].image_url == "https://x/plan.jpg"
    assert plans[0].trigger_score_below == 70
    assert plans[1].plan_name == "方案B"
    assert plans[1].image_url == settings.DEFAULT_IMAGE_URL
    assert plans[1].trigger_score_below == 80
    products = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAPlanProduct)]
    assert [(p.plan_id, p.product_id) for p in products] == [(None, 10)]
    tcm = [c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAPlanTcmProduct)]
    assert [(t.plan_id, t.product_id) for t in tcm] == [(None, 11)]
    indicators = [
        c.args[0] for c in db.add.call_args_list if isinstance(c.args[0], SAPlanIndicator)
    ]
    assert [(i.plan_id, i.indicator_id) for i in indicators] == [(None, 20)]


def test_template_headers_include_expected_columns():
    product_headers, _ = product_import_service.template_headers()
    assert product_headers[:3] == ["商品名称", "商品描述", "图片文件名"]
    plan_headers, _ = plan_import_service.template_headers()
    assert "方案名称" in plan_headers
    assert "关联指标" in plan_headers
