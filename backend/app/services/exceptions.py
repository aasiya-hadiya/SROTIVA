"""Domain-level exceptions mapped cleanly to HTTP status codes in API handlers."""


class DomainError(Exception):
    """Base domain error."""


class NotFoundError(DomainError):
    """Requested resource does not exist."""


class ValidationError(DomainError):
    """Input violates business rules."""


class ConflictError(DomainError):
    """State transition or concurrency constraint violated."""
