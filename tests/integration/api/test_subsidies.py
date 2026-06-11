from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from src.domain.exceptions import SubsidyNotFoundError


class TestSearchSubsidies:
    async def test_returns_200_with_paginated_response(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/subsidies")
        assert resp.status_code == 200
        body = resp.json()
        assert "items" in body
        assert body["total"] == 1
        assert body["page"] == 1
        assert body["has_next"] is False
        assert body["has_prev"] is False

    async def test_item_fields_present(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/subsidies")
        item = resp.json()["items"][0]
        for field in ("id", "name", "ministry", "category", "benefit_amount", "status", "is_active"):
            assert field in item

    async def test_accepts_keyword_param(self, client: AsyncClient, mock_search_uc: AsyncMock) -> None:
        await client.get("/api/v1/subsidies", params={"keyword": "청년"})
        mock_search_uc.execute.assert_called_once()

    async def test_accepts_profile_params(self, client: AsyncClient) -> None:
        resp = await client.get(
            "/api/v1/subsidies",
            params={"age": 30, "region": "서울", "income_level": "low", "page": 1, "page_size": 10},
        )
        assert resp.status_code == 200

    async def test_invalid_page_returns_422(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/subsidies", params={"page": 0})
        assert resp.status_code == 422

    async def test_invalid_page_size_returns_422(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/subsidies", params={"page_size": 0})
        assert resp.status_code == 422


class TestGetSubsidyDetail:
    async def test_returns_200_with_detail(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/subsidies/sub-1")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == "sub-1"
        assert "eligibility_criteria" in body
        assert "application_method" in body
        assert "source_url" in body

    async def test_not_found_returns_404(self, client: AsyncClient, mock_detail_uc: AsyncMock) -> None:
        mock_detail_uc.execute.side_effect = SubsidyNotFoundError("sub-999")
        resp = await client.get("/api/v1/subsidies/sub-999")
        assert resp.status_code == 404
        assert "detail" in resp.json()
