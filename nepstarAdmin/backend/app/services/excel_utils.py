"""Excel 导入公共解析工具（.xlsx，无业务副作用）。"""

import io
import re

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from ..config import settings

_SEPARATORS = re.compile(r"[,，、;；\r\n]+")


def cell_text(value) -> str:
    """Normalize an openpyxl cell value into stripped text."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def load_rows(data: bytes) -> list[list[str]]:
    """Read the first worksheet of an .xlsx byte payload as text rows."""
    if not data:
        raise ValueError("import.empty_file")
    if len(data) > settings.EXCEL_IMPORT_MAX_BYTES:
        raise ValueError("import.file_too_large")
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - surface as business error
        raise ValueError("import.invalid_file") from exc
    try:
        sheet = workbook.worksheets[0]
        return [[cell_text(c) for c in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _normalize_header(value: str) -> str:
    return re.sub(r"\s+", "", (value or "").strip().lower())


def header_map(
    rows: list[list[str]],
    aliases: dict[str, list[str]],
    required: tuple[str, ...],
) -> tuple[dict[str, int], list[tuple[int, list[str]]]]:
    """Resolve field -> column index from the first row; return non-empty data rows."""
    if not rows:
        raise ValueError("import.invalid_file")
    normalized = [_normalize_header(h) for h in rows[0]]
    mapping: dict[str, int] = {}
    for field, names in aliases.items():
        for name in names:
            key = _normalize_header(name)
            if key in normalized:
                mapping[field] = normalized.index(key)
                break
    if any(field not in mapping for field in required):
        raise ValueError("import.missing_columns")
    data_rows: list[tuple[int, list[str]]] = []
    for row_number, row in enumerate(rows[1:], start=2):
        if any(cell.strip() for cell in row):
            data_rows.append((row_number, row))
    return mapping, data_rows


def cell(row: list[str], mapping: dict[str, int], field: str) -> str:
    index = mapping.get(field)
    if index is None or index >= len(row):
        return ""
    return row[index].strip()


def split_tokens(value: str) -> list[str]:
    """Split multi-value cells separated by comma/顿号/semicolon/newline."""
    return [token.strip() for token in _SEPARATORS.split(value or "") if token.strip()]


def parse_int(value: str, default: int) -> int:
    text = (value or "").strip()
    if not text:
        return default
    return int(float(text))


_TRUE_VALUES = {"1", "true", "yes", "enabled", "on", "启用", "正常", "是"}
_FALSE_VALUES = {"0", "false", "no", "disabled", "off", "禁用", "否"}


def parse_status(value: str, default: int = 1) -> int:
    text = (value or "").strip().lower()
    if not text:
        return default
    if text in _TRUE_VALUES:
        return 1
    if text in _FALSE_VALUES:
        return 0
    raise ValueError("import.invalid_status")


def build_template_xlsx(headers: list[str], example: list[str]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "导入模板"
    sheet.append(headers)
    sheet.append(example)
    for row_cell in sheet[1]:
        row_cell.font = Font(bold=True)
    for idx, header in enumerate(headers, start=1):
        sheet.column_dimensions[sheet.cell(row=1, column=idx).column_letter].width = max(
            14, len(header) * 2 + 4
        )
    buffer = io.BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()
