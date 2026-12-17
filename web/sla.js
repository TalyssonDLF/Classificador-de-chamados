"use strict";
const SLA=9;
const slaLabels={on_track:"No prazo",warning:"Vence em breve",breached:"Prazo excedido",
  met:"Cumprido",na:"Não se aplica",missing:"Sem resposta"};
const slaDate=stamp=>new Date(stamp*1000).toLocaleString("pt-BR",{dateStyle:"short",timeStyle:"short"});
let slaFilter=0;

function slaBadge(t){
  const s=t.sla;
  const text=s.escalated?"Escalado":slaLabels[s.status];
  return `<span class="sla-badge sla-${s.status}" title="Resposta · ${slaLabels[s.response_status]} / Resolução · ${slaLabels[s.resolution_status]}">SLA · ${text}</span>`;
}

function slaGoal(s,key){
  const status=s[key+"_status"];
  const done=key==="response"?s.response_at:s.resolved_at;
  return `<span><small>${key==="response"?"Primeira resposta":"Resolução"}</small>
    <b class="sla-badge sla-${status}">${slaLabels[status]}</b>
    ${status==="na"?"":`<small>Até ${slaDate(s[key+"_due"])}</small>`}
    ${done?`<small>Em ${slaDate(done)}</small>`:""}</span>`;
}

function slaCenter(){
  const rows=data.tickets.filter(t=>(!product||product===t.product)&&ownership());
  const groups=[
    ["Em aberto",t=>t.sla.resolved_at==null],
    ["Escalados",t=>t.sla.escalated],
    ["Vencem em breve",t=>t.sla.status==="warning"],
    ["Concluídos",t=>t.sla.resolved_at!=null]
  ];
  const completed=rows.filter(groups[3][1]);
  const met=completed.filter(t=>t.sla.status==="met").length;
  const visible=rows.filter(groups[slaFilter][1]).sort((a,b)=>slaFilter===3?
    b.sla.resolved_at-a.sla.resolved_at:a.sla.next_due-b.sla.next_due);
  return `<div class="sla-controls">${workFilter()}
    <select id="sla-product" aria-label="Software"><option value="0">Todos os softwares</option>
    ${data.products.map(p=>`<option value="${p.id}" ${product===p.id?"selected":""}>${esc(p.name)}</option>`).join("")}</select></div>
    <div class="sla-stats">${groups.map(([name,test],i)=>`
      <button data-action="sla-filter:${i}" aria-pressed="${slaFilter===i}">
      ${name}<strong>${rows.filter(test).length}</strong></button>`).join("")}</div>
    <div class="sla-summary"><strong>${completed.length?Math.round(100*met/completed.length)+"%":"—"}</strong>
      <span>Cumprimento dos prazos · ${met} de ${completed.length} concluídos
      <small>Considera as metas aplicáveis do ciclo atual. Chamados manuais contam apenas para resolução.</small></span></div>
    <h2>${groups[slaFilter][0]}</h2>
    <p>${slaFilter===3?"Mais recentes primeiro.":"O prazo mais próximo vem primeiro. Atrasos entram automaticamente na fila de escalados, sem trocar o responsável."}</p>
    <div class="sla-list">${visible.slice(0,limit).map(t=>`
      <button class="sla-row" data-action="ticket:${t.id}">
        <span><small>${esc(findProduct(t.product).name)} · #${esc(t.external_id)}</small>
          <strong>${esc(t.title)}</strong>
          <small>${data.priorities[t.level]} · ${labels[t.state]} · ${esc(currentAgent(t)?.name||"Sem responsável")}</small></span>
        ${slaGoal(t.sla,"response")}${slaGoal(t.sla,"resolution")}${icon("right")}
      </button>`).join("")||'<p class="sla-empty">Nenhum chamado neste filtro.</p>'}</div>
    ${visible.length>limit?button("sla-more","Mostrar mais"):""}
    <p>Horas corridas, inclusive em espera. A reabertura reinicia apenas o prazo de resolução.</p>`;
}

function slaSettings(){
  const rules=data.sla_rules;
  show("Regras de SLA",`<form id="sla-rules" data-version="${rules.version}">
    <p>As alterações valem para novos chamados. Informe os prazos em horas corridas.</p>
    <div class="sla-grid"><b>Prioridade</b><b>Resposta</b><b>Resolução</b>
    ${rules.targets.map((pair,i)=>`<span>${data.priorities[i]}</span>`+pair.map((value,j)=>
      `<input aria-label="${j?"Resolução":"Resposta"} · ${data.priorities[i]}" name="h${i}${j}" type="number" required min="1" max="8760" value="${value}">`).join("")).join("")}</div>
    <label>Alertar com quantos minutos de antecedência?
      <input type="number" name="warning" min="1" max="1440" required value="${rules.warning}"></label>
    <div class="error" role="alert"></div><button class="primary">Salvar regras</button></form>`);
}

async function saveRules(form,values){
  const targets=data.priorities.map((_,i)=>[0,1].map(j=>Number(values["h"+i+j])));
  await api("sla","PUT",{version:Number(form.dataset.version),targets,warning:Number(values.warning)});
  modal.close();
  message("Regras salvas para novos chamados");
}
