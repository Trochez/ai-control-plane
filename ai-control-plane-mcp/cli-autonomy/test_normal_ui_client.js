// Simulated documented host only; no real ChatGPT browser or network.
"use strict";
const assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
const html=fs.readFileSync(require("node:path").join(__dirname,"normal_batch_watch.html"),"utf8");
const src=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const flush=()=>new Promise(r=>setImmediate(r));
async function scenario(mode){
 let events={},buttons={},elements={},timers=[],calls=[],sends=[],phase="SEALED",failed=false;
 const api={
  toolOutput:{batch_id:"test",auto_resume:mode!=="disabled"},
  toolResponseMetadata:{mcp_tool_result:{_meta:{acp_ui_ticket:"x".repeat(64)}}},
  async callTool(name,a){
   calls.push({name,a});
   if(name==="batch_status"&&mode==="transient"&&!failed){failed=true;throw Error("temporary");}
   if(name==="batch_ui_claim"&&mode==="claim_uncertain")throw Error("uncertain");
   if(name==="batch_status")return {structuredContent:{batch_id:"test",total:2,state:phase,event_id:"event",review_acknowledged:mode==="acked"}};
   if(name==="batch_ui_claim")return {structuredContent:{batch_id:"test",event_id:"event",claimed:mode!=="denied",prompt:"fixed reminder"}};
   throw Error("unknown call");
  },
  async sendFollowUpMessage(a){sends.push(a);if(mode==="rejected")throw Error("host rejected");}
 };
 const context={
  window:{openai:api,addEventListener:(n,f)=>{events[n]=f;}},
  document:{getElementById(n){return elements[n]??=( {textContent:"",addEventListener:(k,f)=>{buttons[n]=f;}});}},
  Date,JSON,Error,
  setTimeout:(f,ms)=>{const t={f,ms,cleared:false};timers.push(t);return t;},
  clearTimeout:t=>{if(t)t.cleared=true;}
 };
 if(mode==="missing")context.window.openai=undefined;
 vm.runInNewContext(src,context);await flush();
 assert.equal(sends.length,0);
 if(mode==="disabled"||mode==="missing"||mode==="acked")return {calls:calls.length,sends:sends.length};
 if(mode==="stopped")buttons.stop();
 if(mode==="hidden")events.pagehide();
 phase="COMPLETE";
 for(const t of [...timers])if(!t.cleared&&t.ms===10000)t.f();
 await flush();await flush();
 events["openai:set_globals"]();await flush();
 assert.equal(sends.length,["ok","rejected","transient"].includes(mode)?1:0);
 assert.equal(calls.filter(c=>c.name==="batch_ui_claim").length,["ok","rejected","denied","transient","claim_uncertain"].includes(mode)?1:0);
 return {calls:calls.length,sends:sends.length};
}
(async()=>{for(const m of ["ok","rejected","denied","stopped","hidden","disabled","missing","acked","transient","claim_uncertain"])console.log(m,await scenario(m));console.log("UI_CLIENT_MOCK_PASS");})().catch(e=>{console.error(e);process.exitCode=1;});
