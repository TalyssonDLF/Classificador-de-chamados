# Portal de testes

Serviço independente no Render. Use a pasta portal como raiz, Python 3.12, build `pip install -r requirements.txt` e início `python -m uvicorn server:app --host 0.0.0.0 --port $PORT`. Configure SOFTWARE_KEY no ambiente com a chave exclusiva do software Portal de testes. Não configure a chave administrativa ou o banco neste site.

Entre como administrador no Nexo, abra Integrações e clique em Abrir portal de testes. A autorização de envio vale uma hora. Não compartilhe o endereço de acesso temporário. Os chamados entram na fila real com prefixo TESTE-. Se substituir a chave no Nexo, atualize SOFTWARE_KEY no Render e abra a integração novamente. Para desativar os envios, revogue a chave no Nexo.

O comando opcional `python smoke.py` envia uma melhoria fictícia com protocolo fixo ao Nexo real. Repetir o teste mantém um único registro. Não rode esse comando na suíte automatizada.
