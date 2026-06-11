"""Unit tests for the Subsidy domain entity."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from src.domain.entities.subsidy import Subsidy, SubsidyStatus


def _make(
    *,
    status: SubsidyStatus = SubsidyStatus.ACTIVE,
    start_date: date | None = None,
    end_date: date | None = None,
    is_deleted: bool = False,
) -> Subsidy:
    return Subsidy(
        id="test-1",
        name="테스트 지원금",
        description="설명",
        ministry_name="보건복지부",
        category="복지",
        target_audience="저소득층",
        eligibility_criteria="기초생활수급자",
        benefit_amount="월 50만원",
        application_method="온라인 신청",
        status=status,
        source_url="https://example.com",
        raw_data={},
        start_date=start_date,
        end_date=end_date,
        is_deleted=is_deleted,
    )


class TestIsActive:
    def test_active_no_dates(self) -> None:
        assert _make(status=SubsidyStatus.ACTIVE).is_active() is True

    def test_inactive_status(self) -> None:
        assert _make(status=SubsidyStatus.INACTIVE).is_active() is False

    def test_draft_status(self) -> None:
        assert _make(status=SubsidyStatus.DRAFT).is_active() is False

    def test_deleted_returns_false(self) -> None:
        assert _make(is_deleted=True).is_active() is False

    def test_within_date_window(self) -> None:
        today = date.today()
        s = _make(
            status=SubsidyStatus.ACTIVE,
            start_date=today - timedelta(days=10),
            end_date=today + timedelta(days=10),
        )
        assert s.is_active() is True

    def test_not_started_yet(self) -> None:
        s = _make(
            status=SubsidyStatus.ACTIVE,
            start_date=date.today() + timedelta(days=1),
        )
        assert s.is_active() is False

    def test_already_ended(self) -> None:
        s = _make(
            status=SubsidyStatus.ACTIVE,
            end_date=date.today() - timedelta(days=1),
        )
        assert s.is_active() is False


class TestIsOpenAt:
    def test_no_dates_always_open(self) -> None:
        assert _make().is_open_at(date.today()) is True

    def test_before_start_date(self) -> None:
        future = date.today() + timedelta(days=5)
        assert _make(start_date=future).is_open_at(date.today()) is False

    def test_on_start_date(self) -> None:
        today = date.today()
        assert _make(start_date=today).is_open_at(today) is True

    def test_on_end_date(self) -> None:
        today = date.today()
        assert _make(end_date=today).is_open_at(today) is True

    def test_after_end_date(self) -> None:
        yesterday = date.today() - timedelta(days=1)
        assert _make(end_date=yesterday).is_open_at(date.today()) is False


class TestStateTransitions:
    def test_mark_inactive_changes_status(self) -> None:
        s = _make(status=SubsidyStatus.ACTIVE)
        s.mark_inactive()
        assert s.status == SubsidyStatus.INACTIVE

    def test_mark_inactive_updates_timestamp(self) -> None:
        before = datetime.now(timezone.utc)
        s = _make()
        s.mark_inactive()
        assert s.updated_at >= before

    def test_mark_active_changes_status(self) -> None:
        s = _make(status=SubsidyStatus.INACTIVE)
        s.mark_active()
        assert s.status == SubsidyStatus.ACTIVE

    def test_mark_active_updates_timestamp(self) -> None:
        before = datetime.now(timezone.utc)
        s = _make(status=SubsidyStatus.INACTIVE)
        s.mark_active()
        assert s.updated_at >= before

    def test_soft_delete_sets_flag(self) -> None:
        s = _make()
        s.soft_delete()
        assert s.is_deleted is True
        assert s.is_active() is False
