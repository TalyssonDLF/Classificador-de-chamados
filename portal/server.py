"""Portal independente. A chave de envio nunca é entregue ao navegador."""
import hashlib
import hmac
import os
import re
import time
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
NEXO = "https://nexo-chamados-dlf.onrender.com"
KEY = os.environ["SOFTWARE_KEY"]
if len(KEY) < 32:
    raise RuntimeError("Configure SOFTWARE_KEY")


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    external_id: str = Field(pattern="^TESTE-[A-F0-9]{12}$")
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=5, max_length=3000)
    impact: Literal["one", "group", "all", "unknown"]
    kind: Literal["incident", "improvement", "cosmetic", "unknown"]
    blocked: bool | None
    workaround: bool | None


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers.update({
        "Cache-Control":"no-store", "Referrer-Policy":"no-referrer",
        "Content-Security-Policy":"default-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
        "X-Content-Type-Options":"nosniff"})
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exception):
    return JSONResponse({"detail":"Confira o título e a descrição do chamado."}, 422)


@app.get("/healthz")
def health():
    return {"status":"ok"}


def verify(authorization):
    match = re.fullmatch(r"Bearer (\d{10}\.[0-9a-f]{24})\.([0-9a-f]{64})", authorization)
    if match:
        body, signature = match.groups()
        secret = hashlib.sha256(KEY.encode()).digest()
        expected = hmac.digest(secret, ("portal:"+body).encode(), "sha256").hex()
        if hmac.compare_digest(expected, signature) and int(body[:10]) > time.time():
            return
    raise HTTPException(401,"Acesso expirado. Abra o portal novamente pelo Nexo.")


@app.post("/send")
def send(form: Form, authorization: str = Header("")):
    verify(authorization)
    try:
        result = httpx.post(NEXO+"/api/v1/tickets", json=form.model_dump(),
                            headers={"Authorization":"Bearer "+KEY},timeout=90)
        if result.status_code == 409:
            raise HTTPException(409,"Este protocolo já foi usado. Inicie outro chamado.")
        if result.status_code == 401:
            raise HTTPException(503,"A chave da integração precisa ser atualizada.")
        result.raise_for_status()
        data = result.json()
        return {"protocol":form.external_id,"priority":data["priority"],"state":data["state"],
                "duplicate":data["duplicate"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502,"O Nexo não confirmou o envio. Tente novamente com o mesmo formulário.")


class Followup(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True,str_strip_whitespace=True)
    external_id: str = Field(pattern="^TESTE-[A-F0-9]{12}$")
    action: Literal["read","reply","confirm","reopen"] = "read"
    version: int | None = Field(default=None, ge=1)
    message: str = Field(default="",max_length=4000)


@app.post("/followup")
def followup(item: Followup, authorization: str = Header("")):
    verify(authorization)
    url = NEXO+"/api/v1/conversation"
    headers = {"Authorization":"Bearer "+KEY}
    try:
        if item.action=="read":
            response = httpx.get(url,params={"external_id":item.external_id},headers=headers,timeout=60)
        else:
            response = httpx.post(url,json=item.model_dump(),headers=headers,timeout=60)
        if response.status_code in (404,409,422):
            raise HTTPException(response.status_code,response.json()["detail"])
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(502,"Não foi possível atualizar. Consulte o protocolo novamente.")


app.mount("/",StaticFiles(directory=Path(__file__).parent/"static",html=True))
