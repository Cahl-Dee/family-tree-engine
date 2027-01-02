function _storyMapSvg(blk){
  const pts=blk.points||[];if(pts.length<2)return '';
  const lons=pts.map(p=>p.lon),lats=pts.map(p=>p.lat);
  const midLo=(Math.min(...lons)+Math.max(...lons))/2,midLa=(Math.min(...lats)+Math.max(...lats))/2;
  const kx=Math.max(0.35,Math.cos(midLa*Math.PI/180));
  const spanLo=Math.max(8,(Math.max(...lons)-Math.min(...lons))*1.35);
  const spanLa=Math.max(6,(Math.max(...lats)-Math.min(...lats))*1.55);
  const W=640,H=260,padX=44,padY=34;
  const sc=Math.min((W-padX*2)/(spanLo*kx),(H-padY*2)/spanLa);
  const px=lo=>W/2+(lo-midLo)*kx*sc;
  const py=la=>H/2-(la-midLa)*sc;
  const halfLo=(W/2)/(kx*sc)+6,halfLa=(H/2)/sc+6;
  const lo0=midLo-halfLo,lo1=midLo+halfLo,la0=midLa-halfLa,la1=midLa+halfLa;
  const _decRing=item=>{
    if(Array.isArray(item))return item;
    const out=[];let idx=0,len=item.length,x=0,y=0;
    while(idx<len){
      let b,sh=0,res=0;do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
      x+=(res&1)?~(res>>1):(res>>1);
      sh=0;res=0;do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
      y+=(res&1)?~(res>>1):(res>>1);
      out.push([x*0.01,y*0.01]);
    }
    return out;
  };
  const landPaths=(D.R||[]).map(r=>{
    const coords=_decRing(r);
    if(!coords||!coords.length)return '';
    let hit=false;
    for(let k=0;k<coords.length;k++){const [o,l]=coords[k];if(o>=lo0&&o<=lo1&&l>=la0&&l<=la1){hit=true;break}}
    if(!hit)return '';
    return 'M'+coords.map(([o,l])=>`${px(o).toFixed(1)},${py(l).toFixed(1)}`).join('L')+'Z';
  }).filter(Boolean).join('');
  let arcs='',leaders='',dots='',labels='';
  const arcPts=[];
  for(let k=0;k<pts.length-1;k++){
    const x1=px(pts[k].lon),y1=py(pts[k].lat),x2=px(pts[k+1].lon),y2=py(pts[k+1].lat);
    const mx=(x1+x2)/2,my=Math.min(y1,y2)-Math.min(48,Math.hypot(x2-x1,y2-y1)*0.2);
    arcs+=`<path d="M${x1.toFixed(1)},${y1.toFixed(1)} Q${mx.toFixed(1)},${my.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}" fill="none" stroke="var(--ac)" stroke-width="2.2" stroke-dasharray="5 4" opacity=".85"/>`;
    for(const t of [.18,.34,.5,.66,.82]){
      const u=1-t;
      arcPts.push([u*u*x1+2*u*t*mx+t*t*x2,u*u*y1+2*u*t*my+t*t*y2]);
    }
  }
  const _lblW=s=>{
    let w=8;
    for(const ch of String(s||'')){
      if(/[ilI1.,:;'|!\s]/.test(ch))w+=3.8;
      else if(/[MWmw@]/.test(ch))w+=9.8;
      else if(/[A-Z]/.test(ch))w+=8.0;
      else w+=6.8;
    }
    return w;
  };
  const _segCross=(a,b,c,d)=>{
    const ccw=(p,q,r)=>(r[1]-p[1])*(q[0]-p[0])>(q[1]-p[1])*(r[0]-p[0]);
    return ccw(a,c,d)!==ccw(b,c,d)&&ccw(a,b,c)!==ccw(a,b,d);
  };
  const _segBox=(a,b,box)=>{
    const tl=[box.x0,box.y0],tr=[box.x1,box.y0],bl=[box.x0,box.y1],br=[box.x1,box.y1];
    const inB=p=>p[0]>=box.x0&&p[0]<=box.x1&&p[1]>=box.y0&&p[1]<=box.y1;
    return inB(a)||inB(b)||_segCross(a,b,tl,tr)||_segCross(a,b,tr,br)||_segCross(a,b,br,bl)||_segCross(a,b,bl,tl);
  };
  const LH=15,M=6;
  const nodes=pts.map((pt,idx)=>({pt,idx,x:px(pt.lon),y:py(pt.lat),w:_lblW(pt.label)}));
  const order=[...nodes].sort((a,b)=>(a.y-b.y)||(a.x-b.x)||(a.idx-b.idx));
  const placed=[];
  const makeBox=(cx,cy,w)=>{
    const x0=Math.max(M,Math.min(W-M-w,cx-w/2));
    const y0=Math.max(M,Math.min(H-M-LH,cy-LH/2));
    return {x0,y0,x1:x0+w,y1:y0+LH};
  };
  for(const nd of order){
    const {x,y,w}=nd;
    const peers=nodes.filter(o=>Math.hypot(o.x-x,o.y-y)<45);
    let prefDx=0,prefDy=0;
    if(peers.length>1){
      const cx=peers.reduce((s,o)=>s+o.x,0)/peers.length;
      const cy=peers.reduce((s,o)=>s+o.y,0)/peers.length;
      const dl=Math.hypot(x-cx,y-cy);
      if(dl>0.5){prefDx=(x-cx)/dl;prefDy=(y-cy)/dl}
    }
    const cands=[
      {b:makeBox(x,y-18,w),top:1},
      {b:makeBox(x,y+18,w),top:0},
      {b:makeBox(x-w/2-11,y,w),top:0},
      {b:makeBox(x+w/2+11,y,w),top:0},
      {b:makeBox(x-w/2-7,y-17,w),top:0},
      {b:makeBox(x+w/2+7,y-17,w),top:0},
      {b:makeBox(x-w/2-7,y+17,w),top:0},
      {b:makeBox(x+w/2+7,y+17,w),top:0}
    ];
    for(let step=1;step<=4;step++){
      const d=18+step*18;
      for(let a=0;a<12;a++){
        const ang=-Math.PI/2+(a*Math.PI*2)/12;
        const ux=Math.cos(ang),uy=Math.sin(ang);
        cands.push({b:makeBox(x+ux*(d+Math.abs(ux)*(w/2-4)),y+uy*d,w),top:0});
      }
    }
    let best=null,bestSc=1e18;
    for(const c of cands){
      const b=c.b;
      const lx=Math.max(b.x0,Math.min(b.x1,x)),ly=Math.max(b.y0,Math.min(b.y1,y));
      const dist=Math.hypot(lx-x,ly-y);
      const bcx=(b.x0+b.x1)/2,bcy=(b.y0+b.y1)/2;
      let sc=dist*1.6+Math.hypot(bcx-x,bcy-y)*0.25-(c.top&&peers.length===1?4:0);
      if(prefDx||prefDy){
        const dl=Math.hypot(bcx-x,bcy-y)||1;
        sc-=8*(((bcx-x)/dl)*prefDx+((bcy-y)/dl)*prefDy);
      }
      for(const p of placed){
        const ox=Math.min(b.x1+2,p.b.x1)-Math.max(b.x0-2,p.b.x0);
        const oy=Math.min(b.y1+2,p.b.y1)-Math.max(b.y0-2,p.b.y0);
        if(ox>0&&oy>0)sc+=10000+ox*oy;
        if(dist>13&&p.dist>13&&_segCross([x,y],[lx,ly],[p.x,p.y],[p.lx,p.ly]))sc+=600;
        if(dist>13&&_segBox([x,y],[lx,ly],p.b))sc+=2000;
        if(p.dist>13&&_segBox([p.x,p.y],[p.lx,p.ly],b))sc+=2000;
      }
      for(const o of nodes){
        if(o.x>=b.x0-7&&o.x<=b.x1+7&&o.y>=b.y0-7&&o.y<=b.y1+7)sc+=3000;
      }
      for(const ap of arcPts){
        if(ap[0]>=b.x0-2&&ap[0]<=b.x1+2&&ap[1]>=b.y0-2&&ap[1]<=b.y1+2)sc+=22;
      }
      if(sc<bestSc){bestSc=sc;best={b,x,y,lx,ly,dist,pt:nd.pt}}
    }
    placed.push(best);
  }
  for(const nd of nodes){
    dots+=`<circle cx="${nd.x.toFixed(1)}" cy="${nd.y.toFixed(1)}" r="4.8" fill="var(--ac)" stroke="var(--card)" stroke-width="2"/>`;
  }
  for(const p of placed){
    if(p.dist>13){
      const ux=(p.lx-p.x)/p.dist,uy=(p.ly-p.y)/p.dist;
      const x1=p.x+ux*6.5,y1=p.y+uy*6.5,x2=p.lx-ux*2.5,y2=p.ly-uy*2.5;
      leaders+=`<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="var(--ink)" stroke-opacity=".45" stroke-width="1" stroke-linecap="round"/>`;
    }
    const tx=(p.b.x0+p.b.x1)/2,ty=p.b.y0+11.5;
    labels+=`<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="middle" font-size="11.5" font-weight="600" fill="var(--ink)" stroke="var(--card)" stroke-width="3" paint-order="stroke">${esc(p.pt.label)}</text>`;
  }
  return `<figure class="st-map"><svg viewBox="0 0 ${W} ${H}" aria-label="${esc(locTxt(blk.title))}"><path d="${landPaths}" fill="var(--land)" stroke="var(--line)" stroke-width=".9"/>${arcs}${leaders}${dots}${labels}</svg><figcaption class="st-map-cap"><span>${esc(locTxt(blk.title))}</span></figcaption></figure>`;
}
function _chapterPids(ch){
  const s=new Set();
  if(ch.branch_person&&N[ch.branch_person])s.add(ch.branch_person);
  (ch.blocks||[]).forEach(b=>{
    if(b.type==='p'){
      for(const txt of [b.en||'',b.es||'']){
        const re=/\[\[([^|\]]+)\|/g;let m;while((m=re.exec(txt))!==null)if(N[m[1]])s.add(m[1]);
      }
    }
  });
  return [...s];
}
function _surnameOf(id){
  const n=N[id];if(!n)return '';
  const rawName=String(n.n||'');
  // Prefer explicit birth/maiden surname: "(born X)", "(née X)", or single-word "(Maiden) Married"
  const explicit=rawName.match(/\((?:born|née|nee|maiden)\s+([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ'\-]+(?:\s+[A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ'\-]+)?)\)/i);
  if(explicit)return explicit[1].trim();
  const singleMaiden=rawName.match(/\(([A-ZÁÉÍÓÚÑ][A-Za-zÁÉÍÓÚÑáéíóúñ'\-]+)\)\s+[A-ZÁÉÍÓÚÑ]/);
  if(singleMaiden&&!/^(?:Jr|Sr|II|III|IV|formerly)$/i.test(singleMaiden[1]))return singleMaiden[1].trim();
  const stripSfx=s=>String(s||'').replace(/\s+(?:Jr\.?|Sr\.?|II|III|IV)$/i,'').trim();
  if(n.ln){const cl=stripSfx(n.ln);if(cl)return cl}
  const cleaned=stripSfx(dispName(id).replace(/\([^)]*\)/g,'').trim());
  const parts=cleaned.split(/\s+/);
  return parts[parts.length-1]||cleaned;
}
function _dedupPlaces(list){
  const out=[];
  for(const raw of list){
    const s=String(raw||'').trim();if(!s)continue;
    const f=fold(s).replace(/\s+/g,'');
    const dupIdx=out.findIndex(x=>{
      const xf=fold(x).replace(/\s+/g,'');
      return xf===f||(f.length>=6&&xf.startsWith(f))||(xf.length>=6&&f.startsWith(xf));
    });
    if(dupIdx===-1)out.push(s);
    else if(s.length>out[dupIdx].length&&!s.includes(' '))out[dupIdx]=s;
  }
  return out;
}
function _joinList(items,isEs){
  if(!items||!items.length)return '';
  if(items.length===1)return items[0];
  const last=items[items.length-1];
  const plainLast=last.replace(/\[\[[^|\]]+\|([^\]]+)\]\]/g,'$1').trim();
  const conj=isEs?(/^(?:i|hi)(?!e)/i.test(plainLast)?'e':'y'):'and';
  if(items.length===2)return `${items[0]} ${conj} ${last}`;
  return `${items.slice(0,-1).join(', ')}${isEs?` ${conj} `:', and '}${last}`;
}
function _joinSents(...parts){
  const out=[];
  for(const raw of parts){
    const s=String(raw||'').trim();
    if(!s)continue;
    out.push(/[.!?…"”]$/.test(s)?s:s+'.');
  }
  return out.join(' ');
}
function _shortLoc(loc){
  if(!loc)return '';
  const parts=String(loc).split(',').map(x=>x.trim()).filter(Boolean);
  if(parts.length>=2){
    const last=parts[parts.length-1];
    if(/^(United States|USA|Italy|Italia|Switzerland|Germany|Venezuela)$/i.test(last)){
      if(parts.length>=3){
        if(fold(parts[0])===fold(parts[parts.length-2]))return parts[0];
        return `${parts[0]}, ${parts[parts.length-2]}`;
      }
      return parts[0];
    }
    if(fold(parts[0])===fold(parts[1]))return parts[0];
    return `${parts[0]}, ${parts[1]}`;
  }
  return parts[0]||'';
}
const _TRADE_MAP={
  bracciale:['agricultural day laborer','jornalero agrícola'],
  contadino:['farmer','agricultor'],
  contadina:['farmer','agricultora'],
  calzolaio:['shoemaker','zapatero'],
  filatrice:['spinner','hilandera'],
  muratore:['stonemason','albañil'],
  tinaro:['cooper','tonelero'],
  bovaro:['herdsman','boyero'],
  pastore:['shepherd','pastor'],
  falegname:['carpenter','carpintero'],
  sarto:['tailor','sastre'],
  sarta:['seamstress','costurera'],
  pescatore:['fisherman','pescador'],
  fornaio:['baker','panadero'],
  fabbro:['blacksmith','herrero'],
  commerciante:['merchant','comerciante'],
  casalinga:['homemaker','ama de casa'],
  'al hogar':['homemaker','ama de casa'],
};
function _humanRole(role,isEs){
  const r=String(role||'').trim();if(!r)return '';
  const low=r.toLowerCase();
  if(_TRADE_MAP[low])return isEs?_TRADE_MAP[low][1]:_TRADE_MAP[low][0];
  // Normalize verbose archival roles like "Bracciale (Agricultural Day-Laborer)" or "Peasant Farmer (Contadina)"
  const stripped=low.replace(/\s*\([^)]*\)/g,'').trim();
  if(_TRADE_MAP[stripped])return isEs?_TRADE_MAP[stripped][1]:_TRADE_MAP[stripped][0];
  if(/\b(bracciale|day[- ]laborer)\b/.test(low))return isEs?'jornalero agrícola':'agricultural day laborer';
  if(/\b(contadin[oa]|peasant farmer)\b/.test(low))return isEs?'agricultor':'farmer';
  if(/\b(calzolaio|shoemaker)\b/.test(low))return isEs?'zapatero':'shoemaker';
  if(/\b(filatrice|spinner)\b/.test(low))return isEs?'hilandera':'spinner';
  if(/\b(tinaro|cooper)\b/.test(low))return isEs?'tonelero':'cooper';
  if(/\b(bovaro|ox-driver|herdsman)\b/.test(low))return isEs?'boyero':'herdsman';
  return r;
}
function _branchMigrationPts(brId,brAnc){
  const list=[...brAnc.keys()].filter(k=>N[k]&&!N[k].lv&&!N[k].pub);
  list.sort((a,b)=>(N[a].b||9999)-(N[b].b||9999));
  const pts=[];
  const addPt=(label,ll)=>{
    if(!label||!ll||BROAD_PL.has(label))return;
    if(pts.some(p=>haversineKm([p.lat,p.lon],ll)<55))return;
    pts.push({label:label.split(',')[0].trim(),lat:ll[0],lon:ll[1]});
  };
  for(const k of list){
    const n=N[k];
    if(n.ll&&n.pl)addPt(n.pl,n.ll);
    if(pts.length>=4)break;
  }
  // If birthplaces alone don't show movement, include documented final/death places
  if(pts.length<2){
    for(const k of [...list].reverse()){
      const n=N[k];
      if(n.dll&&n.dpl)addPt(n.dpl,n.dll);
      if(pts.length>=4)break;
    }
  }
  return pts.length>=2?pts:null;
}
function _stripStoryMd(s){
  return String(s||'')
    .replace(/\[([^\]]+)\]\((?:https?:\/\/|documents\/|ancestry\/media\/)[^)]+\)/g,'$1')
    .replace(/\*\*([^*]+)\*\*/g,'$1')
    .replace(/^(?:Family account|Family tradition|Oral history)\s*(?:\([^)]*\))?\s*:\s*/i,'In family memory, ')
    .replace(/^(?:Research note|Note)\s*(?:\([^)]*\))?\s*:\s*/i,'')
    .replace(/\s*\((?:FamilySearch|Ancestry|Find a Grave|DGS|FS|Act #|Acta #|\d{4}\s+(?:marriage |birth |death )?(?:Act|Acta)\s*#|Folio |NYC Marriage |VA BIRLS|naturalization scan|scans? archived|marriage scan|Parrocchia |Ottaiano |Padula |Dec \d{4}|Jan \d{4}|Feb \d{4}|Mar \d{4}|Apr \d{4}|May \d{4}|Jun \d{4}|Jul \d{4}|Aug \d{4}|Sep \d{4}|Oct \d{4}|Nov \d{4})[^)]*\)/gi,'')
    .replace(/\s*\([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3}\)\s*\.?$/,'')
    .replace(/\s+/g,' ')
    .trim();
}
// Only words someone actually set down (here, a stone inscription) may be shown as a quotation
function _pickBranchQuote(info){
  // Quoted headstone inscription
  for(const k of info.nonPub){
    const n=N[k];if(!n||n.lv||!n.no)continue;
    for(const raw of n.no){
      const hm=raw.match(/(?:headstone|marker|stone|epitaph)[^"]*?"([^"]{14,120})"/i);
      if(hm&&!/\d{4}|\//.test(hm[1])){
        const q=hm[1].trim();
        return {
          type:'quote',
          en:`“${q}”`,
          es:`«${q}»`,
          cite:`${dispName(k)}${life(n)?` (${life(n)})`:''}`
        };
      }
    }
  }
  return null;
}
function _pickSpotlightScan(scans){
  const goodCoRx=/birth|marriage|groom|bride|parent|name|occupation|signature|death|baptism|ration|draft|manifest|autobiography|record|entry/i;
  const badCoRx=/header|page number|margin|index/i;
  let best=null,bestSc=-1;
  for(const m of scans){
    if(m.k!=='doc')continue;
    const ann=ANNOT[m.u];
    if(!ann||!Array.isArray(ann.callouts))continue;
    const boxes=ann.callouts.filter(c=>Array.isArray(c.box)&&c.box.length===4);
    if(!boxes.length)continue;
    for(const co of boxes){
      const lbl=co.label?(co.label.en||co.label.es||String(co.label)):'';
      let sc=2;
      if(goodCoRx.test(lbl))sc+=4;
      if(badCoRx.test(lbl))sc-=3;
      if(ann.summary&&(ann.summary.en||ann.summary.es))sc+=2;
      if(sc>bestSc){bestSc=sc;best={m,ann,co}}
    }
  }
  return best;
}
function _cityOnly(loc){
  return String(loc||'').split(',')[0].trim();
}
// Stories place events in their time rather than quoting a year. [en, es], lower case.
function _era(y,intl){
  y=+y;
  if(!y)return null;
  if(y>=1990)return ['in recent decades','en las últimas décadas'];
  if(y>=1960)return [`in the ${Math.floor(y/10)*10}s`,`en los años ${Math.floor(y/10)*10}`];
  if(y>=1946)return ['in the years after the Second World War','en los años que siguieron a la Segunda Guerra Mundial'];
  if(y>=1939)return ['while the Second World War was raging','en plena Segunda Guerra Mundial'];
  if(y>=1930)return ['in the hard years of the Great Depression','en los años duros de la Gran Depresión'];
  if(y>=1919)return ['between the two world wars','entre las dos guerras mundiales'];
  if(y>=1914)return ['while the First World War was raging','en plena Primera Guerra Mundial'];
  if(y>=1880)return intl
    ?['in the great age of the emigrant steamships','en la gran época de los vapores de emigrantes']
    :['in the years before the First World War','en los años anteriores a la Primera Guerra Mundial'];
  if(y>=1840)return ['in the days when steam was overtaking sail','en tiempos en que el vapor desplazaba a la vela'];
  if(y>=1800)return ['in the early 1800s','a comienzos del siglo XIX'];
  return [`in the ${Math.floor(y/100)*100}s`,`en el siglo ${y>=1700?'XVIII':y>=1600?'XVII':'XVI'}`];
}
const _cap=t=>t.charAt(0).toUpperCase()+t.slice(1);
// A war named is worth more than the years someone was in uniform
function _serviceWhen(years,org){
  const m=/^(\d{4})(?:\s*[–-]\s*(\d{4}))?$/.exec(years||'');
  if(!m)return null;
  const a=+m[1],b=+(m[2]||m[1]);
  if(b-a>10)return null;
  const us=/\b(u\.?s\.?|united states|union|confederate)\b/i.test(org||'');
  const wars=[[1861,1865,'the American Civil War','la guerra civil estadounidense',us],
    [1914,1918,'the First World War','la Primera Guerra Mundial',true],
    [1940,1945,'the Second World War','la Segunda Guerra Mundial',true],
    [1950,1953,'the Korean War','la guerra de Corea',us],
    [1965,1973,'the Vietnam War','la guerra de Vietnam',us]];
  const w=wars.find(([x,z,,,ok])=>ok&&a<=z&&b>=x);
  return w?[` during ${w[2]}`,` durante ${w[3]}`]:null;
}
function _narrateJourneys(journeys,youngMigs){
  if(!journeys.length)return null;
  // Deduplicate per person+year, preferring Arrival over Migration
  const byPY=new Map();
  for(const j of journeys){
    const key=`${j[1]}|${j[0]}`;
    const prev=byPY.get(key);
    if(!prev||(j[5]==='Arrival'&&prev[5]!=='Arrival'))byPY.set(key,j);
  }
  const clean=[...byPY.values()].sort((a,b)=>a[0]-b[0]);

  // If all journeys belong to 1 person (or 1 couple), narrate as ONE fluid multi-stop route instead of repeating their name!
  const uniqPeople=[...new Set(clean.map(j=>j[1]))];
  const isCouple=uniqPeople.length===2&&N[uniqPeople[0]]&&(N[uniqPeople[0]].sp||[]).some(([s])=>s===uniqPeople[1]);
  if(uniqPeople.length===1||(isCouple&&clean.length>=3)){
    const stops=[];
    const addStop=(city,yr)=>{
      if(!city)return;
      if(stops.length&&fold(stops[stops.length-1].city)===fold(city))return;
      stops.push({city,yr});
    };
    const coSet=new Set();
    for(const [y,,,loc,orig] of clean){
      const oc=countryOfPlace(orig),dc=countryOfPlace(loc);
      if(oc!=='unk')coSet.add(oc);
      if(dc!=='unk')coSet.add(dc);
      if(!stops.length&&orig)addStop(_cityOnly(orig),null);
      addStop(_cityOnly(loc),y);
    }
    if(stops.length>=2){
      const whoEn=_joinList(uniqPeople.map(k=>`[[${k}|${dispName(k)}]]`),false);
      const whoEs=_joinList(uniqPeople.map(k=>`[[${k}|${dispName(k)}]]`),true);
      const domestic=coSet.size<=1;
      const coCode=[...coSet][0];
      const coNameEn=domestic&&coCode&&COUNTRIES[coCode]?` across ${COUNTRIES[coCode][1]}`:'';
      const coNameEs=domestic&&coCode&&COUNTRIES[coCode]?` por ${COUNTRIES[coCode][2]}`:'';
      const firstCity=stops[0].city;
      const restEn=_joinList(stops.slice(1,5).map(s=>s.city),false);
      const restEs=_joinList(stops.slice(1,5).map(s=>s.city),true);
      const era=_era((stops.slice(1).find(s=>s.yr)||{}).yr,!domestic);
      const leadEn=stops.length===2
        ?`${era?_cap(era[0]):'In time'}, ${whoEn} ${domestic?'moved':'crossed'} from ${firstCity} to ${stops[1].city}.`
        :`${era?`Starting ${era[0]}`:'Over the years'}, ${whoEn} ${domestic?'moved':'traveled'}${coNameEn} from ${firstCity} to ${restEn}.`;
      const leadEs=stops.length===2
        ?`${era?_cap(era[1]):'Con el tiempo'}, ${whoEs} ${uniqPeople.length>1?'se trasladaron':'se trasladó'} de ${firstCity} a ${stops[1].city}.`
        :`${era?_cap(era[1]):'Con los años'}, ${whoEs} ${uniqPeople.length>1?'recorrieron':'recorrió'}${coNameEs} desde ${firstCity} hacia ${restEs}.`;
      const ym=youngMigs[0];
      let ymEn='',ymEs='';
      if(ym&&ym[0]<=18){
        ymEn=`[[${ym[3]}|${first(ym[3])}]] was only ${ym[1]?'':'about '}${ym[0]} years old at the time.`;
        ymEs=`[[${ym[3]}|${first(ym[3])}]] tenía apenas ${ym[1]?'':'unos '}${ym[0]} años en ese momento.`;
      }
      return {en:_joinSents(leadEn,ymEn),es:_joinSents(leadEs,ymEs)};
    }
  }

  // Group by year + destination city so families traveling together read as one wave
  const waves=[];
  for(const j of clean){
    const [y,k,,loc,orig]=j;
    const dShort=_shortLoc(loc);
    const oShort=_shortLoc(orig);
    const oc=countryOfPlace(orig),dc=countryOfPlace(loc);
    const intl=oc!=='unk'&&dc!=='unk'&&oc!==dc;
    const wKey=`${y}|${fold(dShort)}`;
    let w=waves.find(x=>x.key===wKey);
    if(!w){w={key:wKey,y,dest:dShort,orig:oShort,intl,people:[]};waves.push(w)}
    if(!w.people.includes(k))w.people.push(k);
    if(!w.orig&&oShort)w.orig=oShort;
    if(intl)w.intl=true;
  }
  const pick=waves.slice(0,1);
  const w=pick[0],two=w.people.slice(0,2),more=w.people.length-two.length;
  const names=es=>_joinList([...two.map(k=>`[[${k}|${dispName(k)}]]`),...(more>0?[es?'otros familiares':'others in the family']:[])],es);
  const many=w.people.length>1;
  const era=_era(w.y,w.intl)||[`in ${w.y}`,`en ${w.y}`];
  const leadEn=`${_cap(era[0])}, ${names(false)} ${w.intl?(many?'made the crossing':'crossed'):'moved'}${w.orig?` from ${w.orig}`:''}${w.dest?` to ${w.dest}`:''}.`;
  const leadEs=`${_cap(era[1])}, ${names(true)} ${w.intl?(many?'cruzaron':'cruzó'):(many?'se mudaron':'se mudó')}${w.orig?` desde ${w.orig}`:''}${w.dest?` hacia ${w.dest}`:''}.`;
  const ym=youngMigs[0];
  let ymEn='',ymEs='';
  if(ym&&ym[0]<=18){
    ymEn=`[[${ym[3]}|${first(ym[3])}]] was only ${ym[1]?'':'about '}${ym[0]} years old when making that journey.`;
    ymEs=`[[${ym[3]}|${first(ym[3])}]] tenía apenas ${ym[1]?'':'unos '}${ym[0]} años al emprender ese viaje.`;
  }
  return {en:_joinSents(leadEn,ymEn),es:_joinSents(leadEs,ymEs)};
}
// Military service, told as a few moments rather than a roll call. A hand-written
// careers[].story ({en,es}) wins over the plain sentence built from org and years.
const _SERVICE_RX=/\b(army|navy|marine|marines|air force|coast guard|infantry|regiment|artillery|cavalry|soldier|sailor|militar\w*|ej[eé]rcito|esercito|armada)\b/i;
const _FELL_RX=/\bkilled (?:in (?:action|combat|battle)|on the)\b|\bdied (?:in|of wounds from) (?:action|combat|battle)\b/i;
function _serviceOrg(org,isEs){
  const o=String(org||'').replace(/\s*\([^)]*\)/g,'').split(/[,;\/—]| – /)[0].trim();
  if(!o)return '';
  if(!isEs)return ` in the ${o.replace(/^the\s+/i,'')}`;
  if(/^(?:u\.?s\.?|united states) army$/i.test(o))return ' en el Ejército de EE. UU.';
  if(/^(?:u\.?s\.?|united states) navy$/i.test(o))return ' en la Marina de EE. UU.';
  if(/marine corps/i.test(o))return ' en el Cuerpo de Marines de EE. UU.';
  return ` en las fuerzas armadas (${o})`;
}
function _narrateService(info){
  // Those who served are often a brother or a husband of someone in the line, not an ancestor
  const circle=new Set(info.nonPub);
  for(const k of info.nonPub){
    for(const s of sibs(k))if(N[s]&&!N[s].pub)circle.add(s);
    for(const [s] of N[k].sp||[])if(N[s]&&!N[s].pub)circle.add(s);
  }
  const found=[];
  for(const k of circle){
    const n=N[k];if(!n||n.lv||n.u13)continue;
    const mil=(n.cr||[]).filter(c=>{
      const t=`${c.role||''} ${c.org||''}`;
      return _SERVICE_RX.test(t)&&!/navy yard|police/i.test(t);
    });
    if(!mil.length)continue;
    const c=mil.find(x=>x.story&&x.story.en)||mil.find(x=>x.org)||mil[0];
    const told=Boolean(c.story&&c.story.en),fell=mil.some(x=>_FELL_RX.test(x.summary||''));
    found.push({k,c,told,fell,sc:(told?4:0)+(fell?3:0)+(c.org?1:0)});
  }
  if(!found.length)return null;
  found.sort((a,b)=>b.sc-a.sc||(N[a.k].b||9999)-(N[b.k].b||9999));
  const pick=found.slice(0,2);
  const say=(f,isEs)=>{
    if(f.told)return isEs?(f.c.story.es||f.c.story.en):f.c.story.en;
    const kin=rel(f.k);
    const who=`[[${f.k}|${dispName(f.k)}]]${kin?` (${kin})`:''}`,org=_serviceOrg(f.c.org,isEs);
    const war=_serviceWhen(f.c.years,f.c.org);
    const yrs=war?war[isEs?1:0]:(/^\d{4}(?:\s*[–-]\s*\d{4})?$/.test(f.c.years||'')?` (${f.c.years})`:'');
    if(f.fell)return isEs?`${who} murió en combate${yrs}.`:`${who} was killed in action${yrs}.`;
    return (isEs?`${who} sirvió${org||' como militar'}${yrs}.`:`${who} served${org||' in uniform'}${yrs}.`).replace(/\.\.$/,'.');
  };
  const more=found.length>pick.length;
  return {
    en:_joinSents(...pick.map(f=>say(f,false)),more?'Others in this family wore a uniform too.':''),
    es:_joinSents(...pick.map(f=>say(f,true)),more?'Otros de esta familia también vistieron uniforme.':'')
  };
}
// A town means little on its own: say where it is the first time a chapter goes to that country.
// Wording comes from site_rules.json "place_context"; otherwise the country in the records.
let _placeIdx=null;
function _places(){
  if(_placeIdx)return _placeIdx;
  const towns=new Map(),custom=C.placeContext||{};
  for(const k in N)for(const raw of [N[k].bp,N[k].pl,N[k].bur]){
    const parts=String(raw||'').split(',').map(x=>x.trim()).filter(Boolean);
    const co=countryOfPlace(raw),town=parts[0];
    // Records also hold "of, Bern" and "about 1790"; a town is a capitalised name
    if(!town||town.length<3||!/^\p{Lu}/u.test(town)||/^(of|near|about|prob)\b/i.test(town)||!COUNTRIES[co]||co==='unk')continue;
    let t=towns.get(town);
    if(!t){
      // US towns are already followed by their state; countries and regions need no gloss
      const named=parts.length>1&&co!=='us'&&!BROAD_PL.has(town);
      t={co,tails:new Set(),en:named?`in ${COUNTRIES[co][1]}`:'',es:named?`en ${COUNTRIES[co][2]}`:''};
      towns.set(town,t);
    }
    parts.slice(1).forEach(x=>t.tails.add(x));
  }
  for(const [town,v] of Object.entries(custom)){
    const t=towns.get(town)||{co:countryOfPlace(`${town}, ${v.en||''}`),tails:new Set()};
    towns.set(town,{...t,en:v.en||'',es:v.es||v.en||'',about:v.about,cue:v.cue,photo:v.photo});
  }
  const esc_=x=>x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const alt=list=>[...list].sort((a,b)=>b.length-a.length).map(esc_).join('|');
  const glossed=[...towns].filter(([,t])=>t.en);
  const tails=new Set(glossed.flatMap(([,t])=>[...t.tails]));
  const tail=tails.size?`(?:, (?:${alt(tails)})(?![\\p{L}]))*`:'';
  return _placeIdx={towns,rx:glossed.length?new RegExp(`(?<![\\p{L}])(${alt(glossed.map(([n])=>n))})(?![\\p{L}])(${tail})`,'gu'):null};
}
// Put a line straight after the sentence that first names the town
function _after(text,town,line){
  const end=/(?<!\b(?:St|Sr|Jr|Mr|Mrs|Dr|U|S|Mt))[.!?](?=\s|$)/g;
  end.lastIndex=Math.max(0,text.indexOf(town))+town.length;
  const m=end.exec(text);
  const at=m?m.index+1:text.length;
  return `${text.slice(0,at)} ${line}${text.slice(at)}`;
}
// One short line about a town, at most two a chapter, never repeating what the text already says
function _paintPlaces(blocks,rx,towns){
  const said=blocks.map(b=>`${b.en||''} ${(b.caption&&b.caption.en)||''}`).join(' ').toLowerCase();
  const used=new Set();
  return blocks.map(b=>{
    if(b.type!=='p'||used.size>=2)return b;
    const hit=[...b.en.replace(/\[\[[^\]]*\]\]/g,'').matchAll(rx)].map(m=>m[1]).find(n=>{
      const t=towns.get(n);
      return t.about&&!used.has(n)&&!(t.cue&&said.includes(t.cue.toLowerCase()));
    });
    if(!hit)return b;
    used.add(hit);
    const a=towns.get(hit).about;
    return {...b,en:_after(b.en,hit,a.en),es:_after(b.es,hit,a.es||a.en)};
  });
}
function _orientPlaces(blocks){
  const {towns,rx}=_places();
  if(!rx)return blocks;
  return _paintPlaces(['en','es'].reduce((out,lang)=>{
    const done=new Set();
    return out.map(b=>{
      if(b.type!=='p')return b;
      // Never rewrite inside a [[person|label]] link
      const text=b[lang].split(/(\[\[[^\]]*\]\])/).map((seg,i)=>i%2?seg:seg.replace(rx,(m,town,tail,at,whole)=>{
        const t=towns.get(town);
        const country=COUNTRIES[t.co]&&COUNTRIES[t.co][lang==='es'?2:1];
        if(done.has(t.co)||(country&&whole.slice(0,at).includes(country))){done.add(t.co);return m}
        done.add(t.co);
        const after=whole.slice(at+m.length);
        return `${town}, ${t[lang]}${/^ [\p{L}(]/u.test(after)?',':''}`;
      })).join('');
      return {...b,[lang]:text};
    });
  },blocks),rx,towns);
}
// One town photo per generated chapter, never one the reader's story already shows
function _placePhoto(blocks,shown){
  const {towns,rx}=_places();
  if(!rx)return blocks;
  for(let i=0;i<blocks.length;i++){
    if(blocks[i].type!=='p')continue;
    const town=[...blocks[i].en.replace(/\[\[[^\]]*\]\]/g,'').matchAll(rx)].map(m=>m[1]).find(n=>{
      const p=towns.get(n).photo;
      return p&&!shown.has(p.url);
    });
    if(!town)continue;
    const photo=towns.get(town).photo;
    shown.add(photo.url);
    return [...blocks.slice(0,i+1),{type:'scene',...photo},...blocks.slice(i+1)];
  }
  return blocks;
}
// The first steamship crossing a reader meets gets a note on the voyage, and a picture of it
function _crossing(blocks,shown){
  const note=C.crossingNote;
  if(!note||shown.has('crossing'))return blocks;
  const i=blocks.findIndex(b=>b.type==='p'&&/great age of the emigrant steamships/i.test(b.en));
  if(i<0)return blocks;
  shown.add('crossing');
  const p={...blocks[i],en:`${blocks[i].en} ${note.en}`,es:`${blocks[i].es} ${note.es}`};
  const photo=note.photo&&!shown.has(note.photo.url)?note.photo:null;
  if(photo)shown.add(photo.url);
  return [...blocks.slice(0,i),p,...(photo?[{type:'scene',...photo}]:[]),...blocks.slice(i+1)];
}
function _autoBranchChapter(brId,brAnc,direct,badgeLabel,partnerId=null,viewerId=null){
  const bn=N[brId];if(!bn)return null;
  const pn=partnerId&&N[partnerId]?N[partnerId]:null;
  const info=_analyzeLine(brId,brAnc);
  const {allIds,nonPub,confWalk,oldestConf,longLived,chameleon,journeys,youngMigs,bigFams,bestDyn}=info;
  const yrs=nonPub.map(k=>N[k].b).filter(y=>y&&y>=1550);
  const minY=yrs.length?Math.min(...yrs):null,maxY=yrs.length?Math.max(...yrs):null;
  const years=minY?(maxY&&maxY!==minY?`${minY}–${maxY}`:String(minY)):'';
  const earlyId=oldestConf||nonPub.filter(k=>N[k].b&&N[k].b>=1550).sort((a,b)=>N[a].b-N[b].b)[0];
  const plCnt={};
  nonPub.forEach(k=>{if(N[k].pl&&!BROAD_PL.has(N[k].pl))plCnt[N[k].pl]=(plCnt[N[k].pl]||0)+1});
  const topPl=_dedupPlaces(Object.entries(plCnt).sort((a,b)=>b[1]-a[1]).map(x=>x[0])).slice(0,3);
  const sn=_surnameOf(brId);
  const pSn=pn?_surnameOf(partnerId):'';
  const lineLabel=pn&&pSn&&fold(pSn)!==fold(sn)?`${sn} & ${pSn}`:sn;
  const mPts=_branchMigrationPts(brId,brAnc);

  // Collect distinct human-readable trades across the branch for subtitle & trade arc
  const tradeListEn=[],tradeListEs=[];
  const chronCar=[...info.carAnc].filter(k=>N[k]&&!N[k].lv&&!N[k].pub).sort((a,b)=>(N[a].b||9999)-(N[b].b||9999));
  for(const k of chronCar){
    const r0=(careerProfile(N[k]).roles[0]||{}).role||'';
    if(!r0||r0.length>38)continue;
    const enR=_humanRole(r0,false),esR=_humanRole(r0,true);
    if(enR&&!tradeListEn.some(x=>fold(x)===fold(enR))){tradeListEn.push(enR);tradeListEs.push(esR)}
  }

  // Evocative, varied chapter title & subtitle
  let titleEn,titleEs;
  if(pn&&allIds.length<=4){
    titleEn=`${dispName(brId)} & ${dispName(partnerId)}`;
    titleEs=`${dispName(brId)} y ${dispName(partnerId)}`;
  }else if(mPts&&mPts.length>=2&&mPts[0].label!==mPts[mPts.length-1].label){
    const fromL=mPts[0].label,toL=mPts[mPts.length-1].label;
    if(bestDyn.len>=5){
      titleEn=`${bestDyn.len} Generations in ${fromL}, Then ${toL}: The ${lineLabel} Line`;
      titleEs=`${bestDyn.len} generaciones en ${fromL} rumbo a ${toL}: La línea ${lineLabel}`;
    }else{
      titleEn=`From ${fromL} to ${toL}: The ${lineLabel} Line`;
      titleEs=`De ${fromL} a ${toL}: La línea ${lineLabel}`;
    }
  }else if(bestDyn.len>=4){
    const tp=bestDyn.town.split(',')[0];
    titleEn=`${bestDyn.len} Generations in ${tp}: The ${lineLabel} Line`;
    titleEs=`${bestDyn.len} generaciones en ${tp}: La línea ${lineLabel}`;
  }else if(topPl.length){
    const tp=topPl[0].split(',')[0];
    titleEn=`Roots in ${tp}: The ${lineLabel} Line`;
    titleEs=`Raíces en ${tp}: La línea ${lineLabel}`;
  }else{
    titleEn=`The ${lineLabel} Line`;
    titleEs=`La línea ${lineLabel}`;
  }
  const subPartsEn=[],subPartsEs=[];
  if(tradeListEn.length>=2){
    const tEn=tradeListEn.slice(0,3).map((x,i)=>i===0?x.charAt(0).toUpperCase()+x.slice(1):x.toLowerCase()).join(', ');
    const tEs=tradeListEs.slice(0,3).map((x,i)=>i===0?x.charAt(0).toUpperCase()+x.slice(1):x.toLowerCase()).join(', ');
    subPartsEn.push(tEn);subPartsEs.push(tEs);
  }
  if(topPl.length){subPartsEn.push(topPl.join(' · '));subPartsEs.push(topPl.join(' · '))}
  else if(mPts&&mPts.length>=2){const rt=mPts.map(p=>p.label).join(' → ');subPartsEn.push(rt);subPartsEs.push(rt)}
  const subEn=subPartsEn.length?subPartsEn.join(' · '):'Family roots & stories';
  const subEs=subPartsEs.length?subPartsEs.join(' · '):'Raíces e historia familiar';

  const relStr=rel(brId);
  const brLife=!bn.lv&&life(bn)?` (${life(bn)})`:'';
  const pnLife=pn&&!pn.lv&&life(pn)?` (${life(pn)})`:'';
  const earlyRoleRaw=earlyId&&N[earlyId].cr&&N[earlyId].cr[0]?N[earlyId].cr[0].role:'';
  const earlyCrEn=earlyRoleRaw?`, a ${_humanRole(earlyRoleRaw,false).toLowerCase()}`:'';
  const earlyCrEs=earlyRoleRaw?`, ${_humanRole(earlyRoleRaw,true).toLowerCase()}`:'';
  const earlyPl=earlyId&&N[earlyId].bp?_shortLoc(N[earlyId].bp):'';
  const vAnc=viewerId?(anc[viewerId]||(anc[viewerId]=up(viewerId))):null;

  // Helper: describe a root's immediate human family (parents, spouse, children, especially child leading to viewer)
  const brKids=(kids[brId]||[]).map(([c])=>c).filter(c=>N[c]&&!N[c].u13);
  let bridgeKid=vAnc?brKids.find(c=>vAnc.has(c)):null;
  const brSpId=partnerId||(bn.sp||[]).map(([s])=>s).find(s=>N[s]&&!N[s].u13);
  const brPars=(bn.pa||[]).map(([p])=>p).filter(p=>N[p]);

  // Beat 1: Human opening hook (zero database counts for shallow branches!)
  let openEn='',openEs='',dynEn='',dynEs='';
  // Short lines have no crossing or war to date them, so the opening does
  const bornEra=bn.b?_era(bn.b,false):null;
  const famB=[bn.b,pn&&pn.b].filter(Boolean);
  const famEra=famB.length?_era(Math.min(...famB)+25,false):null;
  if(pn&&allIds.length<=4){
    const sharedKids=(kids[brId]||[]).map(([c])=>c).filter(c=>N[c]&&!N[c].u13&&(kids[partnerId]||[]).some(([c2])=>c2===c));
    const kList=sharedKids.length?sharedKids:brKids;
    const plEn=topPl.length?` with roots in ${_joinList(topPl,false)}`:'';
    const plEs=topPl.length?` con raíces en ${_joinList(topPl,true)}`:'';
    openEn=`[[${brId}|${dispName(brId)}]]${brLife} and [[${partnerId}|${dispName(partnerId)}]]${pnLife}${relStr?` (${relStr.replace(/parent\b/i,'parents')})`:''} built their family together${plEn}${famEra?`, ${famEra[0]}`:''}.`;
    openEs=`[[${brId}|${dispName(brId)}]]${brLife} y [[${partnerId}|${dispName(partnerId)}]]${pnLife} formaron juntos su familia${plEs}${famEra?`, ${famEra[1]}`:''}.`;
    if(kList.length){
      const featured=bridgeKid&&kList.includes(bridgeKid)?bridgeKid:null;
      const bridgeTxtEn=featured?`, among them [[${featured}|${dispName(featured)}]]${rel(featured)?` (${rel(featured)})`:''}`:'';
      const bridgeTxtEs=featured?`, entre ellos [[${featured}|${dispName(featured)}]]${rel(featured)?` (${rel(featured)})`:''}`:'';
      dynEn=kList.length>=2?`Together they raised ${kList.length} children${bridgeTxtEn}.`:`They had one child, [[${kList[0]}|${dispName(kList[0])}]].`;
      dynEs=kList.length>=2?`Juntos criaron ${kList.length} hijos${bridgeTxtEs}.`:`Tuvieron un hijo, [[${kList[0]}|${dispName(kList[0])}]].`;
    }
  }else if(allIds.length<=4){
    const parEn=brPars.length?` was born to ${_joinList(brPars.map(p=>`[[${p}|${dispName(p)}]]`),false)}${topPl.length?` in ${topPl[0]}`:''}`:(topPl.length?` had roots in ${topPl[0]}`:'');
    const parEs=brPars.length?` nació de ${_joinList(brPars.map(p=>`[[${p}|${dispName(p)}]]`),true)}${topPl.length?` en ${topPl[0]}`:''}`:(topPl.length?` tenía raíces en ${topPl[0]}`:'');
    const whenEn=!bornEra?'':brPars.length?`, ${bornEra[0]}`:parEn?`, and was born ${bornEra[0]}`:'';
    const whenEs=!bornEra?'':brPars.length?`, ${bornEra[1]}`:parEs?`, y nació ${bornEra[1]}`:'';
    openEn=`[[${brId}|${dispName(brId)}]]${brLife}${relStr?`, ${relStr},`:''}${parEn||(bornEra?` was born ${bornEra[0]}`:' anchors this branch of the family')}${whenEn}.`;
    openEs=`[[${brId}|${dispName(brId)}]]${brLife}${relStr?`, ${relStr},`:''}${parEs||(bornEra?` nació ${bornEra[1]}`:' da origen a esta rama de la familia')}${whenEs}.`;
    if(brSpId&&brKids.length){
      // Parents, self and partner are already four names; keep the child for the family tree
      if(brPars.length>1)bridgeKid=null;
      const bKidEn=bridgeKid?`, among them [[${bridgeKid}|${dispName(bridgeKid)}]]${rel(bridgeKid)?` (${rel(bridgeKid)})`:''}`:'';
      const bKidEs=bridgeKid?`, entre ellos [[${bridgeKid}|${dispName(bridgeKid)}]]${rel(bridgeKid)?` (${rel(bridgeKid)})`:''}`:'';
      dynEn=brKids.length>=2
        ?`With [[${brSpId}|${dispName(brSpId)}]] came ${brKids.length} children${bKidEn}.`
        :`With [[${brSpId}|${dispName(brSpId)}]] came one child, [[${brKids[0]}|${dispName(brKids[0])}]].`;
      dynEs=brKids.length>=2
        ?`Con [[${brSpId}|${dispName(brSpId)}]] llegaron ${brKids.length} hijos${bKidEs}.`
        :`Con [[${brSpId}|${dispName(brSpId)}]] llegó un hijo, [[${brKids[0]}|${dispName(brKids[0])}]].`;
    }
  }else{
    openEn=(earlyId&&earlyId!==brId
      ?`The furthest back we can follow this line is [[${earlyId}|${dispName(earlyId)}]], born ${N[earlyId].b?`in the ${Math.floor(N[earlyId].b/10)*10}s`:N[earlyId].bt}${earlyPl?` in ${earlyPl}`:''}${earlyCrEn}. From there it runs down the generations to [[${brId}|${dispName(brId)}]]${relStr?`, ${relStr}`:''}.`
      :`This line leads to [[${brId}|${dispName(brId)}]]${relStr?`, ${relStr}`:''}.`);
    openEs=(earlyId&&earlyId!==brId
      ?`Lo más atrás que podemos seguir esta línea es hasta [[${earlyId}|${dispName(earlyId)}]], ${N[earlyId].b?`que nació en la década de ${Math.floor(N[earlyId].b/10)*10}`:`n. ${N[earlyId].bt}`}${earlyPl?` en ${earlyPl}`:''}${earlyCrEs}. Desde ahí desciende generación tras generación hasta [[${brId}|${dispName(brId)}]]${relStr?`, ${relStr}`:''}.`
      :`Esta línea conduce hasta [[${brId}|${dispName(brId)}]]${relStr?`, ${relStr}`:''}.`);
    dynEn=bestDyn.len>=4
      ?(mPts&&mPts.length>=2
        ?`For ${bestDyn.len} unbroken generations, the family stayed rooted in ${bestDyn.town} before migration carried them to ${mPts[mPts.length-1].label}.`
        :`For ${bestDyn.len} unbroken generations, the family remained rooted in ${bestDyn.town}.`)
      :(topPl.length>1?`Over the generations they made their lives in ${_joinList(topPl,false)}.`:'');
    dynEs=bestDyn.len>=4
      ?(mPts&&mPts.length>=2
        ?`Durante ${bestDyn.len} generaciones ininterrumpidas, la familia permaneció arraigada en ${bestDyn.town} antes de que la migración los llevara a ${mPts[mPts.length-1].label}.`
        :`Durante ${bestDyn.len} generaciones ininterrumpidas, la familia permaneció arraigada en ${bestDyn.town}.`)
      :(topPl.length>1?`A lo largo de las generaciones, sus vidas transcurrieron entre ${_joinList(topPl,true)}.`:'');
  }

  const blocks=[{type:'p',en:_joinSents(openEn,dynEn),es:_joinSents(openEs,dynEs)}];

  // Collect local portraits & archive scans (prefer annotated & portraits first)
  const seenU=new Set(),scans=[];
  nonPub.forEach(k=>{
    if(!N[k]||N[k].lv)return;
    (N[k].med||[]).forEach(m=>{if((m.k==='doc'||m.k==='photo')&&!seenU.has(m.u)){seenU.add(m.u);scans.push({...m,i:k})}});
  });
  scans.sort((a,b)=>((ANNOT[b.u]?2:0)+(b.k==='photo'?1:0))-((ANNOT[a.u]?2:0)+(a.k==='photo'?1:0)));

  // Beat 2: Best spotlight document crop (prefer meaningful human callout over generic header)
  const spotPick=_pickSpotlightScan(scans);
  const spotScan=spotPick?spotPick.m:null;
  if(spotPick){
    const {m,ann,co}=spotPick;
    const tEn=(ann.title&&(ann.title.en||ann.title.es))||medTitle(m.t,m.te);
    const tEs=(ann.title&&(ann.title.es||ann.title.en))||medTitle(m.t,m.te);
    const sEn=(ann.summary&&ann.summary.en)||((co.label&&co.label.en)||'');
    const sEs=(ann.summary&&ann.summary.es)||((co.label&&co.label.es)||sEn);
    const capEn=sEn&&sEn.length<190?`${tEn}: ${sEn}`:tEn;
    const capEs=sEs&&sEs.length<190?`${tEs}: ${sEs}`:tEs;
    blocks.push({type:'crop',url:m.u,box:co.box,caption:{en:capEn,es:capEs}});
  }

  // Beat 3: Fluid crossings / domestic moves, then military service
  const jNarr=_narrateJourneys(journeys,youngMigs);
  if(jNarr)blocks.push({type:'p',en:jNarr.en,es:jNarr.es});
  const service=_narrateService(info);
  if(service)blocks.push({type:'p',en:service.en,es:service.es});

  // Beat 4: Pull-quote from real news/court/autobiography, headstone inscription, or eyewitness longevity
  const quoteBlk=_pickBranchQuote(info);
  const autoSources=[];
  const addAutoSrc=sid=>{if(sid&&S[sid]&&!autoSources.includes(sid)&&autoSources.length<6&&!/^fs_/.test(sid))autoSources.push(sid)};
  if(earlyId)(N[earlyId].s||[]).slice(0,2).forEach(addAutoSrc);
  if(quoteBlk){
    blocks.push({type:'quote',en:quoteBlk.en,es:quoteBlk.es,cite:quoteBlk.cite});
  }

  if(mPts){
    const lbl=mPts.map(p=>p.label).join(' → ');
    blocks.push({type:'map',title:{en:lbl,es:lbl},points:mPts});
  }
  const restScans=spotScan?scans.filter(m=>m.u!==spotScan.u):scans;
  if(restScans.length)blocks.push({type:'scans',items:restScans.slice(0,6)});
  return {
    ch:{
      id:'br-'+brId,years,title:{en:titleEn,es:titleEs},subtitle:{en:subEn,es:subEs},
      branch_person:brId,blocks,sources:autoSources,
      ask_prompt:{
        en:`Tell me the full story of the ${lineLabel} branch starting from ${dispName(brId)} — who are the key ancestors, where did they live, and what records do we have?`,
        es:`Cuéntame la historia completa de la rama ${lineLabel} desde ${dispName(brId)}: quiénes son los ancestros clave, dónde vivieron y qué registros tenemos?`
      }
    },
    direct,bpRel:badgeLabel||(pn&&relStr?relStr.replace(/parent\b/i,'parents'):relStr),auto:true
  };
}
function _closeFamilyChapter(viewerId){
  const vn=N[viewerId];if(!vn||vn.u13)return null;
  const isU13=Boolean(vn.u13);
  const parents=(vn.pa||[]).map(([p])=>p).filter(p=>N[p]).sort(byBirthId);
  const spouses=(vn.sp||[]).map(([p])=>p).filter(p=>N[p]);
  const siblings=sibs(viewerId).filter(p=>N[p]);
  const children=(kids[viewerId]||[]).map(([c])=>c).filter(c=>N[c]);
  const grandkids=[];
  children.forEach(c=>(kids[c]||[]).forEach(([g])=>{if(N[g]&&!grandkids.includes(g))grandkids.push(g)}));
  grandkids.sort(byBirthId);
  const vAnc=anc[viewerId]||(anc[viewerId]=up(viewerId));
  const cos=[];
  const coSeen=new Set();
  for(const [k,d] of vAnc){
    if(d>0&&!N[k].pub){
      const c=originOf(N[k]);
      if(c!=='unk'&&COUNTRIES[c]&&!coSeen.has(c)){coSeen.add(c);cos.push(c)}
    }
  }
  const coEn=_joinList(cos.map(c=>COUNTRIES[c][1]),false).replace('United States','the United States');
  const coEs=_joinList(cos.map(c=>COUNTRIES[c][2]),true);
  const earliest=[...vAnc.keys()].filter(k=>k!==viewerId&&N[k]&&!N[k].lv&&!N[k].pub&&N[k].b&&N[k].b>=1550).sort((a,b)=>N[a].b-N[b].b)[0];

  // only a marriage makes someone a "spouse"
  const spouseHead=(v,ids)=>{
    const kind=ids.map(k=>N[v].sp.find(x=>x[0]===k)?.[2]),many=ids.length>1;
    if(kind.every(k=>k==='divorced'||k==='ex'))return many?tr('Former spouses','Ex cónyuges'):tr('Former spouse','Ex cónyuge');
    const part=kind.map(k=>k==='partner');
    if(part.every(Boolean))return many?tr('Partners','Parejas'):tr('Partner','Pareja');
    if(part.some(Boolean))return tr('Spouses & partners','Cónyuges y parejas');
    return many?tr('Spouses','Cónyuges'):tr('Spouse','Cónyuge');
  };
  const groups=[
    parents.length?[tr('Parents','Padres'),parents]:null,
    spouses.length?[spouseHead(viewerId,spouses),spouses]:null,
    siblings.length?[tr('Siblings','Hermanos'),siblings]:null,
    children.length?[tr('Children','Hijos'),children]:null,
    grandkids.length?[tr('Grandchildren','Nietos'),grandkids]:null,
  ].filter(Boolean);

  const sEn=[],sEs=[];
  if(vAnc.size>1){
    sEn.push(`Every story that follows leads here, to ${first(viewerId)}.`);
    sEs.push(`Todas las historias que siguen llegan hasta aquí, hasta ${first(viewerId)}.`);
    const c=earliest?Math.floor(N[earliest].b/100):0;
    const since=c?` to the ${c}00s`:'',sinceEs=c?` hasta el siglo ${['XVI','XVII','XVIII','XIX','XX','XXI'][c-15]}`:'';
    if(since||coEn){
      sEn.push(`They reach back${since}${coEn?`, through ${coEn}`:''}.`);
      sEs.push(`Se remontan${sinceEs}${coEs?`, por ${coEs}`:''}.`);
    }
  }else{
    sEn.push(`This is ${first(viewerId)}'s family today.`);
    sEs.push(`Esta es la familia de ${first(viewerId)} hoy.`);
  }
  if(vAnc.size<=1&&!isU13&&spouses.length){
    const sp0=spouses[0],spAnc=anc[sp0]||(anc[sp0]=up(sp0));
    if(spAnc.size>1){
      sEn.push(`Through [[${sp0}|${dispName(sp0)}]], this home reaches further back. Expand the additional family branches below to read them.`);
      sEs.push(`A través de [[${sp0}|${dispName(sp0)}]], este hogar llega más atrás: expande las ramas familiares adicionales abajo para leerlas.`);
    }
  }

  return {
    ch:{
      id:'close-'+viewerId,years:'',
      title:{en:`${first(viewerId)} & Close Family`,es:`${first(viewerId)} y familia cercana`},
      subtitle:viewerId===me
        ?{en:'Your generation, parents, and descendants',es:'Tu generación, padres y descendientes'}
        :{en:`${first(viewerId)}’s generation, parents, and descendants`,es:`La generación, padres y descendientes de ${first(viewerId)}`},
      branch_person:viewerId,
      blocks:[{type:'p',en:_joinSents(...sEn),es:_joinSents(...sEs)},{type:'famgrid',groups}],
      sources:[]
    },
    direct:true,bpRel:viewerId===me?tr('Your close family','Tu familia cercana'):tr(`${first(viewerId)}'s close family`,`Familia cercana de ${first(viewerId)}`),isClose:true
  };
}
function buildPersonalChapters(viewerId){
  const allEditorial=(STORY&&STORY.chapters)||[];
  const vAnc=anc[viewerId]||(anc[viewerId]=up(viewerId));
  const mine=[],ext=[],usedEditorial=new Set(),coveredAnc=new Set();

  // 1. Opening chapter: Close family (sideways & down)
  const closeCh=_closeFamilyChapter(viewerId);
  if(closeCh)mine.push(closeCh);

  // 2. Collect viewer's direct branch roots (grandparents, falling back to parents)
  const branchRoots=[];
  const addBr=id=>{if(id&&N[id]&&!branchRoots.includes(id))branchRoots.push(id)};
  const vPa=(N[viewerId]&&N[viewerId].pa)||[];
  vPa.forEach(([p])=>{
    const gps=(N[p]&&N[p].pa)||[];
    if(gps.length)gps.forEach(([g])=>addBr(g));
    else addBr(p);
  });

  // Strict lineage check: an editorial chapter with branch_person ONLY matches if branch_person is in brAnc
  const edMatchesBr=(ch,brAnc)=>ch.branch_person
    ?brAnc.has(ch.branch_person)
    :_chapterPids(ch).some(pid=>brAnc.has(pid)&&pid!==viewerId);

  // Pass 2a: Match all editorial chapters for each direct branch root so multi-chapter branches stay clustered
  const unmatchedRoots=[];
  branchRoots.forEach(brId=>{
    const brAnc=up(brId);
    brAnc.forEach((_,k)=>coveredAnc.add(k));
    const matches=allEditorial.filter(ch=>!usedEditorial.has(ch.id)&&edMatchesBr(ch,brAnc));
    if(matches.length){
      matches.forEach(match=>{
        usedEditorial.add(match.id);
        const bpRel=(match.branch_person&&vAnc.has(match.branch_person)?rel(match.branch_person):'')||rel(brId)||tr(`${first(viewerId)}'s direct line`,`Línea directa de ${first(viewerId)}`);
        mine.push({ch:match,direct:true,bpRel});
      });
    }else{
      unmatchedRoots.push({brId,brAnc});
    }
  });

  // Pass 2b: Auto-generate chapters for remaining roots — pairing shallow married couples and skipping roots already told in an editorial chapter
  const edCoversBr=(ch,brId,brAnc)=>{
    if(edMatchesBr(ch,brAnc))return true;
    const pids=_chapterPids(ch);
    const hitCnt=pids.filter(pid=>brAnc.has(pid)&&pid!==viewerId).length;
    if(hitCnt>=2)return true;
    if(pids.includes(brId)&&(brAnc.size<=3||(ch.branch_person&&(N[brId].sp||[]).some(([s])=>s===ch.branch_person))))return true;
    return false;
  };
  const pairedSkip=new Set();
  unmatchedRoots.forEach(({brId,brAnc})=>{
    if(pairedSkip.has(brId))return;
    const alreadyCovered=allEditorial.some(ch=>usedEditorial.has(ch.id)&&edCoversBr(ch,brId,brAnc));
    if(alreadyCovered)return;
    // Check if another unmatched shallow root is this root's spouse -> pair them into one couple chapter!
    let partner=null,mergedAnc=brAnc;
    if(brAnc.size<=3){
      const spMatch=unmatchedRoots.find(o=>o.brId!==brId&&!pairedSkip.has(o.brId)&&o.brAnc.size<=3&&(N[brId].sp||[]).some(([s])=>s===o.brId));
      if(spMatch){
        const spCovered=allEditorial.some(ch=>usedEditorial.has(ch.id)&&_chapterPids(ch).includes(spMatch.brId));
        if(!spCovered){
          partner=spMatch.brId;
          pairedSkip.add(partner);
          mergedAnc=new Map(brAnc);
          spMatch.brAnc.forEach((d,k)=>{if(!mergedAnc.has(k)||d<mergedAnc.get(k))mergedAnc.set(k,d)});
        }
      }
    }
    const bn=N[brId];
    const hasRichRoot=bn&&!bn.lv&&((bn.no&&bn.no.length)||(bn.cr&&bn.cr.length)||(bn.med&&bn.med.length)||bn.pl||((bn.b||bn.d)&&bn.s&&bn.s.length));
    if(mergedAnc.size>=2||hasRichRoot){
      const auto=_autoBranchChapter(brId,mergedAnc,true,'',partner,viewerId);
      if(auto)mine.push(auto);
    }
  });

  // Include any remaining hand-written editorial chapters that belong to viewer's direct ancestry
  allEditorial.forEach(ch=>{
    if(usedEditorial.has(ch.id))return;
    const direct=ch.branch_person
      ?vAnc.has(ch.branch_person)
      :_chapterPids(ch).some(pid=>vAnc.has(pid)&&pid!==viewerId);
    const bpRel=ch.branch_person&&N[ch.branch_person]?rel(ch.branch_person):'';
    if(direct){
      usedEditorial.add(ch.id);
      mine.push({ch,direct:true,bpRel:bpRel||tr(`${first(viewerId)}'s direct line`,`Línea directa de ${first(viewerId)}`)});
    }else{
      usedEditorial.add(ch.id);
      ext.push({ch,direct:false,bpRel});
    }
  });

  // A chapter marked "before" reads just ahead of the chapter it names (works for chains and both mine & ext)
  const _applyBeforeOrder=arr=>{
    for(let pass=0;pass<arr.length;pass++){
      let moved=false;
      for(const x of arr.filter(i=>i.ch.before)){
        const cur=arr.indexOf(x),at=arr.findIndex(y=>y.ch.id===x.ch.before);
        if(at<0||cur===at-1)continue;
        arr.splice(cur,1);
        arr.splice(arr.findIndex(y=>y.ch.id===x.ch.before),0,x);
        moved=true;
      }
      if(!moved)break;
    }
  };
  _applyBeforeOrder(mine);
  _applyBeforeOrder(ext);

  // 3. Discover major researched horizontal / in-law / step-family branches for "All Stories" (e.g. Maria's branches, Elaine's branches)
  const extCandidates=[];
  const addExtCand=(pid,viaLabel)=>{if(pid&&N[pid]&&!vAnc.has(pid)&&!extCandidates.some(x=>x.pid===pid))extCandidates.push({pid,viaLabel})};
  // Partner/spouse of viewer, spouses of viewer's parents (e.g. Elaine!), spouses of siblings
  (N[viewerId].sp||[]).forEach(([sp])=>addExtCand(sp,`${first(sp)}'s side`));
  vPa.forEach(([p])=>(N[p].sp||[]).forEach(([sp])=>{if(!vAnc.has(sp))addExtCand(sp,`${first(sp)}'s side`)}));
  sibs(viewerId).forEach(sb=>(N[sb].sp||[]).forEach(([sp])=>addExtCand(sp,`${first(sp)}'s side`)));
  // Also partner/root if viewer is not ROOT
  if(PARTNER&&!vAnc.has(PARTNER))addExtCand(PARTNER,`${first(PARTNER)}'s side`);

  const extCovered=new Set([...coveredAnc]);
  ext.forEach(({ch})=>{if(ch.branch_person)up(ch.branch_person).forEach((_,k)=>extCovered.add(k))});
  extCandidates.forEach(({pid,viaLabel})=>{
    const pPa=(N[pid]&&N[pid].pa)||[];
    const roots=[];
    pPa.forEach(([p])=>{
      const gps=(N[p]&&N[p].pa)||[];
      if(gps.length)gps.forEach(([g])=>roots.push(g));
      else roots.push(p);
    });
    if(!roots.length&&pPa.length)roots.push(pid);
    roots.forEach(brId=>{
      const brAnc=up(brId);
      if([...mine,...ext].some(({ch,auto,isClose})=>!auto&&!isClose&&edCoversBr(ch,brId,brAnc)))return;
      if(ext.some(({ch})=>(ch.branch_person&&brAnc.has(ch.branch_person))||_chapterPids(ch).includes(brId)))return;
      const fresh=[...brAnc.keys()].filter(k=>!extCovered.has(k)&&!N[k].pub);
      if(fresh.length<6)return;
      brAnc.forEach((_,k)=>extCovered.add(k));
      const auto=_autoBranchChapter(brId,brAnc,false,viaLabel);
      if(auto)ext.push(auto);
    });
  });

  // Neighbouring lines share relatives: tell each moment once, in the first chapter that has it
  const told=new Set();
  const shown=new Set([...mine,...ext].flatMap(x=>x.ch.blocks.filter(b=>b.type==='scene').map(b=>b.url)));
  for(const x of [...mine,...ext]){
    if(!x.auto)continue;
    x.ch.blocks=_placePhoto(_crossing(_orientPlaces(x.ch.blocks.filter(b=>b.type!=='p'||(!told.has(b.en)&&told.add(b.en)))),shown),shown);
  }

  return {mine,ext};
}
/* ---------- story tree: the classic view's cards, limited to one chapter's people ---------- */
const stOpen=new Set();
let stTrees=new Map();
function storyTreeModel(ch,viewer){
  const named=[...new Set(_chapterPids(ch))].filter(id=>N[id]);
  if(!named.length)return null;
  const isNamed=new Set(named);
  const reach=id=>{const a=up(id);return named.filter(x=>a.has(x))};
  // The tree ends at whoever descends from most of the story, by the shortest way; the reader hangs on below it
  let best=null;
  for(const id of ids){
    const a=up(id),hit=named.filter(x=>a.has(x));
    if(!hit.length)continue;
    const wed=named.filter(x=>!a.has(x)&&(N[x].sp||[]).some(([y])=>a.has(y))).length;
    const n=hit.length+wed,depth=Math.max(...hit.map(x=>a.get(x)));
    if(!best||n>best.n||(n===best.n&&depth<best.depth))best={id,n,depth};
  }
  // If the way to the reader starts with a brother or sister of the end point, end at them instead:
  // the family then sits in one row and the line carries straight on down
  const tree=storyTreeAt(named,best.id,viewer);
  const first_=tree.tail[0];
  if(first_&&first_.op==='child'&&first_.from!==best.id&&N[first_.id].pa.some(([p])=>p&&N[best.id].pa.some(([q])=>q===p)))
    return storyTreeAt(named,first_.id,viewer);
  // Likewise higher up: a brother or sister of someone in the tree stands beside them, never underneath
  const inTree=n=>[n,...n.pa.flatMap(inTree),...n.beside.flatMap(x=>inTree(x.node))];
  if(first_&&first_.op==='child'&&first_.from!==best.id&&inTree(tree.root).some(n=>N[n.id].pa.some(([p])=>p===first_.from)))
    // They're placed like the story's own people but stay a chip unless the story is about them
    return {...storyTreeAt([...named,first_.id],best.id,viewer),quiet:isNamed.has(first_.id)?null:first_.id};
  return tree;
}
function storyTreeAt(named,root,viewer){
  const isNamed=new Set(named);
  const reach=id=>{const a=up(id);return named.filter(x=>a.has(x))};
  const at=new Map();
  const make=(id,g,slot,st)=>{const n={id,g,slot,st,pa:[],beside:[]};at.set(id,n);return n};
  const build=(id,g,slot,st)=>{
    const node=make(id,g,slot,st);
    N[id].pa.forEach(([p,pst],ix)=>{
      if(!p||!N[p]||at.has(p)||!reach(p).length)return;
      node.pa.push(build(p,g+1,g===0?ix*2:g===1?slot+ix:slot,pst));
    });
    return node;
  };
  const tree=build(root,0,0,'confirmed');
  // Brothers, sisters and spouses the story names sit beside the person they belong to
  const parentsOf=id=>N[id].pa.map(x=>x[0]).filter(p=>p&&N[p]);
  const sharedParent=(a,b)=>parentsOf(a).find(p=>parentsOf(b).includes(p));
  const spouses=(a,b)=>(N[a].sp||[]).some(x=>x[0]===b)||(N[b].sp||[]).some(x=>x[0]===a);
  const beside=(anchor,id,kind)=>{
    const n=make(id,anchor.g,anchor.slot,'confirmed');
    anchor.beside.push({node:n,kind});return n;
  };
  const addSibling=(anchor,id)=>{
    const shared=sharedParent(anchor.id,id);
    if(!anchor.pa.some(q=>parentsOf(id).includes(q.id))){
      if(at.has(shared))return null;
      anchor.pa.push(make(shared,anchor.g+1,anchor.slot,'confirmed'));
    }
    return beside(anchor,id,'sib');
  };
  const inLine=()=>[...at.values()].filter(n=>!n.side);
  let grew=true;
  while(grew){
    grew=false;
    for(const x of named){
      if(at.has(x))continue;
      const partner=[...at.values()].find(n=>spouses(n.id,x));
      if(partner){beside(partner,x,'spouse').side=true;grew=true;continue}
      const kin=inLine().find(n=>sharedParent(n.id,x));
      if(kin){const n=addSibling(kin,x);if(n){n.side=true;grew=true}continue}
      // Married to an unnamed brother or sister of someone already here
      for(const [y] of (N[x].sp||[])){
        const via=N[y]&&!at.has(y)&&inLine().find(n=>sharedParent(n.id,y));
        const n=via&&addSibling(via,y);
        if(n){n.side=true;beside(n,x,'spouse').side=true;grew=true;break}
      }
    }
  }
  const tail=storyTail(at,tree.id,viewer);
  const shown=new Set([...at.keys(),...tail.map(t=>t.id)]);
  return {root:tree,tail,named:isNamed,others:named.filter(x=>!shown.has(x)),size:shown.size};
}
/* When the story does not come down to the reader, the way on to them: down to a descendant, across one
   marriage and/or to one brother or sister, and down again. Never back up, so in-laws' stories stay out. */
function storyTail(at,rootId,viewer){
  if(!N[viewer]||at.has(viewer))return [];
  // Nearest the bottom of the tree first, so the way on leaves from there
  const queue=[...at.values()].map(n=>({id:n.id,cost:n.g*.01,wed:0,sib:0,path:[],from:n.id})),seen=new Set();
  while(queue.length){
    queue.sort((a,b)=>a.cost-b.cost);
    const q=queue.shift(),k=q.id+':'+q.wed+q.sib;
    if(q.id===viewer)return q.path.map(x=>({...x,from:q.from}));
    if(seen.has(k))continue;
    seen.add(k);
    const go=(id,op,st,extra)=>{
      if(!N[id]||at.has(id)||q.path.some(x=>x.id===id))return;
      queue.push({...q,...extra,id,cost:q.cost+(op==='sib'?2:1),path:[...q.path,{id,op,st}]});
    };
    const link=(c,p)=>(N[c]?.pa.find(x=>x[0]===p)||[])[1]||'confirmed';
    for(const [c] of kids[q.id]||[])go(c,'child',link(c,q.id));
    // A second marriage is only ever the last step: the reader married into the family themselves
    for(const x of N[q.id].sp||[])if(x[2]!=='divorced'&&(!q.wed||x[0]===viewer))go(x[0],'spouse','confirmed',{wed:1});
    if(!q.sib)for(const [p,pst] of N[q.id].pa)for(const [c] of (p&&kids[p])||[])if(c!==q.id)go(c,'sib',pst,{sib:1});
  }
  return [];
}
/* Top-to-bottom story tree: oldest generation first, the reader at the bottom, the way the story is told */
function chipName(id){
  const f=first(id),nick=(N[id].n.match(/["“]([^"”]+)["”]/)||[])[1];
  return nick&&nick[0]===f[0]&&nick.length<=f.length-2?nick:f;
}
let _pillCtx=null;
// A name pill is only as wide as its face (when present) and name, like the site's chips
function pillWidth(name,hasImg=true){
  _pillCtx=_pillCtx||document.createElement('canvas').getContext('2d');
  _pillCtx.font=`600 12px ${getTheme().sans}`;
  return Math.ceil(Math.min(180,_pillCtx.measureText(name).width+(hasImg?49:24)));
}
function storyTreeDown(chId,model,wide,room){
  const W=wide?232:(room>=520?176:136),H=wide?84:114,PW=120,PH=30,XG=wide?12:(room>=520?10:6),YG=22;
  const cards=[],folds=[],edges=[],roles=model.roles,SG=50;
  const small=n=>(!model.named.has(n.id)||n.id===model.quiet)&&!roles[n.id];
  const passing=n=>n.pa.length===1&&n.g>0&&small(n)&&!n.beside.length;
  const makeCard=(nd,isFold,row,key,run)=>{
      const pill=isFold||small(nd);
      const n2=isFold?null:N[nd.id],role=isFold?null:roles[nd.id],hasImg=Boolean(n2&&n2.img);
      const cardH=wide?(hasImg?(role?86:58):(role?76:52)):(hasImg?(role?114:84):(role?80:54));
      const w=pill?PW:W,h=pill?PH:cardH;
      const it={x:0,w,h,row,st:nd.st,id:nd.id,pill,title:''};
      if(isFold)return Object.assign(it,{fold:true,key,label:'⋯ '+tr(`${run.length} generations`,`${run.length} generaciones`),title:run.map(r=>dispName(r.id)).join(' → ')});
      it.name=pill?(nd.id===(model.viewer||storyMe())?tr('You','Tú'):chipName(nd.id)):shortName(nd.id);
      const bf=birthFlag(n2),dc=n2.dp&&!preSplit(n2.dp,n2.d)?countryOfPlace(n2.dp):'unk',df=(dc!=='unk'&&COUNTRIES[dc]&&COUNTRIES[dc][0])?COUNTRIES[dc][0]:'';
      let yrs='';
      if(!n2.lv&&[n2.b,n2.d].some(Boolean)){
        const bPart=`${bf?bf.flag+' ':''}${n2.b||'?'}`;
        const dPart=`${df&&(df!==(bf&&bf.flag)||!bf)?df+' ':''}${n2.d||'?'}`;
        yrs=`${bPart} – ${dPart}`;
      }
      it.years=(wide&&yrs&&n2.pl)?`${yrs} · ${n2.pl}`:yrs;
      it.role=role?locTxt(role):'';
      it.imgUrl=n2.img||'';
      if(pill)it.w=pillWidth(it.name,hasImg);
      return it;
    };
  // Each subtree keeps its left and right edge per row, so shorter branches tuck in beside taller ones
  const sibs=[],mates=[];
  const place=(node,row,first_=false)=>{
    let run=[],n=node;
    while(passing(n)){run.push(n);n=n.pa[0]}
    const key=run.length>1?chId+':'+run[0].id:'';
    const fold=key&&!stOpen.has(key);
    const parents=fold?[n]:node.pa;
    const subs=parents.map((p,i)=>place(p,row+1,i===0&&parents.length>1));
    const merged=new Map(),items=[];
    for(const sub of subs){
      let dx=0;
      for(const [r,[l]] of sub.span)if(merged.has(r))dx=Math.max(dx,merged.get(r)[1]+XG-l);
      if(merged.size&&!dx){for(const [,[l]] of sub.span)dx=Math.max(dx,-l)}
      sub.shift(dx);
      for(const [r,[l,h]] of sub.span){const m=merged.get(r);merged.set(r,m?[Math.min(m[0],l+dx),Math.max(m[1],h+dx)]:[l+dx,h+dx])}
      sub.cx+=dx;items.push(sub);
    }
    const cx=items.length===2&&items[0].item.row===items[1].item.row
      ?(items[0].item.x+items[0].item.w+items[1].item.x)/2
      :(items.length?(items[0].cx+items[items.length-1].cx)/2:W/2);
    const card=(nd,isFold)=>makeCard(nd,isFold,row,key,run);
    const item=card(node,fold);
    // Spouses stay next to their partner; brothers and sisters follow, oldest first
    const sorted=nd=>[...nd.beside].sort((a,b)=>(a.kind==='sib')-(b.kind==='sib')||(N[a.node.id].b||9999)-(N[b.node.id].b||9999));
    const flat=nd=>sorted(nd).flatMap(x=>[{...x,of:nd.id},...flat(x.node)]);
        const flatList=!fold?flat(node):[];
    const hasSibs=flatList.some(x=>x.kind==='sib');
    // Only center the bottom row as a whole when siblings share the parents; for an only child + spouse, keep the child directly under its parents
    const across=!fold&&row===0&&hasSibs?flatList.reduce((t,x)=>t+XG+card(x.node,false).w,item.w):item.w;
    item.x=cx-across/2;
    if(!fold&&key)item.closeKey=key;
    (fold?folds:cards).push(item);
    edges.push(...items.map(c=>({from:item,to:c.item,unsure:c.item.st!=='confirmed'})));
    // Brothers and sisters stay contiguous under their parents; spouses sit on the opposite outer side
    const own=[item],ends={l:item.x,r:item.x+item.w};
    const sibItems=[];
    const hang=(nd,anchorItem,side)=>{
      const kidsB=sorted(nd),hasBoth=kidsB.some(x=>x.kind==='sib')&&kidsB.some(x=>x.kind!=='sib');
      for(const {node:o,kind} of kidsB){
        const it=card(o,false),s=hasBoth&&kind!=='sib'?-side:side;
        if(s<0){it.x=ends.l-XG-it.w;ends.l=it.x}else{it.x=ends.r+XG;ends.r=it.x+it.w}
        cards.push(it);own.push(it);
        if(kind==='sib'){sibItems.push(it);sibs.push({a:anchorItem,b:it,unsure:N[o.id].pa.some(([,x])=>x!=='confirmed')})}else mates.push({a:anchorItem,b:it});
        hang(o,it,s);
      }
    };
    if(!fold){
      hang(node,item,first_?-1:1);
      if(row===0&&hasSibs){
        const dx=cx-(ends.l+ends.r)/2;
        if(Math.abs(dx)>.5){own.forEach(o=>o.x+=dx);ends.l+=dx;ends.r+=dx}
      }
    }
    // Center a single parent subtree over its children when siblings sit beside the anchor child
    if(items.length===1&&sibItems.length){
      const cxs=[item.x+item.w/2,...sibItems.filter(s=>s.row===row).map(s=>s.x+s.w/2)];
      const mid=(Math.min(...cxs)+Math.max(...cxs))/2;
      const pdx=mid-(items[0].item.x+items[0].item.w/2);
      if(Math.abs(pdx)>.5){
        items[0].shift(pdx);
        for(const [r,[l,h]] of merged)if(r>row)merged.set(r,[l+pdx,h+pdx]);
      }
    }
    merged.set(row,[ends.l,ends.r]);
    const all=[...own,...items.flatMap(c=>c.all)];
    return {item,cx,span:merged,all,shift:dx=>all.forEach(o=>o.x+=dx)};
  };
  const root=place(model.root,0);
  // The way on to the reader: each step goes under or beside the last, in the nearest free spot
  const onward=[];
  if(model.tail.length){
    const byId=new Map(root.all.map(o=>[o.id,o]));
    const lo=Math.min(...root.all.map(o=>o.x)),hi=Math.max(...root.all.map(o=>o.x+o.w));
    const free=(row,x,w)=>root.all.every(o=>o.row!==row||x+w+XG<=o.x+.5||x>=o.x+o.w+XG-.5);
    let prev=byId.get(model.tail[0].from);
    model.tail.forEach((step,i)=>{
      const it=makeCard({id:step.id,g:0,slot:prev.slot||0,st:step.st,pa:[],beside:[]},false,prev.row,'',[]);
      const down=step.op==='child';
      let row=down?(prev.clear?Math.min(...root.all.map(o=>o.row))-1:prev.row-1):prev.row;
      const gap=step.op==='sib'?SG:XG;
      const mate=down?root.all.find(o=>o!==prev&&o.row===prev.row&&(N[step.id]?.pa||[]).some(([p])=>p===o.id)&&(N[prev.id]?.sp||[]).some(s=>s[0]===o.id)&&Math.abs(o.x<prev.x?prev.x-(o.x+o.w):o.x-(prev.x+prev.w))<=Math.max(XG+1,64)):null;
      const dropX=mate?(mate.x<prev.x?(mate.x+mate.w+prev.x)/2:(prev.x+prev.w+mate.x)/2):prev.x+prev.w/2;
      const near=down?[dropX-it.w/2]:[prev.x+prev.w+gap,prev.x-gap-it.w];
      const rowItems=root.all.filter(o=>o.row===row);
      if(rowItems.length&&down)near.push(Math.max(...rowItems.map(o=>o.x+o.w))+XG,Math.min(...rowItems.map(o=>o.x))-XG-it.w);
      const fits=v=>free(row,v,it.w)&&Math.max(hi,v+it.w)-Math.min(lo,v)<=Math.max(room,hi-lo)+1;
      const next=model.tail[i+1];
      // Room has to be left for a brother or sister who comes next, or the line to them reads as a child
      const also=step.op==='spouse'&&next&&next.op==='sib'?SG+pillWidth(chipName(next.id),Boolean(N[next.id]&&N[next.id].img)):0;
      let x=near.find(v=>fits(v)&&(!also||fits(v<prev.x?v-also:v+also)));
      // A wrapped row of brothers and sisters may have a gap for one more
      if(x===undefined&&down){
        const low=Math.min(...root.all.map(o=>o.row));
        for(let r=row-1;r>=low&&x===undefined;r--){row=r;x=near.find(fits)}
      }
      // A phone has no room to the side: start a row underneath instead
      if(x===undefined){row=Math.min(...root.all.map(o=>o.row))-1;x=prev.x+(prev.w-it.w)/2}
      it.row=row;it.x=x;root.all.push(it);cards.push(it);
      // Say what a line across means: these two are brothers or sisters, not parent and child
      const tag=step.op==='sib'?(N[step.id].x==='f'?tr('sister','hermana'):N[step.id].x==='m'?tr('brother','hermano'):''):'';
      onward.push({a:prev,b:it,op:step.op,under:row<prev.row,unsure:step.st!=='confirmed',tag});
      prev=it;
    });
  }
  const rows=new Map();
  for(const o of root.all)rows.set(o.row,Math.max(rows.get(o.row)||0,o.h));
  let y=0;const top=new Map();
  for(const r of [...rows.keys()].sort((a,b)=>b-a)){top.set(r,y);y+=rows.get(r)+YG}
  const minX=Math.min(...root.all.map(o=>o.x));
  for(const o of root.all){
    o.x-=minX;o.top=top.get(o.row);
    if(o.pill)o.y=o.top+(rows.get(o.row)-o.h)/2;else{o.y=o.top;o.h=rows.get(o.row)}
  }
  const lines=[],tags=[];
  const spRel=(a,b)=>(N[a.id]?.sp||[]).find(x=>x[0]===b.id);
  const people=cards.filter(c=>!c.fold).sort((a,b)=>a.row-b.row||a.x-b.x);
  const coupleMid=new Map();
  people.forEach((l,i)=>{
    const r=people[i+1];
    const rel=r&&r.row===l.row?spRel(l,r):null;
    if(!rel)return;
    const low=l.h<r.h?l:r,y=low.y+low.h/2,mx=(l.x+l.w+r.x)/2;
    const isAlt=rel[2]==='divorced'||rel[2]==='partner';
    if(isAlt){
      lines.push({dash:true,x0:l.x+l.w,y0:y,x1:r.x,y1:y});
      coupleMid.set(l,{x:mx,y,partner:r});
      coupleMid.set(r,{x:mx,y,partner:l});
    }else{
      lines.push({x0:l.x+l.w,y0:y-2,x1:r.x,y1:y-2},{x0:l.x+l.w,y0:y+2,x1:r.x,y1:y+2});
      coupleMid.set(l,{x:mx,y:y+2,partner:r});
      coupleMid.set(r,{x:mx,y:y+2,partner:l});
    }
  });
  const byFrom=new Map();
  for(const e of edges){if(!byFrom.has(e.from))byFrom.set(e.from,[]);byFrom.get(e.from).push(e)}
  // Collect sibling x-positions per anchor child so a multi-child bar never forms a straight-through + with a parent stem
  const sibsOf=new Map();
  for(const s of sibs){if(!s.trunk){if(!sibsOf.has(s.a))sibsOf.set(s.a,[]);sibsOf.get(s.a).push(s.b.x+s.b.w/2)}}
  const childStemX=new Map();
  for(const [from,list] of byFrom){
    const ym=from.top-YG/2,sibXs=sibsOf.get(from)||[];
    const parentXs=[];
    const done=new Set();
    const pairs=[];
    for(const e of list){
      if(done.has(e))continue;
      const cm=coupleMid.get(e.to);
      const mate=cm&&list.find(o=>o!==e&&!done.has(o)&&o.to===cm.partner);
      if(mate){
        done.add(e);done.add(mate);
        parentXs.push(cm.x);
        pairs.push({x0:cm.x,y0:cm.y,unsure:e.unsure||mate.unsure});
      }else{
        done.add(e);
        const x0=e.to.x+e.to.w/2;
        parentXs.push(x0);
        pairs.push({x0,y0:e.to.y+e.to.h,unsure:e.unsure});
      }
    }
    let x1=from.x+from.w/2;
    if(sibXs.length&&parentXs.some(px=>Math.abs(x1-px)<14)){
      const avgSib=sibXs.reduce((a,b)=>a+b,0)/sibXs.length;
      const dir=avgSib<x1?1:-1;
      x1=Math.max(from.x+20,Math.min(from.x+from.w-20,x1+dir*20));
    }
    childStemX.set(from,x1);
    for(const {x0,y0,unsure} of pairs){
      lines.push({unsure,x0,y0,x1:x0,y1:ym},{unsure,x0,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:from.y});
    }
  }
  for(const {a,b,trunk,unsure} of sibs){
    const x0=childStemX.has(a)?childStemX.get(a):a.x+a.w/2,x1=b.x+b.w/2,ym=a.top-YG/2;
    // A proven child is joined to the parents by a solid line, even where the one beside them is not
    if(!unsure&&!trunk)for(const {from,to,unsure:u} of edges)if(u&&from===a){
      const cm=coupleMid.get(to);
      const px=cm?cm.x:to.x+to.w/2,py=cm?cm.y:to.y+to.h;
      lines.push({x0:px,y0:py,x1:px,y1:ym},{x0:px,y0:ym,x1,y1:ym});
    }
    if(trunk){
      // A wrapped row hangs from a line run down between the second and third columns
      const tx=a.x+trunk,yb=b.top-YG/2;
      lines.push({unsure,x0,y0:ym,x1:tx,y1:ym},{unsure,x0:tx,y0:ym,x1:tx,y1:yb},{unsure,x0:tx,y0:yb,x1,y1:yb},{unsure,x0:x1,y0:yb,x1,y1:b.y});
      continue;
    }
    lines.push({unsure,x0,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:b.y});
  }
  for(const {a,b,op,under,unsure,tag} of onward){
    const x0=a.x+a.w/2,x1=b.x+b.w/2;
    if(op==='spouse'&&!under)continue;
    else if(op==='sib'&&!under){
      const [l,r]=a.x<b.x?[a,b]:[b,a],low=a.h<b.h?a:b,y=low.y+low.h/2;
      lines.push({unsure,x0:l.x+l.w,y0:y,x1:r.x,y1:y});
      if(tag)tags.push({text:tag,x:(l.x+l.w+r.x)/2,y:y-5});
    }else if(op==='spouse'){
      const ym=b.top-YG/2;
      for(const d of [-2,2])lines.push({x0:x0+d,y0:a.y+a.h,x1:x0+d,y1:ym},{x0:x0+d,y0:ym,x1:x1+d,y1:ym},{x0:x1+d,y0:ym,x1:x1+d,y1:b.y});
    }else{
      const ym=b.top-YG/2;
      const cm=coupleMid.get(a);
      const joint=cm&&(N[b.id]?.pa||[]).some(([p])=>p===cm.partner.id);
      const sx=joint?cm.x:x0,sy=joint?cm.y:a.y+a.h;
      lines.push({unsure,x0:sx,y0:sy,x1:sx,y1:ym},{unsure,x0:sx,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:b.y});
    }
  }
  for(const c of cards)if(c.closeKey&&stOpen.has(c.closeKey))folds.push({key:c.closeKey,x:c.x+c.w/2-34,y:c.y+c.h-10,w:68,h:20,open:true,label:tr('− fold','− plegar'),title:tr('Fold these generations','Plegar estas generaciones')});
  return {cards,folds,tags,edges:lines,wide,w:Math.max(...root.all.map(o=>o.x+o.w)),h:y-YG};
}
function paintStoryCard(ctx,c,thm,repaint,isHov){
  rrect(ctx,c.x,c.y,c.w,c.h,c.pill?c.h/2:12);
  ctx.fillStyle=thm.card;ctx.fill();
  ctx.strokeStyle=isHov?thm.ac:thm.edge;ctx.globalAlpha=isHov?1:.35;ctx.lineWidth=isHov?1.8:1.1;ctx.stroke();ctx.globalAlpha=1;
  const cx=c.x+c.w/2,fit=t=>{while(t.length>1&&ctx.measureText(t).width>c.w-12)t=t.slice(0,-2)+'…';return t};
  const lines=(t,max)=>{
    const out=[''];
    for(const w of String(t).split(/\s+/)){
      const i=out.length-1,next=out[i]?out[i]+' '+w:w;
      if(!out[i]||ctx.measureText(next).width<=c.w-12)out[i]=next;else if(out.length<max)out.push(w);else out[i]=next;
    }
    return out.map(fit);
  };
  ctx.textAlign='center';ctx.textBaseline='alphabetic';
  if(c.pill){
    const ay=c.y+c.h/2,img=c.imgUrl?getPortrait(c.imgUrl,repaint):null;
    ctx.font=`600 12px ${thm.sans}`;ctx.fillStyle=thm.ink;
    if(c.imgUrl){
      const ax=c.x+15,r=11;
      if(img){
        ctx.save();ctx.beginPath();ctx.arc(ax,ay,r,0,Math.PI*2);ctx.clip();
        const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max(r*2/iw,r*2/ih);
        ctx.drawImage(img,ax-iw*sc/2,ay-ih*sc/2,iw*sc,ih*sc);ctx.restore();
      }else drawAvPh(ctx,ax,ay,r,thm);
      let t=c.name;while(t.length>1&&ctx.measureText(t).width>c.w-44)t=t.slice(0,-2)+'…';
      ctx.textAlign='left';ctx.fillText(t,ax+r+7,ay+4);return;
    }
    let t=c.name;while(t.length>1&&ctx.measureText(t).width>c.w-18)t=t.slice(0,-2)+'…';
    ctx.textAlign='center';ctx.fillText(t,cx,ay+4);return;
  }
  const sideAv=Boolean(c.imgUrl&&c.w>=210);
  const fitW=(t,mw)=>{while(t.length>1&&ctx.measureText(t).width>mw)t=t.slice(0,-2)+'…';return t};
  const linesW=(t,max,mw)=>{
    const out=[''];
    for(const w of String(t).split(/\s+/)){
      const i=out.length-1,next=out[i]?out[i]+' '+w:w;
      if(!out[i]||ctx.measureText(next).width<=mw)out[i]=next;else if(out.length<max)out.push(w);else out[i]=next;
    }
    return out.map(s=>fitW(s,mw));
  };
  ctx.font=`500 11px ${thm.sans}`;
  const rLines=c.role?lines(c.role,2):[];
  const roleBoxH=rLines.length?(rLines.length*13+10):0;
  const topH=c.h-roleBoxH;
  if(sideAv){
    const r=17,ax=c.x+27,ay=c.y+topH/2,tx=c.x+52,mw=c.w-62;
    const img=getPortrait(c.imgUrl,repaint);
    if(img){
      ctx.save();ctx.beginPath();ctx.arc(ax,ay,r,0,Math.PI*2);ctx.clip();
      const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max(r*2/iw,r*2/ih);
      ctx.drawImage(img,ax-iw*sc/2,ay-ih*sc/2,iw*sc,ih*sc);ctx.restore();
    }else drawAvPh(ctx,ax,ay,r,thm);
    ctx.font=`600 12.5px ${thm.sans}`;
    const nLines=linesW(c.name,2,mw);
    const idH=nLines.length*14+(c.years?14:0);
    let y=c.y+Math.max(6,(topH-idH)/2)+11;
    ctx.textAlign='left';ctx.fillStyle=thm.ink;
    for(const l of nLines){ctx.fillText(l,tx,y);y+=14}
    ctx.font=`400 10.8px ${thm.sans}`;ctx.fillStyle=thm.mut;
    if(c.years){ctx.fillText(fitW(c.years,mw),tx,y)}
    ctx.textAlign='center';
  }else{
    ctx.font=`600 12.5px ${thm.sans}`;
    const nLines=lines(c.name,2);
    const avH=c.imgUrl?38:0;
    const idH=avH+nLines.length*14+(c.years?14:0);
    let y=c.y+Math.max(6,(topH-idH)/2);
    if(c.imgUrl){
      const r=16,ay=y+r,img=getPortrait(c.imgUrl,repaint);
      if(img){
        ctx.save();ctx.beginPath();ctx.arc(cx,ay,r,0,Math.PI*2);ctx.clip();
        const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max(r*2/iw,r*2/ih);
        ctx.drawImage(img,cx-iw*sc/2,ay-ih*sc/2,iw*sc,ih*sc);ctx.restore();
      }else drawAvPh(ctx,cx,ay,r,thm);
      y+=avH;
    }
    y+=11;
    ctx.font=`600 12.5px ${thm.sans}`;ctx.fillStyle=thm.ink;
    for(const l of nLines){ctx.fillText(l,cx,y);y+=14}
    ctx.font=`400 10.8px ${thm.sans}`;ctx.fillStyle=thm.mut;
    if(c.years){ctx.fillText(fit(c.years),cx,y)}
  }
  if(rLines.length){
    const divY=c.y+topH;
    ctx.beginPath();ctx.moveTo(c.x+12,divY);ctx.lineTo(c.x+c.w-12,divY);ctx.strokeStyle=thm.line;ctx.lineWidth=1;ctx.stroke();
    ctx.font=`500 11px ${thm.sans}`;ctx.fillStyle=thm.ac;
    let ry=divY+Math.max(13,(roleBoxH-rLines.length*13)/2+10);
    for(const l of rLines){ctx.fillText(l,cx,ry);ry+=13}
  }
}
function storyTreeHtml(ch,viewer=storyMe()){
  if(!ch.tree)return '';
  const model=storyTreeModel(ch,viewer);
  if(!model||model.size<2)return '';
  model.roles=ch.tree_roles||{};
  model.viewer=viewer;
  stTrees.set(ch.id,{model});
  const people=[...model.named].map(id=>`<button type="button" data-go="${esc(id)}">${esc(dispName(id))}</button>`).join('');
  const rest=model.others.length?`<div class="st-tree-also"><span>${tr('Also in this chapter','También en este capítulo')}</span>${model.others.map(id=>ppChip(id)).join('')}</div>`:'';
  return `<figure class="st-tree"><figcaption><span>${tr('Who’s who in this chapter','Quién es quién en este capítulo')}</span><button type="button" class="st-inline-go" data-stfull="${esc(ch.id)}">${tr('Explore on Tree','Ver en el árbol')} &rarr;</button></figcaption><div class="st-tree-scroll"><canvas data-sttree="${esc(ch.id)}" role="img" aria-label="${esc(tr('Family tree of the people in this chapter','Árbol de las personas de este capítulo'))}"></canvas></div><div class="vh">${people}</div><p class="st-tree-note">${tr('Dashed line: likely, not yet proven','Línea discontinua: probable, sin probar')}</p>${rest}</figure>`;
}
function paintStoryTree(cv){
  const t=stTrees.get(cv.dataset.sttree),box=cv.parentElement;
  if(!t||!box.clientWidth)return;
  const PAD=box.clientWidth<420?4:10,key=cv.dataset.sttree;
  // Classic cards when there is room for them, compact upright ones on narrow screens
  const room=(box.clientWidth-PAD*2)/.8,narrow=(box.clientWidth-PAD*2)/.62;
  let L=storyTreeDown(key,t.model,true,room);
  if(L.w*.9>box.clientWidth-PAD*2)L=storyTreeDown(key,t.model,false,box.clientWidth<600?narrow:room);
  t.layout=L;
  // Shrink to fit down to a readable size, then scroll sideways
  const k=t.k=Math.max(.62,Math.min(1,(box.clientWidth-PAD*2)/L.w));
  const W=Math.ceil(L.w*k+PAD*2),H=Math.ceil(L.h*k+PAD*2+12),dpr=devicePixelRatio||1;
  t.pad=PAD;cv.width=W*dpr;cv.height=H*dpr;cv.style.width=W+'px';cv.style.height=H+'px';
  const ctx=cv.getContext('2d'),thm=getTheme();
  ctx.setTransform(dpr*k,0,0,dpr*k,dpr*PAD,dpr*PAD);
  ctx.strokeStyle=thm.edge;ctx.globalAlpha=.42;ctx.lineWidth=1.5;
  // Solid lines go last, so a stretch shared with an unproven link still reads as proven
  for(const dashed of [true,false]){
    ctx.setLineDash(dashed?[4,4]:[]);ctx.beginPath();
    for(const e of L.edges)if(Boolean(e.unsure||e.dash)===dashed){ctx.moveTo(e.x0,e.y0);ctx.lineTo(e.x1,e.y1)}
    ctx.stroke();
  }
  ctx.globalAlpha=1;
  cv.closest('figure').classList.toggle('unsure',L.edges.some(e=>e.unsure));
  ctx.setLineDash([]);ctx.fillStyle=thm.mut;ctx.font=`500 10px ${thm.sans}`;ctx.textAlign='center';
  for(const g of L.tags)ctx.fillText(g.text,g.x,g.y);
  const again=cv._again||(cv._again=()=>{if(!cv._due)cv._due=requestAnimationFrame(()=>{cv._due=0;paintStoryTree(cv)})});
  for(const c of L.cards)paintStoryCard(ctx,c,thm,again,t.hover===c);
  ctx.textAlign='center';ctx.textBaseline='middle';
  for(const f of L.folds){
    rrect(ctx,f.x,f.y,f.w,f.h,f.h/2);
    ctx.fillStyle=f.open?thm.card:thm.ac;ctx.fill();
    ctx.strokeStyle=thm.ac;ctx.lineWidth=1.2;ctx.stroke();
    ctx.font=`600 11.5px ${thm.sans}`;ctx.fillStyle=f.open?thm.ink:thm.aci;
    ctx.fillText(f.label,f.x+f.w/2,f.y+f.h/2+.5);
  }
  // When it has to scroll, open on the older end: that is who the story is about
  if(!t.placed){t.placed=true;box.scrollLeft=0}
}
// Classic view from the story's end point (the reader, when the story reaches them) up to everyone it names
function openStoryOnTree(chId){
  const t=stTrees.get(chId);if(!t)return;
  let root=t.model.root.id;
  for(const s of t.model.tail){if(s.op!=='child')break;root=s.id}
  const named=[...t.model.named],anc0=up(root),depth=Math.max(1,...named.map(x=>anc0.get(x)||0));
  layout='tree';
  gens=Math.max(gens,Math.min(20,depth+1));
  setFocus(root);initTreeExp(0);
  // Open a parent step only where the story lies above it
  for(const id of anc0.keys())if(N[id].pa.some(([p])=>p&&N[p]&&named.some(x=>up(p).has(x))))treeExp.add(id);
  // Brothers, sisters and their families: open children from the nearest direct ancestor down to them
  const reveal=x=>{
    const line=[...up(x).keys()].find(a=>a!==x&&anc0.has(a));
    if(!line)return false;
    for(let k=x;k!==line;){
      const next=N[k].pa.map(q=>q[0]).find(q=>q&&N[q]&&up(q).has(line));
      if(!next)break;
      descExp.add(next);
      // The line itself has to be on screen for its children to hang from it
      for(const id of anc0.keys())if(up(id).has(next)&&N[id].pa.some(([p])=>p&&up(p).has(next)))treeExp.add(id);
      k=next;
    }
    return true;
  };
  for(const x of named)if(!anc0.has(x)&&!reveal(x))(N[x].sp||[]).some(([y])=>N[y]&&!anc0.has(y)&&reveal(y));
  go('tree');
  // Frame the story's people rather than whatever else is open
  setTimeout(()=>{
    const pts=[root,...named].map(id=>cardPos.get(id)).filter(Boolean);if(!pts.length)return;
    const x0=Math.min(...pts.map(q=>q.x)),x1=Math.max(...pts.map(q=>q.x+206)),y0=Math.min(...pts.map(q=>q.y)),y1=Math.max(...pts.map(q=>q.y+62));
    const W=$('fan').clientWidth||innerWidth,H=$('fan').clientHeight||innerHeight,small=W<860,top=small?112:96,bot=small?122:86,side=small?12:28;
    const k=Math.max(.22,Math.min(1,(W-2*side)/(x1-x0),(H-top-bot)/(y1-y0)));
    animateFanTo({k,x:W/2-(x0+x1)/2*k,y:top+(H-top-bot)/2-(y0+y1)/2*k},300);
  },80);
}
function paintStoryTrees(){document.querySelectorAll('canvas[data-sttree]').forEach(paintStoryTree)}
function hitStoryTree(cv,e){
  const t=stTrees.get(cv.dataset.sttree);if(!t||!t.layout)return null;
  const r=cv.getBoundingClientRect(),x=(e.clientX-r.left-t.pad)/t.k,y=(e.clientY-r.top-t.pad)/t.k;
  const at=o=>x>=o.x&&x<=o.x+o.w&&y>=o.y&&y<=o.y+o.h;
  const fold=t.layout.folds.find(at);if(fold)return {fold};
  const card=t.layout.cards.find(at);return card?{card}:null;
}
document.addEventListener('click',e=>{
  const cv=e.target.closest('canvas[data-sttree]');if(!cv)return;
  const hit=hitStoryTree(cv,e);if(!hit)return;
  if(hit.fold){const key=hit.fold.key;stOpen.has(key)?stOpen.delete(key):stOpen.add(key);return paintStoryTree(cv)}
  go(view,hit.card.id);
});
document.addEventListener('pointermove',e=>{
  const cv=e.target.closest&&e.target.closest('canvas[data-sttree]');if(!cv||e.pointerType!=='mouse')return;
  const hit=hitStoryTree(cv,e),t=stTrees.get(cv.dataset.sttree);
  cv.style.cursor=hit?'pointer':'';cv.title=hit&&hit.fold?hit.fold.title:'';
  if(hit&&hit.card){const r=cv.getBoundingClientRect(),c=hit.card,x=r.left+t.pad+c.x*t.k,y=r.top+t.pad+c.y*t.k;
    showPeek(c.id,{left:x,right:x+c.w*t.k,top:y,bottom:y+c.h*t.k,height:c.h*t.k})}else hidePeek();
  if(t.hover!==hit?.card){t.hover=hit?.card;paintStoryTree(cv)}
});
addEventListener('resize',()=>requestAnimationFrame(paintStoryTrees));
document.addEventListener('pointerout',e=>{const cv=e.target.closest&&e.target.closest('canvas[data-sttree]');if(!cv)return;const t=stTrees.get(cv.dataset.sttree);hidePeek();if(t&&t.hover){t.hover=null;paintStoryTree(cv)}});
function _fmtInlineMd(h){
  h=h.replace(/\*\*([^*\n]+?)\*\*/g,'<strong>$1</strong>');
  h=h.replace(/\*([^*\n]+?)\*/g,'<em>$1</em>');
  return h;
}
function _fmtStoryPara(txt,fnMap,fnOrder,chId){
  let h=_fmtInlineMd(esc(txt||''));
  h=h.replace(/\[\[([^|\]]+)\|([^\]]+)\]\]/g,(_,pid,lbl)=>N[pid]?`<button type="button" class="st-plink" data-go="${esc(pid)}">${lbl}</button>`:lbl);
  h=h.replace(/\[\^([a-zA-Z0-9_-]+)\]/g,(_,sid)=>{
    if(!fnMap.has(sid)){fnOrder.push(sid);fnMap.set(sid,fnOrder.length)}
    const n=fnMap.get(sid);
    const fnId=chId?`fn-${chId}-${sid}`:`fn-${sid}`;
    return `<button type="button" class="fn-ref" data-fn="${esc(fnId)}" aria-label="${esc(tr(`Jump to source ${n}`,`Ir a la fuente ${n}`))}">[${n}]</button>`;
  });
  return `<p class="st-p">${h}</p>`;
}
const DOC_SVG='<svg width="12" height="14" viewBox="0 0 12 14" fill="none" stroke="currentColor" stroke-width="1.2" aria-hidden="true"><path d="M1 1h6.5L11 4.5V13H1z"/><path d="M3.5 7h5M3.5 9.5h5"/></svg>';
// Parent-by-parent path from the viewer back to the earliest direct ancestor the chapter names
function _storyLine(ch){
  if(!me||!N[me])return '';
  const vAnc=anc[me]||(anc[me]=up(me));
  const pids=_chapterPids(ch).filter(p=>p!==me&&vAnc.has(p));
  if(!pids.length)return '';
  const born=p=>parseInt((String(N[p].bt||'').match(/\d{4}/)||[9999])[0],10);
  const top=pids.sort((a,b)=>vAnc.get(b)-vAnc.get(a)||born(a)-born(b))[0];
  if(vAnc.get(top)<2)return '';
  const prev=new Map([[me,null]]),q=[me];
  for(let h=0;h<q.length&&!prev.has(top);h++)for(const [p] of N[q[h]].pa)if(!prev.has(p)){prev.set(p,q[h]);q.push(p)}
  const path=[];for(let k=top;k;k=prev.get(k))path.push(k);
  return `<div class="st-line" role="group" aria-label="${tr('Line of descent','Línea de descendencia')}">${tr('Down to','Hasta')} <span data-peek="${esc(me)}">${esc(first(me))}</span>: `+
    path.map((p,i)=>{
      const hid=path.length>6&&i>0&&i<path.length-2,sep=i?'<i aria-hidden="true">&#8250;</i>':'';
      const label=i===0?dispName(p)+(born(p)<9999?` (${born(p)})`:''):first(p);
      const item=`<span${hid?' class="mid"':''}>${sep}${p===me?`<span data-peek="${esc(p)}">${esc(label)}</span>`:`<button type="button" data-go="${esc(p)}">${esc(label)}</button>`}</span>`;
      return path.length>6&&i===0?item+`<span class="more"><i aria-hidden="true">&#8250;</i><button type="button" data-stline>${tr(`${path.length-3} generations`,`${path.length-3} generaciones`)}</button></span>`:item;
    }).join(' ')+`</div>`;
}
// Hover or focus a name in a story to see who it is without leaving the page
function peekBox(){
  let box=$('st-peek');
  if(!box){box=document.createElement('div');box.id='st-peek';box.hidden=true;document.body.appendChild(box)}
  return box;
}
function hidePeek(){const b=$('st-peek');if(b)b.hidden=true}
// a is the rectangle to sit beside; rows try the side first so the card does not cover the next row
function showPeek(id,a,side=false,extra=''){
  if(!id||!N[id])return hidePeek();
  const box=peekBox();
  box.innerHTML=ppCardInner(id,extra);
  box.hidden=false;
  const h=box.offsetHeight,w=box.offsetWidth,clampX=x=>Math.max(8,Math.min(x,innerWidth-w-8)),clampY=y=>Math.max(8,Math.min(y,innerHeight-h-8));
  let x=clampX(a.left),y=a.top-h-8>8?a.top-h-8:a.bottom+8;
  if(side&&(a.right+w+16<=innerWidth||a.left-w-16>=0)){x=a.right+w+16<=innerWidth?a.right+8:a.left-w-8;y=clampY(a.top+a.height/2-h/2)}
  box.style.left=x+'px';box.style.top=y+'px';
}
function _storyPeek(el){
  if(!el)return hidePeek();
  const d=el.dataset;
  showPeek(d.go||d.peek||d.me||d.msel,el.getBoundingClientRect(),el.classList.contains('pp-row'));
}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-stline]');if(b)b.closest('.st-line').classList.add('open')});
// Story links, the line of descent, chips and rows all preview the same way
const PEEK_SEL='.st-plink,.st-line [data-go],[data-peek],.pp';
if(matchMedia('(hover:hover)').matches){
  for(const [on,off] of [['mouseover','mouseout'],['focusin','focusout']]){
    document.addEventListener(on,e=>{const el=e.target.closest&&e.target.closest(PEEK_SEL);if(el)_storyPeek(el)});
    document.addEventListener(off,e=>{const el=e.target.closest&&e.target.closest(PEEK_SEL);if(el&&!el.contains(e.relatedTarget))hidePeek()});
  }
  for(const ev of ['scroll','click','input','keydown'])document.addEventListener(ev,hidePeek,true);
}
let _stJumpObs=null,_stJumpTm=0,_stJumpMaxTm=0,_stJumpCleanup=null,storyJumpTarget=null;
function cancelStoryJump(){
  storyJumpTarget=null;
  clearTimeout(_stJumpTm);clearTimeout(_stJumpMaxTm);
  if(_stJumpObs){_stJumpObs.disconnect();_stJumpObs=null}
  if(_stJumpCleanup){_stJumpCleanup();_stJumpCleanup=null}
}
function jumpToStoryCh(cid,smooth=false){
  cancelStoryJump();
  if(storyView==='book'){
    storyTocOpen=false;
    if(cid==='__COVER__'||cid==='__END__'){
      storyBookCh=cid==='__END__'?'end':'cover';activeStoryCh=null;
      renderStoryReader(null);
      syncUrl();
      return;
    }
    storyBookCh=cid;activeStoryCh=cid;
    renderStoryReader(cid);
    syncUrl();
    return;
  }
  const v=$('v-story'),el=cid?$('ch-'+cid):null;
  if(!v||!el)return;
  activeStoryCh=cid;
  document.querySelectorAll('.st-nav').forEach(b=>b.classList.toggle('on',b.dataset.stjump===cid));
  const align=(useSmooth)=>{
    const top=Math.max(0,el.getBoundingClientRect().top-v.getBoundingClientRect().top+v.scrollTop-86);
    v.scrollTo({top,behavior:useSmooth&&!REDUCED()?'smooth':'auto'});
  };
  const art=v.querySelector('.st-art');
  if(art)art.querySelectorAll('img[loading="lazy"]').forEach(im=>{im.loading='eager'});
  const dist=Math.abs(el.getBoundingClientRect().top-v.getBoundingClientRect().top-86);
  const doSmooth=Boolean(smooth&&!REDUCED()&&dist<=v.clientHeight*2);
  storyJumpTarget=cid;
  align(doSmooth);
  syncUrl();
  const stopOnUser=()=>cancelStoryJump();
  const evs=['wheel','touchstart','pointerdown','keydown'];
  evs.forEach(ev=>v.addEventListener(ev,stopOnUser,{passive:true,once:true}));
  const scheduleSettle=(ms=350)=>{
    clearTimeout(_stJumpTm);
    _stJumpTm=setTimeout(()=>{
      if(storyJumpTarget!==cid)return;
      align(false);
      const pending=art?[...art.querySelectorAll('img')].some(im=>!im.complete):false;
      if(!pending)cancelStoryJump();
      else _stJumpTm=setTimeout(()=>{if(storyJumpTarget===cid){align(false);cancelStoryJump()}},600);
    },ms);
  };
  const onImgEvt=()=>{if(storyJumpTarget===cid){if(!doSmooth)align(false);scheduleSettle(250)}};
  if(art){
    art.addEventListener('load',onImgEvt,true);
    art.addEventListener('error',onImgEvt,true);
  }
  _stJumpCleanup=()=>{
    evs.forEach(ev=>v.removeEventListener(ev,stopOnUser));
    if(art){art.removeEventListener('load',onImgEvt,true);art.removeEventListener('error',onImgEvt,true)}
  };
  if(art&&typeof ResizeObserver!=='undefined'){
    _stJumpObs=new ResizeObserver(()=>{
      if(storyJumpTarget!==cid)return;
      if(!doSmooth)align(false);
      scheduleSettle(350);
    });
    _stJumpObs.observe(art);
  }
  if(!doSmooth)requestAnimationFrame(()=>{if(storyJumpTarget===cid)align(false)});
  scheduleSettle(doSmooth?700:450);
  _stJumpMaxTm=setTimeout(()=>{if(storyJumpTarget===cid){align(false);cancelStoryJump()}},2800);
}
const _STORY_PROG_KEY='ft_story_prog';
const _FS_ENTER_ICO='<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10"/></svg>';
const _FS_EXIT_ICO='<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 2.5V6H2.5M10 2.5V6h3.5M13.5 10H10v3.5M2.5 10H6v3.5"/></svg>';
function _syncStoryFsBtns(){
  const lbl=storyFs?tr('Exit full screen','Salir de pantalla completa'):tr('Full screen','Pantalla completa');
  const shortLbl=storyFs?tr('Exit full screen','Salir'):tr('Full screen','Pantalla completa');
  document.querySelectorAll('[data-stfs]').forEach(b=>{
    b.setAttribute('aria-pressed',String(storyFs));
    b.setAttribute('aria-label',lbl);
    b.setAttribute('title',lbl);
    const ico=storyFs?_FS_EXIT_ICO:_FS_ENTER_ICO;
    const sp=b.querySelector('.st-fs-lbl');
    if(sp){b.innerHTML=`${ico}<span class="st-fs-lbl">${esc(shortLbl)}</span>`}
    else{b.innerHTML=ico}
  });
}
function setStoryFs(on,fromNative=false){
  const next=Boolean(on);
  storyFs=next;
  document.body.classList.toggle('story-fs',storyFs);
  _syncStoryFsBtns();
  if(!fromNative&&typeof document!=='undefined'){
    if(storyFs){
      const el=document.documentElement;
      if(el&&el.requestFullscreen&&!document.fullscreenElement){el.requestFullscreen().catch(()=>{})}
    }else if(document.fullscreenElement&&document.exitFullscreen){
      document.exitFullscreen().catch(()=>{});
    }
  }
}
if(typeof document!=='undefined'){
  document.addEventListener('fullscreenchange',()=>{
    if(!document.fullscreenElement&&storyFs)setStoryFs(false,true);
  });
}
function _bindStorySwipe(){
  if(storySwipeBound)return;
  const v=$('v-story');
  if(!v)return;
  storySwipeBound=true;
  let sx=0,sy=0,st=0,tracking=false;
  v.addEventListener('touchstart',e=>{
    if(view!=='story'||storyView!=='book'||e.touches.length!==1)return;
    if($('panel').classList.contains('on')||$('lb').classList.contains('on')||$('askpanel').classList.contains('on'))return;
    if(e.target.closest&&e.target.closest('.st-tree-scroll,.mstrip,.st-map,input,select,textarea'))return;
    const t=e.touches[0];sx=t.clientX;sy=t.clientY;st=Date.now();tracking=true;
  },{passive:true});
  v.addEventListener('touchend',e=>{
    if(!tracking||!e.changedTouches.length)return;
    tracking=false;
    if(view!=='story'||storyView!=='book')return;
    const t=e.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy,dt=Date.now()-st;
    if(dt>600||Math.abs(dx)<64||Math.abs(dx)<Math.abs(dy)*1.6)return;
    const selBtn=dx<0?'.st-upnext.st-bnext, .st-bnav .st-bnext, .st-cover .st-bnext':'.st-bnav .st-bprev';
    const btn=document.querySelector(selBtn);
    if(btn)btn.click();
  },{passive:true});
  v.addEventListener('touchcancel',()=>{tracking=false},{passive:true});
}
function _storyProgLoad(){try{const raw=localStorage.getItem(_STORY_PROG_KEY);const d=raw&&JSON.parse(raw);return d&&typeof d==='object'?d:{}}catch{return {}}}
function _storyProgGet(vid){const d=_storyProgLoad();const e=d[vid];return {last:e&&typeof e.last==='string'?e.last:null,read:new Set(Array.isArray(e&&e.read)?e.read:[])}}
function _storyProgMark(vid,cid){
  if(!vid||!cid||cid==='__COVER__'||cid==='__END__'||cid==='cover'||cid==='end')return;
  const d=_storyProgLoad();
  const cur=d[vid]&&typeof d[vid]==='object'?d[vid]:{last:null,read:[]};
  cur.last=cid;
  const rd=Array.isArray(cur.read)?cur.read:[];
  if(!rd.includes(cid))rd.push(cid);
  cur.read=rd.slice(-80);
  d[vid]=cur;
  try{localStorage.setItem(_STORY_PROG_KEY,JSON.stringify(d))}catch{}
}
function _chapterThumb(ch){
  for(const b of (ch&&ch.blocks)||[]){
    if(b.type==='scene'&&b.url)return b.url;
    if(b.type==='scans'&&b.items){
      const pic=b.items.find(m=>m.u&&m.k&&m.k!=='doc');
      if(pic)return th(pic.u);
    }
  }
  return '';
}
function _romanNum(n){
  const r=['','I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII'];
  return r[n]||String(n);
}
function renderStoryReader(scrollCh=null){
  cancelStoryJump();
  const viewer=storyMe();
  const {mine,ext}=buildPersonalChapters(viewer);
  const canFilter=mine.length>0&&ext.length>0;
  let switchedAll=false;
  if(!canFilter)storyFilter='all';
  if(scrollCh&&storyFilter==='mine'&&!mine.some(x=>x.ch.id===scrollCh)&&ext.some(x=>x.ch.id===scrollCh)){storyFilter='all';switchedAll=true}
  const ordered=storyFilter==='mine'?mine:[...mine,...ext];
  storyMed=[];
  const isPersonal=ext.length===0||storyFilter==='mine';
  const writtenCnt=ordered.filter(x=>!x.auto&&!x.isClose).length;
  const autoCnt=ordered.filter(x=>x.auto&&!x.isClose).length;
  const sampleBanner=(C.writeStories==='sample'&&autoCnt>0)?`<div class="st-sample"><div><b>${writtenCnt>0
    ?tr(writtenCnt===1?'1 illustrated chapter written · more available':`${writtenCnt} illustrated chapters written · more available`,writtenCnt===1?'1 capítulo ilustrado escrito · hay más disponibles':`${writtenCnt} capítulos ilustrados escritos · hay más disponibles`)
    :tr('Auto-generated from your records','Generado automáticamente desde tus registros')}</b><p>${writtenCnt>0
    ?tr(`Your other ${autoCnt===1?'branch is':'branches are'} summarized automatically from records to save AI tokens. To craft illustrated chapters for more branches once they have enough research, set <code>"write_stories": "full"</code> in <code>site.json</code> or ask your AI agent.`,`Las otras ${autoCnt===1?'rama se resume':'ramas se resumen'} automáticamente desde los registros para ahorrar tokens. Para escribir capítulos ilustrados de más ramas cuando tengan suficiente investigación, configura <code>"write_stories": "full"</code> en <code>site.json</code> o pídeselo a tu agente de IA.`)
    :tr(`Once a branch has enough verified sources and life details, your AI agent can craft an illustrated sample chapter (check readiness with <code>story_check.py --readiness</code>).`,`Cuando una rama tenga suficientes fuentes verificadas y detalles de vida, tu agente de IA puede escribir un capítulo ilustrado de muestra (verifica con <code>story_check.py --readiness</code>).`)}</p></div></div>`:'';
  const hasClose=Boolean(ordered[0]&&ordered[0].isClose);
  const chDispNum=ix=>hasClose?ix:ix+1;
  const numTotal=Math.max(1,ordered.length-(hasClose?1:0));
  const prog=_storyProgGet(viewer);
  const partMap=new Map();
  ((STORY&&STORY.parts)||[]).forEach((pt,idx)=>{if(pt&&pt.id)partMap.set(pt.id,{...pt,num:idx+1})});
  const fsBtnHtml=(withLbl=false)=>{
    const lbl=storyFs?tr('Exit full screen','Salir de pantalla completa'):tr('Full screen','Pantalla completa');
    const shortLbl=storyFs?tr('Exit','Salir'):tr('Full screen','Pantalla completa');
    return `<button type="button" class="st-fs-btn" data-stfs="1" aria-pressed="${storyFs?'true':'false'}" aria-label="${esc(lbl)}" title="${esc(lbl)}">${storyFs?_FS_EXIT_ICO:_FS_ENTER_ICO}${withLbl?`<span class="st-fs-lbl">${esc(shortLbl)}</span>`:''}</button>`;
  };
  const mountStSeg=()=>{
    const sig=lang+':'+storyView;
    let seg=$('st-seg'),body=$('st-body');
    if(!seg||!body||seg.dataset.sig!==sig){
      const scrollFs=storyView==='scroll'?fsBtnHtml(true):'';
      $('story').innerHTML=`<div class="seg st-seg-row" id="st-seg" data-sig="${sig}" style="margin-bottom:14px"><div class="pill" data-pk="st-fmt" aria-label="${tr('Reading format','Formato de lectura')}"><button data-stv="book" class="${storyView==='book'?'on':''}">${tr('Book','Libro')}</button><button data-stv="scroll" class="${storyView==='scroll'?'on':''}">${tr('Scroll','Desplazar')}</button></div>${scrollFs}</div><div id="st-body"></div>`;
      seg=$('st-seg');body=$('st-body');
      syncSlider(seg.querySelector('.pill'),true);
    }else{
      seg.querySelectorAll('[data-stv]').forEach(b=>b.classList.toggle('on',b.dataset.stv===storyView));
      syncSlider(seg.querySelector('.pill'));
      _syncStoryFsBtns();
    }
    return body;
  };
  const authoredTitle=STORY&&STORY.title?locTxt(STORY.title):'';
  const authoredSub=STORY&&STORY.subtitle?locTxt(STORY.subtitle):'';
  const stTitle=isPersonal?tr(`${first(viewer)}'s Family Story`,`Historia familiar de ${first(viewer)}`):(authoredTitle||tr('The Complete Family Story','La historia familiar completa'));
  const stSub=isPersonal
    ?(viewer===me
      ?tr(`Personalized for ${first(viewer)}, tracing your close family and every direct ancestral branch.`, `Personalizada para ${first(viewer)}: recorriendo tu familia cercana y cada rama ancestral directa.`)
      :tr(`Tracing ${first(viewer)}'s close family and every direct ancestral branch.`, `Recorriendo la familia cercana de ${first(viewer)} y cada rama ancestral directa.`))
    :tr(`Exploring ${first(viewer)}'s direct lines alongside ${ext.length} extended & in-law branches.`,`Explorando las líneas directas de ${first(viewer)} junto con ${ext.length} ramas políticas y extendidas.`);
  stTrees=new Map();
  const partBannerFor=(ch,ix)=>{
    if(!ch.part||!partMap.has(ch.part))return '';
    const prevPart=ix>0?(ordered[ix-1].ch.part||''):'';
    if(prevPart===ch.part)return '';
    const pt=partMap.get(ch.part);
    const ptSub=pt.subtitle?locTxt(pt.subtitle):'';
    return `<div class="st-part-banner"><span class="st-part-k">${tr(`Part ${_romanNum(pt.num)}`,`Parte ${_romanNum(pt.num)}`)}</span><strong>${esc(locTxt(pt.title))}</strong>${ptSub?`<p>${esc(ptSub)}</p>`:''}</div>`;
  };
  const renderCh=({ch,direct,bpRel,isClose},ix,inBook=false)=>{
    const fnMap=new Map(),fnOrder=[];
    const body=(ch.blocks||[]).map(blk=>{
      if(blk.type==='p')return _fmtStoryPara(locTxt(blk),fnMap,fnOrder,ch.id);
      if(blk.type==='quote')return `<blockquote class="st-quote">${_fmtInlineMd(esc(locTxt(blk)))}${blk.cite?`<cite>${esc(blk.cite)}</cite>`:''}</blockquote>`;
      if(blk.type==='map'){
        const mapBtn=(!isClose&&ch.branch_person&&N[ch.branch_person])?`<button type="button" class="st-inline-go" data-map="${esc(ch.branch_person)}">${tr('View on Map','Ver en el mapa')} &rarr;</button>`:'';
        return mapBtn?_storyMapSvg(blk).replace('</figcaption>',`${mapBtn}</figcaption>`):_storyMapSvg(blk);
      }
      // A period view of a place or event: sets the scene, never presented as the family's own
      if(blk.type==='scene'&&blk.url){
        const cap=locTxt(blk.caption),src=/^https:\/\//.test(blk.source||'')?blk.source:'';
        const credit=esc(blk.credit||'');
        const md=detectMedium({u:blk.url,k:'photo',t:cap,md:blk.medium},null);
        const mdLbl=md==='engraving'?tr('Engraving / Drawing','Grabado / Dibujo'):md==='painting'?tr('Painting / Pastel','Pintura / Pastel'):md==='drawing'?tr('Drawing','Dibujo'):md==='postcard'?tr('Historical postcard','Postal histórica'):tr('Photo','Foto');
        // Opens in the lightbox like any other picture, keeping its credit, medium, and location map there
        const idx=storyMed.length;
        storyMed.push({u:blk.url,k:'photo',t:[cap,blk.credit].filter(Boolean).join(' · '),eu:src,md,yr:blk.date||''});
        return `<figure class="st-scene"><button type="button" data-lb="st:${idx}"><img src="${esc(blk.url)}" alt="${esc(cap)}" loading="lazy" decoding="async"></button><figcaption>${esc(cap)}<small><span class="st-med">${esc(mdLbl)}</span>${credit?` · ${src?`<a href="${esc(src)}" target="_blank" rel="noopener noreferrer">${credit}</a>`:credit}`:''}</small></figcaption></figure>`;
      }
      if(blk.type==='famgrid'){
        return `<div class="st-fam">`+(blk.groups||[]).map(([lbl,pids])=>`<div class="st-fgrp"><h4>${esc(lbl)}</h4><div class="chips">${pids.map(pid=>ppChip(pid)).join('')}</div></div>`).join('')+`</div>`;
      }
      if(blk.type==='scans'&&blk.items&&blk.items.length){
        const baseIdx=storyMed.length;
        blk.items.forEach(m=>storyMed.push(m));
        const card=(m,j)=>{const mt=medTitle(m.t,m.te);const tagA=ANNOT[m.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button type="button" class="mcard" data-lb="st:${baseIdx+j}">${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`};
        // Photographs are part of the telling, so they stay on the page; only document scans fold away
        const docs=[],pics=[];
        blk.items.forEach((m,j)=>(!m.k||m.k==='doc'?docs:pics).push([m,j]));
        const n=docs.length;
        return (pics.length?`<div class="st-pics">${pics.map(([m,j])=>{const mt=medTitle(m.t,m.te);return `<figure><button type="button" data-lb="st:${baseIdx+j}"><img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"></button><figcaption>${esc(mt)}</figcaption></figure>`}).join('')}</div>`:'')+(n?`<details class="st-recs"><summary><span class="st-rec">${DOC_SVG}<span>${n===1?tr('1 original record','1 registro original'):tr(`${n} original records`,`${n} registros originales`)} <span class="st-rec-go" aria-hidden="true">&#8250;</span></span></span></summary><div class="mstrip">${docs.map(([m,j])=>card(m,j)).join('')}</div></details>`:'');
      }
      if(blk.type==='crop'&&blk.box&&blk.box.length===4){
        return `<button type="button" class="st-rec" data-lburl="${esc(blk.url)}" data-lbbox="${blk.box.join(',')}">${DOC_SVG}<span>${esc(locTxt(blk.caption))} <span class="st-rec-go" aria-hidden="true">&#8599;</span></span></button>`;
      }
      if(blk.type==='wipe'&&blk.before&&blk.after){
        const stPct=Math.max(5,Math.min(95,Number(blk.start||50)));
        const bLbl=locTxt(blk.before_label)||tr('Then','Antes');
        const aLbl=locTxt(blk.after_label)||tr('Now','Ahora');
        const cap=locTxt(blk.caption);
        const cred=blk.credit?`<span class="st-cred">${esc(blk.credit)}</span>`:'';
        const src=blk.source&&/^https?:\/\//.test(blk.source)?` <a href="${esc(safeHref(blk.source))}" target="_blank" rel="noopener noreferrer">${tr('Source','Fuente')} &#8599;</a>`:'';
        return `<figure class="st-wipe"><div class="st-wipe-hd"><span class="st-wipe-badge">&#8596; ${tr('Then &amp; Now','Antes y Ahora')}</span><span class="st-wipe-hint">${tr('Drag slider to compare','Desliza para comparar')}</span></div><div class="wipe-frame" data-wipe-start="${stPct}" style="--wipe:${stPct}%"><img class="wipe-after" src="${esc(blk.after)}" alt="${esc(aLbl)}" loading="lazy" decoding="async" draggable="false"><img class="wipe-before" src="${esc(blk.before)}" alt="${esc(bLbl)}" loading="lazy" decoding="async" draggable="false"><span class="wipe-tag left">${esc(bLbl)}</span><span class="wipe-tag right">${esc(aLbl)}</span><div class="wipe-line" role="slider" tabindex="0" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${stPct}" aria-label="${esc(tr(`Compare ${bLbl} and ${aLbl}`,`Comparar ${bLbl} y ${aLbl}`))}"><span class="wipe-handle" aria-hidden="true">&#8596;</span></div></div>${(cap||cred||src)?`<figcaption>${cap?esc(cap):''}${cred}${src}</figcaption>`:''}</figure>`;
      }
      return '';
    }).join('');
    (ch.sources||[]).forEach(sid=>{if(!fnMap.has(sid)&&S[sid]){fnOrder.push(sid);fnMap.set(sid,fnOrder.length)}});
    const fnList=fnOrder.length?`<details class="st-fn" id="fn-box-${esc(ch.id)}"><summary hidden>${tr('Sources','Fuentes')} (${fnOrder.length})</summary><ol>`+fnOrder.map(sid=>{
      const s=S[sid],fnId=`fn-${esc(ch.id)}-${esc(sid)}`;
      if(!s)return `<li id="${fnId}">${esc(sid)}</li>`;
      const {imgs}=srcMedia(s);
      if(imgs.length)return `<li id="${fnId}"><button type="button" data-lbs="${esc(sid)}">${esc(s.t)}</button></li>`;
      if(/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(s.u||''))return `<li id="${fnId}"><a href="${esc(s.u)}" target="_blank" rel="noopener noreferrer">${esc(s.t)} &#8599;</a></li>`;
      return `<li id="${fnId}">${esc(s.t)}</li>`;
    }).join('')+'</ol></details>':'';
    const tree=isClose?'':storyTreeHtml(ch,viewer);
    const hasSrc=fnOrder.length>0,hasAsk=!isClose&&askEnabled;
    const srcBtn=hasSrc?`<button type="button" class="st-meta-src" data-stsrc="fn-box-${esc(ch.id)}" aria-expanded="false"><span class="chev" aria-hidden="true">&#9656;</span><span>${fnOrder.length} ${tr(fnOrder.length===1?'Source':'Sources',fnOrder.length===1?'fuente':'fuentes')}</span></button>`:'';
    const askBtn=hasAsk?`<button type="button" class="st-meta-ask" data-stask="${esc(ch.id)}" data-stq="${esc(ch.ask_prompt?locTxt(ch.ask_prompt):'')}"><span class="st-ask-full">${tr(`Ask ${esc(askName())} about this chapter`,`Preguntar a ${esc(askName())} sobre este capítulo`)}</span><span class="st-ask-short">${tr(`Ask ${esc(askName())}`,`Preguntar a ${esc(askName())}`)}</span></button>`:'';
    const endMatter=(hasSrc||hasAsk)?`<div class="st-meta-foot"><div class="st-meta-row">${srcBtn}${askBtn}</div>${fnList}</div>`:'';
    let chCue='';
    if(!isClose&&ch.branch_person&&N[ch.branch_person]&&!N[ch.branch_person].u13){
      const bpId=ch.branch_person;
      const bpAnc=anc[bpId]||(anc[bpId]=up(bpId));
      let leadId=null;
      for(const [aid,d] of bpAnc){if(d<=4&&!N[aid].pub&&!N[aid].lv&&!N[aid].u13&&(RQ[aid]||N[aid].pa.length<2)){leadId=aid;if(RQ[aid])break}}
      if(leadId){
        if(isResearchOn()){
          const lrq=RQ[leadId],isExh=Boolean(lrq&&lrq.st==='exh'),isBlk=Boolean(isExh&&lrq&&lrq.blk);
          const cTag=isBlk?tr('🔒 Blocked / offline','🔒 Bloqueado / fuera de línea'):(isExh?tr('⊘ Checked & not found','⊘ Revisado sin resultado'):tr('○ Open research lead','○ Línea aún sin investigar'));
          const cLine=(lrq&&(lrq.next||lrq.sum))?fmtResearchTxt(lrq.next||lrq.sum,165):tr(`Still looking for ${dispName(leadId)}'s parents.`, `Aún buscamos a los padres de ${dispName(leadId)}.`);
          chCue=`<div class="st-rcue ${isBlk?'blk':(isExh?'exh':'open')}"><div class="st-rcue-l"><span class="rbadge ${isBlk?'rb-blk':(isExh?'rb-exh':'rb-open')}">${cTag}</span><span>${cLine}</span></div><button type="button" data-contrib="${esc(leadId)}" data-contrib-ch="${esc(locTxt(ch.title))}">${tr('Have a photo or clue?','¿Tienes foto o pista?')} &rarr;</button></div>`;
        }else if(rcuesPref==='unset'){
          chCue=`<div class="st-optin"><span>${tr('This branch has open research questions. Want to see research clues as you read?','Esta rama tiene preguntas de investigación abiertas. ¿Quieres ver pistas mientras lees?')}</span><div style="display:flex;gap:6px;flex-wrap:wrap"><button type="button" class="act on" data-rc="on">${tr('Show clues','Mostrar pistas')}</button><button type="button" class="act" data-rc="off">${tr('Keep clean','Seguir limpio')}</button></div></div>`;
        }
      }
    }
    const prevCh=ix>0?ordered[ix-1].ch:null,nextCh=ix<ordered.length-1?ordered[ix+1].ch:null;
    const stepNav=(!inBook&&ordered.length>1)?`<div class="st-stepnav">${prevCh?`<button type="button" class="st-step" data-stjump="${esc(prevCh.id)}">&larr; <span>${esc(locTxt(prevCh.title))}</span></button>`:'<span></span>'}${nextCh?`<button type="button" class="st-step next" data-stjump="${esc(nextCh.id)}"><span>${tr('Next','Siguiente')}: ${esc(locTxt(nextCh.title))}</span> &rarr;</button>`:''}</div>`:'';
    const line=isClose?'':_storyLine(ch),bp=ch.branch_person;
    const kin=bp&&N[viewer]&&[viewer,...N[viewer].sp.map(x=>x[0])].some(b=>b===bp||(N[b]&&blood(bp,b)));
    const badge=bpRel&&!line&&!isClose&&(kin||!tree)?`<span class="st-badge"${direct?'':' style="opacity:.78"'}>${esc(bpRel)}</span>`:'';
    const div=(!inBook&&canFilter&&storyFilter==='all'&&ix===mine.length)?`<div class="st-div">${tr('Extended &amp; in-law family branches','Ramas políticas y extendidas')}</div>`:'';
    const pBanner=partBannerFor(ch,ix);
    const kicker=isClose?(viewer===me?tr('Your Close Family','Tu Familia Cercana'):tr(`${first(viewer)}'s Close Family`,`Familia Cercana de ${first(viewer)}`)):`${tr('Chapter','Capítulo')} ${chDispNum(ix)}${ch.years?` · ${esc(ch.years)}`:''}`;
    return `${div}${pBanner}<article class="st-ch${isClose?' st-close':''}" id="ch-${esc(ch.id)}"><div class="st-kicker"><span>${kicker}</span>${badge}</div><h2>${esc(locTxt(ch.title))}</h2>${ch.subtitle?`<p class="st-sub">${esc(locTxt(ch.subtitle))}</p>`:''}${tree||line}${body}${endMatter}${chCue}${stepNav}</article>`;
  };
  $('story').classList.add('story-mode');
  if(storyView==='book'){
    let bookId=scrollCh&&ordered.some(x=>x.ch.id===scrollCh)?scrollCh:(storyBookCh==='cover'||storyBookCh==='end'?storyBookCh:(storyBookCh&&ordered.some(x=>x.ch.id===storyBookCh)?storyBookCh:'cover'));
    if(!ordered.length)bookId='cover';
    storyBookCh=bookId;
    activeStoryCh=(bookId==='cover'||bookId==='end')?null:bookId;
    if(activeStoryCh){_storyProgMark(viewer,activeStoryCh);prog.last=activeStoryCh;prog.read.add(activeStoryCh)}
    const bookIx=(bookId==='cover'||bookId==='end')?-1:ordered.findIndex(x=>x.ch.id===bookId);
    const isIntro=bookIx===0&&hasClose;
    const chNum=bookIx<0?0:chDispNum(bookIx);
    const pct=bookId==='end'?100:(bookIx<0||!ordered.length?0:Math.round(((bookIx+1)/ordered.length)*100));
    const posLbl=bookId==='cover'?tr('Title Page','Portada'):(bookId==='end'?tr('Epilogue','Epílogo'):(isIntro?tr('Introduction','Introducción'):tr(`Chapter ${chNum} of ${numTotal}`,`Capítulo ${chNum} de ${numTotal}`)));
    const curTitle=bookIx>=0?locTxt(ordered[bookIx].ch.title):'';
    const bookExpandBtn=canFilter?(storyFilter==='mine'
      ?`<button type="button" class="st-nav-more" data-stf="all"><span class="chev" aria-hidden="true">&#9656;</span><span>${tr(`${ext.length} more family branches`,`${ext.length} ramas más`)}</span></button>`
      :`<button type="button" class="st-nav-more" data-stf="mine"><span class="chev" aria-hidden="true">&#9662;</span><span>${tr(`Extended & in-law (${ext.length})`,`Extendidas (${ext.length})`)}</span></button>`):'';
    const tocMine=ordered.slice(0,mine.length);
    const tocExt=storyFilter==='all'?ordered.slice(mine.length):[];
    const fmtTocList=(items,offset)=>{
      let lastPt='';
      return items.map((item,i)=>{
        const ix=offset+i,{ch,isClose}=item;
        let hdr='';
        if(ch.part&&partMap.has(ch.part)&&ch.part!==lastPt){
          lastPt=ch.part;
          const pt=partMap.get(ch.part);
          hdr=`<div class="st-toc-part">${tr(`Part ${_romanNum(pt.num)}`,`Parte ${_romanNum(pt.num)}`)} · ${esc(locTxt(pt.title))}</div>`;
        }
        const done=prog.read.has(ch.id)?`<span class="st-toc-done" title="${tr('Read','Leído')}">&#10003;</span>`:'';
        return hdr+`<button type="button" class="st-nav${ch.id===bookId?' on':''}" data-stjump="${esc(ch.id)}"><span>${done}${isClose?esc(locTxt(ch.title)):`${tr('Ch.','Cap.')} ${chDispNum(ix)} · ${esc(locTxt(ch.title))}`}</span><small>${esc(ch.years||(isClose?tr('Intro','Intro'):''))}</small></button>`;
      }).join('');
    };
    const tocItems=`<button type="button" class="st-nav${bookId==='cover'?' on':''}" data-stjump="__COVER__"><span>${tr('Title Page & Contents','Portada e índice')}</span><small>${numTotal} ${tr('ch.','cap.')}</small></button>`+
      fmtTocList(tocMine,0)+
      bookExpandBtn+
      fmtTocList(tocExt,mine.length)+
      (ordered.length?`<button type="button" class="st-nav${bookId==='end'?' on':''}" data-stjump="__END__"><span>${tr('To Be Continued','Continuará')}</span><small>${tr('End','Fin')}</small></button>`:'');
    let pageBody='';
    const yrs=ordered.flatMap(({ch})=>(ch.years||'').match(/\d{4}/g)||[]).map(Number).filter(Boolean);
    const spanTxt=yrs.length?`${Math.min(...yrs)} – ${Math.max(...yrs)} · `:'';
    if(bookId==='cover'){
      const readChCount=ordered.filter(({ch,isClose})=>!isClose&&prog.read.has(ch.id)).length;
      const allRead=numTotal>0&&readChCount>=numTotal;
      const hasMoreExt=canFilter&&storyFilter==='mine'&&ext.length>0;
      const rawResumeIx=prog.last?ordered.findIndex(({ch})=>ch.id===prog.last):-1;
      const firstUnreadIx=ordered.findIndex(({ch,isClose})=>!isClose&&!prog.read.has(ch.id));
      const resumeIx=(!allRead&&rawResumeIx===ordered.length-1&&firstUnreadIx>=0)?firstUnreadIx:rawResumeIx;
      const hasResume=!allRead&&resumeIx>=0&&(resumeIx>0||prog.read.size>0);
      const startTarget=hasResume?ordered[resumeIx]:ordered[0];
      const fmtCoverList=(items,offset)=>{
        let lastPt='';
        return items.map((item,i)=>{
          const ix=offset+i,{ch,isClose}=item;
          let hdr='';
          if(ch.part&&partMap.has(ch.part)&&ch.part!==lastPt){
            lastPt=ch.part;
            const pt=partMap.get(ch.part);
            const ptSub=pt.subtitle?locTxt(pt.subtitle):'';
            hdr=`<div class="st-ctoc-part"><span>${tr(`Part ${_romanNum(pt.num)}`,`Parte ${_romanNum(pt.num)}`)} · ${esc(locTxt(pt.title))}</span>${ptSub?`<small>${esc(ptSub)}</small>`:''}</div>`;
          }
          const isRead=prog.read.has(ch.id);
          return hdr+`<button type="button" class="st-ctoc-row${isRead?' is-read':''}" data-stjump="${esc(ch.id)}"><span class="st-ctoc-num">${isRead?'&#10003;':(isClose?'✦':chDispNum(ix))}</span><span class="st-ctoc-t">${esc(locTxt(ch.title))}</span><span class="st-ctoc-dot" aria-hidden="true"></span><span class="st-ctoc-yr">${esc(ch.years||'')}</span><span class="st-ctoc-arr" aria-hidden="true">&rarr;</span></button>`;
        }).join('');
      };
      const coverExpand=canFilter?(storyFilter==='mine'
        ?`<button type="button" class="st-nav-more" data-stf="all"><span class="chev" aria-hidden="true">&#9656;</span><span>${tr(`${ext.length} more family branches (extended & in-law)`,`${ext.length} ramas extendidas más`)}</span></button>`
        :`<button type="button" class="st-nav-more" data-stf="mine"><span class="chev" aria-hidden="true">&#9662;</span><span>${tr(`Extended & in-law family branches (${ext.length})`,`Ramas políticas y extendidas (${ext.length})`)}</span></button>`):'';
      const coverToc=fmtCoverList(tocMine,0)+coverExpand+fmtCoverList(tocExt,mine.length);
      const fwTxt=STORY&&STORY.foreword?locTxt(STORY.foreword):'';
      const coverCta=ordered.length?(allRead?(hasMoreExt
        ?`<div class="st-cover-cta"><button type="button" class="st-start-cta is-resume st-bnext" data-stf="all" data-stf-go="1"><span class="st-start-txt"><strong>${tr(`Explore ${ext.length} More Branches`,`Explorar ${ext.length} ramas más`)}</strong><small>${tr(`All ${numTotal} direct chapters read`,`Los ${numTotal} capítulos directos leídos`)}</small></span><i aria-hidden="true">&rarr;</i></button><div class="st-start-sub"><button type="button" class="st-start-sec" data-stjump="${esc(ordered[0].ch.id)}">${tr('Read again from the beginning','Volver a leer desde el principio')}</button><span>${tr('or pick any chapter below','o elige cualquier capítulo abajo')}</span></div></div>`
        :`<div class="st-cover-cta"><button type="button" class="st-start-cta is-resume st-bnext" data-stjump="${esc(ordered[0].ch.id)}"><span class="st-start-txt"><strong>${tr('Read Again','Volver a leer')}</strong><small>${tr(`All ${numTotal} chapters read`,`Los ${numTotal} capítulos leídos`)}</small></span><i aria-hidden="true">&rarr;</i></button><div class="st-start-sub">${tr('or pick any chapter below','o elige cualquier capítulo abajo')}</div></div>`)
        :(hasResume
        ?`<div class="st-cover-cta"><button type="button" class="st-start-cta is-resume st-bnext" data-stjump="${esc(startTarget.ch.id)}"><span class="st-start-txt"><strong>${tr('Continue Reading','Seguir leyendo')}</strong><small>${startTarget.isClose?tr('Introduction','Introducción'):`${tr('Ch.','Cap.')} ${chDispNum(resumeIx)}`} · ${esc(locTxt(startTarget.ch.title))}</small></span><i aria-hidden="true">&rarr;</i></button><div class="st-start-sub">${resumeIx>0?`<button type="button" class="st-start-sec" data-stjump="${esc(ordered[0].ch.id)}">${tr('Start from the beginning','Empezar desde el principio')}</button>`:''}<span>${tr('or pick any chapter below','o elige cualquier capítulo abajo')}</span></div></div>`
        :`<div class="st-cover-cta"><button type="button" class="st-start-cta st-bnext" data-stjump="${esc(ordered[0].ch.id)}"><span>${tr('Start Reading','Empezar a leer')}</span><i aria-hidden="true">&rarr;</i></button><div class="st-start-sub">${tr('or pick any chapter below','o elige cualquier capítulo abajo')}</div></div>`)):'' ;
      const coverFootBtn=allRead&&hasMoreExt
        ?`<button type="button" class="st-bnext" data-stf="all" data-stf-go="1"><span>${tr(`Explore ${ext.length} More`,`Explorar ${ext.length} más`)}</span> &rarr;</button>`
        :`<button type="button" class="st-bnext" data-stjump="${esc(startTarget.ch.id)}"><span>${allRead?tr('Read Again','Volver a leer'):(hasResume?tr('Continue','Seguir'):tr('Start Reading','Empezar'))}</span> &rarr;</button>`;
      const coverFootNav=ordered.length?`<nav class="st-bnav st-bnav-cover" aria-label="${tr('Start reading','Comenzar lectura')}"><span></span><span class="st-bnav-pg">${readChCount>0?tr(`${readChCount} of ${numTotal} read`,`${readChCount} de ${numTotal} leídos`):tr('Cover','Portada')}</span>${coverFootBtn}</nav>`:'';
      pageBody=`<div class="st-cover"><div class="st-cover-kicker">${tr('Family History','Historia familiar')}</div><h2>${esc(stTitle)}</h2><p class="st-cover-sub">${esc(authoredSub||stSub)}</p>${authoredSub?`<div class="st-cover-meta">${spanTxt}${numTotal} ${tr('Chapters','Capítulos')} · ${esc(isPersonal?tr(`Direct lines of ${first(viewer)}`,`Líneas directas de ${first(viewer)}`):tr(`Includes ${ext.length} extended branches`,`Incluye ${ext.length} ramas extendidas`))}</div>`:`<div class="st-cover-meta">${spanTxt}${numTotal} ${tr('Chapters','Capítulos')}</div>`}<div class="st-cover-orn" aria-hidden="true">&#10022; &#10022; &#10022;</div>${fwTxt?`<p class="st-cover-fw">${_fmtInlineMd(esc(fwTxt))}</p>`:''}${coverCta}${sampleBanner}<div class="st-cover-toc"><h3>${tr('Table of Contents','Índice')}</h3><div class="st-cover-list">${coverToc}</div></div></div>${coverFootNav}`;
    }else if(bookId==='end'){
      const lastItem=ordered[ordered.length-1],lastCh=lastItem.ch;
      const lastLbl=locTxt(lastCh.title);
      const lastShort=lastItem.isClose?tr('Intro','Intro'):`${tr('Ch.','Cap.')} ${chDispNum(ordered.length-1)}`;
      const hasMoreExt=canFilter&&storyFilter==='mine'&&ext.length>0;
      const endRightPill=hasMoreExt
        ?`<button type="button" class="st-bnext st-bnext-pill" data-stf="all" data-stf-go="1"><span class="st-bnext-in"><span class="st-bnext-k">${tr('Extended Family','Familia extendida')}</span><strong class="st-bnext-t">${tr(`Explore ${ext.length} more branches`,`Explorar ${ext.length} ramas más`)}</strong></span><span class="st-bnext-arr" aria-hidden="true">&rarr;</span></button>`
        :`<button type="button" class="st-bnext st-bnext-pill" data-stjump="__COVER__"><span class="st-bnext-in"><strong class="st-bnext-t">${tr('Back to Contents','Volver al índice')}</strong></span><span class="st-bnext-arr" aria-hidden="true">&#8617;</span></button>`;
      const endMeta=`${spanTxt}${numTotal} ${hasMoreExt?tr('Direct Chapters','Capítulos directos'):tr('Chapters','Capítulos')}`;
      const endCopy=hasMoreExt
        ?tr(
          `You’ve reached the end of the chapters written so far along ${viewer===me?'your':`${esc(first(viewer))}’s`} direct lines. ${ext.length} more chapters are already waiting on extended and in-law branches. Have an old photo, a memory, or a detail to add?`,
          `Has llegado al final de los capítulos escritos hasta ahora en ${viewer===me?'tus líneas directas':`las líneas directas de ${esc(first(viewer))}`}. Ya hay ${ext.length} capítulos más esperándote en las ramas extendidas y políticas. ¿Tienes una foto antigua, un recuerdo o algún detalle que añadir?`
        )
        :tr(
          'You’ve reached the end of the chapters we’ve written so far, with plenty more family stories still waiting to be told. Have an old photo, a memory, or a detail to add?',
          'Has llegado al final de los capítulos escritos hasta ahora, y todavía quedan muchas más historias familiares por contar. ¿Tienes una foto antigua, un recuerdo o algún detalle que añadir?'
        );
      pageBody=`<div class="st-end"><div class="st-cover-kicker">${tr('To Be Continued','Continuará')}</div><h2>${tr('The Story So Far','La historia hasta ahora')}</h2><div class="st-cover-meta">${endMeta}</div><div class="st-cover-orn" aria-hidden="true">&#10022; &#10022; &#10022;</div><p>${endCopy}</p><div class="st-end-act"><button type="button" class="st-end-contrib" data-contrib="__STORY__">${tr('Share a story or photo','Compartir historia o foto')}</button></div><p class="st-end-note">${tr('Details about living relatives are intentionally left out for privacy.','Los detalles sobre familiares vivos se han omitido intencionalmente por privacidad.')}</p></div><nav class="st-bnav st-bnav-pills" aria-label="${tr('Chapter navigation','Navegación de capítulos')}"><button type="button" class="st-bprev st-bprev-pill" data-stjump="${esc(lastCh.id)}" title="${esc(lastLbl)}" aria-label="${esc(tr('Previous: ','Anterior: ')+lastLbl)}">&larr; <span>${esc(lastShort)}</span></button>${endRightPill}</nav>`;
    }else{
      const prevId=bookIx>0?ordered[bookIx-1].ch.id:'__COVER__';
      const prevLbl=bookIx>0?locTxt(ordered[bookIx-1].ch.title):tr('Contents','Índice');
      const prevShort=bookIx===0?tr('Contents','Índice'):(ordered[bookIx-1].isClose?tr('Intro','Intro'):`${tr('Ch.','Cap.')} ${chDispNum(bookIx-1)}`);
      const nextItem=bookIx<ordered.length-1?ordered[bookIx+1]:null;
      const nextId=nextItem?nextItem.ch.id:'__END__';
      const nextLbl=nextItem?locTxt(nextItem.ch.title):tr('Finish Reading','Finalizar lectura');
      const nextPill=nextItem
        ?`<button type="button" class="st-upnext st-bnext st-bnext-pill" data-stjump="${esc(nextId)}"><span class="st-bnext-in"><span class="st-bnext-k">${nextItem.isClose?tr('Intro','Intro'):`${tr('Ch.','Cap.')} ${chDispNum(bookIx+1)}`}</span><strong class="st-bnext-t">${esc(nextLbl)}</strong></span><span class="st-bnext-arr" aria-hidden="true">&rarr;</span></button>`
        :`<button type="button" class="st-bnext st-bnext-pill" data-stjump="__END__"><span class="st-bnext-in"><strong class="st-bnext-t">${esc(nextLbl)}</strong></span><span class="st-bnext-arr" aria-hidden="true">&rarr;</span></button>`;
      pageBody=renderCh(ordered[bookIx],bookIx,true)+`<nav class="st-bnav st-bnav-pills" aria-label="${tr('Chapter navigation','Navegación de capítulos')}"><button type="button" class="st-bprev st-bprev-pill" data-stjump="${esc(prevId)}" title="${esc(prevLbl)}" aria-label="${esc(tr('Previous: ','Anterior: ')+prevLbl)}">&larr; <span>${esc(prevShort)}</span></button>${nextPill}</nav>`;
    }
    const stBody=mountStSeg();
    stBody.innerHTML=`<div class="st-book" style="animation:fadeUp 200ms var(--ease-out) both"><div class="st-bbar-wrap"><div class="st-bbar"><button type="button" class="st-toc-btn" id="st-toc-btn" aria-expanded="${storyTocOpen?'true':'false'}">&#9776; ${tr('Contents','Índice')} <span class="chev" aria-hidden="true">&#9662;</span></button>${curTitle?`<span class="st-btitle">${esc(curTitle)}</span>`:''}<div class="st-bbar-r"><span class="st-bpos">${esc(posLbl)}</span>${fsBtnHtml(false)}</div></div><nav class="st-btoc" id="st-btoc" aria-label="${tr('Table of Contents','Índice')}"${storyTocOpen?'':' hidden'}>${tocItems}</nav></div><div class="st-page"><div class="st-bprog"><i style="width:${pct}%"></i></div>${pageBody}</div><div class="st-bhint" aria-hidden="true"><span class="st-bhint-desk">&larr; / &rarr; ${tr('to turn pages','para pasar de página')}</span><span class="st-bhint-touch">${tr('Swipe left or right to turn pages','Desliza a izquierda o derecha para pasar de página')}</span></div></div>`;
    _bindStorySwipe();
    paintStoryTrees();
    document.querySelectorAll('#story .wipe-frame').forEach(f=>initWipeSlider(f,f.querySelector('.wipe-line'),{start:Number(f.dataset.wipeStart||50),clickFrame:true,label:true}));
    $('v-story').scrollTop=0;
    requestAnimationFrame(()=>{if($('v-story'))$('v-story').scrollTop=0});
    if(switchedAll)syncUrl();
    return;
  }
  const railToggle=canFilter?(storyFilter==='mine'
    ?`<button type="button" class="st-nav-more" data-stf="all"><span class="chev" aria-hidden="true">&#9656;</span><span>${tr(`${ext.length} more family branches`,`${ext.length} ramas más`)}</span></button>`
    :`<button type="button" class="st-nav-more" data-stf="mine"><span class="chev" aria-hidden="true">&#9662;</span><span>${tr(`Extended & in-law (${ext.length})`,`Extendidas (${ext.length})`)}</span></button>`):'';
  const fmtRailList=(items,offset)=>{
    let lastPt='';
    return items.map((item,i)=>{
      const ix=offset+i,{ch,isClose}=item;
      let hdr='';
      if(ch.part&&partMap.has(ch.part)&&ch.part!==lastPt){
        lastPt=ch.part;
        const pt=partMap.get(ch.part);
        hdr=`<div class="st-rail-part">${tr(`Part ${_romanNum(pt.num)}`,`Parte ${_romanNum(pt.num)}`)} · ${esc(locTxt(pt.title))}</div>`;
      }
      return hdr+`<button type="button" class="st-nav${ix===0?' on':''}" data-stjump="${esc(ch.id)}">${isClose?esc(locTxt(ch.title)):`${tr('Ch.','Cap.')} ${chDispNum(ix)} · ${esc(locTxt(ch.title))}`}<small>${esc(ch.years||(isClose?tr('Close family','Familia cercana'):''))}</small></button>`;
    }).join('');
  };
  const railMine=fmtRailList(ordered.slice(0,mine.length),0);
  const railExt=storyFilter==='all'?fmtRailList(ordered.slice(mine.length),mine.length):'';
  const rail=`<nav class="st-rail" aria-label="${tr('Chapters','Capítulos')}"><div class="st-rail-h">${tr('Chapters','Capítulos')}</div>${railMine}${railToggle}${railExt}<div class="st-prog"><i id="st-prog-bar"></i></div></nav>`;
  const moreCard=(canFilter&&storyFilter==='mine')
    ?`<div class="st-more"><p>${tr(`${ext.length} more chapters cover extended & in-law branches.`,`${ext.length} capítulos más cubren ramas políticas y extendidas.`)}</p><button type="button" class="ov-sec-link" data-stf="all">${tr(`Show ${ext.length} more stories`,`Mostrar ${ext.length} historias más`)} &rarr;</button></div>`
    :'';
  const arts=ordered.map((item,ix)=>renderCh(item,ix,false)).join('')+moreCard;
  const stBody=mountStSeg();
  stBody.innerHTML=`<div class="st-sfs-bar"><span class="st-sfs-t">${esc(stTitle)}</span><button type="button" class="st-fs-btn" data-stfs="1" aria-pressed="${storyFs?'true':'false'}" aria-label="${tr('Exit full screen','Salir de pantalla completa')}">${_FS_EXIT_ICO}<span class="st-fs-lbl">${tr('Exit full screen','Salir')}</span></button></div><h2 style="font-size:34px">${esc(stTitle)}</h2><p class="mut">${esc(authoredSub||stSub)}</p>${sampleBanner}<div class="st-wrap">${rail}<div class="st-art">${arts}</div></div>`;
  paintStoryTrees();
  document.querySelectorAll('#story .wipe-frame').forEach(f=>initWipeSlider(f,f.querySelector('.wipe-line'),{start:Number(f.dataset.wipeStart||50),clickFrame:true,label:true}));
  if(!scrollCh){$('v-story').scrollTop=0;requestAnimationFrame(()=>{if($('v-story')&&!storyJumpTarget)$('v-story').scrollTop=0})}
  if(switchedAll)syncUrl();
  if(!storyScrollBound){
    storyScrollBound=true;
    $('v-story').addEventListener('scroll',()=>{
      if(view!=='story'||storyView==='book')return;
      const v=$('v-story'),bar=$('st-prog-bar');
      if(bar){const pct=Math.max(0,Math.min(100,(v.scrollTop/Math.max(1,v.scrollHeight-v.clientHeight))*100));bar.style.width=pct.toFixed(1)+'%'}
      if(storyJumpTarget)return;
      const els=[...document.querySelectorAll('.st-ch')];
      let cur=els[0]&&els[0].id.replace(/^ch-/,'');
      if(els.length&&v.scrollTop+v.clientHeight>=v.scrollHeight-24){
        cur=els[els.length-1].id.replace(/^ch-/,'');
      }else{
        for(const el of els){if(el.getBoundingClientRect().top<=150)cur=el.id.replace(/^ch-/,'')}
      }
      if(cur&&cur!==activeStoryCh){activeStoryCh=cur;_storyProgMark(storyMe(),cur);schedUrlSync()}
      document.querySelectorAll('.st-nav').forEach(b=>{
        const on=b.dataset.stjump===cur,moved=on&&!b.classList.contains('on');
        b.classList.toggle('on',on);
        // keep the current chapter in sight in a long list, without moving the page
        if(moved){
          const r=b.parentElement,box=r.getBoundingClientRect(),it=b.getBoundingClientRect();
          r.scrollBy({top:Math.min(0,it.top-box.top-32)+Math.max(0,it.bottom-box.bottom+22),left:Math.min(0,it.left-box.left-8)+Math.max(0,it.right-box.right+8)});
        }
      });
    },{passive:true});
  }
  if(scrollCh)jumpToStoryCh(scrollCh,false);
}
function mountOvSeg(active){
  const sig=lang+':'+(isResearchOn()?'1':'0');
  let seg=$('ov-seg'),body=$('ov-body');
  if(!seg||!body||seg.dataset.sig!==sig){
    $('overview').innerHTML=`<div class="seg" id="ov-seg" data-sig="${sig}" style="margin-bottom:14px"><div class="pill"><button data-ovm="dash" class="${active==='dash'?'on':''}">${tr('Summary','Vista general')}</button><button data-ovm="records" class="${active==='records'?'on':''}">${tr('Records','Registros')}</button>${isResearchOn()?`<button data-ovm="research" class="${active==='research'?'on':''}">${tr('Research','Investigación')}</button>`:''}</div></div><div id="ov-body"></div>`;
    seg=$('ov-seg');body=$('ov-body');
    syncSlider(seg.querySelector('.pill'),true);
  }else{
    seg.querySelectorAll('[data-ovm]').forEach(b=>b.classList.toggle('on',b.dataset.ovm===active));
    syncSlider(seg.querySelector('.pill'));
  }
  return body;
}
function overview(){
  if(ovMode==='records')return records();
  if(ovMode==='research'&&!isResearchOn())ovMode='dash';
  const hasStory=Boolean(ids.length);
  const walk=(s,ok)=>{const seen=new Set([s]),q=[s];for(let h=0;h<q.length;h++)for(const [p,st] of N[q[h]].pa)if(!seen.has(p)&&(!ok||ok.includes(st))){seen.add(p);q.push(p)}return q};
  const sm=storyMe();
  const card=(i,c,ix)=>{const all=walk(i),conf=walk(i,['confirmed']),pl={};all.forEach(k=>{if(N[k].pl)pl[N[k].pl]=(pl[N[k].pl]||0)+1});
    const early=l=>l.filter(k=>N[k].b&&N[k].b>=1550).sort((a,b)=>N[a].b-N[b].b)[0];const e=early(conf),top=Object.entries(pl).sort((a,b)=>b[1]-a[1]).slice(0,3).map(x=>x[0]);
    const hasM=all.some(k=>N[k].ll),brCh=_storyChapterFor(all,sm);
    const nAnc=all.length-1,nConf=conf.length-1;
    const cntTxt=nAnc>0?tr(`${nAnc.toLocaleString()} ${nAnc===1?'ancestor':'ancestors'} (${nConf.toLocaleString()} verified)`,`${nAnc.toLocaleString()} ${nAnc===1?'antepasado':'antepasados'} (${nConf.toLocaleString()} ${nConf===1?'confirmado':'confirmados'})`):tr('No parents found yet.','Aún no se han encontrado padres.');
    return `<div class="rec bcard stagger" style="border-top-color:var(--c${c});--d:${80+ix*45}ms"><div class="per-l">${avaHtml(N[i],'pp-av','',' loading="lazy" decoding="async"')}<div><h3><button data-center="${esc(i)}">${esc(dispName(i))}</button></h3><div class="sm mut">${[esc(rel(i)),lifeHtml(N[i],true)].filter(Boolean).join('<br>')}</div></div></div>
    <div class="bcard-meta"><div>${cntTxt}</div>${e&&e!==i&&N[e].b?`<div class="bcard-early"><span class="mut">${tr('Earliest verified','Más antiguo')}:</span> ${ppChip(e)}</div>`:''}${top.length?`<div class="sm mut">${tr('Roots in','Raíces en')}: ${top.map(esc).join(', ')}</div>`:''}</div>
    <div class="bcard-foot"><button type="button" class="bcard-link" data-center="${esc(i)}">${tr('View branch','Ver rama')}</button>${hasM?`<button type="button" class="bcard-link" data-map="${esc(i)}">${tr('See on map','Ver en mapa')}</button>`:''}${brCh?`<button type="button" class="bcard-link pri" data-stch="${esc(brCh)}">${tr('Read story','Leer historia')} &rarr;</button>`:''}</div></div>`};
  const base=me||ROOT;
  let ovRoot=base;
  if(!anc[ovRoot])anc[ovRoot]=up(ovRoot);
  const baseSp=N[base].sp.length?N[base].sp[0][0]:null;
  if(anc[ovRoot].size<=1&&baseSp&&N[baseSp]){
    if(!anc[baseSp])anc[baseSp]=up(baseSp);
    if(anc[baseSp].size>1)ovRoot=baseSp;
  }
  const ovSp=N[ovRoot].sp.length?N[ovRoot].sp[0][0]:null;
  const sides=[],seenSide=new Set();
  const addSide=(id,col)=>{if(id&&N[id]&&!seenSide.has(id)){sides.push(card(id,col,sides.length));seenSide.add(id)}};
  if(N[ovRoot].pa.length){
    N[ovRoot].pa.forEach(([p],a)=>{
      if(N[p].pa.length)N[p].pa.forEach(([g],b)=>addSide(g,Math.min(3,a*2+b)));
      else addSide(p,Math.min(3,a*2));
    });
  }
  if(ovRoot===ROOT&&PARTNER)N[PARTNER].pa.forEach(([p])=>addSide(p,4));
  else if(ovSp&&N[ovSp]&&N[ovSp].pa.length)addSide(ovSp,4);
  if(!sides.length)N[ROOT].pa.forEach(([p],a)=>N[p].pa.forEach(([g],b)=>addSide(g,Math.min(3,a*2+b))));
  const ovRoots=ovRoot===ROOT?[ROOT,PARTNER].filter(Boolean):[ovRoot];
  const gaps=[];for(const r of ovRoots){if(!anc[r])anc[r]=up(r);for(const [i,d] of anc[r]){if(d>0&&N[i].pa.length<2&&!N[i].pub)gaps.push([d,i,r])}}
  gaps.sort((a,b)=>a[0]-b[0]);
  const srcTot=Object.keys(S).length;
  let ovSubEn,ovSubEs;
  if(base===ROOT){
    ovSubEn=esc(C.overviewSubEn||"Explore {first}'s family history and records.").replaceAll('{first}',esc(first(ROOT)));
    ovSubEs=esc(C.overviewSubEs||"Explora la historia familiar y los registros de {first}.").replaceAll('{first}',esc(first(ROOT)));
  }else{
    const coCnt=new Map();
    for(const [i,d] of anc[ovRoot]){if(d===0||N[i].pub)continue;const c=originOf(N[i]);if(c!=='unk')coCnt.set(c,(coCnt.get(c)||0)+1)}
    const topCos=[...coCnt.entries()].sort((a,b)=>b[1]-a[1]).slice(0,5).map(([c])=>c);
    const fmtList=(arr,conj)=>arr.length<=1?arr[0]||'':arr.length===2?`${arr[0]} ${conj} ${arr[1]}`:`${arr.slice(0,-1).join(', ')}${conj==='and'?',':''} ${conj} ${arr.at(-1)}`;
    const enCo=c=>{const nm=(COUNTRIES[c]||[])[1]||'';return (nm==='United States'||nm==='United Kingdom'||nm==='Netherlands')?`the ${nm}`:nm};
    const coEn=fmtList(topCos.map(enCo).filter(Boolean),'and');
    const coEs=fmtList(topCos.map(c=>(COUNTRIES[c]||[])[2]||'').filter(Boolean),'y');
    if(topCos.length){
      ovSubEn=ovRoot===base
        ?`Explore ${esc(first(base))}'s ancestry across ${esc(coEn)}.`
        :`Explore ${esc(first(base))}'s family tree (through ${esc(first(ovRoot))}) across ${esc(coEn)}.`;
      ovSubEs=ovRoot===base
        ?`Explora las raíces de ${esc(first(base))} en ${esc(coEs)}.`
        :`Explora el árbol familiar de ${esc(first(base))} (por ${esc(first(ovRoot))}) en ${esc(coEs)}.`;
    }else{
      ovSubEn=`Explore ${esc(first(base))}'s family history and records.`;
      ovSubEs=`Explora la historia familiar y los registros de ${esc(first(base))}.`;
    }
  }
  if(ovMode==='research'){
    const rDist=new Map(),rQ=[];
    for(const r of ovRoots){if(r&&N[r]&&!rDist.has(r)){rDist.set(r,0);rQ.push(r)}}
    for(let h=0;h<rQ.length;h++){
      const k=rQ[h],dk=rDist.get(k);
      for(const [p] of (N[k].pa||[]))if(p&&N[p]&&!rDist.has(p)){rDist.set(p,dk+1);rQ.push(p)}
    }
    const seenEdge=new Set(),weakEdges=[];
    for(const [i,d] of rDist){
      for(const [p,s] of (N[i].pa||[])){
        if(!p||!N[p]||s==='confirmed')continue;
        const ek=`${i}->${p}`;
        if(seenEdge.has(ek))continue;
        seenEdge.add(ek);
        weakEdges.push({i,p,s,d});
      }
    }
    const upSet=start=>{
      const vis=new Set([start]),q=[start];
      for(let h=0;h<q.length;h++)for(const [pa] of (N[q[h]].pa||[]))if(pa&&N[pa]&&!vis.has(pa)){vis.add(pa);q.push(pa)}
      return vis;
    };
    const withoutEdge=(ci,cp)=>{
      const vis=new Set(),q=[];
      for(const r of ovRoots){if(r&&N[r]&&!vis.has(r)){vis.add(r);q.push(r)}}
      for(let h=0;h<q.length;h++){
        const k=q[h];
        for(const [pa] of (N[k].pa||[])){
          if(!pa||!N[pa]||(k===ci&&pa===cp)||vis.has(pa))continue;
          vis.add(pa);q.push(pa);
        }
      }
      return vis;
    };
    const upCache=new Map();
    const weakRanked=weakEdges.map(e=>{
      let aSet=upCache.get(e.p);
      if(!aSet){aSet=upSet(e.p);upCache.set(e.p,aSet)}
      const wo=withoutEdge(e.i,e.p);
      let excl=0;
      for(const aid of aSet)if(!wo.has(aid))excl++;
      return {...e,excl,tot:aSet.size};
    }).sort((a,b)=>(b.excl-a.excl)||(b.tot-a.tot)||(a.d-b.d)||a.i.localeCompare(b.i)||a.p.localeCompare(b.p));
    const resBucket=i=>{if(gapKindOf(i)!=='exh')return 'open';return (RQ[i]&&RQ[i].blk)?'blk':'chk'};
    const blkGaps=gaps.filter(([,i])=>resBucket(i)==='blk');
    const chkGaps=gaps.filter(([,i])=>resBucket(i)==='chk');
    const openGaps=gaps.filter(([,i])=>resBucket(i)==='open');
    const ovBody=mountOvSeg('research');
    ovBody.innerHTML=`<div class="ov-hero"><h2 style="font-size:30px">${tr('Open Research &amp; Family Help','Investigación abierta y ayuda familiar')}</h2><p class="mut">${tr('Ancestors with missing parents — separating blocked/offline archives, checked online searches, and lines not yet researched.','Antepasados con padres faltantes: distingue archivos bloqueados o fuera de línea, búsquedas en línea sin resultado y líneas aún sin investigar.')}</p></div>
    ${gaps.length?`<div class="ov-fbar"><div class="fwrap"><input id="resq" placeholder="${tr('Filter by name, relation, or note…','Filtrar por nombre, parentesco o nota…')}"><button class="fclr" id="resqx" hidden aria-label="${tr('Clear filter','Limpiar filtro')}">&times;</button></div><select id="res-sel" class="ov-sel" aria-label="${tr('Filter research leads','Filtrar investigación')}"><option value="all"${ovResFilter==='all'?' selected':''}>${tr('All leads','Todas las líneas')} (${gaps.length})</option><option value="blk"${ovResFilter==='blk'?' selected':''}>${tr('Blocked / offline archive','Bloqueado / fuera de línea')} (${blkGaps.length})</option><option value="chk"${ovResFilter==='chk'?' selected':''}>${tr('Checked & not found online','Revisado sin resultado en línea')} (${chkGaps.length})</option><option value="open"${ovResFilter==='open'?' selected':''}>${tr('Not yet researched','Aún sin investigar')} (${openGaps.length})</option></select></div><div class="sm mut" id="rescnt" style="margin:6px 0 4px"></div><div id="reslist"></div>`:`<p class="mut">${tr('No open research gaps found in the closest generations.','No se encontraron líneas abiertas en las generaciones más cercanas.')}</p>`}
    ${weakRanked.length?`<details style="margin-top:28px"><summary>${tr('Links still to prove','Vínculos por confirmar')} <span class="mut sm">(${weakRanked.length})</span></summary><div class="grid" style="margin-top:12px">${weakRanked.map(e=>{const supLbl=e.excl===1?tr('Supports 1 ancestor','Apoya a 1 antepasado'):tr(`Supports ${e.excl} ancestors`,`Apoya a ${e.excl} antepasados`);const tip=e.tot>e.excl?tr(`${e.excl} exclusive / ${e.tot} total upstream ancestors`,`${e.excl} exclusivos / ${e.tot} antepasados totales`):'';return `<button class="per" data-go="${esc(e.p)}"><span class="per-l">${avaHtml(N[e.p],'ava-sm','',' loading="lazy" decoding="async"')}<span>${esc(dispName(e.p))}<small>${[`${tr('parent of','padre/madre de')} ${esc(dispName(e.i))}`,lifeFlagHtml(N[e.p])].filter(Boolean).join(' · ')}</small></span></span><span style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;flex-shrink:0"><span class="rbadge rb-open"${tip?` title="${esc(tip)}"`:''}>${esc(supLbl)}</span>${tag(e.s)}</span></button>`}).join('')}</div></details>`:''}`;
    if(gaps.length){
      const drawRes=()=>{
        const raw=$('resq').value,q=fold(raw.trim());
        $('resqx').hidden=!raw;
        const pool=ovResFilter==='blk'?blkGaps:ovResFilter==='chk'?chkGaps:ovResFilter==='exh'?gaps.filter(([,i])=>gapKindOf(i)==='exh'):ovResFilter==='open'?openGaps:gaps;
        const rows=pool.filter(([,i])=>{
          if(!q)return true;
          const rq=RQ[i],hay=fold(dispName(i)+' '+(rel(i)||'')+' '+(rq?(rq.next||'')+' '+(rq.sum||''):''));
          return hay.includes(q);
        });
        $('rescnt').textContent=tr(`Showing ${rows.length} of ${pool.length} leads`,`Mostrando ${rows.length} de ${pool.length} líneas`);
        $('reslist').innerHTML=rows.length?`<div class="res-list">${rows.map(([,i])=>{
          const bkt=resBucket(i),rq=RQ[i];
          const cls=bkt==='blk'?'blk':(bkt==='chk'?'exh':'open');
          const bCls=bkt==='blk'?'rb-blk':(bkt==='chk'?'rb-exh':'rb-open');
          const bLbl=bkt==='blk'?tr('🔒 Blocked / offline','🔒 Bloqueado / fuera de línea'):(bkt==='chk'?tr('⊘ Checked & not found','⊘ Revisado sin resultado'):tr('○ Not yet researched','○ Sin investigar'));
          const desc=(rq&&(rq.next||rq.sum))?fmtResearchTxt(rq.next||rq.sum,180):(N[i].pa.length?tr('1 parent still missing in records.','Aún falta 1 padre/madre en los registros.'):tr('Neither parent searched in records yet.','Padres aún sin investigar en registros.'));
          const rLbl=rel(i)||life(N[i])||'';
          return `<div class="res-row ${cls}"><div class="res-row-main"><div class="res-row-hd"><button type="button" class="res-row-name" data-go="${esc(i)}">${esc(dispName(i))}</button>${rLbl?`<span class="res-row-rel">&middot; ${esc(rLbl)}</span>`:''}<span class="rbadge ${bCls}">${bLbl}</span></div><p class="res-row-desc">${desc}</p></div><button type="button" class="res-row-act" data-contrib="${esc(i)}">${tr('Share clue','Compartir pista')} &rarr;</button></div>`;
        }).join('')}</div>`:`<p class="mut" style="margin-top:10px">${tr('No leads match that filter.','Ninguna línea coincide con ese filtro.')}</p>`;
      };
      let resTm;
      $('resq').oninput=()=>{clearTimeout(resTm);resTm=setTimeout(drawRes,80)};
      $('resqx').onclick=()=>{$('resq').value='';drawRes();$('resq').focus()};
      $('res-sel').onchange=e=>{ovResFilter=e.target.value;drawRes()};
      drawRes();
    }
    return;
  }
  let stBanner='';
  if(hasStory){
    const ovProg=_storyProgGet(sm);
    const {mine:ovMine,ext:ovExt}=buildPersonalChapters(sm);
    const ovAll=[...ovMine,...ovExt];
    const ovResume=ovProg.last?ovAll.find(x=>x.ch.id===ovProg.last):null;
    const ovBtn=ovResume
      ?`<button type="button" class="act on" data-stch="${esc(ovResume.ch.id)}">${tr('Continue Reading','Seguir leyendo')} &rarr;</button>`
      :`<button type="button" class="act on" data-tab="story" data-stf-reset="mine">${tr('Start Reading','Empezar a leer')} &rarr;</button>`;
    const ovDesc=ovResume
      ?tr(`Pick up where you left off: “${locTxt(ovResume.ch.title)}”.`,`Retoma donde lo dejaste: «${locTxt(ovResume.ch.title)}».`)
      :tr(`An illustrated book tracing ${first(sm)}'s close family and every direct ancestral branch, with maps and original records.`,`Un libro ilustrado que recorre la familia cercana y cada rama ancestral directa de ${first(sm)}, con mapas y actas originales.`);
    stBanner=`<div class="st-banner"><div><h3>${tr(`Read ${esc(first(sm))}'s Family Story`,`Lee la Historia familiar de ${esc(first(sm))}`)}</h3><p>${esc(ovDesc)}</p></div>${ovBtn}</div>`;
  }
  const lc=typeof launchCfg==='function'?launchCfg():null;
  const launchBanner=lc?`<div class="launch-banner"><div><h3>&#10022; ${esc(lc.cardTitle||lc.title||tr('Build your own private family tree','Crea tu propio árbol familiar privado'))}</h3><p>${esc(lc.cardText||lc.subtitle||'')}</p></div><div class="launch-banner-acts"><button type="button" class="l-copy" data-copy-launch="1">${esc(lc.copyLabel||tr('Copy agent prompt','Copiar prompt'))}</button><button type="button" class="l-sec" data-launch="1">${esc(lc.viewLabel||tr('View prompt','Ver prompt'))}</button>${D.L&&D.L.repoUrl?`<a class="l-sec" href="${esc(D.L.repoUrl)}" target="_blank" rel="noopener noreferrer">${esc(lc.repoLabel||'GitHub')} &#8599;</a>`:''}</div></div>`:'';
  const resSection=(gaps.length&&rcuesPref==='unset')
    ?`<div class="optin-card" style="margin-top:34px"><h3>${tr('Want to see where research is still open?','¿Quieres ver dónde sigue abierta la investigación?')}</h3><p>${tr(`We’re still solving ${gaps.length} closest ancestor mysteries — and some online archives are already exhausted. Turn on research clues to see open leads and share photos or memories across the site.`,`Aún estamos resolviendo ${gaps.length} líneas cercanas, y algunos archivos en línea ya están agotados. Activa las pistas para ver qué falta y compartir fotos o recuerdos.`)}</p><div class="row" style="margin-top:2px"><button type="button" class="act on" data-rc="on">${tr('Show research clues','Mostrar pistas')}</button><button type="button" class="act" data-rc="off">${tr('Keep it clean','Mantener vista limpia')}</button></div><div class="hint">${tr('Change anytime in the top-left As: menu.','Cámbialo cuando quieras en el menú Como: arriba a la izquierda.')}</div></div>`
    :'';
  let petSection='';
  if(PETS.length){
    const spSet=[...new Set(PETS.map(pt=>pt.sp||'other'))];
    const spFilter=(spSet.length>1&&PETS.length>2)?`<div class="pill pet-f-pill" id="ov-pet-sp" data-pk="ov-pet-sp" role="tablist"><button type="button" role="tab" data-pet-sp="all" class="${ovPetSp==='all'?'on':''}">${tr('All','Todos')} <b>${PETS.length}</b></button>`+spSet.map(sp=>`<button type="button" role="tab" data-pet-sp="${esc(sp)}" class="${ovPetSp===sp?'on':''}">${petIco(sp)} ${esc(petSpLbl(sp,true))} <b>${PETS.filter(x=>(x.sp||'other')===sp).length}</b></button>`).join('')+'</div>':'';
    const visPets=ovPetSp==='all'?PETS:PETS.filter(x=>(x.sp||'other')===ovPetSp);
    const petCards=visPets.map((pt,ix)=>{
      const br=lang==='es'?(pt.br_es||pt.br||petSpLbl(pt.sp)):(pt.br||petSpLbl(pt.sp));
      const lf=petLife(pt);
      const sum=lang==='es'?(pt.sum_es||pt.sum||''):(pt.sum||'');
      const traits=(lang==='es'&&pt.tr_es&&pt.tr_es.length?pt.tr_es:(pt.tr||[])).slice(0,3);
      const owners=(pt.ow||[]).filter(oid=>N[oid]&&!N[oid].u13);
      const av=pt.img?`<img class="pet-card-ava" src="${esc(th(pt.img))}" alt="${esc(pt.n)}" loading="lazy" decoding="async">`:`<span class="pet-card-ava pet-sp-ico" aria-hidden="true">${petIco(pt.sp)}</span>`;
      return `<div class="rec pet-card stagger" style="--d:${60+ix*35}ms"><button type="button" class="pet-card-top" data-pet="${esc(pt.id)}">${av}<div class="pet-card-hd"><h4>${esc(pt.n)}</h4><div class="sm mut">${esc([br,lf].filter(Boolean).join(' · '))}</div></div><span class="pet-chev" aria-hidden="true">&#8250;</span></button>${sum?`<p class="pet-card-sum">${esc(sum)}</p>`:''}${traits.length?`<div class="pet-card-tr">${traits.map(t=>`<span class="ltag">${esc(t)}</span>`).join('')}</div>`:''}${owners.length?`<div class="pet-card-ow">${owners.map(oid=>ppChip(oid,{label:esc(shortName(oid))})).join('')}</div>`:''}</div>`;
    }).join('');
    petSection=`<div class="ov-sec-h ov-pet-h"><h3>${tr('Family pets','Mascotas de la familia')}</h3>${spFilter}</div><div class="pet-grid" id="ov-pet-grid">${petCards}</div>`;
  }
  const ovBody=mountOvSeg('dash');
  ovBody.innerHTML=`<div class="ov-hero"><h2 style="font-size:34px">${tr('The family','La familia')}</h2><p class="mut">${tr(ovSubEn,ovSubEs)}</p></div>
  <div class="stats">
   <button class="stat stagger" style="--d:0ms" data-tab="tree"><b data-cnt="${ids.length}">${ids.length.toLocaleString()}</b><span>${tr('People in the tree','Personas en el árbol')}</span></button>
   <button class="stat stagger" style="--d:55ms" data-ovm="records" data-rm="gal"><b data-cnt="${GAL.length}">${GAL.length.toLocaleString()}</b><span>${tr('Photos &amp; document scans','Fotos y documentos')}</span></button>
   <button class="stat stagger" style="--d:110ms" data-ovm="records" data-rm="src"><b data-cnt="${srcTot}">${srcTot.toLocaleString()}</b><span>${tr('Cited historical sources','Fuentes históricas citadas')}</span></button>
  </div>
  ${stBanner}
  ${launchBanner}
  <div class="ov-sec-h"><h3>${tr('Explore by family branch','Explorar por rama familiar')}</h3></div><div class="grid">${sides.join('')}</div>
  ${petSection}
  ${resSection}
  <p class="priv-ft"><button class="priv-link" data-privacy="1"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.75L13 3.8v3.7c0 3.25-2.1 5.75-5 6.75-2.9-1-5-3.5-5-6.75V3.8L8 1.75z"/></svg><span>${tr('Data privacy','Privacidad de datos')}</span></button></p>`;
  ovBody.querySelectorAll('[data-cnt]').forEach(el=>animCount(el,+el.dataset.cnt));
  requestAnimationFrame(()=>{const pp=$('ov-pet-sp');if(pp)syncSlider(pp,true)});}

/* ---------- navigation ---------- */
const TABS=[['overview','Overview','Resumen'],['tree','Tree','Árbol'],['story','Story','Historia'],['places','Map','Mapa'],['timeline','Timeline','Cronología']];
let view='',depth=0,activePlace=null,activeFlist=null,activeGap=null,activePet=null,ovPetSp='all',activePt=null,activePlf=null,activePmf=null,urlSyncTm=0,treeDirty=false;const built={};
