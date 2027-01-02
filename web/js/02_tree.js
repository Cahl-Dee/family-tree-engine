function renderLegend(animate){
  const el=$('legend');
  const co=COLOR_OPTS.find(([k])=>k===colorBy)||COLOR_OPTS[0];
  const lbl=tr(co[1],co[2]);
  const hd=`<div class="leg-hd"><button class="leg-btn" id="leg-cb-btn" type="button" aria-haspopup="listbox" aria-expanded="false" aria-controls="leg-menu" title="${esc(tr('Color by','Colorear por'))}"><span class="leg-k">${esc(tr('Color','Color'))}</span><span class="leg-v">${esc(lbl)}</span><span class="chev">&#9662;</span></button><div class="leg-menu" id="leg-menu" role="listbox" aria-label="${esc(tr('Color by','Colorear por'))}">${COLOR_OPTS.map(([k,,,fen,fes])=>`<button type="button" role="option" aria-selected="${colorBy===k}" data-cb="${k}" class="${colorBy===k?'on':''}"><span>${esc(tr(fen,fes))}</span><span class="leg-chk" aria-hidden="true">&#10003;</span></button>`).join('')}</div></div>`;
  const rowBtn=(k,swCol,label,cnt)=>{
    const on=legFilter===k,dim=Boolean(legFilter&&!on);
    return `<button type="button" class="leg-f${on?' on':''}${dim?' dim':''}" data-lf="${esc(k)}" aria-pressed="${on}"><i class="leg-sw" style="background:${swCol}"></i><span>${label}</span>${cnt!==undefined?`<span class="leg-cnt">${cnt}</span>`:''}</button>`;
  };
  const gapCounts=()=>{
    const c={open:0,prog:0,blk:0,exh:0};
    const list=layout==='tree'?pedCards:fanCells;
    for(let i=0;i<list.length;i++){const x=list[i];if(!x.gap)continue;const k=x.gapKind in c?x.gapKind:'open';c[k]++}
    return c;
  };
  const resLayerHtml=()=>{
    if(!isResearchOn())return '';
    const {open,prog,blk,exh}=gapCounts();
    if(!open&&!prog&&!blk&&!exh)return '';
    const rbtn=(k,cls,lbl,cnt)=>{
      const on=legFilter===k,dim=Boolean(legFilter&&!on);
      return `<button type="button" class="leg-f${on?' on':''}${dim?' dim':''}" data-lf="${k}" aria-pressed="${on}"><i class="leg-sw ${cls}">${GAP_SVG[cls]||''}</i><span>${esc(lbl)}</span><span class="leg-cnt">${cnt}</span></button>`;
    };
    let rows='';
    if(open)rows+=rbtn('__gap_open','open',tr('Not researched','Sin investigar'),open);
    if(prog)rows+=rbtn('__gap_prog','prog',tr('In progress','En curso'),prog);
    if(blk)rows+=rbtn('__gap_blk','blk',tr('Blocked','Bloqueado'),blk);
    if(exh)rows+=rbtn('__gap_exh','exh',tr('Exhausted','Agotado'),exh);
    return `<div class="leg-sep"><div class="leg-sep-hd">${esc(tr('Parent research','Investigación de padres'))}</div><div class="leg-items">${rows}</div></div>`;
  };
  const setLeg=(body,rightAct='')=>{
    const left=legFilter
      ?`<button type="button" data-lf="">${esc(tr('Show all','Ver todos'))}</button>`
      :`<span class="mut">${esc(tr('Tap to filter','Toca para filtrar'))}</span>`;
    const foot=`<div class="leg-foot">${left}${rightAct}</div>`;
    el.innerHTML=hd+`<div class="leg-items">${body}</div>`+resLayerHtml()+foot;
    if(animate&&!REDUCED()){const it=el.querySelector('.leg-items');if(it){it.classList.remove('leg-swap');void it.offsetWidth;it.classList.add('leg-swap')}}
  };
  if(colorBy==='confidence'){
    const defs=[
      ['confirmed','var(--st-conf)',tr('Confirmed by records','Confirmado con registros')],
      ['probable','var(--st-prob)',tr('Probable link','Vínculo probable')],
      ['public','var(--st-pub)',tr('Unverified online tree','Árbol en línea sin verificar')],
      ['unproven','var(--st-unp)',tr('Unproven','Sin confirmar')]
    ];
    const rows=defs.filter(([k])=>visLeg.has(k)).map(([k,v,l])=>rowBtn(k,v,esc(l),visLeg.get(k)));
    setLeg(rows.join(''));
    return;
  }
  if(colorBy==='country'){
    const rows=[...visLeg.entries()].filter(([k])=>k!=='unk').sort((a,b)=>b[1]-a[1]).map(([k,cnt])=>{
      const [fl,en,es]=countryMeta(k);
      return rowBtn(k,countryColor(k),esc(`${fl?fl+' ':''}${tr(en,es)}`),cnt);
    });
    if(visLeg.has('unk'))rows.push(rowBtn('unk','var(--co-unk)',esc(tr('Unknown','Desconocido')),visLeg.get('unk')));
    setLeg(rows.join(''),`<button type="button" data-map="${esc(focus)}">${esc(tr('See on map →','Ver en mapa →'))}</button>`);
    return;
  }
  if(colorBy==='media'){
    const defs=[
      ['photo','var(--md-photo)','📷 '+esc(tr('Photo','Foto'))],
      ['doc','var(--md-scan)','📄 '+esc(tr('Document scan','Documento escaneado'))],
      ['grave','var(--md-grave)','🪦 '+esc(tr('Headstone','Lápida'))],
      ['cited','var(--md-rec)','📑 '+esc(tr('Cited source','Fuente citada'))],
      ['tree','var(--md-tree)',esc(tr('Tree / index only','Solo árbol / índice'))]
    ];
    const rows=defs.filter(([k])=>visLeg.has(k)).map(([k,v,l])=>rowBtn(k,v,l,visLeg.get(k)));
    setLeg(rows.join(''),`<button type="button" data-rec-jump="${esc(focus)}|${esc(legFilter||'')}">${esc(tr('Browse records →','Ver registros →'))}</button>`);
    return;
  }
  if(colorBy==='career'){
    const rows=[...visLeg.entries()].filter(([k])=>k!=='none').sort((a,b)=>b[1]-a[1]).map(([k,cnt])=>{
      const [,ico,en,es]=CAREER_MAP[k]||CAREER_MAP.other;
      return rowBtn(k,`var(--cr-${k})`,`${ico} ${esc(tr(en,es))}`,cnt);
    });
    if(visLeg.has('none'))rows.push(rowBtn('none','var(--cr-none)',esc(tr('No career recorded','Sin oficio registrado')),visLeg.get('none')));
    setLeg(rows.join(''),`<button type="button" data-flist="careers|${esc(focus)}">${esc(tr('Browse list →','Ver lista →'))}</button>`);
    return;
  }
  const items=[];
  if(focus===PARTNER&&PARTNER){
    items.push(rowBtn('4','var(--c4)',esc(tr(`${first(PARTNER)}'s family`,`Familia de ${first(PARTNER)}`)),visLeg.get('4')||0));
  }else if(N[focus]){
    const gpars=[];
    N[focus].pa.forEach(([p],a)=>N[p].pa.forEach(([g],b)=>gpars.push([g,Math.min(3,a*2+b)])));
    if(gpars.length){
      gpars.forEach(([g,c])=>{
        items.push(rowBtn(String(c),`var(--c${c})`,esc(shortName(g)),visLeg.get(String(c))||0));
      });
    }else{
      N[focus].pa.forEach(([p],a)=>{
        const c=Math.min(3,a*2);
        items.push(rowBtn(String(c),`var(--c${c})`,esc(shortName(p)),visLeg.get(String(c))||0));
      });
    }
  }
  setLeg(items.join(''));
}
const phone=()=>innerWidth<760;
const R0=62,ringW=g=>phone()?(g===1?72:g===2?86:100):g===1?78:g===2?92:118, A0=150,A1=390;

/* ---------- Canvas2D theme, portrait cache & helpers ---------- */
let _thm=null,_hatchPat=null;
function readTheme(){
  const cs=getComputedStyle(document.documentElement);
  const g=k=>cs.getPropertyValue(k).trim();
  const dark=matchMedia('(prefers-color-scheme:dark)').matches;
  _thm={dark,bg:g('--bg')||'#f8f7f2',card:g('--card')||'#fffefb',ink:g('--ink')||'#1f211d',mut:g('--mut')||'#6b6d65',
    line:g('--line')||'#1f211d1f',ac:g('--ac')||'#2e4a46',aci:g('--aci')||'#fff',land:g('--land')||'#fbfaf6',
    sea:g('--sea')||'#e3ecea',edge:g('--edge')||'#4b4a42',serif:g('--serif')||'Georgia,serif',
    sans:'system-ui,-apple-system,"Segoe UI",sans-serif',map:{}};
  for(const k of ['bg','card','ink','mut','line','ac','aci','land','sea','edge','c0','c1','c2','c3','c4',
    'st-conf','st-prob','st-pub','st-unp','co-us','co-it','co-ch','co-de','co-nl','co-fr','co-pl','co-gb',
    'co-pt','co-ve','co-at','co-be','co-es','co-mx','co-ie','co-ca','co-unk','md-photo','md-scan','md-grave','md-rec','md-tree',
    'cr-farming','cr-craft','cr-business','cr-military','cr-education','cr-healthcare','cr-stem','cr-arts','cr-other','cr-none']){
    _thm.map['var(--'+k+')']=g('--'+k)||_thm.card;
  }
  _hatchPat=null;
  return _thm;
}
const getTheme=()=>_thm||readTheme();
const colOf=v=>{const t=getTheme();return t.map[v]||v||t.card};
function getHatch(ctx){
  if(_hatchPat)return _hatchPat;
  const c=document.createElement('canvas');c.width=12;c.height=12;
  const x=c.getContext('2d');
  x.strokeStyle='rgba(180,87,47,0.34)';x.lineWidth=2.4;
  x.beginPath();x.moveTo(-2,14);x.lineTo(14,-2);x.moveTo(-2,2);x.lineTo(2,-2);x.moveTo(10,14);x.lineTo(14,10);x.stroke();
  return _hatchPat=ctx.createPattern(c,'repeat');
}
try{matchMedia('(prefers-color-scheme:dark)').addEventListener('change',()=>{readTheme();if(fanSectors.length)buildFanBase();if(view==='tree')schedPlace();if(view==='places')schedMap();paintStoryTrees()})}catch{}

const _imgCache=new Map();
function getPortrait(url,onLoad){
  if(!url)return null;
  let e=_imgCache.get(url);
  // Everyone who asked while it was loading gets told: the same face can be on several canvases
  if(e){if(e.ok)return e.img;if(e.wait&&onLoad)e.wait.add(onLoad);return null}
  const img=new Image();
  e={img,ok:false,wait:new Set(onLoad?[onLoad]:[])};
  _imgCache.set(url,e);
  img.decoding='async';
  img.onload=()=>{e.ok=true;const w=e.wait;e.wait=null;w.forEach(f=>f())};
  img.onerror=()=>{e.ok=false;e.wait=null};
  img.src=th(url);
  return null;
}
function syncCanvas(cv){
  const W=cv.clientWidth||innerWidth,H=cv.clientHeight||innerHeight;
  const dpr=Math.min(window.devicePixelRatio||1,2);
  const pw=Math.round(W*dpr),ph=Math.round(H*dpr);
  if(cv.width!==pw||cv.height!==ph){cv.width=pw;cv.height=ph}
  return {W,H,dpr};
}
function rrect(ctx,x,y,w,h,r){
  if(ctx.roundRect){ctx.beginPath();ctx.roundRect(x,y,w,h,r);return}
  ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();
}
function drawAvPh(ctx,cx,cy,r,thm){
  ctx.save();
  ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);
  ctx.fillStyle=thm.dark?'rgba(169,207,198,0.14)':'rgba(46,74,70,0.12)';ctx.fill();
  ctx.strokeStyle=thm.dark?'rgba(169,207,198,0.28)':'rgba(46,74,70,0.24)';ctx.lineWidth=1;ctx.stroke();
  ctx.clip();
  ctx.fillStyle=thm.dark?'rgba(169,207,198,0.46)':'rgba(46,74,70,0.42)';
  ctx.beginPath();ctx.arc(cx,cy-r*0.24,r*0.28,0,Math.PI*2);ctx.fill();
  ctx.fillStyle=thm.dark?'rgba(169,207,198,0.36)':'rgba(46,74,70,0.34)';
  ctx.beginPath();ctx.arc(cx,cy+r*0.86,r*0.58,Math.PI,0);ctx.fill();
  ctx.restore();
}

