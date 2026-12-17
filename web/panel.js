"use strict";
const $ = selector => document.querySelector(selector);
const app = $("#app"), modal = $("#modal");
const esc = value => String(value).replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[c]);

const paths = {
  review:"M4 3h13v9M4 3v18h8M7 7h7M7 11h4M14 17l3 3 5-7",
  download:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  clock:"M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0 M12 7v5l4 2",
  board:"M3 4h18v16H3z M9 4v16 M15 4v16 M5 8h2 M11 12h2 M17 8h2",
  people:"M15 21v-2a6 6 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M17 4a4 4 0 0 1 0 7 M18 14q4 1 4 7",
  sun:"M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5L19 19 M5 19l1.5-1.5 M17.5 6.5L19 5",
  moon:"M20.8 14A9 9 0 0 1 10 3.2 9 9 0 1 0 20.8 14Z",
  refresh:"M3 10a9 9 0 0 1 15-4l2 2 M20 3v5h-5 M21 14a9 9 0 0 1-15 4l-2-2 M4 21v-5h5",
  inbox:"M3 14l3-9h12l3 9v6H3z M3 14h5l2 3h4l2-3h5",
  progress:"M12 3a9 9 0 1 1-9 9 M4 8l1-2 M8 4l1-.5 M12 8v5l3 2",
  check:"M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9 M8 12l3 3 5-6",
  plug:"M14 8l-7 7 3 3a4 4 0 0 0 6-1l3-4z M16 10l4-4 M12 7l4-4 M9 17l-5 5",
  plus:"M5 12h14 M12 5v14",close:"M6 6l12 12 M18 6L6 18",menu:"M3 6h18 M3 12h18 M3 18h18",
  search:"M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0 M15 15l6 6",
  sort:"M7 20V4L3 8 M7 4l4 4 M17 4v16l4-4 M17 20l-4-4",
  filter:"M3 6h18 M6 12h12 M9 18h6",down:"M6 9l6 6 6-6",right:"M10 7l5 5-5 5",
  exit:"M10 4H4v16h6 M10 12h11l-4-4 M21 12l-4 4",
  p0:"M5 12l7-7 7 7 M5 19l7-7 7 7",p1:"M5 16l7-8 7 8",
  p2:"M5 9h14 M5 15h14",p3:"M5 8l7 8 7-8",
  atlas:"M3 19L12 4l9 15h-5l-4-7-4 7z",
  orbit:"M19 12a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M3 20L21 4",
  vertice:"M3 5l9 15 9-15 M9 5l3 5 3-5"
};
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const brand = `<div class="brand"><svg viewBox="0 0 32 32" fill="var(--accent)" aria-hidden="true"><path d="M1 9 15 1v9L1 18zM17 22l14-8v9l-14 8zM1 21l30-17v8L1 29z"/></svg>Nexo</div>`;
function themeSwitch(){
  const label=document.documentElement.dataset.theme==="dark"?"Usar modo claro":"Usar modo escuro";
  return `<button type="button" class="appearance" data-theme-switch title="${label}" aria-label="${label}">${icon("moon")}${icon("sun")}</button>`;
}
const logos = {"Atlas Pay":"atlas", Orbit:"orbit","Vértice ERP":"vertice"};
function logo(p){
  const symbol = Object.prototype.hasOwnProperty.call(logos,p.name) ? icon(logos[p.name]) : esc(p.name[0].toUpperCase());
  return `<span class="logo l${p.id%5}">${symbol}</span>`;
}
const date = seconds => new Date(seconds*1000).toLocaleString("pt-BR");
function age(seconds){
  const mins = Math.floor((Date.now()/1000-seconds)/60);
  if(mins<1) return "Agora";
  if(mins<60) return `há ${mins} min`;
  if(mins<1440) return `há ${Math.floor(mins/60)} h`;
  return `há ${Math.floor(mins/1440)} d`;
}
const options = (labels,current) => labels.map((name,i) =>
  `<option value="${i}" ${i===current?"selected":""}>${esc(name)}</option>`).join("");
