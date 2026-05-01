from __future__ import annotations

import pytest

from ieee_research_mcp.server import mcp


@pytest.mark.asyncio
async def test_tools_registered():
    tools = await mcp.list_tools()
    names = {t.name for t in tools}
    expected = {
        "search_ieee",
        "search_arxiv",
        "search_acm",
        "search_crossref",
        "search_all",
        "get_doi_metadata",
        "index_pdf_library",
        "search_pdf_library",
        "read_pdf_text",
    }
    missing = expected - names
    assert not missing, f"Missing tools: {missing}"