/* ---------- Fan & Pedigree Canvas2D state ---------- */
let fanRad=[],fanRings=[],fanCells=[],fanSectors=[],fanHub=null,fanBaseCv=null,fanBaseBox=null;
let pedGenHdrs=[],pedGroups=[],pedEdges=[],pedDots=[],pedCards=[],pedToggles=[],pedCardGrid=null,pedToggleGrid=null;
let hoverTree=null,snapT=null,snapPad={x:0,y:0,W:0,H:0},snapLayout='',settleTimer=0;
const PED_CELL=360,FAN_SEC_N=8,FAN_SEC_STEP=(A1-A0)/FAN_SEC_N;
function gridInsert(grid,item,x0,y0,x1,y1){
  const gx0=Math.floor(x0/PED_CELL),gx1=Math.floor(x1/PED_CELL),gy0=Math.floor(y0/PED_CELL),gy1=Math.floor(y1/PED_CELL);
  for(let gx=gx0;gx<=gx1;gx++)for(let gy=gy0;gy<=gy1;gy++){
    const k=gx+','+gy;let b=grid.get(k);if(!b){b=[];grid.set(k,b)}b.push(item);
  }
}
function syncTreeCanvas(){
  const cv=$('fan-cv'),stage=$('fan');
  const W=(stage&&stage.clientWidth)||innerWidth,H=(stage&&stage.clientHeight)||innerHeight;
  const padX=Math.round(W*0.08),padY=Math.round(H*0.08);
  const cw=W+2*padX,ch=H+2*padY;
  const dpr=Math.min(window.devicePixelRatio||1,2);
  const pw=Math.round(cw*dpr),ph=Math.round(ch*dpr);
  if(cv.width!==pw||cv.height!==ph){
    cv.width=pw;cv.height=ph;
    cv.style.left=-padX+'px';cv.style.top=-padY+'px';
    cv.style.width=cw+'px';cv.style.height=ch+'px';
  }
  return {W,H,padX,padY,cw,ch,dpr};
}
let _fanMeasureCtx=null,_fanMeasureKey='';
const _fanMeasureCache=new Map();
function fanTextW(str,fs,weight=500){
  if(!str)return 0;
  const sans=getTheme().sans,key=`${weight}|${fs}|${sans}`;
  if(!_fanMeasureCtx)_fanMeasureCtx=document.createElement('canvas').getContext('2d');
  if(_fanMeasureKey!==key){_fanMeasureKey=key;_fanMeasureCtx.font=`${weight} ${fs}px ${sans}`;if(_fanMeasureCache.size>6000)_fanMeasureCache.clear()}
  const ck=key+'|'+str;
  let v=_fanMeasureCache.get(ck);
  if(v===undefined){v=_fanMeasureCtx.measureText(str).width;_fanMeasureCache.set(ck,v)}
  return v;
}
function fanTextRatio(str,weight=500){return fanTextW(str,12,weight)/12}
function fanLabelLayout(name,years,r0,r1,a0,a1,id){
  const mid=(a0+a1)/2,r=(r0+r1)/2,da=(a1-a0)*Math.PI/180,high=r*da,w=r1-r0;
  const minH=gens>16?4.2:2.8;
  if(high<minH)return null;
  const clean=(id&&N[id]?cardName(id,20):name.replace(/\s*\(.*?\)/g,'').trim()),words=clean.split(/\s+/).filter(Boolean);
  if(!words.length)return null;
  const availW=Math.max(8,w-12);
  const tanHalf=da<Math.PI*0.85?Math.tan(da/2):Infinity;
  const maxLinesW=(ls,size,wt=500)=>{let mx=0;for(let i=0;i<ls.length;i++){const lw=fanTextW(ls[i],size,wt);if(lw>mx)mx=lw}return mx};
  const sizeOf=ls=>{
    let maxR=0;
    for(let i=0;i<ls.length;i++){const rw=fanTextRatio(ls[i],500);if(rw>maxR)maxR=rw}
    if(!maxR)return 0;
    const lineSpan=ls.length*1.15+.25;
    let fs=Math.min(14,availW/(maxR*1.02),high/lineSpan);
    if(tanHalf<Infinity){
      const xIn=Math.max(r0+4,r-maxR*fs*0.5);
      const innerH=2*xIn*tanHalf;
      if(innerH<high)fs=Math.min(fs,innerH/lineSpan);
    }
    return fs;
  };
  const cands=[[clean]];
  if(words.length>=2){
    const m=Math.ceil(words.length/2);
    cands.push([words.slice(0,m).join(' '),words.slice(m).join(' ')]);
    if(id&&N[id]){
      const fn=first(id),ln=last(id),pl=primaryLast(id),ff=N[id].ord==='f';
      const pair=(a,b)=>ff?[b,a]:[a,b];
      if(ln&&(fn+' '+ln)!==clean)cands.push(pair(fn,ln));
      if(pl&&pl!==ln)cands.push(pair(fn,pl));
    }else if(words.length>2){
      cands.push([words[0],words.at(-1)]);
    }
  }
  let lines=cands[0],fs=sizeOf(lines);
  for(let i=1;i<cands.length;i++){const s=sizeOf(cands[i]);if(s>fs*(i>=2?1.3:1.03)){lines=cands[i];fs=s}}
  const minFs=gens>16?3.2:2.4,minFloor=gens>16?3:2;
  if(fs<minFs)return null;
  fs=Math.floor(fs*2)/2; // floor to 0.5px steps so quantized text never exceeds container bounds
  while(fs>=minFloor&&maxLinesW(lines,fs,500)>availW)fs-=0.5;
  if(fs<minFloor)return null;
  const maxNameW=maxLinesW(lines,fs,500);
  let yrLine='',yrFs=Math.max(2,Math.floor(fs*0.74*2)/2);
  if(years){
    const yrR=fanTextRatio(years,400);
    const maxYrFs=yrR?availW/(yrR*1.02):Infinity;
    yrFs=Math.floor(Math.min(fs*0.74,maxYrFs)*2)/2;
    while(yrFs>=2&&fanTextW(years,yrFs,400)>availW)yrFs-=0.5;
    const yrW=yrFs>=2?fanTextW(years,yrFs,400):0;
    const xIn=tanHalf<Infinity?Math.max(r0+4,r-Math.max(maxNameW,yrW)*0.5):r;
    const effH=tanHalf<Infinity?Math.min(high,2*xIn*tanHalf):high;
    if(yrFs>=2&&effH>fs*(lines.length+1.3))yrLine=years;
  }
  const midRad=mid*Math.PI/180,flip=Math.cos(midRad)<0,rotRad=(flip?mid+180:mid)*Math.PI/180;
  return {lines,yrLine,fs,yrFs,maxW:availW,cx:r*Math.cos(midRad),cy:r*Math.sin(midRad),cos:Math.cos(rotRad),sin:Math.sin(rotRad)};
}
const GAP_KINDS=['open','prog','blk','exh'];
function gapStyle(gk,dark,hi){
  if(gk==='prog')return{
    fill:hi?(dark?'rgba(229,169,60,0.38)':'rgba(244,205,112,0.78)'):(dark?'rgba(229,169,60,0.18)':'rgba(250,232,182,0.62)'),
    stroke:dark?'#e5a93c':'#c58a2b',
    ink:dark?'#ffd98a':'#8a5609',
    dash:null,
  };
  if(gk==='blk')return{
    fill:hi?(dark?'rgba(116,154,230,0.42)':'rgba(165,186,218,0.78)'):(dark?'rgba(116,154,230,0.22)':'rgba(218,228,242,0.78)'),
    stroke:dark?'#7ea3e6':'#5c6f91',
    ink:dark?'#c8dcff':'#374969',
    dash:null,
  };
  if(gk==='exh')return{
    fill:hi?(dark?'rgba(96,99,93,0.92)':'rgba(198,194,184,0.94)'):(dark?'rgba(52,54,50,0.90)':'rgba(214,210,202,0.88)'),
    stroke:dark?'#737670':'#6c6e67',
    ink:dark?'#c8cac2':'#353832',
    dash:null,
  };
  return{
    fill:hi?(dark?'rgba(223,161,88,0.30)':'rgba(235,215,167,0.72)'):(dark?'rgba(223,161,88,0.14)':'rgba(235,215,167,0.38)'),
    stroke:dark?'#e8b16a':'#a8641f',
    ink:dark?'#ffd394':'#6e3f0d',
    dash:[4,3],
  };
}
function drawGapIcon(ctx,gk,r,color){
  ctx.save();
  ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineCap='round';ctx.lineJoin='round';
  const lw=Math.max(1.1,r*0.30);
  ctx.lineWidth=lw;
  if(gk==='prog'){
    ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.stroke();
    ctx.beginPath();ctx.arc(0,0,r,Math.PI*0.5,Math.PI*1.5);ctx.closePath();ctx.fill();
  }else if(gk==='blk'){
    const bw=r*1.55,bh=r*1.12,bx=-bw/2,by=-r*0.12;
    rrect(ctx,bx,by,bw,bh,Math.max(1,r*0.24));ctx.stroke();
    ctx.beginPath();ctx.arc(0,by,r*0.44,Math.PI,0);ctx.stroke();
  }else if(gk==='exh'){
    ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.stroke();
    const d=r*0.72;
    ctx.beginPath();ctx.moveTo(-d,d);ctx.lineTo(d,-d);ctx.stroke();
  }else{
    ctx.beginPath();ctx.arc(0,0,r,0,Math.PI*2);ctx.stroke();
  }
  ctx.restore();
}
function buildFanSectors(){
  fanSectors=Array.from({length:fanRad.length},()=>[]);
  for(let g=1;g<fanRings.length;g++){
    const ring=fanRings[g];
    if(!ring||!ring.length)continue;
    const secs=Array.from({length:FAN_SEC_N},()=>null);
    for(let i=0;i<ring.length;i++){
      const c=ring[i];
      const si=Math.max(0,Math.min(FAN_SEC_N-1,Math.floor((((c.a0+c.a1)*0.5)-A0)/FAN_SEC_STEP)));
      let s=secs[si];
      if(!s){s=secs[si]={bx0:Infinity,by0:Infinity,bx1:-Infinity,by1:-Infinity,fills:new Map(),strokePath:new Path2D(),hatchPath:null,gapPaths:{open:null,prog:null,blk:null,exh:null},cells:[],arcSum:0}}
      if(c.bx0<s.bx0)s.bx0=c.bx0;if(c.by0<s.by0)s.by0=c.by0;if(c.bx1>s.bx1)s.bx1=c.bx1;if(c.by1>s.by1)s.by1=c.by1;
      s.cells.push(c);
      s.arcSum+=(c.a1r-c.a0r);
      const wp=new Path2D();
      wp.arc(0,0,c.r1,c.a0r,c.a1r);
      wp.arc(0,0,c.r0,c.a1r,c.a0r,true);
      wp.closePath();
      if(c.gap){
        const gk=c.gapKind in s.gapPaths?c.gapKind:'open';
        if(!s.gapPaths[gk])s.gapPaths[gk]=new Path2D();
        s.gapPaths[gk].addPath(wp);
      }else{
        let fp=s.fills.get(c.fill);
        if(!fp){fp=new Path2D();s.fills.set(c.fill,fp)}
        fp.addPath(wp);
        if((colorBy==='career'||colorBy==='media')&&!legFilter&&c.p){
          const secKey=colorBy==='career'?(careerProfile(N[c.p]).secondary?`var(--cr-${careerProfile(N[c.p]).secondary})`:null):(mediaProfile(N[c.p]).secondary?mediaColorOf(mediaProfile(N[c.p]).secondary):null);
          if(secKey){
            const sr0=c.r1-Math.max(4,(c.r1-c.r0)*0.17);
            const sp=new Path2D();
            sp.arc(0,0,c.r1,c.a0r,c.a1r);
            sp.arc(0,0,sr0,c.a1r,c.a0r,true);
            sp.closePath();
            let sfp=s.fills.get(secKey);
            if(!sfp){sfp=new Path2D();s.fills.set(secKey,sfp)}
            sfp.addPath(sp);
          }
        }
        s.strokePath.addPath(wp);
        if(c.stCls==='unproven'){
          if(!s.hatchPath)s.hatchPath=new Path2D();
          s.hatchPath.addPath(wp);
        }
      }
    }
    const list=[];
    for(let si=0;si<FAN_SEC_N;si++){
      const s=secs[si];
      if(!s)continue;
      s.avgArcRad=s.arcSum/s.cells.length;
      list.push(s);
    }
    fanSectors[g]=list;
  }
  buildFanBase();
}
function buildFanBase(){
  // Pre-render all fan wedges (fills + strokes + hub) ONCE into a 2048px offscreen bitmap so active pan/zoom is a single <1ms drawImage!
  if(!box.w||!box.h||!fanSectors.length){fanBaseCv=null;return}
  const pad=12,bw=box.w+pad*2,bh=box.h+pad*2;
  const sc=Math.min(2048/bw,2048/bh,2);
  const cw=Math.max(1,Math.ceil(bw*sc)),ch=Math.max(1,Math.ceil(bh*sc));
  if(!fanBaseCv)fanBaseCv=document.createElement('canvas');
  fanBaseCv.width=cw;fanBaseCv.height=ch;
  const x0=box.cx-bw/2,y0=box.cy-bh/2;
  fanBaseBox={x0,y0,bw,bh,sc};
  const ctx=fanBaseCv.getContext('2d');
  const thm=getTheme();
  ctx.setTransform(sc,0,0,sc,-x0*sc,-y0*sc);
  ctx.clearRect(x0,y0,bw,bh);
  const sw=Math.min(2.0,Math.max(0.7,1.0/sc));
  for(let g=1;g<fanSectors.length;g++){
    const secs=fanSectors[g];if(!secs||!secs.length)continue;
    const midR=(fanRad[g-1]+fanRad[g])*0.5;
    for(let si=0;si<secs.length;si++){
      const s=secs[si];
      for(const [fillKey,path] of s.fills){ctx.fillStyle=colOf(fillKey);ctx.fill(path)}
      if(s.hatchPath){ctx.fillStyle=getHatch(ctx);ctx.fill(s.hatchPath)}
      if(midR*s.avgArcRad*sc>=1.4){ctx.strokeStyle=thm.bg;ctx.lineWidth=sw;ctx.stroke(s.strokePath)}
      for(let gi=0;gi<GAP_KINDS.length;gi++){
        const gk=GAP_KINDS[gi],gp=s.gapPaths[gk];
        if(!gp)continue;
        const dimG=Boolean(legFilter&&legFilter!=='__gap_'+gk),hiG=legFilter==='__gap_'+gk;
        const st=gapStyle(gk,thm.dark,hiG);
        ctx.save();if(dimG)ctx.globalAlpha=0.10;
        ctx.fillStyle=st.fill;ctx.fill(gp);
        if(st.dash)ctx.setLineDash(st.dash);
        ctx.strokeStyle=dimG?thm.line:(hiG?thm.ac:st.stroke);
        ctx.lineWidth=hiG?sw*1.7:sw*1.15;
        ctx.stroke(gp);
        ctx.restore();
      }
    }
  }
}
function wedgeBBox(r0,r1,a0,a1){
  const D2R=Math.PI/180;
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
  const add=(r,a)=>{const t=a*D2R,x=r*Math.cos(t),y=r*Math.sin(t);if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y};
  add(r0,a0);add(r0,a1);add(r1,a0);add(r1,a1);
  for(const ca of [180,270,360]){if(ca>a0&&ca<a1){add(r0,ca);add(r1,ca)}}
  return [x0,y0,x1,y1];
}
function fan(anim=true){
  const xs=[0],ys=[0],D2R=Math.PI/180;
  const rad=[R0];for(let g=1;g<=gens;g++)rad[g]=rad[g-1]+ringW(g);
  const midR=g=>(rad[g-1]+rad[g])/2;
  const grow=(r,a0,a1)=>{for(const a of [a0,(a0+a1)/2,a1]){const t=a*D2R;xs.push(r*Math.cos(t));ys.push(r*Math.sin(t))}};
  fanRad=rad;fanRings=Array.from({length:gens+1},()=>[]);fanCells=[];
  function build(i,g,seen){if(g>gens)return [];const pa=N[i].pa,wantGap=!N[i].pub&&showGapFor(i),ch=[];
    if(!pa.length&&wantGap){
      // Single combined wedge when both parents share the same missing/exhausted state
      ch.push({p:null,of:i,st:null,g,k:0,miss:2,w:1/midR(g),ch:[]});
      return ch;
    }
    const n=wantGap?Math.max(2,pa.length):pa.length;
    for(let k=0;k<n;k++){const [p,st]=pa[k]||[];
      if(!p){if(wantGap)ch.push({p:null,of:i,st:null,g,k,miss:1,w:1/midR(g),ch:[]});continue}
      if(seen.has(p))continue;
      seen.add(p);const sub=build(p,g+1,seen);seen.delete(p);
      const w=sub.length?sub.reduce((s,c)=>s+c.w,0):1/midR(g);
      ch.push({p,st,g,k,w,ch:sub})}
    return ch}
  function walk(nodes,a0,a1,slot){const tot=nodes.reduce((s,c)=>s+c.w,0);if(!tot)return;let cur=a0;
    for(const c of nodes){const b0=cur,b1=cur+(a1-a0)*(c.w/tot);cur=b1;
      const g=c.g,sl=g===1?c.k*2:g===2?slot+c.k:slot,r0=rad[g-1],r1=rad[g];
      const [bx0,by0,bx1,by1]=wedgeBBox(r0,r1,b0,b1);
      if(!c.p){
        const gk=gapKindOf(c.of);
        const capR1=r0+Math.max(20,Math.round((r1-r0)*0.36));
        const [gbx0,gby0,gbx1,gby1]=wedgeBBox(r0,capR1,b0,b1);
        const gTxt=(GAP_META[gk]||GAP_META.open).sym;
        const lbl=fanLabelLayout(gTxt,'',r0,capR1,b0,b1);
        const item={p:null,of:c.of,gap:true,gapKind:gk,miss:c.miss||1,st:null,g,col:0,np:false,r0,r1:capR1,a0:b0,a1:b1,a0r:b0*D2R,a1r:b1*D2R,r:(r0+capR1)/2,fill:'var(--bg)',lbl,bx0:gbx0,by0:gby0,bx1:gbx1,by1:gby1};
        fanRings[g].push(item);fanCells.push(item);grow(capR1,b0,b1);continue;
      }
      const n2=N[c.p];
      const col=focus===PARTNER?4:Math.min(3,g===1?c.k*2:sl),np=g===1&&focus!==PARTNER;
      const fill=cellFill(c.p,c.st,col,np);
      const yrs=n2.lv?'':[n2.b,n2.d].some(Boolean)?`${n2.b||'?'} - ${n2.d||'?'}`:'';
      const lbl=fanLabelLayout(dispName(c.p),yrs,r0,r1,b0,b1,c.p);
      const item={p:c.p,of:null,gap:false,st:c.st||'',stCls:cls(c.st),g,col,np,r0,r1,a0:b0,a1:b1,a0r:b0*D2R,a1r:b1*D2R,r:(r0+r1)/2,fill,lbl,bx0,by0,bx1,by1};
      fanRings[g].push(item);fanCells.push(item);grow(r1,b0,b1);
      walk(c.ch,b0,b1,g===1?c.k*2:sl)}}
  walk(build(focus,1,new Set([focus])),A0,A1,0);
  xs.push(-R0,R0);ys.push(-R0,R0);
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  box={w:x1-x0,h:y1-y0,cx:(x0+x1)/2,cy:(y0+y1)/2};
  fanHub={id:focus,r:R0-4,fn:first(focus),ln:last(focus)};
  buildFanSectors();
  hoverTree=null;snapT=null;hideTreeTip();
  $('fang').innerHTML=`<g class="hub" data-i="${esc(focus)}"></g>`;
  place(false);
  renderLegend();
}
let focusPos=null,treeExp=null,treeExpFor=null,famExp=new Set(),descExp=new Set(),cardPos=new Map(),lastPedIds=new Set();
function initTreeExp(depth){
  treeExp=new Set();famExp=new Set();descExp=new Set();treeExpFor=focus;
  const walk=(id,g,seen)=>{if(g>=depth)return;treeExp.add(id);for(const [p] of N[id].pa){if(!p||seen.has(p))continue;seen.add(p);walk(p,g+1,seen);seen.delete(p)}};
  walk(focus,0,new Set([focus]));
}
function revealNewNodes(anchorId,prev,prevKeys){
  const next=cardPos.get(anchorId);
  if(prev&&next){T.x+=(prev.x-next.x)*T.k;T.y+=(prev.y-next.y)*T.k;place()}
  if(!prevKeys)return;
  let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity,nNew=0;
  for(const [k,p] of cardPos){
    if(prevKeys.has(k))continue;
    nNew++;x0=Math.min(x0,p.x);y0=Math.min(y0,p.y);x1=Math.max(x1,p.x+206);y1=Math.max(y1,p.y+62);
  }
  if(!nNew)return;
  const W=$('fan').clientWidth||innerWidth,H=$('fan').clientHeight||innerHeight;
  const padL=28,padR=28,padT=W<860?100:76,padB=W<860?118:86;
  const sx0=x0*T.k+T.x,sx1=x1*T.k+T.x,sy0=y0*T.k+T.y,sy1=y1*T.k+T.y;
  let dx=0,dy=0;
  if(sx0<padL)dx=padL-sx0;else if(sx1>W-padR)dx=(W-padR)-sx1;
  if(sy0<padT)dy=padT-sy0;else if(sy1>H-padB)dy=(H-padB)-sy1;
  if(Math.abs(dx)>8||Math.abs(dy)>8)animateFanTo({x:T.x+dx,y:T.y+dy,k:T.k},260);
}
function toggleBranch(id){
  if(!treeExp)initTreeExp(Math.min(3,gens));
  const prev=cardPos.get(id),prevKeys=new Set(cardPos.keys());
  if(treeExp.has(id))treeExp.delete(id);else treeExp.add(id);
  visLeg=new Map();pedigree(false,prevKeys);mark();
  revealNewNodes(id,prev,prevKeys);
}
function toggleFam(id){
  const prev=cardPos.get(id),prevKeys=new Set(cardPos.keys());
  if(famExp.has(id))famExp.delete(id);else famExp.add(id);
  visLeg=new Map();pedigree(false,prevKeys);renderOpts();mark();
  revealNewNodes(id,prev,prevKeys);
}
function toggleDesc(id){
  const prev=cardPos.get(id),prevKeys=new Set(cardPos.keys());
  if(descExp.has(id))descExp.delete(id);else descExp.add(id);
  visLeg=new Map();pedigree(false,prevKeys);renderOpts();mark();
  revealNewNodes(id,prev,prevKeys);
}
const wrapName=(name,maxCh)=>{
  const clean=name.replace(/\s*\(.*?\)/g,'').trim();
  if(clean.length<=maxCh)return [clean];
  const ws=clean.split(/\s+/);if(ws.length===1)return [clean.slice(0,maxCh-1)+'…'];
  let l1='',l2='';
  for(const w of ws){if((l1?l1+' '+w:w).length<=maxCh&&!l2)l1=l1?l1+' '+w:w;else l2=l2?l2+' '+w:w}
  if(l2.length>maxCh)l2=l2.slice(0,maxCh-1)+'…';
  return [l1,l2];
};
function pedCardText(id,subtitle,maxCh=19){
  const n2=N[id],bf=birthFlag(n2);
  const ls=wrapName(cardName(id,maxCh+3),maxCh);
  let rawMeta='';
  if(subtitle!==undefined){
    const isLifeSub=subtitle===life(n2);
    if(isLifeSub&&bf&&n2.bt)rawMeta=`${bf.flag} ${subtitle}`;
    else if(subtitle&&subtitle.length<=10&&n2.bt)rawMeta=`${subtitle} · ${bf?bf.flag+' ':''}${tr('born','n.')} ${n2.bt}`;
    else rawMeta=subtitle;
  }else if(n2.lv){
    rawMeta=n2.bt?`${bf?bf.flag+' ':''}${tr('born','n.')} ${n2.bt}`:(bf?`${tr('born','n.')} ${bf.flag}`:'');
  }else{
    const yrs=([n2.b,n2.d].some(Boolean)?`${n2.b||'?'} – ${n2.d||'?'}`:'')+(n2.pl?` · ${n2.pl}`:'');
    rawMeta=bf?(n2.b?`${bf.flag} ${yrs}`:(yrs?`${yrs} · ${tr('born','n.')} ${bf.flag}`:`${tr('born','n.')} ${bf.flag}`)):yrs;
  }
  const maxMeta=bf?maxCh+10:maxCh+6;
  const meta=rawMeta.length>maxMeta?rawMeta.slice(0,maxMeta-1).replace(/[\uD800-\uDBFF]$/,'').replace(/\s*·\s*born[^·]*$/,'')+'…':rawMeta;
  const title=`${dispName(id)}${rel(id)?' ('+rel(id)+')':''}${bf?' · '+tr(`Born in ${bf.name}`,`Nacido/a en ${bf.name}`):''}`;
  return {lines:ls,meta,nn:ls.length===1&&n2.nn?n2.nn.t:'',imgUrl:n2.img||'',title};
}
const ROLE_H=24;
function paintPedCard(ctx,c,thm,k,isSel,isHov,repaint){
  rrect(ctx,c.x,c.y,c.w,c.h,12);
  if(c.gap){
    const gk=c.gapKind||'open',st=gapStyle(gk,thm.dark,isHov);
    ctx.fillStyle=st.fill;ctx.fill();
    ctx.save();
    if(st.dash)ctx.setLineDash(st.dash);
    ctx.strokeStyle=isHov?thm.ac:st.stroke;ctx.lineWidth=isHov?2:1.4;ctx.stroke();
    ctx.restore();
  }else{
    ctx.fillStyle=colOf(c.fill);ctx.fill();
    if((colorBy==='career'||colorBy==='media')&&!legFilter){
      const secKey=colorBy==='career'?(careerProfile(N[c.id]).secondary?`var(--cr-${careerProfile(N[c.id]).secondary})`:null):(mediaProfile(N[c.id]).secondary?mediaColorOf(mediaProfile(N[c.id]).secondary):null);
      if(secKey){
        ctx.save();
        rrect(ctx,c.x,c.y,c.w,c.h,12);ctx.clip();
        ctx.fillStyle=colOf(secKey);
        ctx.fillRect(c.x+c.w-7,c.y,7,c.h);
        ctx.restore();
        rrect(ctx,c.x,c.y,c.w,c.h,12);
      }
    }
    ctx.strokeStyle=(isSel||isHov)?thm.ac:thm.line;
    ctx.lineWidth=isSel?2.4:(isHov?1.8:1.1);
    ctx.stroke();
  }
  if(!c.gap&&k>=0.22){
    const ax=c.x+30,ay=c.y+(c.h-(c.role?ROLE_H:0))/2,ar=19;
    const img=c.imgUrl?getPortrait(c.imgUrl,repaint):null;
    if(img){
      ctx.save();
      ctx.beginPath();ctx.arc(ax,ay,ar,0,Math.PI*2);ctx.clip();
      const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max((ar*2)/iw,(ar*2)/ih);
      const dw=iw*sc,dh=ih*sc;
      ctx.drawImage(img,ax-dw/2,ay-dh/2,dw,dh);
      ctx.restore();
      ctx.beginPath();ctx.arc(ax,ay,ar+0.5,0,Math.PI*2);ctx.strokeStyle=thm.line;ctx.lineWidth=1;ctx.stroke();
    }else{
      drawAvPh(ctx,ax,ay,ar,thm);
    }
  }
  if(k>=0.32){
    ctx.textAlign='left';ctx.textBaseline='alphabetic';
    const tx=c.gap?c.x+28:c.x+56;
    const ls=c.lines;
    const topY=c.gap?c.y+28:c.y+(c.nn?(c.meta?20:27):ls.length===1?(c.meta?26:35):(c.meta?20:26));
    if(c.gap){
      const gst=gapStyle(c.gapKind||'open',thm.dark,false);
      ctx.save();ctx.translate(c.x+16,c.y+23.5);drawGapIcon(ctx,c.gapKind||'open',5.2,gst.ink);ctx.restore();
      ctx.font=`600 13px ${thm.sans}`;
      ctx.fillStyle=gst.ink;
      for(let li=0;li<ls.length;li++)ctx.fillText(ls[li],tx,topY+li*15);
    }else{
      ctx.font=`600 13px ${thm.sans}`;
      ctx.fillStyle=thm.ink;
      for(let li=0;li<ls.length;li++)ctx.fillText(ls[li],tx,topY+li*15);
    }
    if(c.nn){
      ctx.font=`400 11.5px ${thm.sans}`;ctx.fillStyle=thm.mut;
      ctx.fillText(c.nn,tx,topY+15,c.w-62);
    }
    if(c.meta){
      ctx.font=`400 11.2px ${thm.sans}`;ctx.fillStyle=thm.mut;
      ctx.fillText(c.meta,tx,c.gap?c.y+45:topY+ls.length*15+2+(c.nn?14:0));
    }
  }
  if(c.role&&k>=0.32){
    const y=c.y+c.h-ROLE_H;
    ctx.beginPath();ctx.moveTo(c.x+12,y);ctx.lineTo(c.x+c.w-12,y);ctx.strokeStyle=thm.line;ctx.lineWidth=1;ctx.stroke();
    ctx.textAlign='center';ctx.textBaseline='alphabetic';ctx.font=`500 11.5px ${thm.sans}`;ctx.fillStyle=thm.ac;
    let t=c.role;while(t.length>1&&ctx.measureText(t).width>c.w-16)t=t.slice(0,-2)+'…';
    ctx.fillText(t,c.x+c.w/2,y+16);
  }
}
function pedigree(anim=true,prevKeys=null){
  // Bidirectional left-to-right pedigree + expandable children/descendants chart with ? research frontier cards
  const CW=206,CH=62,XG=78,YG=16,SP_GAP=10;
  if(!treeExp||treeExpFor!==focus)initTreeExp(Math.min(3,gens));
  const pedIds=new Set();
  const build=(id,g,seen,slot,st,isSpRoot=false)=>{
    pedIds.add(id);
    const ch=[];
    const rawPa=N[id].pa.filter(([p])=>p&&!seen.has(p));
    const canExp=rawPa.length>0&&g<gens;
    const isExp=canExp&&treeExp.has(id);
    if(isExp){
      for(let k=0;k<N[id].pa.length;k++){
        const [p,pst]=N[id].pa[k];
        if(!p||seen.has(p))continue;
        seen.add(p);
        const sl=slot===4?4:(g===0?k*2:g===1?slot+k:slot);
        ch.push(build(p,g+1,seen,sl,pst,false));
        seen.delete(p);
      }
    }
    if(!N[id].pub&&g<gens&&(isExp||(!isSpRoot&&rawPa.length===0))&&rawPa.length<2&&showGapFor(id)){
      // Single combined card when both parents are missing (avoids duplicate stacked cards)
      ch.push({id:null,of:id,miss:2-rawPa.length,g:g+1,slot,st:null,ch:[],canExp:false,isExp:false,x:(g+1)*(CW+XG),y:0});
    }
    return {id,g,slot,st,ch,canExp,isExp,isSpRoot,x:g*(CW+XG),y:0};
  };
  const root=build(focus,0,new Set([focus]),0,'confirmed');
  const isActiveSpouse=(pid,entry)=>{
    const sid=entry[0];
    if(!sid||!N[sid]||entry[2]==='divorced')return false;
    return Boolean(N[pid]?.lv&&N[sid]?.lv);
  };
  const pickTreeSpouse=(pid,excludeSet,allowHistorical=false)=>{
    const sps=N[pid]?.sp||[];
    const act=sps.find(s=>isActiveSpouse(pid,s)&&!excludeSet.has(s[0]));
    if(act)return act[0];
    if(allowHistorical&&!N[pid]?.lv){
      const hist=sps.find(s=>s[0]&&N[s[0]]&&s[2]!=='divorced'&&!excludeSet.has(s[0]));
      if(hist)return hist[0];
    }
    return null;
  };
  // Attach any different active spouse (e.g. remarried living ancestor) next to their partner in the same column
  const attachActiveSpouses=(node)=>{
    if(node.id&&node.g>0){
      const spId=pickTreeSpouse(node.id,pedIds,false);
      if(spId){
        const spNode=build(spId,node.g,new Set([...pedIds,spId]),4,'confirmed',true);
        spNode.spouseOf=node.id;
        node.actSp=spNode;
      }
    }
    node.ch.forEach(attachActiveSpouses);
  };
  attachActiveSpouses(root);
  lastPedIds=new Set(pedIds);

  const byAge=byBirthId;
  // Fallback explicit-sibling tracking ONLY for parentless nodes with manual sb links
  const orphanSibs=new Map();
  const collectOrphanSibs=(node)=>{
    if(node.id&&!N[node.id].pa.length){
      const ks=(N[node.id].sb||[]).filter(cid=>cid!==node.id&&!pedIds.has(cid)).sort(byAge);
      if(ks.length)orphanSibs.set(node.id,ks);
    }
    node.ch.forEach(collectOrphanSibs);
  };
  collectOrphanSibs(root);

  let nextY=0,maxG=0,minCol=0;
  const flat=[],collCards=[],collEdges=[],collGroups=[],spLinks=[];
  const expandedOwner=new Set();
  cardPos=new Map();
  const colOcc=new Map(),placedColl=new Set();
  const reserveSpan=(col,y0,y1)=>{(colOcc.get(col)||colOcc.set(col,[]).get(col)).push([y0,y1])};
  const reserve=(col,y)=>reserveSpan(col,y,y+CH);
  const freeY=(col,ideal)=>{
    const spans=colOcc.get(col)||[];
    const hits=y=>spans.some(([a,b])=>y<b+YG-1&&y+CH+YG-1>a);
    if(!hits(ideal))return ideal;
    for(let step=1;step<140;step++){
      const upY=ideal-step*(CH+YG),dnY=ideal+step*(CH+YG);
      if(upY>=0&&!hits(upY))return upY;
      if(!hits(dnY))return dnY;
    }
    return Math.max(nextY,...spans.map(([,b])=>b+YG));
  };
  const sharedCoParent=(pid,kidIds)=>{
    if(!kidIds.length)return null;
    const cands=N[kidIds[0]].pa.map(p=>p[0]).filter(p=>p&&p!==pid&&N[p]);
    return cands.find(co=>kidIds.every(k=>N[k].pa.some(p=>p[0]===co)))||null;
  };

  // Layout a list of children (and recursively their spouses + expanded descendants) into a local coordinate frame
  const buildDescBlock=(rootKids,startColG,slot,edgeCls,isNeutral=false,subOverrides=null)=>{
    const items=[],bEdges=[],topYs=[],occSpans=[];
    let curY=0,bMinCol=startColG,bMaxCol=startColG;
    const walk=(pid,colG)=>{
      if(placedColl.has(pid)||pedIds.has(pid))return null;
      placedColl.add(pid);
      bMinCol=Math.min(bMinCol,colG);
      bMaxCol=Math.max(bMaxCol,colG);
      const x=colG*(CW+XG);
      const sp=pickTreeSpouse(pid,new Set([...pedIds,...placedColl]),true);
      if(sp)placedColl.add(sp);
      const myKids=(kids[pid]||[]).map(k=>k[0]).filter(k=>!pedIds.has(k)&&!placedColl.has(k)).sort(byAge);
      const isDescOpen=myKids.length>0&&descExp.has(pid);
      const unitH=sp?(CH*2+SP_GAP):CH;
      const startY=curY;
      const kidRes=[];
      if(isDescOpen){
        expandedOwner.add(pid);
        for(const k of myKids){
          const kr=walk(k,colG-1);
          if(kr)kidRes.push(kr);
        }
      }
      let y;
      if(kidRes.length){
        const mid=(kidRes[0].cy+kidRes.at(-1).cy)/2-CH/2;
        y=Math.max(startY,mid);
        curY=Math.max(curY,y+unitH+YG);
      }else{
        y=startY;
        curY=y+unitH+YG;
      }
      occSpans.push([colG,y,y+unitH]);
      const baseSub=rel(pid)||life(N[pid]);
      const sub=(subOverrides&&subOverrides.get(pid))||baseSub;
      items.push({id:pid,x,y,slot,np:isNeutral,sub});
      if(sp){
        const sy=y+CH+SP_GAP;
        const spRel=(N[pid].sp||[]).find(x=>x[0]===sp);
        const spSub=(spRel&&spRel[2]==='partner'?tr('partner of ','pareja de '):tr('married to ','casado/a con '))+first(pid);
        items.push({id:sp,x,y:sy,slot,np:isNeutral,sub:spSub,spouseOf:pid});
        bEdges.push({cls:'spouse',seg:[x+CW/2,y+CH,x+CW/2,sy]});
      }
      if(kidRes.length){
        const rx=x-24,pCy=y+CH/2;
        const kMinY=Math.min(pCy,...kidRes.map(k=>k.cy));
        const kMaxY=Math.max(pCy,...kidRes.map(k=>k.cy));
        bEdges.push({cls:edgeCls,seg:[x,pCy,rx,pCy]});
        if(kMaxY-kMinY>0.5)bEdges.push({cls:edgeCls,seg:[rx,kMinY,rx,kMaxY]});
        kidRes.forEach(k=>bEdges.push({cls:edgeCls,seg:[rx,k.cy,k.x+CW,k.cy]}));
      }
      return {x,y,cy:y+CH/2};
    };
    for(const cid of rootKids){
      const r=walk(cid,startColG);
      if(r)topYs.push(r.cy);
    }
    return {items,bEdges,topYs,occSpans,h:Math.max(0,curY-YG),minCol:bMinCol,maxCol:bMaxCol};
  };

  const commitBlock=(blk,dy)=>{
    minCol=Math.min(minCol,blk.minCol);
    for(const [c,y0,y1] of blk.occSpans)reserveSpan(c,y0+dy,y1+dy);
    for(const it of blk.items){
      const y=it.y+dy;
      if(!cardPos.has(it.id))cardPos.set(it.id,{x:it.x,y});
      collCards.push({...it,y});
    }
    for(const e of blk.bEdges){
      const [x0,y0,x1,y1]=e.seg;
      collEdges.push({cls:e.cls,x0,y0:y0+dy,x1,y1:y1+dy});
    }
    return blk.topYs.map(y=>y+dy);
  };

  // Expand children of a pedigree node's parents, cleanly grouping full vs. half-siblings by co-parent
  const placeParentKids=(childNode)=>{
    const isNeutralKids=(childNode.g===0)||(childNode.g===1&&focus!==PARTNER);
    for(const pNode of childNode.ch){
      if(!pNode.id||!descExp.has(pNode.id))continue;
      const myKids=(kids[pNode.id]||[]).map(k=>k[0]).filter(k=>!pedIds.has(k)&&!placedColl.has(k)).sort(byAge);
      if(!myKids.length)continue;
      expandedOwner.add(pNode.id);
      const visCoId=(childNode.ch.find(c=>c.id&&c.id!==pNode.id)||{}).id||null;
      const byCo=new Map();
      for(const k of myKids){
        const co=(N[k].pa.find(([pid])=>pid&&pid!==pNode.id&&N[pid])||[])[0]||'';
        if(!byCo.has(co))byCo.set(co,[]);
        byCo.get(co).push(k);
      }
      // Order: shared with visible pedigree co-parent first, then other known co-parents, then unknown co-parent
      const groups=[...byCo.entries()].sort(([a],[b])=>(a===visCoId?-1:b===visCoId?1:(a?0:1)-(b?0:1)));
      const HDR_H=22,PAD=12;
      for(const [coKey,gKids] of groups){
        const blk=buildDescBlock(gKids,childNode.g,pNode.slot,'fam',isNeutralKids);
        if(!blk.topYs.length)continue;
        nextY=Math.max(nextY,childNode.y+CH+YG,...childNode.ch.map(c=>c.y+CH+YG))+10+HDR_H;
        const grpTop=nextY-HDR_H;
        const kidYs=commitBlock(blk,nextY);
        const grpBot=nextY+blk.h+PAD;
        nextY=grpBot+YG;
        for(let c=blk.minCol;c<=blk.maxCol;c++)reserveSpan(c,grpTop-PAD,grpBot);
        const hasLeftPill=blk.items.some(it=>it.x===blk.minCol*(CW+XG)&&!it.spouseOf&&(kids[it.id]||[]).some(([k])=>!pedIds.has(k)&&!placedColl.has(k)));
        const gx0=blk.minCol*(CW+XG)-(hasLeftPill?32:PAD),gx1=blk.maxCol*(CW+XG)+CW+PAD;
        const isSharedVis=Boolean(visCoId&&coKey===visCoId);
        const glbl=coKey&&N[coKey]
          ?tr(`Children of ${first(pNode.id)} & ${first(coKey)}`,`Hijos de ${first(pNode.id)} y ${first(coKey)}`)
          :(groups.length>1
            ?tr(`Other children of ${first(pNode.id)}`,`Otros hijos de ${first(pNode.id)}`)
            :tr(`Children of ${first(pNode.id)}`,`Hijos de ${first(pNode.id)}`));
        collGroups.push({x:gx0,y:grpTop-6,w:gx1-gx0,h:grpBot-(grpTop-6),label:glbl,lx:gx0+12,ly:grpTop+10});
        const kRight=childNode.x+CW;
        if(isSharedVis||!visCoId){
          const xm=childNode.x+CW+24;
          const startY=Math.max(childNode.y+CH/2,...childNode.ch.map(c=>c.y+CH/2));
          const botY=Math.max(startY,...kidYs);
          collEdges.push({dot:true,x:xm,y:startY,r:2.8});
          if(botY-startY>0.5)collEdges.push({cls:'fam',x0:xm,y0:startY,x1:xm,y1:botY});
          kidYs.forEach(ky=>collEdges.push({cls:'fam',x0:xm,y0:ky,x1:kRight,y1:ky}));
        }else{
          const rx=pNode.x-22,pCy=pNode.y+CH/2,topY=Math.min(pCy,...kidYs),botY=Math.max(pCy,...kidYs);
          collEdges.push({cls:'fam',x0:pNode.x,y0:pCy,x1:rx,y1:pCy});
          collEdges.push({dot:true,x:rx,y:pCy,r:2.6});
          if(botY-topY>0.5)collEdges.push({cls:'fam',x0:rx,y0:topY,x1:rx,y1:botY});
          kidYs.forEach(ky=>collEdges.push({cls:'fam',x0:rx,y0:ky,x1:kRight,y1:ky}));
        }
      }
    }
  };

  // Fallback for parentless nodes with manual sb sibling links
  const placeOrphanSibs=(node)=>{
    const ks=(orphanSibs.get(node.id)||[]).filter(sid=>!placedColl.has(sid)&&!pedIds.has(sid));
    if(!ks.length||!famExp.has(node.id))return;
    const HDR_H=22,PAD=12;
    const isNeutralSib=(node.g===0)||(node.g===1&&focus!==PARTNER);
    const blk=buildDescBlock(ks,node.g,node.slot,'fam',isNeutralSib);
    if(!blk.topYs.length)return;
    nextY=Math.max(nextY,node.y+CH+YG)+10+HDR_H;
    const grpTop=nextY-HDR_H;
    const sibYs=commitBlock(blk,nextY);
    const grpBot=nextY+blk.h+PAD;
    nextY=grpBot+YG;
    for(let c=blk.minCol;c<=blk.maxCol;c++)reserveSpan(c,grpTop-PAD,grpBot);
    const hasLeftPill=blk.items.some(it=>it.x===blk.minCol*(CW+XG)&&!it.spouseOf&&(kids[it.id]||[]).some(([k])=>!pedIds.has(k)&&!placedColl.has(k)));
    const gx0=blk.minCol*(CW+XG)-(hasLeftPill?32:PAD),gx1=blk.maxCol*(CW+XG)+CW+PAD;
    const glbl=tr(`Siblings of ${first(node.id)}`,`Hermanos de ${first(node.id)}`);
    collGroups.push({x:gx0,y:grpTop-6,w:gx1-gx0,h:grpBot-(grpTop-6),label:glbl,lx:gx0+12,ly:grpTop+10});
    const xm=node.x+CW+22,botY=Math.max(...sibYs);
    collEdges.push({cls:'fam',x0:node.x+CW,y0:node.y+CH/2,x1:xm,y1:node.y+CH/2});
    collEdges.push({cls:'fam',x0:xm,y0:node.y+CH/2,x1:xm,y1:botY});
    sibYs.forEach(sy=>collEdges.push({cls:'fam',x0:node.x+CW,y0:sy,x1:xm,y1:sy}));
  };

  const layoutNode=(node)=>{
    maxG=Math.max(maxG,node.g);
    if(!node.ch.length){
      node.y=freeY(node.g,nextY);
      reserve(node.g,node.y);
      nextY=Math.max(nextY,node.y+CH+YG);
    }else{
      node.ch.forEach(layoutNode);
      const ideal=(node.ch[0].y+node.ch.at(-1).y)/2;
      node.y=freeY(node.g,ideal);
      reserve(node.g,node.y);
      nextY=Math.max(nextY,node.y+CH+YG);
    }
    flat.push(node);
    if(node.id&&!cardPos.has(node.id))cardPos.set(node.id,{x:node.x,y:node.y});
    if(node.actSp){
      const spNode=node.actSp;
      if(spNode.ch.length){
        layoutNode(spNode);
      }else{
        const spIdeal=node.y+CH+SP_GAP;
        const otherSpans=(colOcc.get(node.g)||[]).filter(([a,b])=>!(a===node.y&&b===node.y+CH));
        const hitsOther=y=>otherSpans.some(([a,b])=>y<b+YG-1&&y+CH+YG-1>a);
        spNode.y=hitsOther(spIdeal)?freeY(node.g,spIdeal):spIdeal;
        reserve(node.g,spNode.y);
        nextY=Math.max(nextY,spNode.y+CH+YG);
        flat.push(spNode);
        if(!cardPos.has(spNode.id))cardPos.set(spNode.id,{x:spNode.x,y:spNode.y});
      }
      spLinks.push({owner:node,sp:spNode});
    }
    if(node.id){placeParentKids(node);placeOrphanSibs(node)}
  };
  layoutNode(root);
  focusPos={x:root.x,y:root.y+CH/2};

  // Expand Focus's own children directly to the LEFT (Column -1, -2, ...) centered right beside Focus!
  const placeDirectKids=(parentId,px,py,slot)=>{
    if(!descExp.has(parentId))return;
    const myKids=(kids[parentId]||[]).map(k=>k[0]).filter(k=>!pedIds.has(k)&&!placedColl.has(k)).sort(byAge);
    if(!myKids.length)return;
    expandedOwner.add(parentId);
    // If Focus has children with multiple partners (half-siblings), annotate each child's other parent cleanly
    const coMap=new Map();
    for(const k of myKids){
      const co=(N[k].pa.find(([pid])=>pid&&pid!==parentId&&N[pid])||[])[0]||'';
      coMap.set(k,co);
    }
    const distinctCos=new Set(coMap.values());
    let subOverrides=null;
    if(distinctCos.size>1){
      subOverrides=new Map();
      for(const [k,co] of coMap){
        subOverrides.set(k,co?tr(`with ${first(co)}`,`con ${first(co)}`):tr('other parent unknown','otro progenitor desc.'));
      }
    }
    const blk=buildDescBlock(myKids,-1,slot,'desc',true,subOverrides);
    if(!blk.topYs.length)return;
    let dy=(py+CH/2)-blk.h/2;
    const collides=(shift)=>blk.occSpans.some(([c,y0,y1])=>(colOcc.get(c)||[]).some(([a,b])=>y0+shift<b+YG-1&&y1+shift+YG-1>a));
    if(collides(dy)){
      let maxB=0;
      for(let c=blk.minCol;c<=blk.maxCol;c++)for(const [,b] of (colOcc.get(c)||[]))maxB=Math.max(maxB,b);
      dy=Math.max(dy,maxB+YG);
    }
    const kidYs=commitBlock(blk,dy);
    const rx=px-24,pCy=py+CH/2,kMinY=Math.min(pCy,...kidYs),kMaxY=Math.max(pCy,...kidYs);
    const kRight=-1*(CW+XG)+CW;
    collEdges.push({cls:'desc',x0:px,y0:pCy,x1:rx,y1:pCy});
    if(kMaxY-kMinY>0.5)collEdges.push({cls:'desc',x0:rx,y0:kMinY,x1:rx,y1:kMaxY});
    kidYs.forEach(ky=>collEdges.push({cls:'desc',x0:rx,y0:ky,x1:kRight,y1:ky}));
  };
  placeDirectKids(focus,root.x,root.y,0);

  // Show active spouse (or non-divorced spouse for deceased focus) neatly below the focus card in Column 0, with forward (+N ›) ancestor expansion!
  let spCard=null;
  const spId=pickTreeSpouse(focus,new Set([...pedIds,...placedColl]),true);
  if(spId){
    const spRoot=build(spId,0,new Set([focus,spId]),4,'confirmed',true);
    if(spRoot.ch.length){
      nextY+=18;
      layoutNode(spRoot);
    }else{
      const spIdeal=root.y+CH+SP_GAP;
      const otherSpans=(colOcc.get(0)||[]).filter(([a,b])=>!(a===root.y&&b===root.y+CH));
      const hitsOther=y=>otherSpans.some(([a,b])=>y<b+YG-1&&y+CH+YG-1>a);
      spRoot.y=hitsOther(spIdeal)?freeY(0,spIdeal):spIdeal;
      reserve(0,spRoot.y);
      nextY=Math.max(nextY,spRoot.y+CH+YG);
      flat.push(spRoot);
      if(!cardPos.has(spId))cardPos.set(spId,{x:spRoot.x,y:spRoot.y});
    }
    lastPedIds=new Set(pedIds);
    spCard={id:spId,x:spRoot.x,y:spRoot.y};
    spLinks.push({owner:root,sp:spRoot});
    placeDirectKids(spId,spRoot.x,spRoot.y,4);
  }

  pedGenHdrs=[];pedGroups=collGroups;pedEdges=[];pedDots=[];pedCards=[];pedToggles=[];
  pedCardGrid=new Map();pedToggleGrid=new Map();
  for(const e of collEdges){if(e.dot)pedDots.push(e);else pedEdges.push(e)}
  const gTitle=g=>{
    if(g<0){
      if(lang==='es')return g===-1?'Hijos':g===-2?'Nietos':g===-3?'Bisnietos':`${-g-2}º tataran.`;
      return g===-1?'Children':g===-2?'Grandchildren':g===-3?'Great-grand.':`${-g-2}× Great-grand.`;
    }
    return lang==='es'?(g===0?'Inicio':g===1?'Padres':g===2?'Abuelos':g===3?'Bisabuelos':g===4?'Tatarabuelos':`Gen. ${g}`):(g===0?'Focus':g===1?'Parents':g===2?'Grandparents':g===3?'Great-grandparents':`${g-2}× Great`);
  };
  const allYs=[...flat.map(n=>n.y),...collCards.map(c=>c.y),...(spCard?[spCard.y]:[])];
  const minY=Math.min(...allYs);
  const startColHdr=Math.floor(minCol);
  for(let g=startColHdr;g<=maxG;g++){
    pedGenHdrs.push({x:g*(CW+XG)+CW/2,y:minY-18,text:gTitle(g)});
  }
  const hiddenCount=(id,g)=>{
    const u=anc[id]||(anc[id]=up(id));let c=0;
    for(const [k,d] of u)if(d>0&&g+d<=gens)c++;
    return c;
  };
  const countDesc=(cid,seen)=>{
    if(seen.has(cid))return 0;seen.add(cid);
    let c=1;
    for(const [k] of (kids[cid]||[]))if(!pedIds.has(k)&&!placedColl.has(k))c+=countDesc(k,seen);
    return c;
  };
  const pushToggle=tg=>{pedToggles.push(tg);gridInsert(pedToggleGrid,tg,tg.x,tg.y,tg.x+tg.w,tg.y+tg.h)};
  const addDescToggle=(id,x,y)=>{
    const isOpen=expandedOwner.has(id);
    if(isOpen){
      const bw=22,bh=22,bx=x-16,by=y+CH/2-bh/2;
      pushToggle({kind:'desc',id,x:bx,y:by,w:bw,h:bh,label:'−',closed:false,title:tr('Hide children','Ocultar hijos')});
      return;
    }
    const rem=(kids[id]||[]).map(k=>k[0]).filter(k=>!pedIds.has(k)&&!placedColl.has(k));
    if(!rem.length)return;
    const tot=rem.reduce((s,k)=>s+countDesc(k,new Set()),0);
    const lbl=`‹ +${tot}`;
    const bw=Math.max(34,Math.round(lbl.length*6.6+12)),bh=22;
    const bx=x-(bw-6),by=y+CH/2-bh/2;
    const tip=tot>rem.length
      ?tr(`Show ${rem.length} child${rem.length===1?'':'ren'} (${tot} descendants)`,`Mostrar ${rem.length} hijo${rem.length===1?'/a':'s'} (${tot} descendientes)`)
      :tr(`Show ${rem.length} child${rem.length===1?'':'ren'}`,`Mostrar ${rem.length} hijo${rem.length===1?'/a':'s'}`);
    pushToggle({kind:'desc',id,x:bx,y:by,w:bw,h:bh,label:lbl,closed:true,title:tip});
  };
  const drawCard=(id,x,y,fill,subtitle,col,st,np,isRoot)=>{
    const card={id,of:null,gap:false,x,y,w:CW,h:CH,col,st:st||'',np:Boolean(np),isRoot:Boolean(isRoot),fill,...pedCardText(id,subtitle)};
    pedCards.push(card);gridInsert(pedCardGrid,card,x,y,x+CW,y+CH);
  };

  for(const node of flat){
    if(node.ch.length){
      const x0=node.x+CW,y0=node.y+CH/2,xm=x0+24;
      const ys=node.ch.map(c=>c.y+CH/2);
      pedEdges.push({cls:'base',x0,y0,x1:xm,y1:y0});
      const vMin=Math.min(y0,...ys),vMax=Math.max(y0,...ys);
      if(vMax-vMin>0.5)pedEdges.push({cls:'base',x0:xm,y0:vMin,x1:xm,y1:vMax});
      for(const c of node.ch){
        pedEdges.push({cls:'base',x0:xm,y0:c.y+CH/2,x1:c.x,y1:c.y+CH/2});
      }
    }
    if(!node.id){
      const gk=gapKindOf(node.of);
      const title=`${gapBadge(gk)} — ${tr(`Parents of ${dispName(node.of)} (tap for details)`,`Padres de ${dispName(node.of)} (toca para ver detalles)`)}`;
      const lineTxt=gapLabel(gk);
      const metaTxt=(node.miss===2?tr('Parents of ','Padres de '):tr('Parent of ','Padre/madre de '))+first(node.of);
      const card={id:null,of:node.of,gap:true,gapKind:gk,x:node.x,y:node.y,w:CW,h:CH,col:0,st:'',np:false,isRoot:false,fill:'var(--bg)',lines:[lineTxt],meta:metaTxt,imgUrl:'',title};
      pedCards.push(card);gridInsert(pedCardGrid,card,node.x,node.y,node.x+CW,node.y+CH);
      continue;
    }
    const col=(node.slot===4||focus===PARTNER)?4:Math.min(3,node.slot);
    const isNeutral=(node.g===0)||(node.g===1&&focus!==PARTNER&&node.slot!==4);
    const fill=node.g===0&&colorBy==='branch'?'var(--card)':cellFill(node.id,node.st,col,isNeutral);
    const spEntry=node.isSpRoot?((node.spouseOf?N[node.spouseOf]:N[focus])?.sp||[]).find(x=>x[0]===node.id):null;
    const isPart=spEntry&&spEntry[2]==='partner';
    const cardSub=node.isSpRoot?(node.spouseOf?(isPart?tr('Partner of ','Pareja de '):tr('Spouse of ','Cónyuge de '))+first(node.spouseOf):(isPart?tr('Partner','Pareja'):tr('Spouse','Cónyuge'))):undefined;
    drawCard(node.id,node.x,node.y,fill,cardSub,col,node.st,isNeutral,node.g===0);
    if(node.canExp){
      const hc=hiddenCount(node.id,node.g);
      const lbl=node.isExp?'−':`+${hc} ›`;
      const bw=node.isExp?22:Math.max(34,Math.round(lbl.length*6.6+12)),bh=22;
      const bx=node.x+CW-(node.isExp?11:10),by=node.y+CH/2-bh/2;
      const tip=node.isExp?tr('Collapse ancestors','Ocultar antepasados'):tr(`Expand ${hc} ancestor${hc===1?'':'s'}`,`Mostrar ${hc} antepasado${hc===1?'':'s'}`);
      pushToggle({kind:'exp',id:node.id,x:bx,y:by,w:bw,h:bh,label:lbl,closed:!node.isExp,title:tip});
    }
    if(node.isSpRoot){
      if(!node.spouseOf){
        const spHasOwnKids=expandedOwner.has(node.id)||(kids[node.id]||[]).some(([k])=>!pedIds.has(k)&&!placedColl.has(k)&&!(kids[focus]||[]).some(([fk])=>fk===k));
        if(spHasOwnKids)addDescToggle(node.id,node.x,node.y);
      }
    }else{
      addDescToggle(node.id,node.x,node.y);
    }
    if(orphanSibs.has(node.id)){
      const isOpen=famExp.has(node.id),cnt=orphanSibs.get(node.id).length;
      const lbl=isOpen?tr('− siblings','− hermanos'):(cnt===1?tr('+1 sibling','+1 hermano/a'):`+${cnt} ${tr('siblings','hermanos')}`);
      const bw=lbl.length*6.4+14,bh=20;
      const bx=node.x+10,by=node.y+CH-bh/2;
      const tip=isOpen?tr('Hide siblings','Ocultar hermanos'):tr(`Show ${cnt} sibling${cnt===1?'':'s'}`,`Mostrar ${cnt} hermano${cnt===1?'/a':'s'}`);
      pushToggle({kind:'fam',id:node.id,x:bx,y:by,w:bw,h:bh,label:lbl,closed:!isOpen,open:isOpen,title:tip});
    }
  }
  collCards.forEach(cc=>{
    const col=(cc.slot===4||focus===PARTNER)?4:Math.min(3,cc.slot);
    const isNp=Boolean(cc.np);
    const fill=cellFill(cc.id,'confirmed',col,isNp);
    drawCard(cc.id,cc.x,cc.y,fill,cc.sub,col,'confirmed',isNp,false);
    if(!cc.spouseOf||expandedOwner.has(cc.id)||(kids[cc.id]||[]).some(([k])=>!pedIds.has(k)&&!placedColl.has(k)&&!(kids[cc.spouseOf]||[]).some(([pk])=>pk===k))){
      addDescToggle(cc.id,cc.x,cc.y);
    }
  });
  let maxY=Math.max(nextY,...flat.map(n=>n.y+CH),...collCards.map(c=>c.y+CH));
  for(const {owner,sp} of spLinks){
    const colSpans=(colOcc.get(owner.g)||[]).filter(([a,b])=>!(a===owner.y&&b===owner.y+CH)&&!(a===sp.y&&b===sp.y+CH));
    const clearBetween=(yA,yB)=>!colSpans.some(([a,b])=>b>Math.min(yA,yB)&&a<Math.max(yA,yB));
    if(sp.y>owner.y&&clearBetween(owner.y+CH,sp.y))pedEdges.push({cls:'spouse',x0:sp.x+CW/2,y0:owner.y+CH,x1:sp.x+CW/2,y1:sp.y});
    else if(sp.y<owner.y&&clearBetween(sp.y+CH,owner.y))pedEdges.push({cls:'spouse',x0:sp.x+CW/2,y0:owner.y,x1:sp.x+CW/2,y1:sp.y+CH});
    else{const lx=sp.x-18;if(owner.g===0)minCol=Math.min(minCol,-0.15);
      pedEdges.push({cls:'spouse',x0:sp.x,y0:owner.y+CH/2,x1:lx,y1:owner.y+CH/2});
      pedEdges.push({cls:'spouse',x0:lx,y0:owner.y+CH/2,x1:lx,y1:sp.y+CH/2});
      pedEdges.push({cls:'spouse',x0:lx,y0:sp.y+CH/2,x1:sp.x,y1:sp.y+CH/2});
    }
  }
  const minX=minCol*(CW+XG)-38,maxX=maxG*(CW+XG)+CW+38;
  box={w:Math.max(1,maxX-minX+40),h:Math.max(1,maxY-(minY-32)+20),cx:(minX+maxX)/2,cy:(minY-32+maxY)/2};
  hoverTree=null;snapT=null;hideTreeTip();
  $('fang').innerHTML=`<g class="hub" data-i="${esc(focus)}"></g>`;
  place(false);
  renderLegend();
}

