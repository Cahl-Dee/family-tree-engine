function renderTlRows(){
  const seen=new Set(),dotCls=w=>w==='migrated'||w==='arrived'?'migrated':w;
  const evLbl=w=>lang!=='es'?w:({born:'nació',married:'se casó',migrated:'migró',arrived:'migró',died:'falleció'}[w]||w);
  const snip=notes=>{if(!notes||!notes.length)return '';const raw=notes[0].replace(/\[([^\]]+)\]\((?:https?:\/\/|documents\/|ancestry\/media\/)[^)]+\)/g,'$1').replace(/\s+/g,' ').trim();if(raw.length<=150)return raw;const cut=raw.slice(0,150).replace(/\s+\S*$/,'');return cut+'…'};
  const slice=tlEv.slice(0,tlLim);
  $('tlrows').innerHTML=slice.map(([y,i,what,t,loc,orig,meta],ix)=>{const n=N[i],k=Math.floor(y/100)*100,a=seen.has(k)?'':` id="c${k}"`;seen.add(k);const sn=what==='born'&&!n.pub?snip(n.no):'';
    const ag=what!=='born'?fmtAge(calcAge(n,t,y)):'';
    const migRoute=what==='migrated'?((meta&&(meta.now||meta.fnow))?[orig?fmtMigration('',orig)+nowHtml(meta.fnow):'',loc?fmtMigration('',loc)+nowHtml(meta.now):''].filter(Boolean).join(' &rarr; '):fmtMigration(orig,loc)):'';
    const nowPl=what==='born'?nowHtml(n.bpn):what==='died'?nowHtml(n.dpn):'',odTxt=what==='born'?n.bod:what==='died'?n.dod:meta&&meta.od;
    const mTag=what==='migrated'?migTag(meta):'';
    const locPart=what==='migrated'?(migRoute?' · '+migRoute:''):(loc?(what==='born'?' · '+flagHtml(n,true)+esc(loc):' · '+esc(loc))+nowPl:(what==='born'&&birthFlag(n)?flagHtml(n):''));
    return `<div class="ev"${a} data-eix="${ix}" data-yr="${y}"><div class="yr">${y}</div><div class="body">${ppRow(i,{cls:'ev-row',sub:`<i class="ev-dot ${dotCls(what)}"></i>${evLbl(what)}${t!==String(y)?' '+esc(t):''}${ag?' · '+esc(ag):''}${locPart}${odTxt?' · '+origDateHtml(odTxt):''}${mTag?' '+mTag:''}${rel(i)?' · '+esc(rel(i)):''}`})}${sn?`<div class="sm" style="margin-top:4px">${esc(sn)}</div>`:''}${n.pub?`<span class="tag public" title="${esc(tr('Copied from another online family tree — not yet verified with primary records','Tomado de otro árbol familiar en línea — aún sin verificar con registros primarios'))}">${tr('Unverified tree','Árbol sin verificar')}</span>`:''}</div></div>`}).join('')+
    (tlEv.length>tlLim?`<div class="row" style="justify-content:center;margin-top:16px"><button class="act" id="tlmore">${tr(`Show more (${tlEv.length-tlLim} remaining)`,`Mostrar más (quedan ${tlEv.length-tlLim})`)}</button></div>`:'');
  const tm=$('tlmore');if(tm)tm.onclick=()=>{tlLim+=150;renderTlRows();syncTlScrub()};
}
let scrubTipT=0,scrubDragging=false;
function renderTlScrub(){
  const sc=$('tlscrub'),tk=$('ts-ticks');if(!sc||!tk)return;
  if(tlEv.length<12){sc.classList.remove('ready');tk.innerHTML='';return}
  sc.classList.add('ready');
  const maxTicks=7,n=tlEv.length,used=new Set(),marks=[];
  for(let k=0;k<maxTicks;k++){
    const f=maxTicks===1?0:k/(maxTicks-1);
    const ix=Math.round(f*(n-1)),yr=tlEv[ix][0];
    const lbl=String(yr);
    if(!used.has(lbl)){used.add(lbl);marks.push([f,lbl])}
  }
  tk.innerHTML=marks.map(([f,lbl])=>`<span style="top:${(f*100).toFixed(2)}%">${lbl}</span>`).join('');
  syncTlScrub();
}
function setScrubPos(frac,yr,showTip){
  const f=Math.max(0,Math.min(1,frac)),pct=(f*100).toFixed(2)+'%';
  const th=$('ts-thumb'),tp=$('ts-tip'),sc=$('tlscrub');
  if(th)th.style.top=pct;
  if(tp){tp.style.top=pct;if(yr!==undefined)tp.textContent=String(yr)}
  if(sc&&showTip){sc.classList.add('showtip');clearTimeout(scrubTipT);if(!scrubDragging)scrubTipT=setTimeout(()=>sc.classList.remove('showtip'),900)}
}
function syncTlScrub(showTip=false){
  if(scrubDragging||!tlEv.length)return;
  const v=$('v-timeline'),rows=$('tlrows');if(!v||!rows)return;
  // Auto-load more rows smoothly as user scrolls near bottom
  if(tlLim<tlEv.length&&v.scrollTop+v.clientHeight>=v.scrollHeight-600){
    tlLim=Math.min(tlEv.length,tlLim+200);
    renderTlRows();
  }
  const evs=rows.querySelectorAll('.ev');if(!evs.length)return;
  const maxScroll=Math.max(1,v.scrollHeight-v.clientHeight);
  const vr=v.getBoundingClientRect(),probeY=vr.top+Math.min(180,vr.height*0.3);
  let lo=0,hi=evs.length-1,best=0;
  while(lo<=hi){const mid=(lo+hi)>>1,top=evs[mid].getBoundingClientRect().top;if(top<=probeY){best=mid;lo=mid+1}else hi=mid-1}
  const eix=evs[best]&&evs[best].dataset.eix!==undefined?+evs[best].dataset.eix:0;
  const curYr=evs[best]&&evs[best].dataset.yr?+evs[best].dataset.yr:tlEv[eix][0];
  let frac=tlEv.length>1?eix/(tlEv.length-1):0;
  if(v.scrollTop<=4)frac=0;
  else if(tlLim>=tlEv.length&&v.scrollTop>=maxScroll-4)frac=1;
  setScrubPos(frac,curYr,showTip);
}
function jumpTlToFrac(frac,flash=false){
  if(!tlEv.length)return;
  const f=Math.max(0,Math.min(1,frac));
  const ix=Math.min(tlEv.length-1,Math.max(0,Math.round(f*(tlEv.length-1))));
  const yr=tlEv[ix][0];
  setScrubPos(f,yr,true);
  if(ix>=tlLim){tlLim=Math.min(tlEv.length,ix+60);renderTlRows()}
  const el=$('tlrows')?.querySelector(`.ev[data-eix="${ix}"]`);
  if(el){
    el.scrollIntoView({behavior:'auto',block:'center'});
    if(flash){el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1250)}
  }
}
(()=>{
  const sc=$('tlscrub'),v=$('v-timeline');if(!sc||!v)return;
  const fracOf=e=>{const r=sc.getBoundingClientRect();return Math.max(0,Math.min(1,(e.clientY-r.top)/Math.max(1,r.height)))};
  let dragRaf=0,lastF=0;
  sc.addEventListener('pointerdown',e=>{
    e.preventDefault();scrubDragging=true;sc.classList.add('drag','showtip');
    try{sc.setPointerCapture(e.pointerId)}catch{}
    lastF=fracOf(e);jumpTlToFrac(lastF,false);
  });
  sc.addEventListener('pointermove',e=>{
    const f=fracOf(e);
    if(scrubDragging){
      lastF=f;
      if(tlEv.length)setScrubPos(f,tlEv[Math.round(f*(tlEv.length-1))][0],true);
      if(!dragRaf)dragRaf=requestAnimationFrame(()=>{dragRaf=0;jumpTlToFrac(lastF,false)});
    }else if(tlEv.length){
      setScrubPos(f,tlEv[Math.round(f*(tlEv.length-1))][0],true);
    }
  });
  const endDrag=()=>{if(!scrubDragging)return;scrubDragging=false;sc.classList.remove('drag');jumpTlToFrac(lastF,true);clearTimeout(scrubTipT);scrubTipT=setTimeout(()=>sc.classList.remove('showtip'),700)};
  sc.addEventListener('pointerup',endDrag);sc.addEventListener('pointercancel',endDrag);
  sc.addEventListener('pointerleave',()=>{if(!scrubDragging)syncTlScrub(false)});
  let scrRaf=0;
  v.addEventListener('scroll',()=>{if(view!=='timeline'||scrubDragging)return;if(!scrRaf)scrRaf=requestAnimationFrame(()=>{scrRaf=0;syncTlScrub(true)})},{passive:true});
})();
let tlView='events',tlStoryFilter='all';
function tlStoryRel(st,viewer,vAnc,chObj){
  const ppl=(st.people||[]).filter(pid=>N[pid]);
  const fmt=(owner,word)=>lang==='es'?`${word} de ${first(owner)}`:`${first(owner)}'s ${word}`;
  const pluralAnc=(d)=>{
    const w=great(d,'parent');
    return lang==='es'?w.replace('padre/madre','padres').replace(/o\/a(?![a-z])/g,'os'):`${w}s`;
  };
  const pickFromAnc=(owner,ancMap,cands)=>{
    let bestD=Infinity,best=[];
    for(const pid of cands){
      const d=ancMap.get(pid);
      if(d>0&&d<bestD){bestD=d;best=[pid]}
      else if(d===bestD)best.push(pid);
    }
    if(!best.length)return null;
    if(best.length>=2){
      const hasPair=best.some((a,ix)=>best.slice(ix+1).some(b=>N[a].sp.some(x=>x[0]===b)));
      if(hasPair)return fmt(owner,pluralAnc(bestD));
    }
    const w=blood(best[0],owner);
    return w?fmt(owner,w):rel(best[0],viewer);
  };
  const direct=pickFromAnc(viewer,vAnc,ppl);
  if(direct)return {label:direct,mine:true};
  for(const pid of ppl){
    const b=blood(pid,viewer);
    if(b)return {label:fmt(viewer,b),mine:true};
  }
  const vSp=(N[viewer]&&N[viewer].sp||[]).map(x=>x[0]).filter(id=>N[id]);
  for(const sp of vSp){
    const spAnc=anc[sp]||(anc[sp]=up(sp));
    const spDirect=pickFromAnc(sp,spAnc,ppl);
    if(spDirect)return {label:spDirect,mine:false};
  }
  for(const sp of vSp){
    for(const pid of ppl){
      const sb=blood(pid,sp);
      if(sb)return {label:fmt(sp,sb),mine:false};
    }
  }
  const bp=chObj&&chObj.branch_person&&N[chObj.branch_person]?chObj.branch_person:null;
  const findAnchor=(cands)=>{
    let bestAnchor=null,bestIdx=Infinity,bestLen=Infinity;
    for(const pid of cands){
      const cp=connectPath(pid,viewer);
      if(!cp)continue;
      for(let ix=0;ix<cp.length-1;ix++){
        const k=cp[ix][0];
        if(!N[k]||N[k].u13)continue;
        const kAnc=anc[k]||(anc[k]=up(k));
        if(kAnc.has(pid)||blood(pid,k)){
          if(ix<bestIdx||(ix===bestIdx&&cp.length<bestLen)){bestAnchor=k;bestIdx=ix;bestLen=cp.length}
          break;
        }
      }
    }
    return bestAnchor;
  };
  const anchor=findAnchor(ppl)||(bp?findAnchor([bp]):null);
  if(anchor){
    const aAnc=anc[anchor]||(anc[anchor]=up(anchor));
    const aDirect=pickFromAnc(anchor,aAnc,ppl)||(bp?pickFromAnc(anchor,aAnc,[bp]):null);
    if(aDirect)return {label:aDirect,mine:false};
    for(const pid of [...ppl,...(bp?[bp]:[])]){
      const ab=blood(pid,anchor);
      if(ab)return {label:fmt(anchor,ab),mine:false};
    }
    return {label:tr(`${first(anchor)}'s line`,`Línea de ${first(anchor)}`),mine:false};
  }
  if(bp){
    const r=rel(bp,viewer);
    if(r)return {label:r,mine:vAnc.has(bp)||Boolean(blood(bp,viewer))};
  }
  return {label:tr('Extended family','Familia extendida'),mine:false};
}
function renderTimelineStories(){
  const items=(STORY&&STORY.timeline)||[];
  const viewer=storyMe();
  const vAnc=anc[viewer]||(anc[viewer]=up(viewer));
  const {mine}=buildPersonalChapters(viewer);
  const mineCh=new Set(mine.map(x=>x.ch.id));
  const isMine=st=>Boolean((st.chapter&&mineCh.has(st.chapter))||(st.people||[]).some(pid=>vAnc.has(pid)));
  const mineCount=items.filter(isMine).length;
  const canFilter=mineCount>0&&mineCount<items.length;
  if(!canFilter)tlStoryFilter='all';
  const filtered=tlStoryFilter==='mine'?items.filter(isMine):items;
  const sorted=[...filtered].sort((a,b)=>tdir==='desc'?b.year-a.year:a.year-b.year);
  const linePill=canFilter?`<div class="pill"><button data-tlf="all" class="${tlStoryFilter==='all'?'on':''}">${tr('All Stories','Todas')} (${items.length})</button><button data-tlf="mine" class="${tlStoryFilter==='mine'?'on':''}">${tr(`${esc(first(viewer))}'s line`,`Línea de ${esc(first(viewer))}`)} (${mineCount})</button></div>`:'';
  const seg=`<div class="seg"><div class="pill"><button data-tlv="stories" class="on">${tr('Stories','Historias')} (${items.length})</button><button data-tlv="events">${tr('All events','Todos los eventos')}</button></div>${linePill}<div class="pill"><button data-tdir="asc" class="${tdir==='asc'?'on':''}">${tr('Oldest first','Más antiguos')}</button><button data-tdir="desc" class="${tdir==='desc'?'on':''}">${tr('Newest first','Más recientes')}</button></div></div>`;
  const cards=sorted.map(st=>{
    const imgHtml=st.image?`<img class="tl-st-img" src="${esc(th(st.image))}" alt="${esc(locTxt(st.title))}" data-lburl="${esc(st.image)}" loading="lazy" decoding="async">`:'';
    const validPpl=(st.people||[]).filter(pid=>N[pid]);
    const pplHtml=validPpl.length?`<div class="tl-st-ppl">${validPpl.map(pid=>ppChip(pid)).join('')}</div>`:'';
    const chObj=st.chapter&&STORY&&STORY.chapters?STORY.chapters.find(c=>c.id===st.chapter):null;
    const chBtn=st.chapter?`<button type="button" class="tl-st-ch" data-stch="${esc(st.chapter)}" title="${chObj?esc(locTxt(chObj.title)):''}">${tr('Read in Family Story','Leer en Historia familiar')} &rarr;</button>`:'';
    const relInfo=tlStoryRel(st,viewer,vAnc,chObj);
    const lineBadge=relInfo&&relInfo.label?`<span class="st-badge" style="margin-bottom:6px;display:inline-block${relInfo.mine?'':';opacity:.78'}">${esc(relInfo.label)}</span>`:'';
    return `<article class="tl-st"><div class="tl-st-yr">${esc(String(st.year))}</div><div class="tl-st-body">${lineBadge}<h3>${esc(locTxt(st.title))}</h3>${imgHtml}<p>${esc(locTxt(st.body))}</p>${pplHtml||chBtn?`<div class="tl-st-foot">${pplHtml}${chBtn}</div>`:''}</div></article>`;
  }).join('');
  $('timeline').innerHTML=seg+`<div class="tl-stories">${cards}</div>`;
  if($('tlscrub'))$('tlscrub').classList.remove('on');
  $('v-timeline').scrollTop=0;
  requestAnimationFrame(()=>$('timeline').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p)));
}
function timeline(){
  const hasSt=Boolean(STORY&&STORY.timeline&&STORY.timeline.length);
  if(hasSt&&tlView==='stories')return renderTimelineStories();
  if($('tlscrub')&&view==='timeline')$('tlscrub').classList.add('on');
  const allEv=[];
  let allowed=null;
  if(tlLine&&N[tlLine]){
    if(tlConfOnly){
      const s=new Set([tlLine]),q=[tlLine];
      for(let h=0;h<q.length;h++)for(const [p,st] of N[q[h]].pa)if(st==='confirmed'&&!s.has(p)){s.add(p);q.push(p)}
      s.delete(tlLine);allowed=s;
    }else{
      const u=anc[tlLine]||(anc[tlLine]=up(tlLine));
      allowed=new Set([...u.keys()].filter(k=>k!==tlLine));
    }
  }
  const meAnc=tmode==='anc'?(anc[me]||(anc[me]=up(me))):null;
  ids.forEach(i=>{const n=N[i];
    if(allowed&&!allowed.has(i))return;
    if(tlConfOnly&&!documented(i))return;
    if(tmode==='anc'&&!meAnc.has(i))return;
    if(n.b)allEv.push([n.b,i,'born',n.bd||n.bt,n.bp,'']);
    if(!n.lv&&n.ev)n.ev.forEach(([y,ft,dt,loc,orig,,,,,meta])=>{if(y&&(ft==='Marriage'||ft==='Migration'||ft==='Arrival'))allEv.push([y,i,(ft==='Migration'||ft==='Arrival')?'migrated':'married',dt||String(y),loc,orig||'',meta||null])});
    if(n.d)allEv.push([n.d,i,'died',n.dd||n.dt,'',''])});
  if(tkind==='arrived')tkind='migrated';
  tlEv=allEv.filter(e=>(tkind==='all'||e[2]===tkind)&&(!tlMaxYr||e[0]<=tlMaxYr));
  tlEv.sort((a,b)=>tdir==='desc'?b[0]-a[0]:a[0]-b[0]);tlLim=tlEv.length<=800?tlEv.length:250;
  const c={};tlEv.forEach(e=>{const k=Math.floor(e[0]/100)*100;c[k]=(c[k]||0)+1});const ks=Object.keys(c).map(Number).sort((a,b)=>tdir==='desc'?b-a:a-b),max=Math.max(1,...Object.values(c));
  const minCent=ks.length?Math.min(...ks):9999;
  const fBtn=(k,l)=>`<button class="act${tkind===k?' on':''}" aria-pressed="${tkind===k}" data-tk="${k}">${l}</button>`;
  const fParts=[];
  if(tlLine&&N[tlLine])fParts.push(tr(`${first(tlLine)}'s line`,`Línea de ${first(tlLine)}`));
  if(tlMaxYr)fParts.push(tr(`Before ${tlMaxYr+1}`,`Antes de ${tlMaxYr+1}`));
  if(tlConfOnly)fParts.push(tr('Verified only','Solo confirmados'));
  const hasTlSt=Boolean(STORY&&STORY.timeline&&STORY.timeline.length);
  $('timeline').innerHTML=`<div class="seg">${hasTlSt?`<div class="pill"><button data-tlv="stories">${tr('Stories','Historias')} (${STORY.timeline.length})</button><button data-tlv="events" class="on">${tr('All events','Todos los eventos')}</button></div>`:''}<div class="pill"><button data-tm="anc" class="${tmode==='anc'?'on':''}">${tr(`${esc(first(me))}'s ancestors`,`Ancestros de ${esc(first(me))}`)}</button><button data-tm="all" class="${tmode==='all'?'on':''}">${tr('Everyone','Todos')}</button></div><div class="pill"><button data-tdir="asc" class="${tdir==='asc'?'on':''}">${tr('Oldest first','Más antiguos')}</button><button data-tdir="desc" class="${tdir==='desc'?'on':''}">${tr('Newest first','Más recientes')}</button></div></div>
  ${fParts.length?`<div class="row" style="justify-content:center;margin:0 0 10px"><button class="act on" id="tl-clr">${esc(fParts.join(' · '))} &times;</button></div>`:''}
  <div class="row" style="justify-content:center;margin:0 0 12px">${fBtn('all',tr('All','Todo'))}${fBtn('born',tr('Births','Nacimientos'))}${fBtn('married',tr('Marriages','Matrimonios'))}${fBtn('migrated',tr('Migrations','Migraciones'))}${fBtn('died',tr('Deaths','Fallecimientos'))}</div>
  <div class="sm mut">${lang==='es'?`${tlEv.length.toLocaleString()} evento${tlEv.length===1?'':'s'} en ${ks.length} siglo${ks.length===1?'':'s'}. Toca una barra o usa la barra lateral para saltar.`:`${tlEv.length.toLocaleString()} event${tlEv.length===1?'':'s'} across ${ks.length} centur${ks.length===1?'y':'ies'}. Tap a bar or drag the side scrubber to jump.`}</div><div class="hist">${ks.map((k,ix)=>`<button data-jump="${k}" aria-label="${k}s: ${c[k]} ${tr('events','eventos')}">${c[k]}<i style="height:${Math.max(3,c[k]/max*80)}px;--d:${Math.min(ix*28,280)}ms"></i>${k}s</button>`).join('')}</div>`+
  (minCent<1550?`<p class="sm mut">${tr('Entries before 1550 are unverified public-tree material.','Los registros anteriores a 1550 provienen de árboles públicos sin verificar.')}</p>`:'')+`<div id="tlrows"></div>`;
  renderTlRows();renderTlScrub();$('v-timeline').scrollTop=0;requestAnimationFrame(()=>$('timeline').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p)))}

/* ---------- places ---------- */
const REG=C.regions||{NorthAmerica:[-130,-60,14,62],SouthAmerica:[-82,-34,-56,14],Europe:[-11,35,35,65],MiddleEast:[26,62,12,42],Africa:[-20,52,-36,36],Asia:[60,148,-10,56],Oceania:[110,180,-48,0],World:[-168,180,-58,84]};
const REG_LBL=Object.assign({NorthAmerica:['North America','Norteamérica'],SouthAmerica:['South America','Sudamérica'],CentralAmerica:['Central America','Centroamérica'],Europe:['Europe','Europa'],MiddleEast:['Middle East','Medio Oriente'],Africa:['Africa','África'],Asia:['Asia','Asia'],Oceania:['Oceania','Oceanía'],World:['World','Mundo']},C.regionLabels||{});
let M={lon:8,lat:47,k:40},onlyId=null,mapReady=false,mapBranch='all',mapMinYr=null,mapMaxYr=null,mapEndpoints=false,curReg='World';
let showArcs=false,showHeat=false,showPhotoPins=true;
let mapCat='';
const evMeta=e=>e&&e[9]&&typeof e[9]==='object'?e[9]:null;
/* categories present in this tree, in a fixed order */
const MAP_CATS=Object.keys(MOVE_CATS).filter(k=>ids.some(i=>(N[i].ev||[]).some(e=>evMeta(e)&&evMeta(e).cat===k)));
/* 'city' is a solid pin; a place known only as a region, or moved by a border, gets a ring */
function pinPrecision(p){
  if(p.places.some(g=>g.prec.has('')))return '';
  return p.places.every(g=>!g.prec.has('region'))?'border_shift':'region';
}
const TL_SPEEDS=[0.5,1,1.5,2];
let tlActive=false,tlPlaying=false,tlTimer=0,tlSaved=null,tlSavedArcs=null,tlSpeed=1;
try{const sp=+localStorage.getItem('ft_tlspeed');if(TL_SPEEDS.includes(sp))tlSpeed=sp}catch{}
const KX=Math.cos(44*Math.PI/180); // one projection for every region

// Data-agnostic US macro-regions so Northeast/Midwest/South/West group cleanly without stealing "United States"
const US_SUB_MAP={
  'new york':'Northeast US','new jersey':'Northeast US','connecticut':'Northeast US','massachusetts':'Northeast US','pennsylvania':'Northeast US','rhode island':'Northeast US','vermont':'Northeast US','new hampshire':'Northeast US','maine':'Northeast US','delaware':'Northeast US','maryland':'Northeast US',
  'illinois':'Midwest US','ohio':'Midwest US','michigan':'Midwest US','indiana':'Midwest US','wisconsin':'Midwest US','minnesota':'Midwest US','iowa':'Midwest US','missouri':'Midwest US','kansas':'Midwest US','nebraska':'Midwest US','north dakota':'Midwest US','south dakota':'Midwest US',
  'texas':'South US','florida':'South US','georgia':'South US','virginia':'South US','north carolina':'South US','south carolina':'South US','tennessee':'South US','kentucky':'South US','alabama':'South US','louisiana':'South US','mississippi':'South US','arkansas':'South US','oklahoma':'South US','west virginia':'South US',
  'california':'West US','washington':'West US','oregon':'West US','colorado':'West US','arizona':'West US','nevada':'West US','utah':'West US','new mexico':'West US','idaho':'West US','montana':'West US','wyoming':'West US','alaska':'West US','hawaii':'West US'
};
const SUB_ES={'Northeast US':'Noreste de EE. UU.','Midwest US':'Medio Oeste de EE. UU.','South US':'Sur de EE. UU.','West US':'Oeste de EE. UU.'};
const _geoInfoCache=new Map();
function _contOfLL(ll){
  if(!ll)return '';
  for(const [rk,[a,b,c,d]] of Object.entries(REG)){
    if(rk==='World')continue;
    if(ll[1]>=a&&ll[1]<=b&&ll[0]>=c&&ll[0]<=d)return rk;
  }
  return ll[1]<-25?(ll[0]<14?'SouthAmerica':'NorthAmerica'):(ll[0]>34&&ll[1]<40?'Europe':'');
}
const REG_SYNONYMS={
  'sicilia':'Sicily','lombardia':'Lombardy','toscana':'Tuscany','piemonte':'Piedmont','sardegna':'Sardinia',
  'bayern':'Bavaria','sachsen':'Saxony','hessen':'Hesse','pfalz':'Palatinate','rheinland':'Rhineland','thuringen':'Thuringia','niedersachsen':'Lower Saxony',
  'bourgogne':'Burgundy','normandie':'Normandy','bretagne':'Brittany','catalunya':'Catalonia','andalucia':'Andalusia'
};
function _normRegion(r){
  if(!r)return '';
  if(r.length>26||/\b(where|which|clans|frontier|near|region|influence|hospital)\b/i.test(r))return '';
  const f=fold(r);
  return REG_SYNONYMS[f]||r;
}
const US_ST_ABBR={al:'Alabama',ak:'Alaska',az:'Arizona',ar:'Arkansas',ca:'California',co:'Colorado',ct:'Connecticut',de:'Delaware',fl:'Florida',ga:'Georgia',hi:'Hawaii',id:'Idaho',il:'Illinois',in:'Indiana',ia:'Iowa',ks:'Kansas',ky:'Kentucky',la:'Louisiana',me:'Maine',md:'Maryland',ma:'Massachusetts',mi:'Michigan',mn:'Minnesota',ms:'Mississippi',mo:'Missouri',mt:'Montana',ne:'Nebraska',nv:'Nevada',nh:'New Hampshire',nj:'New Jersey',nm:'New Mexico',ny:'New York',nc:'North Carolina',nd:'North Dakota',oh:'Ohio',ok:'Oklahoma',or:'Oregon',pa:'Pennsylvania',ri:'Rhode Island',sc:'South Carolina',sd:'South Dakota',tn:'Tennessee',tx:'Texas',ut:'Utah',vt:'Vermont',va:'Virginia',wa:'Washington',wv:'West Virginia',wi:'Wisconsin',wy:'Wyoming',dc:'District of Columbia'};
function _placeGeoInfo(name,raw,ll){
  const ck=name+'|'+(raw||'');
  let hit=_geoInfoCache.get(ck);
  if(hit)return hit;
  let co=countryOfPlace(raw||name);
  const parts=String(raw||'').split(',').map(s=>s.trim()).filter(Boolean);
  const lastPart=parts.length?parts[parts.length-1]:'';
  const lastF=fold(lastPart);
  if(co==='unk'&&lastF&&(US_ST_ABBR[lastF]||US_SUB_MAP[lastF]))co='us';
  const coMeta=co&&co!=='unk'&&COUNTRIES[co]?COUNTRIES[co]:null;
  const fallbackCo=!coMeta&&parts.length===1&&name.length>=3&&name.length<=24&&!/\b(near|area|region|frontier|where)\b/i.test(name)?name:'';
  const countryEn=coMeta?coMeta[1]:fallbackCo;
  const nf=fold(name);
  let kind='city',region='';
  if(countryEn&&(nf===fold(countryEn)||(coMeta&&nf===fold(coMeta[2]))||nf==='usa'||nf==='u.s.'||nf==='uk')){
    kind='country';
  }else{
    // For US places, scan right-to-left for an actual state name/abbreviation so county names never override states
    if(co==='us'){
      for(let i=parts.length-1;i>=0;i--){
        const pf=fold(parts[i]);
        if(US_SUB_MAP[pf]){region=parts[i];break}
        if(US_ST_ABBR[pf]){region=US_ST_ABBR[pf];break}
      }
      if(!region&&/\b(brooklyn|queens|manhattan|bronx|staten island|long island|new york|richmond hill|jamaica hospital)\b/.test(fold(raw||name)))region='New York';
      if(region&&fold(region)===nf)kind='region';
    }else if(parts.length>=3){
      const cand=_normRegion(parts[parts.length-2]);
      region=cand;
      if(fold(cand)===nf||fold(parts[parts.length-2])===nf)kind='region';
    }else if(parts.length===2){
      const p0=_normRegion(parts[0]),p1=parts[1];
      if(countryEn&&(fold(p1)===fold(countryEn)||fold(p1)==='usa'||fold(p1)==='u.s.')){
        if(BROAD_PL.has(parts[0])||BROAD_PL.has(p0)){region=p0;kind='region'}
        else region=p0;
      }else{
        region=_normRegion(p1);
      }
    }else if(BROAD_PL.has(name)){
      region=_normRegion(name);kind='region';
    }
  }
  const sub=co==='us'&&region?(US_SUB_MAP[fold(region)]||''):'';
  const cont=_contOfLL(ll);
  hit={co,country:countryEn,region,sub,cont,kind};
  _geoInfoCache.set(ck,hit);
  return hit;
}
function _locGeoName(name){
  if(lang!=='es')return name;
  if(SUB_ES[name])return SUB_ES[name];
  for(const c of Object.values(COUNTRIES))if(c[1]===name)return c[2];
  if(REG_LBL[name])return REG_LBL[name][1];
  return name;
}
function _contLabel(rk){
  const l=REG_LBL[rk];
  return l?tr(l[0],l[1]):String(rk||'').replace(/([a-z])([A-Z])/g,'$1 $2');
}
const _DIR_LBL={
  N:['Northern','Norte de'],S:['Southern','Sur de'],E:['Eastern','Este de'],W:['Western','Oeste de'],C:['Central','Centro de']
};
function _dirGeoName(dir,name){
  const loc=_locGeoName(name);
  const d=_DIR_LBL[dir]||_DIR_LBL.C;
  return lang==='es'?`${d[1]} ${loc}`:`${d[0]} ${loc}`;
}
function _topBy(places,keyFn){
  const m=new Map();
  let total=0;
  for(const g of places){
    const k=keyFn(g);if(!k)continue;
    const w=Math.max(1,g.people?g.people.size:(g.ids?g.ids.length:1));
    m.set(k,(m.get(k)||0)+w);total+=w;
  }
  return {list:[...m.entries()].sort((a,b)=>b[1]-a[1]),total};
}
const _and=()=>tr(' & ',' y ');
function _multiCountryTitle(p,conts){
  const {list,total}=_topBy(p.places,g=>g.geo.country);
  if(list.length===1)return _locGeoName(list[0][0]);
  // If one country accounts for >=92% of the cluster (e.g. border towns tucked in) and isn't a separate country pin, name it by that country
  if(list.length>=2&&total>0&&list[0][1]/total>=0.92){
    const dom=list[0][0];
    const hasSolo=pins.some(q=>q!==p&&q.places.every(x=>x.geo.country===dom));
    if(!hasSolo)return _locGeoName(dom);
  }
  if(list.length===2){
    const c0=list[0][0],c1=list[1][0];
    const dup=pins.some(q=>q!==p&&q.places.some(x=>x.geo.country===c0||x.geo.country===c1));
    if(!dup)return `${_locGeoName(c0)}${_and()}${_locGeoName(c1)}`;
  }
  if(conts.size===1){
    const ct=[...conts][0];
    const sibCont=pins.some(q=>q!==p&&q.places.some(x=>x.geo.cont===ct));
    if(!sibCont)return _contLabel(ct);
    const box=REG[ct];
    if(box){
      const midLon=(box[0]+box[1])/2,midLat=(box[2]+box[3])/2;
      const dLat=p.lat-midLat,dLon=p.lon-midLon;
      const dir=Math.abs(dLat)<3.5&&Math.abs(dLon)<3.5?'C':(Math.abs(dLat)>Math.abs(dLon)*0.7?(dLat>0?'N':'S'):(dLon>0?'E':'W'));
      return _dirGeoName(dir,_contLabel(ct));
    }
  }
  if(list.length>=2)return `${_locGeoName(list[0][0])}, ${_locGeoName(list[1][0])} & ${tr('more','más')}`;
  return _locGeoName(p.name);
}
function clusterTitle(p){
  if(!p||!p.places||!p.places.length)return '';
  if(p.places.length===1){
    const g=p.places[0],gi=g.geo;
    if(gi.kind==='country'&&gi.country){
      const hasSib=pins.some(q=>q!==p&&q.places.some(x=>x.geo.country===gi.country));
      if(hasSib)return `${_locGeoName(gi.country)} (${tr('other','otros')})`;
      return _locGeoName(gi.country);
    }
    if(gi.kind==='region'&&gi.region){
      const hasSib=pins.some(q=>q!==p&&q.places.some(x=>x.geo.region===gi.region&&x.geo.country===gi.country));
      if(hasSib)return `${_locGeoName(gi.region)} (${tr('other','otros')})`;
    }
    return _locGeoName(g.name);
  }
  const geos=p.places.map(g=>g.geo);
  const regs=new Set(geos.map(x=>x.region).filter(Boolean));
  const subs=new Set(geos.map(x=>x.sub).filter(Boolean));
  const ctrs=new Set(geos.map(x=>x.country).filter(Boolean));
  const conts=new Set(geos.map(x=>x.cont).filter(Boolean));
  if(regs.size===1&&geos.every(x=>x.region)){
    const rName=[...regs][0],cName=geos[0].country;
    const sibReg=pins.some(q=>q!==p&&q.places.some(x=>x.geo.region===rName&&x.geo.country===cName));
    if(!sibReg)return _locGeoName(rName);
    const cities=p.places.filter(g=>g.geo.kind==='city').map(g=>_locGeoName(g.name));
    if(cities.length===1)return `${cities[0]}${_and()}${_locGeoName(rName)}`;
    if(cities.length===2)return `${cities[0]}${_and()}${cities[1]}`;
  }
  if(ctrs.size===1){
    const cName=[...ctrs][0];
    const sibSolo=pins.filter(q=>q!==p&&q.places.some(x=>x.geo.country===cName));
    if(!sibSolo.length)return _locGeoName(cName);
    // If this cluster holds >=90% of all visible people in cName and no other pin is exclusively cName, use cName directly
    const otherCtrPeople=sibSolo.reduce((s,q)=>s+q.places.reduce((ps,g)=>ps+(g.geo.country===cName?(g.people?g.people.size:1):0),0),0);
    const hasExclusiveSib=sibSolo.some(q=>q.places.every(x=>x.geo.country===cName));
    if(!hasExclusiveSib&&p.people.size/(p.people.size+otherCtrPeople)>=0.9)return _locGeoName(cName);
    // Dominant US macro-region (e.g. Northeast US even if 1-2 Virginia/MD border pins overlap)
    const subTop=_topBy(p.places,g=>g.geo.sub);
    if(subTop.list.length&&(subTop.list.length===1||subTop.list[0][1]/Math.max(1,subTop.total)>=0.9)){
      const sName=subTop.list[0][0];
      const sibSub=pins.some(q=>q!==p&&q.places.some(x=>x.geo.sub===sName));
      if(!sibSub)return _locGeoName(sName);
    }
    const cities=p.places.filter(g=>g.geo.kind==='city').map(g=>_locGeoName(g.name));
    if(cities.length===1&&geos.some(x=>x.kind==='country'))return `${cities[0]}${_and()}${_locGeoName(cName)}`;
    const regTop=_topBy(p.places,g=>g.geo.region).list.map(x=>x[0]);
    if(regTop.length===2)return `${_locGeoName(regTop[0])}${_and()}${_locGeoName(regTop[1])}`;
    if(regTop.length>=3){
      // Directional country label (e.g. Southern Italy, Central Germany) when distinct among country siblings
      const sibPts=sibSolo.filter(q=>q.places.every(x=>x.geo.country===cName));
      const allPts=[p,...sibPts];
      const avgLat=allPts.reduce((s,q)=>s+q.lat,0)/allPts.length;
      const avgLon=allPts.reduce((s,q)=>s+q.lon,0)/allPts.length;
      const dirOf=q=>{
        const dLa=q.lat-avgLat,dLo=q.lon-avgLon;
        if(Math.abs(dLa)<0.9&&Math.abs(dLo)<1.2)return 'C';
        return Math.abs(dLa)>=Math.abs(dLo)*0.7?(dLa>0?'N':'S'):(dLo>0?'E':'W');
      };
      const myDir=dirOf(p);
      if(!sibPts.some(q=>q.places.length>1&&dirOf(q)===myDir))return _dirGeoName(myDir,cName);
      return `${_locGeoName(regTop[0])}${_and()}${_locGeoName(regTop[1])}`;
    }
    if(cities.length===2)return `${cities[0]}${_and()}${cities[1]}`;
    return `${_locGeoName(p.places[0].name)} (${tr('area','zona')})`;
  }
  if(ctrs.size>1)return _multiCountryTitle(p,conts);
  if(conts.size===1)return _contLabel([...conts][0]);
  return _locGeoName(p.name);
}
function clusterFlag(p){
  if(!p||!p.places||!p.places.length)return '';
  const cos=new Set(p.places.map(g=>g.geo.co).filter(c=>c&&c!=='unk'));
  if(cos.size===1){const co=[...cos][0];return (COUNTRIES[co]&&COUNTRIES[co][0])||''}
  return '';
}

function mapVisibleW(){
  const m=$('map-cv')||$('map'),W=m.clientWidth||innerWidth;
  if(innerWidth>860&&document.body.classList.contains('place-open')){
    const pw=$('panel')?$('panel').getBoundingClientRect().width:0;
    return Math.max(300,W-(pw||460)-22);
  }
  return W;
}
function mapCenterX(){return (($('map-cv')||$('map')).clientWidth||innerWidth)/2}
function mapMinK(){
  const m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  return Math.max(0.85,Math.min((W-36)/(360*KX),(H-130)/148));
}
function clampMap(t){
  const m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  const k=Math.max(mapMinK(),Math.min(120000,t.k));
  const halfLon=(W/2)/(KX*k),halfLat=(H/2)/k;
  const limLon=Math.max(0,180-halfLon*0.92);
  const lon=Math.max(-limLon,Math.min(limLon,t.lon));
  const maxLat=Math.max(11.5,85-halfLat*0.92),minLat=Math.min(11.5,-62+halfLat*0.92);
  const lat=Math.max(minLat,Math.min(maxLat,t.lat));
  return {lon,lat,k};
}
function renderRegions(){
  const avail=Object.keys(REG).filter(r=>{if(r==='World')return true;const [a,b,c,d]=REG[r];return ids.some(i=>{const l=N[i].ll;return l&&l[1]>a&&l[1]<b&&l[0]>c&&l[0]<d})});
  if(avail.length&&!avail.includes(curReg))curReg=avail.includes('World')?'World':avail[0];
  if($('regions')){$('regions').innerHTML=avail.map(r=>`<button data-reg="${r}" class="${curReg===r?'on':''}">${esc(tr(...(REG_LBL[r]||[r,r])))}</button>`).join('');requestAnimationFrame(()=>syncSlider($('regions'),true))}
  if($('reg-dd-lbl'))$('reg-dd-lbl').textContent=tr(...(REG_LBL[curReg]||[curReg,curReg]));
  if($('reg-pop'))$('reg-pop').innerHTML=avail.map(r=>`<button type="button" role="menuitem" data-reg="${r}" class="${curReg===r?'on':''}"><span>${esc(tr(...(REG_LBL[r]||[r,r])))}</span>${curReg===r?'<span>&#10003;</span>':''}</button>`).join('');
}
function toggleMapOpts(on){
  const el=$('mapopts'),btn=$('moptbtn');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  el.classList.toggle('on',next);
  btn.setAttribute('aria-expanded',String(next));
  btn.classList.toggle('on',next);
  if($('map-scrim'))$('map-scrim').classList.toggle('on',next&&innerWidth<=860);
  if(next){
    requestAnimationFrame(()=>{syncSlider($('m-branch'),true);syncSlider($('m-front'),true)});
  }
}
function mapBranches(){
  const bs=[['all',tr('Everyone','Todos')]];
  if(N[me])bs.push([me,`${tr('Mine','Mía')} (${first(me)})`]);
  if(N[me]&&N[me].pa)N[me].pa.forEach(([p])=>{if(N[p]&&!bs.some(([k])=>k===p))bs.push([p,first(p)])});
  if(mapBranch==='one'&&onlyId&&N[onlyId]&&!bs.some(([k])=>k===onlyId))bs.push(['one',first(onlyId)+' '+last(onlyId)]);
  return bs;
}
function mapSet(){
  if(mapBranch==='all')return null;
  const id=mapBranch==='one'?onlyId:mapBranch;
  if(!id||!N[id])return null;
  if(!anc[id])anc[id]=up(id);
  return anc[id];
}
const MAP_TODAY_YR=new Date().getFullYear();
function mapYearBounds(){
  const set=mapSet();
  let minB=Infinity;
  ids.forEach(i=>{
    const n=N[i];
    if(!n||n.u13||!n.ll||!n.b)return;
    if(set&&!set.has(i))return;
    if(n.b<minB)minB=n.b;
  });
  if(!isFinite(minB))return {lo:1500,hi:MAP_TODAY_YR,start:1550,step:10};
  const hi=MAP_TODAY_YR;
  const spanRaw=Math.max(1,hi-minB);
  const step=spanRaw<=25?1:spanRaw<=80?5:10;
  const lo=Math.floor(minB/step)*step;
  const start=Math.min(hi,Math.ceil(minB/step)*step);
  return {lo,hi,start,step};
}
function clampMapYears(){
  const {lo,hi,start}=mapYearBounds();
  if(tlActive){
    stopTimeLapse(false);
    mapMinYr=null;
    mapMaxYr=mapMaxYr===null?start:Math.max(start,Math.min(hi,mapMaxYr));
    return;
  }
  if(mapMinYr!==null&&(mapMinYr<=lo||mapMinYr>hi))mapMinYr=null;
  if(mapMaxYr!==null&&(mapMaxYr>=hi||mapMaxYr<lo))mapMaxYr=null;
  if(mapMinYr!==null&&mapMaxYr!==null&&mapMinYr>mapMaxYr){mapMinYr=null;mapMaxYr=null}
}
function syncMapDock(){
  if($('mjourbtn')){$('mjourbtn').classList.toggle('on',showArcs);$('mjourbtn').setAttribute('aria-pressed',String(showArcs))}
  if($('mplaybtn')){$('mplaybtn').classList.toggle('on',tlActive);$('mplaybtn').setAttribute('aria-pressed',String(tlActive))}
}
function renderMapOpts(shownCount){
  const bs=mapBranches(),{lo,hi,step}=mapYearBounds();
  const effMin=mapMinYr===null?lo:Math.max(lo,Math.min(hi,mapMinYr));
  const effMax=mapMaxYr===null?hi:Math.max(lo,Math.min(hi,mapMaxYr));
  const brEl=$('m-branch');
  const brKey=bs.slice(0,5).map(([k,l])=>k+':'+l).join('|')+'|'+mapBranch;
  if(brEl&&brEl._k!==brKey){
    brEl._k=brKey;
    brEl.innerHTML=bs.slice(0,5).map(([k,l])=>`<button type="button" data-mb="${esc(k)}" class="${mapBranch===k?'on':''}">${esc(l)}</button>`).join('');
    requestAnimationFrame(()=>syncSlider(brEl));
  }
  $('yrmin').min=lo;$('yrmin').max=hi;$('yrmin').step=1;$('yrmin').value=effMin;
  $('yrmin').style.zIndex=effMin>(lo+hi)/2?'3':'1';
  $('yrmax').min=lo;$('yrmax').max=hi;$('yrmax').step=1;$('yrmax').value=effMax;
  const span=Math.max(1,hi-lo);
  const p0=(effMin-lo)/span*100,p1=(effMax-lo)/span*100;
  $('dr-fill').style.left=p0+'%';$('dr-fill').style.width=Math.max(0,p1-p0)+'%';
  if($('m-yrscale'))$('m-yrscale').innerHTML=`<span>${lo}</span><span>${Math.round((lo+hi)/2)}</span><span>${hi}</span>`;
  const set=mapSet(),nb=12,bSpan=Math.max(1,Math.ceil((hi-lo)/nb));
  const buckets=[];for(let k=0;k<nb;k++){const y0=lo+k*bSpan,y1=Math.min(hi,y0+bSpan-1);if(y0<=hi)buckets.push([y0,y1,0])}
  ids.forEach(i=>{const n=N[i];if(!n||n.u13||!n.ll||(set&&!set.has(i)))return;const y=n.b;if(!y)return;const idx=Math.max(0,Math.min(buckets.length-1,Math.floor((y-lo)/bSpan)));buckets[idx][2]++});
  const peak=Math.max(1,...buckets.map(b=>b[2]));
  const yrFiltered=!tlActive&&(mapMinYr!==null||mapMaxYr!==null);
  $('m-spark').innerHTML=buckets.map(([y0,y1,c])=>`<i class="${!yrFiltered||(y1>=effMin&&y0<=effMax)?'on':''}" style="height:${c?Math.max(14,Math.round(Math.sqrt(c/peak)*100)):6}%" title="${y0}–${y1}: ${c} ${tr('births','nacimientos')}"></i>`).join('');
  const yrTxt=!yrFiltered?tr('All years','Todos los años'):effMin===effMax?String(effMin):`${effMin} – ${effMax}`;
  $('m-yrval').textContent=yrTxt+(shownCount!==undefined?` · ${shownCount} ${tr('people','personas')}`:'');
  const active=mapBranch!=='all'||yrFiltered||mapEndpoints||Boolean(mapCat);
  const frEl=$('m-front');
  const frKey=`${mapEndpoints?1:0}|${lang}`;
  if(frEl&&frEl._k!==frKey){
    frEl._k=frKey;
    frEl.innerHTML=`<button type="button" data-mf="0" class="${!mapEndpoints?'on':''}">${tr('All moves','Todos los viajes')}</button><button type="button" data-mf="1" class="${mapEndpoints?'on':''}">${tr('Birth & final place','Origen y destino')}</button>`;
    requestAnimationFrame(()=>syncSlider(frEl));
  }
  if($('og-mcat')){
    $('og-mcat').hidden=!MAP_CATS.length;
    $('l-mcat').textContent=tr('Move type','Tipo de traslado');
    $('m-cat').innerHTML=['',...MAP_CATS].map(k=>`<button type="button" class="chip${mapCat===k?' on':''}" data-mcat2="${k}" aria-pressed="${mapCat===k}">${esc(k?catLbl(k):tr('All','Todos'))}</button>`).join('');
  }
  if($('og-mprec')){
    const has=new Set(getMapGroups(true).rawGroups.flatMap(g=>[...g.prec]));
    const key=(cls,lbl)=>`<span><i class="pin-key ${cls}"></i>${esc(lbl)}</span>`;
    $('og-mprec').hidden=!has.has('region')&&!has.has('border_shift');
    $('og-mprec').innerHTML=key('',tr('Town','Pueblo'))+(has.has('region')?key('region',tr('Region only','Solo la región')):'')+(has.has('border_shift')?key('border_shift',tr('Borders moved; family stayed','Cambiaron las fronteras; la familia no se movió')):'');
  }
  if($('m-layers')){
    $('m-layers').innerHTML=`<button type="button" role="switch" class="sw-row" data-ml="heat" aria-checked="${showHeat}"><span class="sw-copy"><b>${tr('Heatmap','Mapa de calor')}</b><small>${tr('Soft glow where more relatives lived','Halo donde vivieron más familiares')}</small></span><span class="sw-tog" aria-hidden="true"></span></button>`;
  }
  if($('og-mov')){
    $('og-mov').hidden=!OVS.length;
    if($('l-mov'))$('l-mov').textContent=tr('Historical maps','Mapas históricos');
    if($('m-overlays')&&OVS.length){
      $('m-overlays').innerHTML=OVS.map(ov=>{
        const on=activeMapOvId===ov.id;
        const lbl=_fmtOvTitle(ov);
        return `<button type="button" class="chip${on?' on':''}" data-mov="${esc(ov.id)}" aria-pressed="${on}">${esc(lbl)}</button>`;
      }).join('');
    }
  }
  if($('m-rst'))$('m-rst').disabled=!active;
  $('moptbtn').classList.toggle('active',active||Boolean(activeMapOvId));
  syncMapDock();
  $('moptlbl').textContent=tr('Filters','Filtros');
  const chips=[];
  if(mapBranch!=='all'){const nm=bs.find(([k])=>k===mapBranch)?.[1];if(nm)chips.push(`<button type="button" class="fchip" data-mclr="branch">${esc(nm)} <span class="fx" aria-hidden="true">&times;</span></button>`)}
  if(yrFiltered)chips.push(`<button type="button" class="fchip" data-mclr="yr">${effMin}&ndash;${effMax} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if(mapEndpoints)chips.push(`<button type="button" class="fchip" data-mclr="ep">${tr('Birth & final','Origen y destino')} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if(mapCat)chips.push(`<button type="button" class="fchip" data-mclr="cat">${esc(catLbl(mapCat))} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if(showHeat)chips.push(`<button type="button" class="fchip" data-mclr="heat">${tr('Heatmap','Calor')} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if(activeMapOvId){
    const curOv=OVS.find(o=>o.id===activeMapOvId);
    if(curOv)chips.push(`<button type="button" class="fchip" data-mclr="ov" title="${esc(_fmtOvTitle(curOv))}"><span class="fchip-lbl">${esc(locTxt(curOv.title))}</span> <span class="fx" aria-hidden="true">&times;</span></button>`);
  }else if(OVS.length){
    chips.push(`<button type="button" class="fchip mov-launch" data-mov="${esc(OVS[0].id)}">${tr('Historical map','Mapa histórico')}</button>`);
  }
  if($('map-chips'))$('map-chips').innerHTML=chips.join('');
  $('moptbtn').setAttribute('aria-label',tr('Filters','Filtros'));
}

let activeMapOvId=null,mapOvMode='blend',mapOvOpacity=78,mapOvWipe=50;
const _ovImgs=new Map(),_tileCache=new Map();
let _tileRedrawRaf=0;
function _schedTileRedraw(){
  if(_tileRedrawRaf)return;
  _tileRedrawRaf=requestAnimationFrame(()=>{_tileRedrawRaf=0;renderMapCanvas()});
}
function _drawStreetTiles(ctx,W,H,thm,w2s,layerAlpha,nowMs){
  // Load crisp Esri World Gray Canvas street/water tiles (no API key, CORS *) with parent/child fallback and smooth fade-in
  const pxPerDeg=M.k*KX;
  const z=Math.max(6,Math.min(16,Math.round(Math.log2((pxPerDeg*360)/256))));
  const n=Math.pow(2,z);
  const lonL=Math.max(-180,M.lon-(mapCenterX())/(KX*M.k));
  const lonR=Math.min(180,M.lon+(W-mapCenterX())/(KX*M.k));
  const latT=Math.min(85,M.lat+(H/2)/M.k);
  const latB=Math.max(-85,M.lat-(H/2)/M.k);
  const lon2x=lo=>Math.floor(((lo+180)/360)*n);
  const lat2y=la=>{const r=la*Math.PI/180;return Math.floor((1-Math.log(Math.tan(r)+1/Math.cos(r))/Math.PI)/2*n)};
  const x2lon=tx=>(tx/n)*360-180;
  const y2lat=ty=>Math.atan(Math.sinh(Math.PI*(1-2*ty/n)))*180/Math.PI;
  const x0=Math.max(0,lon2x(lonL)),x1=Math.min(n-1,lon2x(lonR));
  const y0=Math.max(0,lat2y(latT)),y1=Math.min(n-1,lat2y(latB));
  if((x1-x0+1)*(y1-y0+1)>64)return {drewAny:false,allReady:false,fading:false};
  const baseSvc=thm.dark?'World_Dark_Gray_Base':'World_Light_Gray_Base';
  const refSvc=thm.dark?'World_Dark_Gray_Reference':'World_Light_Gray_Reference';
  const maxCache=innerWidth<=860?160:300;
  const isReady=im=>Boolean(im&&im.complete&&im.naturalWidth>0&&!im._err);
  const touch=(key,im)=>{_tileCache.delete(key);_tileCache.set(key,im)};
  const getTile=(svc,tz,tx,ty)=>{
    const key=`${svc}/${tz}/${ty}/${tx}`;
    let im=_tileCache.get(key);
    if(im){touch(key,im);return im}
    im=new Image();
    im.crossOrigin='anonymous';
    im.decoding='async';
    im.onload=()=>{im._loadedAt=performance.now();_schedTileRedraw()};
    im.onerror=()=>{im._err=true};
    im.src=`https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/${svc}/MapServer/tile/${tz}/${ty}/${tx}`;
    _tileCache.set(key,im);
    while(_tileCache.size>maxCache)_tileCache.delete(_tileCache.keys().next().value);
    return im;
  };
  const drawFallback=(tx,ty,px0,py0,pw,ph)=>{
    // 1. Walk up cached parent zoom levels (eliminates flash when zooming IN)
    for(let dz=1;dz<=4&&z-dz>=6;dz++){
      const pz=z-dz,ptx=tx>>dz,pty=ty>>dz;
      const pKey=`${baseSvc}/${pz}/${pty}/${ptx}`;
      const pim=_tileCache.get(pKey);
      if(isReady(pim)){
        touch(pKey,pim);
        const span=1<<dz;
        const sw=pim.naturalWidth/span,sh=pim.naturalHeight/span;
        const sx=(tx&(span-1))*sw,sy=(ty&(span-1))*sh;
        ctx.drawImage(pim,sx,sy,sw,sh,px0,py0,pw,ph);
        const prKey=`${refSvc}/${pz}/${pty}/${ptx}`;
        const pref=_tileCache.get(prKey);
        if(isReady(pref)){
          touch(prKey,pref);
          ctx.drawImage(pref,sx,sy,sw,sh,px0,py0,pw,ph);
        }
        return true;
      }
    }
    // 2. Check cached child zoom level (eliminates flash when zooming OUT)
    if(z<16){
      const cz=z+1,hw=pw/2,hh=ph/2;
      let drewChild=false;
      for(let dx=0;dx<2;dx++){
        for(let dy=0;dy<2;dy++){
          const cx=tx*2+dx,cy=ty*2+dy;
          const cKey=`${baseSvc}/${cz}/${cy}/${cx}`;
          const cim=_tileCache.get(cKey);
          if(isReady(cim)){
            touch(cKey,cim);
            ctx.drawImage(cim,px0+dx*hw,py0+dy*hh,hw+0.5,hh+0.5);
            const crKey=`${refSvc}/${cz}/${cy}/${cx}`;
            const cref=_tileCache.get(crKey);
            if(isReady(cref)){
              touch(crKey,cref);
              ctx.drawImage(cref,px0+dx*hw,py0+dy*hh,hw+0.5,hh+0.5);
            }
            drewChild=true;
          }
        }
      }
      if(drewChild)return true;
    }
    return false;
  };
  const fadeDur=REDUCED()?0:180;
  let drewAny=false,allReady=true,fading=false;
  ctx.save();
  for(let tx=x0;tx<=x1;tx++){
    const loW=x2lon(tx),loE=x2lon(tx+1);
    for(let ty=y0;ty<=y1;ty++){
      const laN=y2lat(ty),laS=y2lat(ty+1);
      const [px0,py0]=w2s(laN,loW),[px1,py1]=w2s(laS,loE);
      const pw=px1-px0+0.6,ph=py1-py0+0.6;
      const im=getTile(baseSvc,z,tx,ty);
      const ready=isReady(im);
      let fade=1;
      if(ready&&fadeDur>0&&im._loadedAt){
        fade=Math.min(1,(nowMs-im._loadedAt)/fadeDur);
        if(fade<1)fading=true;
      }
      if(!ready||fade<1){
        ctx.globalAlpha=layerAlpha;
        if(drawFallback(tx,ty,px0,py0,pw,ph))drewAny=true;
      }
      if(ready){
        ctx.globalAlpha=layerAlpha*fade;
        ctx.drawImage(im,px0,py0,pw,ph);
        const ref=getTile(refSvc,z,tx,ty);
        if(isReady(ref)){
          let rFade=1;
          if(fadeDur>0&&ref._loadedAt){
            rFade=Math.min(1,(nowMs-ref._loadedAt)/fadeDur);
            if(rFade<1)fading=true;
          }
          ctx.globalAlpha=layerAlpha*Math.min(fade,rFade);
          ctx.drawImage(ref,px0,py0,pw,ph);
        }
        drewAny=true;
        if(fade<1)allReady=false;
      }else{
        allReady=false;
      }
    }
  }
  ctx.restore();
  return {drewAny,allReady,fading};
}
function _tilesReadyForView(W,H,thm,nowMs){
  const pxPerDeg=M.k*KX;
  const z=Math.max(6,Math.min(16,Math.round(Math.log2((pxPerDeg*360)/256))));
  const n=Math.pow(2,z);
  const lonL=Math.max(-180,M.lon-(mapCenterX())/(KX*M.k));
  const lonR=Math.min(180,M.lon+(W-mapCenterX())/(KX*M.k));
  const latT=Math.min(85,M.lat+(H/2)/M.k);
  const latB=Math.max(-85,M.lat-(H/2)/M.k);
  const lon2x=lo=>Math.floor(((lo+180)/360)*n);
  const lat2y=la=>{const r=la*Math.PI/180;return Math.floor((1-Math.log(Math.tan(r)+1/Math.cos(r))/Math.PI)/2*n)};
  const x0=Math.max(0,lon2x(lonL)),x1=Math.min(n-1,lon2x(lonR));
  const y0=Math.max(0,lat2y(latT)),y1=Math.min(n-1,lat2y(latB));
  if((x1-x0+1)*(y1-y0+1)>64)return false;
  const baseSvc=thm.dark?'World_Dark_Gray_Base':'World_Light_Gray_Base';
  const fadeDur=REDUCED()?0:180;
  for(let tx=x0;tx<=x1;tx++){
    for(let ty=y0;ty<=y1;ty++){
      const im=_tileCache.get(`${baseSvc}/${z}/${ty}/${tx}`);
      if(!im||!im.complete||im.naturalWidth<=0||im._err)return false;
      if(fadeDur>0&&im._loadedAt&&(nowMs-im._loadedAt)<fadeDur)return false;
    }
  }
  return true;
}
function _fmtOvTitle(ov){
  const t=locTxt(ov.title);
  if(ov.year&&!t.includes(String(ov.year)))return `${t} (${ov.year})`;
  return t;
}
function getActiveMapOv(){return activeMapOvId?OVS.find(o=>o.id===activeMapOvId)||null:null}
function _fmtOvErr(m){
  if(typeof m!=='number'||!isFinite(m)||m<=0)return '';
  const val=m>=1000?`${(m/1000).toFixed(1)} km`:`${Math.round(m)} m`;
  return tr(`±${val} typical error`,`±${val} error típico`);
}
function zoomToOverlay(ov){
  if(!ov||!ov.bounds||ov.bounds.length!==4)return;
  const [w,s,e,n]=ov.bounds;
  const W=($('map-cv')||$('map')).clientWidth||innerWidth,H=($('map-cv')||$('map')).clientHeight||innerHeight;
  const kLon=(W*0.72)/Math.max(0.002,(e-w)*KX);
  const kLat=(H*0.66)/Math.max(0.002,(n-s));
  animateMapTo({lon:(w+e)/2,lat:(s+n)/2,k:Math.min(kLon,kLat)},420);
}
function syncMapOvBar(){
  const ov=getActiveMapOv(),bar=$('mapov-bar'),wline=$('map-wipe-line');
  if(!bar)return;
  if(!ov){
    bar.hidden=true;
    if(wline)wline.hidden=true;
    return;
  }
  bar.hidden=false;
  const tEl=$('mapov-title'),eEl=$('mapov-err'),rng=$('mapov-range'),pct=$('mapov-pct'),zBtn=$('mapov-zoom'),pill=$('mapov-pill');
  if(tEl)tEl.textContent=_fmtOvTitle(ov);
  const errTxt=_fmtOvErr(ov.error_m);
  if(eEl){eEl.textContent=errTxt;eEl.hidden=!errTxt}
  if(zBtn)zBtn.textContent=tr('Zoom','Acercar');
  if(pill){
    pill.querySelectorAll('button').forEach(b=>{
      b.classList.toggle('on',b.dataset.movmode===mapOvMode);
      b.textContent=b.dataset.movmode==='wipe'?tr('Wipe','Dividir'):tr('Blend','Fundir');
    });
    requestAnimationFrame(()=>syncSlider(pill));
  }
  const curVal=mapOvMode==='wipe'?mapOvWipe:mapOvOpacity;
  if(rng){rng.value=String(Math.round(curVal))}
  if(pct){pct.textContent=`${Math.round(curVal)}%`}
  if(wline){
    wline.hidden=mapOvMode!=='wipe';
    const stage=$('v-places');
    if(stage&&mapOvMode==='wipe'){
      initWipeSlider(stage,wline,{start:mapOvWipe,label:true,onChange:v=>{mapOvWipe=v;if(rng)rng.value=String(Math.round(v));if(pct)pct.textContent=`${Math.round(v)}%`;renderMapCanvas()}});
      if(wline._setWipe)wline._setWipe(mapOvWipe);
    }
  }
}
function setMapOverlay(id,doZoom=true){
  if(!id||activeMapOvId===id){
    activeMapOvId=null;
    syncMapOvBar();
    renderMapOpts();
    renderMapCanvas();
    return;
  }
  const ov=OVS.find(o=>o.id===id);
  if(!ov)return;
  activeMapOvId=ov.id;
  if(!_ovImgs.has(ov.url)){
    const im=new Image();
    im.decoding='async';
    im.onload=()=>renderMapCanvas();
    im.src=ov.url;
    _ovImgs.set(ov.url,im);
  }
  syncMapOvBar();
  renderMapOpts();
  if(doZoom)zoomToOverlay(ov);
  renderMapCanvas();
}
if($('mapov-range')){
  $('mapov-range').addEventListener('input',e=>{
    const v=Number(e.target.value||0);
    if(mapOvMode==='wipe'){
      mapOvWipe=v;
      const wl=$('map-wipe-line');
      if(wl&&wl._setWipe)wl._setWipe(v);
    }else{
      mapOvOpacity=v;
    }
    if($('mapov-pct'))$('mapov-pct').textContent=`${Math.round(v)}%`;
    renderMapCanvas();
  });
}

let mapAnimRaf=0,clusterAnimRaf=0,arcFlowRaf=0,animTargetK=null;
let prevClusterSig='',prevPlaceGeo=new Map(),prevPinsSnap=[];
const glideMap=new Map(),arcAnimMap=new Map();
let mergeGhosts=[],popRipples=[],prevArcKeys=new Set();

function stopMapAnim(){if(mapAnimRaf){cancelAnimationFrame(mapAnimRaf);mapAnimRaf=0}animTargetK=null}
function animateMapTo(target,dur=420,onDone){
  stopMapAnim();
  const dst=clampMap(target);
  if(REDUCED()||dur<=0){M=dst;drawMap(false,false);schedUrlSync();if(onDone)onDone();return}
  animTargetK=dst.k;
  const lon0=M.lon,lat0=M.lat,k0=M.k,lon1=dst.lon,lat1=dst.lat,k1=dst.k,t0=performance.now();
  const step=now=>{
    const p=Math.min(1,(now-t0)/dur);
    const e=p<0.5?4*p*p*p:1-Math.pow(-2*p+2,3)/2;
    M.lon=lon0+(lon1-lon0)*e;M.lat=lat0+(lat1-lat0)*e;M.k=k0*Math.pow(k1/k0,e);
    drawMap(true,false);
    if(p<1)mapAnimRaf=requestAnimationFrame(step);
    else{mapAnimRaf=0;animTargetK=null;drawMap(false,false);renderArcFlows(false);schedUrlSync();if(onDone)onDone()}
  };
  mapAnimRaf=requestAnimationFrame(step);
}
function region(name,animate=true){
  if(!REG[name])name=REG.World?'World':Object.keys(REG)[0];
  curReg=name;
  renderRegions();
  if(name==='World'&&typeof fitMapPins==='function'){fitMapPins(animate);return}
  const m=$('map'),W=mapVisibleW(),H=m.clientHeight||innerHeight;
  let [a,b,c,d]=REG[name];
  // Auto-expand country/continent presets so all visible points in that country/region stay inside the frame
  const matchCo=name==='US'?'us':(name==='Venezuela'?'ve':null);
  const {rawGroups}=getMapGroups();
  const inReg=rawGroups.filter(g=>matchCo?g.geo.co===matchCo:(name==='Europe'?g.geo.cont==='Europe':(g.ll[1]>=a&&g.ll[1]<=b&&g.ll[0]>=c&&g.ll[0]<=d)));
  if(inReg.length){
    let minLo=Infinity,maxLo=-Infinity,minLa=Infinity,maxLa=-Infinity;
    for(const g of inReg){
      if(g.ll[1]<minLo)minLo=g.ll[1];if(g.ll[1]>maxLo)maxLo=g.ll[1];
      if(g.ll[0]<minLa)minLa=g.ll[0];if(g.ll[0]>maxLa)maxLa=g.ll[0];
    }
    const padLo=Math.max(2,(maxLo-minLo)*0.12),padLa=Math.max(1.5,(maxLa-minLa)*0.14);
    a=minLo-padLo;b=maxLo+padLo;c=minLa-padLa;d=maxLa+padLa;
  }
  const target=clampMap({lon:(a+b)/2,lat:(c+d)/2,k:Math.min((W-60)/((b-a)*KX),(H-200)/(d-c))});
  if(animate&&mapReady)animateMapTo(target,440);else{stopMapAnim();M=target;drawMap(false,true);schedUrlSync()}
}
const sx=o=>mapCenterX()+(o-M.lon)*KX*M.k, sy=l=>($('map').clientHeight||innerHeight)/2-(l-M.lat)*M.k;
let pins=[],pinArcs=[],hoverPin=-1,_landPath=null,_landBuckets=null,_admin1Buckets=null,_gratPath=null,_mapCacheKey='',_mapCacheData=null,_arcFlowTimer=0;
function buildMapPaths(){
  if(_landPath)return;
  const decodePts=item=>{
    const pts=[];
    if(typeof item==='string'){
      let idx=0,len=item.length,x=0,y=0;
      while(idx<len){
        let b,sh=0,res=0;
        do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
        x+=(res&1)?~(res>>1):(res>>1);
        sh=0;res=0;
        do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
        y+=(res&1)?~(res>>1):(res>>1);
        pts.push((x*0.01)*KX,-(y*0.01));
      }
    }else if(Array.isArray(item)){
      for(let j=0;j<item.length;j++)pts.push(item[j][0]*KX,-item[j][1]);
    }
    return pts;
  };
  _landPath=new Path2D();
  const lmap=new Map();
  const rings=D.R||[];
  for(let ri=0;ri<rings.length;ri++){
    const pts=decodePts(rings[ri]);
    if(pts.length<4)continue;
    let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
    _landPath.moveTo(pts[0],pts[1]);
    for(let j=0;j<pts.length;j+=2){
      const px=pts[j],py=pts[j+1];
      if(px<x0)x0=px;if(px>x1)x1=px;
      if(py<y0)y0=py;if(py>y1)y1=py;
      if(j>0)_landPath.lineTo(px,py);
    }
    _landPath.closePath();
    const key=`${Math.floor(((x0+x1)*0.5)/(24*KX))},${Math.floor(((y0+y1)*0.5)/24)}`;
    let b=lmap.get(key);
    if(!b){b={x0:Infinity,y0:Infinity,x1:-Infinity,y1:-Infinity,path:new Path2D()};lmap.set(key,b)}
    if(x0<b.x0)b.x0=x0;if(x1>b.x1)b.x1=x1;
    if(y0<b.y0)b.y0=y0;if(y1>b.y1)b.y1=y1;
    b.path.moveTo(pts[0],pts[1]);
    for(let j=2;j<pts.length;j+=2)b.path.lineTo(pts[j],pts[j+1]);
    b.path.closePath();
  }
  _landBuckets=[...lmap.values()];
  _admin1Buckets=[];
  if(D.B&&D.B.length){
    const bmap=new Map();
    for(let ri=0;ri<D.B.length;ri++){
      const pts=decodePts(D.B[ri]);
      if(pts.length<4)continue;
      let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
      for(let j=0;j<pts.length;j+=2){
        const px=pts[j],py=pts[j+1];
        if(px<x0)x0=px;if(px>x1)x1=px;
        if(py<y0)y0=py;if(py>y1)y1=py;
      }
      const key=`${Math.floor(((x0+x1)*0.5)/(30*KX))},${Math.floor(((y0+y1)*0.5)/30)}`;
      let b=bmap.get(key);
      if(!b){b={x0:Infinity,y0:Infinity,x1:-Infinity,y1:-Infinity,path:new Path2D()};bmap.set(key,b)}
      if(x0<b.x0)b.x0=x0;if(x1>b.x1)b.x1=x1;
      if(y0<b.y0)b.y0=y0;if(y1>b.y1)b.y1=y1;
      b.path.moveTo(pts[0],pts[1]);
      for(let j=2;j<pts.length;j+=2)b.path.lineTo(pts[j],pts[j+1]);
    }
    _admin1Buckets=[...bmap.values()];
  }
  _gratPath=new Path2D();
  for(let lon=-150;lon<=150;lon+=30){const x=lon*KX;_gratPath.moveTo(x,-85);_gratPath.lineTo(x,62)}
  for(let lat=-60;lat<=60;lat+=30){const y=-lat;_gratPath.moveTo(-180*KX,y);_gratPath.lineTo(180*KX,y)}
}
function getMapGroups(ignoreYear=false){
  const effTl=ignoreYear?false:tlActive;
  const effMin=ignoreYear?null:mapMinYr;
  const effMax=ignoreYear?null:mapMaxYr;
  const key=`${mapBranch}|${onlyId||''}|${effMin??''}|${effMax??''}|${mapEndpoints?1:0}|${effTl?1:0}|${mapCat}`;
  if(!ignoreYear&&_mapCacheKey===key&&_mapCacheData)return _mapCacheData;
  const set=mapSet(),yrCut=effTl?effMax:null,yrFiltered=!effTl&&(effMin!==null||effMax!==null);
  const shown=[];
  const by=Object.create(null);
  const mappedPeople=new Set();
  let placeCount=0;
  const ensureGrp=(ll,name,raw='')=>{
    const k=ll[0]+','+ll[1];
    let g=by[k];
    if(!g){g=by[k]={key:k,ll,name,raw,geo:_placeGeoInfo(name,raw,ll),ids:[],photos:[],people:new Set(),prec:new Set()};placeCount++}
    else if(raw&&!g.raw){g.raw=raw;g.geo=_placeGeoInfo(name,raw,ll)}
    return g;
  };
  const addPersonToGrp=(g,i,isBirth,pr='',keepPrec=false)=>{
    if(!keepPrec||!g.prec.size)g.prec.add(pr||'');
    if(isBirth)g.ids.push(i);
    g.people.add(i);mappedPeople.add(i);
    const n=N[i];
    if(n&&n.img&&!n.lv&&!g.photos.includes(i))g.photos.push(i);
  };
  const finalStopOf=n=>{
    if(!n.lv&&n.dll&&n.dpl&&(yrCut===null||!n.d||n.d<=yrCut))return [n.dll,n.dpl,n.dp||''];
    if(!n.lv&&n.bll&&n.bpl&&(yrCut===null||!n.d||n.d<=yrCut))return [n.bll,n.bpl,n.bur||''];
    if(n.ev&&n.ev.length){
      for(let ei=n.ev.length-1;ei>=0;ei--){
        const e=n.ev[ei];
        if(yrCut!==null&&e[0]&&e[0]>yrCut)continue;
        if(e[5]&&e[6])return [e[5],e[6],e[3]||''];
      }
    }
    return null;
  };
  for(let idx=0;idx<ids.length;idx++){
    const i=ids[idx],n=N[i];
    if(!n||n.u13)continue;
    if(set&&!set.has(i))continue;
    if(mapCat&&!(n.ev||[]).some(e=>evMeta(e)&&evMeta(e).cat===mapCat))continue;
    if(yrFiltered){
      const y0=effMin??-Infinity,y1=effMax??MAP_TODAY_YR;
      let match=false;
      if(n.b){
        const endY=n.lv?MAP_TODAY_YR:(n.d||Math.min(MAP_TODAY_YR,n.b+75));
        if(n.b<=y1&&endY>=y0)match=true;
      }else if(n.lv&&y1>=MAP_TODAY_YR-100){
        match=true;
      }
      if(!match&&n.ev){
        for(let ei=0;ei<n.ev.length;ei++){const ey=n.ev[ei][0];if(ey&&ey>=y0&&ey<=y1){match=true;break}}
      }
      if(!match)continue;
    }
    if(yrCut!==null){
      if(n.b){if(n.b>yrCut)continue}
      else if(!n.lv||yrCut<MAP_TODAY_YR-15)continue;
    }
    shown.push(i);
    if(mapCat){
      for(let ei=0;ei<(n.ev||[]).length;ei++){
        const e=n.ev[ei],ey=e[0],ell=e[5],epl=e[6],fll=e[7],fpl=e[8];
        if(!evMeta(e)||evMeta(e).cat!==mapCat)continue;
        if(yrCut!==null&&ey&&ey>yrCut)continue;
        const pr=evMeta(e).pr||'';
        if(ell&&epl)addPersonToGrp(ensureGrp(ell,epl,e[3]||''),i,false,pr);
        if(fll&&fpl)addPersonToGrp(ensureGrp(fll,fpl,e[4]||''),i,false,'',true);
      }
      continue;
    }
    if(n.ll)addPersonToGrp(ensureGrp(n.ll,n.pl,n.bp),i,true,n.bpx);
    if(mapEndpoints){
      const fin=finalStopOf(n);
      if(fin)addPersonToGrp(ensureGrp(fin[0],fin[1],fin[2]),i,false);
    }else{
      if(n.ev){
        for(let ei=0;ei<n.ev.length;ei++){
          const e=n.ev[ei],ey=e[0],ell=e[5],epl=e[6],fll=e[7],fpl=e[8];
          if(yrCut!==null&&ey&&ey>yrCut)continue;
          const pr=evMeta(e)?evMeta(e).pr:'';
          // precision describes the destination; an origin keeps whatever precision it already has
          if(ell&&epl)addPersonToGrp(ensureGrp(ell,epl,e[3]||''),i,false,pr);
          if(fll&&fpl)addPersonToGrp(ensureGrp(fll,fpl,e[4]||''),i,false,'',true);
        }
      }
      if(!n.lv&&n.dll&&n.dpl&&(yrCut===null||!n.d||n.d<=yrCut)){
        addPersonToGrp(ensureGrp(n.dll,n.dpl,n.dp||''),i,false,n.dpx);
      }else if(!n.lv&&n.bll&&n.bpl&&(yrCut===null||!n.d||n.d<=yrCut)){
        addPersonToGrp(ensureGrp(n.bll,n.bpl,n.bur||''),i,false);
      }
    }
  }
  const mapped=mappedPeople.size;
  const rawGroups=Object.values(by).sort((a,b)=>(b.people.size||b.ids.length)-(a.people.size||a.ids.length));
  const idToGrp=new Map(),llToGrp=new Map();
  for(let gi=0;gi<rawGroups.length;gi++){
    const g=rawGroups[gi];
    llToGrp.set(g.ll[0]+','+g.ll[1],gi);
    if(g.photos.length>1)g.photos.sort((a,b)=>!!N[a].pub-!!N[b].pub||N[a].g-N[b].g);
    for(let ii=0;ii<g.ids.length;ii++)idToGrp.set(g.ids[ii],gi);
  }
  const rawEdgeMap=new Map();
  const addEdge=(fromG,toG,fll,tll)=>{
    if(fromG===undefined||toG===undefined||fromG===toG)return;
    if(fll&&tll&&haversineKm(fll,tll)<40)return;
    const ek=fromG+'>'+toG;
    let cur=rawEdgeMap.get(ek);
    if(!cur){cur={fg:fromG,fll:null,tg:toG,cnt:0};rawEdgeMap.set(ek,cur)}
    cur.cnt++;
  };
  for(let si=0;si<shown.length;si++){
    const cid=shown[si],cn=N[cid],toG=idToGrp.get(cid);
    if(mapCat){
      for(let ei=0;ei<(cn.ev||[]).length;ei++){
        const e=cn.ev[ei],ey=e[0],ell=e[5],fll=e[7];
        if(!evMeta(e)||evMeta(e).cat!==mapCat)continue;
        if(yrCut!==null&&ey&&ey>yrCut)continue;
        if(fll&&ell){
          const fg=llToGrp.get(fll[0]+','+fll[1]),tg=llToGrp.get(ell[0]+','+ell[1]);
          addEdge(fg,tg,fll,ell);
        }
      }
      continue;
    }
    if(toG!==undefined){
      const cll=cn.ll,pa=cn.pa;
      for(let pi=0;pi<pa.length;pi++){
        const pid=pa[pi][0],pn=N[pid];if(!pn||!pn.ll)continue;
        if(set&&!set.has(pid))continue;
        if(yrCut!==null&&(!pn.b||pn.b>yrCut))continue;
        const fromG=idToGrp.get(pid);
        if(fromG===toG)continue;
        if(haversineKm(pn.ll,cll)<40)continue;
        const ek=fromG!==undefined?(fromG+'>'+toG):('L'+pn.ll[0]+','+pn.ll[1]+'>'+toG);
        let cur=rawEdgeMap.get(ek);
        if(!cur){cur={fg:fromG,fll:fromG===undefined?pn.ll:null,tg:toG,cnt:0};rawEdgeMap.set(ek,cur)}
        cur.cnt++;
      }
    }
    const stops=[];
    const pushStop=(ll)=>{
      if(!ll)return;
      const gi=llToGrp.get(ll[0]+','+ll[1]);
      if(gi===undefined)return;
      if(stops.length){const prev=stops[stops.length-1];if(prev.gi===gi||haversineKm(prev.ll,ll)<40)return}
      stops.push({gi,ll});
    };
    if(mapEndpoints){
      if(cn.ll)pushStop(cn.ll);
      const fin=finalStopOf(cn);
      if(fin)pushStop(fin[0]);
    }else{
      if(cn.ll)pushStop(cn.ll);
      if(cn.ev){
        for(let ei=0;ei<cn.ev.length;ei++){
          const e=cn.ev[ei],ey=e[0],ell=e[5],fll=e[7];
          if(yrCut!==null&&ey&&ey>yrCut)continue;
          if(fll)pushStop(fll);
          if(ell)pushStop(ell);
        }
      }
      if(!cn.lv&&cn.dll&&(yrCut===null||!cn.d||cn.d<=yrCut))pushStop(cn.dll);
      else if(!cn.lv&&cn.bll&&(yrCut===null||!cn.d||cn.d<=yrCut))pushStop(cn.bll);
    }
    for(let k=0;k<stops.length-1;k++)addEdge(stops[k].gi,stops[k+1].gi,stops[k].ll,stops[k+1].ll);
  }
  const rawEdges=[...rawEdgeMap.values()];
  const res={shown,rawGroups,rawEdges,mapped,placeCount};
  if(!ignoreYear){_mapCacheKey=key;_mapCacheData=res}
  return res;
}
function syncArcFlowHover(){
  const svg=$('map');if(!svg)return;
  const paths=svg.querySelectorAll('.arc-flow');
  if(!paths.length){svg.classList.remove('arc-focus');return}
  let hasFocus=false;
  if(hoverPin>=0){
    for(let i=0;i<paths.length;i++){
      if(+paths[i].dataset.af===hoverPin||+paths[i].dataset.at===hoverPin){hasFocus=true;break}
    }
  }
  svg.classList.toggle('arc-focus',hasFocus);
  for(let i=0;i<paths.length;i++){
    const el=paths[i];
    el.classList.toggle('hi',hasFocus&&(+el.dataset.af===hoverPin||+el.dataset.at===hoverPin));
  }
}
function renderArcFlows(moving=false){
  clearTimeout(_arcFlowTimer);_arcFlowTimer=0;
  const svg=$('map');if(!svg)return;
  if(!showArcs||!pinArcs.length||REDUCED()){
    if(svg.firstChild)svg.innerHTML='';
    svg.classList.remove('arc-focus');
    return;
  }
  if(moving){
    if(svg.firstChild)svg.innerHTML='';
    _arcFlowTimer=setTimeout(()=>renderArcFlows(false),110);
    return;
  }
  const W=($('map-cv')||svg).clientWidth||innerWidth,H=($('map-cv')||svg).clientHeight||innerHeight;
  let out='';
  for(let i=0;i<pinArcs.length;i++){
    const a=pinArcs[i],p1=pins[a.f],p2=pins[a.t];
    if(!p1||!p2)continue;
    if(arcAnimMap.has(p1.key+'>'+p2.key))continue;
    const dist=Math.hypot(p2.x-p1.x,p2.y-p1.y);
    if(dist<20)continue;
    if((p1.x<-120&&p2.x<-120)||(p1.x>W+120&&p2.x>W+120)||(p1.y<-120&&p2.y<-120)||(p1.y>H+120&&p2.y>H+120))continue;
    const lift=Math.min(110,dist*0.22);
    const cx=(p1.x+p2.x)/2,cy=(p1.y+p2.y)/2-lift;
    const t0=Math.min(0.28,(p1.r+2)/dist),t1=1-Math.min(0.28,(p2.r+2)/dist);
    if(t1<=t0)continue;
    const u0=1-t0,u1=1-t1;
    const x0=u0*u0*p1.x+2*u0*t0*cx+t0*t0*p2.x,y0=u0*u0*p1.y+2*u0*t0*cy+t0*t0*p2.y;
    const x1=u1*u1*p1.x+2*u1*t1*cx+t1*t1*p2.x,y1=u1*u1*p1.y+2*u1*t1*cy+t1*t1*p2.y;
    const ncx=u0*u1*p1.x+(u0*t1+t0*u1)*cx+t0*t1*p2.x,ncy=u0*u1*p1.y+(u0*t1+t0*u1)*cy+t0*t1*p2.y;
    const sw=Math.max(1.2,(Math.min(3.2,1.25+Math.sqrt(a.cnt)*0.45))*0.72);
    out+=`<path class="arc arc-flow" data-af="${a.f}" data-at="${a.t}" d="M${x0.toFixed(1)} ${y0.toFixed(1)}Q${ncx.toFixed(1)} ${ncy.toFixed(1)} ${x1.toFixed(1)} ${y1.toFixed(1)}" stroke-width="${sw.toFixed(2)}"/>`;
  }
  svg.innerHTML=out;
  syncArcFlowHover();
}
function hideMapHover(){
  const prev=hoverPin;
  hoverPin=-1;
  const mh=$('maphover');if(mh)mh.classList.remove('on');
  if(prev>=0&&view==='places'){renderMapCanvas();syncArcFlowHover()}
}
function showMapHover(k){
  if(k===hoverPin||innerWidth<=860)return;
  hoverPin=k;
  const p=pins[k],mh=$('maphover'),m=$('map-cv')||$('map');
  if(!p||!mh)return;
  if(view==='places'){renderMapCanvas();syncArcFlowHover()}
  const allIds=p.people?[...p.people]:p.ids;
  const cnt=allIds.length;
  const yrs=[];
  allIds.forEach(i=>{const n=N[i];if(!n)return;if(n.b)yrs.push(n.b);if(!n.lv&&n.d)yrs.push(n.d)});
  const span=yrs.length?(Math.min(...yrs)===Math.max(...yrs)?String(Math.min(...yrs)):`${Math.min(...yrs)}–${Math.max(...yrs)}`):'';
  const flag=clusterFlag(p);
  const title=clusterTitle(p);
  const subPlaces=p.places.length>1?p.places.slice(0,3).map(g=>_locGeoName(g.name)).join(', ')+(p.places.length>3?` +${p.places.length-3}`:''):'';
  const shownFaces=p.photos.slice(0,6);
  const extraCount=Math.max(0,cnt-shownFaces.length);
  const faces=shownFaces.map(i=>`<img src="${esc(th(N[i].img))}" alt="" decoding="async">`).join('')+(shownFaces.length&&extraCount?`<span class="mh-more">+${extraCount}</span>`:'');
  const sortedNames=[...allIds].sort((a,b)=>(!!N[a].lv-!!N[b].lv)||(!!N[a].pub-!!N[b].pub)||(N[a].g-N[b].g));
  const sample=sortedNames.slice(0,4).map(i=>dispName(i)).join(', ');
  const one=cnt===1&&N[allIds[0]]?allIds[0]:null;
  const prec=pinPrecision(p);
  mh.innerHTML=(prec?`<div class="mh-sub">${precTag(prec)}</div>`:'')+`<div class="mh-t">${flag?`<span>${flag}</span>`:''}<span>${esc(title)}</span></div>`+
    (subPlaces?`<div class="mh-sub">${esc(subPlaces)}</div>`:'')+
    (one?`<div class="mh-card">${ppCardInner(one)}</div>`:`<div class="mh-m">${cnt} ${lang==='es'?(cnt===1?'persona':'personas'):(cnt===1?'person':'people')}${span?` · ${span}`:''}</div>`+
    (faces?`<div class="mh-faces">${faces}</div>`:'')+
    (sample?`<div class="mh-names">${esc(sample)}${cnt>4?` +${cnt-4}`:''}</div>`:''));
  mh.classList.add('on');
  const rect=m.getBoundingClientRect(),mhr=mh.getBoundingClientRect(),vw=mapVisibleW();
  let left,top;
  if(p.x>vw*0.65){
    left=Math.max(12,rect.left+p.x-mhr.width-p.r-16);
    top=Math.max(66,Math.min(innerHeight-mhr.height-76,rect.top+p.y+p.r-2));
  }else{
    left=Math.max(12,Math.min(vw-mhr.width-12,rect.left+p.x-mhr.width/2));
    top=rect.top+p.y-p.r-mhr.height-12;
    if(top<66)top=Math.min(innerHeight-mhr.height-76,rect.top+p.y+p.r+14);
  }
  mh.style.left=left+'px';mh.style.top=top+'px';
}
function renderMapCanvas(){
  const cv=$('map-cv');if(!cv)return;
  buildMapPaths();
  const {W,H,dpr}=syncCanvas(cv);
  const ctx=cv.getContext('2d');
  const thm=getTheme();
  const nowMs=performance.now();
  const sx0=W/2-M.lon*KX*M.k,sy0=H/2+M.lat*M.k;
  const w2s=(lat,lon)=>[sx0+lon*KX*M.k,sy0-lat*M.k];
  for(let i=0;i<pins.length;i++){
    const p=pins[i];
    p.x=sx0+(p.visLon!==undefined?p.visLon:p.lon)*KX*M.k;
    p.y=sy0-(p.visLat!==undefined?p.visLat:p.lat)*M.k;
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.fillStyle=thm.sea;
  ctx.fillRect(0,0,W,H);

  // 1. World graticule & landmass (smoothly crossfades into Esri tiles from k=80..200; skipped once tiles are 100% opaque & loaded)
  const activeOv=getActiveMapOv();
  let tileAlpha=Math.max(0,Math.min(1,(M.k-80)/120));
  if(activeOv)tileAlpha=Math.max(tileAlpha,Math.max(0,Math.min(1,(M.k-25)/40)));
  const useStreetTiles=tileAlpha>0.01;
  const skipVectorBase=tileAlpha>=0.99&&_tilesReadyForView(W,H,thm,nowMs);
  if(!skipVectorBase){
    ctx.save();
    ctx.translate(sx0,sy0);
    ctx.scale(M.k,M.k);
    const wx=-180*KX,ww=360*KX;
    ctx.beginPath();ctx.rect(wx,-85,ww,147);ctx.clip();
    ctx.strokeStyle=thm.dark?'rgba(236,235,228,0.06)':'rgba(31,33,29,0.06)';
    ctx.lineWidth=0.7/M.k;
    ctx.stroke(_gratPath);
    ctx.fillStyle=thm.land;
    ctx.lineJoin='bevel';
    const vx0=(-sx0)/M.k,vx1=(W-sx0)/M.k,vy0=(-sy0)/M.k,vy1=(H-sy0)/M.k;
    const useLandBuckets=_landBuckets&&_landBuckets.length&&M.k>=6;
    if(useLandBuckets){
      for(let i=0;i<_landBuckets.length;i++){
        const b=_landBuckets[i];
        if(b.x1<vx0||b.x0>vx1||b.y1<vy0||b.y0>vy1)continue;
        ctx.fill(b.path);
      }
    }else{
      ctx.fill(_landPath);
    }
    if(_admin1Buckets&&_admin1Buckets.length&&M.k>=10){
      const a1=Math.min(1,(M.k-10)/14);
      ctx.save();
      ctx.strokeStyle=thm.dark?`rgba(236,235,228,${(0.16*a1).toFixed(3)})`:`rgba(31,33,29,${(0.14*a1).toFixed(3)})`;
      ctx.lineWidth=0.75/M.k;
      ctx.setLineDash([4/M.k,3/M.k]);
      for(let i=0;i<_admin1Buckets.length;i++){
        const b=_admin1Buckets[i];
        if(b.x1<vx0||b.x0>vx1||b.y1<vy0||b.y0>vy1)continue;
        ctx.stroke(b.path);
      }
      ctx.restore();
    }
    ctx.strokeStyle=thm.dark?'rgba(236,235,228,0.24)':'rgba(31,33,29,0.22)';
    ctx.lineWidth=1.1/M.k;
    if(useLandBuckets){
      for(let i=0;i<_landBuckets.length;i++){
        const b=_landBuckets[i];
        if(b.x1<vx0||b.x0>vx1||b.y1<vy0||b.y0>vy1)continue;
        ctx.stroke(b.path);
      }
    }else{
      ctx.stroke(_landPath);
    }
    ctx.strokeStyle=thm.line;
    ctx.lineWidth=1/M.k;
    ctx.strokeRect(wx,-85,ww,147);
    ctx.restore();
  }

  // 1a. High-zoom Esri World Gray Canvas street/water basemap tiles (smooth crossfade + parent/child fallback)
  let drewStreetTiles=false,tilesFading=false;
  if(useStreetTiles){
    const trRes=_drawStreetTiles(ctx,W,H,thm,w2s,tileAlpha,nowMs);
    drewStreetTiles=Boolean(trRes&&trRes.drewAny);
    tilesFading=Boolean(trRes&&trRes.fading);
  }

  // 1b. Georeferenced historical map overlay (beneath arcs & pins; supports Blend opacity or Wipe split)
  if(activeOv&&activeOv.bounds){
    const im=_ovImgs.get(activeOv.url);
    if(im&&im.complete&&im.naturalWidth>0){
      const [ow,os,oe,on]=activeOv.bounds;
      const [ox0,oy0]=w2s(on,ow),[ox1,oy1]=w2s(os,oe);
      if(ox1>0&&oy1>0&&ox0<W&&oy0<H){
        ctx.save();
        if(mapOvMode==='wipe'){
          ctx.beginPath();
          ctx.rect(0,0,W*(mapOvWipe/100),H);
          ctx.clip();
          ctx.globalAlpha=0.96;
        }else{
          ctx.globalAlpha=Math.max(0,Math.min(1,mapOvOpacity/100));
        }
        ctx.drawImage(im,ox0,oy0,ox1-ox0,oy1-oy0);
        ctx.restore();
      }
    }
  }
  if(drewStreetTiles){
    ctx.save();
    ctx.globalAlpha=tileAlpha;
    ctx.font='10px system-ui,-apple-system,sans-serif';
    ctx.fillStyle=thm.dark?'rgba(236,235,228,0.45)':'rgba(31,33,29,0.45)';
    ctx.textAlign='left';ctx.textBaseline='bottom';
    ctx.fillText('Tiles © Esri',12,H-10);
    ctx.restore();
  }

  // 2. Opt-in heatmap glow layer (OFF by default)
  if(showHeat){
    const {rawGroups}=getMapGroups();
    for(let i=0;i<rawGroups.length;i++){
      const g=rawGroups[i];
      const x=sx0+g.ll[1]*KX*M.k,y=sy0-g.ll[0]*M.k;
      if(x<-160||y<-160||x>W+160||y>H+160)continue;
      const hr=Math.min(120,24+Math.log2(g.people.size+1)*16+Math.min(24,Math.sqrt(M.k)*1.1));
      const grad=ctx.createRadialGradient(x,y,0,x,y,hr);
      grad.addColorStop(0,thm.dark?'rgba(169,207,198,0.28)':'rgba(46,74,70,0.22)');
      grad.addColorStop(0.5,thm.dark?'rgba(169,207,198,0.10)':'rgba(46,74,70,0.08)');
      grad.addColorStop(1,'rgba(46,74,70,0)');
      ctx.fillStyle=grad;
      ctx.beginPath();ctx.arc(x,y,hr,0,Math.PI*2);ctx.fill();
    }
  }

  let needFrame=tilesFading;
  const activeIdx=hoverPin>=0?hoverPin:(placePin&&$('panel').classList.contains('on')?pins.findIndex(p=>p.places.some(g=>g.name===placePin.name)):-1);

  // 3. Opt-in migration arcs (single clean curve style + smooth draw-in during Play!)
  const curArcKeys=new Set();
  if(showArcs&&pinArcs.length){
    ctx.save();
    ctx.strokeStyle=thm.ac;ctx.lineCap='round';
    for(let i=0;i<pinArcs.length;i++){
      const a=pinArcs[i],p1=pins[a.f],p2=pins[a.t];
      if(!p1||!p2)continue;
      const dist=Math.hypot(p2.x-p1.x,p2.y-p1.y);
      if(dist<24)continue;
      if((p1.x<-120&&p2.x<-120)||(p1.x>W+120&&p2.x>W+120)||(p1.y<-120&&p2.y<-120)||(p1.y>H+120&&p2.y>H+120))continue;
      const ak=p1.key+'>'+p2.key;
      curArcKeys.add(ak);
      if(tlActive&&!REDUCED()&&!prevArcKeys.has(ak)&&!arcAnimMap.has(ak)){
        arcAnimMap.set(ak,{t0:nowMs,dur:440});
      }
      let prog=1;
      const aa=arcAnimMap.get(ak);
      if(aa){
        const tt=Math.min(1,(nowMs-aa.t0)/aa.dur);
        if(tt>=1)arcAnimMap.delete(ak);
        else{prog=1-Math.pow(1-tt,3);needFrame=true}
      }
      const lift=Math.min(110,dist*0.22);
      const cx=(p1.x+p2.x)/2,cy=(p1.y+p2.y)/2-lift;
      const sw=Math.min(2.8,1.35+Math.sqrt(a.cnt)*0.38);
      const isHi=activeIdx>=0&&(a.f===activeIdx||a.t===activeIdx);
      ctx.globalAlpha=activeIdx>=0?(isHi?0.86:0.10):(prog<1?0.65:0.40);
      ctx.lineWidth=isHi?sw+0.7:sw;
      const qx=p1.x+(cx-p1.x)*prog,qy=p1.y+(cy-p1.y)*prog,u=1-prog;
      const ex=u*u*p1.x+2*u*prog*cx+prog*prog*p2.x,ey=u*u*p1.y+2*u*prog*cy+prog*prog*p2.y;
      ctx.beginPath();ctx.moveTo(p1.x,p1.y);ctx.quadraticCurveTo(qx,qy,ex,ey);ctx.stroke();
      if(!REDUCED()&&prog>=1){
        ctx.save();
        ctx.setLineDash([6,12]);
        ctx.lineDashOffset=-(nowMs*0.026)%18;
        ctx.globalAlpha=activeIdx>=0?(isHi?0.95:0.12):0.68;
        ctx.lineWidth=Math.max(1.2,(isHi?sw+0.5:sw)*0.8);
        ctx.stroke();
        ctx.restore();
        needFrame=true;
      }
    }
    ctx.restore();
  }
  prevArcKeys=curArcKeys;

  // 3b. Fading merge ghosts gliding smoothly into combined pins
  mergeGhosts=mergeGhosts.filter(gh=>(nowMs-gh.t0)<gh.dur);
  for(let i=0;i<mergeGhosts.length;i++){
    const gh=mergeGhosts[i],t=Math.min(1,(nowMs-gh.t0)/gh.dur),e=1-Math.pow(1-t,3);
    const [fx,fy]=w2s(gh.fromLat,gh.fromLon),[tx,ty]=w2s(gh.toLat,gh.toLon);
    const gx=fx+(tx-fx)*e,gy=fy+(ty-fy)*e,gr=gh.r*(1-0.42*e);
    ctx.save();ctx.globalAlpha=(1-t)*0.8;
    ctx.beginPath();ctx.arc(gx,gy,gr,0,Math.PI*2);
    ctx.fillStyle=thm.ac;ctx.fill();
    ctx.strokeStyle=thm.card;ctx.lineWidth=1.5;ctx.stroke();
    ctx.restore();
    needFrame=true;
  }

  // 3c. Soft expanding ripple ring when a new place pops in during Play
  popRipples=popRipples.filter(rp=>nowMs<rp.t0+rp.dur);
  for(let i=0;i<popRipples.length;i++){
    const rp=popRipples[i];
    needFrame=true;
    if(nowMs<rp.t0)continue;
    const t=Math.min(1,(nowMs-rp.t0)/rp.dur),e=1-Math.pow(1-t,3);
    const [rx,ry]=w2s(rp.lat,rp.lon);
    ctx.save();ctx.globalAlpha=(1-t)*0.45;
    ctx.beginPath();ctx.arc(rx,ry,rp.r+18*e,0,Math.PI*2);
    ctx.strokeStyle=thm.ac;ctx.lineWidth=2*(1-0.5*t);ctx.stroke();
    ctx.restore();
  }

  // 4. Clean single-style pins (numbered circles for stacks/countries; portrait only on 1-person non-country pins!)
  ctx.textAlign='center';ctx.textBaseline='middle';
  for(let k=pins.length-1;k>=0;k--){
    const p=pins[k];
    if(p.x<-45||p.y<-45||p.x>W+45||p.y>H+45)continue;
    if(p.alpha!==undefined&&p.alpha<=0.01)continue;
    const r=p.r*(p.scale||1);
    const pcnt=p.people?p.people.size:p.ids.length;
    const hasPic=showPhotoPins&&p.tier!=='country'&&pcnt===1&&p.photos.length>0;
    const isHov=k===activeIdx;
    const img=hasPic?getPortrait(N[p.photos[0]].img,()=>renderMapCanvas()):null;
    const prec=p._prec!==undefined?p._prec:(p._prec=pinPrecision(p));
    if(p.alpha!==undefined&&p.alpha<1){ctx.save();ctx.globalAlpha=p.alpha}
    if(hasPic&&img){
      const ir=r-2;
      ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);
      ctx.fillStyle=thm.card;ctx.fill();
      ctx.strokeStyle=isHov?thm.ink:thm.ac;ctx.lineWidth=isHov?2.6:2;ctx.stroke();
      ctx.save();ctx.beginPath();ctx.arc(p.x,p.y,ir,0,Math.PI*2);ctx.clip();
      const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max((ir*2)/iw,(ir*2)/ih);
      ctx.drawImage(img,p.x-iw*sc/2,p.y-ir,iw*sc,ih*sc);
      ctx.restore();
    }else if(prec){
      ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);
      ctx.fillStyle=thm.card;ctx.globalAlpha*=0.82;ctx.fill();ctx.globalAlpha/=0.82;
      ctx.save();
      ctx.setLineDash(prec==='region'?[5,3.5]:[0.1,5]);ctx.lineCap='round';
      ctx.strokeStyle=isHov?thm.ink:thm.ac;ctx.lineWidth=prec==='region'?2.2:3.2;ctx.stroke();
      ctx.restore();
      ctx.font=`600 11.5px ${thm.sans}`;ctx.fillStyle=thm.ink;
      ctx.fillText(String(pcnt),p.x,p.y+0.5);
    }else{
      ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);
      ctx.fillStyle=thm.ac;ctx.fill();
      ctx.strokeStyle=isHov?thm.ink:thm.card;ctx.lineWidth=isHov?2.5:1.8;ctx.stroke();
      ctx.font=`600 11.5px ${thm.sans}`;ctx.fillStyle=thm.aci;
      ctx.fillText(String(pcnt),p.x,p.y+0.5);
    }
    if(p.alpha!==undefined&&p.alpha<1)ctx.restore();
  }

  // 5. Priority-ordered labels (busiest hubs first; skip hovered pin label so #maphover never clips it!)
  const mob=innerWidth<=860,visW=mapVisibleW();
  const visPins=[];
  for(let k=0;k<pins.length;k++){
    const p=pins[k];
    if(p.x>=-45&&p.y>=-45&&p.x<=W+45&&p.y<=H+45&&(p.alpha===undefined||p.alpha>0.01))visPins.push({k,p});
  }
  const placed=[];
  const labelFree=(lx,ly,w,h,selfIdx)=>{
    if(lx-w/2<10||lx+w/2>visW-10||ly-h/2<92||ly+h/2>H-(mob?124:74))return false;
    for(let i=0;i<placed.length;i++){const [x,y,pw,ph]=placed[i];if(Math.abs(x-lx)<(pw+w)/2+6&&Math.abs(y-ly)<(ph+h)/2+4)return false}
    for(let j=0;j<visPins.length;j++){const vp=visPins[j];if(vp.k===selfIdx)continue;const q=vp.p;if(Math.abs(q.x-lx)<w/2+q.r+4&&Math.abs(q.y-ly)<h/2+q.r+3)return false}
    placed.push([lx,ly,w,h]);
    return true;
  };
  const lblFont=`600 ${mob?10.5:11.5}px ${thm.sans}`;
  ctx.font=lblFont;
  for(let vi=0;vi<visPins.length;vi++){
    const {k,p}=visPins[vi];
    if(k===hoverPin)continue;
    if(p._titleLang!==lang){p._title=clusterTitle(p);p._titleLang=lang;p._twFont=''}
    const text=p._title;
    if(!text)continue;
    if(p._twFont!==lblFont){p._tw=ctx.measureText(text).width+8;p._twFont=lblFont}
    const w=p._tw,h=15;
    const cands=[[p.x,p.y+p.r+13],[p.x,p.y-p.r-12],[p.x+p.r+w/2+4,p.y],[p.x-p.r-w/2-4,p.y]];
    for(let ci=0;ci<cands.length;ci++){
      const [lx,ly]=cands[ci];
      if(labelFree(lx,ly,w,h,k)){
        ctx.save();
        if(p.lblAlpha!==undefined&&p.lblAlpha<1)ctx.globalAlpha=p.lblAlpha;
        ctx.lineWidth=3.5;ctx.strokeStyle=thm.sea;ctx.lineJoin='round';
        ctx.strokeText(text,lx,ly);ctx.fillStyle=thm.ink;ctx.fillText(text,lx,ly);
        ctx.restore();
        break;
      }
    }
  }
  if(_recActive){
    const {hi}=mapYearBounds();
    const yrStr=String(tlActive&&mapMaxYr!==null?mapMaxYr:hi);
    ctx.save();
    ctx.font=`600 22px ${thm.serif||'Georgia,serif'}`;
    const tw=ctx.measureText(yrStr).width+28;
    ctx.fillStyle=thm.dark?'rgba(20,24,22,0.78)':'rgba(255,255,255,0.85)';
    ctx.beginPath();ctx.roundRect(18,18,tw,36,18);ctx.fill();
    ctx.fillStyle=thm.ink;ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.fillText(yrStr,18+tw/2,36);
    ctx.restore();
  }
  if(needFrame&&!mapAnimRaf&&!clusterAnimRaf&&!arcFlowRaf&&view==='places'){
    arcFlowRaf=requestAnimationFrame(()=>{arcFlowRaf=0;if(view==='places')renderMapCanvas()});
  }
}
function hitMapPin(clientX,clientY){
  const cv=$('map-cv');if(!cv)return -1;
  const r=cv.getBoundingClientRect(),x=clientX-r.left,y=clientY-r.top,pad=innerWidth<=860?10:5;
  for(let k=pins.length-1;k>=0;k--){
    const p=pins[k],dx=x-p.x,dy=y-p.y,rr=p.r+pad;
    if(dx*dx+dy*dy<=rr*rr)return k;
  }
  return -1;
}
function _pinRad(c,mob){
  const pcnt=c.people?c.people.size:c.ids.length;
  const singlePic=c.tier!=='country'&&pcnt===1&&c.photos.length===1&&showPhotoPins;
  return Math.min(mob?22:26,(singlePic?15:12)+Math.sqrt(pcnt)*1.35);
}
function _mergePin(a,b,mob,cx0,H){
  const w1=a.weight,w2=b.weight;
  a.lat=(a.lat*w1+b.lat*w2)/(w1+w2);
  a.lon=(a.lon*w1+b.lon*w2)/(w1+w2);
  a.weight=w1+w2;
  a.x=cx0+(a.lon-M.lon)*KX*M.k;a.y=H/2-(a.lat-M.lat)*M.k;
  b.places.forEach(g=>a.places.push(g));
  b.ids.forEach(i=>a.ids.push(i));
  b.people.forEach(i=>a.people.add(i));
  b.photos.forEach(i=>{if(!a.photos.includes(i))a.photos.push(i)});
  a.r=_pinRad(a,mob);
}
function _renderTlTicks(lo,hi){
  const el=$('mt-ticks');if(!el)return;
  const span=Math.max(1,hi-lo);
  const steps=[10,25,50,100,200,250,500];
  let step=steps[steps.length-1];
  for(const s of steps){if(span/s<=4.5){step=s;break}}
  const mids=[];
  let lastPct=0;
  for(let y=Math.ceil((lo+step*0.5)/step)*step;y<=hi-step*0.5;y+=step){
    const pct=(y-lo)/span*100;
    if(pct-lastPct>=19&&100-pct>=19){mids.push({y,pct});lastPct=pct}
  }
  el.innerHTML=`<span class="tk-l" style="left:0%">${lo}</span>`+
    mids.map(m=>`<span class="tk-mid" style="left:${m.pct.toFixed(2)}%">${m.y}</span>`).join('')+
    `<span class="tk-r" style="left:100%">${hi}</span>`;
}
let _tlPartKey='',_tlPartMap=null;
let _clTreeKey='',_clTreeRoots=null;
function _buildClusterTree(groups,mob){
  // Exact O(G^2) nearest-neighbor agglomerative merge tree (built ONCE per filter/layout, ~1.5ms).
  // Strictly monotonic: as zoom increases, clusters ONLY ever split along exact parent->(left,right) edges.
  const pad=mob?8:10;
  let nextId=1;
  const active=groups.map(g=>{
    const w=g.people.size;
    const node={
      id:nextId++,key:g.key,name:g.name,lat:g.ll[0],lon:g.ll[1],
      weight:w,places:[g],ids:[...g.ids],people:new Set(g.people),photos:[...g.photos],
      r:14,left:null,right:null,kSplit:Infinity
    };
    node.r=_pinRad(node,mob);
    return node;
  });
  const n=active.length;
  if(n<=1)return active;

  // Pairwise merge zoom kMerge(a,b) = zoom level at which circles a and b touch
  const kMergeOf=(a,b)=>{
    const dGeo=Math.hypot((a.lon-b.lon)*KX,a.lat-b.lat);
    if(dGeo<1e-7)return 1e9;
    return (a.r+b.r+pad)/dGeo;
  };

  // Cached best partner per active slot -> O(G^2) total build time
  const bestJ=new Int32Array(n).fill(-1);
  const bestK=new Float64Array(n).fill(-1);
  const recompute=i=>{
    const a=active[i];
    let bj=-1,bk=-1;
    for(let j=0;j<active.length;j++){
      if(j===i)continue;
      const km=kMergeOf(a,active[j]);
      if(km>bk){bk=km;bj=j}
    }
    bestJ[i]=bj;bestK[i]=bk;
  };
  for(let i=0;i<n;i++)recompute(i);

  while(active.length>1){
    let bi=-1,bk=-1;
    for(let i=0;i<active.length;i++){
      if(bestK[i]>bk){bk=bestK[i];bi=i}
    }
    if(bi<0||bk<0.35)break; // below min world zoom
    const bj=bestJ[bi];
    const i0=Math.min(bi,bj),i1=Math.max(bi,bj);
    const a=active[i0],b=active[i1];
    // Keep heaviest child first so primary hub identity is stable
    const primary=a.weight>=b.weight?a:b,secondary=primary===a?b:a;
    const tw=a.weight+b.weight;
    const ppl=new Set(primary.people);
    secondary.people.forEach(id=>ppl.add(id));
    const photos=[...primary.photos];
    for(let k=0;k<secondary.photos.length;k++)if(!photos.includes(secondary.photos[k]))photos.push(secondary.photos[k]);
    const merged={
      id:nextId++,
      key:'cl:'+primary.key+'+'+secondary.places.length+'@'+Math.round(bk*10),
      name:primary.name,
      lat:(a.lat*a.weight+b.lat*b.weight)/tw,
      lon:(a.lon*a.weight+b.lon*b.weight)/tw,
      weight:tw,
      places:[...primary.places,...secondary.places],
      ids:[...primary.ids,...secondary.ids],
      people:ppl,
      photos,
      r:14,
      left:primary,
      right:secondary,
      // Enforce strict monotonicity: parent ALWAYS splits at or below its children's split zoom
      kSplit:Math.min(bk,a.kSplit,b.kSplit)
    };
    merged.r=_pinRad(merged,mob);

    // Replace i0 with merged, swap-remove i1
    const last=active.length-1;
    active[i0]=merged;
    if(i1!==last){
      active[i1]=active[last];
      bestJ[i1]=bestJ[last];
      bestK[i1]=bestK[last];
    }
    active.pop();
    const m=active.length;
    // Update cached best partners affected by i0, i1, or last
    for(let i=0;i<m;i++){
      if(i===i0){recompute(i);continue}
      if(bestJ[i]===last)bestJ[i]=i1;
      if(bestJ[i]===i0||bestJ[i]===i1||bestJ[i]>=m){
        recompute(i);
      }else{
        const km=kMergeOf(active[i],merged);
        if(km>bestK[i]){bestK[i]=km;bestJ[i]=i0}
      }
    }
  }
  return active;
}
function _clusterOverlap(groups,effK,mob,cx0,H,treeKey){
  // O(visible clusters) tree walk (~0.03ms per frame!)
  let roots;
  if(treeKey&&_clTreeKey===treeKey&&_clTreeRoots){
    roots=_clTreeRoots;
  }else{
    roots=_buildClusterTree(groups,mob);
    if(treeKey){_clTreeKey=treeKey;_clTreeRoots=roots}
  }
  const out=[];
  const stack=[];
  for(let i=roots.length-1;i>=0;i--)stack.push(roots[i]);
  while(stack.length){
    const nd=stack.pop();
    if(nd.left&&effK>nd.kSplit){
      stack.push(nd.right,nd.left);
    }else{
      nd.x=cx0+(nd.lon-M.lon)*KX*M.k;
      nd.y=H/2-(nd.lat-M.lat)*M.k;
      out.push(nd);
    }
  }
  return out;
}
function _getTlPartition(effK,mob,cx0,H){
  const pk=`${mapBranch}|${onlyId||''}|${mapEndpoints?1:0}|${Math.round(effK*10)}|${mob?1:0}`;
  if(_tlPartKey===pk&&_tlPartMap)return _tlPartMap;
  const full=getMapGroups(true).rawGroups;
  const fullC=_clusterOverlap(full,effK,mob,cx0,H);
  const mp=new Map();
  for(let ci=0;ci<fullC.length;ci++){
    const c=fullC[ci];
    for(let pi=0;pi<c.places.length;pi++)mp.set(c.places[pi].key,{cid:ci,lat:c.lat,lon:c.lon});
  }
  _tlPartKey=pk;_tlPartMap=mp;
  return mp;
}
function drawMap(moving=false,animPins=false){
  if(!mapReady){buildMapPaths();mapReady=true}
  if(moving)hideMapHover();
  const {rawGroups,rawEdges,mapped,placeCount}=getMapGroups();
  const W=($('map-cv')||$('map')).clientWidth||innerWidth,H=($('map-cv')||$('map')).clientHeight||innerHeight;
  const cx0=mapCenterX(),mob=innerWidth<=860;
  const effK=animTargetK!==null?animTargetK:M.k;
  const treeKey=`${_mapCacheKey}|${mob?1:0}|${showPhotoPins?1:0}`;

  // Fast path for pure pan / redraw when zoom, filters, and data are unchanged!
  const clKey=`${treeKey}|${tlActive?1:0}|${Math.round(effK*100)}|${showArcs?1:0}|${lang}|${showHeat?1:0}|${isResearchOn()?1:0}`;
  const clustersUnchanged=clKey===drawMap._clKey&&pins.length>0&&!tlActive&&!animPins;
  if(clustersUnchanged){
    const nowMs=performance.now();
    let needClusterFrame=false;
    if(glideMap.size){
      for(let i=0;i<pins.length;i++){
        const p=pins[i],g=glideMap.get(p.key);
        if(!g)continue;
        if(nowMs<g.t0){needClusterFrame=true;continue}
        const t=Math.min(1,(nowMs-g.t0)/g.dur);
        if(t>=1){glideMap.delete(p.key);p.scale=1;p.alpha=1;p.lblAlpha=1;p.visLat=p.lat;p.visLon=p.lon;continue}
        needClusterFrame=true;
        const e=1-Math.pow(1-t,3);
        p.visLat=g.fromLat+(p.lat-g.fromLat)*e;
        p.visLon=g.fromLon+(p.lon-g.fromLon)*e;
        if(g.pulse)p.scale=1+Math.sin(t*Math.PI)*0.09;
        else{p.scale=0.85+0.15*e;p.lblAlpha=Math.max(0,(t-0.3)/0.7)}
      }
    }
    renderMapCanvas();
    if(showArcs)renderArcFlows(moving);
    if(needClusterFrame&&!mapAnimRaf&&!clusterAnimRaf){
      clusterAnimRaf=requestAnimationFrame(()=>{clusterAnimRaf=0;drawMap(false,false)});
    }
    return;
  }
  drawMap._clKey=clKey;

  let clusters;
  if(tlActive){
    // Lock cluster membership and anchor positions to the full-timeline overlap partition so circles grow in place without drifting or ping-ponging
    const part=_getTlPartition(effK,mob,cx0,H);
    const byCid=new Map();
    for(let i=0;i<rawGroups.length;i++){
      const g=rawGroups[i],pa=part.get(g.key);
      const cid=pa?pa.cid:('u:'+g.key);
      const lat=pa?pa.lat:g.ll[0],lon=pa?pa.lon:g.ll[1];
      let c=byCid.get(cid);
      if(!c){
        c={key:'tl:'+cid,name:g.name,lat,lon,x:cx0+(lon-M.lon)*KX*M.k,y:H/2-(lat-M.lat)*M.k,weight:g.people.size,places:[g],ids:[...g.ids],people:new Set(g.people),photos:[...g.photos],r:14};
        c.r=_pinRad(c,mob);
        byCid.set(cid,c);
      }else{
        c.places.push(g);
        g.ids.forEach(id=>c.ids.push(id));
        g.people.forEach(id=>c.people.add(id));
        g.photos.forEach(id=>{if(!c.photos.includes(id))c.photos.push(id)});
        c.weight+=g.people.size;
        c.r=_pinRad(c,mob);
      }
    }
    clusters=[...byCid.values()];
  }else{
    clusters=_clusterOverlap(rawGroups,effK,mob,cx0,H,treeKey);
  }

  // Ultra-fast O(P) node-ID signature (replaces sorting 297 place strings on every zoom tick)
  let sig='';
  for(let i=0;i<clusters.length;i++)sig+=(clusters[i].id||clusters[i].key)+',';
  const uiKey=`${_mapCacheKey}|${lang}|${showHeat?1:0}${showArcs?1:0}${tlActive?1:0}|${isResearchOn()?1:0}`;
  if(sig===prevClusterSig&&pins.length&&!tlActive&&!animPins&&drawMap._uiKey===uiKey){
    // Exact same active clusters as previous zoom tick -> skip sort, keyToPin, pinArcs, and snapshot rebuilds!
    const nowMs=performance.now();
    let needClusterFrame=false;
    if(glideMap.size){
      for(let i=0;i<pins.length;i++){
        const p=pins[i],g=glideMap.get(p.key);
        if(!g)continue;
        if(nowMs<g.t0){needClusterFrame=true;continue}
        const t=Math.min(1,(nowMs-g.t0)/g.dur);
        if(t>=1){glideMap.delete(p.key);p.scale=1;p.alpha=1;p.lblAlpha=1;p.visLat=p.lat;p.visLon=p.lon;continue}
        needClusterFrame=true;
        const e=1-Math.pow(1-t,3);
        p.visLat=g.fromLat+(p.lat-g.fromLat)*e;
        p.visLon=g.fromLon+(p.lon-g.fromLon)*e;
        if(g.pulse)p.scale=1+Math.sin(t*Math.PI)*0.09;
        else{p.scale=0.85+0.15*e;p.lblAlpha=Math.max(0,(t-0.3)/0.7)}
      }
    }
    drawMap._lastK=effK;
    renderMapCanvas();
    if(showArcs)renderArcFlows(moving);
    if(needClusterFrame&&!mapAnimRaf&&!clusterAnimRaf){
      clusterAnimRaf=requestAnimationFrame(()=>{clusterAnimRaf=0;drawMap(false,false)});
    }
    return;
  }

  clusters.sort((a,b)=>b.people.size-a.people.size);
  pins=clusters;
  const keyToPin=new Map();
  for(let k=0;k<pins.length;k++){
    const p=pins[k];
    if(p.photos.length>1)p.photos.sort((a,b)=>!!N[a].pub-!!N[b].pub||N[a].g-N[b].g);
    p.places.forEach(g=>keyToPin.set(g.key,k));
  }

  // Migration arcs between clustered pins
  pinArcs=[];
  if(showArcs&&rawEdges.length){
    const edgeMap=new Map();
    for(let ei=0;ei<rawEdges.length;ei++){
      const re=rawEdges[ei],toG=rawGroups[re.tg],toIdx=toG?keyToPin.get(toG.key):undefined;
      let fromIdx=re.fg!==undefined&&rawGroups[re.fg]?keyToPin.get(rawGroups[re.fg].key):undefined;
      if(fromIdx===undefined||toIdx===undefined||fromIdx===toIdx)continue;
      const key=fromIdx+'>'+toIdx;
      let cur=edgeMap.get(key);
      if(!cur){cur={f:fromIdx,t:toIdx,cnt:0};edgeMap.set(key,cur)}
      cur.cnt+=re.cnt;
    }
    pinArcs=[...edgeMap.values()].sort((a,b)=>a.cnt-b.cnt);
  }

  // Smooth split/merge & Play touchdown animations
  const nowMs=performance.now();
  if(sig!==prevClusterSig)for(let i=0;i<pins.length;i++)pins[i]._titleLang='';
  const zoomChanged=Math.abs((drawMap._lastK??effK)-effK)>0.05;
  drawMap._lastK=effK;
  if(!REDUCED()&&!zoomChanged&&tlActive&&prevClusterSig){
    const incomingTargets=new Set();
    if(showArcs){
      for(let i=0;i<pinArcs.length;i++){
        const a=pinArcs[i],ak=pins[a.f].key+'>'+pins[a.t].key;
        if(!prevArcKeys.has(ak))incomingTargets.add(a.t);
      }
    }
    const prevByKey=new Map(prevPinsSnap.map(op=>[op.key,op]));
    for(let idx=0;idx<pins.length;idx++){
      const p=pins[idx],prev=prevByKey.get(p.key);
      if(!prev){
        const delay=incomingTargets.has(idx)?360:0;
        glideMap.set(p.key,{fromLat:p.lat,fromLon:p.lon,t0:nowMs+delay,dur:380,popIn:true});
        popRipples.push({lat:p.lat,lon:p.lon,r:p.r,t0:nowMs+delay,dur:520});
      }else if(p.people.size>prev.cnt){
        const delay=incomingTargets.has(idx)?360:0;
        glideMap.set(p.key,{fromLat:p.lat,fromLon:p.lon,t0:nowMs+delay,dur:260,pulse:true});
      }
    }
  }else if(prevClusterSig&&sig!==prevClusterSig&&!REDUCED()&&zoomChanged){
    for(let i=0;i<pins.length;i++){
      const p=pins[i],prev=prevPlaceGeo.get(p.places[0].key);
      if(prev&&!glideMap.has(p.key)){
        const dPx=Math.hypot((prev.lon-p.lon)*KX*M.k,(prev.lat-p.lat)*M.k);
        if(dPx>4){
          const wasBigger=prev.size>p.places.length;
          glideMap.set(p.key,{fromLat:prev.lat,fromLon:prev.lon,t0:nowMs,dur:wasBigger?260:220,pulse:!wasBigger&&dPx>12});
        }
      }
    }
    for(let i=0;i<prevPinsSnap.length;i++){
      const op=prevPinsSnap[i],tIdx=keyToPin.get(op.firstPlaceKey);
      if(tIdx===undefined)continue;
      const np=pins[tIdx];
      const dPx=Math.hypot((op.lon-np.lon)*KX*M.k,(op.lat-np.lat)*M.k);
      if(np.places.length>op.size&&dPx>4){
        mergeGhosts.push({fromLat:op.lat,fromLon:op.lon,toLat:np.lat,toLon:np.lon,r:op.r,t0:nowMs,dur:240});
        if(!glideMap.has(np.key))glideMap.set(np.key,{fromLat:np.lat,fromLon:np.lon,t0:nowMs,dur:220,pulse:true});
      }
    }
  }

  let needClusterFrame=false;
  for(let i=0;i<pins.length;i++){
    const p=pins[i];
    p.scale=1;p.alpha=1;p.lblAlpha=1;p.visLat=p.lat;p.visLon=p.lon;
    const g=glideMap.get(p.key);
    if(!g)continue;
    if(nowMs<g.t0){
      needClusterFrame=true;
      if(g.popIn){p.scale=0.01;p.alpha=0;p.lblAlpha=0}
      continue;
    }
    const t=Math.min(1,(nowMs-g.t0)/g.dur);
    if(t>=1){glideMap.delete(p.key);continue}
    needClusterFrame=true;
    const e=1-Math.pow(1-t,3);
    p.visLat=g.fromLat+(p.lat-g.fromLat)*e;
    p.visLon=g.fromLon+(p.lon-g.fromLon)*e;
    p.x=cx0+(p.visLon-M.lon)*KX*M.k;p.y=H/2-(p.visLat-M.lat)*M.k;
    if(g.popIn){
      const c1=1.9,c3=c1+1,eb=1+c3*Math.pow(t-1,3)+c1*Math.pow(t-1,2);
      p.scale=0.35+0.65*eb;p.alpha=Math.min(1,t*2.4);p.lblAlpha=Math.max(0,(t-0.25)/0.75);
    }else if(g.pulse){
      p.scale=1+Math.sin(t*Math.PI)*0.09;
    }else{
      p.scale=0.85+0.15*e;p.lblAlpha=Math.max(0,(t-0.3)/0.7);
    }
  }
  prevClusterSig=sig;
  prevPlaceGeo=new Map();
  prevPinsSnap=pins.map(p=>{
    for(let j=0;j<p.places.length;j++)prevPlaceGeo.set(p.places[j].key,{lat:p.visLat,lon:p.visLon,size:p.places.length});
    return {key:p.key,firstPlaceKey:p.places[0].key,lat:p.visLat,lon:p.visLon,size:p.places.length,r:p.r,cnt:p.people.size};
  });

  renderMapCanvas();
  renderArcFlows(moving);
  if(needClusterFrame&&!mapAnimRaf&&!clusterAnimRaf){
    clusterAnimRaf=requestAnimationFrame(()=>{clusterAnimRaf=0;drawMap(false,false)});
  }

  if(!moving||drawMap._uiKey!==uiKey){
    drawMap._uiKey=uiKey;
    renderMapOpts(mapped);
    const {hi,start,step}=mapYearBounds();
    const cur=tlActive&&mapMaxYr!==null?Math.max(start,Math.min(hi,mapMaxYr)):hi;
    if($('mt-scrub')){$('mt-scrub').min=String(start);$('mt-scrub').max=String(hi);$('mt-scrub').step='1';$('mt-scrub').value=String(cur)}
    if($('mt-yr'))$('mt-yr').textContent=String(cur);
    if($('mt-x'))$('mt-x').hidden=!tlActive;
    _renderTlTicks(start,hi);
    syncPlacePanel();
    const pTxt=`${mapped.toLocaleString()} ${tr('people','personas')} · ${placeCount} ${lang==='es'?(placeCount===1?'lugar':'lugares'):(placeCount===1?'place':'places')}`;
    const brSuffix=mapBranch==='one'&&onlyId?` · ${first(onlyId)}`:'';
    $('mapnote').textContent=tlActive?`${tr('Through','Hasta')} ${cur} · ${pTxt}`:(pTxt+brSuffix);
  }
}
const mappedIds=ids.filter(i=>N[i].ll);
let mapRaf=0;
function schedMap(){if(!mapRaf)mapRaf=requestAnimationFrame(()=>{mapRaf=0;drawMap(true,false);schedUrlSync()})}
function zoomMap(f,cx=mapCenterX(),cy=innerHeight/2,animate=false){
  const m=$('map-cv')||$('map'),H=m.clientHeight||innerHeight,cx0=mapCenterX();
  const k=Math.max(mapMinK(),Math.min(120000,M.k*f));
  const lon=M.lon+(cx-cx0)/(KX*M.k),lat=M.lat-(cy-H/2)/M.k;
  const target=clampMap({k,lon:lon-(cx-cx0)/(KX*k),lat:lat+(cy-H/2)/k});
  if(animate)animateMapTo(target,220);else{stopMapAnim();M=target;schedMap()}
}
gestures($('map-cv'),(dx,dy)=>{M=clampMap({lon:M.lon-dx/(KX*M.k),lat:M.lat+dy/M.k,k:M.k});schedMap()},(f,cx,cy)=>zoomMap(f,cx,cy,false),()=>{stopMapAnim();hideMapHover()},e=>{
  const k=hitMapPin(e.clientX,e.clientY);
  if(k>=0)pinList(k);
});
$('map-cv').addEventListener('dblclick',e=>{if(hitMapPin(e.clientX,e.clientY)>=0)return;zoomMap(2.1,e.clientX,e.clientY,true)});
$('map-cv').addEventListener('pointermove',e=>{
  if(e.pointerType!=='mouse'||$('map-cv').classList.contains('panning'))return;
  const k=hitMapPin(e.clientX,e.clientY);
  $('map-cv').classList.toggle('hover',k>=0);
  if(k>=0)showMapHover(k);else hideMapHover();
});
$('map-cv').addEventListener('pointerleave',()=>{$('map-cv').classList.remove('hover');hideMapHover()});

let _recActive=false,_recObj=null,_recChunks=[];
function stopMapRecord(){
  if(!_recActive)return;
  _recActive=false;
  if($('mt-rec')){$('mt-rec').classList.remove('rec');$('mt-rec').title=tr('Record & download video','Grabar y descargar video')}
  if(_recObj&&_recObj.state!=='inactive'){try{_recObj.stop()}catch{}}
  _recObj=null;
}
function toggleMapRecord(){
  if(_recActive){stopMapRecord();stopTimeLapse(false);return}
  const cv=$('map-cv');
  if(!cv||typeof cv.captureStream!=='function'||typeof MediaRecorder==='undefined'){
    showMapToast(tr('Video recording is not supported in this browser','La grabación no es compatible con este navegador'));
    return;
  }
  const mime=['video/webm;codecs=vp9','video/webm;codecs=vp8','video/webm'].find(m=>MediaRecorder.isTypeSupported(m))||'';
  try{
    const stream=cv.captureStream(30);
    _recChunks=[];
    _recObj=mime?new MediaRecorder(stream,{mimeType:mime,videoBitsPerSecond:4000000}):new MediaRecorder(stream);
    _recObj.ondataavailable=e=>{if(e.data&&e.data.size)_recChunks.push(e.data)};
    _recObj.onstop=()=>{
      const blob=new Blob(_recChunks,{type:mime||'video/webm'});
      if(blob.size){
        const a=document.createElement('a');
        const {start,hi}=mapYearBounds();
        a.href=URL.createObjectURL(blob);
        a.download=`family-map-${start}-${hi}.webm`;
        document.body.appendChild(a);a.click();a.remove();
        setTimeout(()=>URL.revokeObjectURL(a.href),5000);
        showMapToast(tr('Map video downloaded','Video del mapa descargado'));
      }
      _recChunks=[];
    };
    _recActive=true;
    if($('mt-rec')){$('mt-rec').classList.add('rec');$('mt-rec').title=tr('Stop recording & download','Detener y descargar')}
    _recObj.start(250);
    showMapToast(tr('Recording map playback…','Grabando reproducción del mapa…'));
    playTimeLapse();
  }catch{
    _recActive=false;
    showMapToast(tr('Could not start video recording','No se pudo iniciar la grabación'));
  }
}
function stopTimeLapse(restore=false){
  if(tlTimer){clearInterval(tlTimer);tlTimer=0}
  tlPlaying=false;
  if(_recActive)stopMapRecord();
  if($('mt-play')){$('mt-play').innerHTML='&#9654;';$('mt-play').setAttribute('aria-label',tr('Play','Reproducir'))}
  if(restore){
    tlActive=false;
    document.body.classList.remove('tl-on');
    $('maptime').classList.remove('on');
    if(tlSaved){mapMinYr=tlSaved[0];mapMaxYr=tlSaved[1];tlSaved=null}
    if(tlSavedArcs!==null){showArcs=tlSavedArcs;tlSavedArcs=null}
    syncMapDock();
    if(view==='places')drawMap(false,true);
  }
}
function tlIntervalMs(hi,start,step){
  const ticks=Math.max(1,Math.ceil((hi-start)/step));
  const baseMs=Math.min(20000,Math.max(4000,ticks*320));
  return Math.max(40,Math.round(baseMs/ticks/tlSpeed));
}
function syncTlSpeed(){
  if($('mt-spd')){$('mt-spd').textContent=tlSpeed+'×';$('mt-spd').title=tr('Playback speed','Velocidad de reproducción')+' ('+tlSpeed+'×)'}
}
function startTlTimer(){
  const {hi,start,step}=mapYearBounds();
  if(tlTimer)clearInterval(tlTimer);
  tlTimer=setInterval(()=>{
    if(view!=='places'){stopTimeLapse(false);return}
    const b=mapYearBounds();
    if(mapMaxYr===null||mapMaxYr>=b.hi){stopTimeLapse(false);return}
    mapMaxYr=Math.min(b.hi,mapMaxYr+b.step);
    drawMap(false,false);
  },tlIntervalMs(hi,start,step));
}
function playTimeLapse(){
  const {hi,start}=mapYearBounds();
  if(!tlActive){
    tlSaved=[mapMinYr,mapMaxYr];
    tlSavedArcs=showArcs;
    if(!showArcs)showArcs=true;
    prevArcKeys=new Set();arcAnimMap.clear();popRipples=[];prevClusterSig='';prevPinsSnap=[];glideMap.clear();
    tlActive=true;
    document.body.classList.add('tl-on');
    $('maptime').classList.add('on');
    mapMinYr=null;
    if(mapMaxYr===null||mapMaxYr>=hi||mapMaxYr<start)mapMaxYr=start;
  }
  if(mapMaxYr===null||mapMaxYr>=hi)mapMaxYr=start;
  tlPlaying=true;
  $('mt-play').innerHTML='&#9646;&#9646;';
  $('mt-play').setAttribute('aria-label',tr('Pause','Pausar'));
  syncTlSpeed();
  syncMapDock();
  drawMap(false,false);
  startTlTimer();
}
function flyToPlace(lat,lon,name){
  $('panel').classList.remove('on');
  document.body.classList.remove('place-open');
  animateMapTo({lat,lon,k:Math.max(M.k,35)},460,()=>{
    drawMap(false,false);
    const px=pins.findIndex(p=>p.name===name||p.places.some(g=>g.name===name));
    if(px>=0)pinList(px);
  });
}
let placeTab='people',placeQ='',placeK=-1,placeMed=[],placePin=null,placeFilters='';
function syncPlacePanel(){
  const el=$('panel');
  const syncKey=`${_mapCacheKey}|${lang}|${isResearchOn()?1:0}`;
  if(!placePin||placeFilters===syncKey||!el.classList.contains('on')||!$('pl-body'))return;
  let k=-1;
  for(const g of [placePin,...placePin.places]){k=pins.findIndex(p=>p.places.some(x=>x.name===g.name));if(k>=0)break}
  if(k<0){el.classList.remove('on');document.body.classList.remove('place-open');placePin=null;syncUrl();return}
  const top=el.scrollTop,hadFocus=document.activeElement===$('pl-q');
  placeK=k;renderPinList(k);
  el.scrollTop=top;
  if(hadFocus&&$('pl-q')){$('pl-q').focus();const len=$('pl-q').value.length;$('pl-q').setSelectionRange(len,len)}
}
function _placeEvents(p){
  const names=new Set([p.name,...(p.places||[]).map(g=>g.name)]),pSet=new Set(p.ids),evs=[];
  const here=label=>Boolean(label)&&names.has(label);
  const yrCut=tlActive?mapMaxYr:null;
  ids.forEach(i=>{
    const n=N[i];if(!n||n.u13)return;
    if(pSet.has(i)&&(n.b||n.bp)&&(yrCut===null||!n.b||n.b<=yrCut))evs.push({y:n.b||9999,dt:n.bd||n.bt||'',kind:tr('Born','Nacimiento'),i,detail:n.bp||p.name});
    if(n.ev)n.ev.forEach(([y,ft,dt,loc,orig,,epl,,fpl,meta])=>{
      if(n.lv&&ft!=='Migration')return;
      if(yrCut!==null&&y&&y>yrCut)return;
      if(here(epl)||here(fpl)){
        const lbl=ft==='Marriage'?tr('Married','Matrimonio'):(ft==='Migration'||ft==='Arrival')?(here(epl)&&!here(fpl)?tr('Arrived','Llegada'):tr('Moved','Migración')):ft==='Naturalization'?tr('Naturalized','Naturalización'):ft==='Residence'?tr('Residence','Residencia'):ft==='Military'?tr('Military','Militar'):ft;
        evs.push({y:y||9999,dt:dt||(y?String(y):''),kind:lbl,i,detail:[orig,loc].filter(Boolean).join(' → '),meta:meta||null});
      }
    });
    if(!n.lv&&n.dp&&here(n.dpl)&&(yrCut===null||!n.d||n.d<=yrCut))evs.push({y:n.d||9999,dt:n.dd||n.dt||'',kind:tr('Died','Fallecimiento'),i,detail:n.dp});
    if(!n.lv&&n.bur&&here(n.bpl)&&(yrCut===null||!n.d||n.d<=yrCut))evs.push({y:n.d||9999,dt:n.dd||n.dt||'',kind:tr('Buried','Sepultura'),i,detail:n.bur});
  });
  evs.sort((a,b)=>a.y-b.y);
  return evs;
}
function renderPinBody(p,l,evs,pinStories){
  const q=fold(placeQ).trim();
  const box=$('pl-body');if(!box)return;
  if(placeTab==='events'){
    const f=q?evs.filter(e=>fold(dispName(e.i)+' '+e.kind+' '+e.dt+' '+e.detail).includes(q)):evs;
    box.innerHTML=f.length?f.slice(0,180).map(e=>ppRow(e.i,{cls:'pl-ev',sub:esc(e.detail)+(e.meta?(' '+migTag(e.meta)):''),right:`${esc(e.kind)} <b>${esc(e.dt||(e.y<9999?String(e.y):'—'))}</b>`})).join('')+(f.length>180?`<p class="mut sm">+${f.length-180} ${tr('more','más')}</p>`:''):`<p class="mut sm">${tr('No matching events.','No hay eventos que coincidan.')}</p>`;
  }else if(placeTab==='stories'){
    box.innerHTML=pinStories&&pinStories.length?`<div class="pstory-list">`+pinStories.map(ch=>`<button type="button" class="pstory-card" data-stch="${esc(ch.id)}"><div><b>${esc(locTxt(ch.title))}</b>${ch.subtitle||ch.years?`<small>${esc(ch.years||locTxt(ch.subtitle))}</small>`:''}</div><span>${tr('Read','Leer')} &rarr;</span></button>`).join('')+'</div>':`<p class="mut sm">${tr('No stories linked to this place.','No hay historias vinculadas a este lugar.')}</p>`;
  }else if(placeTab==='records'){
    box.innerHTML=placeMed.length?placeMed.map((m,idx)=>{
      const mt=medTitle(m.t,m.te);
      const ann=ANNOT[m.u]?`<span class="doc-ann">${tr('Annotated','Anotado')}</span>`:'';
      return `<button type="button" class="doc-row" data-lb="pl:${idx}"><img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span class="doc-row-b"><span class="doc-row-t">${esc(mt)}</span><span class="doc-row-m"><span>${esc(dispName(m.i))}</span>${ann}</span></span></button>`;
    }).join(''):`<p class="mut sm">${tr('No archive records linked here.','No hay registros de archivo aquí.')}</p>`;
  }else{
    const f=q?l.filter(i=>fold(dispName(i)+' '+(N[i].bt||'')+' '+(N[i].bp||'')).includes(q)):l;
    let html=f.length?f.slice(0,150).map(i=>per(i)).join('')+(f.length>150?`<p class="mut">${tr(`${f.length-150} more. Narrow with the filter above.`,`${f.length-150} más. Filtra arriba para reducir.`)}</p>`:''):`<p class="mut sm">${tr('No matching people.','No hay personas que coincidan.')}</p>`;
    // Honest connected places filtered to active map set
    if(!q){
      const shownSet=new Set(getMapGroups().shown);
      const pSet=new Set(p.ids),fromMap=new Map(),toMap=new Map(),childOf=new Map();
      ids.forEach(i=>{if(!shownSet.has(i)||N[i].u13)return;N[i].pa.forEach(([pa])=>{if(pSet.has(pa))(childOf.get(pa)||childOf.set(pa,[]).get(pa)).push(i)})});
      p.ids.forEach(i=>{
        const ll=N[i].ll;if(!ll)return;
        N[i].pa.forEach(([pa])=>{
          const pn=N[pa];if(!pn||!pn.ll||!shownSet.has(pa)||pSet.has(pa)||haversineKm(pn.ll,ll)<40)return;
          const c=fromMap.get(pn.pl)||{name:pn.pl,ll:pn.ll,cnt:0};c.cnt++;fromMap.set(pn.pl,c);
        });
        (childOf.get(i)||[]).forEach(ch=>{
          const cn=N[ch];if(!cn||!cn.ll||pSet.has(ch)||haversineKm(ll,cn.ll)<40)return;
          const c=toMap.get(cn.pl)||{name:cn.pl,ll:cn.ll,cnt:0};c.cnt++;toMap.set(cn.pl,c);
        });
      });
      const topFrom=[...fromMap.values()].sort((a,b)=>b.cnt-a.cnt).slice(0,5);
      const topTo=[...toMap.values()].sort((a,b)=>b.cnt-a.cnt).slice(0,5);
      if(topFrom.length||topTo.length){
        html+='<div class="pconn">';
        if(topFrom.length)html+=`<div class="pconn-h">${tr('Birthplaces of parents','Lugar de nacimiento de padres')}</div><div>${topFrom.map(c=>`<button class="chip" data-fly="${c.ll[0]},${c.ll[1]}|${esc(c.name)}">&#8592; ${esc(_locGeoName(c.name))} (${c.cnt})</button>`).join('')}</div>`;
        if(topTo.length)html+=`<div class="pconn-h" style="${topFrom.length?'margin-top:8px':''}">${tr('Where children were born','Dónde nacieron sus hijos')}</div><div>${topTo.map(c=>`<button class="chip" data-fly="${c.ll[0]},${c.ll[1]}|${esc(c.name)}">&#8594; ${esc(_locGeoName(c.name))} (${c.cnt})</button>`).join('')}</div>`;
        html+='</div>';
      }
    }
    box.innerHTML=html;
  }
}
function hideMapToast(){const mt=$('map-toast');if(mt)mt.hidden=true}
function showMapToast(msg){const mt=$('map-toast');if(!mt)return;mt.innerHTML=`<span>${esc(msg)}</span><button type="button" id="map-toast-x" aria-label="${tr('Dismiss','Cerrar')}">&times;</button>`;mt.hidden=false}
function renderPinList(k,p=pins[k]){
  hideMapHover();hideMapToast();
  if(!p)return;
  placePin=p;placeFilters=`${_mapCacheKey}|${lang}|${isResearchOn()?1:0}`;
  const byBirth=(a,b)=>(N[a].b||9999)-(N[b].b||9999),born=[...p.ids].sort(byBirth),l=[...(p.people||p.ids)].sort(byBirth),el=$('panel');
  const filtered=mapBranch!=='all'||mapMinYr!==null||mapMaxYr!==null||mapEndpoints||tlActive;
  const evs=filtered?_placeEvents(p).filter(e=>l.includes(e.i)):_placeEvents(p);
  if(k!==placeK){placeK=k;placeQ='';placeTab=(l.length===0&&evs.length>0)?'events':'people'}
  sel=null;
  const wasOpen=el.classList.contains('on');
  const allYrs=[...born.map(i=>N[i].b),...evs.map(e=>e.y<9999?e.y:0)].filter(Boolean);
  const span=allYrs.length?(Math.min(...allYrs)===Math.max(...allYrs)?String(Math.min(...allYrs)):`${Math.min(...allYrs)}–${Math.max(...allYrs)}`):'';
  const flag=clusterFlag(p);
  const title=clusterTitle(p);

  // Collect archive records from ALL connected deceased people (not just born here!)
  const seenU=new Set();placeMed=[];
  l.forEach(i=>{const n=N[i];if(!n||n.lv||n.u13)return;(n.med||[]).forEach(m=>{if(m.k!=='photo'&&!seenU.has(m.u)&&placeMed.length<20){seenU.add(m.u);placeMed.push({...m,i})}})});
  const pinStories=_pinStoryChapters(p);

  // Compact horizontal deceased face strip
  const facesHtml=p.photos.length?`<div class="pfaces-sm">${p.photos.slice(0,10).map(i=>`<button type="button" class="pface-sm" data-go="${esc(i)}" title="${esc(dispName(i))}" aria-label="${esc(dispName(i))}"><img src="${esc(th(N[i].img))}" alt="" loading="lazy" decoding="async"><span>${esc(first(i))}</span></button>`).join('')}</div>`:'';

  // Cluster sub-place chips + Zoom in right under header
  const subHtml=p.places.length>1?`<div class="pl-subchips">${p.places.slice(0,8).map(g=>`<button type="button" class="chip" data-fly="${g.ll[0]},${g.ll[1]}|${esc(g.name)}">${esc(_locGeoName(g.name))} (${g.people.size})</button>`).join('')}${p.places.length>8?`<span class="sm mut">+${p.places.length-8}</span>`:''}<button type="button" class="act" data-zpin="${k}">${tr('Zoom in','Acercar')}</button></div>`:'';

  // PR #115 Research clues card — ONLY when global Research clues is On, separating Axis A (4-tier) vs Axis B!
  let rcueHtml='';
  if(isResearchOn()){
    const cA={open:0,prog:0,blk:0,exh:0};
    let rqAxisB=0,pubCnt=0,firstLeadId=null;
    l.forEach(i=>{
      const n=N[i];if(!n||n.lv||n.u13)return;
      if(n.pub){pubCnt++;return}
      const r=RQ[i];
      if(r&&r.ax==='b')rqAxisB++;
      if((n.pa||[]).length<2){
        const gk=gapKindOf(i);
        cA[gk]=(cA[gk]||0)+1;
        if(!firstLeadId&&(gk==='prog'||gk==='blk'||gk==='exh'))firstLeadId=i;
      }
    });
    const totA=cA.open+cA.prog+cA.blk+cA.exh;
    if(totA||rqAxisB||pubCnt){
      const lines=[];
      if(cA.prog)lines.push(tr(`${cA.prog} in progress`,`${cA.prog} en curso`));
      if(cA.blk)lines.push(tr(`${cA.blk} blocked`,`${cA.blk} bloqueada${cA.blk===1?'':'s'}`));
      if(cA.exh)lines.push(tr(`${cA.exh} exhausted`,`${cA.exh} agotada${cA.exh===1?'':'s'}`));
      if(cA.open)lines.push(tr(`${cA.open} not researched`,`${cA.open} sin investigar`));
      if(rqAxisB)lines.push(tr(`${rqAxisB} life & records note${rqAxisB===1?'':'s'}`,`${rqAxisB} nota${rqAxisB===1?'':'s'} de vida y registros`));
      if(pubCnt)lines.push(tr(`${pubCnt} from unverified online trees`,`${pubCnt} de árboles en línea sin verificar`));
      const topGk=cA.prog?'prog':(cA.blk?'blk':(cA.open?'open':(cA.exh?'exh':'open')));
      const targetId=firstLeadId||l.find(i=>N[i]&&!N[i].lv&&!N[i].u13)||'';
      rcueHtml=`<div class="rcue-card ${totA?topGk:'axisb'}"><div class="rcue-top"><span class="rcue-badge">${totA?gapBadgeHtml(topGk,tr(' · Parent research',' · Investigación de padres')):gapBadgeHtml('prog',tr(' · Life & records',' · Vida y registros'))}</span>${targetId?`<button type="button" class="rcue-link" data-contrib="${esc(targetId)}">${tr('Share a clue or photo →','Compartir pista o foto →')}</button>`:''}</div><div class="sm">${esc(lines.join(' · '))}</div></div>`;
    }
  }

  const tabs=[
    ['people',`${tr('People','Personas')} (${l.length})`],
    ['events',`${tr('Events','Eventos')} (${evs.length})`],
    ...(pinStories.length?[['stories',`${tr('Stories','Historias')} (${pinStories.length})`]]:[]),
    ...(placeMed.length?[['records',`${tr('Records','Registros')} (${placeMed.length})`]]:[])
  ];
  if(!tabs.some(([tk])=>tk===placeTab))placeTab='people';

  const metaTxt=lang==='es'
    ?`${born.length} nacimiento${born.length===1?'':'s'} · ${l.length} persona${l.length===1?'':'s'}${span?` · ${span}`:''}`
    :`${born.length} born · ${l.length} ${l.length===1?'person':'people'}${span?` · ${span}`:''}`;

  const askPlaceBtn=(askEnabled&&l.length>=2)?`<button type="button" class="pin-ask-row" data-ask-place="${esc(title)}"><span class="pin-ask-l">${TORY_ICO}<span>${tr(`Ask ${esc(askName())} about ${esc(title)}`,`Preguntar a ${esc(askName())} sobre ${esc(title)}`)}</span></span><span aria-hidden="true">&rarr;</span></button>`:'';

  el.innerHTML=`<div${wasOpen?' class="panel-inner"':''}><div class="bar"><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${esc(title)}</span></button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div><h2>${flag?flag+' ':''}${esc(title)}</h2><div class="mut">${esc(metaTxt)}</div>`+
  subHtml+askPlaceBtn+rcueHtml+facesHtml+
  `<div class="ptabs" role="tablist">${tabs.map(([tk,tl])=>`<button type="button" role="tab" aria-selected="${placeTab===tk}" data-plt="${tk}" class="${placeTab===tk?'on':''}">${esc(tl)}</button>`).join('')}</div>`+
  `${(placeTab==='people'||placeTab==='events')?`<input class="pl-filter" id="pl-q" value="${esc(placeQ)}" placeholder="${tr('Filter by name, year, or event…','Filtrar por nombre, año o evento…')}" autocomplete="off">`:''}<div id="pl-body"></div></div>`;
  renderPinBody(p,l,evs,pinStories);
  const inp=$('pl-q');
  if(inp)inp.addEventListener('input',()=>{placeQ=inp.value;renderPinBody(p,l,evs,pinStories)});
  el.classList.add('on');
  document.body.classList.add('place-open');
  el.scrollTop=0;el.setAttribute('aria-label',title);
}
function pinList(k){
  const p=pins[k];if(!p)return;
  if(innerWidth>860){
    const visRight=Math.max(300,(($('map-cv')||$('map')).clientWidth||innerWidth)-Math.min(500,innerWidth-20)-22);
    if(p.x>visRight-36){
      const shiftPx=p.x-(visRight-84);
      animateMapTo({lon:M.lon+shiftPx/(KX*M.k),lat:M.lat,k:M.k},300);
    }
  }
  go('places',null,{place:p.name});
}

/* ---------- personalized fun facts ---------- */
let ffIdx=0,ffAll=false,ffList=[];
const BROAD_PL=new Set(['Italy','Switzerland','Germany','United States','New York','Venezuela','Netherlands','France','England','United Kingdom','Scotland','Wales','Northern Ireland','Ireland','Spain','Canada','Mexico','Portugal','Poland','Prussia','Bavaria','Hesse','Saxony','California','Texas','Florida','Illinois','New Jersey','Massachusetts',...(C.broadPlaces||[])]);
function haversineKm(a,b){
  const R=6371,toR=x=>x*Math.PI/180,dLat=toR(b[0]-a[0]),dLon=toR(b[1]-a[1]);
  const s=Math.sin(dLat/2)**2+Math.cos(toR(a[0]))*Math.cos(toR(b[0]))*Math.sin(dLon/2)**2;
  return 2*R*Math.asin(Math.sqrt(s));
}
const HIST_MARKS=[
  [1769,'the steam engine','la máquina de vapor'],
  [1844,'the telegraph','el telégrafo'],
  [1876,'the telephone','el teléfono'],
  [1879,'the electric lightbulb','la bombilla eléctrica'],
  [1903,'the first airplane flight','el primer vuelo en avión'],
  [1920,'commercial radio','la radio comercial'],
  [1928,'penicillin','la penicilina'],
  [1939,'television','la televisión'],
  [1961,'human spaceflight','los vuelos espaciales'],
  [1969,'the Moon landing','la llegada a la Luna'],
  [1991,'the World Wide Web','la Web'],
  [2007,'the smartphone era','la era del teléfono inteligente']
];
const MON_EN=['','January','February','March','April','May','June','July','August','September','October','November','December'];
const MON_ES=['','enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];
function histSpan(b,d){
  if(!b||!d||d-b<40)return '';
  const firstAfter=HIST_MARKS.find(([y])=>y>b&&y<d-10);
  const lastBefore=[...HIST_MARKS].reverse().find(([y])=>y<d&&y>b+15);
  if(!firstAfter||!lastBefore||firstAfter[0]>=lastBefore[0])return '';
  return lang==='es'
    ?`nació antes de ${firstAfter[2]} (${firstAfter[0]}) y vivió hasta después de ${lastBefore[2]} (${lastBefore[0]})`
    :`born before ${firstAfter[1]} (${firstAfter[0]}) and lived past ${lastBefore[1]} (${lastBefore[0]})`;
}
function _analyzeLine(anchorId,ancMap){
  const allIds=[...ancMap.keys()];
  const ancList=[...ancMap.entries()].filter(([,d])=>d>0);
  const nonPub=allIds.filter(k=>N[k]&&!N[k].pub);
  const confWalk=new Set([anchorId]),confQ=[anchorId];
  for(let h=0;h<confQ.length;h++)for(const [p,st] of N[confQ[h]].pa||[])if(st==='confirmed'&&!confWalk.has(p)){confWalk.add(p);confQ.push(p)}

  // Longest-lived deceased ancestor
  const longLived=allIds.map(i=>[i,calcAge(N[i],N[i].dd||N[i].dt,N[i].d)])
    .filter(([i,a])=>i!==anchorId&&N[i]&&!N[i].lv&&!N[i].pub&&a&&a.y>=65&&a.y<=112)
    .sort((a,b)=>b[1].y-a[1].y||(b[1].exact-a[1].exact))[0]||null;

  // Name chameleon (3+ recorded aliases)
  const chameleon=ancList.map(([i])=>i)
    .filter(i=>N[i]&&!N[i].lv&&!N[i].pub&&N[i].on&&N[i].on.length>=3)
    .sort((a,b)=>N[b].on.length-N[a].on.length||((ancMap.get(a)||99)-(ancMap.get(b)||99)))[0]||null;

  // Documented migrations & arrivals (deceased ancestors; exclude inferred from exact-age claims)
  const journeys=[];
  const seenJ=new Set();
  for(const i of allIds){
    const n=N[i];
    if(!n||n.lv||!n.ev)continue;
    for(const [y,ft,dt,loc,orig,,,,,meta] of n.ev){
      if(!y||(ft!=='Migration'&&ft!=='Arrival'))continue;
      if(meta&&meta.st==='inferred')continue;
      const key=`${i}|${y}|${ft}`;
      if(seenJ.has(key))continue;
      seenJ.add(key);
      journeys.push([y,i,dt||'',loc||'',orig||'',ft]);
    }
  }
  journeys.sort((a,b)=>a[0]-b[0]);
  const youngMigs=journeys.map(([y,i,dt,loc,orig])=>{
    const a=calcAge(N[i],dt||String(y),y);
    return a&&a.y>=5&&a.y<=25?[a.y,a.exact,y,i,loc,orig]:null;
  }).filter(Boolean).sort((a,b)=>a[0]-b[0]||a[2]-b[2]);

  // Largest documented family (6+ children)
  const bigFams=allIds.map(i=>[i,(kids[i]||[]).length])
    .filter(([i,c])=>N[i]&&!N[i].lv&&!N[i].pub&&c>=6)
    .sort((a,b)=>b[1]-a[1]||((ancMap.get(a[0])||99)-(ancMap.get(b[0])||99)));

  // Unbroken hometown dynasty (consecutive non-public generations in same town)
  const stMemo=new Map();
  const townStreak=(id,tw)=>{
    const k=id+'|'+tw;if(stMemo.has(k))return stMemo.get(k);
    let best=1;
    for(const [p] of N[id].pa||[])if(N[p]&&!N[p].pub&&N[p].pl===tw)best=Math.max(best,1+townStreak(p,tw));
    stMemo.set(k,best);return best;
  };
  let bestDyn={len:0,town:'',id:null};
  for(const i of allIds){
    const n=N[i];if(!n||n.pub||!n.pl||BROAD_PL.has(n.pl))continue;
    const s=townStreak(i,n.pl);
    if(s>bestDyn.len||(s===bestDyn.len&&bestDyn.id&&(ancMap.get(i)||99)<(ancMap.get(bestDyn.id)||99)))bestDyn={len:s,town:n.pl,id:i};
  }

  // Careers, military, news, and earliest confirmed ancestor
  const carAnc=allIds.filter(i=>N[i]&&careerProfile(N[i]).roles.length);
  const milAnc=carAnc.filter(i=>(N[i].cr||[]).some(c=>MIL_CAREER_RX.test(`${c.role||''} ${c.org||''}`)));
  const newsAnc=allIds.filter(i=>N[i]&&N[i].nw&&N[i].nw.length);
  const oldestConf=confQ.filter(i=>i!==anchorId&&N[i]&&!N[i].pub&&!N[i].lv&&N[i].b&&N[i].b>=1550).sort((a,b)=>N[a].b-N[b].b)[0]||null;

  return {allIds,ancList,nonPub,confWalk,confQ,longLived,chameleon,journeys,youngMigs,bigFams,bestDyn,carAnc,milAnc,newsAnc,oldestConf};
}
const _stLookupCache=new Map();
