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
    page.emulate_media(color_scheme="light", reduced_motion="reduce" if width<980 else "no-preference")
    page.goto(base)
    page.click('[data-action=downloads]')
    assert page.locator('.platforms a[download]').count()==2
    with page.expect_download() as download:
        page.locator('.platforms a').first.click()
    assert download.value.suggested_filename.endswith('.exe')
    page.click('[data-action=close]')
    page.click('[data-theme-switch]')
    page.reload()
    assert page.locator("html").get_attribute("data-theme")=="dark"
    if width==390:
        page.fill('[name=code]', key)
        page.fill('#login [name=name]', 'Admin Test')
    page.fill('#login [name=email]', 'admin@example.org')
    page.fill('#login [name=password]', 'Test user 12345!')
    if width==1440:
        page.route("**/api/auth/login", lambda route: route.fulfill(
            status=500, content_type="text/plain", body="Internal Server Error"))
        page.click('#login .primary')
        page.wait_for_selector('text=O servidor não conseguiu concluir a operação.')
        assert page.locator("#login .primary").is_enabled()
        page.unroute("**/api/auth/login")
    page.click('#login .primary')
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
    page.click('header [data-theme-switch]')
    assert page.locator("html").get_attribute("data-theme")=="light"
    assert page.locator(".reading").is_visible()
    page.select_option('[name=state]', '1')
    page.click('#review [data-save]')
    page.wait_for_selector('text=Revisão salva')
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:5"]')
    if width==1440:
        ticket=page.locator('[data-lane="1"] .tile').filter(has_text="Sistema 1440").first
        ticket.drag_to(page.locator('[data-lane="4"]'))
        page.locator('[data-lane="4"] .tile').filter(has_text="Sistema 1440").first.click()
    else:
        page.locator('[data-lane="1"] .tile').first.click()
    page.fill('#review [name=reply]',"Ajuste disponível")
    page.click('#review .solve')
    page.wait_for_selector('[data-lane="2"] .tile')
    public=httpx.get(base+"/api/v1/conversation",params={"external_id":"ABC"},
                     headers={"Authorization":"Bearer "+token})
    assert public.json()["messages"][-1]["body"]=="Ajuste disponível"
    resolved=page.locator('[data-lane="2"] .tile').first
    resolved.click()
    page.wait_for_selector('.bubble.team')
    page.click('[data-action="step:5"]')
    page.wait_for_selector('.sheet',state="detached")
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:8"]')
    page.locator('.card').first.click()
    page.click('[data-action="step:1"]')
    page.wait_for_selector('#review',state="detached")
    page.click('text=Novo chamado')
    page.select_option('#manual [name=product]', label='Sistema '+str(width))
    page.fill('[name=title]', 'Erro no site '+str(width))
    page.fill('[name=description]', 'O site está fora do ar.')
    page.click('#manual button')
    page.wait_for_selector('text=Erro no site '+str(width))
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:10"]')
    page.locator(".card").filter(has_text='Erro no site '+str(width)).first.click()
    page.select_option('#review [name=category]', 'Acesso')
    page.click('#review [data-save]')
    page.wait_for_selector('#review',state='detached')
    assert not page.locator('.card').filter(has_text='Erro no site '+str(width)).count()
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:9"]')
    page.wait_for_selector(".sla-row")
    assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
    page.locator(".sla-row").first.click()
    page.wait_for_selector(".sheet .sla-pair")
    page.click('[data-action=close]')
    page.click('[data-action=sla-config]')
    page.fill('#sla-rules [name=warning]', '30')
    page.click('#sla-rules button')
    page.wait_for_selector("text=Regras salvas")
    page.click('[data-action="sla-filter:1"]')
    page.wait_for_selector(".sla-empty")
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:3"]')
    page.wait_for_selector('text=Receber chamados')
    page.click('[data-action=preview]')
    page.fill('#preview [name=title]', 'Sistema parado')
    page.fill('#preview [name=description]', 'Ninguém consegue entrar no site.')
    page.click('#preview .primary')
    page.wait_for_selector('#prediction .reading')
    assert 'Imediata' in page.locator('#prediction').inner_text()
    page.click('[data-action=close]')
    page.locator('[data-action^="check:"]').last.click()
    page.fill('[name=token]',token)
    page.click('#check button')
    page.wait_for_selector('text=Conexão verificada')
    page.click('[data-action=close]')
    if width<980:
        page.click('.mobile')
    page.click('[data-action="nav:4"]')
    page.click('[data-action=invite]')
    page.fill('#invite [name=name]', 'Visitante')
    page.fill('#invite [name=email]', f'consulta{width}@example.org')
    page.click('#invite button')
    url=page.locator('#secret').inner_text()
    viewer=browser.new_page(viewport={"width":width,"height":850})
    viewer.set_default_timeout(7000)
    viewer.goto(url)
    viewer.fill('[name=email]',f'consulta{width}@example.org')
    viewer.fill('[name=password]','Teste acesso 1234')
    viewer.click('#login .primary')
    viewer.wait_for_selector('.card')
    assert not viewer.locator('[data-action="nav:4"]').count()
    assert not viewer.locator('[data-action="nav:3"]').count()
    viewer.locator('.card').first.click()
    viewer.wait_for_selector('.reading')
    assert not viewer.locator('#review').count()
    if width<980:
        viewer.click('.mobile')
    viewer.click('[data-action=security]')
    viewer.fill('[name=current_password]','Teste acesso 1234')
    viewer.fill('[name=new_password]','Nova senha de teste 567')
    viewer.fill('[name=confirmation]','Nova senha de teste 567')
    viewer.click('#security .primary')
    viewer.wait_for_selector('text=Senha alterada')
    viewer.click('[data-action=security]')
    viewer.click('[data-action=logout-all]')
    viewer.wait_for_selector('#login')
    viewer.close()
    assert not errors, errors
    page.close()


base = 'http://127.0.0.1:8067'
key = secrets.token_urlsafe(32)
with tempfile.TemporaryDirectory() as folder:
    server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app:app', '--port', '8067'],
                              env=dict(os.environ, DB_PATH=folder+'/test.db', ADMIN_TOKEN=key,
                                       AI_BASE_URL='', DATABASE_URL=os.getenv('TEST_PG_URL','')))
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