/* ---------- HiDPI Canvas2D Tree Renderer & Spatial Hit-Testing ---------- */
function renderFanCanvas(activeGesture=false){
  const cv=$('fan-cv');if(!cv)return;
  const {W,H,padX,padY,cw,ch,dpr}=syncTreeCanvas();
  const ctx=cv.getContext('2d');
  const thm=getTheme();
  const ox=T.x+padX,oy=T.y+padY,k=T.k;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,cw,ch);
  ctx.translate(ox,oy);
  ctx.scale(k,k);
  const vx0=-ox/k,vy0=-oy/k,vx1=(cw-ox)/k,vy1=(ch-oy)/k;
  const cxCl=Math.max(vx0,Math.min(0,vx1)),cyCl=Math.max(vy0,Math.min(0,vy1));
  const minD=Math.hypot(cxCl,cyCl);
  const maxD=Math.max(Math.hypot(vx0,vy0),Math.hypot(vx1,vy0),Math.hypot(vx0,vy1),Math.hypot(vx1,vy1));
  const invK=1/k;
  const strokeW=Math.min(2.2,Math.max(0.7,1.0*invK));
  const selCells=[];let hovCell=null;
  const labelCands=[];

  // 1. Fast path during active pan/zoom: single GPU/blit drawImage of pre-rendered wedges (<1ms!), vector Path2D on settle!
  if(activeGesture&&fanBaseCv&&fanBaseBox){
    ctx.drawImage(fanBaseCv,fanBaseBox.x0,fanBaseBox.y0,fanBaseBox.bw,fanBaseBox.bh);
    for(let g=1;g<fanSectors.length;g++){
      if(fanRad[g]<minD||fanRad[g-1]>maxD)continue;
      const secs=fanSectors[g];if(!secs||!secs.length)continue;
      const midR=(fanRad[g-1]+fanRad[g])*0.5;
      for(let si=0;si<secs.length;si++){
        const s=secs[si];
        if(s.bx1<vx0||s.bx0>vx1||s.by1<vy0||s.by0>vy1)continue;
        if(midR*s.avgArcRad*k<7.5&&g>4)continue;
        const cells=s.cells;
        for(let ci=0;ci<cells.length;ci++){
          const c=cells[ci];
          const lb=c.lbl;
          if(!lb||lb.fs*k<7.0)continue;
          if(c.r*(c.a1r-c.a0r)*k<9.5)continue;
          if(c.bx1<vx0||c.bx0>vx1||c.by1<vy0||c.by0>vy1)continue;
          labelCands.push(c);
        }
      }
    }
  }else{
    // Crisp vector Path2D sector fills & strokes on settle
    for(let g=1;g<fanSectors.length;g++){
      if(fanRad[g]<minD||fanRad[g-1]>maxD)continue;
      const secs=fanSectors[g];
      if(!secs||!secs.length)continue;
      const midR=(fanRad[g-1]+fanRad[g])*0.5;
      for(let si=0;si<secs.length;si++){
        const s=secs[si];
        if(s.bx1<vx0||s.bx0>vx1||s.by1<vy0||s.by0>vy1)continue;
        for(const [fillKey,path] of s.fills){
          ctx.fillStyle=colOf(fillKey);
          ctx.fill(path);
        }
        if(s.hatchPath){ctx.fillStyle=getHatch(ctx);ctx.fill(s.hatchPath)}
        const avgPxH=midR*s.avgArcRad*k;
        if(avgPxH>=1.8){
          ctx.strokeStyle=thm.bg;
          ctx.lineWidth=strokeW;
          ctx.stroke(s.strokePath);
        }
        for(let gi=0;gi<GAP_KINDS.length;gi++){
          const gk=GAP_KINDS[gi],gp=s.gapPaths[gk];
          if(!gp)continue;
          const dimG=Boolean(legFilter&&legFilter!=='__gap_'+gk),hiG=legFilter==='__gap_'+gk;
          const st=gapStyle(gk,thm.dark,hiG);
          ctx.save();if(dimG)ctx.globalAlpha=0.10;
          ctx.fillStyle=st.fill;ctx.fill(gp);
          if(avgPxH>=2){
            if(st.dash)ctx.setLineDash(st.dash);
            ctx.strokeStyle=dimG?thm.line:(hiG?thm.ac:st.stroke);
            ctx.lineWidth=hiG?strokeW*1.7:strokeW*1.15;
            ctx.stroke(gp);
          }
          ctx.restore();
        }
        const cells=s.cells;
        const mayLabel=midR*s.avgArcRad*k>=5.0||g<=5;
        for(let ci=0;ci<cells.length;ci++){
          const c=cells[ci];
          if(hoverTree&&hoverTree.cell===c)hovCell=c;
          if(!mayLabel)continue;
          const lb=c.lbl;
          if(!lb)continue;
          const sFs=lb.fs*k;
          if(sFs<6.2)continue;
          const pxH=c.r*(c.a1r-c.a0r)*k;
          if(pxH<8.5)continue;
          if(c.bx1<vx0||c.bx0>vx1||c.by1<vy0||c.by0>vy1)continue;
          labelCands.push(c);
        }
      }
    }
  }

  // 2. Quantized, font-batched, smooth-fade text pass (capped during active gestures, full on settle!)
  if(labelCands.length){
    const maxLabels=activeGesture?55:500;
    if(labelCands.length>maxLabels){
      labelCands.sort((a,b)=>(b.lbl.fs-a.lbl.fs)||(a.g-b.g));
      labelCands.length=maxLabels;
    }
    const nameBuckets=new Map(),yrBuckets=new Map(),gapCands=[];
    for(let i=0;i<labelCands.length;i++){
      const c=labelCands[i],lb=c.lbl;
      if(c.gap){gapCands.push(c);continue}
      let nb=nameBuckets.get(lb.fs);if(!nb){nb=[];nameBuckets.set(lb.fs,nb)}nb.push(c);
      if(!activeGesture&&lb.yrLine&&lb.yrFs*k>=5.8){
        let yb=yrBuckets.get(lb.yrFs);if(!yb){yb=[];yrBuckets.set(lb.yrFs,yb)}yb.push(c);
      }
    }
    const sk=k*dpr;
    ctx.textAlign='center';ctx.textBaseline='middle';
    for(const [fs,list] of nameBuckets){
      ctx.font=`500 ${fs}px ${thm.sans}`;
      ctx.fillStyle=thm.ink;
      const sFs=fs*k,alphaFs=Math.min(1,(sFs-6.2)/2.8);
      for(let i=0;i<list.length;i++){
        const c=list[i],lb=c.lbl,pxH=c.r*(c.a1r-c.a0r)*k;
        let al=Math.min(alphaFs,(pxH-8.5)/3.5);
        if(legFilter&&!matchesLegFilter(c.p,c.st,c.col,c.np))al*=0.3;
        if(al<=0.02)continue;
        ctx.globalAlpha=al;
        const a=lb.cos*sk,b=lb.sin*sk;
        ctx.setTransform(a,b,-b,a,(ox+lb.cx*k)*dpr,(oy+lb.cy*k)*dpr);
        const ls=lb.lines,nTot=ls.length+(lb.yrLine?1:0),lh=fs*1.08;
        for(let li=0;li<ls.length;li++)ctx.fillText(ls[li],0,(li-(nTot-1)/2)*lh,lb.maxW);
      }
    }
    if(gapCands.length){
      for(let i=0;i<gapCands.length;i++){
        const c=gapCands[i],lb=c.lbl,pxH=c.r*(c.a1r-c.a0r)*k,sFs=lb.fs*k;
        let al=Math.min(1,(sFs-6.2)/2.8,(pxH-8.5)/3.5);
        const gapDim=Boolean(legFilter&&(legFilter.startsWith('__gap_')?c.gapKind!==legFilter.slice(6):true));
        if(gapDim)al*=0.22;
        if(al<=0.02)continue;
        const st=gapStyle(c.gapKind||'open',thm.dark,legFilter==='__gap_'+(c.gapKind||'open'));
        ctx.globalAlpha=al;
        const a=lb.cos*sk,b=lb.sin*sk;
        ctx.setTransform(a,b,-b,a,(ox+lb.cx*k)*dpr,(oy+lb.cy*k)*dpr);
        drawGapIcon(ctx,c.gapKind||'open',Math.max(3.6,Math.min(6.2,lb.fs*0.44)),st.ink);
      }
    }
    if(yrBuckets.size){
      ctx.fillStyle=thm.mut;
      for(const [yfs,list] of yrBuckets){
        ctx.font=`400 ${yfs}px ${thm.sans}`;
        for(let i=0;i<list.length;i++){
          const c=list[i],lb=c.lbl,pxH=c.r*(c.a1r-c.a0r)*k;
          let al=Math.min(1,(lb.fs*k-6.2)/2.8,(pxH-8.5)/3.5);
          const gapDim=c.gap&&legFilter&&(legFilter.startsWith('__gap_')?c.gapKind!==legFilter.slice(6):true);
        if((!c.gap&&legFilter&&!matchesLegFilter(c.p,c.st,c.col,c.np))||gapDim)al*=0.3;
          if(al<=0.02)continue;
          ctx.globalAlpha=al;
          const a=lb.cos*sk,b=lb.sin*sk;
          ctx.setTransform(a,b,-b,a,(ox+lb.cx*k)*dpr,(oy+lb.cy*k)*dpr);
          const ls=lb.lines,nTot=ls.length+1,lh=lb.fs*1.08;
          ctx.fillText(lb.yrLine,0,(ls.length-(nTot-1)/2)*lh,lb.maxW);
        }
      }
    }
    ctx.globalAlpha=1;
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.translate(ox,oy);
    ctx.scale(k,k);
  }

  if(sel){
    for(let i=0;i<fanCells.length;i++){
      const c=fanCells[i];
      if(!c.gap&&c.p===sel&&c.bx1>=vx0&&c.bx0<=vx1&&c.by1>=vy0&&c.by0<=vy1)selCells.push(c);
    }
  }
  const strokeHi=(hi,w)=>{
    ctx.beginPath();
    ctx.arc(0,0,hi.r1,hi.a0r,hi.a1r);
    ctx.arc(0,0,hi.r0,hi.a1r,hi.a0r,true);
    ctx.closePath();
    ctx.strokeStyle=thm.ac;
    ctx.lineWidth=w*invK;
    ctx.stroke();
  };
  if(hovCell)strokeHi(hovCell,1.8);
  for(let i=0;i<selCells.length;i++)strokeHi(selCells[i],2.8);
  if(fanHub&&R0>=minD){
    const hr=fanHub.r;
    ctx.beginPath();ctx.arc(0,0,hr,0,Math.PI*2);
    ctx.fillStyle=thm.card;ctx.fill();
    ctx.strokeStyle=(hoverTree&&hoverTree.kind==='hub')||sel===fanHub.id?thm.ac:thm.line;
    ctx.lineWidth=((hoverTree&&hoverTree.kind==='hub')||sel===fanHub.id?2.5:1.5)*Math.max(1,invK*0.6);
    ctx.stroke();
    if(hr*k>=12){
      ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=thm.ink;
      const isFf=N[fanHub.id]&&N[fanHub.id].ord==='f';
      const topTxt=isFf&&fanHub.ln?fanHub.ln:fanHub.fn;
      const botTxt=isFf&&fanHub.ln?fanHub.fn:fanHub.ln;
      const hubMaxW=hr*1.72;
      ctx.font=`500 16px ${thm.serif}`;
      ctx.fillText(topTxt,0,botTxt?-7:0,hubMaxW);
      if(botTxt){const lnSz=botTxt.length>12?10.5:12;ctx.font=`400 ${lnSz}px ${thm.sans}`;ctx.fillStyle=thm.mut;ctx.fillText(botTxt,0,12,hubMaxW)}
    }
  }
  snapT={x:T.x,y:T.y,k:T.k};snapPad={x:padX,y:padY,W,H};snapLayout='radial';
  cv.style.transform='';
}

