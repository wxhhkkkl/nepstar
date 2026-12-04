"""Read structured advice from the existing report provider."""

import asyncio
from html.parser import HTMLParser

import httpx

from ..config import settings

_URL = "https://wx.jiankangzhan.com/api/v1/reportIndex/targetProposal"
_TIMEOUT_SECONDS = 1.5
_GROUP_FIELDS = (
    ("diet", "dietList", ("personality", "proposal")),
    ("exercise", "motionList", ("personality",)),
    ("nutrition", "nutritionList", ("personality", "simpleDescription")),
)


class _AdviceText(HTMLParser):
    """Keep paragraph breaks from the legacy HTML and discard its markup."""

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.ignored_tag: str | None = None

    def handle_starttag(self, tag, attrs):
        if self.ignored_tag:
            return
        if tag in {"script", "style"}:
            self.ignored_tag = tag
        elif tag in {"br", "div", "p", "li"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.ignored_tag:
            if tag == self.ignored_tag:
                self.ignored_tag = None
        elif tag in {"div", "p", "li"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.ignored_tag:
            self.parts.append(data)


def _paragraphs(value: object) -> list[str]:
    if not isinstance(value, str):
        return []
    parser = _AdviceText()
    try:
        parser.feed(value)
        parser.close()
    except AssertionError:
        # HTMLParser rejects some malformed declarations in legacy rich text.
        return []
    return [line.strip() for line in "".join(parser.parts).splitlines() if line.strip()]


def _normalize(payload: object) -> dict | None:
    if not isinstance(payload, dict) or payload.get("code") not in (200, "200"):
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None

    groups = []
    for key, legacy_field, detail_fields in _GROUP_FIELDS:
        rows = data.get(legacy_field)
        if not isinstance(rows, list):
            continue
        items = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            title = " ".join(_paragraphs(row.get("indexName")))
            details = [
                line
                for field in detail_fields
                for line in _paragraphs(row.get(field))
                if line != title
            ]
            if title or details:
                items.append({"title": title, "details": details})
        if items:
            groups.append({"key": key, "items": items})

    if not groups:
        return None
    provider = " ".join(_paragraphs(data.get("resTemplateDescribe")))
    return {"groups": groups, "provider": provider if provider != "0" else ""}


async def fetch(report_code: str, target_id: int) -> dict | None:
    if not settings.REPORT_LEGACY_HEALTH_ADVICE_ENABLED:
        return None

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS, follow_redirects=False) as client:
            response = await asyncio.wait_for(
                client.post(_URL, data={"reportId": report_code, "targetId": str(target_id)}),
                timeout=_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return _normalize(response.json())
    except (TimeoutError, httpx.HTTPError, ValueError):
        return None
