"use strict";
function integrations(){
  const products=data.products;
  const url=location.origin+"/api/v1/tickets";
  const snippet=`curl -X POST '${url}' \\
  -H "Authorization: Bearer $SOFTWARE_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"external_id":"INC-145","title":"Erro no checkout","description":"Ninguém consegue pagar.","impact":"all","blocked":true,"workaround":false}'`;
  const portal=products.find(p=>p.name==="Portal de testes" && p.active);
  const reviewed=data.tickets.filter(t=>t.reviewed);
  const changed=reviewed.filter(t=>t.category!==t.suggested).length;
  const rate=reviewed.length?(changed/reviewed.length).toLocaleString("pt-BR",{style:"percent",maximumFractionDigits:1}):"";
  return `<div class="box portal"><div><h3>Triagem local</h3>
    <p>${data.tickets.filter(needsReview).length} para revisar · ${reviewed.length} revisados · ${changed} com categoria corrigida${rate?" ("+rate+" dos revisados)":""}</p>
    <small>Simule um relato sem alterar a fila.</small></div>
    ${button("preview","Testar triagem")}</div>${portal?`<div class="box portal"><div><h3>Simular um chamado</h3>
    <p>Envie dados fictícios e confira a prioridade na fila real.</p></div>
    ${button("portal","Abrir portal de testes ↗","primary")}</div>`:""}<div class="connections"><div>
    <h2>Softwares conectados <small>· ${products.length}</small></h2>
    ${products.map(p=>`<article class="connection"><div class="flex between"><h3>${logo(p)} ${esc(p.name)}</h3>
    <span class="tag ${p.active?"live":""}">${p.active?"Chave ativa":"Sem chave"}</span></div>
    <div class="connection-data"><div><small>Chamados via API</small><strong>${p.total}</strong></div>
    <div><small>Último envio</small><strong title="${p.latest?date(p.latest):""}">${p.latest?age(p.latest):"Aguardando envio"}</strong></div></div>
    <div class="flex">${p.active?button("check:"+p.id,"Testar chave"):""}
    ${button("rotate:"+p.id,p.active?"Substituir":"Gerar chave")}
    ${p.active?button("revoke:"+p.id,"Revogar","danger"):""}</div></article>`).join("")||
    '<div class="box empty"><h3>Nenhuma conexão</h3><p>Adicione o primeiro software para gerar uma chave exclusiva.</p></div>'}
    <small>Contagem desde a ativação do monitoramento. Lançamentos manuais e reenvios não aumentam o total.</small></div>
    <div class="box guide"><h2>Receber chamados</h2>
    <ol><li>Cadastre o software e guarde a chave no servidor de origem.</li>
    <li>Use a chave como token Bearer e envie o chamado em JSON.</li>
    <li>Confirme o último envio no painel.</li></ol>
    <div class="flex between"><strong>POST</strong>${button("endpoint","Copiar URL","link")}</div>
    <code id="endpoint">${esc(url)}</code>
    <details><summary>Exemplo em cURL</summary><p>Defina SOFTWARE_KEY no servidor. Este exemplo cria um chamado real.</p>
    <pre id="snippet">${esc(snippet)}</pre>${button("snippet","Copiar exemplo")}</details>
    <details><summary>Campos e respostas</summary>
    <p>Obrigatórios · external_id, title e description. Use um identificador único por software.</p>
    <p>Opcionais · impact, blocked, workaround, kind e risk.</p>
    <p>201 · Criado<br>200 · Já recebido<br>401 · Chave inválida<br>409 · ID em conflito<br>422 · Revise os campos</p>
    <a href="/openapi.json" target="_blank" rel="noopener">Contrato OpenAPI</a></details>
    <p>Classificação local ativa · ${data.ai?"IA generativa configurada":"Resumo local · IA generativa desativada"}</p></div></div>`;
}
function checkForm(id){
  show("Testar conexão",`<form id="check" data-pid="${id}"><p>Verifique a chave de ${esc(findProduct(id).name)} sem criar um chamado. A chave não será salva.</p>
  <label>Chave de integração<input name="token" type="password" required autocomplete="off"></label>
  <div class="error"></div><button class="primary">Verificar chave</button></form>`);
}
async function verifyKey(form,payload){
  const result=await fetch("/api/v1/check",{headers:{Authorization:"Bearer "+payload.token.trim()},credentials:"omit"});
  form.reset();
  if(!result.ok) throw Error("A chave não foi validada. Verifique se foi revogada ou substituída.");
  const {product}=await result.json();
  if(product!==findProduct(Number(form.dataset.pid)).name)throw Error("A chave pertence a outro software.");
  show("Conexão verificada",`<p>O servidor reconheceu a chave de ${esc(product)}.</p>`);
}

async function launchPortal(newTab){
  const target=newTab?window.open("about:blank","_blank"):null;
  if(target) target.opener=null;
  try{
    const {access}=await api("portal","POST");
    const url="https://nexo-portal-dlf.onrender.com/#acesso="+encodeURIComponent(access);
    if(target)target.location.replace(url);
    else location.assign(url);
  }catch(e){
    target?.close();
    message(e.message);
  }
}
function portalRequest(){
  if(new URLSearchParams(location.search).get("portal")!=="1")return;
  history.replaceState(null,"","/");
  if(data.user.role==="admin")launchPortal(false);
  else message("Apenas administradores podem abrir o portal de testes.");
}

async function previewTicket(form,payload){
  const slot=form.querySelector("#prediction");
  slot.textContent="Analisando…";
  form.querySelector(".error").textContent="";
  const fingerprint=JSON.stringify([...new FormData(form)]);
  try{
    const result=await api("triage/preview","POST",{...payload,external_id:"preview"});
    if(!form.isConnected || JSON.stringify([...new FormData(form)])!==fingerprint){
      slot.textContent="O exemplo mudou. Analise novamente.";return;
    }
    const [reply,solve]=data.sla_policy[result.level];
    slot.innerHTML=`<div class="reading"><h3>${esc(result.category)} · ${data.priorities[result.level]}</h3>
      <p>${result.uncertain?"Revisão de categoria recomendada. ":""}${esc(result.reason)}</p>
      <strong>Resumo local</strong><p>${esc(result.summary)}</p>
      <small>Metas para chamados integrados · resposta em ${reply} h · resolução em ${solve} h</small></div>`;
    slot.scrollIntoView({block:"nearest"});
  }catch(e){slot.textContent="";throw e;}
}
document.addEventListener("input",event=>{
  if(event.target.closest("#preview"))$("#prediction").replaceChildren();
});
