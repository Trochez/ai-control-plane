"use strict";
const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
const src=fs.readFileSync(__dirname+"/extension/worker.js","utf8");
async function run(kind){
 let clicks=0;const url="https://chatgpt.com/test";
 const el={id:"prompt-textarea",tagName:"DIV",isContentEditable:true,innerText:kind==="draft"?"user draft":"",getClientRects:()=>kind==="hiddenEditor"?[]:[1],getAttribute:()=>null,closest:s=>s.startsWith("#prompt")?el:null,focus:()=>{doc.activeElement=el},contains:()=>false};
 if(kind==="disabledEditor")el.disabled=true;
 if(kind==="notEditable")el.isContentEditable=false;
 const send={...el,disabled:kind==="disabled",click:()=>clicks++};
 const doc={title:kind==="challenge"?"Just a moment":"ChatGPT",visibilityState:kind==="hidden"?"hidden":"visible",querySelectorAll:s=>s.startsWith("#prompt")?(kind==="ambiguous"?[el,{...el}]:kind==="missing"?[]:[el]):s.startsWith("button[data-testid")?[send]:s.startsWith("[data-testid")&&kind==="busy"?[send]:s.startsWith("textarea,")?[el]:[],execCommand:(c,b,t)=>{el.innerText=t;return true;}};
 const ctx={chrome:{runtime:{onMessage:{addListener:()=>{}}}},document:doc,location:{href:kind==="wrong"?"other":url},getComputedStyle:()=>({visibility:"visible",display:"block"}),setTimeout:f=>f()};
 vm.createContext(ctx);vm.runInContext(src,ctx);
 const r=await ctx.pageTest(url,"nonce");
 assert.equal(r.state,kind==="ok"?"SEND_ATTEMPTED":"BLOCKED");assert.equal(clicks,kind==="ok"?1:0);
 if(kind==="draft")assert.equal(el.innerText,"user draft");
 if(kind==="ambiguous")assert.equal(r.reason,"COMPOSER_AMBIGUOUS");
 if(["missing","hiddenEditor","disabledEditor","notEditable"].includes(kind)){assert.equal(r.reason,"COMPOSER_NOT_FOUND");assert.ok(r.diagnostic);}
 console.log("PASS",kind,r.reason||r.state);
}
(async()=>{for(const k of ["wrong","hidden","challenge","busy","draft","disabled","missing","ambiguous","hiddenEditor","disabledEditor","notEditable","ok"])await run(k)})().catch(e=>{console.error(e);process.exitCode=1});
