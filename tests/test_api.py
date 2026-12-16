import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app import app, database, process_one
from analysis_engine import Ticket, analyze, generate


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, DB_PATH=tmp.name+"/db", DATABASE_URL="", ADMIN_TOKEN="test"*10,
                         AI_BASE_URL="", AI_MODEL="")
        env.start()
        self.addCleanup(env.stop)
        self.client = self.enterContext(TestClient(app))
        self.admin = {"Authorization": "Bearer "+"test"*10}
        self.key = self.product("Sistema A")
        self.payload = dict(title="Falha no login", description="Ninguém consegue entrar.",
                            external_id="abc", impact="all", blocked=True)

    def product(self, name):
        r = self.client.post("/api/products", headers=self.admin, json={"name": name})
        self.assertEqual(r.status_code, 201)
        return {"Authorization": "Bearer "+r.json()["key"]}

    def post(self, key=None, **changes):
        return self.client.post("/api/v1/tickets", headers=key or self.key,
                                json=self.payload | changes)

    def test_auth(self):
        self.assertEqual(self.post(self.admin).status_code, 401)
        for url in ("/api/queue", "/api/tickets/1"):
            self.assertEqual(self.client.get(url, headers=self.key).status_code, 401)
        self.assertEqual(self.client.get("/api/queue").status_code, 401)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_validation(self):
        for patch_data in [dict(description="   "), dict(impact="invalid"), dict(product=2),
                           dict(blocked="no"), dict(title="x"*161)]:
            self.assertEqual(self.post(**patch_data).status_code, 422)

    def test_isolation_and_replay(self):
        first = self.post()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()["priority"], "Imediata")
        self.assertTrue(self.post().json()["duplicate"])
        self.assertEqual(self.post(title="Outro").status_code, 409)
        self.assertEqual(self.post(self.product("Sistema B")).status_code, 201)
        queue = self.client.get("/api/queue", headers=self.admin).json()
        self.assertEqual(len(queue["tickets"]), 2)
        self.assertNotIn("digest", queue["products"][0])

    def test_race(self):
        with ThreadPoolExecutor(4) as pool:
            codes = list(pool.map(lambda _: self.post().status_code, range(5)))
        self.assertEqual(sorted(codes), [200, 200, 200, 200, 201])

    def test_key_rotation(self):
        url = "/api/products/1/key"
        new = self.client.post(url, headers=self.admin).json()["key"]
        self.assertEqual(self.post().status_code, 401)
        auth = {"Authorization": "Bearer "+new}
        self.assertEqual(self.post(auth).status_code, 201)
        self.client.post(url+"?revoke=true", headers=self.admin)
        self.assertEqual(self.post(auth).status_code, 401)

    def test_review(self):
        self.post()
        url = "/api/tickets/1"
        change = dict(level=1, state=1, version=1)
        self.assertEqual(self.client.patch(url, headers=self.admin, json=change).status_code, 422)
        change["note"] = "Existe alternativa"
        self.assertEqual(self.client.patch(url, headers=self.admin, json=change).status_code, 200)
        self.assertEqual(self.client.patch(url, headers=self.admin, json=change).status_code, 409)
        detail = self.client.get(url, headers=self.admin).json()
        self.assertEqual(len(detail["events"]), 1)
        self.assertEqual(detail["analysis"]["level"], 0)
        self.assertEqual(self.post().json()["state"], "Em andamento")

    def test_policy(self):
        for extra, expected in [({"workaround":True},1), ({"risk":"security"},0),
                                ({"blocked":False,"kind":"improvement"},2),
                                ({"blocked":False,"kind":"cosmetic"},3)]:
            self.assertEqual(analyze(Ticket(**(self.payload | extra)))["level"], expected)

    def test_extractive(self):
        desc = "Boa tarde pessoal. O login falha desde ontem. Preciso de ajuda com login. Obrigado equipe."
        result = analyze(Ticket(**(self.payload | {"description":desc})))
        self.assertIn("login", result["summary"])
        self.assertLess(len(result["summary"]), len(desc))

    @patch.dict(os.environ, AI_MODEL="fake", AI_BASE_URL="https://example.invalid/v1")
    @patch("analysis_engine.httpx.post")
    def test_provider(self, post):
        post.return_value.json.return_value = {"choices":[{"message":{"content":
            '{"summary":"Acesso bloqueado","explanation":"Conferir autenticação."}'}}]}
        self.post()
        self.assertTrue(process_one())
        self.assertFalse(process_one())
        detail = self.client.get("/api/tickets/1", headers=self.admin).json()
        self.assertEqual(detail["ai"], "ready")
        self.assertEqual(detail["analysis"]["summary"], "Acesso bloqueado")
        self.assertNotIn("external_id", post.call_args.kwargs["json"]["messages"][1]["content"])
        post.return_value.json.return_value["choices"][0]["message"]["content"] = "{}"
        with self.assertRaises(ValueError):
            generate(Ticket(**self.payload))

    @patch.dict(os.environ, AI_MODEL="fake", AI_BASE_URL="https://example.invalid/v1")
    @patch("app.generate", side_effect=httpx.ReadTimeout("offline"))
    def test_unavailable(self, mock):
        self.post()
        for _ in range(3):
            with database() as db:
                db.execute("UPDATE tickets SET retry_at=0")
            self.assertTrue(process_one())
        self.assertFalse(process_one())
        detail = self.client.get("/api/tickets/1", headers=self.admin).json()
        self.assertEqual(detail["ai"], "failed")
        self.assertEqual(detail["analysis"]["summary"], self.payload["description"])
