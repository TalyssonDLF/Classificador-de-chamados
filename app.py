"""API e painel de triagem de instância única."""
import asyncio
import hmac
import json
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from storage import database
from workflow import Feedback, Review, STEPS, conversation, revise, thread
from accounts import admin, current, digest, editor, router, team
from analysis_engine import PRIORITIES, STATES, Ticket, analyze, generate
from ticket_insights import similar_tickets
import sla

WEB = Path(__file__).parent / "web"


def setup():
    if len(os.getenv("ADMIN_TOKEN", "").strip()) < 24:
        raise RuntimeError("Defina ADMIN_TOKEN com pelo menos 24 caracteres.")
    with database() as db:
        db.initialize()
        sla.initialize(db, STATES)


def enabled():
    return bool(os.getenv("AI_BASE_URL") and os.getenv("AI_MODEL"))


def process_one():
    with database() as db:
        db.begin(write=True)
        row = db.locked("""SELECT * FROM tickets WHERE ai='pending' AND retry_at<=?
                            ORDER BY level,id LIMIT 1""", (int(time.time()),)).fetchone()
        if not row:
            return False
        lease = int(time.time()) + 90
        db.execute("UPDATE tickets SET retry_at=? WHERE id=?", (lease, row["id"]))
    try:
        reading = generate(Ticket.model_validate_json(row["payload"]))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        logging.warning("Resposta de IA indisponível para chamado %d", row["id"])
        with database() as db:
            db.execute("""UPDATE tickets SET attempts=attempts+1, ai=?,retry_at=?
                       WHERE id=? AND ai='pending' AND retry_at=?""",
                       ("failed" if row["attempts"] >= 2 else "pending",
                        int(time.time()) + 30, row["id"], lease))
    else:
        analysis = json.loads(row["analysis"])
        analysis.update(reading.model_dump())
        with database() as db:
            db.execute("""UPDATE tickets SET analysis=?, ai='ready'
                       WHERE id=? AND ai='pending' AND retry_at=?""",
                       (json.dumps(analysis), row["id"], lease))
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
app.include_router(router)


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


private = [Depends(admin)]


@app.post("/api/triage/preview", dependencies=private)
def preview(ticket: Ticket):
    """Simulação local sem inserir um chamado ou chamar serviços externos."""
    return analyze(ticket)


class Product(BaseModel):
    name: str = Field(min_length=2, max_length=48, pattern=r"^\S.*$")
    model_config = ConfigDict(str_strip_whitespace=True)


@app.post("/api/products", dependencies=private, status_code=201)
def add_product(product: Product):
    key = secrets.token_urlsafe(32)
    with database() as db:
        row = db.execute("""INSERT INTO products(name,digest) VALUES(?,?)
                            ON CONFLICT DO NOTHING RETURNING id""",
                         (product.name, digest(key))).fetchone()
        if not row:
            raise HTTPException(409, "Este software já existe.")
    return {"id": row["id"], "key": key}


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
    if cur.rowcount:
        sla.start(db, row["id"], row["created"])
    if row["payload"] != payload:
        raise HTTPException(409, "Identificador já utilizado com outro conteúdo.")
    return dict(id=row["id"], priority=PRIORITIES[row["level"]], state=STATES[row["state"]],
                duplicate=not cur.rowcount)


@app.post("/api/portal", dependencies=private)
def open_portal():
    """Autoriza envio e acompanhamento no portal de testes por uma hora."""
    with database() as db:
        row = db.execute("SELECT digest FROM products WHERE name=?", ("Portal de testes",)).fetchone()
    if not row or not row["digest"]:
        raise HTTPException(409, "Ative a integração Portal de testes antes de continuar.")
    token = str(int(time.time()) + 3600) + "." + secrets.token_hex(12)
    signature = hmac.digest(bytes.fromhex(row["digest"]), ("portal:"+token).encode(), "sha256")
    return {"access": token + "." + signature.hex()}


@app.get("/api/v1/check")
def check(key=Depends(token)):
    with database() as db:
        product = db.execute("SELECT name FROM products WHERE digest=?", (digest(key),)).fetchone()
        if not product:
            raise HTTPException(401, "Chave de integração inválida.")
        return {"product":product["name"],"valid":True}


@app.post("/api/v1/tickets", status_code=201)
def ingest(ticket: Ticket, response: Response, key=Depends(token)):
    with database() as db:
        db.begin(write=True)
        product = db.locked("SELECT id FROM products WHERE digest=?", (digest(key),)).fetchone()
        if not product:
            raise HTTPException(401, "Chave de integração inválida.")
        result = save(db, product["id"], ticket)
        db.execute("""INSERT INTO receipts VALUES(?,?) ON CONFLICT(ticket)
                      DO UPDATE SET received=excluded.received""", (result["id"], int(time.time())))
        if result["duplicate"]:
            response.status_code = 200
        return result


@app.post("/api/manual/{pid}", dependencies=[Depends(editor)], status_code=201)
def manual(pid: int, ticket: Ticket):
    with database() as db:
        if not db.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone():
            raise HTTPException(404, "Software não encontrado.")
        return save(db, pid, ticket)


