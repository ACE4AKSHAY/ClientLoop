"""Bound the incoming body before FastAPI parses JSON."""

from ipaddress import ip_address

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.core.config import cfg


def client_ip(request):
    peer = request.client.host if request.client else ""
    hops = cfg.trusted_proxy_hops
    if hops <= 0:
        return peer
    chain = ",".join(request.headers.getlist("x-forwarded-for")).split(",")
    try:
        return str(ip_address(chain[-hops].strip()))
    except (IndexError, ValueError):
        return peer


class BodyLimit:
    def __init__(self, app, limit=100_000):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        reject = JSONResponse({"detail": "Payload too large."}, 413)
        try:
            length = int(Headers(scope=scope).get("content-length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > self.limit:
            return await reject(scope, receive, send)
        data = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            chunk = msg.get("body", b"")
            if len(data) + len(chunk) > self.limit:
                return await reject(scope, receive, send)
            data.extend(chunk)
            if not msg.get("more_body"):
                break

        async def read():
            nonlocal data
            if data is None:
                return await receive()
            body, data = bytes(data), None
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, read, send)
