# Nexo · Triagem de chamados

Painel em português para receber chamados de vários softwares, avaliar o impacto e registrar decisões de correção. A API usa FastAPI com PostgreSQL ou SQLite. O painel é servido pelo mesmo processo.

## Aparência

Use o ícone de sol ou lua na tela de entrada ou no topo da fila. Na primeira visita o tema acompanha o sistema. A seleção manual fica salva no navegador. As animações seguem a preferência de movimento reduzido.

## Render

Configure um Web Service Python com build `pip install -r requirements.txt`, início `python -m uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1` e verificação em `/healthz`. Defina ADMIN_TOKEN e DATABASE_URL como segredos no Render. Use uma conexão PostgreSQL com TLS e uma base exclusiva. O esquema é inicializado na partida. A troca de SQLite para PostgreSQL não transfere dados antigos. Sem DATABASE_URL, o processo usa SQLite, indicado para uso local. A demonstração ignora DATABASE_URL.

## Experimentar

Use Python 3.12 em ambiente virtual. A demonstração abre no navegador, gera uma chave temporária e usa somente dados fictícios. Ao encerrar, o banco temporário é apagado.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
```

No Windows, substitua a ativação por `.venv\Scripts\Activate.ps1`. Se o navegador não abrir, use o endereço completo impresso no terminal. Não compartilhe o link da demonstração.

## Operação com persistência

Gere uma chave com `python -c "import secrets; print(secrets.token_urlsafe(40))"` e armazene o resultado em um gerenciador de segredos. Defina ADMIN_TOKEN no ambiente com esse valor. O painel exige pelo menos 24 caracteres. DB_PATH define a localização do banco, por padrão triagem.db no diretório atual. Use um diretório persistente e privado fora de web/.

```sh
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1
```

Abra http://127.0.0.1:8000 e informe a chave administrativa. Em **Integrações**, cadastre cada software e copie a chave mostrada uma única vez. A aplicação guarda apenas o hash das chaves de integração. Substituir ou revogar uma chave invalida a anterior imediatamente. A chave administrativa dá acesso a todos os produtos e permanece no armazenamento da aba até sair ou encerrá-la.

## Integração

Envie pelo servidor do software. Nunca inclua a chave no código do navegador. O servidor identifica o produto pela chave. O contrato completo fica em /openapi.json.

```sh
curl -i http://127.0.0.1:8000/api/v1/tickets \
  -H "Authorization: Bearer $SOFTWARE_KEY" \
  -H "Content-Type: application/json" \
  -d '{"external_id":"INC-145","title":"Checkout indisponível",
       "description":"Ninguém consegue confirmar o pagamento.",
       "impact":"all","blocked":true,"workaround":false,
       "kind":"incident","risk":"none"}'
```

| Campo | Valores |
| --- | --- |
| external_id | Obrigatório, texto de 1 a 100 caracteres, único por software |
| title | Obrigatório, 3 a 160 caracteres |
| description | Obrigatório, 5 a 12.000 caracteres |
| impact | unknown, one, group, all |
| blocked, workaround | true, false ou null para desconhecido |
| kind | unknown, incident, improvement, cosmetic |
| risk | none, security, data_loss, financial |

A resposta contém id, priority, state e duplicate. HTTP 201 indica criação. Um reenvio idêntico retorna 200 com a decisão atual. Conteúdo diferente para o mesmo ID retorna 409 e preserva a versão anterior. Confira a chave em caso de 401 e corrija o corpo em caso de 422. Em falhas de rede ou erros 5xx, repita o mesmo evento com espera progressiva. O endpoint recebe novas ocorrências e não sincroniza edições nem devolve mudanças ao sistema de origem.

## Como a decisão funciona

- **Imediata** para risco informado, sinais textuais de risco grave ou bloqueio coletivo sem alternativa confirmada.
- **Próxima atualização** para falhas, bloqueios menores e casos inconclusivos que precisam de revisão.
- **Planejada** para melhorias e **Backlog** para acabamentos visuais sem indicação de bloqueio.

A prioridade segue regras em analysis_engine.py. Enviar informações estruturadas reduz ambiguidades. Palavras isoladas, negações e relatos incompletos podem gerar erros. O modelo de categoria e seus resultados sintéticos estão em [MODELO.md](MODELO.md). A indicação de revisão usa uma heurística de probabilidade abaixo de 0,45. Nenhuma métrica de categoria mede a qualidade da decisão de prazo.

Clique em um card para ver o relato, a justificativa e o histórico. Alterar o prazo exige uma nota. O controle de versão rejeita gravações concorrentes. As revisões não retreinam o modelo automaticamente. Antes de automatizar decisões, compare as sugestões com decisões humanas em amostras anonimizadas de cada software, especialmente incidentes críticos classificados abaixo de imediata.

## Resumo e explicação

Por padrão, a aplicação seleciona até duas frases por similaridade TF-IDF e centralidade. Relatos curtos podem aparecer integrais. A justificativa local vem das regras de urgência.

Para gerar uma explicação contextual, configure AI_BASE_URL (raiz compatível incluindo /v1), AI_MODEL e, quando necessário, AI_KEY. O serviço deve aceitar POST /chat/completions com response_format json_object. Reinicie a aplicação. Novos chamados entram em uma fila persistente. O processo tenta até três vezes e mantém o resumo local se a resposta for inválida ou indisponível. A IA não altera a prioridade. Reabra o card para consultar o resultado.

Essa opção envia título, descrição e os campos de impacto ao serviço configurado. Remova dados pessoais e segredos na origem, avalie a retenção do provedor e use HTTPS para serviços externos. A geração pode produzir erros. Confira o relato original.

## Limites operacionais

Esta versão atende um piloto interno com administrador único. Para acesso em rede, coloque o serviço atrás de HTTPS com controle de acesso, limite de requisições e de tamanho do corpo. Faça backups consistentes do SQLite e teste a restauração. Não use disco efêmero. A fila carrega todos os resumos no navegador e exibe 25 por vez. Para volumes maiores, valide carga e adote paginação no servidor. Para uma equipe com auditoria por pessoa, implemente contas individuais antes do uso compartilhado. Não há notificações externas de plantão.

## Verificação

```sh
python -m unittest discover -s tests -v
python classificador.py avaliar
python -m pip install playwright
python -m playwright install chromium
python tests/browser_flow.py
```

Os testes da API usam banco temporário e simulam o provedor de IA. O teste de navegador exercita o painel em 390 e 1440 pixels.
