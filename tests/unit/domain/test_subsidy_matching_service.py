"""Unit tests for SubsidyMatchingService."""
from __future__ import annotations

from src.domain.entities.subsidy import Subsidy, SubsidyStatus
from src.domain.services.subsidy_matching_service import SubsidyMatchingService
from src.domain.value_objects.search_filter import (
    EmploymentStatus,
    FamilyStatus,
    IncomeLevel,
    SearchFilter,
)


def _sub(
    id: str,
    name: str = "지원금",
    eligibility: str = "",
    target_audience: str = "",
    description: str = "",
    status: SubsidyStatus = SubsidyStatus.ACTIVE,
) -> Subsidy:
    return Subsidy(
        id=id,
        name=name,
        description=description,
        ministry_name="보건복지부",
        category="복지",
        target_audience=target_audience,
        eligibility_criteria=eligibility,
        benefit_amount="월 50만원",
        application_method="온라인",
        status=status,
        source_url="https://example.com",
        raw_data={},
    )


class TestMatchBasics:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_excludes_inactive(self) -> None:
        subsidies = [_sub("a"), _sub("b", status=SubsidyStatus.INACTIVE)]
        result = self.svc.match(subsidies, SearchFilter())
        assert [s.id for s in result] == ["a"]

    def test_excludes_draft(self) -> None:
        subsidies = [_sub("a"), _sub("b", status=SubsidyStatus.DRAFT)]
        result = self.svc.match(subsidies, SearchFilter())
        assert [s.id for s in result] == ["a"]

    def test_empty_input_returns_empty(self) -> None:
        assert self.svc.match([], SearchFilter()) == []

    def test_no_profile_returns_all_active(self) -> None:
        subsidies = [_sub("a"), _sub("b"), _sub("c")]
        result = self.svc.match(subsidies, SearchFilter())
        assert len(result) == 3


class TestKeywordScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_name_match_outranks_description_match(self) -> None:
        subsidies = [
            _sub("a", name="청년 창업 지원", description="일반 내용"),
            _sub("b", name="일반 지원", description="청년 창업 대상"),
        ]
        result = self.svc.match(subsidies, SearchFilter(keyword="청년"))
        assert result[0].id == "a"

    def test_no_profile_zero_score_still_returned(self) -> None:
        """Without profile filters, zero-score items are not excluded."""
        subsidies = [_sub("a", name="노인 지원")]
        result = self.svc.match(subsidies, SearchFilter(keyword="청년"))
        assert result[0].id == "a"


class TestIncomeScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_low_income_keyword_match(self) -> None:
        subsidies = [
            _sub("a", eligibility="기초생활수급자 대상 지원"),
            _sub("b", eligibility="모든 국민 대상"),
        ]
        result = self.svc.match(subsidies, SearchFilter(income_level=IncomeLevel.LOW))
        assert result[0].id == "a"

    def test_high_income_always_scores(self) -> None:
        """IncomeLevel.HIGH has no keywords, so every subsidy gets SCORE_INCOME_HIGH."""
        subsidies = [_sub("a"), _sub("b")]
        result = self.svc.match(subsidies, SearchFilter(income_level=IncomeLevel.HIGH))
        assert len(result) == 2

    def test_direct_match_income_level(self) -> None:
        """Structured income_level field scores SCORE_DIRECT_MATCH."""
        low_subsidy = _sub("a")
        low_subsidy.income_level = IncomeLevel.LOW
        other_subsidy = _sub("b")
        other_subsidy.income_level = IncomeLevel.HIGH
        result = self.svc.match([low_subsidy, other_subsidy], SearchFilter(income_level=IncomeLevel.LOW))
        assert result[0].id == "a"


class TestFamilyScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_single_parent_keyword(self) -> None:
        subsidies = [
            _sub("a", eligibility="한부모 가족 대상"),
            _sub("b", eligibility="일반 가구"),
        ]
        sf = SearchFilter(family_status=FamilyStatus.SINGLE_PARENT)
        result = self.svc.match(subsidies, sf)
        assert result[0].id == "a"

    def test_profile_filter_excludes_zero_score(self) -> None:
        """When profile filters exist, zero-score items are dropped."""
        subsidies = [
            _sub("a", eligibility="한부모 가족 대상"),
            _sub("b", eligibility="모든 국민"),
        ]
        sf = SearchFilter(family_status=FamilyStatus.SINGLE_PARENT)
        result = self.svc.match(subsidies, sf)
        assert all(s.id == "a" for s in result)


class TestEmploymentScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_unemployed_keyword(self) -> None:
        subsidies = [
            _sub("a", eligibility="실업자 또는 구직자 대상"),
            _sub("b", eligibility="재직자 대상"),
        ]
        sf = SearchFilter(employment_status=EmploymentStatus.UNEMPLOYED)
        result = self.svc.match(subsidies, sf)
        assert result[0].id == "a"


class TestAgeScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_youth_age_keyword(self) -> None:
        subsidies = [
            _sub("a", eligibility="만 19세 이상 청년 대상"),
            _sub("b", eligibility="어르신 대상 노인 복지"),
        ]
        result = self.svc.match(subsidies, SearchFilter(age=25))
        assert result[0].id == "a"

    def test_senior_age_keyword(self) -> None:
        subsidies = [
            _sub("a", eligibility="만 65세 이상 노인 대상"),
            _sub("b", eligibility="청년 창업 지원"),
        ]
        result = self.svc.match(subsidies, SearchFilter(age=70))
        assert result[0].id == "a"


class TestRegionScoring:
    def setup_method(self) -> None:
        self.svc = SubsidyMatchingService()

    def test_exact_region_outranks_national(self) -> None:
        subsidies = [
            _sub("a", eligibility="전국 지원 대상"),
            _sub("b", eligibility="서울 거주자"),
        ]
        result = self.svc.match(subsidies, SearchFilter(region="서울"))
        assert result[0].id == "b"

    def test_national_subsidy_still_matches(self) -> None:
        subsidies = [_sub("a", eligibility="전국 지원")]
        result = self.svc.match(subsidies, SearchFilter(region="부산"))
        assert len(result) == 1
