import asyncio
import logging
import os
import sqlite3
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .csvio import MAX_FILE_BYTES, CsvError, parse_csv, report_csv, validate_shift
from .matching import E5Encoder, Matcher, ModelUnavailableError
from .storage import (
    SESSION_TTL, DecisionError, apply_decision, delete_state, empty_state,
    initialize, purge_expired, read_state, store_import,
)

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
DEMO_DIR = ROOT / "data" / "demo"
COOKIE = "khopca_session"
MAX_REQUEST_BYTES = 2 * MAX_FILE_BYTES + 16 * 1024
LOGGER = logging.getLogger(__name__)
MAX_PAYLOAD_MESSAGE = {"detail": "Yêu cầu tải lên vượt giới hạn."}
MODEL_PROBE = "query: kiểm tra mô hình"


class SessionRequest(BaseModel):
    sample: Literal["standard", "ambiguous"] | None = None


class DecisionRequest(BaseModel):
    transaction_id: str = Field(min_length=1, max_length=40)
    order_id: str | None = Field(default=None, min_length=1, max_length=40)
    action: Literal["confirm", "undo", "defer"]
    version: str = Field(min_length=1, max_length=40)
    expected_action: Literal["confirm", "defer"] | None = None


def expected_version(request: Request) -> str | None:
    version = request.headers.get("X-Khopca-Version", "new")
    if len(version) > 40:
        raise HTTPException(422, "Mã phiên bản ca chưa hợp lệ.")
    return None if version == "new" else version


class LimitRequestBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "DELETE"):
            await self.app(scope, receive, send)
            return
        payload = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body = message.get("body", b"")
            if len(payload) + len(body) > MAX_REQUEST_BYTES:
                await JSONResponse(MAX_PAYLOAD_MESSAGE, status_code=413)(scope, receive, send)
                return
            payload.extend(body)
            if not message.get("more_body"):
                break

        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                body = bytes(payload)
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def create_app(db_path: Path | None = None, matcher: Matcher | None = None) -> FastAPI:
    db_path = Path(db_path or os.getenv("KHOPCA_DB", str(ROOT / "var" / "sessions.sqlite3")))
    injected_matcher = matcher is not None
    model_path = os.getenv("KHOPCA_MODEL_PATH", str(ROOT / ".model"))
    encoder = None
    matcher = matcher if matcher is not None else Matcher(encoder=encoder)
    secure_cookie = os.getenv("KHOPCA_SECURE_COOKIE", "").lower() in ("true", "1")
    templates = Jinja2Templates(directory=PACKAGE / "templates")
    initialize(db_path)
    model_ready = injected_matcher

    async def purge_loop():
        while True:
            try:
                await asyncio.to_thread(purge_expired, db_path)
            except (OSError, sqlite3.Error):
                LOGGER.warning("Could not purge expired sessions.")
            await asyncio.sleep(60)

    @asynccontextmanager
    async def lifespan(_):
        nonlocal encoder, matcher, model_ready
        if not injected_matcher:
            try:
                encoder = await asyncio.to_thread(E5Encoder, model_path)
                await asyncio.to_thread(encoder.encode, [MODEL_PROBE])
                matcher = Matcher(encoder=encoder)
                model_ready = True
            except ModelUnavailableError:
                encoder = None
                LOGGER.error("E5 startup probe failed. Check KHOPCA_MODEL_PATH and installed dependencies.", exc_info=True)
        purge = asyncio.create_task(purge_loop())
        try:
            yield
        finally:
            purge.cancel()
            with suppress(asyncio.CancelledError):
                await purge

    app = FastAPI(title="Khớp Ca", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=PACKAGE / "static", check_dir=False), name="static")

    @app.middleware("http")
    async def http_boundary(request: Request, call_next):
        if request.method in ("POST", "DELETE"):
            origin = request.headers.get("origin")
            if origin:
                try:
                    source = urlsplit(origin)
                    allowed_scheme = "https" if secure_cookie else request.url.scheme
                    valid_origin = source.netloc.casefold() == request.headers.get("host", "").casefold() and source.scheme == allowed_scheme
                except ValueError:
                    valid_origin = False
                if not valid_origin:
                    return JSONResponse({"detail": "Chỉ nhận thao tác từ trang Khớp Ca."}, status_code=403)
            size = request.headers.get("content-length")
            if size is not None and (not size.isdecimal() or len(size) > 9 or int(size) > MAX_REQUEST_BYTES):
                return JSONResponse(MAX_PAYLOAD_MESSAGE, status_code=413)
        result = await call_next(request)
        result.headers["X-Content-Type-Options"] = "nosniff"
        result.headers["Referrer-Policy"] = "same-origin"
        result.headers["X-Frame-Options"] = "DENY"
        if not request.url.path.startswith("/static/"):
            result.headers["Cache-Control"] = "no-store"
        return result

    app.add_middleware(LimitRequestBody)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request, _exc):
        return JSONResponse({"detail": "Thiếu thông tin hoặc tập tin không đúng định dạng yêu cầu."}, status_code=422)

    def save_dataset(request, response, orders, transactions, sample=None):
        nonlocal model_ready
        try:
            can_run_model = encoder is not None or injected_matcher
            matches = matcher.analyze(orders, transactions, method="hybrid" if can_run_model else "exact")
            # An exact-ID-only import can finish without a single call to the encoder.
            if can_run_model and not model_ready:
                model_ready = any(
                    c["semantic_score"] is not None for match in matches for c in match["candidates"]
                )
            available = can_run_model and model_ready
        except ModelUnavailableError:
            LOGGER.warning("E5 inference unavailable for import.")
            matches = matcher.analyze(orders, transactions, method="exact")
            available = False
            model_ready = False
        state = {
            "orders": orders, "transactions": transactions, "matches": matches,
            "model_available": available, "sample": sample,
        }
        try:
            session_id, snapshot = store_import(
                db_path, request.cookies.get(COOKIE), state,
                expected_version=expected_version(request), preserve_existing=not available,
            )
        except DecisionError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        response.set_cookie(
            COOKIE, session_id, secure=secure_cookie or request.url.scheme == "https",
            httponly=True, samesite="lax",
        )
        return snapshot

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(request=request, name="index.html")

    @app.get("/readyz")
    def readiness():
        nonlocal model_ready
        if encoder is not None and not model_ready:
            try:
                encoder.encode([MODEL_PROBE])
                model_ready = True
            except ModelUnavailableError:
                pass
        return JSONResponse(
            {"ready": model_ready, "model": "multilingual-e5-small"},
            status_code=200 if model_ready else 503,
        )

    @app.get("/samples/{filename}")
    def sample_csv(filename: str):
        if filename not in ("orders.csv", "transactions.csv", "transactions_ambiguous.csv"):
            raise HTTPException(404, "Không tìm thấy CSV mẫu.")
        return FileResponse(DEMO_DIR / filename, media_type="text/csv; charset=utf-8", filename=filename)

    @app.post("/sessions")
    def start_session(request: Request, response: Response, body: SessionRequest | None = None):
        sample = body.sample if body else None
        orders, transactions = [], []
        if sample:
            tx_filename = "transactions_ambiguous.csv" if sample == "ambiguous" else "transactions.csv"
            orders = parse_csv((DEMO_DIR / "orders.csv").read_bytes(), "orders")
            transactions = parse_csv((DEMO_DIR / tx_filename).read_bytes(), "transactions")
            validate_shift(orders, transactions)
        return save_dataset(request, response, orders, transactions, sample)

    @app.delete("/sessions")
    def clear_session(request: Request, response: Response):
        try:
            delete_state(db_path, request.cookies.get(COOKIE), expected_version(request))
        except DecisionError as exc:
            raise HTTPException(exc.status, str(exc)) from exc
        response.delete_cookie(COOKIE, secure=secure_cookie or request.url.scheme == "https", httponly=True)
        return empty_state()

    @app.post("/imports")
    def import_csv(request: Request, response: Response, orders: UploadFile = File(), transactions: UploadFile = File()):
        try:
            order_rows = parse_csv(orders.file.read(MAX_FILE_BYTES + 1), "orders")
            tx_rows = parse_csv(transactions.file.read(MAX_FILE_BYTES + 1), "transactions")
            validate_shift(order_rows, tx_rows)
        except CsvError as exc:
            raise HTTPException(422, str(exc)) from exc
        return save_dataset(request, response, order_rows, tx_rows)

    @app.get("/matches")
    def get_matches(request: Request):
        state = read_state(db_path, request.cookies.get(COOKIE))
        if state["version"] is None:
            state["model_available"] = model_ready
        return state

    @app.post("/decisions")
    def decision(request: Request, body: DecisionRequest):
        try:
            return apply_decision(
                db_path, request.cookies.get(COOKIE), body.version, body.transaction_id, body.order_id, body.action,
                body.expected_action,
            )
        except DecisionError as exc:
            raise HTTPException(exc.status, str(exc)) from exc

    @app.get("/export")
    def export_report(request: Request):
        state = read_state(db_path, request.cookies.get(COOKIE))
        if state["version"] is None:
            raise HTTPException(404, "Chưa có ca để xuất báo cáo.")
        if "X-Khopca-Version" in request.headers and expected_version(request) != state["version"]:
            raise HTTPException(409, "Ca đã thay đổi. Hãy xem lại các quyết định trước khi xuất CSV.")
        return Response(
            report_csv(state), media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="khop-ca-bao-cao.csv"'},
        )

    return app
