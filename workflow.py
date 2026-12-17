"""Atendimento, histórico e conversa acessível à integração de origem."""
import json
import time
from datetime import date
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from accounts import digest
from analysis_engine import PRIORITIES, STATES
from storage import database

# IDs 0, 1 e 2 preservam o significado dos registros anteriores.
STEPS = {
    0: [0, 1, 3, 4, 2],
    1: [1, 0, 3, 4, 2],
    3: [3, 1, 4, 2],
    4: [4, 1, 3, 2],
    2: [2, 5, 1],
    5: [5, 1],
}


class Review(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    level: int = Field(ge=0, le=3)
    state: int = Field(ge=0, le=5)
    version: int = Field(ge=1)
    note: str = Field(default="", max_length=1200)
    reply: str = Field(default="", max_length=4000)
    owner: int | None = Field(default=None, ge=1)
    category: Literal["Acesso", "Cobrança", "Erro", "Solicitação"] | None = None
    followup: str = Field(default="", max_length=10)


class Feedback(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    external_id: str = Field(min_length=1, max_length=100)
    version: int = Field(ge=1)
    action: Literal["reply", "confirm", "reopen"]
    message: str = Field(default="", max_length=4000)


def thread(db, tid):
    return [dict(r) for r in db.execute("""SELECT created,sender,body FROM messages
                                         WHERE ticket=? ORDER BY id""", (tid,))]


def update(db, row, version, state, level, note, body="", sender="team"):
    if row["version"] != version:
        raise HTTPException(409, "O chamado mudou. Atualize antes de continuar.")
    if state not in STEPS[row["state"]]:
        raise HTTPException(422, "Transição inválida. Verifique a etapa atual.")
    tid = row["id"]
    now = int(time.time())
    db.execute("UPDATE tickets SET level=?,state=?,version=version+1 WHERE id=?", (level,state,tid))
    if state == 2 and row["state"] != 2:
        db.execute("UPDATE sla_clock SET resolved=? WHERE ticket=?", (now, tid))
    elif row["state"] in (2, 5) and state == 1:
        db.execute("UPDATE sla_clock SET started=?,resolved=NULL WHERE ticket=?", (now, tid))
    if body:
        db.execute("INSERT INTO messages(ticket,created,sender,body) VALUES(?,?,?,?)",
                   (tid,now,sender,body))
    history = f'{STATES[row["state"]]} → {STATES[state]}' if row["state"]!=state else STATES[state]
    db.execute("INSERT INTO events(ticket,created,note) VALUES(?,?,?)",
               (tid,now,history+" · "+note))
    return {"version":version+1, "state":STATES[state]}


def revise(tid, change, user):
    with database() as db:
        db.begin(write=True)
        row = db.locked("SELECT * FROM tickets WHERE id=?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "Chamado não encontrado.")
        if row["version"]!=change.version:
            raise HTTPException(409,"O chamado mudou. Abra-o novamente.")
        if row["level"] != change.level and not change.note:
            raise HTTPException(422,"Informe o motivo da alteração de prioridade na nota interna.")
        previous = db.execute("SELECT * FROM tracking WHERE ticket=?", (tid,)).fetchone()
        owner = previous["owner"] if previous else None
        due = previous["followup"] if previous else ""
        if "owner" in change.model_fields_set:
            owner = change.owner
        if "followup" in change.model_fields_set:
            due = change.followup
        if change.state in (2,5):
            due = ""
        if due:
            try:
                due = date.fromisoformat(due).isoformat()
            except ValueError:
                raise HTTPException(422,"Data de acompanhamento inválida.")
        assignee = "Sem responsável"
        if owner:
            person = db.execute("""SELECT name FROM accounts WHERE id=? AND enabled=1
                                  AND secret IS NOT NULL AND role!='viewer'""", (owner,)).fetchone()
            if not person:
                raise HTTPException(422,"Selecione um responsável ativo.")
            assignee = person["name"]
        if change.reply and not db.execute("SELECT 1 FROM receipts WHERE ticket=?", (tid,)).fetchone():
            raise HTTPException(422,"Chamado manual. Registre o contato em uma nota interna.")
        if change.reply and row["state"]==5 and change.state==5:
            raise HTTPException(422,"Reabra o chamado para responder.")
        note = f"{user['name']} ({user['email']}) · {PRIORITIES[change.level]} · {assignee}"
        if change.category:
            previous_review = db.execute("SELECT category FROM category_reviews WHERE ticket=?",
                                         (tid,)).fetchone()
            original = json.loads(row["analysis"])["category"]
            before = previous_review["category"] if previous_review else original
            if not previous_review or before != change.category:
                note += (" · Categoria confirmada · " + before if before == change.category else
                         f" · Categoria alterada de {before} para {change.category}")
                db.execute("""INSERT INTO category_reviews(ticket,category,reviewer,reviewed)
                              VALUES(?,?,?,?) ON CONFLICT(ticket) DO UPDATE SET
                              category=excluded.category,reviewer=excluded.reviewer,
                              reviewed=excluded.reviewed""",
                           (tid, change.category, user["id"], int(time.time())))
        if due:
            note += " · Retorno em "+date.fromisoformat(due).strftime("%d/%m/%Y")
        if change.reply:
            note += " · Resposta publicada"
        if change.note:
            note += " — "+change.note
        result = update(db,row,change.version,change.state,change.level,note,change.reply)
        db.execute("""INSERT INTO tracking(ticket,owner,followup) VALUES(?,?,?)
                    ON CONFLICT(ticket) DO UPDATE SET owner=excluded.owner,followup=excluded.followup""",
                   (tid,owner,due))
        return result


def conversation(key, external_id, feedback=None):
    with database() as db:
        db.begin(write=bool(feedback))
        product = db.execute("SELECT id FROM products WHERE digest=?", (digest(key),)).fetchone()
        if not product:
            raise HTTPException(401,"Chave de integração inválida.")
        query = """SELECT t.* FROM tickets t JOIN receipts r ON r.ticket=t.id
                   WHERE t.product=? AND t.external_id=?"""
        row = (db.locked if feedback else db.execute)(query,(product["id"],external_id)).fetchone()
        if not row:
            raise HTTPException(404,"Protocolo não encontrado.")
        state, version = row["state"], row["version"]
        if feedback:
            action = feedback.action
            if action=="confirm" and state==2:
                target, text = 5, "Solução confirmada pelo solicitante."
            elif action=="reopen" and state in (2,5):
                target, text = 1, feedback.message
            elif action=="reply" and state not in (2,5):
                target, text = (1 if state in (3,4) else state), feedback.message
            else:
                raise HTTPException(409,"Ação indisponível. Atualize o chamado.")
            if not text:
                raise HTTPException(422,"Escreva uma mensagem.")
            result = update(db,row,feedback.version,target,row["level"],"Retorno do solicitante",
                            text,"requester")
            state,version = target,result["version"]
        return dict(external_id=external_id,state=STATES[state],state_id=state,version=version,
                    priority=PRIORITIES[row["level"]],messages=thread(db,row["id"]))
