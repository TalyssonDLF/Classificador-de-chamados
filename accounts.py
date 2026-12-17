"""Contas por convite e sessões revogáveis."""
import hashlib
import os
import re
import secrets
import time
from collections import deque
from threading import Lock, Semaphore
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from storage import database

router = APIRouter(prefix="/api")
COOKIE = "nexo_session"
TTL = 12 * 3600
attempts = {}
guard = Lock()
capacity = Semaphore(2)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def protect(request: Request):
    if request.headers.get("X-Nexo") != "panel":
        raise HTTPException(403, "Origem não autorizada.")


def now():
    return int(time.time())


def slow_hash(password, salt):
    with capacity:
        return hashlib.scrypt(password.encode(), salt=salt.encode(), n=32768, r=8, p=3,
                              maxmem=64*1024*1024, dklen=32).hex()


def encode(password):
    salt = secrets.token_hex(16)
    return salt + "." + slow_hash(password, salt)


def limit(request, account):
    address = request.client.host if request.client else "local"
    with guard:
        t = time.monotonic()
        for key in list(attempts):
            if attempts[key][-1] < t-300:
                del attempts[key]
        for key, max_count in (("ip:"+address, 60), ("user:"+digest(account), 10)):
            window = attempts.setdefault(key, deque())
            while window and window[0] < t-300:
                window.popleft()
            if len(window) >= max_count:
                raise HTTPException(429, "Muitas tentativas. Tente novamente em cinco minutos.")
            window.append(t)


def current(request: Request):
    sid = request.cookies.get(COOKIE)
    if not sid:
        raise HTTPException(401, "Entre para acessar o painel.")
    protect(request)
    with database() as db:
        row = db.execute("""SELECT a.id,a.name,a.email,a.role FROM accounts a JOIN sessions s
                          ON s.account_id=a.id WHERE s.digest=? AND s.expires>? AND a.enabled=1""",
                         (digest(sid), now())).fetchone()
    if not row:
        raise HTTPException(401, "Sua sessão terminou. Entre novamente.")
    return dict(row)


def admin(user=Depends(current)):
    if user["role"] != "admin":
        raise HTTPException(403, "Acesso exclusivo do administrador.")
    return user


def editor(user=Depends(current)):
    if user["role"] == "viewer":
        raise HTTPException(403, "Seu perfil permite apenas consulta.")
    return user


def issue(db, response, uid):
    sid = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
    db.execute("""DELETE FROM sessions WHERE account_id=? AND digest NOT IN (
                  SELECT digest FROM sessions WHERE account_id=?
                  ORDER BY expires DESC,digest DESC LIMIT 4)""", (uid,uid))
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(sid), uid, now()+TTL))
    response.set_cookie(COOKIE, sid, httponly=True, secure=bool(os.getenv("RENDER") or
                        os.getenv("DATABASE_URL") and not os.getenv("TEST_PG_URL")),
                        samesite="strict", max_age=TTL)
    return {"ok": True}


def email_of(value):
    value = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise HTTPException(422, "Informe um e-mail válido.")
    return value


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Activation(Credentials):
    code: str = Field(min_length=1, max_length=200)
    name: str = Field(default="", max_length=60)


class Invite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=60)
    email: str = Field(max_length=254)
    role: Literal["editor","viewer"]


@router.get("/auth/status")
def status():
    with database() as db:
        return {"setup": not bool(db.execute("SELECT 1 FROM accounts WHERE role='admin'").fetchone())}


@router.post("/auth/activate", dependencies=[Depends(protect)])
def activate(item: Activation, request: Request, response: Response):
    email = email_of(item.email)
    limit(request, email)
    if len(item.password.strip()) < 12:
        raise HTTPException(422, "Use uma senha de pelo menos 12 caracteres.")
    with database() as db:
        db.begin(write=True)
        if secrets.compare_digest(item.code.encode(), os.environ["ADMIN_TOKEN"].encode()):
            if len(item.name.strip()) < 2:
                raise HTTPException(422, "Informe seu nome.")
            row = db.execute("""INSERT INTO accounts(name,email,role,secret,enabled)
                            VALUES(?,?,'admin',?,1) ON CONFLICT DO NOTHING RETURNING id""",
                             (item.name.strip(), email, encode(item.password))).fetchone()
        else:
            row = db.locked("""SELECT id FROM accounts WHERE email=? AND invitation=?
                               AND deadline>? AND enabled=1""",
                            (email, digest(item.code), now())).fetchone()
            if row:
                db.execute("""UPDATE accounts SET secret=?,invitation=NULL,deadline=NULL
                              WHERE id=?""", (encode(item.password), row["id"]))
        if not row:
            raise HTTPException(400, "Código inválido, expirado ou já utilizado. Confira o e-mail.")
        return issue(db, response, row["id"])


