"""Interface do portal com resposta simulada. Nenhum envio externo."""
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

server = subprocess.Popen([sys.executable,"-m","uvicorn","portal.server:app","--port","8068"],
                          env=dict(os.environ,SOFTWARE_KEY="x"*40))
try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        for width in (390,1440):
            page=browser.new_page(viewport={"width":width,"height":850})
            page.set_default_timeout(5000)
            url="http://127.0.0.1:8068/"
            page.goto(url)
            page.wait_for_selector("#locked")
            page.goto(url+"#acesso="+str(int(time.time())+60)+".test")
            page.reload()
            page.wait_for_selector("form")
            assert "acesso" not in page.url
            assert page.locator("body").evaluate("el=>el.scrollWidth<=window.innerWidth")
            page.click("text=Sistema fora do ar")
            def reply(route):
                ticket=route.request.post_data_json
                assert ticket["blocked"] and ticket["impact"]=="all"
                route.fulfill(json=dict(priority="Imediata",protocol=ticket["external_id"],state="Fila de triagem"))
            page.route("**/send",reply)
            page.click("button[type=submit]")
            page.wait_for_selector("text=Imediata")
            def follow(route):
                ticket=route.request.post_data_json
                confirmed=ticket["action"]=="confirm"
                route.fulfill(json=dict(external_id=ticket["external_id"],version=3,
                    state_id=5 if confirmed else 2,state="Encerrados" if confirmed else "Resolvidos",
                    priority="Imediata",messages=[dict(sender="team",created=1000,body="Atualização aplicada")]))
            page.route("**/followup",follow)
            page.click("#update")
            page.wait_for_selector("text=Atualização aplicada")
            page.once("dialog",lambda d:d.accept())
            page.click("#confirm")
            page.wait_for_selector("text=Encerrados")
            page.click("#next")
            assert page.input_value("input")==""
            page.close()
        browser.close()
finally:
    server.terminate()
    server.wait()