function renderPedCanvas(){
  const cv=$('fan-cv');if(!cv)return;
  const {W,H,padX,padY,cw,ch,dpr}=syncTreeCanvas();
  const ctx=cv.getContext('2d');
  const thm=getTheme();
  const ox=T.x+padX,oy=T.y+padY,k=T.k;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,cw,ch);
  ctx.translate(ox,oy);
  ctx.scale(k,k);
  const vx0=-ox/k-24,vy0=-oy/k-24,vx1=(cw-ox)/k+24,vy1=(ch-oy)/k+24;

  // 1. Sibling / family group containers
  for(let i=0;i<pedGroups.length;i++){
    const g=pedGroups[i];
    if(g.x+g.w<vx0||g.x>vx1||g.y+g.h<vy0||g.y>vy1)continue;
    rrect(ctx,g.x,g.y,g.w,g.h,14);
    ctx.fillStyle=thm.dark?'rgba(169,207,198,0.06)':'rgba(46,74,70,0.045)';ctx.fill();
    ctx.save();ctx.setLineDash([4,4]);ctx.strokeStyle=thm.line;ctx.lineWidth=1;ctx.stroke();ctx.restore();
    if(k>=0.28){
      ctx.font=`600 11px ${thm.sans}`;ctx.fillStyle=thm.mut;ctx.textAlign='left';ctx.textBaseline='alphabetic';
      ctx.fillText(g.label,g.lx,g.ly);
    }
  }

  // 2. Orthogonal edges batched by class
  const edgeStyles={
    base:{stroke:thm.edge,alpha:0.42,w:1.5,dash:null},
    fam:{stroke:thm.ac,alpha:0.55,w:1.5,dash:[4,3]},
    desc:{stroke:thm.ac,alpha:0.62,w:1.6,dash:null},
    spouse:{stroke:thm.edge,alpha:0.52,w:1.6,dash:[3,3]}
  };
  for(const clsName in edgeStyles){
    const st=edgeStyles[clsName];
    ctx.save();ctx.beginPath();
    let any=false;
    for(let i=0;i<pedEdges.length;i++){
      const e=pedEdges[i];
      if(e.cls!==clsName)continue;
      if(Math.max(e.x0,e.x1)<vx0||Math.min(e.x0,e.x1)>vx1||Math.max(e.y0,e.y1)<vy0||Math.min(e.y0,e.y1)>vy1)continue;
      ctx.moveTo(e.x0,e.y0);ctx.lineTo(e.x1,e.y1);any=true;
    }
    if(any){
      ctx.strokeStyle=st.stroke;ctx.globalAlpha=st.alpha;ctx.lineWidth=Math.max(st.w,0.9/k);
      if(st.dash)ctx.setLineDash(st.dash);
      ctx.stroke();
    }
    ctx.restore();
  }
  if(pedDots.length&&k>=0.25){
    ctx.fillStyle=thm.ac;ctx.globalAlpha=0.85;
    for(let i=0;i<pedDots.length;i++){
      const d=pedDots[i];
      if(d.x<vx0||d.x>vx1||d.y<vy0||d.y>vy1)continue;
      ctx.beginPath();ctx.arc(d.x,d.y,d.r,0,Math.PI*2);ctx.fill();
    }
    ctx.globalAlpha=1;
  }

  // 3. Generation column headers
  if(k>=0.28){
    ctx.font=`600 11.5px ${thm.sans}`;ctx.fillStyle=thm.mut;ctx.textAlign='center';ctx.textBaseline='alphabetic';
    for(let i=0;i<pedGenHdrs.length;i++){
      const h=pedGenHdrs[i];
      if(h.x<vx0-120||h.x>vx1+120||h.y<vy0-40||h.y>vy1+40)continue;
      ctx.fillText(h.text,h.x,h.y);
    }
  }

  // 4. Cards via Spatial Grid (O(visible)!)
  const gx0=Math.floor(vx0/PED_CELL),gx1=Math.floor(vx1/PED_CELL),gy0=Math.floor(vy0/PED_CELL),gy1=Math.floor(vy1/PED_CELL);
  const drawn=new Set();
  for(let gx=gx0;gx<=gx1;gx++)for(let gy=gy0;gy<=gy1;gy++){
    const bucket=pedCardGrid&&pedCardGrid.get(gx+','+gy);
    if(!bucket)continue;
    for(let i=0;i<bucket.length;i++){
      const c=bucket[i];
      if(drawn.has(c))continue;
      drawn.add(c);
      if(c.x+c.w<vx0||c.x>vx1||c.y+c.h<vy0||c.y>vy1)continue;
      const isSel=!c.gap&&c.id===sel,isHov=hoverTree&&hoverTree.card===c;
      const isDim=legFilter&&(legFilter.startsWith('__gap_')?(c.gapKind!==legFilter.slice(6)):(c.gap||!matchesLegFilter(c.id,c.st,c.col,c.np)));
      if(isDim)ctx.globalAlpha=0.3;
      if(k<0.18){
        ctx.fillStyle=c.gap?(thm.dark?'rgba(236,235,228,0.06)':'rgba(31,33,29,0.06)'):colOf(c.fill);
        ctx.fillRect(c.x,c.y,c.w,c.h);
        if(isSel){ctx.strokeStyle=thm.ac;ctx.lineWidth=2.5/k;ctx.strokeRect(c.x,c.y,c.w,c.h)}
        if(isDim)ctx.globalAlpha=1;
        continue;
      }
      paintPedCard(ctx,c,thm,k,isSel,isHov,schedPlace);
      if(isDim)ctx.globalAlpha=1;
    }
  }

  // 5. Expand/collapse toggle pills via Spatial Grid
  if(k>=0.30&&pedToggleGrid){
    const tDrawn=new Set();
    ctx.textAlign='center';ctx.textBaseline='middle';
    for(let gx=gx0;gx<=gx1;gx++)for(let gy=gy0;gy<=gy1;gy++){
      const bucket=pedToggleGrid.get(gx+','+gy);
      if(!bucket)continue;
      for(let i=0;i<bucket.length;i++){
        const tg=bucket[i];
        if(tDrawn.has(tg))continue;
        tDrawn.add(tg);
        if(tg.x+tg.w<vx0||tg.x>vx1||tg.y+tg.h<vy0||tg.y>vy1)continue;
        const isHov=hoverTree&&hoverTree.toggle===tg;
        rrect(ctx,tg.x,tg.y,tg.w,tg.h,tg.h/2);
        const filled=tg.closed||tg.open;
        ctx.fillStyle=filled?(isHov?thm.ink:thm.ac):thm.card;ctx.fill();
        ctx.strokeStyle=filled?thm.ac:(isHov?thm.ac:thm.line);ctx.lineWidth=1.2;ctx.stroke();
        ctx.font=`600 ${tg.kind==='fam'?10.5:11.5}px ${thm.sans}`;
        ctx.fillStyle=filled?thm.aci:thm.ink;
        ctx.fillText(tg.label,tg.x+tg.w/2,tg.y+tg.h/2+0.5);
      }
    }
  }
  snapT={x:T.x,y:T.y,k:T.k};snapPad={x:padX,y:padY,W,H};snapLayout='tree';
  cv.style.transform='';
}

