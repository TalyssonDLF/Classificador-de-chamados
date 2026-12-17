"use strict";
const profiles={admin:"Administrador",editor:"Triagem",viewer:"Consulta"};
let inviteCode=location.hash.startsWith("#convite=")?location.hash.slice(9):"";
let setupCode=location.hash.startsWith("#iniciar=")?location.hash.slice(9):"";
if(location.hash) history.replaceState(null,"","/");
sessionStorage.removeItem("keyNexo");
function flowArt(){
  const paths=[
    "M-10 94H88Q110 94 124 110L204 192Q220 210 244 210H330",
    "M-10 240H330",
    "M-10 386H88Q110 386 124 370L204 288Q220 270 244 270H330",
    "M330 210H416Q440 210 456 192L536 110Q550 94 572 94H670",
    "M330 240H670",
    "M330 270H416Q440 270 456 288L536 370Q550 386 572 386H670"
  ];
  return `<div class="stream" aria-hidden="true"><svg class="network" viewBox="0 0 660 480">
    <defs><pattern id="points" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="10" cy="10" r="1" fill="#aac9ff" opacity=".3"/></pattern></defs>
    <rect width="660" height="480" fill="url(#points)"/>
    ${paths.map((d,i)=>`<path class="wire" d="${d}"/><path class="pulse lane${i%3}" d="${d}" pathLength="100" stroke="${i<3?"#aecbff":["#ff9296","#ffd381","#84e7ce"][i-3]}"/>`).join("")}
    ${[94,240,386].map((y,i)=>`<g transform="translate(${[72,132,72][i]} ${y-23})"><rect width="86" height="46" rx="10" fill="#183970" stroke="#6892da"/>
    <circle cx="16" cy="18" r="5" fill="#9ebfff"/><path d="M30 17h42M30 28h26" stroke="#d3e4ff" stroke-width="4" stroke-linecap="round"/></g>
    <g transform="translate(${[510,452,510][i]} ${y-20})"><rect width="94" height="40" rx="20" fill="#102b58" stroke="${["#ff9296","#ffd381","#84e7ce"][i]}"/><path d="${pathsForBadge(i)}" fill="none" stroke-width="2" stroke-linecap="round" stroke="${["#ff9296","#ffd381","#84e7ce"][i]}"/><path d="M40 20h34" stroke="#d3e4ff" stroke-width="4" stroke-linecap="round"/></g>`).join("")}
    <g class="core"><circle cx="330" cy="240" r="87" fill="#3774df" opacity=".13"/><circle cx="330" cy="240" r="68" stroke="#578ff8" fill="#1d4b9a"/>
    <rect x="284" y="194" width="92" height="92" rx="24" fill="#fafcff"/>
    <path transform="translate(304 214) scale(1.6)" fill="#1958ce" d="M1 9 15 1v9L1 18zM17 22l14-8v9l-14 8zM1 21l30-17v8L1 29z"/></g></svg></div>`;
}
function pathsForBadge(i){
  return ["M15 20l7-7 7 7M15 27l7-7 7 7","M15 24l7-8 7 8","M15 17h14M15 23h14"][i];
}
function login(reason="",mode="login"){
  ++request;
  modal.close();
  ownerFilter="all";data=null;expanded=null;product=0;level=-1;page=0;query="";category=0;order=0;limit=25;
  const setup=mode==="setup", joining=mode==="invite", creating=setup||joining;
  const title=setup?"Primeiro acesso":joining?"Ative seu acesso":"Boas-vindas";
  const intro=setup?"Crie a conta de administrador com a chave ADMIN_TOKEN do Render.":joining?"Use o e-mail do convite e escolha uma senha pessoal.":"Entre com seu e-mail e senha para abrir a fila.";
  app.innerHTML=`<div class="gateway"><div class="splash">
    ${brand}${flowArt()}<div class="motto"><span>Central de chamados</span><h2>Vários sistemas.<br>Uma fila de prioridades.</h2></div></div>
    <div class="entry"><div class="flex between">${brand}${themeSwitch()}</div>
    <form id="login" data-mode="${mode}"><div><h1>${title}</h1><p>${intro}</p></div>
    ${setup?`<label>Chave de administração<input name="code" type="password" required autocomplete="off" maxlength="200"></label>
    <label>Seu nome<input name="name" required autocomplete="name" minlength="2" maxlength="60"></label>`:""}
    <label>E-mail<input name="email" type="email" placeholder="voce@empresa.com" required maxlength="254" autocomplete="username"></label>
    <label>${creating?"Crie uma senha":"Senha"}<span class="pass"><input name="password" type="password" required autocomplete="${creating?"new-password":"current-password"}" minlength="${creating?12:1}" maxlength="128" placeholder="${creating?"Mínimo de 12 caracteres":"Sua senha"}"><button type="button" data-action="reveal">Mostrar</button></span></label>
    <div class="error" role="alert">${esc(reason)}</div>
    <button class="primary">${creating?"Criar conta e entrar":"Entrar"} ${icon("right")}</button>
    ${creating?button("back","Voltar ao login","link"):`<details><summary>Precisa de acesso?</summary><p>Peça um convite ao administrador. Se esqueceu sua senha, peça um novo link de ativação.</p></details>`}
    </form>${downloadLink()}</div></div>`;
  if(setup && setupCode) $('[name="code"]').value=setupCode;
}
async function authenticate(form,payload,submit){
  const mode=form.dataset.mode;
  const initial=submit.innerHTML;
  submit.textContent="Verificando…";
  try{
    if(mode==="invite")payload.code=inviteCode;
    if(payload.code)payload.code=payload.code.trim();
    await api(mode==="login"?"auth/login":"auth/activate","POST",payload);
    setupCode=inviteCode="";
    const gateway=$(".gateway");
    gateway.classList.add("granted");
    gateway.inert=true;
    const delay=matchMedia("(prefers-reduced-motion: reduce)").matches?0:670;
    await Promise.all([api("queue").then(result=>{data=result;}),new Promise(resolve=>setTimeout(resolve,delay))]);
    render();
    $("main").classList.add("welcome");
    portalRequest();
  }catch(e){
    $(".gateway")?.classList.remove("granted");
    if($(".gateway"))$(".gateway").inert=false;
    submit.innerHTML=initial;
    throw e;
  }
}
function people(){
  return `<div class="helpbar">Todos os perfis veem os chamados de todos os softwares. Apenas o administrador gerencia acessos e chaves.</div>
    <div class="directory">${data.members.map(u=>{
      const state=!u.enabled?"Suspenso":u.activated?"Ativo":u.deadline*1000<Date.now()?"Expirado":"Convite pendente";
      return `<div class="member"><div class="flex"><span class="avatar">${esc(u.name[0].toUpperCase())}</span><div><strong>${esc(u.name)}</strong><p>${esc(u.email)}</p></div></div>
      <div><b>${profiles[u.role]}</b><p>${state}</p></div>
      ${u.role==="admin"?"<small>Sua conta</small>":button("manage:"+u.id,"Gerenciar")}</div>`;
    }).join("")}</div>`;
}
function inviteForm(){
  show("Convidar pessoa",`<form id="invite"><label>Nome<input required name="name" minlength="2" maxlength="60"></label>
    <label>E-mail<input name="email" type="email" required maxlength="254"></label>
    <label>Perfil<select name="role"><option value="viewer">Consulta · apenas visualizar</option><option value="editor">Triagem · criar e revisar</option></select></label>
    <p>O acesso inclui todos os softwares. Você receberá um link para enviar à pessoa.</p>
    <div class="error"></div><button class="primary">Gerar convite</button></form>`);
}
function invitation(code){
  show("Convite criado",`<p>Envie este link em particular à pessoa convidada. Ele vale por 24 horas e funciona uma única vez.</p><pre id="secret">${esc(location.origin)}/#convite=${esc(code)}</pre>${button("copy","Copiar convite","primary")}`);
}
function manage(uid){
  const u=data.members.find(m=>m.id===uid);
  const role=u.role==="editor"?"viewer":"editor";
  show("Gerenciar acesso",`<div class="stack"><strong>${esc(u.name)} · ${profiles[u.role]}</strong><p>${esc(u.email)}</p>
    ${button(role+":"+uid,"Alterar para "+profiles[role])}
    ${button("reset:"+uid,u.enabled?"Gerar novo link de ativação":"Reativar com novo convite")}
    ${u.enabled?button("disable:"+uid,"Suspender acesso","secondary danger"):""}
    <p>As alterações encerram as sessões desta conta. Um novo link invalida a senha anterior.</p></div>`);
}

