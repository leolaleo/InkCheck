"use strict";
const $ = id => document.getElementById(id);
const article = document.querySelector("article");
const names = {digits:"Digits",noise:"Noise",mixed:"Mixed",scan:"Scan",print:"Print"};
const tags = {line:"Line",column:"Line",field:"Field",number:"Number"};
let data, edits, current, collection, order, storageKey, scale = 1, loading = 0;
const pad = n => String(n).padStart(2,"0");
const raw = r => r.readers[data.primary];
const value = r => edits[r.index]?.text ?? raw(r).text;
const accepted = r => Boolean(edits[r.index]?.accepted);
function node(tag, text, cls=""){
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  return el;
}
async function api(path, body) {
  const res = await fetch("/api/"+path,body ? {method:"POST",body} : {});
  if(!res.ok) {
    const msg = (await res.json().catch(()=>({}))).detail;
    throw Error(typeof msg === "string" ? msg : "Unable to read this request. Check the file, page and selection.");
  }
  return res.json();
}
function openSet(batch, title, description, sample){
  data = batch;
  document.querySelector('.local').lastChild.nodeValue = batch.custom ? ' Custom weights' : ' Local session';
  collection = title;
  current = 0;
  storageKey = "inkcheck:"+batch.key;
  try { edits = JSON.parse(localStorage.getItem(storageKey)) || {}; } catch { edits = {}; }
  $("title").textContent = title;
  $("source").textContent = description;
  $("sample").querySelector("[value='custom']")?.remove();
  if (!sample) $("sample").prepend(new Option("Your scan","custom"));
  $("sample").value = sample || "custom";
  $("sort").value = "index";
  $("loading").hidden = true;
  $("export").disabled = false;
  article.hidden = false;
  render();
}
async function example(mode) {
  const ticket = ++loading;
  $("loading").textContent = "Reading the directory crops...";
  $("loading").hidden = false;
  article.hidden = true;
  $("sample").disabled = true;
  try {
    const batch = await api("demo?mode="+mode);
    if(ticket===loading) openSet(batch,"Galveston","City directory · 1899 to 1900",mode);
  } catch(e) {
    if(ticket===loading) $("loading").textContent = e.message+" Reopen the app to retry.";
  } finally { $("sample").disabled = false; }
}
function queue() {
  const done = data.rows.filter(accepted).length;
  $("count").textContent = done+" of "+data.rows.length+" accepted";
  const percent = Math.round(100*done/data.rows.length)+"%";
  $("percent").textContent = percent;
  $("progress").firstElementChild.style.width = percent;
  order = data.rows.slice();
  const sort = $("sort").value;
  if(sort==="score") order.sort((a,b)=>raw(a).score-raw(b).score);
  if(sort==="digits") order.sort((a,b)=>Number(b.flag==="Check digits")-Number(a.flag==="Check digits"));
  if(sort==="pending") order = order.filter(r=>!accepted(r));
  if(!order.length) {
    $("sort").value = "index";
    order = data.rows.slice();
  }
  const list = $("list");
  list.replaceChildren();
  for(const r of order){
    const btn = node("button","","item"+(current===r.index ? " active":""));
    btn.append(node("b",pad(r.index+1)),node("span",value(r)||"Empty reading"),
      node("em",accepted(r) ? "✓" : r.flag==="Check digits" ? "!" : "",accepted(r)?"":"warn"));
    btn.title = value(r);
    btn.onclick = ()=>{current=r.index;render();};
    list.append(btn);
  }
}
function zoom(multiplier=1){
  scale = Math.min(5,Math.max(.75,multiplier));
  const im = $("crop");
  if(!data) return;
  const [x,y,u,v] = data.rows[current].box;
  const width = Math.min($("glass").clientWidth, (u-x)/(v-y)*Math.max(60,$("glass").clientHeight*.78));
  im.style.width = width*scale+"px";
  $("zoom").textContent = Math.round(scale*100)+"%";
}
function choices(){
  const text = $("edit").value;
  const r = data.rows[current];
  const area = $("readings");
  area.replaceChildren();
  for (const [name,res] of Object.entries(r.readers)){
    const b = node("button","","option"+(text===res.text ? " selected":""));
    const draft = node("span","");
    for(const part of (res.text||"(empty)").split(/([0-9]+)/)){
      if(part) draft.append(node(/^\d+$/.test(part)&&r.flag==="Check digits"?"mark":"span",part));
    }
    const score = node("div",res.score.toFixed(3),"score");
    score.title = "Emission score. Useful for sorting within one reader.";
    b.append(node("b",names[name]),draft,score);
    b.onclick=()=>{ $("edit").value=res.text;save(false);$("edit").focus(); };
    area.append(b);
  }
}
function status(){
  const r = data.rows[current];
  $("flag").textContent = accepted(r) ? "Accepted" : r.flag || "Readers agree";
  $("flag").className = accepted(r)||!r.flag?"ok":"";
  $("accept").textContent = accepted(r) ? "Reopen" : (data.rows.filter(q=>!accepted(q)).length===1 ? "Accept" : "Accept & next");
  $("saved").textContent = edits[current] && !accepted(r) ? "Draft saved" : "";
}
function render(){
  queue();
  if(!order.some(r=>r.index===current)){current=order[0].index;queue();}
  const r = data.rows[current];
  $("which").textContent = tags[data.mode]+" "+pad(current+1);
  $("location").textContent = r.source;
  $("edit").value = value(r);
  $("crop").src = r.image;
  const [x,y,u,v] = r.box;
  $("size").textContent = (u-x)+" × "+(v-y)+" px";
  $("glass").scrollLeft = 0;
  zoom(1);
  const idx = order.findIndex(r=>r.index===current);
  $("prev").disabled = idx<=0;
  $("next").disabled = idx===order.length-1;
  $("caution").textContent = data.mode==="number" ?
    "Digits accepts only numbers. Verify the crop contains no letters, fractions or punctuation." :
    "Scores rank readings within one model. Check the image even when the readers agree.";
  choices();
  status();
  const list = $("list"), item = list.querySelector(".active");
  if(list.scrollWidth>list.clientWidth) list.scrollLeft = item.offsetLeft-list.offsetLeft-25;
  else if(item.offsetTop<list.scrollTop+list.offsetTop || item.offsetTop+item.offsetHeight>list.scrollTop+list.offsetTop+list.clientHeight)
    list.scrollTop=item.offsetTop-list.offsetTop;
}
function save(accept){
  $("edit").value = $("edit").value.replace(/[\r\n]+/g," ");
  edits[current] = {text:$("edit").value,accepted:accept};
  status();
  try { localStorage.setItem(storageKey,JSON.stringify(edits)); }
  catch { $("saved").textContent = "Export to keep edits"; }
  queue();
  choices();
}
function move(step){
  const idx = order.findIndex(r=>r.index===current);
  if(order[idx+step]) {current=order[idx+step].index;render();}
}
$("prev").onclick=()=>move(-1);
$("next").onclick=()=>move(1);
$("edit").oninput=()=>save(false);
$("reset").onclick=()=>{$("edit").value=raw(data.rows[current]).text;save(false);};
$("accept").onclick=()=>{
  const reopen = accepted(data.rows[current]);
  if(!reopen && !$("edit").value.trim() && !confirm("Accept this line as blank?"))return;
  const idx = order.findIndex(r=>r.index===current);
  const next = order.slice(idx+1).concat(order.slice(0,idx)).find(r=>!accepted(r));
  save(!reopen);
  if(!reopen && next) current=next.index;
  render();
  if(!reopen&&!next) $("saved").textContent="Set complete";
};
document.addEventListener("keydown",ev=>{
  if(!data||document.querySelector("dialog[open]"))return;
  if((ev.ctrlKey||ev.metaKey)&&ev.key==="Enter"){ev.preventDefault();$("accept").click();}
  if(ev.altKey&&["ArrowLeft","ArrowRight"].includes(ev.key)){ev.preventDefault();move(ev.key==="ArrowLeft"?-1:1);}
});
$("sort").onchange=()=>{queue();current=order[0].index;render();};
$("sample").onchange=()=>example($("sample").value);
$("zoomIn").onclick=()=>zoom(scale+.5);
$("zoomOut").onclick=()=>zoom(scale-.5);
$("zoom").onclick=()=>zoom();
window.addEventListener("resize",()=>zoom(scale));
$("contrast").onclick=()=>{
  const on = $("contrast").textContent==="Increase contrast";
  $("crop").style.filter=on?"grayscale(1) contrast(1.8)":"";
  $("contrast").textContent=on?"Original contrast":"Increase contrast";
};
document.querySelectorAll(".cross").forEach(b=>b.onclick=()=>b.closest("dialog").close());
$("about").onclick=()=>$("notes").showModal();
$("open").onclick=()=>$("upload").showModal();
$("export").onclick=()=>{
  const n = data.rows.filter(accepted).length;
  $("summary").textContent = n+" accepted · "+(data.rows.length-n)+" pending";
  $("txt").disabled = !n;
  $("downloads").showModal();
};
$("forget").onclick=()=>{
  if(confirm("Permanently remove the edits for this set from this browser?")){
    localStorage.removeItem(storageKey); edits={};render();$("downloads").close();
  }
};
function record(r){
  const result = {collection,model_version:data.key.split(":")[0],line:r.index+1,source:r.source,box:r.box.join(" "),mode:data.mode,
    reader:data.primary,original:raw(r).text,transcript:value(r),status:accepted(r)?"accepted":"pending",flag:r.flag};
  for(const [name,res] of Object.entries(r.readers)){
    result[name]=res.text;result[name+"_score"]=res.score;
  }
  return result;
}
function csvCell(value){
  const s = String(value);
  const prefix = /^\s*[=+@-]|^[\t\r\n]/.test(s)?"'":"";
  return '"'+prefix+s.replaceAll('"','""')+'"';
}
function download(content,ext,mime){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([content],{type:mime+";charset=utf-8"}));
  link.download="inkcheck_"+data.mode+"."+ext;
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
$("csv").onclick=()=>{
  const rows=data.rows.map(record);
  const table=[Object.keys(rows[0]),...rows.map(r=>Object.values(r))];
  download("\ufeff"+table.map(r=>r.map(csvCell).join(",")).join("\r\n"),"csv","text/csv");
};
$("txt").onclick=()=>download(data.rows.filter(accepted).map(value).join("\n")+"\n","txt","text/plain");
$("json").onclick=()=>download(JSON.stringify(data.rows.map(record),null,2),"json","application/json");

