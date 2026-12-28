"use strict";
const $ = id => document.getElementById(id);
const {builds,groups} = JSON.parse($("dataset").textContent);
const versions = builds.map(b => b.version);
const archive = new Map(builds.map(b => [b.version,new Map(b.rows.map(r => [r.id,r]))]));
const rowAt = (v,k) => archive.get(v).get(k);
const repo = "https://github.com/ALTERLK/rotation-check";
const query = new URLSearchParams(location.search);
let lang = Number(query.get("lang")==="en");
let key = archive.get(versions[0]).has(query.get("case")) ? query.get("case") : "Y1";
let group = rowAt(versions[0],key).group;
let left = versions.includes(query.get("a")) ? query.get("a") : groups[group].before;
let right = versions.includes(query.get("b")) ? query.get("b") : groups[group].fixed;
const tr = (zh,en) => lang ? en : zh;
const nameOf = row => lang ? english[row.id] : row.title;
const t = k => labels[k][lang];
function el(tag,text,cls) {
  const e=document.createElement(tag);
  if(text!==undefined)e.textContent=text;
  if(cls)e.className=cls;
  return e;
}
function link(text,href){
  const e=el("a",text);
  e.href=href;e.target="_blank";e.rel="noopener";
  return e;
}
function pick(g,v) {
  group=g;
  [left,right]=v===groups[g].fixed ? [groups[g].before,v] : [v,groups[g].fixed];
  key=builds[0].rows.find(r=>r.group===g).id;
  paint();showCase();
}
function matrix() {
  const head=el("tr");
  head.append(el("th",tr("机制","Mechanic")));
  for(const v of versions)head.append(el("th","v"+v,[left,right].includes(v)?"scope":""));
  $("matrix").replaceChildren(head);
  for(const [g,m] of Object.entries(groups)){
    const line=el("tr"),label=el("td"),title=el("button",undefined,"name"+(g===group?" active":""));
    const [a,b]=parts[g][lang];
    title.append(el("b",a),el("span",b));
    title.onclick=()=>pick(g,m.before);
    label.append(title);line.append(label);
    for(const build of builds){
      const count=build.rows.filter(r=>r.group===g&&!r.pass).length;
      const cell=el("td"),bt=el("button",count?count+" / 6":"✓ "+t("ok"),count?"fail":"ok");
      bt.dataset.group=g;
      bt.dataset.version=build.version;
      const selected=g===group&&[left,right].includes(build.version);
      bt.classList.toggle("chosen",selected);
      bt.setAttribute("aria-pressed",selected);
      bt.setAttribute("aria-label",a+" v"+build.version+" "+count+tr(" 个场景失败"," failures"));
      bt.onclick=()=>pick(g,build.version);
      cell.append(bt);line.append(cell);
    }
    $("matrix").append(line);
  }
  $("totals").replaceChildren(el("span",t("totals")),...builds.map(b=>el("span",b.failed+" / "+b.rows.length)));
}
function switchCase(next) {
  const target=rowAt(versions[0],next);
  if(target.group!==group){
    group=target.group;
    left=groups[group].before;
    right=groups[group].fixed;
  }
  key=next;
  paint();
  showCase();
}
function showCase(){
  const target=$("compare").getBoundingClientRect();
  if(target.top<0 || target.top>128) $("compare").scrollIntoView({block:"start"});
}
const symbols={
  yanfei:"M13 2c3 7-3 7 1 11 2-1 3-3 3-5 7 8 1 14-5 14S2 16 6 9c0 2 1 3 2 3 0-4 5-5 5-10ZM12 15l-2 4m4-2-2 2",
  zhongli:"M3 14l9-11 9 11-9 8-9-8Zm5-1 4-5 4 5-4 4-4-4Zm4 4v5",
  venti:"M2 8h11a3 3 0 1 0-3-3M4 12h15a2 2 0 1 0-2-2M2 16h11a3 3 0 1 1-3 3",
  illuga:"M15 3a9 9 0 1 0 6 13A10 10 0 0 1 15 3Zm4 3v6m-3-3h6M7 13l2-2 2 2-2 2-2-2Z"
};
function presentCases(){
  $("gtitle").textContent=parts[group][lang].join("  /  ")+"  /  "+(lang?kind[rowAt(left,key).role]:rowAt(left,key).role);
  $("source").href="https://github.com/genshinsim/gcsim/pull/"+groups[group].pr;
  $("source").textContent=t("source")+" #"+groups[group].pr+" ↗";
  $("cases").replaceChildren();
  for(const name of Object.keys(groups)){
    const pack=el("div",undefined,"pack"+(group===name?" open":""));
    const label=el("button",undefined,"group"),[who,what]=parts[name][lang];
    label.dataset.section=name;
    const icon=el("span",undefined,name);
    icon.innerHTML='<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path d="'+symbols[name]+'"/></svg>';
    label.append(icon,el("b",who),el("span",what),el("i",group===name?"−":"+"));
    const items=builds[0].rows.filter(r=>r.group===name).sort((a,b)=>a.id.localeCompare(b.id));
    label.setAttribute("aria-expanded",group===name);
    label.onclick=()=>switchCase(items[0].id);
    pack.append(label);
    if(group===name){
      const entries=el("div",undefined,"items");
      for(const row of items){
        const bt=el("button");
        bt.dataset.key=row.id;
        bt.setAttribute("aria-pressed",row.id===key);
        bt.append(el("b",row.id),el("span",nameOf(row)));
        bt.onclick=()=>switchCase(row.id);
        entries.append(bt);
      }
      pack.append(entries);
    }
    $("cases").append(pack);
  }
}
function metric(r){
  if(r.group==="zhongli"){
    const hit=r.hits.find(h=>h.abil==="Stone Stele (Initial)");
    return [hit?hit.damage.toFixed(2):"—",tr("生成伤害","Initial DMG")];
  }
  return [r.damage.toFixed(2),r.group==="yanfei"?tr("重击伤害","Charged DMG"):tr("首击伤害","First hit")];
}
function summary(r,reference){
  const charges=r.hits.at(-1);
  if(r.group==="yanfei"){
    const pct=charges.bonus_dmg*100;
    if(!reference)return tr("未开大，重击增伤为 ","No Burst. Charged attack bonus is ")+pct.toFixed(1)+"%.";
    const diff=pct-reference.hits.at(-1).bonus_dmg*100;
    if(Math.abs(diff)<1e-6)return tr("重击增伤与未开大组一致，均为 ","Matches the no-Burst control at ")+pct.toFixed(1)+"%"+tr("。"," bonus.");
    return tr("重击增伤比未开大组"+(diff>0?"高 ":"低 "),"Bonus ")+Math.abs(diff).toFixed(1)
      +tr(" 个百分点。"," pp "+(diff>0?"above":"below")+" the no-Burst control.");
  }
  if(r.group==="zhongli"){
    const n=r.hits.filter(h=>h.abil==="Stone Stele (Initial)").length;
    const ticks=r.hits.filter(h=>h.abil==="Stone Stele (Tick)").length;
    return tr("岩脊生成造成 "+n+" 次命中，后续共鸣 "+ticks+" 次。","Initial hits: "+n+". Subsequent pulses: "+ticks+".");
  }
  if(r.group==="venti"){
    const rate=r.hits[0].cr*100,count=r.hits.filter(h=>h.is_crit).length;
    return tr("面板暴击率 "+rate+"%，"+r.hits.length+" 次命中中有 "+count+" 次暴击。","CRIT Rate: "+rate+"%. Critical hits: "+count+" of "+r.hits.length+".");
  }
  if(!reference)return tr("基础面板的技能伤害应为正。","Expected positive skill damage at base stats.");
  const d=r.damage-reference.damage;
  return tr("与基础面板的伤害差值为 ","Damage change from base stats: ")+(d>0?"+":"")+d.toFixed(2)+tr("。",".");
}
function card(v,r,reference,opposite){
  const box=el("div",undefined,"card");
  const heading=el("div",undefined,"headline");
  const [n,label]=metric(r);
  heading.append(el("span","v"+v,"build"),el("span",t(r.pass?"ok":"fail"),"pill "+(r.pass?"ok":"fail")),
                 el("b",n,"value"),el("span",label,"unit"));
  box.append(heading,el("p",summary(r,reference),"verdict"));
  const actions=el("div",undefined,"track");
  for(const [frame,a,who] of r.actions){
    if(actions.children.length)actions.append(el("i","›"));
    const token=el("span");
    const target=who?(lang?" ":"")+(moves[who]?.[lang]??who):"";
    token.append(el("strong","F"+frame+" "),document.createTextNode((moves[a]?.[lang]??a)+target));
    actions.append(token);
  }
  const hits=el("table",undefined,"hits"),head=el("tr");
  for(const title of tr(["命中事件","基础伤害","增伤","暴击","伤害"],["Hit","Base DMG","Bonus","CRIT","DMG"]))head.append(el("th",title));
  hits.append(head);
  for(const h of r.hits){
    const line=el("tr"),ability=el("td");
    ability.append(el("b","F"+h.frame),document.createTextNode(abilities[h.abil]?.[lang]??h.abil));
    line.append(ability);
    const peer=opposite?.hits.find(x=>x.frame===h.frame&&x.abil===h.abil);
    const values = {base_dmg:h.base_dmg.toFixed(2),bonus_dmg:(h.bonus_dmg*100).toFixed(1)+"%",is_crit:h.is_crit?tr("是","Yes"):tr("否","No"),damage:h.damage.toFixed(2)};
    for(const [field,val] of Object.entries(values)){
      const changed=opposite&&(!peer||peer[field]!==h[field]);
      line.append(el("td",val,changed?"changed "+(r.pass?"ok":"fail"):""));
    }
    hits.append(line);
  }
  box.append(actions,hits);
  return box;
}
// A single frame can contain two different hits, e.g. the stele and the hold.
let events=[], current=0, span=0;
function buildEvents(a,b) {
  const set=new Map();
  for(const row of [a,b]){
    for(const hit of row.hits)set.set(hit.frame+"/"+hit.abil,{frame:hit.frame,abil:hit.abil});
  }
  return [...set.values()].sort((x,y)=>x.frame-y.frame);
}
function hitAt(row,e){
  return row.hits.find(h=>h.frame===e.frame&&h.abil===e.abil);
}
function ability(e){
  return abilities[e.abil]?.[lang]??e.abil;
}
function actionText(action){
  const [,verb,who]=action;
  const target=who?(lang?" ":"")+(moves[who]?.[lang]??who):"";
  return (moves[verb]?.[lang]??verb)+target;
}
function place(e,frame){
  e.style.left=100*frame/span+"%";
  return e;
}
function lane(title,cls){
  const track=el("div",undefined,"lane "+cls);
  const space=el("div",undefined,"plot");
  track.append(el("div",title,"axis"),space);
  $("wave").append(track);
  return space;
}
function draw(){
  const a=rowAt(left,key),b=rowAt(right,key);
  $("prev").disabled=current===0;
  $("next").disabled=current===events.length-1;
  $("readout").textContent="F"+events[current].frame;
  $("wave").replaceChildren();
  const end=Math.max(...a.actions.map(x=>x[0]),...events.map(e=>e.frame));
  const step=end<60?10:end<100?15:end<185?30:end<365?60:90;
  span=Math.ceil((end+step*0.48)/step)*step;
  const ruler=lane(tr("帧","Frame"),"ruler");
  const width=ruler.clientWidth||720;
  for(let f=0;f<=span;f+=step){
    const label=place(el("span",String(f),"tick"),f);
    if(width<395&&f/step%2)label.classList.add("minor");
    ruler.append(label);
  }
  const swing=place(el("div",undefined,"playhead"),events[current].frame);
  ruler.append(swing);
  const movesPlot=lane(tr("角色操作","Actions"),"actions");
  const actions=new Map();
  for(const act of a.actions)actions.set(act[0],[...(actions.get(act[0])||[]),actionText(act)]);
  const points=[...actions.keys()];
  for(const [i,f] of points.entries()){
    const stop=points[i+1]??end;
    const line=actions.get(f).join(" · ");
    const block=place(el("div",undefined,"segment"),f);
    const w=(stop-f)*100/span;
    block.style.width=w+"%";block.title="F"+f+"  "+line;
    block.append(el("strong","F"+f),el("span",line));
    const short=actions.get(f).at(-1);
    if(w*width/100<line.length*(lang?7:12)+60){
      block.lastChild.textContent=short;
      if(w*width/100<short.length*(lang?7:12)+48)block.firstChild.hidden=true;
      if(w*width/100<short.length*(lang?7:12)+17){
        block.firstChild.hidden=false;
        block.classList.add("short");
      }
    }
    if(w*width/100<37)block.classList.add("tiny");
    movesPlot.append(block);
  }
  for(const [v,row] of [[left,a],[right,b]]){
    const placeHits=lane("v"+v,"release");
    const frames=[...new Set(events.map(e=>e.frame))];
    for(const [i,f] of frames.entries()){
      const all=events.filter(e=>e.frame===f);
      const choice=all.find(e=>e===events[current])??all.at(-1);
      const hit=hitAt(row,choice);
      const text=hit?hit.damage.toFixed(2):tr("缺失","Missing");
      const mark=place(el("button",undefined,"mark"),f);
      mark.classList.toggle("selected",choice===events[current]);
      mark.classList.toggle("missing",!hit);
      mark.setAttribute("aria-label","v"+v+" F"+f+" "+ability(choice)+" "+text);
      mark.title=mark.getAttribute("aria-label");
      mark.append(el("i"),el("span",text));
      const room=(frames[i+1]??span)-f;
      if(f/span>0.72 || (room*width/span<70&&i===frames.length-1))mark.classList.add("left");
      if(width<440 && frames.length>2 && choice!==events[current])mark.classList.add("pointOnly");
      mark.onclick=()=>selectHit(events.indexOf(choice),true);
      placeHits.append(mark);
    }
  }
  const chips=events.map((e,i)=>{
    const bt=el("button");
    bt.dataset.hit=i;
    bt.append(el("b","F"+e.frame),el("span",ability(e)));
    bt.setAttribute("aria-pressed",i===current);
    bt.onclick=()=>selectHit(i,true);
    return bt;
  });
  $("events").replaceChildren(...chips);
}
function selectHit(i,focus=false){
  current=Math.max(0,Math.min(events.length-1,i));
  draw();
  comparison();
  if(focus)$("events").children[current].focus({preventScroll:true});
}
$("prev").onclick=()=>selectHit(current-1);
$("next").onclick=()=>selectHit(current+1);
$("timeline").addEventListener("keydown",e=>{
  if(!["ArrowLeft","ArrowRight"].includes(e.key))return;
  e.preventDefault();selectHit(current+(e.key==="ArrowLeft"?-1:1),true);
});
let resizeFrame;
window.addEventListener("resize",()=>{
  cancelAnimationFrame(resizeFrame);
  resizeFrame=requestAnimationFrame(draw);
});
function explain(a,b){
  if(!a||!b){
    const v=a?right:left;
    return tr("v"+v+" 没有记录这次命中。长按技能和岩脊生成发生在同一帧，需分别计数。",
              "The hit is absent in v"+v+". The hold and the stele spawn share a frame, but count as separate hits.");
  }
  const delta=Math.abs(a.damage-b.damage);
  if(a.bonus_dmg!==b.bonus_dmg){
    const pp=(Math.abs(a.bonus_dmg-b.bonus_dmg)*100).toFixed(1);
    return tr("基础伤害相同，均未暴击。两版重击增伤相差 "+pp+" 个百分点，最终伤害相差 "+delta.toFixed(2)+"。",
              "Same base damage, neither hit crits. A "+pp+" percentage point bonus gap accounts for "+delta.toFixed(2)+" damage.");
  }
  if(a.is_crit!==b.is_crit){
    return tr("两版的面板暴击率均为 "+(a.cr*100).toFixed(0)+"%，实际暴击判定不同。",
              "Both builds have "+(a.cr*100).toFixed(0)+"% CRIT Rate, but only one hit was critical.");
  }
  if(a.base_dmg!==b.base_dmg){
    return tr("增伤与暴击判定一致。伤害差异起始于技能基础伤害的计算。",
              "Both hits have the same bonus and CRIT state. The difference is already present in base damage.");
  }
  if(group==="yanfei"&&events[current].abil==="Done Deal"){
    return tr("元素爆发命中时，两版伤害一致。选择后续重击，检查角色离场后的增伤。",
              "The Burst deals identical damage. Step to the charged hit to check which bonuses survived.");
  }
  if(group==="yanfei"&&key==="Y4")return tr("未施放元素爆发。两版重击仅有 24.0% 的基础增伤，可作为切人后的对照。",
    "No Burst was used. Both charged hits retain only the 24.0% base bonus, the control for the swap test.");
  if(group==="yanfei"&&key!=="Y4"&&events[current].abil==="Charge Attack"){
    const r=rowAt(left,key);
    return (r.role==="对照"?tr("烟绯始终留场。","Yanfei stayed on field. "):tr("烟绯切出后再切回。","Yanfei switched out and back. "))+summary(r,rowAt(left,r.ref));
  }
  if(group==="zhongli"&&events[current].abil==="Stone Stele (Hold)")return tr("长按技能在两版中均命中。选择同一帧的「生成」，单独核对岩脊的初始伤害。","Both holds hit. Inspect the initial hit on the same frame to isolate stele damage.");
  return tr("两版在这次命中的基础伤害、增伤、暴击和最终伤害上均一致。",
            "Base damage, bonus, CRIT state and final damage match for this hit.");
}
function comparison(){
  const e=events[current],rows=[rowAt(left,key),rowAt(right,key)];
  const hits=rows.map(row=>hitAt(row,e));
  $("selection").replaceChildren(el("b","F"+e.frame),document.createTextNode(ability(e)+" · "+tr("命中对比","Hit comparison")));
  const table=el("table",undefined,"hits");
  const head=el("tr");
  for(const label of tr(["版本","基础伤害","增伤","暴击","最终伤害","用例判定"],["Release","Base DMG","Bonus","CRIT","Hit DMG","Case"]))head.append(el("th",label));
  table.append(head);
  for(let i=0;i<2;i++){
    const row=rows[i],hit=hits[i],other=hits[1-i];
    const line=el("tr",undefined,"card");
    line.append(el("td","v"+[left,right][i]));
    const show=hit?[hit.base_dmg.toFixed(2),(hit.bonus_dmg*100).toFixed(1)+"%",hit.is_crit?tr("是","Yes"):tr("否","No"),hit.damage.toFixed(2)]:["—","—","—","—"];
    for(const [j,field] of ["base_dmg","bonus_dmg","is_crit","damage"].entries()){
      const changed=hit?.[field]!==other?.[field];
      const cell=el("td",show[j],(changed?"changed ":"")+(j===3?"value":""));
      line.append(cell);
    }
    line.append(el("td",(row.pass?"✓ ":"× ")+t(row.pass?"ok":"fail"),row.pass?"ok":"fail"));
    table.append(line);
  }
  $("detail").replaceChildren(table);
  $("meaning").textContent=explain(...hits);
}
function details(){
  const row=rowAt(left,key);
  $("title").replaceChildren(el("span",key),document.createTextNode(key==="Y1"?tr("烟绯开大后切人，切回再重击","Yanfei’s charged hit after a swap"):nameOf(row)));
  $("rule").textContent=expectation(row);
  $("old").value=left;$("new").value=right;
  const was=events[current];
  const keep=$("wave").dataset.scenario===key;
  $("wave").dataset.scenario=key;
  events=buildEvents(row,rowAt(right,key));
  let index=keep?events.findIndex(e=>e.frame===was?.frame&&e.abil===was?.abil):-1;
  if(index<0)index=events.findIndex(e=>group==="zhongli"?e.abil==="Stone Stele (Initial)":e.frame===row.frame);
  selectHit(Math.max(0,index));
  const ref=$("reference");
  if(row.ref){
    const compare=rowAt(left,row.ref),btn=el("button",t("ref")+" "+row.ref+tr("：",": ")+nameOf(compare)+" ↗");
    btn.onclick=()=>switchCase(row.ref);
    const a=metric(compare)[0],b=metric(rowAt(right,row.ref))[0];
    ref.replaceChildren(btn,el("span",tr("伤害 ","DMG ")+(a===b?a:a+" → "+b)));
  }else ref.textContent=tr("该场景直接检验预期值。","This scenario checks an absolute expectation.");
  $("config").textContent=row.config;
  $("receipts").replaceChildren(...[left,right].map(v=>{
    const line=el("div");
    line.append(el("b","v"+v),link(t("raw")+" ↗",repo+"/blob/main/evidence/samples/"+v+"/"+key+".json"),
                el("code",rowAt(v,key).seeds.join("  ")));
    return line;
  }));
}
function paint(){
  const oldFocus=document.activeElement?.dataset;
  const id=oldFocus?.key,g=oldFocus?.group,v=oldFocus?.version;
  document.documentElement.lang=tr("zh-CN","en");
  document.title="Rotation Check · "+t("title");
  document.querySelectorAll("[data-t]").forEach(x=>x.textContent=t(x.dataset.t));
  $("zh").setAttribute("aria-pressed",!lang);
  $("en").setAttribute("aria-pressed",!!lang);
  $("mode").textContent=t(offline?"mode":"live");
  $("home").href=tr("?","?lang=en");
  $("lab").textContent=tr("补充实验：莉奈娅战技重施的时间边界 →","Further study: Linnea’s recast timing →");
  $("lab").href=(hosted?"./":"https://alterlk.github.io/rotation-check/")+"linnea.html?lang="+tr("zh","en");
  $("more").textContent=t($("raw").hidden?"more":"less");
  for(const [tag,key] of Object.entries({old:"left",new:"right",swap:"flip",film:"watch",close:"close",ver:"version"})){
    $(tag).setAttribute("aria-label",t(key));$(tag).title=t(key);
  }
  const n=builds.reduce((s,b)=>s+b.rows.length*b.repeat,0);
  $("stats").textContent=tr(versions.length+" 个版本  /  "+n+" 次回放",versions.length+" releases  /  "+n+" replays");
  $("count").textContent=builds[0].rows.length;
  $("prev").setAttribute("aria-label",t("prev"));
  $("next").setAttribute("aria-label",t("next"));
  matrix();presentCases();details();
  const selected=document.querySelector('.items [aria-pressed="true"]');
  if(selected?.parentNode.scrollWidth>selected?.parentNode.clientWidth){
    selected.parentNode.scrollLeft=selected.offsetLeft-9;
  }
  if(id)document.querySelector('[data-key="'+id+'"]')?.focus({preventScroll:true});
  if(v&&g)document.querySelector('[data-group="'+g+'"][data-version="'+v+'"]')?.focus({preventScroll:true});
  const url=new URL(location.href);
  if(url.hash==="#overview")url.hash="";
  for(const [k,value] of Object.entries({case:key,a:left,b:right,lang:tr("zh","en")}))url.searchParams.set(k,value);
  if(location.protocol!=="file:")history.replaceState(null,"",url);
}
function language(value){
  lang=value;paint();
  if(!offline&&activeJob)review(activeJob).catch(fail);
}
for(const id of ["old","new","ver"])$(id).replaceChildren(...versions.map(v=>new Option("v"+v,v)));
$("ver").value=versions.at(-1);
$("zh").onclick=()=>language(0);
$("en").onclick=()=>language(1);
$("old").onchange=e=>{left=e.target.value;paint()};
$("new").onchange=e=>{right=e.target.value;paint()};
$("swap").onclick=()=>{[left,right]=[right,left];paint()};
$("more").onclick=()=>{
  $("raw").hidden=!$("raw").hidden;
  $("more").textContent=t($("raw").hidden?"more":"less");
  $("more").setAttribute("aria-expanded",!$("raw").hidden);
};
const video=$("player").querySelector("video");
const hosted=location.hostname==="alterlk.github.io"||location.pathname.endsWith("/docs/index.html")||(offline&&location.protocol!=="file:");

