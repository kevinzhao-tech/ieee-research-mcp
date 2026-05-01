from __future__ import annotations

import httpx
import pytest
import respx

from ieee_research_mcp.sources.arxiv import API_URL as ARXIV_URL
from ieee_research_mcp.sources.arxiv import parse_arxiv_atom, search_arxiv
from ieee_research_mcp.sources.crossref import (
    API_URL as CR_URL,
)
from ieee_research_mcp.sources.crossref import (
    get_doi_metadata,
    search_acm,
    search_crossref,
)
from ieee_research_mcp.sources.ieee import (
    API_URL as IEEE_URL,
)
from ieee_research_mcp.sources.ieee import (
    IEEEKeyMissingError,
    parse_ieee_response,
    search_ieee,
)

ARXIV_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2401.00001v1</id>
    <title>Attention Is All You Really Need</title>
    <summary>An abstract about transformers and attention.</summary>
    <published>2024-01-02T00:00:00Z</published>
    <author><name>Ada Lovelace</name></author>
    <author><name>Alan Turing</name></author>
    <link rel="alternate" href="http://arxiv.org/abs/2401.00001v1"/>
    <link title="pdf" href="http://arxiv.org/pdf/2401.00001v1"/>
    <arxiv:doi>10.1234/example.2024.1</arxiv:doi>
    <arxiv:journal_ref>NeurIPS 2024</arxiv:journal_ref>
  </entry>
</feed>
"""

CROSSREF_FIXTURE = {
    "message": {
        "items": [
            {
                "DOI": "10.1145/3650200",
                "title": ["A Study of Distributed Systems"],
                "author": [
                    {"given": "Grace", "family": "Hopper"},
                    {"name": "Karen Spärck Jones"},
                ],
                "container-title": ["Proceedings of SOSP"],
                "issued": {"date-parts": [[2024, 6, 1]]},
                "abstract": "<jats:p>An <i>abstract</i> with tags.</jats:p>",
                "URL": "https://doi.org/10.1145/3650200",
                "ISSN": ["1234-5678"],
                "type": "proceedings-article",
            }
        ]
    }
}

IEEE_FIXTURE = {
    "articles": [
        {
            "article_number": "9999999",
            "title": "Some IEEE Paper",
            "publication_year": "2023",
            "publication_title": "IEEE Transactions on Examples",
            "doi": "10.1109/EXAMPLE.2023.9999999",
            "html_url": "https://ieeexplore.ieee.org/document/9999999",
            "pdf_url": "https://ieeexplore.ieee.org/stamp/stamp.jsp?arnumber=9999999",
            "abstract": "An IEEE abstract.",
            "publisher": "IEEE",
            "content_type": "Conferences",
            "authors": {
                "authors": [
                    {"full_name": "Linus Torvalds"},
                    {"full_name": "Ken Thompson"},
                ]
            },
        }
    ]
}


def test_parse_arxiv_atom():
    papers = parse_arxiv_atom(ARXIV_FIXTURE)
    assert len(papers) == 1
    p = papers[0]
    assert p.source == "arxiv"
    assert p.title.startswith("Attention")
    assert p.year == 2024
    assert p.authors == ["Ada Lovelace", "Alan Turing"]
    assert p.doi == "10.1234/example.2024.1"
    assert p.pdf_url and p.pdf_url.endswith("2401.00001v1")
    assert p.identifiers.get("arxiv") == "2401.00001v1"
    assert p.venue == "NeurIPS 2024"


def test_parse_ieee_response():
    papers = parse_ieee_response(IEEE_FIXTURE)
    assert len(papers) == 1
    p = papers[0]
    assert p.source == "ieee"
    assert p.year == 2023
    assert "Linus Torvalds" in p.authors
    assert p.identifiers.get("article_number") == "9999999"


@pytest.mark.asyncio
@respx.mock
async def test_search_arxiv():
    respx.get(ARXIV_URL).mock(
        return_value=httpx.Response(200, text=ARXIV_FIXTURE)
    )
    papers = await search_arxiv("transformers", max_results=5)
    assert len(papers) == 1
    assert papers[0].source == "arxiv"


@pytest.mark.asyncio
@respx.mock
async def test_search_crossref_and_acm():
    from urllib.parse import unquote

    route = respx.get(CR_URL).mock(
        return_value=httpx.Response(200, json=CROSSREF_FIXTURE)
    )
    papers = await search_crossref("distributed systems", max_results=5)
    assert len(papers) == 1
    assert papers[0].source == "crossref"
    assert papers[0].abstract and "<" not in papers[0].abstract

    acm = await search_acm("distributed systems", max_results=5)
    assert acm[0].source == "acm"
    assert route.call_count == 2
    last_request = route.calls[-1].request
    assert "member:320" in unquote(str(last_request.url))


@pytest.mark.asyncio
@respx.mock
async def test_get_doi_metadata():
    respx.get(f"{CR_URL}/10.1145/3650200").mock(
        return_value=httpx.Response(
            200, json={"message": CROSSREF_FIXTURE["message"]["items"][0]}
        )
    )
    paper = await get_doi_metadata("https://doi.org/10.1145/3650200")
    assert paper is not None
    assert paper.doi == "10.1145/3650200"


@pytest.mark.asyncio
@respx.mock
async def test_get_doi_metadata_404():
    respx.get(f"{CR_URL}/10.0/missing").mock(
        return_value=httpx.Response(404, json={"message": "not found"})
    )
    paper = await get_doi_metadata("10.0/missing")
    assert paper is None


@pytest.mark.asyncio
async def test_search_ieee_missing_key(monkeypatch):
    from dataclasses import replace

    from ieee_research_mcp.sources import ieee as ieee_mod

    monkeypatch.setattr(
        ieee_mod, "CONFIG", replace(ieee_mod.CONFIG, ieee_api_key=None)
    )
    with pytest.raises(IEEEKeyMissingError):
        await search_ieee("anything")


@pytest.mark.asyncio
@respx.mock
async def test_search_ieee_with_key(monkeypatch):
    from dataclasses import replace

    from ieee_research_mcp.sources import ieee as ieee_mod

    monkeypatch.setattr(
        ieee_mod, "CONFIG", replace(ieee_mod.CONFIG, ieee_api_key="fake-key")
    )
    respx.get(IEEE_URL).mock(return_value=httpx.Response(200, json=IEEE_FIXTURE))
    papers = await search_ieee("anything", max_results=3)
    assert len(papers) == 1
    assert papers[0].source == "ieee"
