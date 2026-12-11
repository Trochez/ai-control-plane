"use strict";
const assert=require("node:assert/strict"),r=require("./human-review.js");
function element(tag){
 return {tag,children:[],style:{},hidden:false,disabled:false,textContent:"",handlers:{},setAttribute(k,v){this[k]=v},append(...xs){this.children.push(...xs)},prepend(x){this.children.unshift(x)},addEventListener(k,f){this.handlers[k]=f}};
}
(async()=>{
 const main=element("main"),doc={createElement:element,querySelector:s=>s==="main"?main:null};
 let state={delivery_paused:true},changes=[];
 const api={storage:{local:{get:async()=>({...state}),set:async x=>{Object.assign(state,x);changes.forEach(f=>f())}},onChanged:{addListener:f=>changes.push(f)}}};
 const flush=()=>new Promise(resolve=>setImmediate(resolve));
 r.mount(api,doc);await flush();
 const panel=main.children[0], [title,body,button]=panel.children;
 assert.equal(panel.hidden,true);
 state.delivery_status={reason:"ACCESS_CHALLENGE",at:"2026-12-11T01:00:00Z",batch_id:"test"};
 changes.forEach(f=>f());await flush();
 assert.equal(panel.hidden,false);assert.equal(panel.role,"alert");assert.equal(title.textContent,"ACCIÓN HUMANA REQUERIDA");assert.equal(button.disabled,false);
 await button.handlers.click();await flush();
 assert.equal(button.disabled,true);assert.match(body.textContent,/Confirmación registrada/);assert.equal(state.delivery_paused,true);assert.equal(state.human_review.state,"OPERATOR_CONFIRMED");
 state.delivery_status={reason:"ACCESS_CHALLENGE",at:"2026-12-11T02:00:00Z",batch_id:"test2"};changes.forEach(f=>f());await flush();
 assert.equal(button.disabled,false);assert.match(body.textContent,/completa personalmente/);
 delete state.ui_test;state.delivery_status={reason:"BROWSER_HOLD",at:"2026-12-11T03:00:00Z"};changes.forEach(f=>f());await flush();
 assert.equal(panel.hidden,false);assert.equal(title.textContent,"ENTREGA SUSPENDIDA");assert.equal(button.hidden,true);assert.equal(button.disabled,true);assert.equal(state.delivery_paused,true);assert.equal(r.view(state).state,"HOLD_ACTIVE");
 console.log("PASS: popup, confirmation, new incident, distinct historical hold and unchanged pause");
})().catch(e=>{console.error(e);process.exitCode=1});