@router.post("/auth/login", dependencies=[Depends(protect)])
def login(item: Credentials, request: Request, response: Response):
    email = email_of(item.email)
    limit(request, email)
    with database() as db:
        db.begin(write=True)
        row = db.locked("SELECT id,secret FROM accounts WHERE email=? AND enabled=1", (email,)).fetchone()
        saved = row["secret"] if row and row["secret"] else "0"*32+"."+"0"*64
        salt, expected = saved.split(".")
        if not secrets.compare_digest(slow_hash(item.password, salt), expected) or not row:
            raise HTTPException(401, "E-mail ou senha incorretos.")
        return issue(db, response, row["id"])


@router.post("/auth/logout", dependencies=[Depends(protect)])
def logout(request: Request, response: Response):
    with database() as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies.get(COOKIE,"")),))
    response.delete_cookie(COOKIE)
    return {"ok": True}


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


@router.post("/auth/password")
def change_password(item: PasswordChange, request: Request, response: Response, user=Depends(current)):
    limit(request, user["email"])
    if len(item.new_password.strip()) < 12 or item.current_password == item.new_password:
        raise HTTPException(422, "Use uma senha diferente com pelo menos 12 caracteres.")
    with database() as db:
        db.begin(write=True)
        row = db.locked("SELECT secret FROM accounts WHERE id=? AND enabled=1", (user["id"],)).fetchone()
        if not row or not row["secret"]:
            raise HTTPException(401, "Entre novamente.")
        salt, expected = row["secret"].split(".")
        if not secrets.compare_digest(slow_hash(item.current_password, salt), expected):
            raise HTTPException(403, "Senha atual incorreta.")
        db.execute("UPDATE accounts SET secret=?,invitation=NULL,deadline=NULL WHERE id=?",
                   (encode(item.new_password), user["id"]))
        db.execute("DELETE FROM sessions WHERE account_id=?", (user["id"],))
        return issue(db, response, user["id"])


@router.post("/auth/logout-all")
def logout_all(response: Response, user=Depends(current)):
    with database() as db:
        db.execute("DELETE FROM sessions WHERE account_id=?", (user["id"],))
    response.delete_cookie(COOKIE)
    return {"ok":True}


def team(db):
    rows = db.execute("""SELECT id,name,email,role,enabled,deadline,secret IS NOT NULL AS activated
                         FROM accounts ORDER BY id""")
    return [dict(r) for r in rows]


@router.post("/accounts", dependencies=[Depends(admin)])
def invite(item: Invite):
    code = secrets.token_urlsafe(32)
    with database() as db:
        row = db.execute("""INSERT INTO accounts(name,email,role,enabled,invitation,deadline)
                          VALUES(?,?,?,1,?,?) ON CONFLICT DO NOTHING RETURNING id""",
                         (item.name,email_of(item.email),item.role,digest(code),now()+86400)).fetchone()
        if not row:
            raise HTTPException(409, "Este e-mail já foi cadastrado.")
    return {"code":code,"id":row["id"]}


@router.post("/accounts/{uid}/{operation}", dependencies=[Depends(admin)])
def manage(uid: int, operation: Literal["disable","reset","viewer","editor"]):
    with database() as db:
        db.begin(write=True)
        row = db.locked("SELECT id FROM accounts WHERE id=? AND role!='admin'", (uid,)).fetchone()
        if not row:
            raise HTTPException(404,"Conta indisponível.")
        db.execute("DELETE FROM sessions WHERE account_id=?", (uid,))
        if operation == "reset":
            code = secrets.token_urlsafe(32)
            db.execute("""UPDATE accounts SET enabled=1,secret=NULL,invitation=?,deadline=?
                          WHERE id=?""", (digest(code),now()+86400,uid))
            return {"code":code}
        if operation == "disable":
            db.execute("""UPDATE accounts SET enabled=0,secret=NULL,invitation=NULL,
                          deadline=NULL WHERE id=?""", (uid,))
        else:
            db.execute("UPDATE accounts SET role=? WHERE id=?", (operation,uid))
    return {"ok":True}
