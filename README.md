# Nexo · Central de chamados

O Nexo recebe chamados de vários softwares, sugere uma categoria, calcula a prioridade e acompanha o atendimento até o encerramento. A equipe pode trabalhar pelo navegador ou pelo aplicativo para computador. Os dois acessam o mesmo servidor.

**[Abrir Nexo](https://nexo-chamados-dlf.onrender.com/)** · [Baixar para Windows](https://nexo-chamados-dlf.onrender.com/downloads/Nexo-1.0.0-Windows-x64.exe) · [Baixar para Mac](https://nexo-chamados-dlf.onrender.com/downloads/Nexo-1.0.0-macOS-arm64.zip) · [Conferir SHA-256](web/downloads/SHA256SUMS.txt)

## Por onde começar

- **Atendentes** — abra o convite no navegador, crie sua senha e entre pelo site ou aplicativo. Consulte [Atendimento e Kanban](#atendimento-e-kanban), [Central de SLA](#central-de-sla) e [Revisão da triagem local](#revisão-da-triagem-local).
- **Administradores** — gerencie [acessos](#acessos), ajuste as metas e cadastre as [chaves dos softwares](#chaves-dos-softwares). Em **Integrações**, teste uma classificação sem gravar ou abra o portal para simular um chamado na fila real.
- **Desenvolvedores** — veja [como experimentar](#experimentar), o [contrato da integração](#integração), a [arquitetura](#arquitetura), a [compilação do cliente](#compilar-o-aplicativo) e a [verificação](#verificação).

## Instalar no computador

Clique em **Baixar Nexo** na tela de entrada ou no menu lateral do site. A versão 1.0.0 é uma distribuição de teste. O cliente Rust abre uma janela própria com o painel online. Toda alteração de chamado passa pela API. A autenticação é separada da sessão do navegador. É necessário ter internet e uma conta autorizada.

| Plataforma | Como instalar | Como remover |
| --- | --- | --- |
| Windows 10 ou 11 x64 | Confirme que o [WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) está instalado. Execute o EXE e conclua o assistente. Procure Nexo no menu Iniciar. | Feche a janela e remova Nexo em Aplicativos instalados. |
| macOS 11 ou posterior com chip Apple M1 ou mais recente | Extraia o ZIP, mova Nexo.app para Aplicativos e abra-o. O cliente usa o WebKit do Mac. | Encerre o aplicativo e mova Nexo.app para a Lixeira. |
| Outros dispositivos, inclusive iPhone e Mac Intel | Use a versão web. | Encerre a sessão no menu da conta. |

**Assinaturas e testes.** O instalador do Windows não possui assinatura Authenticode. O aplicativo de Mac tem assinatura ad hoc para integridade local, sem Developer ID ou notarização Apple. Se o sistema bloquear a execução, use a versão web e mantenha as proteções do dispositivo. Os binários foram compilados para as duas arquiteturas e verificados por inspeção de pacote. A instalação e o uso em Windows e macOS reais ainda precisam de validação antes de distribuição ampla.

Para conferir o arquivo baixado, compare a saída do comando com o [manifesto da versão](web/downloads/SHA256SUMS.txt). Se houver divergência, descarte o arquivo. O hash permite comparar os arquivos, mas não comprova a identidade do editor.

```powershell
Get-FileHash -Algorithm SHA256 .\Nexo-1.0.0-Windows-x64.exe
```

```sh
shasum -a 256 Nexo-1.0.0-macOS-arm64.zip
```

A interface web acompanha a versão do servidor. Para atualizar o cliente nativo, feche a versão anterior e instale o novo pacote manualmente. Use F5 para recarregar. O cliente restringe a navegação às páginas iniciais do painel e do portal de testes e bloqueia novas janelas e downloads internos. Abra links de convite e a documentação da API no navegador. No portal, clique na marca Nexo para voltar.

Antes de desinstalar em uma máquina compartilhada, encerre a sessão. O Windows instala em `%LOCALAPPDATA%\Programs\Nexo` e mantém os dados do WebView em `%LOCALAPPDATA%\Nexo\WebView`. A desinstalação preserva o perfil. Os chamados permanecem no servidor.

## Aparência

Use o ícone de sol ou lua na tela de entrada ou no topo da fila. Na primeira visita o tema acompanha o sistema. A seleção manual fica salva no navegador. As animações seguem a preferência de movimento reduzido.

## Atendimento e Kanban

No menu Kanban, abra o card ou arraste-o para outra etapa permitida. O quadro mostra triagem, em andamento, aguardando retorno, em validação e resolvidos. A lista Encerrados conserva os atendimentos finalizados. A passagem para resolvido limpa a data de acompanhamento. Reabrir devolve o chamado para Em andamento. O filtro Retorno atrasado verifica datas anteriores ao dia local, sem notificações automáticas.

Triagem e administração podem atribuir responsáveis, registrar notas internas e responder aos chamados recebidos pela API. Marcar como resolvido sem preencher a resposta muda a situação sem publicar texto. Para chamados manuais, registre o contato externo em nota interna. Alterações de etapa pelo quadro também entram no histórico.

No portal de testes, use Consultar protocolo ou Atualizar conversa no comprovante. O portal permite ao administrador simular o solicitante, responder, confirmar a solução ou reabrir informando o motivo. O navegador guarda os dez últimos protocolos de teste, sem o texto das mensagens.

## Outras integrações

A API disponibiliza a conversa para consulta pelo servidor de origem. Não envia e-mails nem webhooks. Mantenha o Bearer de integração no servidor e valide ali a permissão do solicitante para cada protocolo.

- GET /api/v1/conversation?external_id=INC-145 retorna version, state_id, state, priority e messages. A chave limita o acesso ao software de origem. A resposta exclui notas internas, dados de responsáveis e histórico administrativo.
- POST /api/v1/conversation usa a mesma chave e recebe um JSON como `{"external_id":"INC-145","version":2,"action":"reply","message":"O erro ocorreu no celular."}`. Use a versão atual lida pelo GET. Em conflito HTTP 409, recarregue a conversa antes de reenviar.
- reply envia mensagem e devolve chamados em espera ou validação à equipe. confirm encerra um chamado resolvido. reopen exige justificativa e reabre um chamado resolvido ou encerrado.

## Central de SLA

O administrador ajusta os prazos em **Central de SLA → Regras de SLA**. A regra inicial usa 1/4, 4/24, 24/72 e 48/168 horas para resposta e resolução, da prioridade imediata ao backlog. O aviso inicial é de 60 minutos. A edição vale para novos chamados. Mudar a prioridade seleciona a respectiva faixa da regra original.

A contagem inclui o tempo em espera. Só uma mensagem da equipe conta como primeira resposta. Chamados manuais medem apenas resolução. Ao reabrir, começa um novo prazo de resolução. O indicador de cumprimento considera os chamados concluídos e exige todas as metas aplicáveis, inclusive a resposta nos canais integrados.

A fila Escalados reúne automaticamente chamados abertos com prazo pendente vencido. É um aviso interno, sem e-mail ou troca de responsável. A fila é recalculada a cada consulta e o painel aberto consulta a cada 30 segundos fora de edições.

A classificação de categoria e o resumo extrativo funcionam localmente. A prioridade segue regras de impacto e risco, com revisão humana. O resumo generativo opcional depende de AI_BASE_URL, AI_MODEL e, quando exigida pelo provedor, AI_KEY. Ao habilitá-lo, o relato é enviado ao provedor externo.

## Revisão da triagem local

A aba **Revisar categorias** reúne chamados abertos com sugestão incerta. No atendimento, escolha confirmar ou alterar a categoria e salve a revisão. A equipe pode consultar a sugestão original e o histórico de alterações. Salvar uma nota ou mover o cartão sem selecionar uma categoria mantém a revisão pendente.

Em **Integrações → Testar triagem**, o administrador pode testar um relato sem criar chamados ou enviar o texto a serviços externos. A taxa de correção considera a categoria atual de cada chamado revisado em relação à sugestão original. A seleção de casos incertos impede usar esse percentual como medida geral de acurácia.

## Render

Configure um Web Service Python com build `pip install -r requirements.txt`, início `python -m uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1` e verificação em `/healthz`. Defina ADMIN_TOKEN e DATABASE_URL como segredos no Render. Use uma conexão PostgreSQL com TLS e uma base exclusiva. O esquema é inicializado na partida. A troca de SQLite para PostgreSQL não transfere dados antigos. Sem DATABASE_URL, o processo usa SQLite, indicado para uso local. A demonstração ignora DATABASE_URL.

O [portal de testes](portal/README.md) roda como segundo serviço, com raiz `portal`, a variável SOFTWARE_KEY e o mesmo comando de início, trocando `app:app` por `server:app`. A autorização temporária vale uma hora. Para usar outro domínio, ajuste os endereços em portal/server.py, portal/static/index.html, web/integrations.js e desktop/src/main.rs. Recompile os pacotes antes de distribuir.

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

Use GET /api/v1/check com o token Bearer do software para confirmar a conexão sem enviar chamados. O monitoramento conta protocolos únicos recebidos via API. Reenvios atualizam o horário.  Em **Integrações**, cadastre cada software e copie a chave mostrada uma única vez. A aplicação guarda apenas o hash das chaves de integração. Substituir ou revogar uma chave invalida a anterior imediatamente.

## Integração

Envie pelo servidor do software. Nunca inclua a chave no código do navegador. O servidor identifica o produto pela chave. O [contrato OpenAPI](https://nexo-chamados-dlf.onrender.com/openapi.json) descreve os campos da API.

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

Clique em um card para ver o relato, a justificativa e o histórico. Alterar a prioridade exige uma nota interna. O controle de versão rejeita gravações concorrentes. As revisões não retreinam o modelo automaticamente. Antes de automatizar decisões, compare as sugestões com decisões humanas em amostras anonimizadas de cada software, especialmente incidentes críticos classificados abaixo de imediata.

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
python classificador.py validar
python -m pip install playwright
python -m playwright install chromium
python tests/browser_flow.py
python tests/portal_browser.py
```

Os testes da API usam banco temporário e simulam o provedor de IA. O teste de navegador exercita o painel em 390 e 1440 pixels.

## Segurança da conta

Em **Segurança da conta**, informe a senha atual, escolha uma nova com pelo menos 12 caracteres e confirme. A troca invalida as sessões anteriores e cria uma nova neste dispositivo. **Sair de todos os dispositivos** encerra inclusive a sessão atual. O ícone de saída comum desconecta apenas o dispositivo em uso.

- Cada conta mantém até cinco sessões de 12 horas. Ao abrir uma sexta, o sistema remove uma das mais antigas. O servidor armazena os hashes dos tokens. O cookie usa HttpOnly e SameSite Strict, com Secure no Render.
- As tentativas de autenticação, ativação e alteração de senha compartilham uma janela de cinco minutos, com limite de dez por conta e 60 por endereço de origem. A contagem é por processo e inclui tentativas bem-sucedidas.
- O painel e o portal rejeitam gravações de origem divergente e corpos maiores que 192 KiB, inclusive em transferências por partes. Quando houver corpo, envie JSON com `Content-Type: application/json`. Clientes servidor a servidor podem omitir Origin.
- As respostas impedem enquadramento por outros sites, restringem recursos à própria origem, desativam permissões de câmera, microfone, localização e pagamentos e evitam cache e envio de referências. Em HTTPS o servidor também envia HSTS. Configure o proxy para preservar o Host público e o esquema HTTPS.
- Ao suspeitar de acesso indevido, troque a senha e revise os convites. Se uma chave de software vazar, substitua-a e atualize o servidor de origem. Encerrar sessões pessoais não revoga chaves de integração nem autorizações temporárias do portal já emitidas.

## Arquitetura

| Componente | Responsabilidade |
| --- | --- |
| `app.py`, `storage.py` | API FastAPI, persistência, inicialização das tabelas e entrega do painel |
| `accounts.py`, `portal/guards.py` | Contas, convites, sessões e proteções HTTP compartilhadas |
| `workflow.py`, `sla.py` | Estados, conversas, notas, atribuições, prazos e histórico |
| `analysis_engine.py`, `classificador.py`, `dados/` | Modelo de categoria local, regras de prioridade, resumo e amostras sintéticas |
| `ticket_insights.py` | Busca por similaridade entre os 500 chamados mais recentes. Retorna até cinco sugestões por texto, inclusive de outros softwares da equipe. |
| `web/` | HTML, CSS, JavaScript, ícones e pacotes públicos em `downloads/` |
| `portal/` | Serviço separado para simular o solicitante com autorização temporária |
| `desktop/` | Cliente Rust com Tao para a janela, Wry para WebView2 ou WebKit e empacotamento |
| `tests/` | Testes da API, regras, classificador, downloads e fluxos de navegador |

O cliente não inicia um servidor local nem recebe chaves de integração ou credenciais de banco como configuração. A classificação local roda no servidor Nexo, não no computador do atendente. O provedor generativo é opcional e permanece desativado na implantação atual.

## Compilar o aplicativo

Os pacotes estão em `web/downloads/`. A publicação do site serve os arquivos já gerados. O Render não precisa de Rust para executar a API.

1. Use Rust 1.88 com Cargo, os alvos abaixo, Python 3.11+, Bash, zip, sha256sum, NSIS 3, MinGW-w64 x64 com windres e rcodesign. Para o alvo Apple, configure o SDK do macOS e um linker compatível. As ferramentas devem estar no PATH. O script pressupõe o cache Cargo padrão em `~/.cargo`.
2. Em compilação cruzada, configure `SDKROOT`, `CARGO_TARGET_AARCH64_APPLE_DARWIN_LINKER` e `CC_aarch64_apple_darwin` para o SDK e compilador do seu ambiente. Use `MACOSX_DEPLOYMENT_TARGET=11.0`. Se necessário, configure também o linker GNU de Windows em `CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER`.
3. Para trocar a marca, edite `web/favicon.svg`, copie-o para `portal/static/favicon.svg` e rode `python3 desktop/icons.py` com CairoSVG e Pillow. Os ícones de plataforma já estão incluídos.
4. Execute da raiz do projeto.

```sh
rustup target add x86_64-pc-windows-gnu aarch64-apple-darwin
bash desktop/package.sh
python3 desktop/verify.py
(cd web/downloads && sha256sum -c SHA256SUMS.txt)
```

O script usa Cargo.lock, inclui WebView2Loader.dll no Windows, cria o desinstalador, empacota a aplicação macOS e calcula os hashes. A verificação do Mac confere o ZIP, a arquitetura, as páginas do código e recursos vinculados à assinatura ad hoc. Teste nos dois sistemas antes de liberar. Para uma versão pública assinada, use os certificados do distribuidor, conclua a notarização do Mac e recalcule os hashes dos pacotes finais. Ao mudar a versão, sincronize Cargo.toml, Cargo.lock, Info.plist, instalador, scripts, links do site e este guia.
