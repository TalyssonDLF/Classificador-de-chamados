"""Teste manual da integração com protocolo fixo para evitar duplicatas."""
import hashlib
import hmac
import secrets
import time

from fastapi.testclient import TestClient
from server import KEY, app

if __name__ == "__main__":
    token = str(int(time.time())+60)+"."+secrets.token_hex(12)
    signature = hmac.digest(hashlib.sha256(KEY.encode()).digest(), ("portal:"+token).encode(), "sha256").hex()
    with TestClient(app) as client:
        result = client.post("/send",headers={"Authorization":"Bearer "+token+"."+signature},
                             json={"external_id":"TESTE-A823DF1800C1",
                                   "title":"Teste de conexão do portal",
                                   "description":"Teste fictício. Gostaria de filtrar relatórios por filial.",
                                   "impact":"one","kind":"improvement","blocked":False,"workaround":True})
        result.raise_for_status()
        print("Teste do portal",result.json(),flush=True)
