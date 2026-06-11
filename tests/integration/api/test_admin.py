from __future__ import annotations

from httpx import AsyncClient

from tests.integration.api.conftest import ADMIN_KEY


class TestAdminSync:
    async def test_valid_key_returns_200(self, client: AsyncClient) -> None:
        resp = await client.post("/api/v1/admin/sync", headers={"X-Admin-Key": ADMIN_KEY})
        assert resp.status_code == 200

    async def test_response_shape(self, client: AsyncClient) -> None:
        resp = await client.post("/api/v1/admin/sync", headers={"X-Admin-Key": ADMIN_KEY})
        body = resp.json()
        for field in ("synced_subsidies", "synced_categories", "total_api_pages", "elapsed_seconds"):
            assert field in body

    async def test_response_values_match_mock(self, client: AsyncClient) -> None:
        body = (
            await client.post("/api/v1/admin/sync", headers={"X-Admin-Key": ADMIN_KEY})
        ).json()
        assert body["synced_subsidies"] == 50
        assert body["synced_categories"] == 10
        assert body["elapsed_seconds"] == 1.5

    async def test_invalid_key_returns_403(self, client: AsyncClient) -> None:
        resp = await client.post("/api/v1/admin/sync", headers={"X-Admin-Key": "wrong-key"})
        assert resp.status_code == 403

    async def test_missing_key_returns_422(self, client: AsyncClient) -> None:
        resp = await client.post("/api/v1/admin/sync")
        assert resp.status_code == 422
