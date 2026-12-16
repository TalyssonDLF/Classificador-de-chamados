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
  form.hidden=!active;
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
    form.hidden=true;$("#receipt").hidden=false;window.scrollTo(0,0);
  }catch{error.textContent="Sem confirmação de envio. Tente novamente sem alterar os campos.";}
  finally{controls.forEach(control=>control.disabled=false);submit.textContent="Enviar chamado →";}
};
