"use strict";
(function(root){
 const keys=["delivery_status","ui_test","delivery_paused","human_review"];
 function incident(c){
  const rows=[["delivery",c.delivery_status],["test",c.ui_test]].filter(([_,r])=>r?.reason==="ACCESS_CHALLENGE"&&typeof r.at==="string");
  rows.sort((a,b)=>b[1].at.localeCompare(a[1].at));
  if(!rows.length)return null;
  const [source,r]=rows[0];
  return {id:[source,r.at,r.batch_id||r.nonce||""].join("|"),source,at:r.at,batch_id:r.batch_id||null};
 }
 function view(c){
  const i=incident(c);
  if(!i)return {state:c.delivery_status?.reason==="BROWSER_HOLD"?"HOLD_ACTIVE":"NONE"};
  const reviewed=c.human_review?.incident_id===i.id;
  return {state:reviewed?"REVIEW_RECORDED":"HUMAN_REQUIRED",incident:i};
 }
 async function confirm(api,id){
  const c=await api.storage.local.get(keys),i=incident(c);
  if(!i||i.id!==id)return false;
  await api.storage.local.set({human_review:{incident_id:id,confirmed_at:new Date().toISOString(),state:"OPERATOR_CONFIRMED"}});
  return true;
 }
 function startBadge(api){
  if(!api.action?.setBadgeText)return;
  async function refresh(){
   const v=view(await api.storage.local.get(keys));
   await api.action.setBadgeText({text:v.state==="NONE"?"":"!"});
   if(v.state!=="NONE")await api.action.setBadgeBackgroundColor({color:"#c62828"});
   if(api.action.setTitle)await api.action.setTitle({title:v.state==="NONE"?"ACP Browser Bridge":"ACP: revisión humana pendiente"});
  }
  api.storage.onChanged.addListener(()=>void refresh().catch(()=>{}));
  void refresh().catch(()=>{});
 }
 function mount(api,doc){
  const panel=doc.createElement("section"),title=doc.createElement("strong"),body=doc.createElement("p"),button=doc.createElement("button");
  panel.hidden=true;panel.setAttribute("role","alert");panel.style.cssText="margin:12px 0;padding:14px;border:2px solid #ff5252;background:#321519;color:#fff;border-radius:10px";
  title.textContent="ACCIÓN HUMANA REQUERIDA";title.style.color="#ffb3b3";
  button.textContent="Confirmo que completé la verificación manual";
  panel.append(title,body,button);doc.querySelector("main").prepend(panel);
  let current=null;
  async function refresh(){
   const v=view(await api.storage.local.get(keys));current=v.incident?.id||null;
   panel.hidden=v.state==="NONE";button.disabled=v.state!=="HUMAN_REQUIRED";button.hidden=v.state==="HOLD_ACTIVE";
   title.textContent=v.state==="HOLD_ACTIVE"?"ENTREGA SUSPENDIDA":"ACCIÓN HUMANA REQUERIDA";
   body.textContent=v.state==="HOLD_ACTIVE"?"El host mantiene una protección previa. Esto no demuestra que exista una verificación humana en este momento. La entrega sigue suspendida.":v.state==="REVIEW_RECORDED"?"Confirmación registrada. La entrega permanece protegida hasta validar la recuperación.":"Abre el chat afectado y completa personalmente la verificación. No se reintentará el envío automáticamente.";
  }
  button.addEventListener("click",async()=>{if(current)await confirm(api,current);await refresh()});
  api.storage.onChanged.addListener(()=>void refresh().catch(()=>{}));void refresh().catch(()=>{});
 }
 const api={incident,view,confirm,startBadge,mount};
 if(typeof module!=="undefined"&&module.exports)module.exports=api;else root.ACPHumanReview=api;
})(globalThis);
