"""TrailMind FastAPI app. Run: python -m uvicorn api.main:app --port 8006"""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db, demos, qr, service, stt, stt_context
from .nlp import parser
from .errors import ApiError, invalid
from .models import AnswerIn, DraftIn, DumpIn, EquipIn, ImportIn, PreviewIn, SttLearnIn, TaskIn, TaskPatch
from .nlp.timeparse import parse_iso

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def envelope(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


def get_now(x_trailmind_now: Optional[str] = Header(default=None)) -> Optional[datetime]:
    if x_trailmind_now is None or not x_trailmind_now.strip():
        return None
    try:
        return parse_iso(x_trailmind_now.strip())
    except ValueError:
        raise invalid("X-TrailMind-Now must be a naive ISO 8601 datetime like 2026-11-28T08:00:00")


@asynccontextmanager
async def _lifespan(_: FastAPI):
    db.init_db()  # creates api/data and the schema on start
    if stt.is_available():
        import threading
        threading.Thread(target=stt._get_model, daemon=True).start()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="TrailMind", version="1", docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=_lifespan)

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return envelope(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        errs = exc.errors()
        msg = "invalid request"
        if errs:
            e = errs[0]
            loc = ".".join(str(p) for p in e.get("loc", ()) if p != "body")
            msg = f"{loc}: {e.get('msg', 'invalid')}" if loc else str(e.get("msg", "invalid"))
        return envelope(422, "validation_error", msg)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "error")
        return envelope(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        return envelope(500, "internal_error", "unexpected server error")

    # ---------- meta ----------
    @app.get("/api/health")
    def health():
        return {"ok": True, "version": "1"}

    @app.get("/api/stt/status")
    def stt_status():
        info = stt.status()
        db_path = Path(db.db_path())
        info["db_bytes"] = db_path.stat().st_size if db_path.exists() else 0
        return info

    @app.post("/api/transcribe")
    async def transcribe(request: Request,
                         mode: str = Query("final", pattern="^(live|final)$"),
                         context: str = Query("", max_length=1000),
                         dump_id: Optional[int] = Query(None)):
        if not stt.is_available():
            raise ApiError(503, "stt_unavailable", stt.status()["error"] or "Local Whisper engine is not available.")
        raw = await request.body()
        if not raw:
            return {"text": "", "raw_text": "", "corrections": [], "model": stt._MODEL_NAME,
                    "mode": mode, "offline": True, "engine": "faster-whisper"}
        if len(raw) > 25 * 1024 * 1024:
            raise invalid("Audio clip too large (max 25 MB)")
        with db.connect() as conn:
            vocab = stt_context.vocabulary(conn)
            if dump_id is not None:
                vocab = stt_context.merge_vocab(stt_context.dump_vocabulary(conn, dump_id), vocab)
        import asyncio
        try:
            return await asyncio.to_thread(stt.transcribe_bytes, raw, mode, context, vocab)
        except Exception as exc:
            raise ApiError(500, "stt_error", f"Local transcription failed: {exc}")

    @app.get("/api/stt/vocab")
    def stt_vocab():
        with db.connect() as conn:
            return {"words": db.vocab_list(conn)}

    @app.post("/api/stt/learn")
    def stt_learn(body: SttLearnIn):
        added = stt_context.extract_context_terms(body.text, body.kind)
        with db.connect() as conn:
            if added:
                db.vocab_learn(conn, added)
            vocab = db.vocab_list(conn)
        return {"added": added, "vocab": vocab}

    @app.delete("/api/stt/vocab/{word}")
    def stt_vocab_delete(word: str):
        with db.connect() as conn:
            db.vocab_delete(conn, word)
        return {"ok": True}

    @app.get("/api/demos")
    def get_demos():
        return demos.get_demos()

    # ---------- dumps ----------
    @app.post("/api/dumps")
    def create_dump(body: DumpIn, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.create_dump(conn, body.transcript, body.title, now or service.server_now(),
                                       voice_stress=body.voice_stress, mode=body.mode)

    @app.get("/api/dumps")
    def list_dumps():
        with db.connect() as conn:
            return db.list_dumps(conn)

    @app.get("/api/dumps/{dump_id}")
    def get_dump(dump_id: int):
        with db.connect() as conn:
            return service.dump_json(conn, dump_id)

    @app.delete("/api/dumps/{dump_id}")
    def delete_dump(dump_id: int):
        with db.connect() as conn:
            return service.delete_dump(conn, dump_id)

    @app.post("/api/dumps/{dump_id}/tasks", status_code=201)
    def add_task(dump_id: int, body: TaskIn, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.add_task(conn, dump_id, body, now)

    @app.post("/api/parse-preview")
    def parse_preview_stateless(body: PreviewIn, now: Optional[datetime] = Depends(get_now)):
        tasks, stress = parser.parse_tasks(body.transcript, now or service.server_now())
        return {"tasks": [t.public() for t in tasks], "stress": stress}

    @app.post("/api/dumps/{dump_id}/parse-preview")
    def parse_preview(dump_id: int, body: PreviewIn, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.preview(conn, dump_id, body.transcript, now, mode=body.mode)

    @app.patch("/api/tasks/{task_id}")
    def patch_task(task_id: int, body: TaskPatch, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.patch_task(conn, task_id, body, now)

    @app.post("/api/dumps/{dump_id}/answer")
    def answer(dump_id: int, body: AnswerIn, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.answer_gap(conn, dump_id, body.gap_id, body.answer, now)

    # ---------- schedule ----------
    @app.get("/api/dumps/{dump_id}/schedule")
    def get_schedule(dump_id: int, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.schedule_for(conn, dump_id, now)

    @app.post("/api/dumps/{dump_id}/resolve-overlaps")
    def resolve_overlaps(dump_id: int, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.resolve(conn, dump_id, now)

    # ---------- exports ----------
    def _download(body: str, media: str, dump_id: int, ext: str) -> Response:
        return Response(body, media_type=media,
                        headers={"Content-Disposition": f'attachment; filename="trailmind-{dump_id}.{ext}"'})

    @app.get("/api/dumps/{dump_id}/export.ics")
    def export_ics(dump_id: int):
        with db.connect() as conn:
            body = service.export_ics(conn, dump_id)
        return _download(body, "text/calendar; charset=utf-8", dump_id, "ics")

    @app.get("/api/dumps/{dump_id}/export.csv")
    def export_csv(dump_id: int):
        with db.connect() as conn:
            body = service.export_csv(conn, dump_id)
        return _download(body, "text/csv; charset=utf-8", dump_id, "csv")

    @app.get("/api/dumps/{dump_id}/export.md")
    def export_md(dump_id: int):
        with db.connect() as conn:
            body = service.export_md(conn, dump_id)
        return _download(body, "text/markdown; charset=utf-8", dump_id, "md")

    # ---------- drafts / qr / handoff ----------
    @app.post("/api/drafts")
    def drafts(body: DraftIn):
        with db.connect() as conn:
            return service.draft(conn, body.dump_id, body.task_id, body.tone)

    @app.get("/api/qr.svg")
    def qr_svg(data: str = Query(..., min_length=1, max_length=4000)):
        try:
            svg = qr.to_svg(data)
        except ValueError as e:
            raise invalid(str(e))
        return Response(svg, media_type="image/svg+xml")

    @app.post("/api/dumps/{dump_id}/handoff")
    def make_handoff(dump_id: int):
        with db.connect() as conn:
            return service.handoff(conn, dump_id)

    @app.post("/api/handoff/import")
    def import_handoff(body: ImportIn, now: Optional[datetime] = Depends(get_now)):
        with db.connect() as conn:
            return service.import_handoff(conn, body.payload, now)

    # ---------- companion ----------
    @app.get("/api/companion")
    def companion():
        with db.connect() as conn:
            return db.companion_state(conn)

    @app.post("/api/companion/equip")
    def companion_equip(body: EquipIn):
        with db.connect() as conn:
            return service.equip(conn, body.slot, body.item_id, body.color or body.fur_color)

    # Static UI last so /api/* always wins. check_dir=False: web/ may not exist yet.
    app.mount("/", StaticFiles(directory=str(WEB_DIR), html=True, check_dir=False), name="web")
    return app


app = create_app()
