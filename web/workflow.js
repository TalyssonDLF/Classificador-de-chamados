"use strict";
// Índices 3 e 4 da navegação continuam reservados para integrações e contas.
const REVIEW=10, BOARD=5, statesByPage={0:0,1:1,2:2,6:3,7:4,8:5};
const columns=[0,1,3,4,2];
const labels=["Triagem","Em andamento","Resolvidos","Aguardando retorno","Em validação","Encerrados"];
const needsReview=t=>t.uncertain && ![2,5].includes(t.state);
const workPage=()=>page===REVIEW || page===BOARD || Object.prototype.hasOwnProperty.call(statesByPage,page);
const inView=t=>page===REVIEW?needsReview(t):page===BOARD?t.state!==5:t.state===statesByPage[page];
const canEdit=()=>data.user.role!=="viewer";
const currentAgent=t=>data.agents.find(a=>a.id===t.owner);
const byId=id=>data.tickets.find(t=>t.id===id);
let ownerFilter="all",dragging=null;
function isLate(t){
  return t.followup && t.followup<new Date().toLocaleDateString("sv-SE");
}
function ownership(t){
  return ownerFilter==="all" || (ownerFilter==="mine" && t.owner===data.user.id)
    || (ownerFilter==="none" && !currentAgent(t)) || (ownerFilter==="late" && isLate(t));
}
function workFilter(){
  return `<label>${icon("people")}<select id="ownership" aria-label="Acompanhamento">
    ${[["all","Toda a equipe"],["mine","Meus chamados"],["none","Sem responsável"],["late","Retorno atrasado"]].map(([v,label])=>
      `<option value="${v}" ${ownerFilter===v?"selected":""}>${label}</option>`).join("")}</select></label>`;
}
function attributes(t){
  const agent=currentAgent(t);
  return `<span class="assignment">\n    ${slaBadge(t)}
    <span>${icon("people")} ${agent?esc(agent.name):"Sem responsável"}</span>
    ${needsReview(t)?'<span class="sla-badge sla-warning">Revisar categoria</span>':""}
    ${t.followup?`<span class="${isLate(t)?"danger":""}">Retorno ${t.followup.split("-").reverse().join("/")}</span>`:""}
    ${t.last_sender==="requester" && t.state!==5?'<span class="incoming">Retorno recebido</span>':""}
    </span>`;
}
function drawBoard(visible){
  const offset=$(".board")?.scrollLeft||0;
  $("#cards").innerHTML=`<div class="board">${columns.map(state=>{
    const items=visible.filter(t=>t.state===state);
    return `<div class="lane state${state}" data-lane="${state}">
      <div class="lane-head"><i></i>${labels[state]}<span>${items.length}</span></div>
      ${items.map(t=>`<button class="tile" data-action="ticket:${t.id}" data-ticket="${t.id}" draggable="${canEdit()}">
        <span class="flex">${logo(findProduct(t.product))}<span class="trunc">${esc(findProduct(t.product).name)}</span></span>
        <span class="pill p${t.level}">${icon("p"+t.level)}${data.priorities[t.level]}</span>
        <strong>${esc(t.title)}</strong><span class="excerpt">${esc(t.summary)}</span>
        <span class="ticket-id">#${esc(t.external_id)} · ${age(t.created)}</span>${attributes(t)}
      </button>`).join("")||'<div class="empty-lane">Nenhum chamado</div>'}</div>`;
  }).join("")}</div>`;
  $(".board").scrollLeft=offset;
}
function conversationView(messages){
  return messages.length?`<h3>Conversa com o solicitante</h3><div class="thread">${messages.map(m=>
    `<div class="bubble ${m.sender}"><small>${m.sender==="team"?"Equipe":"Solicitante"} · ${date(m.created)}</small><p>${esc(m.body)}</p></div>`).join("")}</div>`:"";
}
function reviewForm(t){
  const steps=data.steps[t.state];
  return `<form id="review" data-ticket="${t.id}">
    <h3>Atendimento</h3>
    ${t.linked?`<label>Resposta ao solicitante<textarea name="reply" rows="3" maxlength="4000" placeholder="Escreva a orientação ou solução"></textarea></label>
      <small>O texto ficará disponível pelo protocolo na integração de origem. Não há envio de e-mail.</small>`:"<small>Chamado manual. Registre aqui o atendimento feito fora do sistema.</small>"}
    <div class="grid">
      <label>Responsável<select name="owner"><option value="">Sem responsável</option>
      ${data.agents.map(a=>`<option value="${a.id}" ${a.id===t.owner?"selected":""}>${esc(a.name)}${a.id===data.user.id?" (eu)":""}</option>`).join("")}</select></label>
      <label>Acompanhar em<input type="date" name="followup" value="${esc(t.followup||"")}"></label>
      <label>Prioridade<select name="level">${options(data.priorities,t.level)}</select></label>
      <label>Próxima etapa<select name="state">${steps.map(s=>`<option value="${s}">${s===1 && [2,5].includes(t.state)?"Reabrir · Em andamento":labels[s]}</option>`).join("")}</select></label>
    </div>
    <label>Revisão da categoria
      <select name="category"><option value="">Manter ${esc(t.category)}${t.reviewed?" · revisada":" sem confirmar"}</option>
        ${categories.slice(1).map(c=>`<option value="${c}">${c===t.category?"Confirmar":"Alterar para"} · ${c}</option>`).join("")}
      </select>
    </label>
    <label>Nota interna<textarea name="note" maxlength="1200" placeholder="Visível só para a equipe. Obrigatória ao mudar a prioridade."></textarea></label>
    <div class="error" role="alert"></div>
    <div class="choices">
      <button type="submit" class="primary" data-save>Salvar revisão</button>
      ${[2,5].includes(t.state)?button("step:1","Reabrir")+(t.state===2?button("step:5","Encerrar"):""):
      button("step:2",icon("check")+"Marcar como resolvido","secondary solve")+
      (t.linked?button("step:3","Responder e aguardar"):"")}
    </div>
  </form>`;
}
function updateReview(form){
  const state=Number(form.elements.state.value);
  const sending=form.elements.reply?.value.trim();
  form.querySelector("[data-save]").textContent=sending?"Publicar resposta · "+labels[state]:"Salvar revisão";
  const solve=form.querySelector(".solve");
  if(solve)solve.innerHTML=icon("check")+(sending?"Responder e resolver":"Marcar como resolvido");
  form.elements.followup.disabled=[2,5].includes(state);
}
function quickStep(state){
  const form=$("#review");
  if(!form||form.querySelector("[data-save]").disabled)return;
  if(state===3 && !form.elements.reply.value.trim()){
    form.querySelector(".error").textContent="Escreva a resposta que será publicada.";
    form.elements.reply.focus();return;
  }
  form.elements.state.value=String(state);
  updateReview(form);
  form.requestSubmit(form.querySelector("[data-save]"));
}
async function openSheet(id){
  const ticket=byId(id);
  const detail=await api("tickets/"+id);
  if(!data||![BOARD,SLA].includes(page))return;
  if(detail.version!==ticket.version){
    await reload();message("Chamado atualizado. Abra-o novamente.");return;
  }
  expanded={id,...detail};
  modal.classList.add("sheet");
  show(esc(ticket.title),`<p>#${esc(ticket.external_id)} · ${labels[ticket.state]} · ${esc(findProduct(ticket.product).name)}</p>${details(ticket)}`);
  modal.scrollTop=0;
}
function resetDrag(){
  dragging=null;
  document.querySelectorAll(".drop").forEach(el=>el.classList.remove("drop"));
}
app.addEventListener("dragstart",event=>{
  const tile=event.target.closest(".tile");
  if(!tile || !canEdit())return;
  dragging=byId(Number(tile.dataset.ticket));
  event.dataTransfer.setData("text/plain",String(dragging.id));
  event.dataTransfer.effectAllowed="move";
});
app.addEventListener("dragover",event=>{
  const lane=event.target.closest(".lane");
  document.querySelectorAll(".drop").forEach(el=>el.classList.remove("drop"));
  if(!dragging || !lane)return;
  const state=Number(lane.dataset.lane);
  if(state!==dragging.state && data.steps[dragging.state].includes(state)){
    event.preventDefault();lane.classList.add("drop");
  }
});
app.addEventListener("dragend",resetDrag);
app.addEventListener("drop",async event=>{
  const lane=event.target.closest(".lane");
  if(!lane||!dragging)return;
  event.preventDefault();
  const state=Number(lane.dataset.lane), t=dragging;
  resetDrag();
  if(state===t.state || !data.steps[t.state].includes(state))return;
  try{
    await api("tickets/"+t.id,"PATCH",{level:t.level,state,version:t.version});
    await reload();message("Movido para "+labels[state]);
  }catch(e){message(e.message);await reload();}
});
document.addEventListener("input",event=>{
  if(event.target.closest("#review"))updateReview($("#review"));
});
