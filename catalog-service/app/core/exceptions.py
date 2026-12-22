class AppError(Exception):
    """Base app error."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        self.detail = detail
        super().__init__(detail)


class ProductNotFoundError(AppError):
    """Missing product error."""

    status_code = 404
