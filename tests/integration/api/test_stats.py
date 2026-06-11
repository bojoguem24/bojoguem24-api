from __future__ import annotations

from httpx import AsyncClient


class TestGetStats:
    async def test_returns_200(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/stats")
        assert resp.status_code == 200

    async def test_response_fields(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/stats")).json()
        expected_fields = {
            "total_subsidies",
            "active_subsidies",
            "inactive_subsidies",
            "draft_subsidies",
            "total_categories",
        }
        assert expected_fields == set(body.keys())

    async def test_values_match_mock(self, client: AsyncClient) -> None:
        body = (await client.get("/api/v1/stats")).json()
        assert body["total_subsidies"] == 100
        assert body["active_subsidies"] == 80
        assert body["inactive_subsidies"] == 15
        assert body["draft_subsidies"] == 5
        assert body["total_categories"] == 10
