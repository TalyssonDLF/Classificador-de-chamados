"""Fluxo de ponta a ponta. Executar na raiz após instalar Playwright e Chromium."""
import os
import secrets
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import sync_playwright


def exercise(browser, width):
    page = browser.new_page(viewport={"width":width,"height":850})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(6000)
    page.goto(base)
    page.fill('[name=key]', key)
    page.click('#login button')
    page.click('text=Novo software' if width < 980 else 'aside [data-action="add"]')
    page.fill('[name=name]', 'Sistema '+str(width))
    page.click('#add button')
    token = page.locator('#secret').inner_text()
    page.click('[data-action=close]')
    response = httpx.post(base+"/api/v1/tickets", headers={"Authorization":"Bearer "+token},
                          json={"title":"Falha ao entrar", "external_id":"ABC",
                                "description":"Ninguém consegue entrar no site."})
    response.raise_for_status()
    page.click('[data-action=refresh]')
    page.wait_for_selector(".card")
    assert page.locator("body").evaluate("el => el.scrollWidth <= window.innerWidth")
    page.locator('.card').filter(has_text='Falha ao entrar').first.click()
    page.wait_for_selector(".reading")
    page.select_option('[name=state]', '1')
    page.click('#review button')
    page.wait_for_selector('text=Revisão salva')
    page.click('text=Novo chamado')
    page.select_option('#manual [name=product]', label='Sistema '+str(width))
    page.fill('[name=title]', 'Erro no site '+str(width))
    page.fill('[name=description]', 'O site está fora do ar.')
    page.click('#manual button')
    page.wait_for_selector('text=Erro no site '+str(width))
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:3"]')
    page.wait_for_selector('text=Receber chamados')
    assert not errors, errors
    page.close()


base = 'http://127.0.0.1:8067'
key = secrets.token_urlsafe(32)
with tempfile.TemporaryDirectory() as folder:
    server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app:app', '--port', '8067'],
                              env=dict(os.environ, DB_PATH=folder+'/test.db', ADMIN_TOKEN=key,
                                       AI_BASE_URL=''))
    try:
        for _ in range(60):
            try:
                httpx.get(base).raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(.2)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for width in (390, 1440):
                exercise(browser, width)
            browser.close()
    finally:
        server.terminate()
        server.wait()
