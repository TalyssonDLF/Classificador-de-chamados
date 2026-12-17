"""Prazos corridos. Cada chamado conserva as regras vigentes na abertura."""
import json
import time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

POLICY = {0: (1, 4), 1: (4, 24), 2: (24, 72), 3: (48, 168)}
Hours = Annotated[int, Field(ge=1, le=8760)]


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1)
    warning: int = Field(ge=1, le=1440)
    targets: list[Annotated[list[Hours], Field(min_length=2, max_length=2)]] = Field(
        min_length=4, max_length=4)


def initialize(db, states):
    db.execute("""CREATE TABLE IF NOT EXISTS sla_rules(
        id INTEGER PRIMARY KEY, version INTEGER NOT NULL, settings TEXT NOT NULL)""")
    db.execute("""INSERT INTO sla_rules VALUES(1,1,?) ON CONFLICT(id) DO NOTHING""",
               (json.dumps(dict(warning=60, targets=list(POLICY.values()))),))
    db.execute("""CREATE TABLE IF NOT EXISTS sla_clock(
        ticket INTEGER PRIMARY KEY REFERENCES tickets(id), settings TEXT NOT NULL,
        started BIGINT NOT NULL, resolved BIGINT)""")
    # Migração de versões anteriores. Ignore setas digitadas em notas internas.
    db.execute("CREATE INDEX IF NOT EXISTS event_ticket ON events(ticket,created)")
    for row in db.execute("""SELECT id,created,state FROM tickets WHERE NOT EXISTS
                            (SELECT 1 FROM sla_clock WHERE ticket=tickets.id)"""):
        started, resolved = row["created"], None
        for event in db.execute("SELECT created,note FROM events WHERE ticket=? ORDER BY created," +
                                ("id" if db.postgres else "rowid"), (row["id"],)):
            transition = event["note"].split(" · ", 1)[0].split(" → ")
            if len(transition) != 2 or transition[0] not in states:
                continue
            if transition[1] == states[2]:
                resolved = event["created"]
            elif transition[0] in (states[2], states[5]) and transition[1] == states[1]:
                started, resolved = event["created"], None
        start(db, row["id"], started, resolved if row["state"] in (2, 5) else None)


def start(db, tid, started, resolved=None):
    db.execute("""INSERT INTO sla_clock(ticket,settings,started,resolved)
                  SELECT ?,settings,?,? FROM sla_rules WHERE id=1 ON CONFLICT(ticket) DO NOTHING""",
               (tid, started, resolved))


def calculate(created, level, first_response=None, resolved=None, now=None, *,
              settings=None, started=None, linked=True):
    now = int(time.time()) if now is None else now
    settings = settings or dict(targets=POLICY, warning=60)
    response, resolution = settings["targets"][level]
    response_due = created + response * 3600
    resolution_due = (created if started is None else started) + resolution * 3600

    def status(due, finished):
        if finished is not None:
            return "met" if finished <= due else "breached"
        if now > due:
            return "breached"
        return "warning" if due - now <= settings["warning"] * 60 else "on_track"

    reply = status(response_due, first_response) if linked else "na"
    if resolved is not None and linked and first_response is None:
        reply = "missing"
    result = status(resolution_due, resolved)
    pending = [(resolution_due, result)] if resolved is None else []
    if pending and linked and first_response is None:
        pending.append((response_due, reply))
    due, overall = min(pending) if pending else (
        resolution_due, "breached" if {reply, result} & {"missing", "breached"} else "met")
    return dict(response_due=response_due, resolution_due=resolution_due,
                response_status=reply, resolution_status=result, response_at=first_response,
                resolved_at=resolved, status=overall, next_due=due,
                escalated=bool(pending and overall == "breached"))
