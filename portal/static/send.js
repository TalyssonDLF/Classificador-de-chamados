"use strict";
const $=q=>document.querySelector(q);
const form=$("form"), error=$("#error"), submit=$("[type=submit]");
if(location.hash.startsWith("#acesso=")){
  sessionStorage.portal=location.hash.slice(8);
  history.replaceState(null,"","/");
}
function access(){
  const active=Number(sessionStorage.portal?.split(".")[0])>Date.now()/1000;
  $("#locked").hidden=active;
  form.hidden=!active;$("#lookup").hidden=!active;
}
access();
const samples=[
  ["Falha no acesso ao sistema","O sistema está fora do ar para todas as unidades desde o início do expediente.","incident","all","yes","no"],
  ["Erro na prévia de arquivos","A prévia do documento fica em branco, mas conseguimos abrir o arquivo pelo download.","incident","group","no","yes"],
  ["Filtro por filial","Gostaria de filtrar os relatórios por filial antes de exportar a planilha.","improvement","group","no","yes"],
  ["Espaçamento no cabeçalho","O título fica desalinhado em telas pequenas, sem afetar a navegação.","cosmetic","one","no","yes"]
];
const fields=["title","description","kind","impact","blocked","workaround"];
let previous="",protocol="";
document.querySelectorAll(".examples button").forEach((b,i)=>b.onclick=()=>{
  if((form.elements.description.value || form.elements.namedItem("title").value)
    && !confirm("Substituir o conteúdo do formulário por este exemplo?"))return;
  fields.forEach((name,j)=>form.elements.namedItem(name).value=samples[i][j]);
  error.textContent="";
});
form.onreset=()=>{previous="";error.textContent="";};
$("#next").onclick=()=>{
  form.reset();$("#receipt").hidden=true;access();form.elements.namedItem("title").focus();
};
form.onsubmit=async event=>{
  event.preventDefault();
  if(submit.disabled)return;
  const data=Object.fromEntries(new FormData(form));
  for(const field of ["blocked","workaround"])data[field]=data[field]?data[field]==="yes":null;
  const serialized=JSON.stringify(data);
  if(serialized!==previous){
    protocol="TESTE-"+crypto.randomUUID().replaceAll("-","").slice(0,12).toUpperCase();
    previous=serialized;
  }
  data.external_id=protocol;
  const controls=form.querySelectorAll("button,input,textarea,select");
  controls.forEach(control=>control.disabled=true);
  error.textContent="";submit.textContent="Enviando…";
  try{
    const response=await fetch("/send",{method:"POST",headers:{"Content-Type":"application/json",
      Authorization:"Bearer "+sessionStorage.portal},body:JSON.stringify(data)});
    if(response.status===401){delete sessionStorage.portal;access();return;}
    const result=await response.json();
    if(!response.ok){error.textContent=result.detail;return;}
    $("#protocol").textContent="Protocolo "+result.protocol;
    $("h2").textContent=result.priority;
    $("#state").textContent=result.state;
    remember(protocol);
    $("#receipt-title").textContent="Chamado recebido";
    $("#chat").replaceChildren();$("#feedback").hidden=true;
    $("#feedback-error").textContent="";$("#answer").value="";
    form.hidden=true;$("#lookup").hidden=true;$("#receipt").hidden=false;window.scrollTo(0,0);
  }catch{error.textContent="Sem confirmação de envio. Tente novamente sem alterar os campos.";}
  finally{controls.forEach(control=>control.disabled=false);submit.textContent="Enviar chamado →";}
};
let conversation=null;
function remember(id){
  const recent=JSON.parse(localStorage.getItem("recentTests")||"[]");
  const list=[...new Set([id,...recent].filter(Boolean))].slice(0,10);
  localStorage.setItem("recentTests",JSON.stringify(list));
  $("#recent").replaceChildren(...list.map(value=>new Option(value,value)));
}
remember(null);
function display(data){
  conversation=data;
  protocol=data.external_id;
  remember(protocol);
  $("#lookup").hidden=form.hidden=true;
  $("#receipt").hidden=false;
  $("#receipt-title").textContent="Acompanhar chamado";
  $("#protocol").textContent="Protocolo "+protocol;
  $("h2").textContent=data.priority;
  $("#state").textContent=data.state;
  const chat=$("#chat");
  chat.replaceChildren();
  if(!data.messages.length)chat.textContent="Ainda não há mensagens.";
  for(const item of data.messages){
    const title=document.createElement("small"),body=document.createElement("p");
    title.textContent=(item.sender==="team"?"Equipe":"Você")+" · "+new Date(item.created*1000).toLocaleString("pt-BR");
    body.textContent=item.body;chat.append(title,body);
  }
  $("#feedback").hidden=false;
  $("#confirm").hidden=data.state_id!==2;
  $("#reply").textContent=[2,5].includes(data.state_id)?"Reabrir chamado":"Responder";
}
async function follow(action,lookup=false){
  const err=lookup?$("#lookup-error"):$("#feedback-error");
  err.textContent="";
  const id=lookup?$("#number").value.trim().toUpperCase():protocol;
  if(!/^TESTE-[A-F0-9]{12}$/.test(id)){err.textContent="Confira o protocolo.";return;}
  const body={external_id:id,action};
  if(action!=="read"){
    body.version=conversation.version;
    if(action!=="confirm"){
      body.message=$("#answer").value.trim();
      if(!body.message){err.textContent="Escreva uma mensagem para a equipe.";return;}
    }else if(!confirm("Confirmar a solução e encerrar o atendimento?"))return;
  }
  const controls=document.querySelectorAll("button,input,textarea,select");
  controls.forEach(b=>b.disabled=true);
  try{
    const r=await fetch("/followup",{method:"POST",headers:{"Content-Type":"application/json",
      Authorization:"Bearer "+sessionStorage.portal},body:JSON.stringify(body)});
    if(r.status===401){delete sessionStorage.portal;$("#receipt").hidden=true;access();return;}
    const data=await r.json();
    if(!r.ok){err.textContent=data.detail;return;}
    if(lookup||action!=="read")$("#answer").value="";
    $("#feedback-error").textContent="";
    display(data);
  }catch{err.textContent="Conexão interrompida. Atualize a conversa.";}
  finally{controls.forEach(b=>b.disabled=false);}
}
$("#find").onclick=()=>follow("read",true);
$("#update").onclick=()=>follow("read");
$("#reply").onclick=()=>follow([2,5].includes(conversation.state_id)?"reopen":"reply");
$("#confirm").onclick=()=>follow("confirm");
