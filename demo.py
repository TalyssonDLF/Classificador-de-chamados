"""Ambiente local descartável com exemplos fictícios."""
import os
import secrets
import tempfile
import time
import webbrowser
from threading import Timer

import uvicorn

from app import Ticket, database, save, setup

examples = [
    (1, "Falha ao finalizar pagamentos via Pix", "O checkout retorna erro 500 ao confirmar pagamentos via Pix. Todos os clientes estão impedidos de concluir a compra.", "all", True, False, "incident"),
    (2, "Login indisponível no aplicativo móvel", "Usuários Android não conseguem acessar a conta após a última atualização. A tela volta ao início após a autenticação.", "group", True, False, "incident"),
    (3, "Valores divergentes no relatório mensal", "O total exportado em CSV difere do valor exibido no painel quando há descontos aplicados aos pedidos.", "group", False, True, "incident"),
    (1, "Notificações de pedido em duplicidade", "Clientes recebem duas mensagens de confirmação para o mesmo pedido. O pagamento é registrado apenas uma vez.", "group", False, True, "incident"),
    (2, "Anexos não carregam na visualização", "O arquivo abre ao fazer download, mas a prévia do documento fica em branco no navegador.", "one", False, True, "incident"),
    (3, "Filtro por centro de custo", "Gostaria de filtrar o fluxo de caixa por centro de custo antes da exportação.", "group", False, None, "improvement"),
    (1, "Cadastro em lote de produtos", "Incluir importação de planilhas para reduzir o tempo de cadastro do catálogo.", "one", False, None, "improvement"),
    (2, "Alinhamento do menu lateral", "Os ícones estão desalinhados na tela de perfil em monitores pequenos.", "one", False, None, "cosmetic"),
    (3, "Erro ao alterar a senha", "A redefinição de senha falha no navegador móvel.", "one", True, True, "incident"),
    (2, "Exportar contatos", "Gostaria de exportar todos os contatos da agenda.", "one", False, None, "improvement"),
    (1, "Texto do rodapé", "Corrigir a grafia do endereço na página inicial.", "one", False, None, "cosmetic")
]


def seed():
    with database() as db:
        for name in ("Atlas Pay", "Orbit", "Vértice ERP"):
            db.execute("INSERT INTO products(name) VALUES(?)", (name,))
        for i, (pid, title, desc, impact, blocked, workaround, kind) in enumerate(examples):
            ticket = Ticket(external_id=str(1048-i), title=title, description=desc,
                            impact=impact, blocked=blocked, workaround=workaround, kind=kind)
            save(db, pid, ticket, int(time.time()) - [4,18,36,52,73,150,221,409,510,650,790][i]*60)
        db.execute("UPDATE tickets SET state=1 WHERE id IN (9,10)")
        db.execute("UPDATE tickets SET state=2 WHERE id=11")
        db.execute("UPDATE sla_clock SET resolved=? WHERE ticket=11", (int(time.time()),))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DB_PATH"] = tmp + "/demo.db"
        os.environ["ADMIN_TOKEN"] = secrets.token_urlsafe(32)
        os.environ.pop("AI_BASE_URL", None)
        os.environ.pop("DATABASE_URL", None)
        setup()
        seed()
        url = "http://127.0.0.1:8030/#iniciar=" + os.environ["ADMIN_TOKEN"]
        print("Demonstração temporária", url, flush=True)
        Timer(2, webbrowser.open, args=[url]).start()
        uvicorn.run("app:app", host="127.0.0.1", port=8030)
