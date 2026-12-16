"use strict";
const themeMedia = matchMedia("(prefers-color-scheme: dark)");
const themeKey = "nexo.appearance";
function setAppearance(theme){
  document.documentElement.dataset.theme = theme;
  const button = document.querySelector("[data-theme-switch]");
  if(button){
    const label = theme==="dark"?"Usar modo claro":"Usar modo escuro";
    button.title=label;
    button.setAttribute("aria-label",label);
  }
}
function restoreAppearance(){
  const saved = localStorage.getItem(themeKey);
  setAppearance(["dark","light"].includes(saved)?saved:themeMedia.matches?"dark":"light");
}
restoreAppearance();
themeMedia.addEventListener("change",restoreAppearance);
window.addEventListener("storage",event=>{
  if(event.key===themeKey) restoreAppearance();
});
document.addEventListener("click",event=>{
  if(!event.target.closest("[data-theme-switch]")) return;
  const theme=document.documentElement.dataset.theme==="dark"?"light":"dark";
  setAppearance(theme);
  localStorage.setItem(themeKey,theme);
});
