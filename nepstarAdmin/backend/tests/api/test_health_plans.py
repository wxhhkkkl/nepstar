"""API contract tests for /api/v1/plans — end-to-end with real products/indicators.

Proves strict-precise indicator association: ticking a level-1 node does NOT pull
in its level-2 children.
"""

import uuid

import pytest

from tests.api.health_helpers import make_client

PLANS = "/api/v1/plans"
PRODUCTS = "/api/v1/products"
INDICATORS = "/api/v1/indicators"


@pytest.fixture
async def client():
    async with make_client() as ac:
        yield ac


def _code() -> str:
    return "HP" + uuid.uuid4().hex[:8].upper()


async def _make_product(client, headers, name):
    r = await client.post(
        PRODUCTS,
        json={"name": name, "images": [{"url": "https://x/p.jpg", "sort_order": 0}]},
        headers=headers,
    )
    return r.json()["data"]["id"]


async def _make_indicator(client, headers, name, parent_id=None):
    r = await client.post(
        INDICATORS, json={"code": _code(), "name": name, "parent_id": parent_id}, headers=headers
    )
    return r.json()["data"]["id"]


@pytest.mark.asyncio
async def test_plan_strict_indicator_association_and_counts(client, admin_headers):
    prod_id = await _make_product(client, admin_headers, "方案用商品")
    l1 = await _make_indicator(client, admin_headers, "父指标")
    c1 = await _make_indicator(client, admin_headers, "子指标一", parent_id=l1)
    c2 = await _make_indicator(client, admin_headers, "子指标二", parent_id=l1)

    # tick the L1 node and only ONE of its children
    create = await client.post(
        PLANS,
        json={"name": "严格关联方案", "product_ids": [prod_id], "indicator_ids": [l1, c1]},
        headers=admin_headers,
    )
    body = create.json()
    assert body["code"] == 200, body
    plan_id = body["data"]["id"]

    detail = (await client.get(f"{PLANS}/{plan_id}", headers=admin_headers)).json()["data"]
    assert [p["product_id"] for p in detail["products"]] == [prod_id]
    got = {(i["indicator_id"], i["level"]) for i in detail["indicators"]}
    assert got == {(l1, 1), (c1, 2)}, "level-1 tick must NOT auto-include its other children"
    assert c2 not in {i["indicator_id"] for i in detail["indicators"]}

    # list shows the association counts
    listing = (
        await client.get(PLANS, params={"keyword": "严格关联方案"}, headers=admin_headers)
    ).json()["data"]
    row = next(r for r in listing["records"] if r["id"] == plan_id)
    assert row["product_count"] == 1
    assert row["indicator_count"] == 2

    # replacement on update: swap association to the other child only
    upd = await client.put(
        f"{PLANS}/{plan_id}", json={"indicator_ids": [c2]}, headers=admin_headers
    )
    assert upd.json()["code"] == 200
    detail2 = (await client.get(f"{PLANS}/{plan_id}", headers=admin_headers)).json()["data"]
    assert [i["indicator_id"] for i in detail2["indicators"]] == [c2]

    # delete plan (cascades its own junctions), then clean up catalog rows
    assert (await client.delete(f"{PLANS}/{plan_id}", headers=admin_headers)).json()["code"] == 200
    assert (await client.delete(f"{PRODUCTS}/{prod_id}", headers=admin_headers)).json()[
        "code"
    ] == 200
    for iid in (c1, c2):
        await client.delete(f"{INDICATORS}/{iid}", headers=admin_headers)
    await client.delete(f"{INDICATORS}/{l1}", headers=admin_headers)


@pytest.mark.asyncio
async def test_plan_allows_empty_associations(client, admin_headers):
    r = await client.post(PLANS, json={"name": "空方案"}, headers=admin_headers)
    body = r.json()
    assert body["code"] == 200, body
    pid = body["data"]["id"]
    detail = (await client.get(f"{PLANS}/{pid}", headers=admin_headers)).json()["data"]
    assert detail["products"] == []
    assert detail["indicators"] == []
    await client.delete(f"{PLANS}/{pid}", headers=admin_headers)


@pytest.mark.asyncio
async def test_plan_tcm_description_and_product_association(client, admin_headers):
    prod_id = await _make_product(client, admin_headers, "中医调理商品")
    create = await client.post(
        PLANS,
        json={
            "name": "中医调理方案",
            "tcm_description": "中医调理说明",
            "tcm_product_ids": [prod_id],
        },
        headers=admin_headers,
    )
    body = create.json()
    assert body["code"] == 200, body
    plan_id = body["data"]["id"]

    detail = (await client.get(f"{PLANS}/{plan_id}", headers=admin_headers)).json()["data"]
    assert detail["tcm_description"] == "中医调理说明"
    assert [p["product_id"] for p in detail["tcm_products"]] == [prod_id]
    # 中医调理关联独立于营养保健产品关联
    assert detail["products"] == []

    upd = await client.put(
        f"{PLANS}/{plan_id}", json={"tcm_product_ids": []}, headers=admin_headers
    )
    assert upd.json()["code"] == 200
    detail2 = (await client.get(f"{PLANS}/{plan_id}", headers=admin_headers)).json()["data"]
    assert detail2["tcm_products"] == []

    await client.delete(f"{PLANS}/{plan_id}", headers=admin_headers)
    await client.delete(f"{PRODUCTS}/{prod_id}", headers=admin_headers)


@pytest.mark.asyncio
async def test_plan_unknown_product_rejected(client, admin_headers):
    r = await client.post(
        PLANS, json={"name": "坏方案", "product_ids": [999999]}, headers=admin_headers
    )
    assert r.json()["code"] == 400
    assert r.json()["message"] == "plan.product_not_found"


@pytest.mark.asyncio
async def test_plan_indicator_detail_grouped_and_ordered(client, admin_headers):
    """FR-305: indicators come back grouped by category, ordered by sort_order."""
    cat1 = await _make_indicator(client, admin_headers, "甲类指标")
    kid1 = await _make_indicator(client, admin_headers, "甲类子项", parent_id=cat1)
    cat2 = await _make_indicator(client, admin_headers, "乙类指标")
    kid2 = await _make_indicator(client, admin_headers, "乙类子项", parent_id=cat2)
    # give 乙类 a smaller sort_order so it must come first
    await client.put(f"{INDICATORS}/{cat1}", json={"sort_order": 2}, headers=admin_headers)
    await client.put(f"{INDICATORS}/{cat2}", json={"sort_order": 1}, headers=admin_headers)

    plan = (
        await client.post(
            PLANS,
            json={"name": "排序方案", "indicator_ids": [kid2, cat1, cat2, kid1]},
            headers=admin_headers,
        )
    ).json()["data"]
    detail = (await client.get(f"{PLANS}/{plan['id']}", headers=admin_headers)).json()["data"]
    assert [i["indicator_id"] for i in detail["indicators"]] == [cat2, kid2, cat1, kid1]
    assert [i["level"] for i in detail["indicators"]] == [1, 2, 1, 2]

    await client.delete(f"{PLANS}/{plan['id']}", headers=admin_headers)
    for iid in (kid1, kid2, cat1, cat2):
        await client.delete(f"{INDICATORS}/{iid}", headers=admin_headers)