const button = (action,label,css="secondary") => `<button type="button" class="${css}" data-action="${action}">${label}</button>`;
let data, page=0, product=0, level=-1, query="", category=0, order=0, limit=25;
let expanded=null, timer, request=0;
const categories=["Categorias","Acesso","Cobrança","Erro","Solicitação"];
const impact={unknown:"Não informado",one:"Uma pessoa",group:"Um grupo",all:"Todos"};
const risk={none:"Nenhum informado",security:"Segurança",data_loss:"Perda de dados",financial:"Financeiro"};
const kind={unknown:"Não informado",incident:"Falha",improvement:"Melhoria",cosmetic:"Visual"};
const yes = v=>v==null?"Não informado":v?"Sim":"Não";
const findProduct = id => data.products.find(p=>p.id===id);
function message(s){
  clearTimeout(timer);
  $("#toast").textContent=s;
  timer=setTimeout(()=>$("#toast").textContent="",4500);
}
async function api(url,method="GET",body){
  const r=await fetch("/api/"+url,{method,headers:{"X-Nexo":"panel",
    "Content-Type":"application/json"},body:JSON.stringify(body)});
  const result=await r.json().catch(()=>null);
  if(!r.ok){
    const detail=typeof result?.detail==="string" ? result.detail
      : "O servidor não conseguiu concluir a operação. Tente novamente em instantes.";
    if(r.status===401 && data) login(detail);
    throw Error(detail);
  }
  if(result===null) throw Error("O servidor enviou uma resposta inválida. Tente novamente em instantes.");
  return result;
}
async function reload(background=false){
  const id=++request;
  const fresh=await api("queue");
  if(id!==request || !data) return;
  if(background && (expanded || modal.open || $("aside.open") || document.activeElement.matches("input,select,textarea,button") && page!==SLA)) return;
  if(background && JSON.stringify(data)===JSON.stringify(fresh)) return;
  data=fresh;
  render();
}
function navigate(target,pid=0){
  slaFilter=0;ownerFilter="all";page=target;product=pid;level=-1;query="";category=0;order=0;limit=25;expanded=null;
  render();
  window.scrollTo(0,0);
}
function render(){
  const isAdmin=data.user.role==="admin", write=data.user.role!=="viewer";
  const screens=[...data.states.slice(0,3),"Integrações","Acessos","Kanban",...data.states.slice(3),"Central de SLA","Revisar categorias"];
  const pages=[0,5,SLA,REVIEW,1,6,7,2,8,...(isAdmin?[3,4]:[])];
  if(!pages.includes(page))page=0;
  const nav=pages.map(i=>button("nav:"+i,
    icon(["inbox","progress","check","plug","people","board","progress","check","check","clock","review"][i])+screens[i]+
    (i===REVIEW?`<span class="count">${data.tickets.filter(needsReview).length}</span>`:i===SLA && data.tickets.some(t=>t.sla.escalated)?`<span class="count sla-breached">${data.tickets.filter(t=>t.sla.escalated).length}</span>`:statesByPage[i]===undefined?"":`<span class="count">${data.tickets.filter(t=>t.state===statesByPage[i]).length}</span>`),page===i?"active":"")).join("");
  const products=data.products.map(p=>button("product:"+p.id,logo(p)+
    `<span class="trunc">${esc(p.name)}</span><span class="count">${data.tickets.filter(t=>t.product===p.id && (page===SLA?t.sla.resolved_at==null:workPage()?inView(t):t.state===0)).length}</span>`,
    "product "+(product===p.id?"active":""))).join("");
  app.innerHTML=`<aside>${brand}<div class="caption">Atendimento</div><nav>${nav}</nav>
    <hr><div class="caption">Softwares</div>${products}
    ${isAdmin?button("add",icon("plus")+"Adicionar software","product"):""}
    <div class="bottom">${downloadLink()}${button("security","Segurança da conta","link account-security")}<div class="account"><span class="avatar">${esc(data.user.name[0].toUpperCase())}</span><div class="trunc">${esc(data.user.name)}<br><small>${profiles[data.user.role]}</small></div>
    <button aria-label="Sair" title="Sair" data-action="exit">${icon("exit")}</button></div></div></aside>
    <main><header><button class="mobile" aria-label="Menu" data-action="menu">${icon("menu")}</button>
    <span class="hide">Atendimento</span><span class="hide">${icon("right")}</span>
    <strong>${screens[page]}</strong>
    <button class="sync" aria-label="Atualizar fila" data-action="refresh">${icon("refresh")}<span class="hide">Atualizar fila</span></button>${themeSwitch()}</header>
    <section class="${page===BOARD?"board-page":""}"><div class="flex between"><div><h1>${product&&page!==SLA?esc(findProduct(product).name):screens[page]}</h1>
    <p>${["Revise os chamados e defina o que corrigir primeiro.","Acompanhe as correções em curso.","Consulte o histórico de correções.","Conecte softwares e acompanhe os envios pela API.","Convide pessoas e controle as permissões da equipe.",write?"Arraste para mudar a etapa ou abra o card para responder.":"Abra um card para consultar o histórico.","Acompanhe os pedidos de informação enviados.","Confira as correções antes de resolver.","Consulte ou reabra atendimentos concluídos.","Monitore a primeira resposta e a resolução por equipe e software.","Confirme ou corrija sugestões incertas de chamados abertos."][page]}</p></div>
    ${page===SLA?(isAdmin?button("sla-config","Regras de SLA","primary"):""):page===4?button("invite",icon("plus")+"Convidar","primary"):!write || (!isAdmin&&!data.products.length)?"":page===3 || !data.products.length?button("add",icon("plus")+"Novo software","primary"):button("new",icon("plus")+"Novo chamado","primary")}</div>
    ${page===SLA?slaCenter():page===4?people():page===3?integrations():`<div class="tabs"></div><div class="tools">
    <label class="search">${icon("search")}<input id="search" type="search" aria-label="Buscar chamados" placeholder="Buscar por título, resumo ou ID" value="${esc(query)}"><kbd>/</kbd></label>
    ${workFilter()}<label>${icon("filter")}<select id="category" aria-label="Categoria">${options(categories,category)}</select></label>
    <label>${icon("sort")}<select id="order" aria-label="Ordenação">${options(["Prioridade","Mais recentes","Mais antigos"],order)}</select></label>
    </div><div id="cards"></div>`}</section></main>`;
  if(workPage()) cards();
}
const clean = str=>str.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"");
function cards(){
  const matches=data.tickets.filter(t=>inView(t) && ownership(t) && (!product||product===t.product) &&
    (!category||t.category===categories[category]) &&
    clean([t.title,t.summary,"#"+t.external_id,findProduct(t.product).name].join(" ")).includes(clean(query.trim())));
  if(!data.products.length){
    $(".tools").hidden=true;
    $(".tabs").hidden=true;
    $("#cards").innerHTML=data.user.role==="admin"?`<div class="launch box"><h2>Configure sua central</h2>
      <p>Comece conectando um software ou convidando alguém da equipe.</p>
      <div class="grid">${button("add",icon("plug")+"Cadastrar software","secondary")}${button("invite",icon("people")+"Convidar pessoa","secondary")}</div></div>`:
      '<div class="box empty">Aguardando o administrador cadastrar o primeiro software.</div>';
    return;
  }
  $(".tabs").innerHTML=["Todos",...data.priorities].map((name,i)=>button("level:"+(i-1),
    (i?icon("p"+(i-1)):"")+name+`<span>${i?matches.filter(t=>t.level===i-1).length:matches.length}</span>`,level===i-1?"active":"")).join("");
  const visible=matches.filter(t=>level<0||t.level===level);
  if(order) visible.sort((a,b)=>(order===1?1:-1)*(b.created-a.created));
  if(page===BOARD)return drawBoard(visible);
  $("#cards").innerHTML=visible.slice(0,limit).map(t=>{
    const p=findProduct(t.product),open=expanded?.id===t.id;
    return `<article class="priority-${t.level}"><button class="card" data-action="ticket:${t.id}" aria-expanded="${open}">
      <span class="meta">${logo(p)}<b class="trunc">${esc(p.name)}</b>
      <span class="trunc">#${esc(t.external_id)}</span><span class="hide">· ${esc(t.category)}</span> ·<time title="${date(t.created)}">${age(t.created)}</time>
      <span class="pill p${t.level}">${icon("p"+t.level)}${data.priorities[t.level]}</span></span>
      ${page===REVIEW?`<small>${labels[t.state]} · Sugestão local · ${esc(t.category)}</small>`:""}<h2>${esc(t.title)}</h2><p>${esc(t.summary)}</p>${attributes(t)}${icon("down")}</button>
      ${open?details(t):""}</article>`;
  }).join("") || `<div class="box empty"><h2>${data.products.length?"Nenhum chamado nesta seleção":"Conecte seu primeiro software"}</h2>
    <p>${data.products.length?"Os chamados que atenderem aos filtros aparecerão aqui.":"Cadastre o software para receber chamados pela API ou lançar manualmente."}</p>
    ${data.products.length?button("clear","Limpar filtros"):button("add","Cadastrar software")}</div>`;
  if(visible.length>limit) $("#cards").insertAdjacentHTML("beforeend",button("more","Mostrar mais"));
}
function details(t){
  const {ticket:x,analysis:a,events,ai}=expanded;
  const source={local:"Resumo extrativo local",ready:"Resumo da IA",pending:"Resumo local · IA em processamento",failed:"Resumo local · IA indisponível"}[ai];
  return `<div class="details"><div class="reading"><h3>${source}</h3><p>${esc(a.summary)}</p>
    ${a.explanation?`<p>${esc(a.explanation)}</p>`:""}
    <strong>Sugestão inicial · ${data.priorities[a.level]}</strong><p>${esc(a.reason)}</p></div>
    ${t.sla?`<div class="sla-detail"><h3>Prazos de atendimento</h3>
      <div class="sla-pair">${slaGoal(t.sla,"response")}${slaGoal(t.sla,"resolution")}</div>
      <small>Horas corridas. Reabrir reinicia apenas o prazo de resolução.</small></div>`:""}
    <h3>Relato original</h3><p>${esc(x.description)}</p>
    <p>${t.reviewed?`Categoria revisada · <strong>${esc(t.category)}</strong><br>`:""}
    Sugestão original · ${esc(a.category)}${t.uncertain?" (revisar)":""}<br>
    Tipo · ${kind[x.kind]} &nbsp; Alcance · ${impact[x.impact]} &nbsp; Bloqueio · ${yes(x.blocked)}<br>
    Alternativa · ${yes(x.workaround)} &nbsp; Risco · ${risk[x.risk]}</p>
    <section class="related-tickets" aria-label="Chamados semelhantes">
      <div class="flex between"><h3>Ocorrências semelhantes</h3>
      ${button("similar:"+t.id,"Buscar semelhantes","secondary")}</div>
      <div id="related-results" aria-live="polite"><small>Compare com chamados anteriores para acelerar o diagnóstico.</small></div>
    </section>
    ${conversationView(expanded.messages)}
    ${canEdit()?reviewForm(t):""}
    ${events.length?"<hr><h3>Histórico</h3>":""}
    ${events.map(e=>`<p><small>${date(e.created)}</small><br>${esc(e.note)}</p>`).join("")}</div>`;
}
function show(title,content){
  modal.innerHTML=`<div class="flex between"><h2>${title}</h2><button data-action="close" aria-label="Fechar">${icon("close")}</button></div>${content}`;
  if(!modal.open) modal.showModal();
}
modal.onclose=()=>{
  if(modal.classList.contains("sheet"))expanded=null;
  modal.classList.remove("sheet");modal.replaceChildren();
};
function showKey(key){
  show("Chave de integração",`<p>Copie agora e guarde no servidor do software. Esta chave não será exibida novamente.</p>
    <pre id="secret">${esc(key)}</pre>${button("copy","Copiar chave","primary")}`);
}
function createForm(preview=false){
  const select=(name,label,items)=>`<label>${label}<select name="${name}">${Object.entries(items).map(([k,v])=>`<option value="${k}">${v}</option>`).join("")}</select></label>`;
  const bool={"unknown":"Não informado",true:"Sim",false:"Não"};
  show(preview?"Testar triagem local":"Novo chamado",`<form id="${preview?"preview":"manual"}">
    ${preview?"<p>Use um exemplo fictício. O teste não cria chamado nem inicia o SLA.</p>":`<label>Software<select name="product">${data.products.map(p=>`<option value="${p.id}" ${p.id===product?"selected":""}>${esc(p.name)}</option>`).join("")}</select></label>`}
    <label>Título<input name="title" required minlength="3" maxlength="160"></label>
    <label>Descrição<textarea name="description" rows="4" required minlength="5" maxlength="12000"></textarea></label>
    <div class="grid">${select("kind","Tipo",kind)}${select("impact","Alcance",impact)}
    ${select("blocked","Bloqueia o uso?",bool)}${select("workaround","Existe alternativa?",bool)}</div>
    ${select("risk","Risco",risk)}<div class="error"></div><button class="primary">${preview?"Analisar exemplo":"Criar chamado"}</button>
    ${preview?'<div id="prediction" aria-live="polite"></div>':""}</form>`);
}
async function action(value){
  const [cmd,raw]=value.split(":"),id=Number(raw);
  switch(cmd){
    case "preview": createForm(true);break;
    case "sla-config": slaSettings();break;
    case "sla-filter": slaFilter=id;limit=25;render();break;
    case "sla-more": limit+=25;render();break;
    case "security": securityForm();break;
    case "downloads": downloadDialog();break;
    case "logout-all":
      await api("auth/logout-all","POST");login("Todas as sessões foram encerradas.");break;
    case "exit": await api("auth/logout","POST");login();break;
    case "reveal":{
      const field=$(".pass input");
      field.type=field.type==="password"?"text":"password";
      $(".pass button").textContent=field.type==="password"?"Mostrar":"Ocultar";
      break;
    }
    case "back": inviteCode=setupCode="";login();break;
    case "invite":inviteForm();break;
    case "manage":manage(id);break;
    case "disable":case "reset":case "viewer":case "editor":{
      if(!confirm("Confirmar alteração de acesso para "+data.members.find(u=>u.id===id).email+"?"))return;
      const result=await api("accounts/"+id+"/"+cmd,"POST");
      if(result.code)invitation(result.code);else modal.close();
      await reload();break;
    }
    case "portal":await launchPortal(!window.nexoDesktop);break;
    case "check":checkForm(id);break;
    case "snippet":case "endpoint":{
      const el=$("#"+cmd);
      try{await navigator.clipboard.writeText(el.textContent);message("Copiado");}
      catch{window.getSelection().selectAllChildren(el);}
      break;
    }
    case "menu":
      $("aside").classList.toggle("open");
      if($(".shade")) $(".shade").remove();
      else app.insertAdjacentHTML("beforeend",'<div class="shade" data-action="menu"></div>');
      break;
    case "nav": navigate(id);break;
    case "product": navigate(workPage()||page===SLA?page:0,product===id?0:id);break;
    case "level": level=id;expanded=null;limit=25;cards();break;
    case "clear": navigate(page);break;
    case "more": limit+=25;cards();break;
    case "refresh":{
      const sync=$(".sync");
      sync.classList.add("busy");
      try{expanded=null;await reload();message("Fila atualizada");}
      finally{sync.classList.remove("busy");}
      break;
    }
    case "step":quickStep(id);break;
    case "similar":{
      const slot=$("#related-results");
      if(!slot)return;
      slot.textContent="Buscando ocorrências...";
      try{
        const result=await api("tickets/"+id+"/similar");
        if(!slot.isConnected)return;
        slot.innerHTML=result.similar.length
          ? result.similar.map(item=>`<div class="related-item">
              <strong>#${item.id} · ${esc(item.title)}</strong>
              <small>${esc(item.state)} · Similaridade ${Math.round(item.score*100)}%</small>
            </div>`).join("")
          : "<p>Nenhuma ocorrência semelhante encontrada entre os chamados recentes.</p>";
      }catch(error){if(slot.isConnected)slot.textContent=error.message;}
      break;
    }
    case "ticket":{
      if(page===BOARD||page===SLA)return openSheet(id);
      const detail=expanded?.id===id?null:await api("tickets/"+id);
      if(detail && detail.version!==data.tickets.find(t=>t.id===id).version){
        expanded=null;await reload();message("Chamado atualizado. Abra novamente.");break;
      }
      expanded=detail?{id,...detail}:null;
      if(workPage()){
        cards();
        const card=$( `[data-action="ticket:${id}"]`);
        card?.focus({preventScroll:true});
        if(expanded) card?.scrollIntoView({block:"start",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});
      }
      break;
    }
    case "add": show("Adicionar software",`<form id="add"><label>Nome do software<input name="name" required minlength="2" maxlength="48"></label>
      <div class="error"></div><button class="primary">Cadastrar e gerar chave</button></form>`);break;
    case "new": createForm();break;
    case "close": modal.close();break;
    case "copy":
      try{await navigator.clipboard.writeText($("#secret").textContent); $('[data-action="copy"]').textContent="Copiada";}
      catch{window.getSelection().selectAllChildren($("#secret"));}
      break;
    case "rotate":case "revoke":{
      const p=findProduct(id);
      if(p.active && !confirm("A chave atual de "+p.name+" deixará de funcionar. "+(p.name==="Portal de testes"?"Para voltar a enviar, será preciso atualizar SOFTWARE_KEY no serviço nexo-portal-dlf do Render. ":"")+"Continuar?")) return;
      const result=await api("products/"+id+"/key?revoke="+(cmd==="revoke"),"POST");
      if(result.key) showKey(result.key);
      await reload();break;
    }
  }
}
document.addEventListener("click",event=>{
  const target=event.target.closest("[data-action]");
  if(target) action(target.dataset.action).catch(e=>message(e.message));
});
document.addEventListener("keydown",event=>{
  if(event.key==="/" && !modal.open && $("#search") && !event.target.matches("input,select,textarea")){
    event.preventDefault();$("#search").focus();
  }
});
app.oninput=event=>{
  const {id,value}=event.target;
  if(page===SLA && ["ownership","sla-product"].includes(id)){
    if(id==="ownership")ownerFilter=value;
    else product=Number(value);
    limit=25;render();return;
  }
  if(!["search","category","order","ownership"].includes(id))return;
  if(id==="search") query=value;
  if(id==="ownership")ownerFilter=value;
  if(id==="category") category=Number(value);
  if(id==="order") order=Number(value);
  limit=25;expanded=null;cards();
};
document.addEventListener("submit",async event=>{
  event.preventDefault();
  const form=event.target, submit=event.submitter || form.querySelector("button:not([type=button])");
  if(submit.disabled)return;
  const payload=Object.fromEntries(new FormData(form));
  submit.disabled=true;
  try{
    if(["manual","preview"].includes(form.id)){
      for(const field of ["blocked","workaround"]) payload[field]=payload[field]==="unknown"?null:payload[field]==="true";
      if(form.id==="preview")return await previewTicket(form,payload);
    }
    if(form.id==="sla-rules")await saveRules(form,payload);
    if(form.id==="security"){
      if(payload.confirmation!==payload.new_password)throw Error("A confirmação da senha não confere.");
      delete payload.confirmation;
      await api("auth/password","POST",payload);
      modal.close();message("Senha alterada. Outras sessões encerradas.");return;
    }
    if(form.id==="login")return await authenticate(form,payload,submit);
    if(form.id==="check")return await verifyKey(form,payload);
    if(form.id==="invite")invitation((await api("accounts","POST",payload)).code);
    if(form.id==="add"){
      const result=await api("products","POST",payload);
      showKey(result.key);
    }
    if(form.id==="manual"){
      const pid=payload.product;delete payload.product;
      payload.external_id="M-"+Array.from(crypto.getRandomValues(new Uint8Array(6)),b=>b.toString(16).padStart(2,"0")).join("");
      await api("manual/"+pid,"POST",payload);
      modal.close();navigate(0);message("Chamado criado");
    }
    if(form.id==="review"){
      const state=Number(payload.state);
      await api("tickets/"+form.dataset.ticket,"PATCH",{level:Number(payload.level),state,
        version:expanded.version,category:payload.category||null,note:payload.note,reply:payload.reply||"",
        owner:Number(payload.owner)||null,followup:payload.followup||""});
      if(modal.open)modal.close();
      expanded=null;message((payload.reply?.trim()?"Resposta publicada":"Revisão salva")+" · "+labels[state]);
    }
    await reload();
  }catch(e){
    const error=form.querySelector(".error");
    if(error) error.textContent=e.message;
    else message(e.message);
  }finally{submit.disabled=false;}
});
async function start(){
  try{
    if(inviteCode)return login("","invite");
    const status=await api("auth/status");
    if(status.setup)return login("","setup");
    data=await api("queue");render();portalRequest();
  }catch(e){login(e.message==="Entre para acessar o painel."?"":e.message);}
}
document.addEventListener("DOMContentLoaded",start);
setInterval(()=>{
  if(data && !document.hidden && !expanded && !dragging && !modal.open && !$("aside.open"))
    reload(true).catch(()=>message("Não foi possível atualizar a fila"));
},30000);
