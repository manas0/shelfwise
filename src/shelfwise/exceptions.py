class ShelfWiseError(Exception):
    """Base exception for domain-level errors."""


class NotFoundError(ShelfWiseError):
    """Raised when an entity does not exist."""


class DuplicateError(ShelfWiseError):
    """Raised when a unique entity already exists."""


class ValidationError(ShelfWiseError):
    """Raised when input violates business rules."""


class InsufficientInventoryError(ShelfWiseError):
    """Raised when an order cannot be reserved or shipped due to low stock."""
