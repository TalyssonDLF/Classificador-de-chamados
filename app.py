"""API e painel de triagem de instância única."""
import asyncio
import hashlib
import json
import logging
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager, contextmanager, suppress
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from analysis_engine import PRIORITIES, STATES, Ticket, analyze, generate

WEB = Path(__file__).parent / "web"


@contextmanager
def database():
    db = sqlite3.connect(os.getenv("DB_PATH", "triagem.db"), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def setup():
    if len(os.getenv("ADMIN_TOKEN", "").strip()) < 24:
        raise RuntimeError("Defina ADMIN_TOKEN com pelo menos 24 caracteres.")
    with database() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS products(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
          digest TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS tickets(
          id INTEGER PRIMARY KEY, product INTEGER REFERENCES products(id) NOT NULL,
          external_id TEXT NOT NULL, payload TEXT NOT NULL, created INTEGER NOT NULL,
          analysis TEXT NOT NULL, level INTEGER NOT NULL, state INTEGER DEFAULT 0,
          version INTEGER DEFAULT 1, ai TEXT NOT NULL, attempts INTEGER DEFAULT 0,
          retry_at INTEGER DEFAULT 0, UNIQUE(product, external_id));
        CREATE INDEX IF NOT EXISTS jobs ON tickets(ai,retry_at);
        CREATE TABLE IF NOT EXISTS events(
          ticket INTEGER REFERENCES tickets(id), created INTEGER, note TEXT);
        """)


def enabled():
    return bool(os.getenv("AI_BASE_URL") and os.getenv("AI_MODEL"))


def process_one():
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT * FROM tickets WHERE ai='pending' AND retry_at<=?
                            ORDER BY level,id LIMIT 1""", (int(time.time()),)).fetchone()
        if not row:
            return False
        db.execute("UPDATE tickets SET retry_at=? WHERE id=?", (int(time.time())+90, row["id"]))
    try:
        reading = generate(Ticket.model_validate_json(row["payload"]))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        logging.warning("Resposta de IA indisponível para chamado %d", row["id"])
        with database() as db:
            db.execute("""UPDATE tickets SET attempts=attempts+1, ai=?,retry_at=? WHERE id=?""",
                       ("failed" if row["attempts"] >= 2 else "pending",
                        int(time.time()) + 30, row["id"]))
    else:
        analysis = json.loads(row["analysis"])
        analysis.update(reading.model_dump())
        with database() as db:
            db.execute("UPDATE tickets SET analysis=?, ai='ready' WHERE id=?",
                       (json.dumps(analysis), row["id"]))
    return True


async def worker():
    while True:
        try:
            if await asyncio.to_thread(process_one):
                continue
        except Exception:
            logging.exception("Falha ao consultar fila")
        await asyncio.sleep(3)


@asynccontextmanager
async def lifespan(app):
    setup()
    task = asyncio.create_task(worker()) if enabled() else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="Nexo", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    fields = ", ".join(".".join(map(str, err["loc"])) for err in exc.errors()[:5])
    return JSONResponse({"detail": "Verifique os campos obrigatórios e formatos em " + fields}, 422)


@app.middleware("http")
async def secure(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def token(authorization: Annotated[str | None, Header()] = None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Informe uma chave de acesso.")
    return authorization[7:]


def admin(key=Depends(token)):
    if not secrets.compare_digest(key.encode(), os.environ["ADMIN_TOKEN"].encode()):
        raise HTTPException(401, "Chave de acesso inválida.")


private = [Depends(admin)]


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


class Product(BaseModel):
    name: str = Field(min_length=2, max_length=48, pattern=r"^\S.*$")
    model_config = ConfigDict(str_strip_whitespace=True)


@app.post("/api/products", dependencies=private, status_code=201)
def add_product(product: Product):
    key = secrets.token_urlsafe(32)
    with database() as db:
        try:
            pid = db.execute("INSERT INTO products(name,digest) VALUES(?,?)",
                             (product.name, digest(key))).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Este software já existe.")
    return {"id": pid, "key": key}


@app.post("/api/products/{pid}/key", dependencies=private)
def change_key(pid: int, revoke: bool = False):
    key = None if revoke else secrets.token_urlsafe(32)
    with database() as db:
        if not db.execute("UPDATE products SET digest=? WHERE id=?",
                          (digest(key) if key else None, pid)).rowcount:
            raise HTTPException(404, "Software não encontrado.")
    return {"key": key}


def save(db, pid, ticket, created=None):
    payload = ticket.model_dump_json()
    analysis = analyze(ticket)
    cur = db.execute("""INSERT INTO tickets(product, external_id, payload, created, analysis, level, ai)
                     VALUES(?,?,?,?,?,?,?) ON CONFLICT(product,external_id) DO NOTHING""",
                     (pid, ticket.external_id, payload, created or int(time.time()),
                      json.dumps(analysis), analysis["level"], "pending" if enabled() else "local"))
    row = db.execute("SELECT * FROM tickets WHERE product=? AND external_id=?",
                     (pid, ticket.external_id)).fetchone()
    if row["payload"] != payload:
        raise HTTPException(409, "Identificador já utilizado com outro conteúdo.")
    return dict(id=row["id"], priority=PRIORITIES[row["level"]], state=STATES[row["state"]],
                duplicate=not cur.rowcount)


@app.post("/api/v1/tickets", status_code=201)
def ingest(ticket: Ticket, response: Response, key=Depends(token)):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        product = db.execute("SELECT id FROM products WHERE digest=?", (digest(key),)).fetchone()
        if not product:
            raise HTTPException(401, "Chave de integração inválida.")
        result = save(db, product["id"], ticket)
        if result["duplicate"]:
            response.status_code = 200
        return result


@app.post("/api/manual/{pid}", dependencies=private, status_code=201)
def manual(pid: int, ticket: Ticket):
    with database() as db:
        if not db.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone():
            raise HTTPException(404, "Software não encontrado.")
        return save(db, pid, ticket)


@app.get("/api/queue", dependencies=private)
def queue():
    with database() as db:
        db.execute("BEGIN")
        products = [dict(r) for r in db.execute("""SELECT id,name,digest IS NOT NULL AS active
                                                   FROM products ORDER BY id""")]
        tickets = []
        for row in db.execute("SELECT * FROM tickets ORDER BY level, created DESC, id DESC"):
            payload = json.loads(row["payload"])
            analysis = json.loads(row["analysis"])
            tickets.append({k: row[k] for k in ("id","product","level","created","state","version","ai")}
                           | {k: payload[k] for k in ("external_id","title")}
                           | {k: analysis[k] for k in ("category","summary","uncertain")})
    return dict(products=products, tickets=tickets, priorities=PRIORITIES, states=STATES, ai=enabled())


@app.get("/api/tickets/{tid}", dependencies=private)
def detail(tid: int):
    with database() as db:
        db.execute("BEGIN")
        row = db.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "Chamado não encontrado.")
        events = [dict(r) for r in db.execute("SELECT created,note FROM events WHERE ticket=? ORDER BY rowid DESC", (tid,))]
    return dict(ticket=json.loads(row["payload"]), analysis=json.loads(row["analysis"]),
                version=row["version"], events=events, ai=row["ai"])


class Review(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    level: int = Field(ge=0, le=3)
    state: int = Field(ge=0, le=2)
    version: int = Field(ge=1)
    note: str = Field(default="", max_length=600)


@app.patch("/api/tickets/{tid}", dependencies=private)
def review(tid: int, change: Review):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "Chamado não encontrado.")
        if row["version"] != change.version:
            raise HTTPException(409, "O chamado mudou. Abra-o novamente.")
        if row["level"] != change.level and not change.note:
            raise HTTPException(422, "Informe o motivo da alteração de prioridade.")
        db.execute("UPDATE tickets SET level=?,state=?,version=version+1 WHERE id=?",
                   (change.level, change.state, tid))
        note = f"{PRIORITIES[change.level]} · {STATES[change.state]} — {change.note}".rstrip(" —")
        db.execute("INSERT INTO events VALUES(?,?,?)", (tid, int(time.time()), note))
    return {"version": change.version+1}


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
