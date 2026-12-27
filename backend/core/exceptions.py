"""Domain exceptions mapped to clean HTTP status codes."""


class ZipptoSaaSError(Exception):
    status_code: int = 400
    detail: str = "Application error"

    def __init__(self, detail: str = None, status_code: int = None):
        if detail:
            self.detail = detail
        if status_code:
            self.status_code = status_code
        super().__init__(self.detail)


class AuthenticationError(ZipptoSaaSError):
    status_code = 401
    detail = "Invalid or expired authentication credentials."


class AuthorizationError(ZipptoSaaSError):
    status_code = 403
    detail = "You do not have permission to perform this action."


class TenantIsolationError(ZipptoSaaSError):
    status_code = 403
    detail = "Cross-tenant access is forbidden."


class NotFoundError(ZipptoSaaSError):
    status_code = 404
    detail = "Requested resource not found."


class ConflictError(ZipptoSaaSError):
    status_code = 409
    detail = "Resource conflict."


class ValidationError(ZipptoSaaSError):
    status_code = 422
    detail = "Validation failed."


class RateLimitError(ZipptoSaaSError):
    status_code = 429
    detail = "Too many login attempts. Please try again shortly."
