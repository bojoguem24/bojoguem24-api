"""Domain exception hierarchy for bojoguem24.

All exceptions inherit from DomainError so callers can catch the full
family with a single except clause when needed.
"""


class DomainError(Exception):
    """Base class for all domain-layer errors."""


class SubsidyNotFoundError(DomainError):
    """Raised when a requested subsidy does not exist in the repository."""


class CategoryNotFoundError(DomainError):
    """Raised when a requested category does not exist in the repository."""


class MinistryNotFoundError(DomainError):
    """Raised when a requested ministry does not exist in the repository."""


class InvalidSearchFilterError(DomainError):
    """Raised when a SearchFilter is constructed with invalid field values."""


class SubsidySyncError(DomainError):
    """Raised when the subsidy synchronisation pipeline encounters a fatal error."""


class ExternalApiError(DomainError):
    """Raised when the external 보조금24 API returns an unrecoverable error."""