$("film").hidden=location.protocol==="file:"&&!hosted;
function play(){
  const base=hosted?"./media/":"https://alterlk.github.io/rotation-check/media/";
  video.src=base+"walkthrough-"+tr("zh","en")+".mp4";
  if(location.protocol!=="file:")history.replaceState(null,"",location.pathname+location.search+"#video");
  $("player").showModal();
  video.play().catch(()=>{});
}
$("film").onclick=play;
$("close").onclick=()=>$("player").close();
$("player").onclose=()=>{
  video.pause();video.removeAttribute("src");video.load();
  if(location.protocol!=="file:")history.replaceState(null,"",location.pathname+location.search);
};
let activeJob="";
function fail(e){$("notice").textContent=e.message}
async function api(url,options){
  const r=await fetch(url,options);
  if(!r.ok)throw Error(tr("请求失败","Request failed")+" ("+r.status+")");
  return r.json();
}
async function review(id){
  activeJob=id;
  const result=await api("/api/runs/"+id),box=$("review");
  if(activeJob!==id)return result.state;
  box.replaceChildren(el("p",["v"+result.version,result.state,result.error_text].filter(Boolean).join(" · ")));
  if(result.result){
    const rows=result.result.rows;
    const changed=rows.filter(x=>{
      const base=rowAt(result.version,x.id);
      return x.pass!==base.pass||x.frame!==base.frame||Math.abs(x.damage-base.damage)>1e-6;
    });
    box.append(el("p",tr(result.failed+" 个场景失败。与存档相比，"+changed.length+" 个场景的判定、关键帧或伤害有变化。",
      result.failed+" failures. "+changed.length+" scenarios differ in verdict, key frame or damage from the archive.")));
    for(const row of rows){
      const d=el("details");
      d.append(el("summary",[row.id,nameOf(row),t(row.pass?"ok":"fail")].join(" · ")),card(result.version,row,rows.find(x=>x.id===row.ref)));
      box.append(d);
    }
  }
  return result.state;
}
async function refresh(){
  const items=await api("/api/runs");
  $("runs").replaceChildren(...items.map(row=>{
    const b=el("button",["v"+row.version,row.created_at.slice(0,19).replace("T"," "),row.state].join(" · "));
    b.onclick=()=>review(row.id).catch(fail);return b;
  }));
}
if(!offline){
  $("service").hidden=false;
  refresh().catch(fail);
  $("run").onclick=async()=>{
    $("run").disabled=true;
    try{
      const job=await api("/api/runs",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":crypto.randomUUID()},
        body:JSON.stringify({version:$("ver").value,repeats:1})});
      $("notice").textContent=tr("正在回放…","Running…");
      let status="running";
      for(let i=0;i<120&&status==="running";i++){
        await new Promise(resolve=>setTimeout(resolve,500));status=await review(job.id);
      }
      $("notice").textContent=status==="running"?tr("任务仍在运行，请稍后查询历史记录。","Still running. Check history later."):"";
      await refresh();
    }catch(e){fail(e)}finally{$("run").disabled=false}
  };
}
paint();
if(location.hash==="#video"&&!$("film").hidden)play();
