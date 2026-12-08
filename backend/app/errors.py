from typing import Any, Optional


class AppError(Exception):
    """Base structured application error returned cleanly to clients."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class FileValidationError(AppError):
    def __init__(self, code: str, message: str, details: Optional[Any] = None, status_code: int = 400):
        super().__init__(code=code, message=message, status_code=status_code, details=details)


class RuleValidationError(AppError):
    def __init__(self, code: str, message: str, details: Optional[Any] = None, status_code: int = 422):
        super().__init__(code=code, message=message, status_code=status_code, details=details)


class ResourceNotFoundError(AppError):
    def __init__(self, code: str, message: str, details: Optional[Any] = None):
        super().__init__(code=code, message=message, status_code=404, details=details)


class AgentExecutionError(AppError):
    def __init__(self, code: str, message: str, details: Optional[Any] = None, status_code: int = 500):
        super().__init__(code=code, message=message, status_code=status_code, details=details)
