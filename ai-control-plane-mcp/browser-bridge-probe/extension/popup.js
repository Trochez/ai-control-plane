"use strict";
const button=document.getElementById("probe"),out=document.getElementById("result");
button.addEventListener("click",()=>{
  button.disabled=true;out.textContent="Conectando...";
  const nonce=crypto.randomUUID();
  chrome.runtime.sendNativeMessage("com.acp.browser_bridge_probe",{op:"probe",nonce},r=>{
    button.disabled=false;
    const error=chrome.runtime.lastError;
    if(error){out.textContent="ERROR: "+error.message;return;}
    if(!r||r.nonce!==nonce||r.ok!==true||r.protocol!==1){out.textContent="Respuesta no válida";return;}
    out.textContent=JSON.stringify(r,null,2);
  });
});
