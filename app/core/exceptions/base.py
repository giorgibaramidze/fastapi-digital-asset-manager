from fastapi import status


class AppException(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "APPLICATION_ERROR"
    detail: str = "Application error."
    headers: dict[str, str] | None = None

    def __init__(
        self,
        detail: str | None = None,
        error_code: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.detail = detail or self.__class__.detail
        self.error_code = error_code or self.__class__.error_code
        # Copy class-level headers so instances never share mutable dict state
        default_headers = self.__class__.headers
        self.headers = (
            headers
            if headers is not None
            else (dict(default_headers) if default_headers else None)
        )
        super().__init__(self.detail)