function securityForm(){
  show("Segurança da conta",`<form id="security">
    <p>Trocar a senha encerra as outras sessões. Você continua conectado neste dispositivo.</p>
    <label>Senha atual<input name="current_password" type="password" required maxlength="128" autocomplete="current-password"></label>
    <label>Nova senha<input name="new_password" type="password" required minlength="12" maxlength="128" autocomplete="new-password" placeholder="Pelo menos 12 caracteres"></label>
    <label>Confirme a nova senha<input name="confirmation" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label>
    <div class="error" role="alert"></div><button class="primary">Alterar senha</button>
    <hr>${button("logout-all","Sair de todos os dispositivos","secondary danger")}
    <small>Esta opção também encerra a sessão atual.</small></form>`);
}
function downloadLink(){
  return window.nexoDesktop?"":button("downloads",icon("download")+"Baixar Nexo","link download-link");
}
function downloadDialog(){
  show("Baixar Nexo",`<p>Versão 1.0.0 · Use a mesma conta e os mesmos chamados do site. Requer internet.</p>
    <div class="platforms">
      <a download href="/downloads/Nexo-1.0.0-Windows-x64.exe">${icon("download")}<span>Windows 10 e 11<small>Instalador EXE · x64 · requer WebView2</small></span></a>
      <a download href="/downloads/Nexo-1.0.0-macOS-arm64.zip">${icon("download")}<span>macOS · Apple Silicon<small>ZIP · Mac com chip M1 ou posterior</small></span></a>
    </div>
    <p>No Windows, execute o instalador. No Mac, extraia o ZIP e mova Nexo para Aplicativos.</p>
    <p>Versão de teste sem assinatura de distribuidor. Se o sistema bloquear a abertura, use a versão web.</p>
    <a href="/downloads/SHA256SUMS.txt" download>Baixar códigos de verificação SHA-256</a>`);
}
