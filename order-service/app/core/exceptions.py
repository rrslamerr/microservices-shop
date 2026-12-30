class AppError(Exception):
    """Base app error."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class OrderNotFoundError(AppError):
    """Missing order error."""

    status_code = 404


class ProductNotFoundError(AppError):
    """Product missing in catalog."""

    status_code = 404


class CatalogUnavailableError(AppError):
    """Catalog is unreachable or returned an unexpected status."""

    status_code = 503


class CatalogInvalidResponseError(AppError):
    """Catalog returned malformed data."""

    status_code = 502
