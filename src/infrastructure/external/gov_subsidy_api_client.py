"""Async HTTP client for the 보조금24 Open API."""
from __future__ import annotations

import asyncio
import hashlib
import re
import uuid
from datetime import date
from typing import Any

import httpx
import structlog

from src.application.interfaces.subsidy_api_client import SubsidyApiClient
from src.domain.entities.category import Category
from src.domain.entities.subsidy import Subsidy, SubsidyStatus
from src.domain.exceptions import ExternalApiError
from src.infrastructure.config import get_settings

logger = structlog.get_logger()

# HTTP status codes that warrant a retry with back-off
_RETRY_STATUSES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

# Number of service-list pages to scan when deriving categories
_MAX_CATEGORY_SCAN_PAGES: int = 10


class GovSubsidyApiClient(SubsidyApiClient):
    """Async client for the 보조금24 Open API (https://api.odcloud.kr/api/gov24/v3).

    Retry strategy:
    - Network / timeout errors  → exponential back-off, up to MAX_RETRIES attempts
    - HTTP 429 / 5xx            → same back-off schedule
    - HTTP 4xx (except 429)     → raise immediately, no retry
    """

    def __init__(self) -> None:
        """Initialise from application settings."""
        cfg = get_settings()
        self._api_key = cfg.GOV_API_KEY
        self._base_url = cfg.GOV_API_BASE_URL.rstrip("/")
        self._max_retries = cfg.GOV_API_MAX_RETRIES
        self._page_size = cfg.GOV_API_PAGE_SIZE
        transport = httpx.AsyncHTTPTransport(retries=1)
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(cfg.GOV_API_TIMEOUT),
            transport=transport,
        )

    # ── SubsidyApiClient interface ─────────────────────────────────────────────

    async def fetch_total_count(self) -> int:
        """Return the total number of subsidy records available in the API.

        Returns:
            Integer total count from the API response.
        """
        data = await self._get("serviceList", page=1, perPage=1)
        return int(data.get("totalCount", 0))

    async def fetch_subsidies(self, page: int = 1, page_size: int = 100) -> list[Subsidy]:
        """Fetch one page of subsidy records from the API.

        Args:
            page: 1-based page number.
            page_size: Records per page (1–100).

        Returns:
            List of Subsidy domain objects parsed from the API response.
        """
        data = await self._get("serviceList", page=page, perPage=page_size)
        return [self._parse_subsidy(item) for item in data.get("data", [])]

    async def fetch_categories(self) -> list[Category]:
        """Derive categories by scanning the first N pages of the service list.

        Scans up to _MAX_CATEGORY_SCAN_PAGES pages, collecting unique 서비스분야
        values.  Stops early when a page returns no items.

        Returns:
            List of Category domain objects with id, name, and slug.
        """
        seen: dict[str, str] = {}
        for page in range(1, _MAX_CATEGORY_SCAN_PAGES + 1):
            data = await self._get("serviceList", page=page, perPage=self._page_size)
            items = data.get("data", [])
            if not items:
                break
            for item in items:
                name = item.get("서비스분야", "기타").strip() or "기타"
                seen[name] = name

        return [
            Category(
                id=hashlib.md5(name.encode()).hexdigest()[:16],
                name=name,
                slug=_to_slug(name),
            )
            for name in seen
        ]

    # ── HTTP with retry ────────────────────────────────────────────────────────

    async def _get(self, path: str, **params: Any) -> dict[str, Any]:
        """Execute a GET request with exponential back-off retry.

        Args:
            path: API path segment (e.g. 'serviceList').
            **params: Query parameters appended alongside serviceKey.

        Returns:
            Parsed JSON response body as a dict.

        Raises:
            ExternalApiError: On non-retryable HTTP errors or exhausted retries.
        """
        url = f"{self._base_url}/{path}"
        return await self._execute_with_retry(url, params)

    async def _execute_with_retry(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        """Perform a GET with exponential back-off; raise ExternalApiError on failure.

        Args:
            url: Full request URL.
            params: Query parameters dict (without serviceKey).

        Returns:
            Parsed JSON response body.

        Raises:
            ExternalApiError: On non-retryable HTTP errors or exhausted retries.
        """
        last_exc: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                resp = await self._client.get(
                    url, params={"serviceKey": self._api_key, **params}
                )
                if resp.status_code in _RETRY_STATUSES:
                    wait = 2.0 ** (attempt - 1)
                    logger.warning(
                        "gov_api.retryable_status",
                        url=url,
                        status=resp.status_code,
                        attempt=attempt,
                        wait_s=wait,
                    )
                    if attempt < self._max_retries:
                        await asyncio.sleep(wait)
                        continue
                    resp.raise_for_status()
                resp.raise_for_status()
                return resp.json()  # type: ignore[no-any-return]

            except httpx.HTTPStatusError as exc:
                logger.error("gov_api.http_error", url=url, status=exc.response.status_code)
                raise ExternalApiError(f"HTTP {exc.response.status_code} from {url}") from exc

            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = exc
                logger.warning("gov_api.transient_error", url=url, attempt=attempt, error=str(exc))
                if attempt < self._max_retries:
                    await asyncio.sleep(2.0 ** (attempt - 1))

        raise ExternalApiError(
            f"All {self._max_retries} attempts failed for {url}: {last_exc}"
        ) from last_exc

    # ── parsing ────────────────────────────────────────────────────────────────

    def _parse_subsidy(self, item: dict[str, Any]) -> Subsidy:
        """Map a single 보조금24 API response item to a Subsidy domain entity.

        Args:
            item: Raw dict from the API data array.

        Returns:
            Populated Subsidy domain object with ministry_id=None (resolved
            later by SyncSubsidiesUseCase._resolve_ministry_ids).
        """
        service_id = item.get("서비스ID", "").strip()
        sid = str(uuid.uuid5(uuid.NAMESPACE_URL, service_id)) if service_id else str(uuid.uuid4())
        ministry_name = item.get("소관기관명", "").strip()
        name = item.get("서비스명", "").strip()
        return Subsidy(
            id=sid,
            external_id=service_id or None,
            slug=_to_slug(name) if name else None,
            name=name,
            description=item.get("서비스목적요약", "").strip(),
            ministry_id=None,
            ministry_name=ministry_name,
            category=item.get("서비스분야", "기타").strip() or "기타",
            target_audience=item.get("지원대상", "").strip(),
            eligibility_criteria=item.get("선정기준", "").strip(),
            benefit_amount=item.get("지원내용", "").strip(),
            application_method=item.get("신청방법", "").strip(),
            application_url=item.get("온라인신청URL", "").strip() or None,
            status=SubsidyStatus.ACTIVE,
            source_url=item.get("상세조회URL", "").strip(),
            raw_data=item,
            start_date=_parse_date(item.get("신청기간시작일", "")),
            end_date=_parse_date(item.get("신청기간종료일", "")),
        )

    # ── async context manager ──────────────────────────────────────────────────

    async def __aenter__(self) -> "GovSubsidyApiClient":
        """Support use as an async context manager."""
        return self

    async def __aexit__(self, *_: object) -> None:
        """Close the underlying HTTP client on exit."""
        await self._client.aclose()


# ── module-level helpers ───────────────────────────────────────────────────────

def _parse_date(raw: str) -> date | None:
    """Parse a Korean date string in YYYY-MM-DD or YYYYMMDD format.

    Args:
        raw: Raw date string from the API.

    Returns:
        Parsed date, or None if the string is empty or unparseable.
    """
    s = raw.strip() if raw else ""
    if not s:
        return None
    clean = s.replace("-", "")
    if len(clean) != 8:
        return None
    try:
        return date(int(clean[:4]), int(clean[4:6]), int(clean[6:8]))
    except ValueError:
        return None


def _to_slug(name: str) -> str:
    """Convert a Korean or mixed name to a URL-safe slug.

    Args:
        name: Human-readable name string.

    Returns:
        Slug with runs of separators collapsed to a single hyphen.
    """
    slug = re.sub(r"[\s/\\·,]+", "-", name.strip())
    slug = re.sub(r"-{2,}", "-", slug)
    return slug.strip("-")
