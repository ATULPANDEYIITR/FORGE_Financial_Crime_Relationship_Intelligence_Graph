(() => {
"use strict";
const state={key:"",connected:false,loading:false,entities:[],transactions:[],alerts:[],graph:null,entityPage:0,transactionPage:0,pageSize:12,view:"overview"};
const $=id=>document.getElementById(id), all=s=>[...document.querySelectorAll(s)], ns="http://www.w3.org/2000/svg";
class ApiError extends Error{constructor(message,status){super(message);this.status=status;}}
async function request(path,options={},key=state.key){
 const headers=new Headers(options.headers||{});headers.set("Accept","application/json");
 if(key)headers.set("X-API-Key",key);if(options.body)headers.set("Content-Type","application/json");
 const response=await fetch(path,{...options,headers,cache:"no-store"});
 const type=response.headers.get("content-type")||"";let payload=type.includes("json")?await response.json().catch(()=>null):await response.text().catch(()=>"");
 if(!response.ok){const detail=payload&&typeof payload==="object"?payload.detail:payload;throw new ApiError(typeof detail==="string"?detail:"Request failed ("+response.status+")",response.status);}
 return payload;
}
function status(mode,text){const node=$("connection-status");node.className="status "+mode;node.replaceChildren();const dot=document.createElement("i");node.append(dot,document.createTextNode(text));}
function message(text){const node=$("global-message");node.textContent=text;node.hidden=false;}
function clearMessage(){$("global-message").hidden=true;$("global-message").textContent="";}
function toast(text,error=false){const node=document.createElement("div");node.className="toast"+(error?" error":"");node.textContent=text;$("toast-region").append(node);window.setTimeout(()=>node.remove(),4000);}
function dialog(){ $("connection-error").hidden=true;if(!$("connection-dialog").open)$("connection-dialog").showModal();$("api-key-input").focus();}
async function connect(candidate){
 status("","Checking");
 try{
  await request("/api/v1/health",{},candidate);
  await request("/api/v1/analytics/summary",{},candidate);
  state.key=candidate;state.connected=true;status("connected","Connected");$("connection-dialog").close();clearMessage();await refreshAll();toast("Connected to FORGE.");
 }catch(error){
  state.key="";state.connected=false;status("error",error.status===401?"API key required":"Not connected");
  $("connection-error").textContent=error.status===401?"API key rejected. Verify the configured key and try again.":error.status===503?"Database readiness failed. Check server health and logs.":error.message;
  $("connection-error").hidden=false;dialog();throw error;
 }
}
function view(name){
 const titles={overview:"Overview",entities:"Entities",transactions:"Transactions",alerts:"Signals",graph:"Relationship graph",investigation:"Investigations",audit:"Audit trail"};
 if(!titles[name])return;state.view=name;
 all(".view").forEach(v=>{const active=v.id===name+"-view";v.classList.toggle("active",active);v.hidden=!active;});
 all(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===name));$("page-title").textContent=titles[name];
 if(name==="graph"&&state.connected)loadGraph();if(name==="audit"&&state.connected)loadAudit();
}
function number(n){return new Intl.NumberFormat(undefined,{maximumFractionDigits:0}).format(Number(n||0));}
function date(v){const d=new Date(v);return !v||Number.isNaN(d.getTime())?"—":new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"}).format(d);}
function cell(row,value,cls=""){const td=document.createElement("td");td.textContent=value==null||value===""?"—":String(value);if(cls)td.className=cls;row.append(td);return td;}
function rows(id,list,empty,cols){const body=$(id);body.replaceChildren();if(!list.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=cols;td.className="empty-cell";td.textContent=empty;tr.append(td);body.append(tr);}else list.forEach(r=>body.append(r));}
function button(text,fn){const b=document.createElement("button");b.type="button";b.className="row-action";b.textContent=text;b.addEventListener("click",fn);return b;}
function page(items,filter,n){const term=filter.trim().toLowerCase(),filtered=term?items.filter(x=>JSON.stringify(x).toLowerCase().includes(term)):items,start=n*state.pageSize;return{filtered,visible:filtered.slice(start,start+state.pageSize),start};}
async function refreshAll(){
 if(!state.connected||state.loading)return;state.loading=true;$("refresh-button").disabled=true;clearMessage();
 try{
  const [summary,entities,transactions,alerts]=await Promise.all([
   request("/api/v1/analytics/summary"),request("/api/v1/entities?limit=1000&offset=0"),request("/api/v1/transactions?limit=1000&offset=0"),request("/api/v1/alerts?min_score="+encodeURIComponent($("alert-min-score").value||"0"))
  ]);
  $("stat-entities").textContent=number(summary.entities);$("stat-transactions").textContent=number(summary.transactions);$("stat-relationships").textContent=number(summary.relationships);$("stat-alerts").textContent=number(summary.alerts);
  if(summary.analysis_truncated)message("Analysis is bounded and omits some source records. Review truncation metadata before drawing conclusions.");
  state.entities=entities;state.transactions=transactions;state.alerts=alerts.items||[];
  renderEntities();renderTransactions();renderAlerts();renderOverviewAlerts();selectors();
  $("last-updated").textContent="Updated "+date(new Date().toISOString());
  if(state.view==="overview")await loadGraph(true);if(state.view==="audit")await loadAudit();
 }catch(error){handle(error);}finally{state.loading=false;$("refresh-button").disabled=false;}
}
function renderEntities(){
 const data=page(state.entities,$("entity-search").value||"",state.entityPage),list=data.visible.map(e=>{
  const tr=document.createElement("tr");cell(tr,e.entity_id,"mono");cell(tr,e.name);
  const t=cell(tr,e.entity_type);const tag=document.createElement("span");tag.className="tag";tag.textContent=e.entity_type;t.replaceChildren(tag);cell(tr,e.jurisdiction);
  const action=document.createElement("td");action.append(button("Investigate →",()=>openInvestigation(e.entity_id)));tr.append(action);return tr;
 });
 rows("entity-rows",list,"No matching entities found.",5);$("entity-count").textContent=number(data.filtered.length)+" records loaded";
 $("entity-page-info").textContent=data.filtered.length?(data.start+1)+"–"+(data.start+list.length)+" of "+data.filtered.length:"0 records";
 $("entities-prev").disabled=state.entityPage===0;$("entities-next").disabled=data.start+list.length>=data.filtered.length;
}
function renderTransactions(){
 const data=page(state.transactions,$("transaction-search").value||"",state.transactionPage),list=data.visible.map(tx=>{
  const tr=document.createElement("tr");cell(tr,tx.transaction_id,"mono");cell(tr,tx.from_entity_id,"mono");cell(tr,tx.to_entity_id,"mono");cell(tr,Number(tx.amount).toLocaleString()+" "+tx.currency);cell(tr,date(tx.occurred_at));
  const status=cell(tr,tx.status);const tag=document.createElement("span");tag.className="tag tag-"+tx.status;tag.textContent=tx.status;status.replaceChildren(tag);return tr;
 });
 rows("transaction-rows",list,"No matching transactions found.",6);$("transaction-count").textContent=number(data.filtered.length)+" records loaded";
 $("transaction-page-info").textContent=data.filtered.length?(data.start+1)+"–"+(data.start+list.length)+" of "+data.filtered.length:"0 records";
 $("transactions-prev").disabled=state.transactionPage===0;$("transactions-next").disabled=data.start+list.length>=data.filtered.length;
}
function renderAlerts(){
 const items=state.alerts.filter(x=>Number(x.score)>=Number($("alert-min-score").value||0));
 const list=items.map(a=>{const tr=document.createElement("tr");cell(tr,(a.signal||"").replaceAll("_"," "),"signal-name");const s=cell(tr,a.score);const chip=document.createElement("span");chip.className="score-chip";chip.textContent=String(a.score);s.replaceChildren(chip);cell(tr,(a.entity_ids||[]).join(", "));cell(tr,(a.transaction_ids||[]).length+(a.evidence_truncated?"+":""));cell(tr,a.explanation);const action=document.createElement("td");if(a.entity_ids?.[0])action.append(button("Review →",()=>openInvestigation(a.entity_ids[0])));tr.append(action);return tr;});
 rows("alert-rows",list,"No signals meet this filter.",6);
 $("alert-truncation").textContent=(state.alerts.some(x=>x.evidence_truncated)?"Some evidence lists are capped at 100 transaction IDs. ":"")+"Signals shown: "+items.length;
}
function renderOverviewAlerts(){
 const target=$("overview-alerts");target.replaceChildren();const items=[...state.alerts].sort((a,b)=>b.score-a.score).slice(0,5);
 if(!items.length){const p=document.createElement("p");p.className="empty";p.textContent="No current signals. This is not proof of low risk.";target.append(p);return;}
 items.forEach(a=>{const box=document.createElement("div");box.className="signal-item";const top=document.createElement("div");top.className="signal-top";const name=document.createElement("b");name.className="signal-name";name.textContent=a.signal.replaceAll("_"," ");const score=document.createElement("span");score.className="score-chip";score.textContent="Score "+a.score;top.append(name,score);const explain=document.createElement("div");explain.className="signal-text";explain.textContent=a.explanation;const meta=document.createElement("div");meta.className="signal-meta";meta.textContent=(a.entity_ids||[]).join(", ");box.append(top,explain,meta);target.append(box);});
}
function selectors(){
 const list=[$("transaction-source"),$("transaction-target"),$("investigation-entity")];
 list.forEach((select,i)=>{const old=select.value;select.replaceChildren(new Option(i===2?"Select an entity":"Select entity",""));state.entities.forEach(e=>select.add(new Option(e.entity_id+" · "+e.name,e.entity_id)));if(state.entities.some(e=>e.entity_id===old))select.value=old;});
}
function svg(name,attrs={}){const el=document.createElementNS(ns,name);Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,String(v)));return el;}
function drawGraph(targetId,data){
 const target=$(targetId);target.replaceChildren();if(!data?.nodes?.length){const p=document.createElement("p");p.className="empty";p.textContent="No graph nodes available. Add entities and posted transactions.";target.append(p);return;}
 const w=1000,h=targetId==="overview-graph"?260:520,cx=w/2,cy=h/2,r=Math.min(w*.36,h*.37),nodes=data.nodes.slice(0,60),positions=new Map();
 nodes.forEach((n,i)=>{const a=2*Math.PI*i/nodes.length-Math.PI/2;positions.set(n.id,{x:cx+Math.cos(a)*r,y:cy+Math.sin(a)*r});});
 const image=svg("svg",{viewBox:"0 0 "+w+" "+h,role:"group","aria-label":"Directed transaction relationship network"});
 const defs=svg("defs"),marker=svg("marker",{id:"arrow-"+targetId,viewBox:"0 0 10 10",refX:"9",refY:"5",markerWidth:"5",markerHeight:"5",orient:"auto"});
 marker.append(svg("path",{d:"M 0 0 L 10 5 L 0 10 z",fill:"#6c85a8"}));defs.append(marker);image.append(defs);
 (data.edges||[]).forEach(e=>{const a=positions.get(e.source),b=positions.get(e.target);if(a&&b)image.append(svg("line",{x1:a.x,y1:a.y,x2:b.x,y2:b.y,class:"graph-edge","marker-end":"url(#arrow-"+targetId+")"}));});
 nodes.forEach(n=>{const p=positions.get(n.id),score=Number(n.risk_score||0),fill=score>=50?"#a34f60":score>=25?"#9a763f":"#3e6d9e",g=svg("g",{tabindex:"0",role:"button","aria-label":"Investigate "+n.id+", score "+score}),circle=svg("circle",{cx:p.x,cy:p.y,r:targetId==="overview-graph"?13:19,fill,class:"graph-node"});
 const label=svg("text",{x:p.x,y:p.y+(targetId==="overview-graph"?28:36),class:"graph-label"});label.textContent=n.id.length>16?n.id.slice(0,14)+"…":n.id;
 const detail=svg("text",{x:p.x,y:p.y+(targetId==="overview-graph"?39:48),class:"graph-score"});detail.textContent="Score "+score;g.append(circle,label,detail);
 const inspect=()=>openInvestigation(n.id);g.addEventListener("click",inspect);g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();inspect();}});image.append(g);
 });
 target.append(image);
}
async function loadGraph(silent=false){
 if(!state.connected)return;try{const data=await request("/api/v1/graph?node_limit=60&edge_limit=160");state.graph=data;drawGraph("overview-graph",data);drawGraph("full-graph",data);
 $("graph-info").textContent=data.nodes.length+" nodes · "+data.edges.length+" directed links"+(data.truncated?" · truncated by configured limits":"");
 if(data.truncated&&!silent)toast("Graph is bounded. Review truncation metadata.");
 }catch(error){if(!silent)handle(error);}
}
async function loadAudit(){
 if(!state.connected)return;try{const page=await request("/api/v1/audit-events?limit=100&offset=0"),list=(page.items||[]).map(e=>{const tr=document.createElement("tr");cell(tr,"#"+e.event_id,"mono");cell(tr,date(e.occurred_at));cell(tr,e.action);cell(tr,e.object_type+" · "+e.object_id);cell(tr,String(e.request_id||"").slice(0,12)+"…","mono");return tr;});rows("audit-rows",list,"No audit events recorded.",5);
 }catch(error){handle(error);}
}
async function openInvestigation(id){view("investigation");$("investigation-entity").value=id;await investigate();}
async function investigate(){
 const id=$("investigation-entity").value;if(!id)return;const root=$("investigation-result");root.replaceChildren();const loading=document.createElement("p");loading.className="empty";loading.textContent="Building bounded investigation snapshot…";root.append(loading);
 try{renderInvestigation(await request("/api/v1/investigations/"+encodeURIComponent(id)+"?hops="+$("investigation-hops").value+"&transaction_limit=200"));}
 catch(error){root.replaceChildren();const p=document.createElement("p");p.className="empty";p.textContent=error.message;root.append(p);handle(error,false);}
}
function renderInvestigation(data){
 const root=$("investigation-result");root.replaceChildren();const summary=document.createElement("div");summary.className="investigation-summary";
 [["SUBJECT",data.subject.entity_id],["RISK POINTS",data.risk_score],["CONNECTED ENTITIES",data.connected_entities.length],["MATCHED TRANSACTIONS",data.transactions_matched_in_window]].forEach(([title,value])=>{const box=document.createElement("div");box.className="investigation-stat";const label=document.createElement("span");label.textContent=title;const b=document.createElement("b");b.textContent=String(value);box.append(label,b);summary.append(box);});root.append(summary);
 const grid=document.createElement("div");grid.className="detail-grid";
 const entities=document.createElement("article");entities.className="panel";const eh=document.createElement("div");eh.className="panel-head";const et=document.createElement("h3");et.textContent="Connected entities · "+data.hops+" hop(s)";eh.append(et);entities.append(eh);const el=document.createElement("div");el.className="detail-list";
 data.connected_entities.forEach(e=>{const box=document.createElement("div");box.className="signal-item";const top=document.createElement("div");top.className="signal-top";const id=document.createElement("b");id.className="signal-name";id.textContent=e.entity_id;const type=document.createElement("span");type.className="tag";type.textContent=e.entity_type;top.append(id,type);const detail=document.createElement("div");detail.className="signal-text";detail.textContent=e.name+(e.jurisdiction?" · "+e.jurisdiction:"");box.append(top,detail);el.append(box);});
 if(!data.connected_entities.length)el.textContent="No connected entities in this window.";entities.append(el);
 const signals=document.createElement("article");signals.className="panel";const sh=document.createElement("div");sh.className="panel-head";const st=document.createElement("h3");st.textContent="Related signals";sh.append(st);signals.append(sh);const sl=document.createElement("div");sl.className="detail-list";
 (data.alerts||[]).forEach(a=>{const box=document.createElement("div");box.className="signal-item";const top=document.createElement("div");top.className="signal-top";const name=document.createElement("b");name.className="signal-name";name.textContent=a.signal.replaceAll("_"," ");const score=document.createElement("span");score.className="score-chip";score.textContent="Score "+a.score;top.append(name,score);const detail=document.createElement("div");detail.className="signal-text";detail.textContent=a.explanation;box.append(top,detail);sl.append(box);});
 if(!(data.alerts||[]).length)sl.textContent="No configured signals matched this subject.";signals.append(sl);grid.append(entities,signals);root.append(grid);
 const panel=document.createElement("article");panel.className="panel table-panel";const heading=document.createElement("div");heading.className="panel-head";const title=document.createElement("h3");title.textContent="Transactions in analysis window";heading.append(title);panel.append(heading);
 const wrap=document.createElement("div");wrap.className="table-scroll";const table=document.createElement("table"),thead=document.createElement("thead"),hr=document.createElement("tr");["Transaction","From","To","Amount","Time","Status"].forEach(v=>{const th=document.createElement("th");th.textContent=v;hr.append(th);});thead.append(hr);const body=document.createElement("tbody");
 (data.transactions||[]).forEach(tx=>{const tr=document.createElement("tr");cell(tr,tx.transaction_id,"mono");cell(tr,tx.from_entity_id);cell(tr,tx.to_entity_id);cell(tr,Number(tx.amount).toLocaleString()+" "+tx.currency);cell(tr,date(tx.occurred_at));cell(tr,tx.status);body.append(tr);});
 if(!(data.transactions||[]).length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=6;td.className="empty-cell";td.textContent="No matching transactions in this window.";tr.append(td);body.append(tr);}
 table.append(thead,body);wrap.append(table);panel.append(wrap);const foot=document.createElement("div");foot.className="table-foot";foot.textContent=data.transactions_returned+" returned"+(data.transactions_truncated?" · Results truncated by configured limits":"");panel.append(foot);root.append(panel);
 const note=document.createElement("p");note.className="muted small";note.textContent=data.notice+(data.analysis_truncated?" Analysis snapshot is truncated.":"");root.append(note);
}
function handle(error,global=true){if(error.status===401){state.connected=false;state.key="";status("error","API key required");dialog();return;}if(global)message(error.message||"Request failed.");}
function localTime(dateValue){const d=new Date(dateValue.getTime()-dateValue.getTimezoneOffset()*60000);return d.toISOString().slice(0,16);}
async function submitEntity(event){
 event.preventDefault();const form=event.currentTarget,d=new FormData(form),payload={entity_id:String(d.get("entity_id")).trim(),name:String(d.get("name")).trim(),entity_type:String(d.get("entity_type")),jurisdiction:String(d.get("jurisdiction")||"").trim()||null};
 try{await request("/api/v1/entities",{method:"POST",body:JSON.stringify(payload)});form.reset();toast("Entity created.");await refreshAll();}catch(error){handle(error);}
}
async function submitTransaction(event){
 event.preventDefault();const form=event.currentTarget,d=new FormData(form),source=String(d.get("from_entity_id")),target=String(d.get("to_entity_id"));if(source===target){toast("Source and destination must differ.",true);return;}
 const payload={transaction_id:String(d.get("transaction_id")).trim(),from_entity_id:source,to_entity_id:target,amount:String(d.get("amount")),currency:String(d.get("currency")).trim().toUpperCase(),occurred_at:new Date(String(d.get("occurred_at"))).toISOString(),channel:String(d.get("channel")||"unknown").trim()||"unknown",status:String(d.get("status"))};
 try{await request("/api/v1/transactions",{method:"POST",body:JSON.stringify(payload)});form.reset();$("transaction-time").value=localTime(new Date());form.elements.namedItem("currency").value="INR";form.elements.namedItem("channel").value="unknown";toast("Transaction created.");await refreshAll();}catch(error){handle(error);}
}
function bind(){
 all(".nav").forEach(b=>b.addEventListener("click",()=>view(b.dataset.view)));
 all("[data-go]").forEach(b=>b.addEventListener("click",()=>view(b.dataset.go)));
 $("connection-button").addEventListener("click",dialog);$("cancel-connection").addEventListener("click",()=>$("connection-dialog").close());
 $("connection-form").addEventListener("submit",async e=>{e.preventDefault();const key=$("api-key-input").value;$("api-key-input").value="";try{await connect(key);}catch(_){}});
 $("refresh-button").addEventListener("click",refreshAll);$("entity-form").addEventListener("submit",submitEntity);$("transaction-form").addEventListener("submit",submitTransaction);
 $("investigation-form").addEventListener("submit",e=>{e.preventDefault();investigate();});$("graph-refresh").addEventListener("click",()=>loadGraph());
 $("entity-search").addEventListener("input",()=>{state.entityPage=0;renderEntities();});$("transaction-search").addEventListener("input",()=>{state.transactionPage=0;renderTransactions();});
 $("alert-min-score").addEventListener("change",async()=>{if(!state.connected)return;try{const result=await request("/api/v1/alerts?min_score="+encodeURIComponent($("alert-min-score").value));state.alerts=result.items||[];renderAlerts();renderOverviewAlerts();}catch(error){handle(error);}});
 $("entities-prev").addEventListener("click",()=>{state.entityPage=Math.max(0,state.entityPage-1);renderEntities();});$("entities-next").addEventListener("click",()=>{state.entityPage++;renderEntities();});
 $("transactions-prev").addEventListener("click",()=>{state.transactionPage=Math.max(0,state.transactionPage-1);renderTransactions();});$("transactions-next").addEventListener("click",()=>{state.transactionPage++;renderTransactions();});
 $("transaction-time").value=localTime(new Date());
}
bind();connect("").catch(()=>{});
})();