function hitFan(wx,wy){
  const d=Math.hypot(wx,wy);
  if(fanHub&&d<=fanHub.r)return {kind:'hub',id:fanHub.id,title:dispName(fanHub.id)};
  let g=0;
  for(let i=1;i<fanRad.length;i++){if(d>=fanRad[i-1]&&d<=fanRad[i]){g=i;break}}
  if(!g||!fanRings[g]||!fanRings[g].length)return null;
  let ang=Math.atan2(wy,wx)*180/Math.PI;
  while(ang<A0)ang+=360;
  while(ang>A1)ang-=360;
  if(ang<A0||ang>A1)return null;
  const ring=fanRings[g];
  let lo=0,hi=ring.length-1;
  while(lo<=hi){
    const mid=(lo+hi)>>1,c=ring[mid];
    if(ang<c.a0)hi=mid-1;
    else if(ang>c.a1)lo=mid+1;
    else{
      if(d>c.r1)return null;
      const extraTip=c.gap?'':(colorBy==='career'?careerProfile(N[c.p]).roles.slice(0,2).map(r=>r.role).join(' · '):colorBy==='media'?mediaTip(N[c.p]):'');
      const title=c.gap
        ?`${gapBadge(c.gapKind)} — ${tr(`Parents of ${dispName(c.of)}`,`Padres de ${dispName(c.of)}`)}`
        :`${dispName(c.p)}${rel(c.p)?' ('+rel(c.p)+')':''}${extraTip?' · '+extraTip:''}`;
      return {kind:c.gap?'gap':'cell',id:c.p,of:c.of,cell:c,title};
    }
  }
  return null;
}
function hitPed(wx,wy){
  const gx=Math.floor(wx/PED_CELL),gy=Math.floor(wy/PED_CELL),key=gx+','+gy;
  if(T.k>=0.30&&pedToggleGrid){
    const tb=pedToggleGrid.get(key);
    if(tb)for(let i=tb.length-1;i>=0;i--){
      const tg=tb[i];
      if(wx>=tg.x&&wx<=tg.x+tg.w&&wy>=tg.y&&wy<=tg.y+tg.h)return {kind:tg.kind,id:tg.id,toggle:tg,title:tg.title};
    }
  }
  if(pedCardGrid){
    const cb=pedCardGrid.get(key);
    if(cb)for(let i=cb.length-1;i>=0;i--){
      const c=cb[i];
      if(wx>=c.x&&wx<=c.x+c.w&&wy>=c.y&&wy<=c.y+c.h){
        const extraTip=c.gap?'':(colorBy==='career'?careerProfile(N[c.id]).roles.slice(0,2).map(r=>r.role).join(' · '):colorBy==='media'?mediaTip(N[c.id]):'');
        return {kind:c.gap?'gap':'card',id:c.id,of:c.of,card:c,title:extraTip?`${c.title} · ${extraTip}`:c.title};
      }
    }
  }
  return null;
}
function hitTreeAt(clientX,clientY){
  const stage=$('fan')||$('fan-cv');if(!stage)return null;
  const r=stage.getBoundingClientRect();
  const wx=(clientX-r.left-T.x)/T.k,wy=(clientY-r.top-T.y)/T.k;
  return layout==='tree'?hitPed(wx,wy):hitFan(wx,wy);
}
function hideTreeTip(){const tp=$('tree-tip');if(tp)tp.classList.remove('on');hidePeek()}
function showTreeTip(hit,cx,cy){
  const tp=$('tree-tip');if(!tp||!hit||!hit.title)return hideTreeTip();
  if((hit.kind==='cell'||hit.kind==='card'||hit.kind==='hub')&&N[hit.id]){
    tp.classList.remove('on');
    const extra=hit.kind==='hub'?'':colorBy==='career'?careerProfile(N[hit.id]).roles.slice(0,2).map(r=>r.role).join(' · '):colorBy==='media'?mediaTip(N[hit.id]):'';
    return showPeek(hit.id,{left:cx+6,right:cx+6,top:cy-14,bottom:cy+14,height:28},false,extra);
  }
  hidePeek();
  tp.textContent=hit.title;
  tp.style.left=Math.max(110,Math.min(innerWidth-110,cx))+'px';
  tp.style.top=Math.max(54,cy)+'px';
  tp.classList.add('on');
}

