"""SubsidyMatchingService — scores and ranks subsidies against a user profile."""
from __future__ import annotations

from src.domain.constants import (
    SCORE_DIRECT_MATCH,
    SCORE_INCOME_HIGH,
    SCORE_KEYWORD_CRITERIA,
    SCORE_KEYWORD_DESCRIPTION,
    SCORE_KEYWORD_HIT,
    SCORE_KEYWORD_NAME,
    SCORE_REGION_EXACT,
    SCORE_REGION_NATIONAL,
)
from src.domain.entities.subsidy import Subsidy
from src.domain.value_objects.search_filter import (
    EmploymentStatus,
    FamilyStatus,
    IncomeLevel,
    SearchFilter,
)

# ── eligibility keyword tables ────────────────────────────────────────────────
# Maps each profile enum to Korean phrases expected in eligibility_criteria /
# target_audience text from the 보조금24 API.

_INCOME_KEYWORDS: dict[IncomeLevel, list[str]] = {
    IncomeLevel.LOW: ["기초생활수급", "기초수급", "차상위계층", "차상위", "기초생활", "저소득층"],
    IncomeLevel.LOWER_MIDDLE: ["중위소득 50", "중위소득50", "50% 이하", "50%이하", "저소득"],
    IncomeLevel.MIDDLE: ["중위소득 100", "중위소득100", "100% 이하", "100%이하", "중위소득"],
    IncomeLevel.UPPER_MIDDLE: ["중위소득 150", "중위소득150", "150% 이하", "150%이하"],
    IncomeLevel.HIGH: [],  # No keywords — subsidy has no income restriction
}

_FAMILY_KEYWORDS: dict[FamilyStatus, list[str]] = {
    FamilyStatus.SINGLE: ["1인 가구", "1인가구", "단독 가구", "단독가구", "미혼", "독신"],
    FamilyStatus.MARRIED: ["기혼", "부부", "혼인", "배우자"],
    FamilyStatus.SINGLE_PARENT: ["한부모", "편부모", "모자가구", "부자가구"],
    FamilyStatus.MULTI_CHILD: ["다자녀", "2자녀 이상", "3자녀", "셋째 이상", "자녀 2인 이상"],
    FamilyStatus.NEWLYWED: ["신혼부부", "신혼", "혼인 7년", "혼인 5년", "결혼 7년"],
    FamilyStatus.SENIOR_ALONE: ["독거노인", "독거", "노인 단독", "혼자 사는 노인"],
}

_EMPLOYMENT_KEYWORDS: dict[EmploymentStatus, list[str]] = {
    EmploymentStatus.EMPLOYED: ["재직자", "근로자", "직장인", "피고용인", "임금근로자"],
    EmploymentStatus.UNEMPLOYED: ["실업자", "구직자", "실직자", "미취업", "비경제활동"],
    EmploymentStatus.SELF_EMPLOYED: ["자영업자", "소상공인", "사업자", "자영업", "개인사업"],
    EmploymentStatus.STUDENT: ["학생", "재학생", "대학생", "고등학생", "대학원생", "청년"],
    EmploymentStatus.FREELANCE: ["프리랜서", "특수형태근로", "플랫폼 종사자", "특고", "특수고용"],
}

# (min_age, max_age) → Korean age-group keywords in eligibility text
_AGE_GROUP_KEYWORDS: list[tuple[tuple[int, int], list[str]]] = [
    ((0, 17), ["아동", "청소년", "미성년", "초등", "중등", "고등학생"]),
    ((18, 34), ["청년", "대학생", "만 19세", "만 34세", "청년층", "젊은"]),
    ((35, 64), ["중장년", "중년", "장년", "40대", "50대", "중·장년"]),
    ((65, 150), ["노인", "어르신", "고령자", "노년", "만 65세", "만65세"]),
]


