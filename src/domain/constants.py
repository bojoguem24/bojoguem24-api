"""Domain-wide constants — no magic numbers in business logic."""

# ── SubsidyMatchingService score weights ──────────────────────────────────────

# Keyword dimension
SCORE_KEYWORD_NAME: int = 4         # keyword found in subsidy name
SCORE_KEYWORD_DESCRIPTION: int = 2  # keyword found in description
SCORE_KEYWORD_CRITERIA: int = 1     # keyword found in eligibility text or benefit
SCORE_DIRECT_MATCH: int = 5         # structured-field exact match (income/family/employment)

# Income dimension
SCORE_INCOME_HIGH: int = 3          # IncomeLevel.HIGH == no income restriction

# General keyword-hit score (income/family/employment/age text matching)
SCORE_KEYWORD_HIT: int = 2

# Region dimension
SCORE_REGION_EXACT: int = 3         # user region appears in eligibility text
SCORE_REGION_NATIONAL: int = 1      # "전국" / "전 지역" found (weaker match)
