"use strict";
const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const src=fs.readFileSync(__dirname+"/extension/worker.js","utf8");
async function run(kind){
 let clicks=0,inserted=false,wrongClicks=0;const url="https://chatgpt.com/test";
 const multi=["ambiguous","twoForms","editForm","nested","focused"].includes(kind);
 const mkButton=(name,click)=>({tagName:"BUTTON",getClientRects:()=>[1],getAttribute:a=>a==="aria-label"?name:null,closest:()=>null,click});
 const send=mkButton("Enviar mensaje",()=>clicks++);send.disabled=kind==="disabled";
 const voice=mkButton("Modo de voz",()=>{throw Error("voice clicked")});
 const unknown=mkButton("Other",()=>wrongClicks++);
 const otherSend=mkButton("Send message",()=>wrongClicks++);
 const cancel=mkButton("Cancel",()=>wrongClicks++);
 const form={querySelector:()=>null,querySelectorAll:()=>kind==="noSend"?[unknown]:kind==="ambiguousSend"?[send,{...send}]:kind==="voice"&&!inserted?[voice]:[send]};
 const form2={querySelector:()=>null,querySelectorAll:()=>kind==="twoForms"?[unknown]:kind==="editForm"?[otherSend,cancel]:[otherSend]};
 function editor(f){const e={id:"",tagName:"DIV",isContentEditable:true,isConnected:true,innerText:"",getClientRects:()=>[1],getBoundingClientRect:()=>({x:0,y:0,width:100,height:30}),getAttribute:a=>a==="role"?"textbox":null,closest:s=>s==="form"?f:null,focus:()=>{doc.activeElement=e},contains:()=>false};return e;}
 const el=editor(form),other=editor(kind==="nested"?form:form2);
 if(kind==="nested")el.contains=x=>x===other;
 if(kind==="draft")el.innerText="user draft";
 if(kind==="hiddenEditor")el.getClientRects=()=>[];
 if(kind==="disabledEditor")el.disabled=true;
 if(kind==="notEditable")el.isContentEditable=false;
 const editors=kind==="missing"?[]:multi?[el,other]:[el];
 const doc={title:kind==="challenge"?"Just a moment":"ChatGPT",visibilityState:kind==="hidden"?"hidden":"visible",activeElement:kind==="focused"?el:null,querySelectorAll:s=>s==="form"?[form,form2]:s.startsWith("#prompt")?editors:s.startsWith("[data-testid")&&kind==="busy"?[send]:[],execCommand:(c,b,t)=>{inserted=true;doc.activeElement.innerText=t;return true;}};
 const ctx={chrome:{runtime:{onMessage:{addListener:()=>{}}}},document:doc,location:{href:kind==="wrong"?"other":url},getComputedStyle:()=>({visibility:"visible",display:"block"}),setTimeout:f=>f()};
 vm.createContext(ctx);vm.runInContext(src,ctx);
 const r=await ctx.pageTest(url,"nonce"),ok=["ok","voice","twoForms","editForm","nested","focused"].includes(kind);
 assert.equal(r.state,ok?"SEND_ATTEMPTED":"BLOCKED");assert.equal(clicks,ok?1:0);assert.equal(wrongClicks,0);
 if(kind==="draft")assert.equal(el.innerText,"user draft");
 if(["noSend","ambiguousSend"].includes(kind)){assert.equal(r.reason,"SEND_CONTROL_NOT_IDENTIFIED");assert.equal(inserted,false);}
 if(kind==="ambiguous"){assert.equal(r.reason,"COMPOSER_AMBIGUOUS");assert.equal(inserted,false);assert.equal(r.diagnostic.eligible,2);}
 if(kind==="focused")assert.equal(r.selection,"EXPLICIT_FOCUS");
 if(kind==="twoForms")assert.equal(r.selection,"UNIQUE_SEND_FORM");
 console.log("PASS",kind,r.reason||r.selection);
}
(async()=>{for(const k of ["wrong","hidden","challenge","busy","draft","disabled","missing","ambiguous","hiddenEditor","disabledEditor","notEditable","noSend","ambiguousSend","ok","voice","twoForms","editForm","nested","focused"])await run(k)})().catch(e=>{console.error(e);process.exitCode=1});