function recolorChart(){
  visLeg=new Map();
  if(layout==='tree'){
    for(let i=0;i<pedCards.length;i++){
      const c=pedCards[i];if(c.gap)continue;
      c.fill=c.isRoot&&colorBy==='branch'?'var(--card)':cellFill(c.id,c.st,c.col,c.np);
    }
  }else{
    for(let i=0;i<fanCells.length;i++){
      const c=fanCells[i];if(c.gap)continue;
      c.fill=cellFill(c.p,c.st,c.col,c.np);
    }
    buildFanSectors();
  }
  place(false);
  renderLegend(true);
}
function drawChart(anim=true){treeDirty=false;visLeg=new Map();document.querySelectorAll('#layout button').forEach(b=>b.classList.toggle('on',b.dataset.ly===layout));requestAnimationFrame(()=>syncSlider($('layout')));if(layout==='tree')pedigree(anim);else fan(anim)}
let placeRaf=0,placeFastFlag=false,fanAnimRaf=0;
function stopFanAnim(){if(fanAnimRaf){cancelAnimationFrame(fanAnimRaf);fanAnimRaf=0}}
function schedSettle(){clearTimeout(settleTimer);settleTimer=setTimeout(()=>{settleTimer=0;if(view==='tree')place(false)},75)}
function place(activeGesture=false){
  if(!activeGesture){clearTimeout(settleTimer);settleTimer=0}
  if(layout==='tree')renderPedCanvas();else renderFanCanvas(activeGesture);
}
function placeFast(){
  const cv=$('fan-cv'),stage=$('fan');
  const W=(stage&&stage.clientWidth)||innerWidth,H=(stage&&stage.clientHeight)||innerHeight;
  if(cv&&snapT&&snapLayout===layout&&snapPad.W===W&&snapPad.H===H){
    const s=T.k/snapT.k;
    const tx=T.x-snapT.x*s+snapPad.x*(1-s);
    const ty=T.y-snapT.y*s+snapPad.y*(1-s);
    const xL=-snapPad.x+tx,xR=xL+(W+2*snapPad.x)*s;
    const yT=-snapPad.y+ty,yB=yT+(H+2*snapPad.y)*s;
    if(s<=1.45&&s>=0.68&&xL<=0.5&&xR>=W-0.5&&yT<=0.5&&yB>=H-0.5){
      cv.style.transform=`translate3d(${tx.toFixed(2)}px,${ty.toFixed(2)}px,0) scale(${s.toFixed(5)})`;
      schedSettle();
      return;
    }
  }
  place(true);
  schedSettle();
}
function schedPlace(fast=false){
  if(!fast)placeFastFlag=false;
  else if(!placeRaf)placeFastFlag=true;
  if(!placeRaf)placeRaf=requestAnimationFrame(()=>{const f=placeFastFlag;placeRaf=0;placeFastFlag=false;if(f)placeFast();else place(false)});
}
function animateFanTo(target,dur=320){
  stopFanAnim();
  if(REDUCED()||dur<=0){T={...target};place(false);return}
  const W=$('fan').clientWidth||innerWidth,H=$('fan').clientHeight||innerHeight;
  const k0=T.k,k1=target.k,wx0=(W/2-T.x)/k0,wy0=(H/2-T.y)/k0,wx1=(W/2-target.x)/k1,wy1=(H/2-target.y)/k1;
  const t0=performance.now();
  const step=now=>{
    const p=Math.min(1,(now-t0)/dur),e=easeOut(p);
    const k=k0*Math.pow(k1/k0,e),wx=wx0+(wx1-wx0)*e,wy=wy0+(wy1-wy0)*e;
    T.k=k;T.x=W/2-wx*k;T.y=H/2-wy*k;
    if(p<1){placeFast();fanAnimRaf=requestAnimationFrame(step)}else{fanAnimRaf=0;place(false)}
  };
  fanAnimRaf=requestAnimationFrame(step);
}
function fit(animate=false){const W=$('fan').clientWidth||innerWidth,H=$('fan').clientHeight||innerHeight,small=W<860,top=small?112:76,bot=small?122:82,side=small?12:28;
  const fullK=Math.min((W-2*side)/box.w,(H-top-bot)/box.h,2.2);
  let target;
  if(layout==='tree'&&focusPos&&fullK<0.62){
    const k=Math.max(0.75,Math.min(1.0,(W-2*side)/(small?480:1040)));
    target={k,x:side-focusPos.x*k,y:top+(H-top-bot)/2-focusPos.y*k};
  }else{
    const k=layout==='tree'?Math.min(fullK,1.15):fullK;
    target={k,x:W/2-box.cx*k,y:top+(H-top-bot)/2-box.cy*k};
  }
  if(animate)animateFanTo(target,340);else{stopFanAnim();T=target;place(false)}}
