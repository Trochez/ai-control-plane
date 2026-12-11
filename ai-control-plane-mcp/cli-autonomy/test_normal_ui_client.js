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
   if(name==="batch_ui_trace"&&mode==="trace_hangs")return new Promise(()=>{});
   if(name==="batch_ui_trace")return mode==="trace_denied"?{isError:true}:{structuredContent:{recorded:true}};
   if(name==="batch_status"&&mode==="transient"&&!failed){failed=true;throw Error("temporary");}
   if(name==="batch_ui_claim"&&mode==="claim_uncertain")throw Error("uncertain");
   if(name==="batch_status")return {structuredContent:{batch_id:"test",total:2,state:phase,event_id:"event",review_acknowledged:mode==="acked"}};
   if(name==="batch_ui_claim"){assert.equal(a.client_version,"4");assert.equal(a.transport,"compat");return {structuredContent:{batch_id:"test",event_id:"event",claimed:mode!=="denied",prompt:"fixed reminder"}};}
   throw Error("unknown call");
  },
  async sendFollowUpMessage(a){assert(!calls.some(c=>c.name==="batch_ui_trace"));sends.push(a);if(mode==="rejected")throw Error("host rejected");}
 };
 const context={
  window:{openai:api,addEventListener:(n,f)=>{events[n]=f;}},
  document:{getElementById(n){return elements[n]??=( {textContent:"",addEventListener:(k,f)=>{buttons[n]=f;}});}},
  Date,JSON,Error,
  setTimeout:(f,ms)=>{const t={f,ms,cleared:false};timers.push(t);return t;},
  clearTimeout:t=>{if(t)t.cleared=true;}
 };
 if(mode==="missing"||mode==="late_globals")context.window.openai=undefined;
 if(mode==="legacy_ready_parent")context.window.parent={postMessage(){}};
 vm.runInNewContext(src,context);await flush();
 assert.equal(sends.length,0);
 if(mode==="late_globals"){context.window.openai=api;for(const t of [...timers])if(!t.cleared&&t.ms===2000)t.f();await flush();}
 if(mode==="disabled"||mode==="missing"||mode==="acked")return {calls:calls.length,sends:sends.length};
 if(mode==="stopped")buttons.stop();
 if(mode==="hidden")events.pagehide();
 phase="COMPLETE";
 for(const t of [...timers])if(!t.cleared&&t.ms===10000)t.f();
 await flush();await flush();
 events["openai:set_globals"]();await flush();
 assert.equal(sends.length,["ok","rejected","transient","late_globals","trace_denied","trace_hangs","legacy_ready_parent"].includes(mode)?1:0);
 assert.equal(calls.filter(c=>c.name==="batch_ui_claim").length,["ok","rejected","denied","transient","claim_uncertain","late_globals","trace_denied","trace_hangs","legacy_ready_parent"].includes(mode)?1:0);
 if(mode==="trace_denied")assert(elements.diagnostic.textContent.includes("sin confirmación"));
 return {calls:calls.length,sends:sends.length};
}
async function standardScenario(rejectHost=false){
 const events={},elements={},calls=[],timers=[];
 let phase="SEALED",sends=0,claim=0;
 const result={structuredContent:{batch_id:"test",auto_resume:true},_meta:{acp_ui_ticket:"x".repeat(64)}};
 const deliver=m=>events.message({source:parent,origin:"https://chatgpt.com",data:{jsonrpc:"2.0",...m}});
 const parent={postMessage(m){
  calls.push(m.method);
  if(m.method==="ui/initialize")return;
  if(m.method==="ui/notifications/initialized"){deliver({method:"ui/notifications/tool-result",params:result});return;}
  if(m.method==="tools/call"){
   const {name,arguments:a}=m.params;
   let v={recorded:true};
   if(name==="batch_status")v={batch_id:"test",state:phase,total:2,event_id:"event"};
   if(name==="batch_ui_claim"){assert.equal(a.client_version,"4");assert.equal(a.transport,"mcp-apps");claim++;v={claimed:true,batch_id:"test",event_id:"event",prompt:"fixed"};}
   if(name==="batch_ui_trace")calls.push(a.phase);
   deliver({id:m.id,result:{structuredContent:v}});return;
  }
  if(m.method==="ui/message"){
   assert(!calls.includes("INITIALIZED")&&!calls.includes("CLAIM_ATTEMPT")&&!calls.includes("SEND_ATTEMPT"));sends++;assert.equal(m.params.role,"user");assert.equal(m.params.content[0].text,"fixed");
   deliver(rejectHost?{id:m.id,error:{code:-32000,message:"rejected"}}:{id:m.id,result:{}});
  }
 }};
 const ctx={window:{parent,addEventListener:(n,f)=>{events[n]=f;}},document:{getElementById(n){return elements[n]??={textContent:"",addEventListener(){}};}},Date,JSON,Error,setTimeout:(f,ms)=>{const t={f,ms,cleared:false};timers.push(t);return t;},clearTimeout:t=>{if(t)t.cleared=true;}};
 vm.runInNewContext(src,ctx);
 // Ignore messages not sent by the parent.
 events.message({source:{},origin:"https://chatgpt.com",data:{jsonrpc:"2.0",id:1,result:{protocolVersion:"2026-01-26"}}});
 assert.equal(calls.length,1);
 deliver({id:1,result:{protocolVersion:"2026-01-26",hostCapabilities:{}}});
 await flush();await flush();
 assert(!calls.includes("INITIALIZED"));assert.equal(sends,0);
 phase="COMPLETE";
 for(const t of [...timers])if(!t.cleared&&t.ms===10000)t.f();
 await flush();await flush();
 assert.equal(claim,1);assert.equal(sends,1);
 assert(!calls.includes("SEND_ATTEMPT"));assert(calls.includes(rejectHost?"HOST_ERROR":"HOST_RETURNED"));
 deliver({method:"ui/notifications/tool-result",params:result});await flush();
 assert.equal(sends,1);
}
(async()=>{await standardScenario();await standardScenario(true);console.log("STANDARD_MCP_APPS_MOCK_PASS");for(const m of ["ok","rejected","denied","stopped","hidden","disabled","missing","acked","transient","claim_uncertain","late_globals","trace_denied","trace_hangs","legacy_ready_parent"])console.log(m,await scenario(m));console.log("UI_CLIENT_MOCK_PASS");})().catch(e=>{console.error(e);process.exitCode=1;});
