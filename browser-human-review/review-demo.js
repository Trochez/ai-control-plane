"use strict";
const state={delivery_paused:true},listeners=[];
const api={storage:{local:{get:async()=>({...state}),set:async x=>{Object.assign(state,x);notify()}},onChanged:{addListener:f=>listeners.push(f)}}};
let counter=0;
function notify(){document.getElementById("result").textContent=JSON.stringify({simulation:true,paused:state.delivery_paused,review:ACPHumanReview.view(state).state,confirmation:state.human_review||null},null,2);listeners.forEach(f=>f())}
function incident(){state.delivery_status={reason:"ACCESS_CHALLENGE",at:new Date(Date.now()+ ++counter).toISOString(),batch_id:"SIMULATED-"+counter};notify()}
document.getElementById("incident").addEventListener("click",incident);
document.getElementById("reset").addEventListener("click",()=>{delete state.delivery_status;delete state.human_review;notify()});
ACPHumanReview.mount(api,document);incident();