class SubsidyMatchingService:
    """Scores and re-ranks subsidies against a user-profile SearchFilter.

    Two-phase strategy per scoring dimension:
    1. Structured field comparison — used when the subsidy has a structured value
       (income_level, family_status, employment_status) from the 3NF columns.
    2. Keyword fallback — text-matching on eligibility_criteria + target_audience
       for subsidies whose structured fields are not yet populated.

    Score weights are defined in src.domain.constants.
    """

    def match(self, subsidies: list[Subsidy], search_filter: SearchFilter) -> list[Subsidy]:
        """Return active subsidies sorted by relevance (highest score first).

        When profile filters are present, subsidies scoring zero are excluded
        from the returned page to surface the most relevant results.

        Args:
            subsidies: Candidate subsidies (may include inactive/deleted).
            search_filter: Search parameters including optional user profile.

        Returns:
            Filtered and scored subsidy list, sorted descending by score.
        """
        active = [s for s in subsidies if s.is_active()]
        scored = [(s, self._compute_score(s, search_filter)) for s in active]

        if search_filter.has_profile_filters():
            scored = [(s, sc) for s, sc in scored if sc > 0]

        return [s for s, _ in sorted(scored, key=lambda x: x[1], reverse=True)]

    # ── composite score ────────────────────────────────────────────────────────

    def _compute_score(self, subsidy: Subsidy, sf: SearchFilter) -> int:
        """Sum all scoring dimensions for a single subsidy.

        Args:
            subsidy: The subsidy to score.
            sf: The search filter carrying user profile and keyword.

        Returns:
            Total relevance score (higher is more relevant).
        """
        return (
            self._score_keyword(subsidy, sf.keyword)
            + self._score_income(subsidy, sf.income_level)
            + self._score_family(subsidy, sf.family_status)
            + self._score_employment(subsidy, sf.employment_status)
            + self._score_age(subsidy.eligibility_criteria, sf.age)
            + self._score_region(subsidy.eligibility_criteria, sf.region)
        )

    # ── individual dimension scorers ───────────────────────────────────────────

    def _score_keyword(self, subsidy: Subsidy, keyword: str) -> int:
        """Score keyword match across name, description, criteria, and benefit.

        Args:
            subsidy: The subsidy to check.
            keyword: User-supplied search term.

        Returns:
            0 when keyword is empty, otherwise sum of per-field hit scores.
        """
        if not keyword:
            return 0
        k = keyword.lower()
        score = 0
        if k in subsidy.name.lower():
            score += SCORE_KEYWORD_NAME
        if k in subsidy.description.lower():
            score += SCORE_KEYWORD_DESCRIPTION
        if k in subsidy.eligibility_criteria.lower():
            score += SCORE_KEYWORD_CRITERIA
        if k in subsidy.benefit_amount.lower():
            score += SCORE_KEYWORD_CRITERIA
        return score

    def _score_income(self, subsidy: Subsidy, level: IncomeLevel | None) -> int:
        """Score income-level compatibility using structured field or keyword fallback.

        Args:
            subsidy: The subsidy to score.
            level: User's income level (None = not specified).

        Returns:
            Score contribution (0 when level is None).
        """
        if level is None:
            return 0
        if subsidy.income_level is not None:
            return SCORE_DIRECT_MATCH if subsidy.income_level == level else 0
        keywords = _INCOME_KEYWORDS[level]
        if not keywords:  # IncomeLevel.HIGH = no restriction
            return SCORE_INCOME_HIGH
        text = f"{subsidy.eligibility_criteria} {subsidy.target_audience}".lower()
        return sum(SCORE_KEYWORD_HIT for kw in keywords if kw in text)

    def _score_family(self, subsidy: Subsidy, status: FamilyStatus | None) -> int:
        """Score family-status compatibility using structured field or keyword fallback.

        Args:
            subsidy: The subsidy to score.
            status: User's household type (None = not specified).

        Returns:
            Score contribution (0 when status is None).
        """
        if status is None:
            return 0
        if subsidy.family_status is not None:
            return SCORE_DIRECT_MATCH if subsidy.family_status == status else 0
        text = f"{subsidy.eligibility_criteria} {subsidy.target_audience}".lower()
        return sum(SCORE_KEYWORD_HIT for kw in _FAMILY_KEYWORDS[status] if kw in text)

    def _score_employment(self, subsidy: Subsidy, status: EmploymentStatus | None) -> int:
        """Score employment-status compatibility using structured field or keyword fallback.

        Args:
            subsidy: The subsidy to score.
            status: User's employment type (None = not specified).

        Returns:
            Score contribution (0 when status is None).
        """
        if status is None:
            return 0
        if subsidy.employment_status is not None:
            return SCORE_DIRECT_MATCH if subsidy.employment_status == status else 0
        text = f"{subsidy.eligibility_criteria} {subsidy.target_audience}".lower()
        return sum(SCORE_KEYWORD_HIT for kw in _EMPLOYMENT_KEYWORDS[status] if kw in text)

    def _score_age(self, criteria_text: str, age: int | None) -> int:
        """Score age-group match using keywords in the eligibility text.

        Args:
            criteria_text: Subsidy eligibility_criteria field.
            age: User's age in years (None = not specified).

        Returns:
            Score contribution (0 when age is None or no matching age group).
        """
        if age is None:
            return 0
        text = criteria_text.lower()
        for (low, high), keywords in _AGE_GROUP_KEYWORDS:
            if low <= age <= high:
                return sum(SCORE_KEYWORD_HIT for kw in keywords if kw in text)
        return 0

    def _score_region(self, criteria_text: str, region: str | None) -> int:
        """Score region match against eligibility text.

        Exact region name match outscores a nationwide (전국) mention.

        Args:
            criteria_text: Subsidy eligibility_criteria field.
            region: Korean region name from the user's profile (None = not specified).

        Returns:
            SCORE_REGION_EXACT, SCORE_REGION_NATIONAL, or 0.
        """
        if region is None:
            return 0
        text = criteria_text.lower()
        if region.lower() in text:
            return SCORE_REGION_EXACT
        if "전국" in text or "전 지역" in text:
            return SCORE_REGION_NATIONAL
        return 0
