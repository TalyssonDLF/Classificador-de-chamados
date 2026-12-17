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

Abra http://127.0.0.1:8000. Na primeira visita, use ADMIN_TOKEN para criar o administrador com nome, e-mail e senha de no mínimo 12 caracteres. A chave deixa de servir para entrar ou cadastrar administradores após essa etapa. Guarde a senha do administrador em um gerenciador de senhas. Não há recuperação automática da conta principal.

## Acessos

Depois da configuração, o acesso é por e-mail e senha. Em Acessos, o administrador gera convites individuais para todos os softwares. Envie o link diretamente ao destinatário por um canal privado. O convite exige o e-mail cadastrado, expira em 24 horas e só funciona uma vez. Não há envio automático de e-mail.

| Perfil | Permissões |
| --- | --- |
| Consulta | Visualizar chamados, filtros, resumos e histórico |
| Triagem | Consulta, lançamento e revisão de chamados |
| Administrador | Triagem, integrações, convites, mudança de perfil e suspensão |

A alteração de perfil encerra sessões. A suspensão remove a senha e invalida convites. Use um novo link para reativar ou redefinir a senha de um membro. Sessões duram 12 horas e usam cookie HttpOnly com SameSite Strict. As senhas são derivadas com scrypt e salt individual. A limitação de tentativas é local ao processo. A API interna exige o cabeçalho X-Nexo com valor panel. Publique apenas por HTTPS.

## Chaves dos softwares

Use GET /api/v1/check com o token Bearer do software para confirmar a conexão sem enviar chamados. O monitoramento conta IDs únicos recebidos via API a partir desta atualização. Reenvios atualizam o horário.  Em **Integrações**, cadastre cada software e copie a chave mostrada uma única vez. A aplicação guarda apenas o hash das chaves de integração. Substituir ou revogar uma chave invalida a anterior imediatamente.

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

A resposta contém id, priority, state e duplicate. HTTP 201 indica criação. Um reenvio idêntico retorna 200 com a decisão atual. Conteúdo diferente para o mesmo ID retorna 409 e preserva a versão anterior. Confira a chave em caso de 401 e corrija o corpo em caso de 422. Em falhas de rede ou erros 5xx, repita o mesmo evento com espera progressiva. Para acompanhar respostas e mudanças de etapa, consulte GET /api/v1/conversation no servidor de origem.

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

Esta versão atende uma equipe com um único administrador. Para acesso em rede, coloque o serviço atrás de HTTPS com controle de acesso, limite de requisições e de tamanho do corpo. Faça backups consistentes do SQLite e teste a restauração. Não use disco efêmero. A fila carrega todos os resumos no navegador e exibe 25 por vez. Para volumes maiores, valide carga e adote paginação no servidor. Não há notificações externas de plantão.

## Verificação

```sh
python -m unittest discover -s tests -v
python classificador.py avaliar
python -m pip install playwright
python -m playwright install chromium
python tests/browser_flow.py
```

Os testes da API usam banco temporário e simulam o provedor de IA. O teste de navegador exercita o painel em 390 e 1440 pixels.

## Atendimento e Kanban

No menu Kanban, abra o card ou arraste-o para outra etapa permitida. O quadro mostra triagem, em andamento, aguardando retorno, em validação e resolvidos. A lista Encerrados conserva os atendimentos finalizados. A passagem para resolvido limpa a data de acompanhamento. Reabrir devolve o chamado para Em andamento. O filtro Retorno atrasado verifica datas anteriores ao dia local, sem notificações automáticas.

Triagem e administração podem atribuir responsáveis, registrar notas internas e responder aos chamados recebidos pela API. Marcar como resolvido sem preencher a resposta muda a situação sem publicar texto. Para chamados manuais, registre o contato externo em nota interna. Alterações de etapa pelo quadro também entram no histórico.

No portal de testes, use Consultar protocolo ou Atualizar conversa no comprovante. O portal permite ao administrador simular o solicitante, responder, confirmar a solução ou reabrir informando o motivo. O navegador guarda os dez últimos protocolos de teste, sem o texto das mensagens.

### Outras integrações

A API disponibiliza a conversa para consulta pelo servidor de origem. Não envia e-mails nem webhooks. Mantenha o Bearer de integração no servidor e valide ali a permissão do solicitante para cada protocolo.

- GET /api/v1/conversation?external_id=INC-145 retorna version, state_id, state, priority e messages. A chave limita o acesso ao software de origem. A resposta exclui notas internas, dados de responsáveis e histórico administrativo.
- POST /api/v1/conversation usa a mesma chave e recebe um JSON como `{"external_id":"INC-145","version":2,"action":"reply","message":"O erro ocorreu no celular."}`. Use a versão atual lida pelo GET. Em conflito HTTP 409, recarregue a conversa antes de reenviar.
- reply envia mensagem e devolve chamados em espera ou validação à equipe. confirm encerra um chamado resolvido. reopen exige justificativa e reabre um chamado resolvido ou encerrado.

### Central de SLA

O administrador ajusta os prazos em **Central de SLA → Regras de SLA**. A regra inicial usa 1/4, 4/24, 24/72 e 48/168 horas para resposta e resolução, da prioridade imediata ao backlog. O aviso inicial é de 60 minutos. A edição vale para novos chamados. Mudar a prioridade seleciona a respectiva faixa da regra original.

A contagem inclui o tempo em espera. Só uma mensagem da equipe conta como primeira resposta. Chamados manuais medem apenas resolução. Ao reabrir, começa um novo prazo de resolução. O indicador de cumprimento considera os chamados concluídos e exige todas as metas aplicáveis, inclusive a resposta nos canais integrados.

A fila Escalados reúne automaticamente chamados abertos com prazo pendente vencido. É um aviso interno, sem e-mail ou troca de responsável. A fila é recalculada a cada consulta e o painel aberto consulta a cada 30 segundos fora de edições.

A classificação de categoria e o resumo extrativo funcionam localmente. A prioridade segue regras de impacto e risco, com revisão humana. O resumo generativo opcional depende de AI_BASE_URL, AI_MODEL e, quando exigida pelo provedor, AI_KEY. Ao habilitá-lo, o relato é enviado ao provedor externo.

### Revisão da triagem local

A aba **Revisar categorias** reúne chamados abertos com sugestão incerta. No atendimento, escolha confirmar ou alterar a categoria e salve a revisão. A equipe pode consultar a sugestão original e o histórico de alterações. Salvar uma nota ou mover o cartão sem selecionar uma categoria mantém a revisão pendente.

Em **Integrações → Testar triagem**, o administrador pode testar um relato sem criar chamados ou enviar o texto a serviços externos. A taxa de correção considera a categoria atual de cada chamado revisado em relação à sugestão original. A seleção de casos incertos impede usar esse percentual como medida geral de acurácia.
