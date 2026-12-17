"""Proteções comuns ao painel e ao portal, antes da leitura do JSON."""
import os
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

MAX_BYTES = 192 * 1024  # inclui escapes JSON de até 12.000 caracteres


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        secure = scope["scheme"] == "https" or bool(os.getenv("RENDER"))

        async def guarded_send(message):
            if message["type"] == "http.response.start":
                out = MutableHeaders(scope=message)
                out.update({
                    "Cache-Control": "no-store",
                    "X-Frame-Options": "DENY",
                    "X-Content-Type-Options": "nosniff",
                    "Referrer-Policy": "no-referrer",
                    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
                    "Cross-Origin-Resource-Policy": "same-origin",
                    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; "
                        "base-uri 'none'; object-src 'none'; form-action 'none'; frame-src 'none'",
                })
                if secure:
                    out["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        async def reject(status, detail):
            return await JSONResponse({"detail":detail}, status)(scope, receive, guarded_send)

        if scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            origin = headers.get("origin")
            expected = ("https" if secure else "http") + "://" + headers.get("host", "")
            if (origin and origin != expected) or headers.get("sec-fetch-site") == "cross-site":
                return await reject(403, "Origem não autorizada.")
            size = headers.get("content-length", "0")
            if not size.isascii() or not size.isdecimal() or len(size) > 18:
                return await reject(400, "Tamanho inválido.")
            if int(size) > MAX_BYTES:
                return await reject(413, "Envio acima do limite de 192 KiB.")
            body = bytearray()
            while True:
                part = await receive()
                if part["type"] == "http.disconnect":
                    return
                body.extend(part.get("body", b""))
                if len(body) > MAX_BYTES:
                    return await reject(413, "Envio acima do limite de 192 KiB.")
                if not part.get("more_body"):
                    break
            if body and headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                return await reject(415, "Envie o corpo em JSON.")
            delivered = False

            async def replay():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type":"http.request", "body":bytes(body), "more_body":False}
            return await self.app(scope, replay, guarded_send)
        return await self.app(scope, receive, guarded_send)
