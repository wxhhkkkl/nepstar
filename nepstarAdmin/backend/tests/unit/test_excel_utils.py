"""Unit tests for Excel import helpers (openpyxl roundtrip, no DB)."""

from io import BytesIO

import pytest
from openpyxl import Workbook, load_workbook

from app.services import excel_utils


def _xlsx(rows):
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_load_rows_returns_text_rows():
    data = _xlsx([["商品名称", "排序"], ["商品A", 1], ["商品B", 2.0]])
    rows = excel_utils.load_rows(data)
    assert rows == [["商品名称", "排序"], ["商品A", "1"], ["商品B", "2"]]


def test_load_rows_rejects_empty_or_invalid():
    with pytest.raises(ValueError, match="import.empty_file"):
        excel_utils.load_rows(b"")
    with pytest.raises(ValueError, match="import.invalid_file"):
        excel_utils.load_rows(b"not-an-xlsx")


def test_header_map_matches_aliases_and_skips_blank_rows():
    rows = [[" 商品名称 ", "描述"], ["商品A", "x"], ["", ""], ["商品B"], []]
    mapping, data = excel_utils.header_map(
        rows,
        {"name": ["商品名称"], "description": ["描述"]},
        ("name",),
    )
    assert mapping == {"name": 0, "description": 1}
    assert data == [(2, ["商品A", "x"]), (4, ["商品B"])]


def test_header_map_missing_required_column():
    with pytest.raises(ValueError, match="import.missing_columns"):
        excel_utils.header_map([["描述"], ["x"]], {"name": ["商品名称"]}, ("name",))


def test_split_tokens_supports_cn_and_en_separators():
    assert excel_utils.split_tokens("a.jpg, b.png，c.gif、d.webp;e.JPG\nf") == [
        "a.jpg",
        "b.png",
        "c.gif",
        "d.webp",
        "e.JPG",
        "f",
    ]
    assert excel_utils.split_tokens("  ,  ") == []


def test_parse_int_and_status():
    assert excel_utils.parse_int("", 5) == 5
    assert excel_utils.parse_int("12", 0) == 12
    assert excel_utils.parse_int("12.0", 0) == 12
    with pytest.raises(ValueError):
        excel_utils.parse_int("abc", 0)

    assert excel_utils.parse_status("") == 1
    assert excel_utils.parse_status("启用") == 1
    assert excel_utils.parse_status("1") == 1
    assert excel_utils.parse_status("禁用") == 0
    assert excel_utils.parse_status("0") == 0
    assert excel_utils.parse_status("", 0) == 0
    with pytest.raises(ValueError, match="import.invalid_status"):
        excel_utils.parse_status("maybe")


def test_build_template_xlsx_contains_headers_and_example():
    data = excel_utils.build_template_xlsx(["商品名称", "图片文件名"], ["示例", "a.jpg"])
    wb = load_workbook(BytesIO(data), read_only=True)
    rows = [[c for c in row] for row in wb.active.iter_rows(values_only=True)]
    assert rows[0] == ["商品名称", "图片文件名"]
    assert rows[1] == ["示例", "a.jpg"]