// Crop coordinates stay relative to the preview. The server slices the original.
const canvas=$("canvas"), ctx=canvas.getContext("2d");
let preview, box, start, request=0;
function draw(){
  if(!preview) return;
  ctx.drawImage(preview,0,0);
  if(!box)return;
  const [x,y,u,v]=box.map((n,i)=>n*(i%2?canvas.height:canvas.width));
  ctx.fillStyle="#0007";
  ctx.beginPath();ctx.rect(0,0,canvas.width,canvas.height);ctx.rect(x,y,u-x,v-y);ctx.fill("evenodd");
  ctx.lineWidth=3*canvas.width/canvas.clientWidth;ctx.strokeStyle="#ff6240";ctx.strokeRect(x,y,u-x,v-y);
}
function point(ev){
  const b=canvas.getBoundingClientRect();
  return [(ev.clientX-b.left)/b.width,(ev.clientY-b.top)/b.height].map(t=>Math.min(1,Math.max(0,t)));
}
canvas.onpointerdown=ev=>{start=point(ev);canvas.setPointerCapture(ev.pointerId);};
canvas.onpointermove=ev=>{
  if(!start)return;
  const [x,y]=point(ev);
  box=[Math.min(x,start[0]),Math.min(y,start[1]),Math.max(x,start[0]),Math.max(y,start[1])];
  draw();
};
canvas.onpointerup=canvas.onpointercancel=()=>{start=null;};
$("clearBox").onclick=()=>{box=null;draw();};
function form(){
  const body=new FormData();
  body.append("file",$("file").files[0]);body.append("page",$("page").value);
  return body;
}
async function loadPreview(){
  const id=++request;
  $("run").disabled=true;$("preview").hidden=true;$("error").textContent="";
  const f=$("file").files[0];
  if(!f)return;
  if(f.size>16*1024*1024){$("error").textContent="Choose a file up to 16 MB.";return;}
  try{
    const item=await api("preview",form());
    const img=new Image();img.src=item.image;await img.decode();
    if(id!==request)return;
    preview=img;box=null;
    $("pages").hidden=item.count===1;
    $("page").max=item.count;$("total").textContent="of "+item.count;
    canvas.width=img.width;canvas.height=img.height;$("preview").hidden=false;
    draw();$("run").disabled=false;
  }catch(e){if(id===request)$("error").textContent=e.message;}
}
$("file").onchange=()=>{$("page").value=1;$("pages").hidden=true;loadPreview();};
$("page").onchange=loadPreview;
$("mode").onchange=()=>{
  $("hint").textContent={line:"Frame one horizontal line with a small margin.",column:"Use dark print with clear gaps between rows. Check the detected lines before export.",number:"Use one number only. This reader cannot return letters or punctuation.",field:"For one printed word or surname. Compare Print for clean typeset text."}[$("mode").value];
};
$("mode").onchange();
$("run").onclick=async()=>{
  const body=form(), id=++loading;
  body.append("mode",$("mode").value);
  if(box) ["x","y","u","v"].forEach((k,i)=>body.append(k,String(box[i])));
  $("run").textContent="Reading..."; $("error").textContent="";
  const controls=[...$("upload").querySelectorAll("button,input,select")];
  controls.forEach(el=>el.disabled=true);
  try{
    const result=await api("read",body);
    if(id===loading){
      openSet(result,$("file").files[0].name,"Page "+$("page").value+" · "+$("mode").selectedOptions[0].text);
      $("upload").close();
    }
  }catch(e){$("error").textContent=e.message;}
  finally{controls.forEach(el=>el.disabled=false);$("run").textContent="Read selection";}
};
example("line");
