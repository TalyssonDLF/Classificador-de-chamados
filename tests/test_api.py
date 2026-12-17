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
        from accounts import attempts
        attempts.clear()
        env = patch.dict(os.environ, DB_PATH=tmp.name+"/db", DATABASE_URL="", ADMIN_TOKEN="test"*10,
                         AI_BASE_URL="", AI_MODEL="")
        env.start()
        self.addCleanup(env.stop)
        self.client = self.enterContext(TestClient(app))
        self.admin = {"X-Nexo":"panel"}
        response = self.client.post("/api/auth/activate", headers=self.admin, json=dict(
            code="test"*10, name="Admin", email="admin@example.org", password="Senha teste 12345"))
        self.assertEqual(response.status_code, 200)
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
        self.assertEqual(self.post({"Authorization":"Bearer "+"test"*10}).status_code, 401)
        for url in ("/api/queue", "/api/tickets/1"):
            self.assertEqual(self.client.get(url, headers=self.key).status_code, 403)
        self.assertEqual(self.client.get("/api/queue").status_code, 403)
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

    @patch.dict(os.environ, AI_MODEL="fake", AI_BASE_URL="https://example.invalid/v1")
    def test_expired_ai_attempt_cannot_overwrite_newer_result(self):
        self.post()
        def supersede(ticket):
            with database() as db:
                db.execute("UPDATE tickets SET retry_at=retry_at+1 WHERE id=1")
            return type("ReadingResult", (), {"model_dump": lambda self: {
                "summary": "Resposta antiga", "explanation": "Não deve ser gravada."}})()

        with patch("app.generate", side_effect=supersede):
            self.assertTrue(process_one())
        with database() as db:
            row = db.execute("SELECT ai,attempts,analysis FROM tickets WHERE id=1").fetchone()
        self.assertEqual(row["ai"], "pending")
        self.assertEqual(row["attempts"], 0)
        self.assertNotIn("Resposta antiga", row["analysis"])

    def test_invitation_and_revocation(self):
        h = self.admin
        c = self.client
        user = dict(name="Pessoa",email="user@example.org",role="viewer")
        invite = c.post("/api/accounts",headers=h,json=user).json()
        credentials = dict(email=user["email"],password="teste seguro 4321")
        payload = dict(**credentials,code=invite["code"])
        self.post()
        admin_cookie=c.cookies.get("nexo_session")
        self.assertEqual(c.post("/api/auth/activate",headers=h,json=payload).status_code,200)
        self.assertEqual(c.post("/api/auth/activate",headers=h,json=payload).status_code,400)
        session=c.cookies.get("nexo_session")
        queue = c.get("/api/queue",headers=h).json()
        self.assertEqual(queue["members"],[])
        self.assertEqual(c.post("/api/triage/preview",headers=h,json=self.payload).status_code,403)
        self.assertEqual(c.put("/api/sla",headers=h,json=queue["sla_rules"]).status_code,403)
        self.assertEqual(c.get("/api/tickets/1",headers=h).status_code,200)
        for path,body in [("products",{"name":"Novo"}),("accounts",user),("manual/1",self.payload)]:
            self.assertEqual(c.post("/api/"+path,headers=h,json=body).status_code,403)
        change=dict(level=0,state=1,version=1)
        self.assertEqual(c.patch("/api/tickets/1",headers=h,json=change).status_code,403)
        def manage(operation):
            c.cookies.clear()
            c.cookies.set("nexo_session",admin_cookie)
            result=c.post(f"/api/accounts/{invite['id']}/{operation}",headers=h)
            self.assertEqual(result.status_code,200)
            c.cookies.clear()
        manage("editor")
        c.cookies.set("nexo_session",session)
        self.assertEqual(c.get("/api/queue",headers=h).status_code,401)
        c.cookies.clear()
        self.assertEqual(c.post("/api/auth/login",headers=h,json=credentials).status_code,200)
        self.assertEqual(c.patch("/api/tickets/1",headers=h,json=change).status_code,200)
        self.assertIn(user["email"],c.get("/api/tickets/1",headers=h).json()["events"][0]["note"])
        self.assertEqual(c.post("/api/accounts",headers=h,json=user).status_code,403)
        manage("disable")
        self.assertEqual(c.post("/api/auth/login",headers=h,json=credentials).status_code,401)

    def test_bootstrap_and_logout(self):
        h=self.admin
        self.assertFalse(self.client.get("/api/auth/status").json()["setup"])
        self.assertEqual(self.client.post("/api/auth/activate",headers=h,json=dict(
            name="Admin B",code="test"*10,email="b@example.org",password="Senha teste 12345")).status_code,400)
        self.assertEqual(self.client.post("/api/auth/logout",headers=h).status_code,200)
        self.assertEqual(self.client.get("/api/queue",headers=h).status_code,401)
        self.assertEqual(self.client.get("/api/queue",headers={"Authorization":"Bearer "+"test"*10}).status_code,401)

    def test_check_no_side_effects(self):
        self.assertEqual(self.client.get("/api/v1/check",headers=self.key).json()["product"],"Sistema A")
        self.assertEqual(self.client.get("/api/queue",headers=self.admin).json()["tickets"],[])
        self.post()
        self.post()
        self.assertEqual(self.client.get("/api/queue",headers=self.admin).json()["products"][0]["total"],1)

    def test_portal(self):
        key = self.product("Portal de testes")["Authorization"].split()[1]
        with patch.dict(os.environ,SOFTWARE_KEY=key):
            from portal import server
        access = self.client.post("/api/portal",headers=self.admin).json()["access"]
        payload=self.payload | dict(external_id="TESTE-0123456789AB",kind="incident",workaround=False)
        portal=TestClient(server.app)
        self.assertEqual(portal.post("/send",json=payload).status_code,401)
        headers={"Authorization":"Bearer "+access}
        with patch.object(server,"KEY",key),patch.object(server,"httpx") as upstream:
            upstream.post.side_effect = lambda url,headers,json,timeout: self.client.post(
                "/api/v1/tickets",headers=headers,json=json)
            result=portal.post("/send",json=payload,headers=headers)
            self.assertEqual(result.json()["priority"],"Imediata")
            self.assertNotIn(key,result.text)
            self.assertTrue(portal.post("/send",json=payload,headers=headers).json()["duplicate"])
            with patch("portal.server.time.time",return_value=2100000000):
                self.assertEqual(portal.post("/send",json=payload,headers=headers).status_code,401)
        self.assertEqual(self.client.post("/api/portal",headers=self.key).status_code,403)

    def test_conversation_lifecycle(self):
        self.post()
        path="/api/v1/conversation"
        def read(key):
            return self.client.get(path,headers=key,params={"external_id":"abc"})
        def edit(version,state,**kw):
            return self.client.patch("/api/tickets/1",headers=self.admin,
                                     json=dict(level=0,version=version,state=state,**kw))
        def answer(version,action,message=""):
            return self.client.post(path,headers=self.key,json=dict(
                external_id="abc",action=action,message=message,version=version))
        self.assertEqual(read(self.product("Outro")).status_code,404)
        self.assertEqual(edit(1,5).status_code,422)
        self.assertEqual(edit(1,3,owner=1,followup="2027-01-05",reply="Qual aparelho?",
                              note="OBS_INTERNA").status_code,200)
        ticket=self.client.get("/api/queue",headers=self.admin).json()["tickets"][0]
        self.assertEqual((ticket["owner"],ticket["followup"]),(1,"2027-01-05"))
        response=read(self.key)
        self.assertNotIn("OBS_INTERNA",response.text)
        self.assertNotIn("admin@example.org",response.text)
        self.assertEqual(response.json()["messages"][0]["body"],"Qual aparelho?")
        self.assertEqual(answer(2,"reply","Celular").json()["state_id"],1)
        self.assertEqual(answer(2,"reply","Celular").status_code,409)
        self.assertEqual(edit(3,4).status_code,200)
        self.assertEqual(edit(4,2,reply="Atualização aplicada").status_code,200)
        self.assertEqual(answer(5,"confirm").json()["state_id"],5)
        self.assertEqual(answer(6,"reopen","Voltou a falhar").json()["state_id"],1)
        self.assertEqual(len(read(self.key).json()["messages"]),5)
        self.assertEqual(edit(7,2,owner=123456).status_code,422)
        self.assertEqual(edit(7,2).status_code,200)
        self.assertEqual(edit(8,1).status_code,200)
        ticket=self.client.get("/api/queue",headers=self.admin).json()["tickets"][0]
        self.assertEqual(ticket["followup"],"")
        self.assertEqual(ticket["owner"],1)

    def test_sla_policy(self):
        def queue():
            return self.client.get("/api/queue", headers=self.admin).json()
        def save(rules):
            return self.client.put("/api/sla", headers=self.admin, json=rules).status_code
        self.post()
        rules = queue()["sla_rules"]
        self.assertEqual(save(rules | dict(warning=0)), 422)
        self.assertEqual(save(rules | dict(targets=[[4, 2]]*4)), 422)
        rules["targets"][0] = [2, 6]
        self.assertEqual(save(rules), 200)
        self.assertEqual(save(rules), 409)
        self.post(external_id="new")
        self.client.post("/api/manual/1", headers=self.admin,json=self.payload | dict(external_id="manual"))
        rows = {t["external_id"]:t for t in queue()["tickets"]}
        for key, hours in [("abc",1), ("new",2)]:
            self.assertEqual(rows[key]["sla"]["response_due"]-rows[key]["created"], hours*3600)
        self.assertEqual(rows["manual"]["sla"]["response_status"], "na")

    def test_sla_reopen_and_migration(self):
        from app import setup
        self.post()
        def clock():
            return self.client.get("/api/queue", headers=self.admin).json()["tickets"][0]["sla"]
        def edit(version,state):
            self.client.patch("/api/tickets/1",headers=self.admin,json=dict(
                version=version,state=state,level=0,note="Exemplo → Resolvidos")).raise_for_status()
        with database() as db:
            db.execute("UPDATE tickets SET created=created-7200")
            db.execute("UPDATE sla_clock SET started=started-7200")
        self.assertTrue(clock()["escalated"])
        edit(1,1)
        edit(2,2)
        self.assertEqual(clock()["response_status"],"missing")
        self.assertFalse(clock()["escalated"])
        edit(3,1)
        reopened=clock()
        self.assertIsNone(reopened["resolved_at"])
        self.assertTrue(reopened["escalated"])
        self.assertGreater(reopened["resolution_due"]-reopened["response_due"], 4*3600)
        with database() as db:
            db.execute("DELETE FROM sla_clock")
        setup()
        self.assertEqual(clock(), reopened)

    def test_priority_language(self):
        def rank(description):
            return analyze(Ticket(title="Sistema",external_id="test",description=description))["level"]
        self.assertEqual(rank("Sem perda de dados. Gostaria de incluir um filtro."),2)
        self.assertEqual(rank("Não há vazamento, mas houve cobrança em dobro."),0)
        self.assertEqual(rank("Todos os usuários não conseguem entrar."),0)
        self.assertEqual(rank("Não conseguimos entrar no sistema geral."),0)
        self.assertEqual(rank("O sistema não está fora do ar. Ajuste visual."),3)

    def test_preview_local_and_stateless(self):
        with patch.dict(os.environ,AI_BASE_URL="https://example.invalid",AI_MODEL="fake"), patch("app.generate") as gen:
            response=self.client.post("/api/triage/preview",headers=self.admin,json=self.payload)
            self.assertEqual(response.json()["level"], 0)
            gen.assert_not_called()
        self.assertEqual(self.client.get("/api/queue",headers=self.admin).json()["tickets"],[])

    def test_category_review(self):
        self.post(title="Dúvida",description="Como resolver isso?")
        def ticket():
            return self.client.get("/api/queue",headers=self.admin).json()["tickets"][0]
        def review(version,**extra):
            return self.client.patch("/api/tickets/1",headers=self.admin,
                                     json=dict(level=0,state=1,version=version,**extra))
        before=ticket()
        self.assertTrue(before["uncertain"])
        original=before["category"]
        corrected="Erro" if original!="Erro" else "Acesso"
        self.assertEqual(review(1,category="Inválida").status_code,422)
        review(1,category=original).raise_for_status()
        self.assertFalse(ticket()["uncertain"])
        self.assertEqual(review(1,category=corrected).status_code,409)
        review(2,category=corrected).raise_for_status()
        review(3,note="Conferido").raise_for_status()
        after=ticket()
        self.assertEqual(after["category"],corrected)
        self.assertTrue(after["reviewed"])
        self.assertEqual(after["suggested"],original)
        self.assertEqual(after["sla"]["response_at"],None)
        detail=self.client.get("/api/tickets/1",headers=self.admin).json()
        self.assertEqual(detail["analysis"]["category"],original)
        self.assertIn("Categoria alterada",detail["events"][1]["note"])
        self.assertIn("Categoria confirmada",detail["events"][2]["note"])

    def test_guards(self):
        from portal.guards import MAX_BYTES
        for headers in [{"Origin":"https://other.example"}, {"Sec-Fetch-Site":"cross-site"}]:
            r=self.client.post("/api/auth/logout",headers=self.admin | headers)
            self.assertEqual(r.status_code,403)
            self.assertEqual(r.headers["X-Frame-Options"],"DENY")
        self.assertEqual(self.client.post("/api/auth/logout", headers=self.admin,content="x").status_code,415)
        too_big = self.client.post("/api/auth/logout", headers=self.admin,
                                   content=iter([b"x"*MAX_BYTES,b"y"]))
        self.assertEqual(too_big.status_code,413)
        self.assertEqual(self.client.get("/api/queue",headers=self.admin).status_code,200)
        self.assertEqual(self.client.get("/").headers["Referrer-Policy"],"no-referrer")

    def test_change_password_and_revoke_sessions(self):
        cookie="nexo_session"
        first=self.client.cookies.get(cookie)
        login={"email":"admin@example.org","password":"Senha teste 12345"}
        self.client.post("/api/auth/login",headers=self.admin,json=login).raise_for_status()
        old=self.client.cookies.get(cookie)
        change={"current_password":"wrong","new_password":"Diferente segura 42!"}
        self.assertEqual(self.client.post("/api/auth/password",headers=self.admin,json=change).status_code,403)
        change["current_password"]=login["password"]
        self.client.post("/api/auth/password",headers=self.admin,json=change).raise_for_status()
        self.assertNotEqual(old,self.client.cookies.get(cookie))
        self.client.get("/api/queue",headers=self.admin).raise_for_status()
        with database() as db:
            from accounts import digest
            for token in [first,old]:
                self.assertIsNone(db.execute("SELECT 1 FROM sessions WHERE digest=?",(digest(token),)).fetchone())
        self.assertEqual(self.client.post("/api/auth/login",headers=self.admin,json=login).status_code,401)
        login["password"]=change["new_password"]
        self.client.post("/api/auth/login",headers=self.admin,json=login).raise_for_status()
        self.client.post("/api/auth/logout-all",headers=self.admin).raise_for_status()
        with database() as db:
            self.assertIsNone(db.execute("SELECT 1 FROM sessions").fetchone())

    def test_installers(self):
        from hashlib import sha256
        manifest=self.client.get("/downloads/SHA256SUMS.txt").raise_for_status().text.splitlines()
        self.assertEqual(len(manifest),2)
        for line in manifest:
            expected,name=line.split()
            content=self.client.get("/downloads/"+name).raise_for_status().content
            self.assertEqual(sha256(content).hexdigest(),expected)
            self.assertTrue(content.startswith(b"MZ" if name.endswith(".exe") else b"PK"))
        self.assertIn("image/svg+xml",self.client.get("/favicon.svg").headers["content-type"])
