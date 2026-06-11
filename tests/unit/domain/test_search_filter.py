from __future__ import annotations

import pytest

from src.domain.value_objects.search_filter import (
    EmploymentStatus,
    FamilyStatus,
    IncomeLevel,
    SearchFilter,
)


class TestDefaults:
    def test_default_values(self) -> None:
        sf = SearchFilter()
        assert sf.page == 1
        assert sf.page_size == 20
        assert sf.keyword == ""
        assert sf.age is None
        assert sf.region is None

    def test_offset_page_1(self) -> None:
        assert SearchFilter(page=1, page_size=20).offset == 0

    def test_offset_page_3(self) -> None:
        assert SearchFilter(page=3, page_size=10).offset == 20

    def test_offset_formula(self) -> None:
        sf = SearchFilter(page=5, page_size=15)
        assert sf.offset == (5 - 1) * 15


class TestValidation:
    def test_page_zero_raises(self) -> None:
        with pytest.raises(ValueError, match="page"):
            SearchFilter(page=0)

    def test_page_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="page"):
            SearchFilter(page=-1)

    def test_page_size_zero_raises(self) -> None:
        with pytest.raises(ValueError, match="page_size"):
            SearchFilter(page_size=0)

    def test_page_size_over_100_raises(self) -> None:
        with pytest.raises(ValueError, match="page_size"):
            SearchFilter(page_size=101)

    def test_age_negative_raises(self) -> None:
        with pytest.raises(ValueError, match="age"):
            SearchFilter(age=-1)

    def test_age_over_150_raises(self) -> None:
        with pytest.raises(ValueError, match="age"):
            SearchFilter(age=151)

    def test_valid_boundary_values(self) -> None:
        sf = SearchFilter(page=1, page_size=1, age=0)
        assert sf.page_size == 1
        sf2 = SearchFilter(page_size=100, age=150)
        assert sf2.page_size == 100


class TestHasProfileFilters:
    def test_empty_filter_has_no_profile(self) -> None:
        assert SearchFilter().has_profile_filters() is False

    def test_keyword_only_has_no_profile(self) -> None:
        assert SearchFilter(keyword="청년").has_profile_filters() is False

    def test_category_only_has_no_profile(self) -> None:
        assert SearchFilter(category_id="cat-1").has_profile_filters() is False

    def test_age_triggers_profile(self) -> None:
        assert SearchFilter(age=30).has_profile_filters() is True

    def test_region_triggers_profile(self) -> None:
        assert SearchFilter(region="서울").has_profile_filters() is True

    def test_income_triggers_profile(self) -> None:
        assert SearchFilter(income_level=IncomeLevel.LOW).has_profile_filters() is True

    def test_family_triggers_profile(self) -> None:
        assert SearchFilter(family_status=FamilyStatus.SINGLE).has_profile_filters() is True

    def test_employment_triggers_profile(self) -> None:
        assert SearchFilter(employment_status=EmploymentStatus.EMPLOYED).has_profile_filters() is True

    def test_multiple_profile_fields(self) -> None:
        sf = SearchFilter(age=25, region="서울", income_level=IncomeLevel.LOW)
        assert sf.has_profile_filters() is True
