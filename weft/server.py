"""Loopback-only local web service. Graph data is scoped to a single request."""

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .graph import MAX_BYTES, InvalidGraph, analyze, parse, shortest

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
slot = asyncio.Lock()


@app.middleware("http")
async def security(request: Request, call_next):
    response = await call_next(request)
    response.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
        }
    )
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "static/index.html")


async def compute(request, operation):
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Use the local application origin.")
    if request.headers.get("content-type", "").split(";")[0] != "text/plain":
        raise HTTPException(415, "Send a UTF-8 text/plain edge list.")
    if slot.locked():
        raise HTTPException(429, "Analysis in progress. Try again shortly.")
    async with slot:
        buf = bytearray()
        try:
            async with asyncio.timeout(12):
                async for part in request.stream():
                    if len(buf) + len(part) > MAX_BYTES:
                        raise HTTPException(413, "File exceeds 2 MB.")
                    buf.extend(part)
        except TimeoutError:
            raise HTTPException(408, "Upload timed out.") from None
        try:
            return await run_in_threadpool(
                lambda: JSONResponse(operation(parse(buf.decode("utf-8"))))
            )
        except UnicodeDecodeError:
            raise HTTPException(422, "Use a UTF-8 file.") from None
        except InvalidGraph as error:
            raise HTTPException(422, str(error)) from None


@app.post("/api/analyze")
async def analysis(request: Request):
    return await compute(request, analyze)


@app.post("/api/path")
async def path(request: Request, start: str, end: str):
    return await compute(request, lambda g: dict(path=shortest(g, start, end)))


app.mount("/static", StaticFiles(directory=ROOT / "static"))
app.mount("/data", StaticFiles(directory=ROOT / "data"))
