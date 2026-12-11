"use strict";
const uiButton=document.getElementById("ui-test"),uiStatus=document.getElementById("ui-status");
function showTest(r){uiStatus.textContent=r?JSON.stringify(r,null,2):"Sin prueba de reactivación";}
chrome.storage.local.get("ui_test").then(r=>showTest(r.ui_test));
chrome.storage.onChanged.addListener((c,a)=>{if(a==="local"&&c.ui_test)showTest(c.ui_test.newValue);});
uiButton.addEventListener("click",()=>{
 if(!confirm("Autorizar UN mensaje inocuo en el chat de prueba A o B activo, después de 12 segundos. Mantén la pestaña visible y sin borrador. No se reintenta automáticamente."))return;
 uiButton.disabled=true;
 chrome.runtime.sendMessage({op:"arm_ui_test"},r=>{
 uiButton.disabled=false;
 const e=chrome.runtime.lastError;showTest(e?{state:"BLOCKED",reason:e.message}:r);
 });
});
