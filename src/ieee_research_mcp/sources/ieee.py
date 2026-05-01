"""IEEE Xplore Metadata API adapter.

Docs: https://developer.ieee.org/docs/read/Metadata_API_details

Requires a free API key from https://developer.ieee.org/ (set IEEE_XPLORE_API_KEY).
The key only returns metadata + abstracts; full text still requires an
institutional or personal subscription.
"""
from __future__ import annotations

from typing import Any

import httpx

from ..config import CONFIG
from ..models import Paper

API_URL = "https://ieeexploreapi.ieee.org/api/v1/search/articles"


class IEEEKeyMissingError(RuntimeError):
    """Raised when the IEEE Xplore API key is not configured."""

    def __init__(self) -> None:
        super().__init__(
            "IEEE_XPLORE_API_KEY is not set. Register for a free key at "
            "https://developer.ieee.org/ and add it to your .env or shell "
            "environment to enable IEEE Xplore search."
        )


def _to_paper(item: dict[str, Any]) -> Paper:
    authors_block = (item.get("authors") or {}).get("authors") or []
    authors = [a.get("full_name", "") for a in authors_block if a.get("full_name")]

    year_raw = item.get("publication_year")
    try:
        year = int(year_raw) if year_raw is not None else None
    except (TypeError, ValueError):
        year = None

    article_number = item.get("article_number")
    return Paper(
        source="ieee",
        title=(item.get("title") or "").strip(),
        authors=authors,
        year=year,
        venue=item.get("publication_title"),
        doi=item.get("doi"),
        url=item.get("html_url") or item.get("abstract_url"),
        pdf_url=item.get("pdf_url"),
        abstract=item.get("abstract"),
        identifiers={
            k: str(v)
            for k, v in {
                "article_number": article_number,
                "isbn": item.get("isbn"),
                "issn": item.get("issn"),
                "publisher": item.get("publisher"),
                "content_type": item.get("content_type"),
            }.items()
            if v
        },
    )


def parse_ieee_response(payload: dict[str, Any]) -> list[Paper]:
    return [_to_paper(item) for item in (payload.get("articles") or [])]


async def search_ieee(query: str, max_results: int = 10) -> list[Paper]:
    if not CONFIG.ieee_api_key:
        raise IEEEKeyMissingError()
    params = {
        "apikey": CONFIG.ieee_api_key,
        "querytext": query,
        "max_records": max(1, min(max_results, 200)),
        "format": "json",
    }
    async with httpx.AsyncClient(
        timeout=30.0, headers={"User-Agent": CONFIG.user_agent}
    ) as client:
        resp = await client.get(API_URL, params=params)
        resp.raise_for_status()
        return parse_ieee_response(resp.json())
