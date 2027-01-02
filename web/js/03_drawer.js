const _REF_CITIES=[
  ['Rome','Roma',12.4964,41.9028],['Naples','Nápoles',14.2681,40.8518],['Palermo','Palermo',13.3615,38.1157],
  ['Bari','Bari',16.8719,41.1171],['Reggio Calabria','Reggio Calabria',15.6512,38.1113],['Florence','Florencia',11.2558,43.7696],
  ['Milan','Milán',9.19,45.4642],['Venice','Venecia',12.3155,45.4408],['Salerno','Salerno',14.7681,40.6824],
  ['Cosenza','Cosenza',16.2537,39.2983],['Agrigento','Agrigento',13.5833,37.3111],['Campobasso','Campobasso',14.6628,41.5603],
  ['Caracas','Caracas',-66.9036,10.4806],['Maracaibo','Maracaibo',-71.6125,10.6427],['Valencia','Valencia',-68.0077,10.162],
  ['Maracay','Maracay',-67.5958,10.2469],['Barcelona','Barcelona',-64.6862,10.1362],['Cumaná','Cumaná',-64.1826,10.454],
  ['Porlamar','Porlamar',-63.8491,10.9577],['Ciudad Bolívar','Ciudad Bolívar',-63.5497,8.1292],['Maturín','Maturín',-63.1833,9.7457],
  ['Barquisimeto','Barquisimeto',-69.3228,10.0647],['San Cristóbal','San Cristóbal',-72.225,7.7669],['Mérida','Mérida',-71.145,8.5897],
  ['Bern','Berna',7.4474,46.948],['Zurich','Zúrich',8.5417,47.3769],['Geneva','Ginebra',6.1432,46.2044],
  ['Berlin','Berlín',13.405,52.52],['Magdeburg','Magdeburgo',11.6276,52.1205],['Frankfurt','Fráncfort',8.6821,50.1109],
  ['Munich','Múnich',11.582,48.1351],['Paris','París',2.3522,48.8566],['London','Londres',-0.1276,51.5072],
  ['Madrid','Madrid',-3.7038,40.4168],['New York City','Nueva York',-74.006,40.7128],['Boston','Boston',-71.0589,42.3601],
  ['Philadelphia','Filadelfia',-75.1652,39.9526],['Washington, D.C.','Washington D. C.',-77.0369,38.9072],
  ['Chicago','Chicago',-87.6298,41.8781],['St. Louis','San Luis',-90.1994,38.627],['Indianapolis','Indianápolis',-86.1581,39.7684],
  ['Cincinnati','Cincinnati',-84.512,39.1031],['Columbus','Columbus',-82.9988,39.9612],['Omaha','Omaha',-95.9345,41.2565],
  ['Los Angeles','Los Ángeles',-118.2437,34.0522],['San Francisco','San Francisco',-122.4194,37.7749],['Miami','Miami',-80.1918,25.7617],
  ['Beirut','Beirut',35.5018,33.8938],['Damascus','Damasco',36.2765,33.5138]
];
let lbShowAllPpl=false;
function isPlacePhotoItem(it){
  const u=String((it&&it.u)||'');
  return Boolean(u.startsWith('documents/places/')||(it&&it.k==='place'));
}
function locLangName(raw){
  const s=String(raw||'').trim();
  if(lang!=='es'||!s)return s;
  const map={italian:'Italiano',spanish:'Español',english:'Inglés',german:'Alemán',french:'Francés',latin:'Latín',portuguese:'Portugués'};
  return s.replace(/\b(Italian|Spanish|English|German|French|Latin|Portuguese)\b/gi,m=>map[m.toLowerCase()]||m);
}
function detectMedium(it,ann){
  const pm=it&&PL[it.u];
  const g=it&&GAL.find(x=>x.u===it.u);
  const k=(it&&it.k)||(g&&g.k)||'';
  if(k==='headstone'||/\b(headstone|gravestone|l[áa]pida)\b/i.test(String((it&&it.u)||'')))return 'headstone';
  const raw=(it&&it.md)||(pm&&pm.md)||'';
  if(raw)return raw;
  if(ann)return 'doc';
  if(isPlacePhotoItem(it))return 'place';
  if(k==='doc')return 'doc';
  const s=String((it&&it.t)||'')+' '+String((it&&it.te)||'');
  if(/\b(engraving|grabado|etching|woodcut|lithograph|litograf[ií]a)\b/i.test(s))return 'engraving';
  if(/\b(pastel|painting|oil on|watercolor|pintura|acuarela)\b/i.test(s))return 'painting';
  if(/\b(drawing|sketch|illustration|dibujo|ilustraci[oó]n)\b/i.test(s))return 'drawing';
  if(/\b(postcard|photochrom|postal)\b/i.test(s))return 'postcard';
  return 'photo';
}
function mediumBadge(md){
  const map={
    photo:['📷',tr('Photograph','Fotografía')],
    place:['📍',tr('Historical Place','Lugar histórico')],
    engraving:['✏️',tr('Engraving / Drawing','Grabado / Dibujo')],
    drawing:['✏️',tr('Drawing / Illustration','Dibujo / Ilustración')],
    painting:['🎨',tr('Painting / Pastel','Pintura / Pastel')],
    postcard:['✉️',tr('Historical Postcard','Postal histórica')],
    headstone:['🪦',tr('Headstone Photo','Foto de lápida')],
    doc:['📄',tr('Archival Record','Documento de archivo')]
  };
  const v=map[md]||map.photo;
  return `<span class="lb-med">${v[0]} ${esc(v[1])}</span>`;
}
function cleanLbTitle(raw,stripCredit){
  let s=String(raw||'').trim();
  if(!stripCredit||!s)return s;
  // Strip trailing archive/license parentheticals (e.g. "(Library of Congress Photochrom · public domain)")
  s=s.replace(/\s*\([^()]*(?:public domain|CC\s+BY|Wikimedia|Wikipedia|Library of Congress|Photochrom|Tichnor|NYC Municipal|1940s\.nyc|dominio p[uú]blico)[^()]*\)\s*$/i,'').trim();
  return s||String(raw||'').trim();
}
function resolveMediaDesc(it,ann){
  if(ann&&ann.summary)return locTxt(ann.summary);
  const g=it&&GAL.find(x=>x.u===it.u);
  const locD=o=>o?((lang==='es'&&o.de)?o.de:(o.d||'')):'';
  let d=locD(it)||locD(g);
  if(!d&&it&&it.u){
    const srcs=sourcesForDoc(it.u);
    for(const s of srcs){d=locD(s);if(d)break}
  }
  return d||'';
}
function parsePhotoYears(it,ann){
  if(!it)return null;
  if(PL[it.u]||it.loc)return null;
  const g=GAL.find(x=>x.u===it.u);
  const k=(it.k||(g&&g.k))||'';
  if(k==='headstone'||k==='doc')return null;
  const rawTitle=String(it.t||'');
  if(/\b(headstone|gravestone|memorial portrait|l[áa]pida)\b/i.test(rawTitle))return null;
  // Strip lifespan ranges like (1894-1950) or (1928–2016) so they are never mistaken for photo dates
  const s=String(it.yr||(ann&&ann.date)||rawTitle).replace(/\(\s*(?:1[789]\d\d|20\d\d)\s*[-–]\s*(?:1[789]\d\d|20\d\d)\s*\)/g,' ').replace(/#\d+/g,' ');
  let m=s.match(/\b((?:18|19|20)\d0)s\s*[-–]\s*((?:18|19|20)\d0)s\b/i);
  if(m)return {min:+m[1],max:+m[2]+9,approx:true};
  m=s.match(/\b(?:c\.?\s*|~)?((?:18|19|20)\d\d)\s*[-–]\s*((?:18|19|20)\d\d)\b/);
  if(m&&+m[2]>=+m[1]&&+m[2]-+m[1]<=25)return {min:+m[1],max:+m[2],approx:true};
  m=s.match(/\b(?:c\.?\s*|~)?((?:18|19|20)\d0)s\b/i);
  if(m)return {min:+m[1],max:+m[1]+9,approx:true};
  m=s.match(/\b(c\.?\s*|~)?((?:18|19|20)\d\d)\b/);
  if(m)return {min:+m[2],max:+m[2],approx:Boolean(m[1])};
  return null;
}
function ageAtPhoto(pid,py){
  const n=N[pid];
  if(!py||!n||!n.b||n.u13)return '';
  const b=n.b,d=n.d;
  if(py.min<b||py.max-b>115)return '';
  if(d&&py.min>d+1)return '';
  if(py.min===py.max){
    const a=py.min-b;
    if(a===0)return tr('infant (<1)','<1 año');
    return tr(`age ~${a}`,`~${a} años`);
  }
  const a1=Math.max(0,py.min-b),a2=Math.min(d?d-b:115,py.max-b);
  if(a2<a1)return '';
  return a1===a2?tr(`age ~${a1}`,`~${a1} años`):tr(`age ~${a1}–${a2}`,`~${a1}–${a2} años`);
}
function renderLbMiniMap(loc){
  if(!loc||!loc.ll||loc.ll.length<2)return '';
  const [lat,lon]=loc.ll;
  const W=360,H=185,cosLat=Math.max(0.3,Math.cos(lat*Math.PI/180));
  const dLat=4.2,dLon=(dLat*(W/H))/cosLat;
  const minLon=lon-dLon,maxLon=lon+dLon,minLat=lat-dLat,maxLat=lat+dLat;
  const px=x=>((x-minLon)/(maxLon-minLon))*W;
  const py=y=>((maxLat-y)/(maxLat-minLat))*H;
  const rings=D.R||[],borders=D.B||[];
  const decodeLL=item=>{
    const pts=[];
    if(typeof item==='string'){
      let idx=0,x=0,y=0,n=item.length;
      while(idx<n){
        let b,sh=0,res=0;
        do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
        x+=(res&1)?~(res>>1):(res>>1);
        sh=0;res=0;
        do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);
        y+=(res&1)?~(res>>1):(res>>1);
        pts.push([x*0.01,y*0.01]);
      }
    }else if(Array.isArray(item)){
      for(let j=0;j<item.length;j++)pts.push(item[j]);
    }
    return pts;
  };
  const polyPaths=(arr,close)=>{
    let out='';
    for(let i=0;i<arr.length;i++){
      const r=decodeLL(arr[i]);if(!r||r.length<2)continue;
      let hit=false;
      for(let j=0;j<r.length;j++){const x=r[j][0],y=r[j][1];if(x>=minLon-2&&x<=maxLon+2&&y>=minLat-2&&y<=maxLat+2){hit=true;break}}
      if(!hit)continue;
      let d='';
      for(let j=0;j<r.length;j++){
        d+=(j?'L':'M')+px(r[j][0]).toFixed(1)+','+py(r[j][1]).toFixed(1);
      }
      out+=d+(close?'Z':'');
    }
    return out;
  };
  const landD=polyPaths(rings,true);
  const bordD=polyPaths(borders,false);
  const pinX=px(lon),pinY=py(lat);
  const mainLabel=(lang==='es'&&loc.pe?loc.pe:loc.p)||'';
  const shortPin=mainLabel.split(',')[0].trim();
  // Pick up to 4 nearby reference cities inside the frame, avoiding overlap with pin or each other
  const placed=[[pinX,pinY]];
  const refs=[];
  const cands=_REF_CITIES.map(([en,es,cx,cy])=>({
    lbl:lang==='es'?es:en,x:px(cx),y:py(cy),
    dist:Math.hypot((cx-lon)*cosLat,cy-lat)
  })).filter(c=>c.dist>0.28&&c.x>22&&c.x<W-22&&c.y>16&&c.y<H-14&&c.lbl.toLowerCase()!==shortPin.toLowerCase())
    .sort((a,b)=>a.dist-b.dist);
  for(const c of cands){
    if(refs.length>=4)break;
    if(placed.some(([ox,oy])=>Math.abs(c.x-ox)<68&&Math.abs(c.y-oy)<20))continue;
    placed.push([c.x,c.y]);
    refs.push(c);
  }
  const refSvg=refs.map(c=>`<circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="2.4" fill="rgba(255,255,255,.55)"/><text x="${(c.x+5).toFixed(1)}" y="${(c.y+3.5).toFixed(1)}" font-size="10" fill="rgba(255,255,255,.68)" font-family="system-ui,sans-serif">${esc(c.lbl)}</text>`).join('');
  const gmaps=`https://www.google.com/maps?q=${lat.toFixed(4)},${lon.toFixed(4)}`;
  return `<div class="lb-loc">
    <div class="lb-map-box">
      <svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(mainLabel)}">
        <rect width="${W}" height="${H}" fill="#141e22"/>
        ${landD?`<path d="${landD}" fill="#262c27" stroke="#4d5c55" stroke-width="0.9"/>`:''}
        ${bordD?`<path d="${bordD}" fill="none" stroke="rgba(255,255,255,.14)" stroke-width="0.6"/>`:''}
        ${refSvg}
        <circle cx="${pinX.toFixed(1)}" cy="${pinY.toFixed(1)}" r="10" fill="rgba(244,201,93,.22)"/>
        <circle cx="${pinX.toFixed(1)}" cy="${pinY.toFixed(1)}" r="4.2" fill="#f4c95d" stroke="#181916" stroke-width="1.4"/>
        <text x="${(pinX+8).toFixed(1)}" y="${(pinY+4).toFixed(1)}" font-size="11.5" font-weight="600" fill="#fff" stroke="#141e22" stroke-width="3" paint-order="stroke" font-family="system-ui,sans-serif">${esc(shortPin)}</text>
      </svg>
    </div>
    <a class="lb-loc-link" href="${gmaps}" target="_blank" rel="noopener noreferrer">${tr('Open in Google Maps','Abrir en Google Maps')} &#8599;</a>
  </div>`;
}
function resolveSourceInfo(it,ann){
  const g=it&&GAL.find(x=>x.u===it.u);
  const eu=(it&&it.eu)||(g&&g.eu)||'';
  const href=/^https?:\/\//.test(eu)?safeHref(eu):'';
  if(ann&&ann.archive)return {label:ann.archive,href};
  const explicit=(it&&it.src)||(g&&g.src)||'';
  if(explicit){
    const mismatch=href&&/google photos|family (?:album|photo|collection)|blue binder/i.test(explicit)&&/findagrave\.com|familysearch\.org|ancestry\.com|wikimedia\.org/i.test(href);
    return {label:explicit,href:mismatch?'':href};
  }
  const u=String((it&&it.u)||'').toLowerCase(),eul=String(eu||'').toLowerCase();
  if(eul.includes('commons.wikimedia.org')||eul.includes('wikimedia.org'))return {label:'Wikimedia Commons',href};
  if(eul.includes('1940s.nyc'))return {label:'NYC Municipal Archives (1940s.nyc)',href};
  if(eul.includes('loc.gov'))return {label:'Library of Congress',href};
  if(eul.includes('findagrave.com'))return {label:'Find a Grave',href};
  if(eul.includes('familysearch.org'))return {label:'FamilySearch',href};
  if(eul.includes('antenati.cultura.gov.it'))return {label:'Portale Antenati',href};
  if(u.startsWith('ancestry/media/termotto/'))return {label:'Ancestry (Robert Termotto tree)',href};
  if(u.startsWith('ancestry/media/diclementi_dambrosio/'))return {label:"Ancestry (DiClementi–D'Ambrosio tree)",href};
  if(u.startsWith('ancestry/media/'))return {label:'Ancestry',href};
  if(u.startsWith('documents/portraits/')||u.startsWith('documents/family_photos/'))return {label:tr('Family photo collection','Colección de fotos familiares'),href};
  if(u.startsWith('documents/places/'))return {label:tr('Historical / public archive','Archivo histórico / público'),href};
  const srcs=it?sourcesForDoc(it.u):[];
  if(srcs.length){
    const s0=srcs[0];
    const su=s0.u&&/^https?:\/\//.test(s0.u)?safeHref(s0.u):href;
    // Keep source label concise (first clause before long narrative)
    const shortT=String(s0.t||'').split(/\s+[—–]\s+|:\s+/)[0].slice(0,90);
    return {label:shortT||s0.t,href:su};
  }
  return {label:tr('Family archive','Archivo familiar'),href};
}
function fmtPhotoDateLabel(it,ann,py){
  if(ann&&ann.date)return fmtLocDate(ann.date);
  const g=it&&GAL.find(x=>x.u===it.u);
  const pm=it&&PL[it.u];
  const rawYr=(it&&it.yr)||(g&&g.yr)||(pm&&pm.yr)||'';
  if(rawYr)return fmtLocDate(rawYr);
  if(py){
    if(py.min===py.max)return (py.approx?tr('c. ','hacia '):'')+py.min;
    if(py.min%10===0&&py.max===py.min+9)return tr(`${py.min}s`,`años ${py.min}`);
    return (py.approx?tr('c. ','hacia '):'')+`${py.min}–${py.max}`;
  }
  if(/\b(today|hoy|recent times|tiempos recientes)\b/i.test(String((it&&it.t)||'')))return tr('Modern view (today)','Vista actual (hoy)');
  const rawT=String((it&&it.t)||'');
  const m=rawT.match(/\b((?:c\.?\s*|~)?(?:18|19|20)\d\d(?:\s*[-–]\s*(?:18|19|20)\d\d|s)?)\b/i);
  if(m)return fmtLocDate(m[1]);
  return '';
}
function renderLbSide(it){
  const lb=$('lb'),side=$('lb-side');
  const ann=it&&ANNOT[it.u];
  if(!isDocItem(it)){lb.classList.remove('has-doc');side.hidden=true;side.innerHTML='';return}
  lb.classList.add('has-doc');side.hidden=false;
  const g=GAL.find(x=>x.u===it.u);
  const isPhoto=!ann&&((it.k||(g&&g.k))==='photo');
  const md=detectMedium(it,ann);
  const isHeadstone=(md==='headstone'||(it.k||(g&&g.k))==='headstone');
  const isPlacePhoto=isPlacePhotoItem(it);
  const rawLoc=(it&&it.loc)||(it&&PL[it.u])||null;
  // Never show a cemetery mini-map for a candid personal portrait (e.g. Find a Grave portrait)
  const hideCemLoc=Boolean(isPhoto&&!isPlacePhoto&&!isHeadstone&&rawLoc&&/cemetery|cementerio|grave|burial|mausoleum|memorial park/i.test(String(rawLoc.p||'')));
  const loc=hideCemLoc?null:rawLoc;
  const descTxt=resolveMediaDesc(it,ann);
  const rawTtl=ann&&ann.title?locTxt(ann.title):medTitle(it.t||'',it.te);
  const ttl=cleanLbTitle(rawTtl,Boolean(descTxt||isPlacePhoto));
  const topBar=lbHistory.length
    ?`<button type="button" class="lb-sback" data-lbback="1"><span>&larr; ${tr('Back to','Volver a')} ${esc(lbHistory[lbHistory.length-1].title)}</span></button>`
    :(typeof lbReturn!=='undefined'&&lbReturn
      ?`<button type="button" class="lb-sback" data-lbreturn="1"><span>&larr; ${tr('Back to','Volver a')} ${esc(askName())}</span></button>`
      :'');
  const isExp=lb.classList.contains('sheet-exp');
  const expBtn=`<button type="button" class="lb-sexp" id="lb-sexp" aria-expanded="${isExp?'true':'false'}" aria-label="${esc(isExp?tr('Collapse details','Contraer detalles'):tr('Expand details','Ampliar detalles'))}">${isExp?'&#9662;':'&#9652;'}</button>`;
  const hd=`<div class="lb-shd"><div class="lb-badges">${mediumBadge(md)}</div><div class="lb-shd-r">${expBtn}<button type="button" class="lb-sx" id="lb-sx" aria-label="${tr('Close','Cerrar')}">&times;</button></div></div>`;
  const hasTxt=Boolean(ann&&(ann.transcription||ann.translation));
  if(lbTab==='text'&&!hasTxt)lbTab='inspect';
  const tabs=hasTxt?`<div class="lb-stabs" role="tablist">
    <button type="button" role="tab" aria-selected="${lbTab==='inspect'?'true':'false'}" data-lbtab="inspect" class="${lbTab==='inspect'?'on':''}">${tr('Inspect','Inspeccionar')}</button>
    <button type="button" role="tab" aria-selected="${lbTab==='text'?'true':'false'}" data-lbtab="text" class="${lbTab==='text'?'on':''}">${tr('Transcript','Texto transcrito')}</button>
  </div>`:'';
  const srcInfo=resolveSourceInfo(it,ann);
  let body=`<h3 class="lb-stitle">${esc(ttl)}</h3>`;
  if(lbTab==='inspect'){
    const ppl=[...peopleInDoc(it.u,it.i)].sort(byBirthId);
    const photoYrs=isPhoto?parsePhotoYears(it,ann):null;
    const dateLbl=fmtPhotoDateLabel(it,ann,photoYrs);
    const targetPid=ppl[0]||(it&&it.i)||'__STORY__';
    const isVisualPhoto=isPhoto||isHeadstone;
    // Structured Photo/Record Details block right at the top (Date, Language, Location, Source)
    const metaRows=[];
    if(dateLbl){
      metaRows.push(`<div class="lb-meta-row"><span>${tr('Date','Fecha')}</span><span>${esc(dateLbl)}</span></div>`);
    }else if(isVisualPhoto&&!isPlacePhoto){
      metaRows.push(`<div class="lb-meta-row"><span>${tr('Date','Fecha')}</span><button type="button" class="lb-need" data-contrib="${esc(targetPid)}">${tr('Unknown — know the year?','Desconocida — ¿sabes el año?')}</button></div>`);
    }
    if(ann&&ann.lang){
      metaRows.push(`<div class="lb-meta-row"><span>${tr('Language','Idioma')}</span><span>${esc(locLangName(ann.lang))}</span></div>`);
    }
    if(loc&&loc.ll){
      const plLbl=(lang==='es'&&loc.pe?loc.pe:loc.p)||'';
      if(plLbl)metaRows.push(`<div class="lb-meta-row"><span>${tr('Location','Ubicación')}</span><span>${esc(plLbl)}</span></div>`);
    }else if(isVisualPhoto&&!isPlacePhoto){
      metaRows.push(`<div class="lb-meta-row"><span>${tr('Location','Ubicación')}</span><button type="button" class="lb-need" data-contrib="${esc(targetPid)}">${tr('Unknown — know where?','Desconocida — ¿sabes el lugar?')}</button></div>`);
    }
    if(srcInfo&&srcInfo.label){
      metaRows.push(`<div class="lb-meta-row"><span>${tr('Source','Fuente')}</span>${srcInfo.href?`<a href="${esc(srcInfo.href)}" target="_blank" rel="noopener noreferrer">${esc(srcInfo.label)}&nbsp;&#8599;</a>`:`<span>${esc(srcInfo.label)}</span>`}</div>`);
    }
    if(metaRows.length)body+=`<div class="lb-meta-grid">${metaRows.join('')}</div>`;
    if(descTxt&&descTxt.trim().toLowerCase()!==ttl.trim().toLowerCase()){
      body+=`<div class="lb-desc">${esc(descTxt)}</div>`;
    }
    if(ann&&ann.callouts&&ann.callouts.length){
      const coHdr=isHeadstone
        ?tr('Click to zoom into inscription','Toca para acercar la inscripción')
        :tr('Click to zoom into record','Toca para acercar el acta');
      body+=`<div class="lb-sh">${coHdr}</div><div class="lb-callouts">`+
        ann.callouts.map((c,ix)=>{
          const cid=c.id||String(ix);
          const on=lbActiveCo===cid?' on':'';
          return `<button type="button" class="lb-co${on}" data-co="${esc(cid)}" data-cobox="${c.box?c.box.join(','):''}"><b><span>${esc(locTxt(c.label))}</span><span aria-hidden="true" style="opacity:.7;font-size:12px">&#8981;</span></b>${c.detail?`<small>${esc(locTxt(c.detail))}</small>`:''}</button>`;
        }).join('')+'</div>';
    }
    if(ppl.length){
      const pplHdr=isPlacePhoto
        ?tr('Family connected to this place','Familia vinculada a este lugar')
        :(isHeadstone?tr('People on this headstone','Personas en esta lápida'):(isPhoto?tr('People in this photo','Personas en esta foto'):tr('People in this record','Personas en este registro')));
      const MAX_PPL=8;
      const shownPpl=(lbShowAllPpl||ppl.length<=MAX_PPL)?ppl:ppl.slice(0,MAX_PPL);
      const moreBtn=(!lbShowAllPpl&&ppl.length>MAX_PPL)?`<button type="button" class="lb-chip lb-chip-more" data-lbmore="1">+${ppl.length-MAX_PPL} ${tr('more','más')}</button>`:'';
      body+=`<div class="lb-sh">${pplHdr}</div><div class="lb-chips">`+
        shownPpl.map(pid=>{
          const r=rel(pid);
          const ag=(photoYrs&&!isPlacePhoto)?ageAtPhoto(pid,photoYrs):'';
          const bits=[ag,r].filter(Boolean).join(' · ');
          return ppChip(pid,{cls:'lb-chip',extra:bits?`<span style="opacity:.72">· ${esc(bits)}</span>`:''});
        }).join('')+moreBtn+'</div>';
    }
    if(loc&&loc.ll)body+=renderLbMiniMap(loc);
    if(ann&&ann.notes)body+=`<div class="lb-note">${esc(locTxt(ann.notes))}</div>`;
    const svInfo=resolveStreetView(it,ann);
    const wipeObj=resolveLbWipe(it,ann);
    let topCtas='';
    if(wipeObj&&wipeObj.url){
      const bLbl=locTxt(wipeObj.before_label)||tr('Then','Antes');
      const aLbl=locTxt(wipeObj.after_label)||tr('Now','Ahora');
      const on=$('lb')&&$('lb').classList.contains('wiping');
      topCtas+=`<button type="button" class="lb-wipe-cta${on?' on':''}" data-lbwipetog="1"><span>&#8596; ${on?tr('Exit Then & Now','Salir de Antes y Ahora'):tr('Compare Then & Now','Comparar Antes y Ahora')}</span><small>${esc(bLbl)} &rarr; ${esc(aLbl)}</small></button>`;
    }
    if(svInfo&&svInfo.link){
      topCtas+=`<a class="lb-sv-cta" href="${esc(svInfo.link)}" target="_blank" rel="noopener noreferrer"><span>&#128205; ${tr('Open today in Street View','Ver hoy en Street View')} &#8599;</span><small>Google Maps</small></a>`;
    }
    if(topCtas)body=topCtas+body;
    if(ann&&ann.compare&&ann.compare.length){
      body+=`<div class="lb-sh">${tr('Related records','Registros relacionados')}</div><div class="lb-cmp">`+
        ann.compare.map(cm=>{
          const lbl=locTxt(cm.label).replace(/^(?:Compare|Comparar):\s*/i,'');
          return `<button type="button" data-lbcmp="${esc(cm.url)}"><span>${esc(lbl)}</span><span>&rarr;</span></button>`;
        }).join('')+'</div>';
    }
    if(!ann&&!srcInfo){
      const srcs=sourcesForDoc(it.u);
      if(srcs.length){
        body+=`<div class="lb-sh">${tr('Source citation','Cita de fuente')}</div>`+srcs.map(s=>{
          const su=s.u&&/^https?:\/\//.test(s.u)?safeHref(s.u):'';
          return `<div class="lb-smeta" style="color:rgba(255,255,255,.8)">${su?`<a href="${esc(su)}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline;text-underline-offset:2px">${esc(s.t)} &#8599;</a>`:esc(s.t)}</div>`;
        }).join('');
      }
    }
  }else if(ann){
    const fmtDocTxt=s=>{
      let h=esc(String(s||'').replace(/\s*(?:_{4,}|—{3,}|-{6,})\s*/g,' · '));
      h=h.replace(/\[(illegible|ilegible)\]/gi,(_,w)=>`<span class="doc-unc doc-illeg" title="${esc(tr('Illegible in original scan','Ilegible en el acta original'))}">[${w}]</span>`);
      h=h.replace(/\[\?([^\[\]]{1,48})\]/g,(_,w)=>`<span class="doc-unc doc-q" title="${esc(tr('Uncertain handwriting reading','Lectura manuscrita incierta'))}">${w}?</span>`);
      h=h.replace(/\[([^\[\]|]{1,40}(?:\|[^\[\]|]{1,40})+)\]/g,(_,alts)=>`<span class="doc-unc doc-alt" title="${esc(tr('Alternate handwriting readings','Lecturas manuscritas alternativas'))}">${alts.split('|').join(' / ')}</span>`);
      return h;
    };
    const origLang=locLangName(ann.lang||'');
    const sameLang=(lang==='en'&&/^english\b/i.test(origLang))||(lang==='es'&&/^(spanish|español)\b/i.test(origLang));
    const origLbl=origLang?`${tr('Original','Original')} (${origLang})`:tr('Original','Original');
    const trLbl=lang==='es'?'Español':'English';
    const hasOrig=Boolean(ann.transcription),hasTr=Boolean(ann.translation);
    if(sameLang){
      const txt=(hasOrig?ann.transcription:locTxt(ann.translation))||'';
      body+=`<div class="lb-txt">${fmtDocTxt(txt)}</div>`;
    }else{
      if(lbTxtMode==='trans'&&!hasTr)lbTxtMode='orig';
      if(lbTxtMode==='orig'&&!hasOrig)lbTxtMode='trans';
      if(hasOrig&&hasTr){
        body+=`<div class="pill" id="lb-txt-pill">
          <button type="button" data-lbtxt="trans" aria-pressed="${lbTxtMode==='trans'?'true':'false'}" class="${lbTxtMode==='trans'?'on':''}">${esc(trLbl)}</button>
          <button type="button" data-lbtxt="orig" aria-pressed="${lbTxtMode==='orig'?'true':'false'}" class="${lbTxtMode==='orig'?'on':''}">${esc(origLbl)}</button>
        </div>`;
      }
      const txt=lbTxtMode==='orig'?(ann.transcription||''):locTxt(ann.translation);
      body+=`<div class="lb-txt">${fmtDocTxt(txt)}</div>`;
    }
    if(ann.notes)body+=`<div class="lb-note">${fmtDocTxt(locTxt(ann.notes))}</div>`;
  }
  const origHref=safeHref(it.u)||'#';
  const extUrl=it.eu&&/^https?:\/\//.test(it.eu)?safeHref(it.eu):'';
  const showExtFoot=Boolean(extUrl&&(!srcInfo||srcInfo.href!==extUrl));
  const explainBtn=(askEnabled&&!isPhoto)?`<button type="button" class="lb-ask-btn" data-ask-doc="${esc(it.u)}">${TORY_ICO}<span>${tr(`Explain with ${esc(askName())}`,`Explicar con ${esc(askName())}`)}</span></button>`:'';
  const foot=`<div class="lb-sfoot">${explainBtn}<a href="${esc(origHref)}" target="_blank" rel="noopener noreferrer">${tr('Open original','Abrir original')} &#8599;</a>${showExtFoot?`<a href="${esc(extUrl)}" target="_blank" rel="noopener noreferrer">${tr('Original archive','Archivo original')} &#8599;</a>`:''}</div>`;
  side.innerHTML=topBar+hd+tabs+`<div class="lb-sbody">${body}</div>`+foot;
  if($('lb-txt-pill'))requestAnimationFrame(()=>syncSlider($('lb-txt-pill'),true));
}
function openLbUrl(url,box=null,pushHistory=false){
  if(pushHistory&&lbList.length&&lbList[lbIdx]){
    const cur=lbList[lbIdx],cAnn=ANNOT[cur.u];
    lbHistory.push({list:lbList,idx:lbIdx,title:(cAnn&&cAnn.title?locTxt(cAnn.title):medTitle(cur.t||'',cur.te))});
  }else if(!pushHistory){
    lbHistory=[];
  }
  const personMed=(!pushHistory&&sel&&N[sel]&&Array.isArray(N[sel].med)&&N[sel].med.length)?N[sel].med:null;
  const pIdx=personMed?personMed.findIndex(m=>m.u===url):-1;
  if(pIdx>=0){
    lbList=personMed.map(m=>({...m,i:sel}));lbIdx=pIdx;
  }else{
    const g=GAL.find(x=>x.u===url)||storyMed.find(x=>x.u===url);
    const ann=ANNOT[url];
    const item=g?{...g}:{u:url,k:'doc',t:ann?locTxt(ann.title):url.split('/').pop(),i:(ann&&ann.people&&ann.people[0])||''};
    lbList=[item];lbIdx=0;
  }
  lbTab='inspect';lbShowAllPpl=false;$('lb').classList.remove('sheet-exp');clearTimeout(lbTimer);showLb(0);$('lb').classList.add('on');syncUrl();
  requestAnimationFrame(()=>{const f=$('lb-sx')||$('lb-x');if(f&&f.offsetParent)f.focus()});
  if(box&&box.length===4)focusLbBox(box,'_crop');
}
function popLbHistory(){
  const prev=lbHistory.pop();if(!prev)return;
  lbList=prev.list;lbIdx=prev.idx;lbTab='inspect';showLb(-1);syncUrl();
}
function resetLb(){lbZ=1;lbX=0;lbY=0;hideLbBox();applyLb()}
function openLb(list,idx){if(!list||!list.length)return;clearTimeout(lbTimer);lbHistory=[];lbList=list;lbIdx=((idx%list.length)+list.length)%list.length;lbTab='inspect';lbShowAllPpl=false;showLb(0);$('lb').classList.add('on');syncUrl();requestAnimationFrame(()=>{const f=$('lb-sx')||$('lb-x');if(f&&f.offsetParent)f.focus()})}
let lbLoadSeq=0;
const _lbPreload=new Map();
function preloadLbAround(){
  if(!lbList||lbList.length<2)return;
  for(const off of [1,2,3,-1]){
    const idx=((lbIdx+off)%lbList.length+lbList.length)%lbList.length;
    const u=lbList[idx]&&lbList[idx].u;
    if(!u||_lbPreload.has(u))continue;
    const pre=new Image();
    pre.decoding='async';
    pre.src=u;
    _lbPreload.set(u,pre);
    if(_lbPreload.size>40)_lbPreload.delete(_lbPreload.keys().next().value);
  }
}
function exitLbWipe(){
  const lb=$('lb'),cmp=$('lb-img-cmp'),line=$('lb-wipe-line'),bar=$('lb-wipe-bar'),wrap=$('lb-wrap'),tog=$('lb-wipe-toggle'),tl=$('lb-wipe-tl'),trEl=$('lb-wipe-tr');
  if(!lb)return;
  lb.classList.remove('wiping');
  if(cmp){cmp.hidden=true;cmp.removeAttribute('src')}
  if(line)line.hidden=true;
  if(bar)bar.hidden=true;
  if(tl)tl.hidden=true;
  if(trEl)trEl.hidden=true;
  if(wrap)wrap.style.removeProperty('--wipe');
  if(tog){tog.classList.remove('on');tog.setAttribute('aria-pressed','false')}
  const cur=lbList&&lbList[lbIdx];
  if(cur&&$('lb-side')&&!$('lb-side').hidden)renderLbSide(cur);
}
function enterLbWipe(wipeObj){
  if(!wipeObj||!wipeObj.url)return;
  const su=safeHref(wipeObj.url);if(!su)return;
  resetLb();
  const lb=$('lb'),cmp=$('lb-img-cmp'),line=$('lb-wipe-line'),bar=$('lb-wipe-bar'),wrap=$('lb-wrap'),lblEl=$('lb-wipe-lbl'),tog=$('lb-wipe-toggle'),tl=$('lb-wipe-tl'),trEl=$('lb-wipe-tr');
  if(!lb||!cmp||!line||!wrap)return;
  const bLbl=locTxt(wipeObj.before_label)||tr('Then','Antes');
  const aLbl=locTxt(wipeObj.after_label)||tr('Now','Ahora');
  cmp.src=su;
  cmp.alt=aLbl;
  cmp.hidden=false;
  line.hidden=false;
  lb.classList.add('wiping');
  if(tl){tl.textContent=bLbl;tl.hidden=false}
  if(trEl){trEl.textContent=aLbl;trEl.hidden=false}
  if(bar){
    bar.hidden=false;
    if(lblEl)lblEl.textContent=`${bLbl}  ⟷  ${aLbl}`;
  }
  if(tog){tog.classList.add('on');tog.setAttribute('aria-pressed','true')}
  initWipeSlider(wrap,line,{start:50,label:true});
  if(line._setWipe)line._setWipe(50);
  const cur=lbList&&lbList[lbIdx];
  if(cur&&$('lb-side')&&!$('lb-side').hidden)renderLbSide(cur);
}
function getSvApiKey(){
  try{const k=localStorage.getItem('ft_sv_key');if(k&&k.trim())return k.trim()}catch(_){}
  return (C&&C.streetViewApiKey&&String(C.streetViewApiKey).trim())||'';
}
function resolveStreetView(it,ann){
  if(!it||(ann&&ann.street_view===false))return null;
  const sv=ann&&ann.street_view&&typeof ann.street_view==='object'?ann.street_view:null;
  let lat=null,lon=null,heading=null,pitch=0,fov=90;
  if(sv&&typeof sv.lat==='number'&&typeof sv.lon==='number'){
    lat=sv.lat;lon=sv.lon;
    if(typeof sv.heading==='number')heading=sv.heading;
    if(typeof sv.pitch==='number')pitch=sv.pitch;
    if(typeof sv.fov==='number')fov=sv.fov;
  }else{
    const loc=(it&&it.loc)||(it&&PL[it.u])||null;
    const isPlacePhoto=Boolean(loc&&loc.ll&&loc.ll.length===2&&(!ann||!ann.transcription));
    const isAddress=Boolean(loc&&loc.p&&/\d/.test(loc.p));
    if(isPlacePhoto&&isAddress){lat=loc.ll[0];lon=loc.ll[1]}
  }
  if(lat===null||lon===null)return null;
  const link=`https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat.toFixed(6)},${lon.toFixed(6)}`+(heading!==null?`&heading=${Math.round(heading)}`:'');
  const key=getSvApiKey();
  const staticUrl=key?`https://maps.googleapis.com/maps/api/streetview?size=960x720&location=${lat.toFixed(6)},${lon.toFixed(6)}&pitch=${Math.round(pitch)}&fov=${Math.round(fov)}&source=outdoor`+(heading!==null?`&heading=${Math.round(heading)}`:'')+`&key=${encodeURIComponent(key)}`:'';
  return {lat,lon,heading,pitch,fov,link,staticUrl};
}
function resolveLbWipe(it,ann){
  if(ann&&ann.wipe&&ann.wipe.url)return ann.wipe;
  const sv=resolveStreetView(it,ann);
  if(sv&&sv.staticUrl){
    return {
      url:sv.staticUrl,
      before_label:{en:'Then',es:'Antes'},
      after_label:{en:'Today (Street View)',es:'Hoy (Street View)'}
    };
  }
  return null;
}
function toggleLbWipe(){
  const lb=$('lb'),it=lbList&&lbList[lbIdx],ann=it&&ANNOT[it.u],w=resolveLbWipe(it,ann);
  if(!lb||!w||!w.url)return;
  if(lb.classList.contains('wiping'))exitLbWipe();
  else enterLbWipe(w);
}
function showLb(dir=0){exitLbWipe();resetLb();lbPendingBox=null;const seq=++lbLoadSeq,lb=$('lb'),it=lbList[lbIdx],img=$('lb-img'),ann=it&&ANNOT[it.u],ttl=ann&&ann.title?locTxt(ann.title):medTitle(it.t||'',it.te);
  const wTog=$('lb-wipe-toggle');
  if(wTog){
    const hasWipe=Boolean(resolveLbWipe(it,ann));
    wTog.hidden=!hasWipe;
    wTog.textContent=`↔ ${tr('Then & Now','Antes y Ahora')}`;
    wTog.classList.remove('on');
    wTog.setAttribute('aria-pressed','false');
  }
  img.classList.remove('lb-pop','lb-next','lb-prev');
  img.alt=ttl;
  const cached=_lbPreload.get(it.u);
  if(cached&&cached.complete&&cached.naturalWidth>0){
    lb.classList.remove('loading');
    img.src=it.u;
    if(!REDUCED()){void img.offsetWidth;img.classList.add(dir>0?'lb-next':dir<0?'lb-prev':'lb-pop')}
  }else{
    lb.classList.add('loading');
    const thumbU=th(it.u);
    if(thumbU&&thumbU!==it.u){img.src=thumbU}else{img.removeAttribute('src')}
    const loader=cached||new Image();
    if(!cached){loader.decoding='async';loader.src=it.u;_lbPreload.set(it.u,loader)}
    const finish=()=>{
      if(seq!==lbLoadSeq)return;
      lb.classList.remove('loading');
      img.src=it.u;
      if(!REDUCED()){void img.offsetWidth;img.classList.add(dir>0?'lb-next':dir<0?'lb-prev':'lb-pop')}
      if(lbPendingBox){const pb=lbPendingBox;lbPendingBox=null;focusLbBox(pb.box,pb.coId)}
    };
    if(loader.complete&&loader.naturalWidth>0)finish();
    else{loader.addEventListener('load',finish,{once:true});loader.addEventListener('error',()=>{if(seq===lbLoadSeq){lb.classList.remove('loading');img.src=it.u}},{once:true})}
  }
  $('lb-title').textContent=ttl;
  $('lb-cnt').textContent=lbList.length>1?tr(`${lbIdx+1} of ${lbList.length}`,`${lbIdx+1} de ${lbList.length}`):'';
  $('lb-prev').hidden=lbList.length<2;$('lb-next').hidden=lbList.length<2;
  const openEl=$('lb-open'),ou=safeHref(it.u);
  if(ou){openEl.href=ou;openEl.hidden=false}else{openEl.hidden=true;openEl.removeAttribute('href')}
  const extEl=$('lb-ext'),eu=it.eu&&/^https?:\/\//.test(it.eu)?safeHref(it.eu):'';
  if(eu){extEl.href=eu;extEl.hidden=false;extEl.innerHTML=tr('Original archive','Archivo original')+' &#8599;'}else{extEl.hidden=true;extEl.removeAttribute('href')}
  const w=$('lb-who');if(it.i&&N[it.i]){w.hidden=false;w.textContent=tr('View ','Ver a ')+dispName(it.i);w.dataset.go=it.i}else w.hidden=true;
  renderLbSide(it);
  preloadLbAround()}
$('lb-img').addEventListener('load',()=>{if(lbPendingBox){const pb=lbPendingBox;lbPendingBox=null;focusLbBox(pb.box,pb.coId)}});
function closeLb(){exitLbWipe();lbLoadSeq++;lbHistory=[];if(typeof lbReturn!=='undefined')lbReturn=false;$('lb').classList.remove('on','zoomed','dragging','live','has-doc','loading','sheet-exp');$('lb-side').hidden=true;clearTimeout(lbTimer);lbTimer=setTimeout(()=>{if(!$('lb').classList.contains('on'))$('lb-img').src=''},240);resetLb();syncUrl()}
function stepLb(d){if(!lbList.length)return;lbShowAllPpl=false;lbIdx=(lbIdx+d+lbList.length)%lbList.length;showLb(d);syncUrl()}
(()=>{
  const lb=$('lb'),st=$('lb-stage'),img=$('lb-img'),pts=new Map();let start=null,moved=0,gScale=1;
  img.addEventListener('animationend',()=>img.classList.remove('lb-pop','lb-next','lb-prev'));
  const xy=e=>[e.clientX,e.clientY];
  st.addEventListener('pointerdown',e=>{if(e.target.closest('#lb-wipe-line')||e.target.closest('#lb-wipe-bar'))return;if(e.target!==img&&e.target!==st)return;if(e.target===img)e.preventDefault();pts.set(e.pointerId,xy(e));
    if(pts.size===1){start=xy(e);moved=0;if(lbZ>1)lb.classList.add('dragging')}else moved=99});
  addEventListener('pointermove',e=>{if(!pts.has(e.pointerId))return;const old=pts.get(e.pointerId),now=xy(e);
    if(pts.size===2){const o=[...pts].find(([k])=>k!==e.pointerId)[1];const d0=Math.hypot(old[0]-o[0],old[1]-o[1]),d1=Math.hypot(now[0]-o[0],now[1]-o[1]);
      if(d0>0)zoomLb(d1/d0,(now[0]+o[0])/2,(now[1]+o[1])/2,true)}
    else if(lbZ>1){moved=Math.max(moved,Math.hypot(now[0]-start[0],now[1]-start[1]));if(moved>4){lbX+=now[0]-old[0];lbY+=now[1]-old[1];applyLb(true)}}
    else moved=Math.max(moved,Math.hypot(now[0]-start[0],now[1]-start[1]));
    pts.set(e.pointerId,now)});
  const end=e=>{if(!pts.has(e.pointerId))return;pts.delete(e.pointerId);if(!pts.size)lb.classList.remove('dragging')};
  addEventListener('pointerup',end);addEventListener('pointercancel',end);
  st.addEventListener('click',e=>{if(moved>6)return;if(e.target===st)return closeLb();if(e.target===img){if(lbZ>1.05)resetLb();else zoomLb(2.5,e.clientX,e.clientY)}});
  lb.addEventListener('wheel',e=>{if(!lb.classList.contains('on')||e.target.closest('#lb-side'))return;e.preventDefault();const sens=e.ctrlKey?0.012:0.0025;zoomLb(Math.exp(-e.deltaY*sens),e.clientX,e.clientY,true)},{passive:false});
  lb.addEventListener('gesturestart',e=>{e.preventDefault();gScale=1},{passive:false});
  lb.addEventListener('gesturechange',e=>{e.preventDefault();if(gScale){zoomLb(e.scale/gScale,e.clientX,e.clientY,true);gScale=e.scale}},{passive:false});
})();
$('lb').onclick=e=>{if(e.target===$('lb'))closeLb()};

/* ---------- person panel ---------- */
const sub=i=>[rel(i),life(N[i])].filter(Boolean).join(' · ');
const subHtml=i=>[rel(i)?esc(rel(i)):'',lifeFlagHtml(N[i])].filter(Boolean).join(' · ');
const sibs=i=>ids.filter(k=>k!==i&&((N[i].sb||[]).includes(k)||N[k].pa.some(([p])=>N[i].pa.some(([q])=>q===p)))).sort(byBirthId);
function kin(){}
const per=(i,st,of,extra)=>ppRow(i,{cls:'per',right:lifeHtml(N[i]),sub:[[esc(rel(i)),extra?esc(extra):''].filter(Boolean).join(' · '),of&&dispName(of)===dispName(i)?tr('Same name as their child. A different person.','Mismo nombre que su hijo/a. Es otra persona.'):'',st?tag(st):''].filter(Boolean).join('<br>')});
const EXTRA_REC_DOM=(C.extraRecordDomains||[]).map(d=>d.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
const REC_RX=new RegExp('familysearch\\.org\\/ark|antenati|^documents\\/|^ancestry\\/media\\/|ancestry\\.com\\/search\\/collections|justia\\.com|courtlistener\\.com|casetext\\.com|case\\.law'+(EXTRA_REC_DOM.length?'|'+EXTRA_REC_DOM.join('|'):''));
const isImgPath=u=>/\.(jpe?g|png|webp)$/i.test(u||'');
const isLocPath=u=>/^(documents\/|ancestry\/media\/)/.test(u||'');
function kind(k){const s=S[k],u=s.u||'',ls=s.l||[];if(s.ty==='oral')return 'Oral testimony';if(!u&&!ls.length)return 'Private family sources';if(k.startsWith('fg_')||/findagrave/.test(u))return 'Gravestone memorials';if(REC_RX.test(u)||ls.some(isLocPath))return 'Government and church records';if(k.startsWith('fs_')||/ancestors\.familysearch|ancestry\.com\/family-tree/.test(u))return 'Public family tree (leads, not proof)';return 'Obituaries, bios and profiles'}
const ORDER=['Oral testimony','Government and church records','Gravestone memorials','Obituaries, bios and profiles','Private family sources','Public family tree (leads, not proof)'];
const kindLbl=g=>g==='Oral testimony'?tr('Oral testimony','Testimonio oral'):lang!=='es'?({'Public family tree (leads, not proof)':'Other online family trees (unverified)'}[g]||g):({'Government and church records':'Registros civiles y parroquiales','Gravestone memorials':'Lápidas y memoriales','Obituaries, bios and profiles':'Obituarios, biografías y perfiles','Private family sources':'Fuentes familiares privadas','Public family tree (leads, not proof)':'Otros árboles en línea (sin verificar)'}[g]||g);
const srcMedia=s=>{
  const imgs=(s.l||[]).filter(isImgPath);
  if(!imgs.length&&isLocPath(s.u)&&isImgPath(s.u))imgs.push(s.u);
  const doc=(s.l||[]).find(u=>/\.(pdf|html?)$/i.test(u))||(isLocPath(s.u)&&/\.(pdf|html?)$/i.test(s.u)?s.u:'');
  return {imgs,doc};
};
const link=k=>{
  const s=S[k],{imgs,doc}=srcMedia(s);
  const ext=/^https?:\/\//.test(s.u||'');
  const isPdf=/\.pdf$/i.test(doc);
  const origBtn=ext?`<a class="scan-btn" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Open original source','Abrir fuente original')}">${tr('Original archive','Archivo original')} &#8599;</a>`:'';
  if(imgs.length)return `<button type="button" class="nlink" style="text-align:left" data-lbs="${esc(k)}" title="${tr('View archived scan','Ver documento archivado')}">${esc(s.t)}${imgs.length>1?` (${imgs.length})`:''}</button>${origBtn}`;
  if(doc)return `<a href="${esc(doc)}" target="_blank" rel="noopener noreferrer" title="${isPdf?tr('Open archived PDF','Abrir PDF archivado'):tr('Open archived document','Abrir documento archivado')}">${esc(s.t)} &#8599;</a>${origBtn}`;
  return /^(https?:\/\/|documents\/|ancestry\/media\/)/.test(s.u)?`<a href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Opens record','Abrir registro')}">${esc(s.t)} &#8599;</a>`:esc(s.t);
};
const srcHost=u=>{if(/^documents\/|^ancestry\/media\//.test(u))return tr('Local archived scan','Documento archivado');try{return new URL(u).hostname.replace(/^www\./,'')}catch{return ''}};
const oralMeta=s=>s.ty==='oral'?`<span class="oral-meta"><span class="tag oral">&#128483; ${tr('Oral testimony','Testimonio oral')}</span> ${tr('Told by','Contado por')} <strong>${esc(s.inf)}</strong>${s.rec?` · ${tr('Recorded','Registrado')} ${esc(fmtLocDate(s.rec))}`:''}</span>`:'';
const oralChip=s=>`<div class="src-oral"><span class="src-t">${esc(s.t)}</span>${oralMeta(s)}</div>`;
const srcItem=k=>{
  const s=S[k],{imgs,doc}=srcMedia(s);
  if(s.ty==='oral'&&!imgs.length&&!doc&&!s.u)return oralChip(s);
  const om=oralMeta(s);
  const wrap=html=>om?`<div class="src-oral">${html}${om}</div>`:html;
  const ext=/^https?:\/\//.test(s.u||'');
  const host=ext?srcHost(s.u):'';
  if(imgs.length){
    const subLbl=imgs.length>1?tr(`View archived scan (${imgs.length} pages)`,`Ver documento archivado (${imgs.length} págs.)`):tr('View archived scan','Ver documento archivado');
    if(ext){
      return wrap(`<div class="src-chip has-scan"><button type="button" class="src-main" data-lbs="${esc(k)}"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${esc(subLbl)}</span></span></button><a class="src-ext" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Open original source','Abrir fuente original')}">${esc(host||tr('Link','Enlace'))} &#8599;</a></div>`);
    }
    return wrap(`<button type="button" class="src-chip" style="width:100%;text-align:left" data-lbs="${esc(k)}"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${esc(subLbl)}</span></span><span class="src-arr" aria-hidden="true">&#128269;</span></button>`);
  }
  if(doc&&ext){
    const isPdf=/\.pdf$/i.test(doc);
    return wrap(`<div class="src-chip has-scan"><a class="src-main" href="${esc(doc)}" target="_blank" rel="noopener noreferrer"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${isPdf?tr('Open archived PDF','Abrir PDF archivado'):tr('Open archived document','Abrir documento archivado')}</span></span></a><a class="src-ext" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Open original source','Abrir fuente original')}">${esc(host||tr('Link','Enlace'))} &#8599;</a></div>`);
  }
  if(/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(s.u)){
    const h=srcHost(s.u);
    return wrap(`<a class="src-chip" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Opens source','Abrir fuente')}"><span><span class="src-t">${esc(s.t)}</span>${h?`<span class="src-host">${esc(h)}</span>`:''}</span><span class="src-arr" aria-hidden="true">&#8599;</span></a>`);
  }
  return wrap(`<div class="src-plain">${esc(s.t)}</div>`);
};
function syncPanelBar(){
  const el=$('panel'),bar=el.querySelector('.bar'),h2=el.querySelector('.ph h2,h2');
  if(!bar)return;
  const stuck=h2?(h2.getBoundingClientRect().bottom<=bar.getBoundingClientRect().bottom+4):(el.scrollTop>48);
  bar.classList.toggle('stuck',stuck);
  const bt=bar.querySelector('.bar-t');
  if(bt){bt.tabIndex=stuck?0:-1;bt.setAttribute('aria-hidden',stuck?'false':'true')}
}
$('panel').addEventListener('scroll',syncPanelBar,{passive:true});
let curMed=[];
function fmtResearchTxt(raw,lim=220){
  const s=String(raw||'').trim();
  if(s.length<=lim)return esc(s);
  const cut=s.slice(0,lim).replace(/\s+\S*$/,'').replace(/[,;:\s]+$/,'');
  return `<span class="rc-short">${esc(cut)}&hellip;</span><span class="rc-full" hidden>${esc(s)}</span> <button type="button" class="rc-more" data-rctog="1" aria-expanded="false">${tr('Read more','Leer más')}</button>`;
}
function renderGapPanel(id){
  const n=N[id],el=$('panel');if(!n)return;sel=null;
  const miss=2-n.pa.length,rq=RQ[id]||null,gk=gapKindOf(id);
  const title=gapLabel(gk);
  const pill=`<span class="rc-pill ${gk}">${gapBadgeHtml(gk)}</span>`;
  const admEn=esc(C.admin||'the site administrator');
  const admEs=esc((C.adminEs||C.admin||'el administrador del sitio').replace(/^el\s+/i,'al ').replace(/^(?!al )/i,'a '));
  const checkedHtml=rq&&rq.sum?`<div class="rcue-card ${gk}" style="margin-top:14px"><div class="rcue-badge">${tr('What we already checked','Qué ya revisamos')}</div><div class="rcue-body">${fmtResearchTxt(rq.sum,260)}</div></div>`:'';
  const helpText=rq&&rq.next?fmtResearchTxt(rq.next,260):(gk==='exh'
    ?(lang==='es'?`Los registros sobrevivientes conocidos ya fueron revisados sin hallar ${miss===2?'a sus padres':'al otro padre/madre'}. Papeles familiares o fotos antiguas ayudarían más.`:`Known surviving records have already been searched without finding ${miss===2?'either parent':'the other parent'}. Family papers or old photos would help most.`)
    :gk==='blk'
      ?(lang==='es'?`El registro probable está en un archivo fuera de línea, parroquial o de pago, o requiere una pista familiar.`:`The likely record sits in an offline, parish, or paywalled archive, or needs a family clue to unlock.`)
      :gk==='prog'
        ?(lang==='es'?`Hay pistas activas o archivos en línea aún por revisar para ${miss===2?'sus padres':'el otro padre/madre'}.`:`Active leads or online archives remain to be checked for ${miss===2?'either parent':'the other parent'}.`)
        :(lang==='es'?`Todavía no hemos investigado a fondo ${miss===2?'a los padres':'al otro padre/madre'} de <strong>${esc(dispName(id))}</strong>. Si tienes historias familiares, fotos antiguas, partidas o nombres, compártelos con ${admEs}.`:`We haven't searched ${miss===2?'either parent':'the other parent'} of <strong>${esc(dispName(id))}</strong> yet. If you have family stories, old photos, certificates, or names, share a note with ${admEn}.`));
  el.innerHTML=`<div class="bar"><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${title}</span></button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>
  <h2>${title}</h2>
  <div class="mut">${miss===2?tr(`Parents of ${esc(dispName(id))} not yet found`,`Padres de ${esc(dispName(id))} aún sin encontrar`):tr(`1 parent of ${esc(dispName(id))} not yet found`,`1 padre/madre de ${esc(dispName(id))} aún sin encontrar`)}</div>
  <div>${pill}</div>
  <div class="facts"><div><small>${tr('Branch','Rama')}</small><span>${esc(dispName(id))}${rel(id)?' ('+esc(rel(id))+')':''}</span></div>${n.bp||n.bt?`<div><small>${tr('Known era / place','Época / lugar conocido')}</small><span>${esc([life(n),n.bp].filter(Boolean).join(' · '))}</span></div>`:''}</div>
  ${checkedHtml}
  <div class="rcue-card axisb" style="margin-top:12px"><div class="rcue-badge">${tr('What would help most','Qué ayudaría más')}</div><div class="rcue-body">${helpText}</div></div>
  <div class="row"><button type="button" class="act on" data-contrib="${esc(id)}">${tr('Share a clue or photo','Compartir pista o foto')}</button><button class="act" data-go="${esc(id)}">${tr(`View ${esc(first(id))}'s profile`,`Ver perfil de ${esc(first(id))}`)}</button>${askEnabled&&!n.u13?`<button type="button" class="rcue-link" data-ask-gap="${esc(id)}" style="padding:6px 4px">${tr("What archives aren't online yet?",'¿Qué archivos aún no están en línea?')}</button>`:''}</div>`;
  el.classList.add('on');el.scrollTop=0;
}
function gapPanel(id){if(!N[id])return;go('tree',null,{gap:id})}
const LINK_ICO='<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>';
const PCHEV='<span class="pchev" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg></span>';
function _sortChrono(list,yrFn){
  const key=x=>{
    const s=String(yrFn(x)||'').trim();
    const firstPart=s.split(/\s*[–—-]\s*/)[0]||s;
    const p=parseDate(firstPart);
    if(p&&p.y)return [p.y,p.m||0,p.d||0];
    const ym=s.match(/\b(\d{4})\b/);
    return [ym?+ym[1]:9999,0,0];
  };
  return [...list].sort((a,b)=>{const ka=key(a),kb=key(b);return ka[0]-kb[0]||ka[1]-kb[1]||ka[2]-kb[2]});
}
function _connTreeHtml(r,p,targetId){
  const nodes=[{id:r,col:0,row:0,st:null}];
  const occ=new Set(['0,0']);
  const edges=[];
  let curCol=0,curRow=0;
  for(const [id,st,dir] of p){
    const fromIdx=nodes.length-1;
    let nc=curCol,nr=curRow;
    if(dir==='up'){nr-=1;while(occ.has(`${nc},${nr}`))nc+=1}
    else if(dir==='down'){nr+=1;while(occ.has(`${nc},${nr}`))nc+=1}
    else{nc+=1;while(occ.has(`${nc},${nr}`))nc+=1}
    occ.add(`${nc},${nr}`);
    nodes.push({id,col:nc,row:nr,st});
    edges.push({a:fromIdx,b:nodes.length-1,dir,unsure:cls(st)!=='confirmed'});
    curCol=nc;curRow=nr;
  }
  const cardInner=(id,isT,isM)=>{
    const sub=isM?tr('Viewing as','Viendo como'):(life(N[id])||rel(id)||'');
    return `${faceHtml(id,'ava-xs')}<span class="pmt-t"><b>${esc(shortName(id))}</b>${sub?`<small>${esc(sub)}</small>`:''}</span>`;
  };
  const allCol0=nodes.every(nd=>nd.col===0);
  if(allCol0){
    const ordered=[...nodes].sort((a,b)=>a.row-b.row);
    const fold=ordered.length>5;
    const renderNode=nd=>{
      const isT=nd.id===targetId,isM=nd.id===r;
      return `<button type="button" class="pp pmt-card${isT?' is-target':''}${isM?' is-me':''}" data-go="${esc(nd.id)}">${cardInner(nd.id,isT,isM)}</button>`;
    };
    let inner='';
    if(fold){
      const mid=ordered.slice(1,ordered.length-2);
      inner+=renderNode(ordered[0])+`<div class="pmt-stem"></div>`+
        `<button type="button" class="pmt-fold-btn" data-pmtfold="1">+${mid.length} ${tr('generations','generaciones')}</button>`+
        `<div class="pmt-lin" data-pmtmid="1" hidden>`+mid.map(nd=>`${renderNode(nd)}<div class="pmt-stem"></div>`).join('')+`</div>`+
        `<div class="pmt-stem"></div>`+renderNode(ordered[ordered.length-2])+`<div class="pmt-stem"></div>`+renderNode(ordered[ordered.length-1]);
    }else{
      inner=ordered.map((nd,ix)=>(ix?`<div class="pmt-stem"></div>`:'')+renderNode(nd)).join('');
    }
    return `<div class="pmt-box"><div class="pmt-hd"><small>${tr('How they connect','Cómo se conectan')}</small></div><div class="pmt-lin">${inner}</div></div>`;
  }
  const minC=Math.min(...nodes.map(x=>x.col)),maxC=Math.max(...nodes.map(x=>x.col));
  const minR=Math.min(...nodes.map(x=>x.row)),maxR=Math.max(...nodes.map(x=>x.row));
  const cols=maxC-minC+1,rows=maxR-minR+1;
  const CW=cols>=3?112:132,CH=38,XG=cols>=3?52:56,YG=22,PAD=6;
  const W=cols*CW+(cols-1)*XG+PAD*2,H=rows*CH+(rows-1)*YG+PAD*2;
  const pos=nd=>({x:PAD+(nd.col-minC)*(CW+XG),y:PAD+(nd.row-minR)*(CH+YG)});
  let svgPaths='',lbls='';
  for(const e of edges){
    const A=pos(nodes[e.a]),B=pos(nodes[e.b]);
    const dash=e.unsure?' stroke-dasharray="4 3"':'';
    if(e.dir==='spouse'||e.dir==='partner'||e.dir==='ex'){
      const y=A.y+CH/2,x0=Math.min(A.x,B.x)+CW,x1=Math.max(A.x,B.x);
      svgPaths+=`<path d="M${x0} ${y} H${x1}" stroke="var(--ac)" stroke-width="1.8"${dash}/>`;
      const lbl=e.dir==='partner'?tr('partner','pareja'):(e.dir==='ex'?tr('ex','ex'):tr('married','casados'));
      lbls+=`<span class="pmt-lbl" style="left:${(x0+x1)/2}px;top:${y-3}px">${lbl}</span>`;
    }else{
      const top=A.y<B.y?A:B,bot=A.y<B.y?B:A;
      const x0=top.x+CW/2,y0=top.y+CH,x1=bot.x+CW/2,y1=bot.y;
      if(Math.abs(x0-x1)<1){
        svgPaths+=`<path d="M${x0} ${y0} V${y1}" stroke="var(--edge)" stroke-opacity=".45" stroke-width="1.6"${dash}/>`;
      }else{
        const midY=y0+(y1-y0)/2;
        svgPaths+=`<path d="M${x0} ${y0} V${midY} H${x1} V${y1}" stroke="var(--edge)" stroke-opacity=".45" stroke-width="1.6"${dash}/>`;
      }
    }
  }
  const cards=nodes.map(nd=>{
    const {x,y}=pos(nd),isT=nd.id===targetId,isM=nd.id===r;
    return `<button type="button" class="pp pmt-card${isT?' is-target':''}${isM?' is-me':''}" data-go="${esc(nd.id)}" style="left:${x}px;top:${y}px;width:${CW}px;height:${CH}px">${cardInner(nd.id,isT,isM)}</button>`;
  }).join('');
  return `<div class="pmt-box"><div class="pmt-hd"><small>${tr('How they connect','Cómo se conectan')}</small></div><div class="pmt-stage" style="width:${W}px;height:${H}px"><svg class="pmt-svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" fill="none">${svgPaths}</svg>${lbls}${cards}</div></div>`;
}
const HOUSE_LBL={initials:['Initials stand for','Las iniciales significan'],patronymic:['Patronymic','Patronímico'],married_name:['Married name','Nombre de casada'],inti_peru:['Inti Peru (house name)','Inti Peru (nombre de casa)'],tharavad:['Tharavad (ancestral house)','Tharavad (casa ancestral)'],illom:['Illom','Illom'],clan:['Clan name','Nombre de clan'],house:['House name','Nombre de casa']};
function panel(i,initPt,initPlf,initPmf){const n=N[i],el=$('panel');sel=i;if($('tip'))$('tip').hidden=true;
  if(!anc[me])anc[me]=up(me);
  const r=me,p=connectPath(i,r);
  curMed=(n.med||[]).map(m=>({...m,i}));
  curMed.sort((a,b)=>(b.u===n.img?2:ANNOT[b.u]?1:0)-(a.u===n.img?2:ANNOT[a.u]?1:0));
  let imgIdx=n.img?curMed.findIndex(m=>m.u===n.img):-1;
  if(n.img&&imgIdx<0){curMed.unshift({u:n.img,t:dispName(i),k:'photo',i});imgIdx=0}
  const pn=parenNote(i);
  const avaEl=n.img?`<img class="ava" src="${esc(th(n.img))}" alt="${esc(dispName(i))}" data-lb="p:${imgIdx}" decoding="async">`:`<span class="ava ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
  const relSub=rel(i)||(i===me?tr('You’re viewing as ','Estás viendo como ')+first(me):'');
  const hdrSub=[relSub?esc(relSub):'',lifeHtml(n,true)].filter(Boolean).join('<br>');
  const akaHdr=(n.on&&n.on.length)?`<button type="button" class="paka-btn" data-ptog="aka" aria-expanded="false"><span>${tr('Also recorded as','También figura como')} <strong>${esc(n.on[0].name)}</strong>${n.on.length>1?` +${n.on.length-1}`:''}</span>${PCHEV}</button>`:'';
  const akaBox=(n.on&&n.on.length)?`<div class="paka-box" data-ptog-box="aka" hidden>`+n.on.map(o=>`<div><strong>${esc(o.name)}</strong> <span class="mut">— ${esc(o.where)}</span></div>`).join('')+'</div>':'';
  let h=`<div class="bar"><button class="ib" id="bk" aria-label="${tr('Back','Atrás')}">&larr;</button><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${esc(dispName(i))}</span>${life(n)?`<span class="bar-s">${esc(life(n))}</span>`:''}</button><button class="ib cp" data-copy="${esc(i)}" aria-label="${tr('Copy link','Copiar enlace')}" title="${tr('Copy link','Copiar enlace')}">${LINK_ICO}</button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>
  <div class="ph">${avaEl}<div><h2>${esc(dispName(i))}</h2>${n.nn?`<div class="native ph-native">${nativeHtml(i)}</div>`:''}${pn?`<div class="sm mut">${esc(pn)}</div>`:''}<div class="mut">${hdrSub}</div>${akaHdr}</div></div>${akaBox}`;
  const vitals=[];
  if(n.bd||n.bt||n.bp){
    const bDt=fmtLocDate(n.bd||n.bt||'');
    const bpPart=n.bp?(flagHtml(n,true)+esc(n.bp)+nowHtml(n.bpn)+(n.bpx?' '+precTag(n.bpx):'')):'';
    const bParts=[bDt?esc(bDt):'',bpPart].filter(Boolean);
    vitals.push(`<div class="pvital"><small>${tr('Born','Nac.')}</small><span>${bParts.join(' · ')}${origDateHtml(n.bod)}</span></div>`);
  }
  const deathAge=fmtAge(calcAge(n,n.dd||n.dt,n.d));
  if(n.dd||n.dt||n.dp){
    const dDt=fmtLocDate(n.dd||n.dt||'');
    const dDate=dDt?(dDt+(deathAge?` (${deathAge})`:'')):'';
    const dpPart=n.dp?(deathFlagHtml(n,true)+esc(n.dp)+nowHtml(n.dpn)+(n.dpx?' '+precTag(n.dpx):'')):'';
    const dParts=[dDate?esc(dDate):'',dpPart].filter(Boolean);
    vitals.push(`<div class="pvital"><small>${tr('Died','Fall.')}</small><span>${dParts.join(' · ')}${origDateHtml(n.dod)}</span></div>`);
  }
  if(n.bur)vitals.push(`<div class="pvital is-bur"><small>${tr('Buried','Sepult.')}</small><span>${esc(n.bur)}${nowHtml(n.burn)}</span></div>`);
  if(vitals.length)h+=`<div class="pvitals">${vitals.join('')}</div>`;
  const hasMap=Boolean(n.ll)||[...up(i).keys()].some(k=>N[k].ll);
  const askAct=(askEnabled&&!n.u13)?`<button class="act" data-askp="${esc(i)}" aria-label="${tr(`Ask ${esc(askName())} about`,`Preguntar a ${esc(askName())} sobre`)} ${esc(dispName(i))}">${TORY_ICO}<span>${tr(`Ask ${esc(askName())}`,`Preguntar a ${esc(askName())}`)}</span></button>`:'';
  h+=`<div class="row acts">${n.pa.length||(kids[i]&&kids[i].length)?`<button class="act" data-center="${esc(i)}">${n.pa.length?tr('Ancestor tree','Su árbol'):tr('View in tree','Ver en árbol')}</button>`:''}${hasMap?`<button class="act" data-map="${esc(i)}">${tr('Ancestor map','Su mapa')}</button>`:''}${askAct}${me===i?'':`<button class="act" data-me="${esc(i)}">${tr(`View site as ${esc(first(i))}`,`Ver sitio como ${esc(first(i))}`)} &rarr;</button>`}</div>`;

  // --- Life Timeline (chronological, including Education & Died flag, rail ends on Died/Buried) ---
  const lifeRows=[];
  if(!n.lv){
    const sk=(dtStr,yrFb,prio)=>{
      const pd=parseDate(dtStr,yrFb);
      const y=(pd&&pd.y)||yrFb||9999;
      const m=(pd&&pd.m)?pd.m:(prio===0?0:(prio>=8?13:6.5));
      const d=(pd&&pd.d)?pd.d:(prio===0?0:(prio>=8?32:15));
      return [y,m,d,prio];
    };
    const pushEv=(k,lbl,dt,y,prio,body,sub,showAge,badge='')=>{
      const ag=showAge?fmtAge(calcAge(n,dt||String(y||''),y||null)):'';
      lifeRows.push({k,lbl,badge,dt:fmtLocDate(dt||''),ag,body:body||'',sub:sub||'',sk:sk(dt,y,prio)});
    };
    if(n.bd||n.bt||n.b){
      const dt=n.bd||n.bt||String(n.b);
      const body=n.bp?(flagHtml(n,true)+esc(n.bp)+nowHtml(n.bpn)):'';
      pushEv('born',tr('Born','Nacimiento'),dt,n.b,0,body,origDateHtml(n.bod),false,precTag(n.bpx));
    }
    const rawEv=(n.ev||[]);
    const marrCount=rawEv.filter(e=>e[1]==='Marriage').length;
    const singleSp=n.sp.length===1&&n.sp[0][2]!=='divorced'&&marrCount===1?n.sp[0][0]:null;
    rawEv.forEach(([y,ft,dt,loc,orig,,,,,meta])=>{
      const ds=dt||(y?String(y):tr('Later','Posterior'));
      const sy=y||9998;
      if(ft==='Migration'||ft==='Arrival'||ft==='Immigration'){
        const rt=(meta&&(meta.now||meta.fnow))?[orig?fmtMigration('',orig)+nowHtml(meta.fnow):'',loc?fmtMigration('',loc)+nowHtml(meta.now):''].filter(Boolean).join(' &rarr; '):fmtMigration(orig,loc);
        const mSub=[(meta&&meta.ba)?esc(meta.ba):'',origDateHtml(meta&&meta.od)].filter(Boolean).join('');
        pushEv('migration',tr('Migrated','Migró'),ds,sy,1,rt||(loc?esc(loc):''),mSub,true,migTag(meta));
      }else if(ft==='Marriage'){
        const spHtml=singleSp?`<button type="button" class="life-link" data-go="${esc(singleSp)}">${esc(dispName(singleSp))}</button>`:'';
        pushEv('marriage',tr('Married','Matrimonio'),ds,sy,2,spHtml||(loc?esc(loc):''),spHtml&&loc?esc(loc):'',true);
      }else if(ft==='Naturalization'){
        pushEv('other',tr('Naturalized','Naturalización'),ds,sy,3,loc?esc(loc):'','',true);
      }else if(ft==='Residence'){
        pushEv('residence',tr('Residence','Residencia'),ds,sy,4,loc?esc(loc):'','',true);
      }else if(ft==='Military'){
        pushEv('military',tr('Military','Militar'),ds,sy,5,loc?esc(loc):'','',true);
      }else{
        pushEv('other',esc(ft),ds,sy,5,loc?esc(loc)+nowHtml(meta&&meta.now):'',origDateHtml(meta&&meta.od),true,migTag(meta));
      }
    });
    (kids[i]||[]).forEach(([cid])=>{
      const cn=N[cid];
      if(!cn||(cn.lv&&!cn.b))return;
      const cy=cn.b;
      if(!cy)return;
      if((n.b&&cy<n.b+12)||(n.d&&cy>n.d+1))return;
      const dt=cn.lv?String(cy):(cn.bd||cn.bt||String(cy));
      const body=`<button type="button" class="life-link" data-go="${esc(cid)}">${esc(dispName(cid))}</button>`;
      const sub=cn.bp?(flagHtml(cn,true)+esc(cn.bp)):'';
      pushEv('child',tr('Child born','Nació hijo/a'),dt,cy,3,body,sub,true);
    });
    (n.ed||[]).forEach(e=>{
      const ym=(e.years||'').match(/\b(\d{4})\b/);
      if(!ym)return;
      const ey=+ym[1];
      if((n.b&&ey<n.b+3)||(n.d&&ey>n.d+1))return;
      const meta=[e.program,e.place].filter(Boolean).map(esc).join(' · ');
      pushEv('school',tr('School','Estudios'),e.years,ey,5,esc(e.school||''),meta,true);
    });
    (n.cr||[]).forEach(c=>{
      const ym=(c.years||'').match(/\b(\d{4})\b/);
      if(!ym)return;
      const cy=+ym[1];
      if((n.b&&cy<n.b+10)||(n.d&&cy>n.d+1))return;
      const meta=[c.org,c.place].filter(Boolean).map(esc).join(' · ');
      pushEv('career',tr('Career','Trabajo'),c.years,cy,6,esc(c.role||''),meta,true);
    });
    (n.sp||[]).forEach(([sid,,relType])=>{
      if(relType==='divorced')return;
      const sn=N[sid];
      if(!sn||sn.lv||!sn.d)return;
      if((n.b&&sn.d<n.b+14)||(n.d&&sn.d>n.d))return;
      if(n.d&&sn.d===n.d){
        const md=parseDate(n.dd||n.dt,n.d),sd=parseDate(sn.dd||sn.dt,sn.d);
        if(md&&sd&&md.m&&sd.m&&(sd.m>md.m||(sd.m===md.m&&md.d&&sd.d&&sd.d>md.d)))return;
      }
      const dt=sn.dd||sn.dt||String(sn.d);
      const body=`<button type="button" class="life-link" data-go="${esc(sid)}">${esc(dispName(sid))}</button>`;
      pushEv('spouse_died',relType==='partner'?tr('Partner died','Falleció su pareja'):tr('Spouse died','Falleció cónyuge'),dt,sn.d,7,body,sn.dp?esc(sn.dp):'',true);
    });
    if(n.dd||n.dt||n.d){
      const dt=n.dd||n.dt||String(n.d);
      const body=n.dp?(deathFlagHtml(n,true)+esc(n.dp)+nowHtml(n.dpn)):'';
      pushEv('died',tr('Died','Fallecimiento'),dt,n.d,8,body,origDateHtml(n.dod),true,precTag(n.dpx));
    }
    if(n.bur){
      const bm=n.bur.match(/^(.*?)\s*\(([^()]*\d{4}[^()]*)\)\s*$/);
      const burPl=bm?bm[1].trim():n.bur;
      const burDt=bm?bm[2].trim():'';
      const by=(burDt&&(parseDate(burDt)||{}).y)||n.d||0;
      if(by||lifeRows.length){
        pushEv('buried',tr('Buried','Sepultura'),burDt,by||9998,9,esc(burPl),'',false);
      }
    }
    lifeRows.sort((a,b)=>a.sk[0]-b.sk[0]||a.sk[1]-b.sk[1]||a.sk[2]-b.sk[2]||a.sk[3]-b.sk[3]);
  }
  const showLife=lifeRows.length>=2||lifeRows.some(e=>e.k!=='born'&&e.k!=='died');

  // --- Family data sorted by birth order (oldest first; used in Overview & Family tab) ---
  const paList=[...n.pa].sort((a,b)=>byBirthId(a[0],b[0]));
  const sib=sibs(i);
  const kidList=kids[i]||[];
  const famCnt=paList.length+n.sp.length+sib.length+kidList.length;

  // --- Tab 1: Overview ---
  let oH='';
  const ovCardParts=[];
  if(p){
    const cnt={confirmed:0,probable:0,public:0,unproven:0};
    p.forEach(([,st])=>{cnt[cls(st)]=(cnt[cls(st)]||0)+1});
    const parts=[];
    if(cnt.confirmed===p.length)parts.push(p.length===1?tr('Confirmed','Confirmado'):tr('All confirmed','Todo confirmado'));
    else if(cnt.probable===p.length)parts.push(p.length===1?tr('Probable','Probable'):tr('All probable','Todo probable'));
    else if(cnt.public===p.length)parts.push(`<span title="${tr('Copied from another online family tree — not yet verified with primary records','Tomado de otro árbol familiar en línea — aún sin verificar con registros primarios')}">${tr('Unverified (online tree)','Sin verificar (árbol en línea)')}</span>`);
    else if(cnt.unproven===p.length)parts.push(tr('Unproven','Sin confirmar'));
    else{
      if(cnt.confirmed)parts.push(`${cnt.confirmed} ${tr('confirmed',cnt.confirmed===1?'confirmado':'confirmados')}`);
      if(cnt.probable)parts.push(`${cnt.probable} ${tr('probable',cnt.probable===1?'probable':'probables')}`);
      if(cnt.public)parts.push(`<span title="${tr('Copied from another online family tree — not yet verified with primary records','Tomado de otro árbol familiar en línea — aún sin verificar con registros primarios')}">${cnt.public} ${tr('unverified online tree','árbol en línea sin verificar')}</span>`);
      if(cnt.unproven)parts.push(`${cnt.unproven} ${tr('unproven','sin confirmar')}`);
    }
    const allUp=p.every(x=>x[2]==='up'),allDn=p.every(x=>x[2]==='down'),isSp=p.length===1&&(p[0][2]==='spouse'||p[0][2]==='partner'||p[0][2]==='ex');
    const steps=foldSiblings(r,p),hops=steps.length-1;
    const distLbl=allUp?`${p.length} ${lang==='es'?(p.length>1?'generaciones':'generación')+' arriba':`generation${p.length>1?'s':''} up`}`
      :allDn?`${p.length} ${lang==='es'?(p.length>1?'generaciones':'generación')+' abajo':`generation${p.length>1?'s':''} down`}`
      :isSp?(p[0][2]==='ex'?tr('Former spouse','Ex cónyuge'):p[0][2]==='partner'?tr('Partner','Pareja'):tr('Spouse','Cónyuge'))
      :hops===1&&(steps[1][2]==='sib'||steps[1][2]==='half')?gendered(steps[1][2]==='sib'?tr('sibling','hermano/a'):tr('half-sibling','medio hermano/a'),N[steps[1][0]].x).replace(/^./,c=>c.toUpperCase())
      :`${hops} ${tr(hops===1?'step':'steps',hops===1?'paso':'pasos')}`;
    const mixed=!allUp&&!allDn;
    const edgeHtml=(dir,forceCompact,x)=>{
      if(dir==='up')return `<span class="arr arr-up" title="${tr('Parent','Padre/madre')}">&uarr;${(!forceCompact&&mixed)?' '+gendered(tr('parent','padre/madre'),x):''}</span>`;
      if(dir==='down')return `<span class="arr arr-dn" title="${tr('Child','Hijo/a')}">&darr;${(!forceCompact&&mixed)?' '+gendered(tr('child','hijo/a'),x):''}</span>`;
      if(dir==='sib')return `<span class="arr arr-sib">${gendered(tr('sibling','hermano/a'),x)}</span>`;
      if(dir==='half')return `<span class="arr arr-sib">${gendered(tr('half-sibling','medio hermano/a'),x)}</span>`;
      if(dir==='spouse')return `<span class="arr arr-sp">${tr('married','casado/a')}</span>`;
      if(dir==='partner')return `<span class="arr arr-sp">${tr('partner','pareja')}</span>`;
      if(dir==='ex')return `<span class="arr arr-sp">${tr('ex-spouse','ex cónyuge')}</span>`;
      return '<span class="arr">&middot;</span>';
    };
    const allP=allUp?allPaths(i,r,12):[];
    const chipOf=([k])=>ppChip(k,{label:esc(shortName(k))});
    const trailHtml=_connTreeHtml(r,p,i);
    let mpHtml='';
    if(allP.length>1){
      const extra=allP.slice(1);
      mpHtml=`<button type="button" class="mp-btn" data-mptog="1">${tr(`${allP.length} family paths to ${first(r)}`,`${allP.length} caminos familiares hacia ${first(r)}`)} &#9662;</button><div class="mp-list" id="mp-list" hidden>`+
        extra.map((ep,ix)=>{
          const est=[[r,null],...ep];
          const esh=est.length>8?[...est.slice(0,3),null,...est.slice(-3)]:est;
          return `<div class="mp-row"><div class="sm mut">${tr(`Path ${ix+2}`,`Camino ${ix+2}`)} · ${ep.length} ${tr('gens','gen.')}</div><div class="trail">${esh.map((s,idx)=>(idx?edgeHtml('up',true):'')+(s?chipOf(s):`<span class="sm mut">… ${est.length-6} ${tr('more','más')} …</span>`)).join('')}</div></div>`;
        }).join('')+'</div>';
    }
    const connSent=(mixed&&hops>1)?`<div class="pconn-sub">${esc(connectSummary(r,p))}</div>`:'';
    ovCardParts.push(`<div><button type="button" class="pconn-btn" data-ptog="conn" aria-expanded="false"><span class="pconn-l"><span class="pconn-main">${distLbl} · ${parts.join(', ')}</span>${connSent}</span><span class="pconn-r"><span>${tr('Path','Ruta')}</span>${PCHEV}</span></button><div class="pconn-body" data-ptog-box="conn" hidden>${trailHtml}${mpHtml}</div></div>`);
  }
  const immRows=[];
  if(n.sp.length){
    const some=n.sp.some(x=>x[2]==='partner'),all=n.sp.every(x=>x[2]==='partner'),many=n.sp.length>1;
    const lbl=all?(many?tr('Partners','Parejas'):tr('Partner','Pareja')):many?(some?tr('Spouses & partners','Cónyuges y parejas'):tr('Spouses','Cónyuges')):tr('Spouse','Cónyuge');
    immRows.push([lbl,n.sp.map(([k])=>k),3]);
  }
  if(paList.length)immRows.push([tr('Parents','Padres'),paList.map(([k])=>k),2]);
  if(kidList.length)immRows.push([tr('Children','Hijos'),kidList.map(([k])=>k),3]);
  if(immRows.length||(!n.u13&&PETS_BY_OWNER[i]&&PETS_BY_OWNER[i].length)){
    const myPets=(!n.u13&&PETS_BY_OWNER[i])?PETS_BY_OWNER[i]:[];
    const petRowHtml=myPets.length?`<div class="pfam-row"><small>${tr('Pets','Mascotas')}</small><div class="pfam-chips">${myPets.map(pt=>petChip(pt)).join('')}</div></div>`:'';
    ovCardParts.push(`<div class="${ovCardParts.length?'pfam-sec':''}"><div class="pfam-hd"><small>${tr('Immediate family','Familia cercana')}</small><button type="button" data-pt="family">${tr('All family','Toda la familia')} &rarr;</button></div>`+
      immRows.map(([lbl,arr,lim])=>{
        const chips=arr.slice(0,lim).map(k=>ppChip(k,{label:esc(shortName(k))})).join('');
        const more=arr.length>lim?`<button type="button" class="pfam-more" data-pt="family">+${arr.length-lim} ${tr('more','más')}</button>`:'';
        return `<div class="pfam-row"><small>${lbl}</small><div class="pfam-chips">${chips}${more}</div></div>`;
      }).join('')+petRowHtml+'</div>');
  }
  if(ovCardParts.length)oH+=`<div class="pov-card">${ovCardParts.join('')}</div>`;
  if(n.hp){
    oH+=`<h3>${tr('Naming','Nombres')}</h3><div class="ltags">`+n.hp.map(([k,v])=>`<span class="ltag"><small>${esc(tr(...(HOUSE_LBL[k]||[k,k])))}</small> ${esc(v)}</span>`).join('')+'</div>';
  }
  if(n.lv){
    oH+=`<div class="ppriv-box">${tr('Living or presumed living: exact birth dates, street addresses, and contact details are omitted.','Persona viva o presuntamente viva: se omiten fechas exactas de nacimiento, direcciones y datos de contacto.')}<button type="button" data-privacy="1">${tr('Learn more about data privacy.','Más sobre privacidad de datos.')}</button></div>`;
  }
  if(n.pub&&!n.u13){
    const pre1550=(n.b&&n.b<1550)||n.no.some(t=>/Before 1550/i.test(t));
    const pubBody=tr('Imported from another online family tree as a starting lead. Dates and parent links haven’t been verified against original parish or civil records yet.','Tomado de otro árbol familiar en línea como punto de partida. Las fechas y vínculos aún no se han verificado con actas parroquiales o civiles originales.')+(pre1550?tr(' Pre-1550 public-tree chains are especially prone to errors.',' Las líneas anteriores a 1550 en árboles en línea suelen contener errores.'):'');
    const pubAsk=askEnabled?`<div class="rcue-acts"><button type="button" class="rcue-link" data-ask-pub="${esc(i)}">${tr('What records would verify this?','¿Qué registros verificarían esto?')}</button></div>`:'';
    oH+=`<div class="rcue-card pub"><div class="rcue-top"><span class="rcue-badge">${tr('Unverified online tree','Árbol en línea sin verificar')}</span><button type="button" class="rcue-link" data-contrib="${esc(i)}">${tr('Have a record or correction?','¿Tienes un acta o corrección?')}</button></div><div class="rcue-body">${pubBody}</div>${pubAsk}</div>`;
  }
  const rq=RQ[i]||null,hasOpenResearch=!n.u13&&!n.lv&&!n.pub&&(Boolean(rq)||n.pa.length<2);
  if(hasOpenResearch&&isResearchOn()){
    const gk=gapKindOf(i);
    const isAxisB=Boolean(rq&&rq.ax==='b');
    const stB=isAxisB&&rq.st&&GAP_META[rq.st]?rq.st:'prog';
    const clsR=isAxisB?stB:gk;
    const bdg=isAxisB
      ?gapBadgeHtml(stB,tr(' · Life & records',' · Vida y registros'))
      :gapBadgeHtml(gk,n.pa.length===1?tr(' · 1 parent',' · 1 padre/madre'):tr(' · Parents',' · Padres'));
    const txt=(rq&&(rq.next||rq.sum))?fmtResearchTxt(rq.next||rq.sum,220):tr('Parents have not been searched in records yet — family names, photos, or dates would help.','Aún no hemos buscado a sus padres en registros — cualquier nombre, foto o fecha ayuda.');
    const paNote=(isAxisB&&n.pa.length<2)?`<div class="sm mut" style="margin-top:4px">${n.pa.length===1?tr('Note: 1 parent is still not researched in records.','Nota: aún falta investigar 1 padre/madre en registros.'):tr('Note: parents have not been researched in records yet.','Nota: los padres aún no se han investigado en registros.')}</div>`:'';
    oH+=`<div class="rcue-card ${clsR}"><div class="rcue-top"><span class="rcue-badge">${bdg}</span><button type="button" class="rcue-link" data-contrib="${esc(i)}">${tr('Share a clue or photo','Compartir pista o foto')}</button></div><div class="rcue-body">${txt}${paNote}</div></div>`;
  }
  const locNotes=n.l10n&&n.l10n['notes_'+lang];
  const rawNotes=(lang==='es'&&n.no_es&&n.no_es.length)?n.no_es:(Array.isArray(locNotes)&&locNotes.length)?locNotes:n.no;
  const dispNotes=n.pub?rawNotes.filter(t=>!/^From the public FamilySearch tree\./i.test(String(t||'').trim())):rawNotes;
  if(dispNotes.length){
    let leadEnd=1,leadChars=dispNotes[0].length;
    while(leadEnd<dispNotes.length&&leadChars<260&&leadEnd<3){leadChars+=dispNotes[leadEnd].length;leadEnd++}
    oH+=`<h3>${tr('What we know','Lo que sabemos')}</h3>`+dispNotes.slice(0,leadEnd).map(t=>`<p dir="auto">${fmtNote(t)}</p>`).join('');
    if(dispNotes.length>leadEnd){
      const rem=dispNotes.length-leadEnd;
      oH+=`<button type="button" class="pnotes-tog" data-ptog="notes" aria-expanded="false"><span>${tr(`More notes (+${rem})`,`Más notas (+${rem})`)}</span>${PCHEV}</button><div class="pnotes-more" data-ptog-box="notes" hidden>`+dispNotes.slice(leadEnd).map(t=>`<p dir="auto">${fmtNote(t)}</p>`).join('')+'</div>';
    }
  }
  if(n.lt){
    oH+=`<div><button type="button" class="pnotes-tog" data-ptog="lineage" aria-expanded="false"><span>${tr('Lineage & roots','Linaje y raíces')}</span>${PCHEV}</button><div class="ltags" data-ptog-box="lineage" hidden>`+n.lt.map(([k,v])=>`<span class="ltag"><small>${esc(k)}</small> ${esc(v)}</span>`).join('')+'</div></div>';
  }
  if(hasOpenResearch&&rcuesPref==='unset'){
    oH+=`<div class="optin-card"><p>${tr('We track which archives are exhausted vs. still open on branches like this. Want to see research clues across the site?','Llevamos registro de qué archivos ya están agotados y cuáles siguen abiertos. ¿Quieres ver las pistas de investigación en todo el sitio?')}</p><div class="row" style="margin-top:2px"><button type="button" class="act on" data-rc="on">${tr('Turn on research clues','Activar pistas')}</button><button type="button" class="act" data-rc="off">${tr('Keep it clean','Mantener limpio')}</button></div><div class="hint">${tr('Change anytime in the top-left As: menu.','Cámbialo cuando quieras en el menú Como: arriba a la izquierda.')}</div></div>`;
  }
  const hasMediaTab=curMed.length>0;
  if(curMed.length){
    const prevMed=curMed.length>6?curMed.slice(0,6):curMed;
    oH+=`<div class="psec-hd"><h3>${tr('Photos &amp; Documents','Fotos y documentos')} (${curMed.length})</h3><button type="button" data-pt="media">${curMed.length>6?tr(`Browse all ${curMed.length}`,`Ver los ${curMed.length}`):tr('Open Media','Ver Medios')} &rarr;</button></div><div class="mstrip">`+prevMed.map((m,idx)=>{const mt=medTitle(m.t,m.te);const tagA=ANNOT[m.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button class="mcard" data-lb="p:${idx}">${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`}).join('')+'</div>';
  }
  if(!n.u13){
    const {ordered}=_storyChapterLookup(storyMe());
    let storyHits=ordered.filter(x=>!x.auto&&!x.isClose&&(x.ch.branch_person===i||_chapterPids(x.ch).includes(i))).map(x=>x.ch).slice(0,4);
    if(!storyHits.length){
      storyHits=ordered.filter(x=>x.auto&&!x.isClose&&(x.ch.branch_person===i||_chapterPids(x.ch).includes(i)||(x.ch.branch_person&&(anc[x.ch.branch_person]||(anc[x.ch.branch_person]=up(x.ch.branch_person))).has(i)))).map(x=>x.ch).slice(0,2);
    }
    if(storyHits.length){
      oH+=`<h3>${tr('Featured in Family Stories','En Historias Familiares')}</h3><div class="pstory-list">`+storyHits.map(ch=>`<button type="button" class="pstory-card" data-stch="${esc(ch.id)}"><div><b>${esc(locTxt(ch.title))}</b>${ch.subtitle||ch.years?`<small>${esc(ch.years||locTxt(ch.subtitle))}</small>`:''}</div><span>${tr('Read','Leer')} &rarr;</span></button>`).join('')+'</div>';
    }
  }

  // --- Tab 2: Life (dedicated tab with native animated sliding .pill sub-nav) ---
  const sortedCr=n.cr&&n.cr.length?_sortChrono(n.cr,c=>c.years):[];
  const sortedEd=n.ed&&n.ed.length?_sortChrono(n.ed,e=>e.years):[];
  const placeRows=lifeRows.filter(e=>e.k==='residence'||e.k==='migration');
  const lifeSubs=[];
  if(showLife)lifeSubs.push(['timeline',tr('Timeline','Cronología'),lifeRows.length]);
  if(sortedCr.length)lifeSubs.push(['work',tr('Work','Trabajo'),sortedCr.length]);
  if(sortedEd.length)lifeSubs.push(['school',tr('School','Estudios'),sortedEd.length]);
  if(n.nw&&n.nw.length)lifeSubs.push(['news',tr('News','Noticias'),n.nw.length]);
  if(showLife&&placeRows.length)lifeSubs.push(['places',tr('Places','Lugares'),placeRows.length]);
  const hasLifeTab=lifeSubs.length>0;
  let lH='';
  if(hasLifeTab){
    const defLf=(initPlf&&lifeSubs.some(x=>x[0]===initPlf))?initPlf:lifeSubs[0][0];
    if(lifeSubs.length>1){
      lH+=`<div class="pseg-wrap"><div class="pill" data-pseg="life" role="tablist">`+lifeSubs.map(([k,lbl,cnt])=>`<button type="button" role="tab" data-plf="${k}" class="${defLf===k?'on':''}">${lbl}<b>${cnt}</b></button>`).join('')+'</div></div>';
    }
    const renderLifeList=rows=>`<div class="life-list">`+rows.map(e=>{
      const when=(e.dt||e.ag)?`<span class="life-when">${e.dt?`<span class="life-dt">${esc(e.dt)}</span>`:''}${e.ag?`<span class="life-age">${esc(e.ag)}</span>`:''}</span>`:'';
      return `<div class="life-ev k-${e.k}"><div class="life-top"><span><span class="life-kind">${e.lbl}</span>${e.badge||''}</span>${when}</div>${e.body?`<div class="life-body">${e.body}</div>`:''}${e.sub?`<div class="life-sub">${e.sub}</div>`:''}</div>`;
    }).join('')+'</div>';
    const renderSrcRef=sid=>{
      const srcObj=sid&&S[sid]?S[sid]:null;if(!srcObj)return '';
      const {imgs,doc}=srcMedia(srcObj);const lbl=esc(srcObj.t);
      if(imgs.length&&!/^https?:\/\//.test(srcObj.u||''))return `<div class="career-src">${tr('Source','Fuente')}: <button type="button" data-lbs="${esc(sid)}">${lbl}</button></div>`;
      if(/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(srcObj.u||''))return `<div class="career-src">${tr('Source','Fuente')}: <a href="${esc(srcObj.u)}" target="_blank" rel="noopener noreferrer">${lbl} &#8599;</a></div>`;
      if(imgs.length)return `<div class="career-src">${tr('Source','Fuente')}: <button type="button" data-lbs="${esc(sid)}">${lbl}</button></div>`;
      if(safeHref(doc))return `<div class="career-src">${tr('Source','Fuente')}: <a href="${esc(safeHref(doc))}" target="_blank" rel="noopener noreferrer">${lbl} &#8599;</a></div>`;
      return `<div class="career-src">${tr('Source','Fuente')}: <span>${lbl}</span></div>`;
    };
    if(showLife)lH+=`<div data-lfp="timeline"${defLf==='timeline'?'':' hidden'}><h3>${tr('Life timeline','Cronología')} (${lifeRows.length})</h3>${renderLifeList(lifeRows)}</div>`;
    if(sortedCr.length){
      lH+=`<div data-lfp="work"${defLf==='work'?'':' hidden'}><h3>${tr('Career &amp; Work','Carrera y trabajo')}</h3><div class="career-list">`+sortedCr.map(c=>{
        const role=xl(c,'role');
        const sum=xl(c,'summary');
        const meta=[c.org,c.place].filter(Boolean).map(esc).join(' · ');
        const badges=(c.years?`<span class="career-yrs">${esc(fmtLocDate(c.years))}</span>`:'')+(c.confidence?tag(c.confidence):'');
        return `<div class="career-card"><div class="career-top"><span class="career-role">${esc(role)}</span>${badges?`<span class="career-badges">${badges}</span>`:''}</div>${meta?`<div class="career-meta">${meta}</div>`:''}${sum?`<div class="career-sum">${fmtNote(sum)}</div>`:''}${renderSrcRef(c.source)}</div>`;
      }).join('')+'</div></div>';
    }
    if(sortedEd.length){
      lH+=`<div data-lfp="school"${defLf==='school'?'':' hidden'}><h3>${tr('Education','Educación')}</h3><div class="career-list">`+sortedEd.map(e=>{
        const prog=xl(e,'program');
        const sum=xl(e,'summary');
        const meta=[prog,e.place].filter(Boolean).map(esc).join(' · ');
        const badges=(e.years?`<span class="career-yrs">${esc(fmtLocDate(e.years))}</span>`:'')+(e.confidence?tag(e.confidence):'');
        return `<div class="career-card"><div class="career-top"><span class="career-role">${esc(e.school||'')}</span>${badges?`<span class="career-badges">${badges}</span>`:''}</div>${meta?`<div class="career-meta">${meta}</div>`:''}${sum?`<div class="career-sum">${fmtNote(sum)}</div>`:''}${renderSrcRef(e.source)}</div>`;
      }).join('')+'</div></div>';
    }
    if(n.nw&&n.nw.length){
      lH+=`<div data-lfp="news"${defLf==='news'?'':' hidden'}><h3>${tr('In the News','En las noticias')} (${n.nw.length})</h3><div class="news-list">`+n.nw.map(w=>{
        const title=xl(w,'title');
        const sum=xl(w,'summary');
        const meta=[w.publication,w.date?fmtLocDate(w.date):''].filter(Boolean).map(esc).join(' · ');
        const conf=w.confidence?tag(w.confidence):'';
        const metaRow=(meta||conf)?`<div class="news-meta">${meta?`<span>${meta}</span>`:''}${conf}</div>`:'';
        const u=safeHref(w.url||(w.source&&S[w.source]?S[w.source].u:''));
        const srcObj=w.source&&S[w.source]?S[w.source]:null;
        const srcHtml=srcObj?`<div class="news-src">${tr('Source','Fuente')}: ${esc(srcObj.t)}</div>`:'';
        const inner=`${metaRow}<div class="news-title">${esc(title)}${u?' &#8599;':''}</div>${sum?`<div class="news-sum">${u?fmtPlain(sum):fmtNote(sum)}</div>`:''}${srcHtml}`;
        return u?`<a class="news-card" href="${esc(u)}" target="_blank" rel="noopener noreferrer">${inner}</a>`:`<div class="news-card">${inner}</div>`;
      }).join('')+'</div></div>';
    }
    if(showLife&&placeRows.length)lH+=`<div data-lfp="places"${defLf==='places'?'':' hidden'}><h3>${tr('Places &amp; Moves','Lugares y mudanzas')} (${placeRows.length})</h3>${renderLifeList(placeRows)}</div>`;
  }

  // --- Tab 3: Media (when >=4 items, with native animated sliding .pill sub-nav) ---
  let mH='';
  const photoMedCnt=curMed.filter(m=>m.k==='photo').length;
  const annotMedCnt=curMed.filter(m=>Boolean(ANNOT[m.u])).length;
  const recMedCnt=curMed.filter(m=>m.k!=='photo'&&!ANNOT[m.u]).length;
  if(hasMediaTab){
    const mSubs=[['all',tr('All','Todos'),curMed.length]];
    if(photoMedCnt)mSubs.push(['photo',tr('Photos','Fotos'),photoMedCnt]);
    if(annotMedCnt)mSubs.push(['annot',`&#10022; ${tr('Annotated','Anotados')}`,annotMedCnt]);
    if(recMedCnt)mSubs.push(['rec',tr('Records','Registros'),recMedCnt]);
    const defMf=(initPmf&&mSubs.some(x=>x[0]===initPmf))?initPmf:'all';
    if(mSubs.length>2){
      mH+=`<div class="pseg-wrap"><div class="pill" data-pseg="media" role="tablist">`+mSubs.map(([k,lbl,cnt])=>`<button type="button" role="tab" data-pmf="${k}" class="${defMf===k?'on':''}">${lbl}<b>${cnt}</b></button>`).join('')+'</div></div>';
    }
    mH+=`<div class="pmed-grid">`+curMed.map((m,idx)=>{
      const mt=medTitle(m.t,m.te);const isA=Boolean(ANNOT[m.u]);const cat=m.k==='photo'?'photo':(isA?'annot':'rec');
      const tagA=isA?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';
      const hide=(defMf==='photo'&&m.k!=='photo')||(defMf==='annot'&&!isA)||(defMf==='rec'&&cat!=='rec');
      return `<button class="mcard" data-lb="p:${idx}" data-mcat="${cat}" data-mphoto="${m.k==='photo'?1:0}" data-mannot="${isA?1:0}"${hide?' hidden':''}>${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`;
    }).join('')+'</div>';
  }

  // --- Tab 4: Family (uses existing .per / ppRow with thumbnails + hover peek) ---
  let fH='';
  fH+=`<h3>${tr('Parents','Padres')} (${paList.length})</h3>`+(paList.length?paList.map(([p,s])=>per(p,s,i)).join(''):`<p class="mut">${tr('No parents found yet.','Aún no se han encontrado padres.')}</p>`);
  if(n.sp.length){const hasPartner=n.sp.some(x=>x[2]==='partner');const spHead=n.sp.length>1?(hasPartner?tr('Spouses & partners','Cónyuges y parejas'):tr('Spouses','Cónyuges')):(n.sp[0][2]==='divorced'?tr('Former spouse','Ex cónyuge'):(n.sp[0][2]==='partner'?tr('Partner','Pareja'):tr('Spouse','Cónyuge')));fH+=`<h3>${spHead} (${n.sp.length})</h3>`+n.sp.map(([p,s,d])=>per(p,s,null,d==='divorced'?tr('Divorced','Divorciados'):(d==='partner'?tr('Partner','Pareja'):''))).join('');}
  if(sib.length)fH+=`<h3>${tr('Siblings and half-siblings','Hermanos y medio hermanos')} (${sib.length})</h3>`+sib.map(k=>per(k)).join('');
  if(kidList.length)fH+=`<h3>${tr('Children','Hijos')} (${kidList.length})</h3>`+kidList.map(([k,s])=>per(k,s)).join('');
  const famPets=(!n.u13&&PETS_BY_OWNER[i])?PETS_BY_OWNER[i]:[];
  if(famPets.length)fH+=`<h3>${tr('Pets','Mascotas')} (${famPets.length})</h3>`+famPets.map(pt=>petRow(pt)).join('');

  // --- Tab 5: Sources (filterable + collapsible large groups + Media cross-link) ---
  const keys=n.s.filter(k=>S[k]).sort((a,b)=>ORDER.indexOf(kind(a))-ORDER.indexOf(kind(b)));
  let rH='';
  if(keys.length){
    if(keys.length>=12)rH+=`<input type="search" id="psrc-q" class="psrc-q" placeholder="${tr(`Filter ${keys.length} sources…`,`Filtrar ${keys.length} fuentes…`)}" aria-label="${tr('Filter sources','Filtrar fuentes')}">`;
    if(hasMediaTab&&photoMedCnt>=4)rH+=`<button type="button" class="psrc-banner" data-pt="media" data-pmf="photo"><span>${tr(`${photoMedCnt} family photographs also cited`,`${photoMedCnt} fotografías familiares también citadas`)}</span><span>${tr('Browse in Media','Ver en Medios')} &rarr;</span></button>`;
    rH+=`<div class="sm mut">${tr('Tap any card with &#8599; to open the source.','Toca cualquier tarjeta con &#8599; para abrir la fuente.')}</div>`;
    rH+=ORDER.map((g,gi)=>{
      const l=keys.filter(k=>kind(k)===g);if(!l.length)return '';
      const big=l.length>6;
      const items=l.map((k,ix)=>`<div class="psrc-it" data-srcgi="${gi}" data-srct="${esc(fold(S[k].t))}"${big&&ix>=4?' hidden data-srcx="1"':''}>${srcItem(k)}${origDateHtml(S[k].od)}</div>`).join('');
      return `<div class="psrc-grp" data-srcgbox="${gi}"><div class="psrc-ghd"><small>${esc(kindLbl(g))} (${l.length})</small>${big?`<button type="button" data-srcg="${gi}" data-srccnt="${l.length}" aria-expanded="false"><span>${tr(`Show all ${l.length}`,`Ver los ${l.length}`)}</span>${PCHEV}</button>`:''}</div><div class="src-list">${items}</div></div>`;
    }).join('');
  }else{
    rH=`<p class="mut">${tr('No sources listed yet.','Aún no hay fuentes registradas.')}</p>`;
  }

  // --- Adaptive Tab Bar ---
  const tabs=[['overview',tr('Overview','Resumen'),null]];
  if(hasLifeTab)tabs.push(['life',tr('Life','Vida'),showLife?lifeRows.length:(sortedCr.length+sortedEd.length+(n.nw?n.nw.length:0))]);
  if(hasMediaTab)tabs.push(['media',tr('Media','Medios'),curMed.length]);
  tabs.push(['family',tr('Family','Familia'),famCnt]);
  if(keys.length||initPt==='sources')tabs.push(['sources',tr('Sources','Fuentes'),keys.length]);

  const normPt=initPt==='story'?'overview':initPt;
  const hasOverview=Boolean(oH);
  const defTab=(normPt&&tabs.some(x=>x[0]===normPt))?normPt:(hasOverview?'overview':'family');
  h+=`<div class="ptabs" role="tablist">`+tabs.map(([k,lbl,cnt])=>`<button role="tab" data-pt="${k}" class="${defTab===k?'on':''}">${lbl}${cnt!==null?`<b>${cnt}</b>`:''}</button>`).join('')+`</div>`;
  h+=`<div class="ptab" data-pane="overview"${defTab==='overview'?'':' hidden'}>${oH||`<p class="mut">${tr('No overview notes yet.','Aún no hay notas de resumen.')}</p>`}</div>`;
  if(hasLifeTab)h+=`<div class="ptab" data-pane="life"${defTab==='life'?'':' hidden'}>${lH}</div>`;
  if(hasMediaTab)h+=`<div class="ptab" data-pane="media"${defTab==='media'?'':' hidden'}>${mH}</div>`;
  h+=`<div class="ptab" data-pane="family"${defTab==='family'?'':' hidden'}>${fH}</div>`;
  if(keys.length||initPt==='sources')h+=`<div class="ptab" data-pane="sources"${defTab==='sources'?'':' hidden'}>${rH}</div>`;

  const wasOpen=el.classList.contains('on');
  el.innerHTML=`<div${wasOpen?' class="panel-inner"':''}>${h}</div>`;el.classList.add('on');el.scrollTop=0;el.setAttribute('aria-label',tr('Details for ','Detalles de ')+n.n);
  requestAnimationFrame(()=>el.querySelectorAll('.pseg-wrap .pill').forEach(pl=>syncSlider(pl,true)));
  const sq=el.querySelector('#psrc-q');
  if(sq){
    sq.addEventListener('input',()=>{
      const q=fold(sq.value.trim());
      el.querySelectorAll('.psrc-grp').forEach(grp=>{
        let vis=0;
        grp.querySelectorAll('.psrc-it').forEach(it=>{
          const m=!q||(it.dataset.srct||'').includes(q);
          const collapsed=!q&&it.dataset.srcx==='1'&&grp.dataset.open!=='1';
          it.hidden=!m||collapsed;
          if(!it.hidden)vis++;
        });
        grp.hidden=Boolean(q&&!vis);
        const btn=grp.querySelector('[data-srcg]');if(btn)btn.hidden=Boolean(q);
      });
    });
  }
  mark()}
function petChip(pt){
  const av=pt.img?`<img class="ava-xs" src="${esc(th(pt.img))}" alt="" loading="lazy" decoding="async">`:`<span class="ava-xs pet-sp-ico" aria-hidden="true">${petIco(pt.sp)}</span>`;
  return `<button type="button" class="chip pp-chip" data-pet="${esc(pt.id)}">${av}<span>${esc(pt.n)}</span></button>`;
}
function petRow(pt,isFirst=false){
  const br=lang==='es'?(pt.br_es||pt.br||petSpLbl(pt.sp)):(pt.br||petSpLbl(pt.sp));
  const lf=petLife(pt);
  const owners=(pt.ow||[]).filter(oid=>N[oid]&&!N[oid].u13).slice(0,2).map(oid=>first(oid)).join(' & ');
  const sub=[br,owners].filter(Boolean).join(' · ');
  const right=[petIco(pt.sp),lf||petSpLbl(pt.sp)].filter(Boolean).join(' ');
  const av=pt.img?`<img class="ava-sm" src="${esc(th(pt.img))}" alt="" decoding="async">`:`<span class="ava-sm pet-sp-ico" aria-hidden="true">${petIco(pt.sp)}</span>`;
  return `<button type="button" class="pp pp-row per${isFirst?' hi':''}" data-pet="${esc(pt.id)}">${av}<span class="pp-n"><span class="pp-nm">${esc(pt.n)}</span>${sub?`<small>${esc(sub)}</small>`:''}</span><span class="pp-m">${esc(right)}</span></button>`;
}
function petPanel(pid,initPt){
  const pt=PET_BY_ID[pid];if(!pt)return;
  const el=$('panel');sel=null;activePet=pid;activePlace=null;activeFlist=null;activeGap=null;
  if($('tip'))$('tip').hidden=true;
  curMed=(pt.med||[]).map(m=>({...m,i:null}));
  const avaEl=pt.img
    ?(curMed.length?`<img class="ava pet-ava" src="${esc(th(pt.img))}" alt="${esc(pt.n)}" data-lb="p:0" decoding="async">`:`<img class="ava pet-ava" src="${esc(th(pt.img))}" alt="${esc(pt.n)}" decoding="async">`)
    :`<span class="ava pet-ava pet-sp-ico" aria-hidden="true">${petIco(pt.sp)}</span>`;
  const spLbl=petSpLbl(pt.sp);
  const br=lang==='es'?(pt.br_es||pt.br||''):(pt.br||'');
  const co=lang==='es'?(pt.co_es||pt.co||''):(pt.co||'');
  const sx=pt.x==='m'?tr('Male','Macho'):pt.x==='f'?tr('Female','Hembra'):'';
  const subParts=[br||spLbl,co,sx].filter(Boolean);
  const lf=petLife(pt);
  const akaHdr=(pt.on&&pt.on.length)?`<button type="button" class="paka-btn" data-ptog="aka" aria-expanded="false"><span>${tr('Also known as','También conocido como')} <strong>${esc(pt.on[0])}</strong>${pt.on.length>1?` +${pt.on.length-1}`:''}</span>${PCHEV}</button>`:'';
  const akaBox=(pt.on&&pt.on.length)?`<div class="paka-box" data-ptog-box="aka" hidden>`+pt.on.map(o=>`<div><strong>${esc(o)}</strong></div>`).join('')+'</div>':'';
  let h=`<div class="bar"><button class="ib" id="bk" aria-label="${tr('Back','Atrás')}">&larr;</button><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${esc(pt.n)}</span>${lf?`<span class="bar-s">${esc(lf)}</span>`:''}</button><button class="ib cp" data-copy-pet="${esc(pt.id)}" aria-label="${tr('Copy link','Copiar enlace')}" title="${tr('Copy link','Copiar enlace')}">${LINK_ICO}</button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>
  <div class="ph">${avaEl}<div><h2>${esc(pt.n)}</h2><div class="mut">${esc(subParts.join(' · '))}${lf?`<br>${esc(lf)}`:''}</div>${akaHdr}</div></div>${akaBox}`;
  const vitals=[];
  if(pt.b)vitals.push(`<div class="pvital"><small>${tr('Born','Nac.')}</small><span>${esc(fmtLocDate(pt.b))}</span></div>`);
  if(pt.ad)vitals.push(`<div class="pvital"><small>${tr('Adopted','Adopt.')}</small><span>${esc(fmtLocDate(pt.ad))}</span></div>`);
  if(pt.d)vitals.push(`<div class="pvital"><small>${tr('Passed','Fall.')}</small><span>${esc(fmtLocDate(pt.d))}</span></div>`);
  if(pt.pl)vitals.push(`<div class="pvital"><small>${tr('Home','Hogar')}</small><span>${esc(pt.pl)}</span></div>`);
  if(vitals.length)h+=`<div class="pvitals">${vitals.join('')}</div>`;
  const owners=(pt.ow||[]).filter(oid=>N[oid]&&!N[oid].u13);
  const acts=[];
  if(owners.length)acts.push(`<button class="act" data-go="${esc(owners[0])}">${tr(`View ${esc(first(owners[0]))}`,`Ver a ${esc(first(owners[0]))}`)}</button>`);
  if(askEnabled)acts.push(`<button class="act" data-ask-pet="${esc(pt.id)}">${TORY_ICO}<span>${tr(`Ask ${esc(askName())}`,`Preguntar a ${esc(askName())}`)}</span></button>`);
  if(acts.length)h+=`<div class="row acts">${acts.join('')}</div>`;

  // --- Tab 1: Overview (matches Person Drawer structure) ---
  let oH='';
  if(owners.length){
    oH+=`<div class="pov-card"><div class="pfam-hd"><small>${tr('Family','Familia')}</small><button type="button" data-pt="family">${tr('All family','Toda la familia')} &rarr;</button></div><div class="pfam-row"><small>${owners.length===1?tr('Owner','Dueño/a'):tr('Household','Hogar')}</small><div class="pfam-chips">`+owners.map(oid=>ppChip(oid,{label:esc(shortName(oid))})).join('')+'</div></div></div>';
  }
  const sum=lang==='es'?(pt.sum_es||pt.sum||''):(pt.sum||'');
  const pNotes=lang==='es'&&pt.no_es&&pt.no_es.length?pt.no_es:(pt.no||[]);
  const allNotes=[...(sum?[sum]:[]),...pNotes];
  if(allNotes.length){
    let leadEnd=1,leadChars=allNotes[0].length;
    while(leadEnd<allNotes.length&&leadChars<280&&leadEnd<3){leadChars+=allNotes[leadEnd].length;leadEnd++}
    oH+=`<h3>${tr('What we know','Lo que sabemos')}</h3>`+allNotes.slice(0,leadEnd).map(t=>`<p dir="auto">${fmtNote(t)}</p>`).join('');
    if(allNotes.length>leadEnd){
      const rem=allNotes.length-leadEnd;
      oH+=`<button type="button" class="pnotes-tog" data-ptog="notes" aria-expanded="false"><span>${tr(`More notes (+${rem})`,`Más notas (+${rem})`)}</span>${PCHEV}</button><div class="pnotes-more" data-ptog-box="notes" hidden>`+allNotes.slice(leadEnd).map(t=>`<p dir="auto">${fmtNote(t)}</p>`).join('')+'</div>';
    }
  }
  const traits=lang==='es'&&pt.tr_es&&pt.tr_es.length?pt.tr_es:(pt.tr||[]);
  if(traits.length){
    oH+=`<h3>${tr('Traits &amp; habits','Rasgos y costumbres')}</h3><div class="ltags">`+traits.map(t=>`<span class="ltag">${esc(t)}</span>`).join('')+'</div>';
  }
  if(pt.ped){
    const pedRows=[];
    if(pt.ped.sire)pedRows.push(`<span class="ltag"><small>${tr('Sire','Padre')}</small> ${esc(pt.ped.sire)}</span>`);
    if(pt.ped.dam)pedRows.push(`<span class="ltag"><small>${tr('Dam','Madre')}</small> ${esc(pt.ped.dam)}</span>`);
    if(pt.ped.kennel)pedRows.push(`<span class="ltag"><small>${tr('Breeder','Criador')}</small> ${esc(pt.ped.kennel)}</span>`);
    if(pt.ped.registry)pedRows.push(`<span class="ltag"><small>${tr('Registry','Registro')}</small> ${esc(pt.ped.registry)}</span>`);
    if(pedRows.length)oH+=`<h3>${tr('Pedigree','Pedigrí')}</h3><div class="ltags">${pedRows.join('')}</div>`;
  }
  const hasMediaTab=curMed.length>0;
  if(curMed.length){
    const prevMed=curMed.length>6?curMed.slice(0,6):curMed;
    oH+=`<div class="psec-hd"><h3>${tr('Media','Medios')} (${curMed.length})</h3><button type="button" data-pt="media">${curMed.length>6?tr(`Browse all ${curMed.length}`,`Ver los ${curMed.length}`):tr('Open Media','Ver Medios')} &rarr;</button></div><div class="mstrip">`+prevMed.map((m,idx)=>{const mt=medTitle(m.t,m.te);return `<button class="mcard" data-lb="p:${idx}"><img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`}).join('')+'</div>';
  }

  // --- Tab 2: Media (whenever any media exists) ---
  let mH='';
  if(hasMediaTab){
    mH=`<div class="pmed-grid">`+curMed.map((m,idx)=>{const mt=medTitle(m.t,m.te);return `<button class="mcard" data-lb="p:${idx}"><img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`}).join('')+'</div>';
  }

  // --- Tab 3: Family (uses native per() rows) ---
  let fH=owners.length?`<h3>${tr('Household &amp; owners','Hogar y dueños')} (${owners.length})</h3>`+owners.map(oid=>per(oid)).join(''):`<p class="mut">${tr('No owners listed yet.','Aún no hay dueños registrados.')}</p>`;

  // --- Tab 4: Sources (uses native srcItem() cards) ---
  const pSrcs=(pt.s||[]).filter(k=>S[k]);
  const rH=pSrcs.length?`<div class="src-list">`+pSrcs.map(k=>`<div class="psrc-it">${srcItem(k)}</div>`).join('')+'</div>':`<p class="mut">${tr('No sources listed yet.','Aún no hay fuentes registradas.')}</p>`;

  const tabs=[['overview',tr('Overview','Resumen'),null]];
  if(hasMediaTab)tabs.push(['media',tr('Media','Medios'),curMed.length]);
  if(owners.length)tabs.push(['family',tr('Family','Familia'),owners.length]);
  if(pSrcs.length)tabs.push(['sources',tr('Sources','Fuentes'),pSrcs.length]);
  const defTab=(initPt&&tabs.some(x=>x[0]===initPt))?initPt:'overview';

  h+=`<div class="ptabs" role="tablist">`+tabs.map(([k,lbl,cnt])=>`<button role="tab" data-pt="${k}" class="${defTab===k?'on':''}">${lbl}${cnt!==null?`<b>${cnt}</b>`:''}</button>`).join('')+`</div>`;
  h+=`<div class="ptab" data-pane="overview"${defTab==='overview'?'':' hidden'}>${oH}</div>`;
  if(hasMediaTab)h+=`<div class="ptab" data-pane="media"${defTab==='media'?'':' hidden'}>${mH}</div>`;
  if(owners.length)h+=`<div class="ptab" data-pane="family"${defTab==='family'?'':' hidden'}>${fH}</div>`;
  if(pSrcs.length)h+=`<div class="ptab" data-pane="sources"${defTab==='sources'?'':' hidden'}>${rH}</div>`;

  const wasOpen=el.classList.contains('on');
  el.innerHTML=`<div${wasOpen?' class="panel-inner"':''}>${h}</div>`;
  el.classList.add('on');el.scrollTop=0;
  el.setAttribute('aria-label',tr('Details for ','Detalles de ')+pt.n);
  mark();
}
const mark=()=>{if(view==='tree')schedPlace()};

/* ---------- records & photo gallery ---------- */
let rmode='gal',gkind='all',curGal=[],galLim=60,srcWho=null,galLine=null;
function records(){if(!srcWho){srcWho={};ids.forEach(i=>N[i].s.forEach(k=>S[k]&&(srcWho[k]=srcWho[k]||[]).push(i)));Object.values(srcWho).forEach(arr=>arr.sort(byBirthId))}
  const who=srcWho,srcCount=Object.keys(who).length;galLim=60;
  const lineSet=galLine&&N[galLine]?(anc[galLine]||(anc[galLine]=up(galLine))):null;
  const baseGal=lineSet?GAL.filter(x=>x.i&&lineSet.has(x.i)):GAL;
  const curVal=rmode==='src'?'src:all':'gal:'+gkind;
  const body=mountOvSeg('records');
  body.innerHTML=`<div class="ov-hero"><h2 style="font-size:30px">${rmode==='gal'?tr('Photos &amp; Historical Scans','Fotos y documentos históricos'):tr('Cited Sources','Fuentes citadas')}</h2>
  <p class="mut">${rmode==='gal'?tr('Original birth certificates, parish baptisms, marriage records, and family photographs. Tap any image to zoom in.','Partidas de nacimiento, bautismos parroquiales, actas de matrimonio y fotografías familiares. Toca cualquier imagen para ampliarla.'):tr('Every source in the tree and who it supports. Links open the original site.','Cada fuente en el árbol y a quién respalda. Los enlaces abren el sitio original.')}</p></div>
  ${rmode==='gal'&&lineSet?`<div class="row" style="margin:0 0 10px"><button class="act on" id="gal-clr">${tr(`Filtered: ${esc(first(galLine))}'s line (${baseGal.length})`,`Filtro: línea de ${esc(first(galLine))} (${baseGal.length})`)} &times;</button></div>`:''}
  <div class="ov-fbar"><div class="fwrap"><input id="rq" placeholder="${rmode==='gal'?tr('Filter photos & scans by name, year or document type','Filtrar fotos y documentos por nombre, año o tipo'):tr('Filter sources by person, place or title','Filtrar fuentes por persona, lugar o título')}"><button class="fclr" id="rqx" hidden aria-label="${tr('Clear filter','Limpiar filtro')}">&times;</button></div><select id="rec-sel" class="ov-sel" aria-label="${tr('Filter records','Filtrar registros')}"><option value="gal:all"${curVal==='gal:all'?' selected':''}>${tr('All Photos & Scans','Todas las fotos y actas')} (${baseGal.length.toLocaleString()})</option><option value="gal:photo"${curVal==='gal:photo'?' selected':''}>${tr('Family Photos','Fotos familiares')} (${baseGal.filter(x=>x.k==='photo').length.toLocaleString()})</option><option value="gal:doc"${curVal==='gal:doc'?' selected':''}>${tr('Certificates & Records','Actas y registros')} (${baseGal.filter(x=>x.k==='doc').length.toLocaleString()})</option><option value="gal:headstone"${curVal==='gal:headstone'?' selected':''}>${tr('Headstones','Lápidas')} (${baseGal.filter(x=>x.k==='headstone').length.toLocaleString()})</option><option value="src:all"${curVal==='src:all'?' selected':''}>${tr('Cited Sources','Fuentes citadas')} (${srcCount.toLocaleString()})</option></select></div><div class="sm mut" id="rcnt" style="margin:6px 0 8px"></div><div id="rlist"></div>`;
  const renderGal=()=>{
    const kLbl=k=>k==='photo'?tr('Photo','Foto'):k==='headstone'?tr('Headstone','Lápida'):tr('Scan','Doc.');
    const slice=curGal.slice(0,galLim);
    $('rcnt').textContent=tr(`Showing ${slice.length} of ${curGal.length} items`,`Mostrando ${slice.length} de ${curGal.length} elementos`);
    $('rlist').innerHTML=slice.length?`<div class="ggrid">`+slice.map((x,idx)=>{const xt=medTitle(x.t,x.te);return `<button class="gcard${idx<20?' stagger':''}" style="${idx<20?`--d:${idx*22}ms`:''}" data-lb="g:${idx}"><span class="gc-tag${x.k==='photo'?' photo':''}">${kLbl(x.k)}</span><img src="${esc(th(x.u))}" alt="${esc(xt)}" loading="lazy" decoding="async"><div class="gc-b"><div class="gc-t">${esc(xt)}</div><div class="gc-m">${x.i&&N[x.i]?esc(dispName(x.i)):(x.k==='photo'?tr('Family photo','Foto familiar'):x.k==='headstone'?tr('Headstone','Lápida'):tr('Historical scan','Documento histórico'))}</div></div></button>`}).join('')+'</div>'+(curGal.length>galLim?`<div class="row" style="justify-content:center;margin-top:16px"><button class="act" id="galmore">${tr(`Show more (${curGal.length-galLim} remaining)`,`Mostrar más (quedan ${curGal.length-galLim})`)}</button></div>`:''):`<p class="mut">${tr('No photos or scans match that filter.','Ninguna foto o documento coincide con ese filtro.')}</p>`;
    const gm=$('galmore');if(gm)gm.onclick=()=>{galLim+=60;renderGal()};
  };
  const draw=()=>{const raw=$('rq').value,v=fold(raw.trim());$('rqx').hidden=!raw;galLim=60;
    if(rmode==='gal'){
      curGal=baseGal.filter(x=>{
        if(gkind!=='all'&&x.k!==gkind)return false;
        if(!v)return true;
        if(!x._f)x._f=fold(x.t+' '+(x.te||'')+' '+medTitle(x.t,x.te)+' '+(x.i&&N[x.i]?N[x.i].n+' '+N[x.i].bp:''));
        return x._f.includes(v);
      });
      renderGal();return;
    }
    const storyBySrc=new Map();
    if(STORY&&STORY.chapters){
      for(const ch of STORY.chapters){
        for(const sid of ch.sources||[]){if(!storyBySrc.has(sid))storyBySrc.set(sid,ch)}
      }
    }
    let tot=0;
    const html=ORDER.map(g=>{let l=Object.keys(who).filter(k=>{
      if(kind(k)!==g)return false;
      if(!v)return true;
      if(!S[k]._f)S[k]._f=fold(S[k].t+' '+who[k].map(i=>N[i].n+' '+N[i].bp).join(' '));
      return S[k]._f.includes(v);
    });
      if(!l.length)return '';tot+=l.length;const cap=60;
      return `<details${g.startsWith('Public')&&!v?'':' open'}><summary>${esc(kindLbl(g))} <span class="mut">${l.length}</span></summary>`+l.slice(0,cap).map(k=>{const chHit=storyBySrc.get(k);const chChip=chHit?`<button type="button" class="chip" style="border-color:color-mix(in srgb,var(--ac) 45%,var(--line));color:var(--ac)" data-stch="${esc(chHit.id)}">${tr('Story','Historia')}: ${esc(locTxt(chHit.title))} &rarr;</button>`:'';return `<div class="rec">${link(k)}<div>${who[k].slice(0,12).map(i=>ppChip(i)).join('')}${chChip}</div></div>`}).join('')+(l.length>cap?`<p class="mut">${tr(`${l.length-cap} more. Type a name to narrow.`,`${l.length-cap} más. Escribe un nombre para filtrar.`)}</p>`:'')+'</details>'}).join('');
    $('rcnt').textContent=`${tot} ${lang==='es'?(tot===1?'fuente':'fuentes'):(tot===1?'source':'sources')}`;
    $('rlist').innerHTML=html||`<p class="mut">${tr('Nothing matches.','Sin resultados.')}</p>`};
  let rqt;
  $('rec-sel').onchange=e=>{const [m,k]=e.target.value.split(':');rmode=m;if(m==='gal')gkind=k;records();syncUrl()};
  $('rq').oninput=()=>{clearTimeout(rqt);rqt=setTimeout(draw,80)};$('rqx').onclick=()=>{$('rq').value='';draw();$('rq').focus()};draw()}

/* ---------- timeline ---------- */
let tmode='anc',tkind='all',tdir='asc',tlEv=[],tlLim=120,tlLine=null,tlMaxYr=null,tlConfOnly=false;
try{const sd=localStorage.getItem('ft_tdir');if(sd==='asc'||sd==='desc')tdir=sd}catch{}
const documented=i=>!N[i].pub;
