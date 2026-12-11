"use strict";
const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const src=fs.readFileSync(__dirname+"/extension/worker.js","utf8");
async function run(kind){
 let clicks=0,inserted=false;const url="https://chatgpt.com/test";
 const variant=kind==="variant"||kind==="voice";
 const el={id:variant?"":"prompt-textarea",tagName:"DIV",isContentEditable:true,isConnected:true,innerText:kind==="draft"?"user draft":"",getClientRects:()=>kind==="hiddenEditor"?[]:[1],getAttribute:a=>a==="role"?"textbox":null,closest:s=>s==="form"?form:s.startsWith("#prompt")&&!variant?el:null,focus:()=>{doc.activeElement=el},contains:()=>false};
 if(kind==="disabledEditor")el.disabled=true;
 if(kind==="notEditable")el.isContentEditable=false;
 const send={tagName:"BUTTON",getClientRects:()=>[1],getAttribute:a=>a==="aria-label"?(variant?"Enviar mensaje":"Send message"):null,closest:()=>null,disabled:kind==="disabled",click:()=>clicks++};
 const voice={...send,getAttribute:a=>a==="aria-label"?"Modo de voz":null,click:()=>{throw Error("voice clicked")}};
 const unknown={...send,getAttribute:()=>null};
 const form={querySelector:()=>null,querySelectorAll:()=>kind==="noSend"?[unknown]:kind==="ambiguousSend"?[send,{...send}]:kind==="voice"&&!inserted?[voice]:[send]};
 const doc={title:kind==="challenge"?"Just a moment":"ChatGPT",visibilityState:kind==="hidden"?"hidden":"visible",querySelectorAll:s=>s.startsWith("#prompt")?(kind==="ambiguous"?[el,{...el}]:kind==="missing"?[]:[el]):s.startsWith("[data-testid")&&kind==="busy"?[send]:s.startsWith("textarea,")?[el]:[],execCommand:(c,b,t)=>{inserted=true;el.innerText=t;return true;}};
 const ctx={chrome:{runtime:{onMessage:{addListener:()=>{}}}},document:doc,location:{href:kind==="wrong"?"other":url},getComputedStyle:()=>({visibility:"visible",display:"block"}),setTimeout:f=>f()};
 vm.createContext(ctx);vm.runInContext(src,ctx);
 const r=await ctx.pageTest(url,"nonce"),ok=["ok","variant","voice"].includes(kind);
 assert.equal(r.state,ok?"SEND_ATTEMPTED":"BLOCKED");assert.equal(clicks,ok?1:0);
 if(kind==="draft")assert.equal(el.innerText,"user draft");
 if(["noSend","ambiguousSend"].includes(kind)){assert.equal(r.reason,"SEND_CONTROL_NOT_IDENTIFIED");assert.equal(inserted,false);assert.ok(r.diagnostic);}
 if(kind==="ambiguous")assert.equal(r.reason,"COMPOSER_AMBIGUOUS");
 if(["missing","hiddenEditor","disabledEditor","notEditable"].includes(kind)){assert.equal(r.reason,"COMPOSER_NOT_FOUND");assert.ok(r.diagnostic);}
 console.log("PASS",kind,r.reason||r.state);
}
(async()=>{for(const k of ["wrong","hidden","challenge","busy","draft","disabled","missing","ambiguous","hiddenEditor","disabledEditor","notEditable","noSend","ambiguousSend","ok","variant","voice"])await run(k)})().catch(e=>{console.error(e);process.exitCode=1});
