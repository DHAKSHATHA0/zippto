"""Domain exceptions for the Profitability Metrics Engine."""


class ProfitIntelligenceError(Exception):
    """Base exception for profitability engine errors."""


class DataValidationError(ProfitIntelligenceError):
    """Raised when critical data invariants (e.g., mixed currencies) prevent safe calculation."""


class TenantIsolationError(ProfitIntelligenceError):
    """Raised on cross-tenant data access attempts."""
