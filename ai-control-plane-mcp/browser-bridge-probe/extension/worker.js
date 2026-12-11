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
 const anchored=e=>!!e.closest('#prompt-textarea,[data-testid="prompt-textarea"],[data-type="unified-composer"]')||!!e.closest("form")?.querySelector('[data-testid="send-button"],[data-testid="composer-speech-button"],[data-testid="voice-mode-button"]');
 const describe=e=>({tag:e.tagName,visible:visible(e),editable:editable(e),enabled:enabled(e),promptId:e.id==="prompt-textarea",roleTextbox:e.getAttribute("role")==="textbox",inForm:!!e.closest("form"),anchored:anchored(e)});
 const all=[...new Set(document.querySelectorAll(selector))];
 const candidates=all.filter(e=>visible(e)&&editable(e)&&enabled(e)&&anchored(e));
 const diagnostic=()=>({matched:all.length,eligible:candidates.length,candidates:all.slice(0,12).map(describe),otherEditors:[...document.querySelectorAll('textarea,[contenteditable],[role="textbox"]')].slice(0,12).map(describe)});
 if(candidates.length!==1)return {...fail(candidates.length>1?"COMPOSER_AMBIGUOUS":"COMPOSER_NOT_FOUND"),diagnostic:diagnostic()};
 const e=candidates[0];
 const value=()=>e.tagName==="TEXTAREA"?e.value:e.innerText;
 if(value().trim())return fail("EXISTING_DRAFT");
 const message="Prueba controlada ACP "+nonce+". Responde únicamente ACP_BROWSER_REACTIVATION_OK "+nonce+". No ejecutes herramientas ni inicies trabajos.";
 e.focus();if(document.activeElement!==e&&!e.contains(document.activeElement))return fail("COMPOSER_FOCUS_FAILED");if(!document.execCommand("insertText",false,message)||value().trim()!==message)return fail("INSERT_NOT_VERIFIED");
 await wait(400);reason=guard();if(reason)return {...fail(reason),draftMayRemain:true};
 const send=unique('button[data-testid="send-button"]');
 if(!send||send.disabled||send.getAttribute("aria-disabled")==="true"||value().trim()!==message)return {...fail("SEND_NOT_READY"),draftMayRemain:true};
 try{send.click();return {state:"SEND_ATTEMPTED",nonce,url};}catch{return {state:"SEND_UNCERTAIN",nonce,url};}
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