function zoomFan(f,cx=innerWidth/2,cy=innerHeight/2,animate=false){const k=Math.max(.03,Math.min(40,T.k*f));f=k/T.k;const target={x:cx-(cx-T.x)*f,y:cy-(cy-T.y)*f,k};if(animate)animateFanTo(target,220);else{stopFanAnim();T=target;schedPlace(true)}}
gestures($('fan-cv'),(dx,dy)=>{hideTreeTip();T.x+=dx;T.y+=dy;schedPlace(true)},(f,cx,cy)=>{hideTreeTip();zoomFan(f,cx,cy,false)},stopFanAnim,e=>{
  const hit=hitTreeAt(e.clientX,e.clientY);
  if(!hit)return;
  toggleOpts(false);toggleLegMenu(false);hideTreeTip();
  if(hit.kind==='exp')return toggleBranch(hit.id);
  if(hit.kind==='fam')return toggleFam(hit.id);
  if(hit.kind==='desc')return toggleDesc(hit.id);
  if(hit.kind==='gap')return gapPanel(hit.of);
  if(hit.id)return go('tree',hit.id);
});
$('fan-cv').addEventListener('pointermove',e=>{
  if(e.pointerType!=='mouse'||$('fan-cv').classList.contains('panning'))return;
  const hit=hitTreeAt(e.clientX,e.clientY);
  const changed=(hit?.cell!==hoverTree?.cell)||(hit?.card!==hoverTree?.card)||(hit?.toggle!==hoverTree?.toggle)||(hit?.kind!==hoverTree?.kind);
  hoverTree=hit;
  $('fan-cv').classList.toggle('hover',Boolean(hit));
  if(hit)showTreeTip(hit,e.clientX,e.clientY);else hideTreeTip();
  if(changed)schedPlace();
});
$('fan-cv').addEventListener('pointerleave',()=>{if(hoverTree){hoverTree=null;$('fan-cv').classList.remove('hover');hideTreeTip();schedPlace()}});