@app.get("/api/queue")
def queue(user=Depends(current)):
    with database() as db:
        db.begin()
        products = [dict(r) for r in db.execute("""SELECT id,name,digest IS NOT NULL AS active
                                                   FROM products ORDER BY id""")]
        members = team(db) if user["role"]=="admin" else []
        if user["role"]=="admin":
            stats = {r["product"]:dict(r) for r in db.execute("""SELECT t.product,COUNT(*) AS total,
                      MAX(r.received) AS latest FROM receipts r JOIN tickets t ON r.ticket=t.id
                      GROUP BY t.product""")}
            for product in products:
                product.update(stats.get(product["id"], {"total":0,"latest":None}))
        response_times = {r["ticket"]: r["first_at"] for r in db.execute(
            "SELECT ticket,MIN(created) AS first_at FROM messages WHERE sender='team' GROUP BY ticket")}
        policy = db.execute("SELECT * FROM sla_rules WHERE id=1").fetchone()
        settings = json.loads(policy["settings"])
        now = int(time.time())
        tickets = []
        agents = [dict(r) for r in db.execute("""SELECT id,name FROM accounts WHERE enabled=1
                  AND secret IS NOT NULL AND role!='viewer' ORDER BY name""")]
        for row in db.execute("""SELECT t.*,cr.category AS reviewed_category,c.started,c.resolved,c.settings,tr.owner,tr.followup,r.ticket AS linked,
              (SELECT m.sender FROM messages m WHERE m.ticket=t.id ORDER BY m.id DESC LIMIT 1) AS last_sender
              FROM tickets t LEFT JOIN category_reviews cr ON cr.ticket=t.id
              LEFT JOIN sla_clock c ON c.ticket=t.id LEFT JOIN tracking tr ON tr.ticket=t.id LEFT JOIN receipts r ON r.ticket=t.id
              ORDER BY t.level,t.created DESC,t.id DESC"""):
            payload = json.loads(row["payload"])
            analysis = json.loads(row["analysis"])
            tickets.append({k: row[k] for k in ("id","product","level","created","state","version","ai","owner","followup","linked","last_sender")}
                           | {k: payload[k] for k in ("external_id","title")}
                           | {"category": row["reviewed_category"] or analysis["category"],
                              "suggested": analysis["category"], "summary": analysis["summary"],
                              "reviewed": row["reviewed_category"] is not None,
                              "uncertain": analysis["uncertain"] and not row["reviewed_category"]}
                           | {"sla": sla.calculate(row["created"], row["level"],
                                response_times.get(row["id"]), row["resolved"], now,
                                settings=json.loads(row["settings"]) if row["settings"] else settings,
                                started=row["started"], linked=bool(row["linked"]))})
    return dict(user=user, agents=agents, steps=STEPS, members=members, products=products, tickets=tickets, priorities=PRIORITIES, states=STATES, ai=enabled(), sla_policy=dict(enumerate(settings["targets"])),
                sla_rules=dict(settings, version=policy["version"]))


@app.put("/api/sla", dependencies=[Depends(admin)])
def configure_sla(rules: sla.Rules):
    if any(a > b for a, b in rules.targets):
        raise HTTPException(422, "A primeira resposta não pode ter prazo maior que a resolução.")
    with database() as db:
        db.begin(write=True)
        result = db.execute("""UPDATE sla_rules SET version=version+1,settings=?
                             WHERE id=1 AND version=?""",
                            (rules.model_dump_json(exclude={"version"}), rules.version))
        if not result.rowcount:
            raise HTTPException(409, "Regras alteradas. Atualize a fila e abra novamente.")
    return {"version": rules.version + 1}


@app.get("/api/tickets/{tid}", dependencies=[Depends(current)])
def detail(tid: int):
    with database() as db:
        db.begin()
        row = db.execute("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "Chamado não encontrado.")
        messages = thread(db,tid)
        events = [dict(r) for r in db.execute("SELECT created,note FROM events WHERE ticket=? ORDER BY " + ("id" if db.postgres else "rowid") + " DESC", (tid,))]
    return dict(ticket=json.loads(row["payload"]), analysis=json.loads(row["analysis"]),
                version=row["version"], events=events, messages=messages, ai=row["ai"])


@app.get("/api/tickets/{tid}/similar")
def related_tickets(tid: int, user=Depends(current)):
    """Sugere ocorrências semelhantes, com limite de leitura para proteger o serviço."""
    with database() as db:
        target = db.execute("SELECT id,payload FROM tickets WHERE id=?", (tid,)).fetchone()
        if not target:
            raise HTTPException(404, "Chamado não encontrado.")
        # Busca os 500 registros mais recentes para manter o custo previsível.
        rows = db.execute("SELECT id,payload,state FROM tickets ORDER BY created DESC,id DESC LIMIT 500")
        candidates = []
        for row in rows:
            payload = json.loads(row["payload"])
            candidates.append({"id": row["id"], "state": STATES[row["state"]],
                               "title": payload["title"], "description": payload["description"]})
        payload = json.loads(target["payload"])
        source = {"id": target["id"], "title": payload["title"],
                  "description": payload["description"]}
    return {"ticket_id": tid, "similar": similar_tickets(source, candidates)}


@app.patch("/api/tickets/{tid}")
def review(tid: int, change: Review, user=Depends(editor)):
    return revise(tid,change,user)


@app.get("/api/v1/conversation")
def get_conversation(external_id: str, key=Depends(token)):
    return conversation(key,external_id)


@app.post("/api/v1/conversation")
def reply(feedback: Feedback, key=Depends(token)):
    return conversation(key,feedback.external_id,feedback)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
