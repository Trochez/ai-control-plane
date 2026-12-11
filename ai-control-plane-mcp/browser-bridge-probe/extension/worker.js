"use strict";
const allowed=["6b19b60f-5e70-83e9-b59c-67bee285445b","6b19b622-db24-83e9-a749-db4ffaf593e9"].map(id=>"https://chatgpt.com/g/g-p-6aacc8c63ee081918f198e49f3d5e03e-agentic-pipeline/c/"+id);
let busy=false;
async function pageTest(url,nonce){
 const wait=ms=>new Promise(r=>setTimeout(r,ms)),visible=e=>e.getClientRects().length>0&&getComputedStyle(e).visibility==="visible"&&getComputedStyle(e).display!=="none";
 const unique=s=>{const a=[...document.querySelectorAll(s)].filter(visible);return a.length===1?a[0]:null;};
 const guard=()=>{
 if(location.href!==url||document.visibilityState!=="visible")return "TAB_CHANGED";
 if(/just a moment|verify you are human|attention required|access denied|too many requests/i.test(document.title)||[...document.querySelectorAll("h1,h2,[role=alert],iframe[src*='challenges.cloudflare.com']")].some(e=>visible(e)&&(e.tagName==="IFRAME"||/verify (that )?you are human|confirm you are human|verifica que eres humano|comprueba que eres humano|access denied|too many requests/i.test(e.textContent))))return "ACCESS_CHALLENGE";
 if([...document.querySelectorAll('[data-testid="stop-button"],button[aria-label="Stop generating"],button[aria-label="Detener generación"]')].some(visible))return "GENERATION_ACTIVE";
 };
 const fail=reason=>({state:"BLOCKED",reason,nonce,url});
 let reason=guard();if(reason)return fail(reason);
 await wait(12000);reason=guard();if(reason)return fail(reason);
 const selector='#prompt-textarea,#prompt-textarea [contenteditable],[data-testid="prompt-textarea"],[data-testid="prompt-textarea"] [contenteditable],form [contenteditable],form textarea,[data-type="unified-composer"] [contenteditable]';
 const editable=e=>e.tagName==="TEXTAREA"||e.isContentEditable===true;
 const enabled=e=>!e.disabled&&!e.readOnly&&e.getAttribute("aria-disabled")!=="true"&&!e.closest('[inert],[aria-disabled="true"]');
 const anchored=e=>!!e.closest('#prompt-textarea,[data-testid="prompt-textarea"],[data-type="unified-composer"]')|| (e.getAttribute("role")==="textbox"&&!!e.closest("form")) ||!!e.closest("form")?.querySelector('[data-testid="send-button"],[data-testid="composer-speech-button"],[data-testid="voice-mode-button"]');
 const label=b=>[b.getAttribute("aria-label"),b.getAttribute("title"),b.textContent].filter(Boolean).map(x=>x.trim().toLowerCase());
 const sendLabel=/^(send|send message|send prompt|send question|enviar|enviar mensaje|enviar pregunta|enviar prompt|enviar solicitud)$/i;
 const isSend=b=>b.getAttribute("data-testid")==="send-button"||label(b).some(x=>sendLabel.test(x));
 const isVoice=b=>/^(voice mode|start voice mode|use voice mode|modo de voz|iniciar modo de voz|usar modo de voz|dictate|dictar)$/i.test(b.getAttribute("aria-label")||"")||["composer-speech-button","voice-mode-button"].includes(b.getAttribute("data-testid"));
 const formButtons=e=>[...(e.closest("form")||document).querySelectorAll('button,[role="button"]')].filter(visible);
 const editContext=e=>!!e.closest('[data-message-author-role],[data-testid^="conversation-turn-"],[role="dialog"]')||formButtons(e).some(b=>label(b).some(x=>/^(save|save changes|cancel|guardar|guardar cambios|cancelar)$/i.test(x)));
 const all=[...new Set(document.querySelectorAll(selector))];
 const candidates=all.filter(e=>visible(e)&&editable(e)&&enabled(e)&&anchored(e));
 const roots=candidates.filter(e=>!candidates.some(other=>other!==e&&other.contains(e)));
 const usable=roots.filter(e=>!editContext(e));
 const identified=usable.filter(e=>formButtons(e).some(isSend)||formButtons(e).some(isVoice));
 const focused=usable.filter(e=>e===document.activeElement||e.contains(document.activeElement));
 const forms=[...document.querySelectorAll("form")];
 const describe=e=>({tag:e.tagName,visible:visible(e),editable:editable(e),enabled:enabled(e),promptId:e.id==="prompt-textarea",roleTextbox:e.getAttribute("role")==="textbox",formIndex:forms.indexOf(e.closest("form")),anchored:anchored(e),focused:e===document.activeElement||e.contains(document.activeElement),nested:candidates.some(o=>o!==e&&o.contains(e)),editContext:editContext(e),sendControls:formButtons(e).filter(isSend).length,voiceControls:formButtons(e).filter(isVoice).length,rect:(()=>{const r=e.getBoundingClientRect();return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}})()});
 const diagnostic=()=>({matched:all.length,eligible:candidates.length,roots:roots.length,usable:usable.length,identified:identified.length,focused:focused.length,candidates:all.slice(0,12).map(describe)});
 let e=null,selection=null;
 if(usable.length===1){e=usable[0];selection="UNIQUE_EDITOR";}
 else if(identified.length===1){e=identified[0];selection="UNIQUE_SEND_FORM";}
 else if(focused.length===1&&identified.includes(focused[0])){e=focused[0];selection="EXPLICIT_FOCUS";}
 if(!e)return {...fail(usable.length>1?"COMPOSER_AMBIGUOUS":"COMPOSER_NOT_FOUND"),diagnostic:diagnostic()};
 const value=()=>e.tagName==="TEXTAREA"?e.value:e.innerText;
 if(value().trim())return fail("EXISTING_DRAFT");
 const form=e.closest("form");
 const buttons=()=>[...(form||document).querySelectorAll('button,[role="button"]')].filter(visible);
 const isSubmit=b=>b.tagName==="BUTTON"&&b.getAttribute("type")==="submit"&&isSend(b);
 const sendCandidates=()=>{const bs=buttons(),named=bs.filter(isSend);return named.length?named:bs.filter(isSubmit);};
 const buttonDiagnostic=()=>({inForm:!!form,sendCandidates:sendCandidates().length,buttons:buttons().slice(0,20).map(b=>({tag:b.tagName,type:b.getAttribute("type"),testId:b.getAttribute("data-testid"),ariaLabel:(b.getAttribute("aria-label")||"").slice(0,80),title:(b.getAttribute("title")||"").slice(0,80),disabled:!!b.disabled||b.getAttribute("aria-disabled")==="true",send:isSend(b),voice:isVoice(b)}))});
 const initial=sendCandidates();
 if(initial.length>1||(!initial.length&&!buttons().some(isVoice)))return {...fail("SEND_CONTROL_NOT_IDENTIFIED"),diagnostic:buttonDiagnostic()};
 const message="Prueba controlada ACP "+nonce+". Responde únicamente ACP_BROWSER_REACTIVATION_OK "+nonce+". No ejecutes herramientas ni inicies trabajos.";
 e.focus();if(document.activeElement!==e&&!e.contains(document.activeElement))return fail("COMPOSER_FOCUS_FAILED");
 if(!document.execCommand("insertText",false,message)||value().trim()!==message)return {...fail("INSERT_NOT_VERIFIED"),draftMayRemain:!!value().trim()};
 let send=null;
 for(let i=0;i<10;i++){
  await wait(200);reason=guard();if(reason)return {...fail(reason),draftMayRemain:true};
  const list=sendCandidates();
  if(list.length===1&&enabled(list[0])&&value().trim()===message){send=list[0];break;}
 }
 if(!send||!e.isConnected||value().trim()!==message)return {...fail("SEND_NOT_READY"),diagnostic:buttonDiagnostic(),draftMayRemain:true};
 try{send.click();return {state:"SEND_ATTEMPTED",nonce,url,selection};}catch{return {state:"SEND_UNCERTAIN",nonce,url};}
}
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(s.id!==chrome.runtime.id||m?.op!=="arm_ui_test")return;
 if(busy){reply({state:"BLOCKED",reason:"TEST_ACTIVE"});return;}
 busy=true;
 (async()=>{let record;try{
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
 if(!tab?.id||!allowed.includes(tab.url)){reply({state:"BLOCKED",reason:"OPEN_TEST_CHAT_A_OR_B"});return;}
 const prev=(await chrome.storage.local.get("ui_test")).ui_test;
 if(prev?.state==="ARMED"||prev?.state==="SEND_UNCERTAIN"){reply({state:"BLOCKED",reason:"PREVIOUS_ATTEMPT_UNCERTAIN"});return;}
 record={state:"ARMED",nonce:crypto.randomUUID(),url:tab.url,at:new Date().toISOString()};
 await chrome.storage.local.set({ui_test:record});reply(record);
 const r=await chrome.scripting.executeScript({target:{tabId:tab.id},func:pageTest,args:[record.url,record.nonce]});
 await chrome.storage.local.set({ui_test:{...record,...(r.length===1&&r[0].result?r[0].result:{state:"SEND_UNCERTAIN"}),finished:new Date().toISOString()}});
 }catch(e){if(record)await chrome.storage.local.set({ui_test:{...record,state:"SEND_UNCERTAIN",reason:String(e)}});else reply({state:"BLOCKED",reason:String(e)});}
 finally{busy=false;}})();return true;
});