/* ---------- lightbox ---------- */
let lbList=[],lbIdx=0,lbZ=1,lbX=0,lbY=0,lbTimer=0,lbLiveT=0,lbTab='inspect',lbTxtMode='trans',lbActiveCo=null,lbPendingBox=null,lbHistory=[];
function isDocItem(it){
  return Boolean(it&&it.u);
}
function peopleInDoc(u,fallbackId){
  const out=[];const seen=new Set();
  const add=pid=>{if(pid&&N[pid]&&!seen.has(pid)){seen.add(pid);out.push(pid)}};
  const ann=ANNOT[u];
  if(ann&&ann.people)ann.people.forEach(add);
  add(fallbackId);
  for(let k=0;k<ids.length;k++){
    const pid=ids[k],med=N[pid].med;
    if(med&&med.some(m=>m.u===u))add(pid);
  }
  return out;
}
function sourcesForDoc(u){
  const out=[];
  for(const k in S){
    const s=S[k];
    if(s.u===u||(s.l&&s.l.includes(u)))out.push(s);
  }
  return out;
}
function clampLb(){
  const img=$('lb-img'),st=$('lb-stage');
  if(!img||!st||lbZ<=1){lbX=0;lbY=0;return}
  const bw=img.offsetWidth||0,bh=img.offsetHeight||0;
  const sw=st.clientWidth||innerWidth,sh=st.clientHeight||innerHeight;
  const mx=Math.max(0,(bw*lbZ-sw)/2+48),my=Math.max(0,(bh*lbZ-sh)/2+48);
  lbX=Math.max(-mx,Math.min(mx,lbX));
  lbY=Math.max(-my,Math.min(my,lbY));
}
function applyLb(instant=false){
  const wrap=$('lb-wrap'),img=$('lb-img'),lb=$('lb');
  if(lbZ<=1.01){lbZ=1;lbX=0;lbY=0}
  else{img.classList.remove('lb-pop','lb-next','lb-prev');clampLb()}
  if(instant){lb.classList.add('live');clearTimeout(lbLiveT);lbLiveT=setTimeout(()=>lb.classList.remove('live'),120)}
  if(wrap)wrap.style.transform=`translate3d(${lbX.toFixed(1)}px,${lbY.toFixed(1)}px,0) scale(${lbZ.toFixed(3)})`;
  lb.classList.toggle('zoomed',lbZ>1);
  $('lb-zr').textContent=Math.round(lbZ*100)+'%';
  if($('lb-zo'))$('lb-zo').disabled=lbZ<=1.01;
  if($('lb-zi'))$('lb-zi').disabled=lbZ>=5.99;
}
function zoomLb(f,cx,cy,instant=false){
  const nz=Math.max(1,Math.min(6,lbZ*f));
  if(nz<=1.01){lbZ=1;lbX=0;lbY=0;return applyLb(instant)}
  if(cx!==undefined&&cy!==undefined){
    const r=$('lb-stage').getBoundingClientRect();
    const ox=cx-(r.left+r.width/2),oy=cy-(r.top+r.height/2);
    const ratio=nz/lbZ;
    lbX=ox-(ox-lbX)*ratio;lbY=oy-(oy-lbY)*ratio;
  }
  lbZ=nz;applyLb(instant);
}
function hideLbBox(){lbActiveCo=null;const b=$('lb-box');if(b)b.hidden=true;document.querySelectorAll('#lb-side .lb-co.on').forEach(el=>el.classList.remove('on'))}
function focusLbBox(box,coId=null){
  const img=$('lb-img'),st=$('lb-stage'),b=$('lb-box');
  if(!box||box.length!==4||!img||!st||!b)return;
  if(coId&&lbActiveCo===coId){hideLbBox();resetLb();return}
  lbActiveCo=coId;
  const [x,y,w,h]=box;
  b.style.left=(x*100)+'%';b.style.top=(y*100)+'%';b.style.width=(w*100)+'%';b.style.height=(h*100)+'%';
  b.hidden=false;
  const applyZoom=()=>{
    requestAnimationFrame(()=>{
      const bw=img.offsetWidth,bh=img.offsetHeight,sw=st.clientWidth||innerWidth,sh=st.clientHeight||innerHeight;
      if(!bw||!bh)return;
      const z=Math.max(1.5,Math.min(5.2,Math.min((sw*0.72)/(bw*Math.max(w,0.06)),(sh*0.72)/(bh*Math.max(h,0.05)))));
      const cx=(x+w/2-0.5)*bw,cy=(y+h/2-0.5)*bh;
      lbZ=z;lbX=-cx*z;lbY=-cy*z;applyLb(false);
    });
  };
  if(img.complete&&img.naturalWidth&&img.offsetWidth)applyZoom();else lbPendingBox={box,coId};
  document.querySelectorAll('#lb-side .lb-co').forEach(el=>el.classList.toggle('on',coId!==null&&el.dataset.co===coId));
}
