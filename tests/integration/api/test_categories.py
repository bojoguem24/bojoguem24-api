from __future__ import annotations

from httpx import AsyncClient


class TestGetCategories:
    async def test_returns_200(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/categories")
        assert resp.status_code == 200

    async def test_response_shape(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/categories")).json()
        assert "items" in body
        assert "total" in body
        assert isinstance(body["items"], list)

    async def test_category_fields(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/categories")).json()
        item = body["items"][0]
        assert item["id"] == "cat-1"
        assert item["slug"] == "welfare"
        assert isinstance(item["children"], list)

    async def test_total_matches_flat_count(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/categories")).json()
        assert body["total"] == 1
