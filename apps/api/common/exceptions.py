from __future__ import annotations

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class DomainError(APIException):
    """Business-rule violation with a stable machine-readable code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "domain_error"

    def __init__(self, message: str, code: str | None = None, status_code: int | None = None, extra: dict | None = None):
        super().__init__(detail=message, code=code or self.default_code)
        if status_code:
            self.status_code = status_code
        self.code = code or self.default_code
        self.extra = extra or {}


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


def api_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc_detail = exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}
        return Response({"error": {"code": "invalid", "message": "Validation failed", "fields": exc_detail}}, status=400)
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response({"error": {"code": "server_error", "message": "Something went wrong. Please try again."}}, status=500)
    if isinstance(exc, DomainError):
        response.data = {"error": {"code": exc.code, "message": str(exc.detail), **exc.extra}}
        return response
    data = response.data
    if isinstance(data, dict) and "detail" in data and len(data) == 1:
        code = getattr(data["detail"], "code", "error")
        response.data = {"error": {"code": code, "message": str(data["detail"])}}
    else:
        response.data = {"error": {"code": "invalid", "message": "Please check the highlighted fields.", "fields": data}}
    if getattr(exc, "wait", None):
        response.data["error"]["retry_after"] = int(exc.wait)
    return response
