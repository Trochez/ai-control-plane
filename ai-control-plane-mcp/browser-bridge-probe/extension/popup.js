"use strict";
const $=id=>document.getElementById(id),button=$("probe"),out=$("result");
button.addEventListener("click",()=>{
  button.disabled=true;$("state").textContent="Conectando…";$("state").dataset.kind="busy";
  $("detail").textContent="Esperando respuesta del host local (máximo 8 s).";out.textContent="Native Messaging: iniciando";$("pending").textContent="—";$("latency").textContent="—";
  const nonce=crypto.randomUUID(),start=performance.now();let port,timer,done=false;
  function finish(r,error){
    if(done)return;done=true;clearTimeout(timer);if(port)try{port.disconnect();}catch{}
    button.disabled=false;$("latency").textContent=Math.round(performance.now()-start)+" ms";
    $("state").dataset.kind=error?"error":"ok";$("state").textContent=error?"Sin conexión":"Conectado";
    $("detail").textContent=error||"Host nativo y base de datos MCP verificados.";
    $("pending").textContent=error?"—":String(r.pending_test_batches);
    out.textContent=error||JSON.stringify(r,null,2);
  }
  timer=setTimeout(()=>finish(null,"TIMEOUT: el host no respondió en 8 segundos."),8000);
  try{
    port=chrome.runtime.connectNative("com.acp.browser_bridge_probe");
    port.onMessage.addListener(r=>{
      if(!r||r.nonce!==nonce||r.ok!==true||r.protocol!==1||r.mode!=="READ_ONLY")finish(null,"Respuesta inválida: "+JSON.stringify(r));
      else finish(r,null);
    });
    port.onDisconnect.addListener(()=>{const e=chrome.runtime.lastError;finish(null,e?e.message:"El host cerró la conexión sin respuesta.");});
    port.postMessage({op:"probe",nonce});
  }catch(e){finish(null,String(e));}
});
