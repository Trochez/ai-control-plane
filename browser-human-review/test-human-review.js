"use strict";
const assert=require("node:assert/strict"),r=require("./human-review.js");
(async()=>{
 let state={},writes=[],badges=[];
 const api={storage:{local:{get:async()=>({...state}),set:async x=>{writes.push(x);Object.assign(state,x)}},onChanged:{addListener:()=>{}}},action:{setBadgeText:async x=>badges.push(x.text),setBadgeBackgroundColor:async()=>{},setTitle:async()=>{}}};
 assert.equal(r.view(state).state,"NONE");
 state.delivery_status={reason:"ACCESS_CHALLENGE",at:"2026-12-11T00:00:00Z",batch_id:"b"};state.delivery_paused=true;
 const i=r.incident(state);assert.equal(r.view(state).state,"HUMAN_REQUIRED");
 assert.equal(await r.confirm(api,"stale"),false);assert.equal(writes.length,0);
 assert.equal(await r.confirm(api,i.id),true);assert.equal(r.view(state).state,"REVIEW_RECORDED");
 assert.equal(state.delivery_paused,true);assert.deepEqual(Object.keys(writes[0]),["human_review"]);
 state.ui_test={reason:"ACCESS_CHALLENGE",at:"2026-12-11T01:00:00Z",nonce:"n"};assert.equal(r.view(state).state,"HUMAN_REQUIRED");
 assert.equal(await r.confirm(api,i.id),false);
 r.startBadge(api);await new Promise(resolve=>setImmediate(resolve));assert.equal(badges.at(-1),"!");
 console.log("PASS: 9 assertions; stale confirmation rejected; pause unchanged; new incident requires review; badge visible");
})().catch(e=>{console.error(e);process.exitCode=1});
