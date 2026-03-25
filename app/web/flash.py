from __future__ import annotations

import json
from dataclasses import dataclass

from itsdangerous import BadSignature, URLSafeSerializer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import settings


FLASH_COOKIE = "chaintrace_flash"


@dataclass
class FlashMessage:
    category: str
    message: str


def _serializer() -> URLSafeSerializer:
    return URLSafeSerializer(settings.secret_key, salt="chaintrace-flash")


def _decode(raw: str) -> list[FlashMessage]:
    try:
        payload = _serializer().loads(raw)
        data = json.loads(payload)
        return [FlashMessage(category=m["category"], message=m["message"]) for m in data]
    except (BadSignature, ValueError, KeyError, TypeError):
        return []


def _encode(msgs: list[FlashMessage]) -> str:
    data = [{"category": m.category, "message": m.message} for m in msgs]
    payload = json.dumps(data, separators=(",", ":"))
    return _serializer().dumps(payload)


class FlashMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        raw = request.cookies.get(FLASH_COOKIE)
        request.state.flash_messages = _decode(raw) if raw else []

        response: Response = await call_next(request)

        if raw:
            response.delete_cookie(FLASH_COOKIE)

        return response


def flash_response(response: Response, message: str, category: str = "info") -> Response:
    msgs = [FlashMessage(category=category, message=message)]
    response.set_cookie(
        FLASH_COOKIE,
        _encode(msgs),
        httponly=True,
        samesite="lax",
    )
    return response
