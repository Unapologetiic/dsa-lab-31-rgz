class AppError(Exception):
    """Ошибка предметной области; возвращается в формате {"error", "detail"}."""

    def __init__(self, status_code: int, error: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.error = error
        self.detail = detail
