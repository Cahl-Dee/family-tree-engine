const D=__DATA__,N=D.N,S=D.S,GAL=D.G||[],TH=new Set(D.TH||[]),C=D.C||{},ANNOT=D.A||{},STORY=D.ST||null,RQ=D.RQ||{},PL=D.PL||{},OVS=D.OV||[],PETS=D.PE||[],$=id=>document.getElementById(id),ids=Object.keys(N);
const PET_BY_ID=Object.fromEntries(PETS.map(p=>[p.id,p]));
const PETS_BY_OWNER={};
for(const _p of PETS){for(const _oid of (_p.ow||[])){(PETS_BY_OWNER[_oid]=PETS_BY_OWNER[_oid]||[]).push(_p)}}
const PET_SP={
  dog:['🐕','Dog','Perro','Dogs','Perros'],
  cat:['🐈','Cat','Gato','Cats','Gatos'],
  horse:['🐎','Horse','Caballo','Horses','Caballos'],
  bird:['🐦','Bird','Ave','Birds','Aves'],
  rabbit:['🐇','Rabbit','Conejo','Rabbits','Conejos'],
  fish:['🐠','Fish','Pez','Fish','Peces'],
  turtle:['🐢','Turtle','Tortuga','Turtles','Tortugas'],
  other:['🐾','Pet','Mascota','Pets','Mascotas']
};
const petIco=sp=>(PET_SP[sp]||PET_SP.other)[0];
const petSpLbl=(sp,plural=false)=>{const e=PET_SP[sp]||PET_SP.other;return tr(plural?e[3]:e[1],plural?e[4]:e[2])};
const petLife=p=>{
  const yr=s=>{const m=String(s||'').match(/\b(\d{4}s?)\b/);return m?m[1]:''};
  const b=yr(p.b)||yr(p.ad),d=yr(p.d);
  if(b&&d)return `${b}–${d}`;
  if(b)return `${b}–`;
  if(d)return `–${d}`;
  return '';
};
function initWipeSlider(frame,line,opts={}){
  if(!frame||!line||line._wipeBound)return;
  line._wipeBound=true;
  let pct=Math.max(0,Math.min(100,Number(opts.start??50)));
  const apply=(v,notify=true)=>{
    pct=Math.max(0,Math.min(100,Math.round(v*10)/10));
    frame.style.setProperty('--wipe',pct+'%');
    line.style.left=pct+'%';
    line.setAttribute('aria-valuenow',String(Math.round(pct)));
    if(opts.label)line.setAttribute('aria-valuetext',`${Math.round(pct)}%`);
    if(notify&&opts.onChange)opts.onChange(pct);
  };
  apply(pct,false);
  const fromEvent=e=>{
    const r=frame.getBoundingClientRect();
    if(!r.width)return;
    apply(((e.clientX-r.left)/r.width)*100);
  };
  const onDown=e=>{
    e.preventDefault();e.stopPropagation();
    line.setPointerCapture?.(e.pointerId);
    line.classList.add('dragging');
    fromEvent(e);
  };
  const onMove=e=>{if(!line.classList.contains('dragging'))return;e.preventDefault();e.stopPropagation();fromEvent(e)};
  const onUp=e=>{if(!line.classList.contains('dragging'))return;e.stopPropagation();line.classList.remove('dragging');line.releasePointerCapture?.(e.pointerId)};
  line.addEventListener('pointerdown',onDown);
  line.addEventListener('pointermove',onMove);
  line.addEventListener('pointerup',onUp);
  line.addEventListener('pointercancel',onUp);
  if(opts.clickFrame){
    frame.addEventListener('pointerdown',e=>{
      if(e.target.closest('.wipe-line'))return;
      e.preventDefault();e.stopPropagation();
      line.setPointerCapture?.(e.pointerId);
      line.classList.add('dragging');
      fromEvent(e);
    });
  }
  line.addEventListener('keydown',e=>{
    const step=e.shiftKey?1:5;
    if(e.key==='ArrowLeft'){e.preventDefault();e.stopPropagation();apply(pct-step)}
    else if(e.key==='ArrowRight'){e.preventDefault();e.stopPropagation();apply(pct+step)}
    else if(e.key==='PageDown'){e.preventDefault();e.stopPropagation();apply(pct-15)}
    else if(e.key==='PageUp'){e.preventDefault();e.stopPropagation();apply(pct+15)}
    else if(e.key==='Home'){e.preventDefault();e.stopPropagation();apply(0)}
    else if(e.key==='End'){e.preventDefault();e.stopPropagation();apply(100)}
  });
  line._setWipe=v=>apply(v,false);
  return {set:v=>apply(v,false),get:()=>pct};
}
for(let _k=0;_k<ids.length;_k++){const _n=N[ids[_k]];if(!_n.pa)_n.pa=[];if(!_n.sp)_n.sp=[];if(!_n.no)_n.no=[];if(!_n.s)_n.s=[];if(_n.bp===undefined)_n.bp='';if(_n.bt===undefined)_n.bt='';if(_n.dt===undefined)_n.dt='';if(_n.bd===undefined)_n.bd='';if(_n.dd===undefined)_n.dd='';if(_n.bur===undefined)_n.bur='';if(_n.pl===undefined)_n.pl=null;if(_n.ll===undefined)_n.ll=null;if(_n.b===undefined)_n.b=null;if(_n.d===undefined)_n.d=null}
for(const _sk in S){if(S[_sk].u===undefined)S[_sk].u=''}
const th=u=>TH.has(u)?'thumbs/'+u.replace(/\.[^.]+$/i,'.jpg'):u;
const safeHref=u=>/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(String(u||''))&&!String(u||'').includes('..')?String(u):'';
const TORY_ICO='<svg class="ico ask-book-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 5.5A2.5 2.5 0 0 1 4.5 3H11v16H4.5A2.5 2.5 0 0 0 2 21V5.5Z"/><path d="M22 5.5A2.5 2.5 0 0 0 19.5 3H13v16h6.5a2.5 2.5 0 0 1 2.5 2V5.5Z"/><path d="M16 3v6l2-1.2L20 9V3"/></svg>';
const COPY_ICO='<svg class="ico" style="width:13px;height:13px" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
const askName=()=>C.askName||'Tory';
let askEnabled=false;
async function copyPlainText(text){
  const str=String(text||'');
  if(!str)return false;
  if(navigator.clipboard&&navigator.clipboard.writeText){
    try{await navigator.clipboard.writeText(str);return true}catch{}
  }
  try{
    const ta=document.createElement('textarea');
    ta.value=str;
    ta.setAttribute('readonly','');
    ta.style.cssText='position:fixed;left:-9999px;top:0;opacity:0';
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0,str.length);
    const ok=document.execCommand('copy');
    ta.remove();
    return Boolean(ok);
  }catch{return false}
}
const REDUCED=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
const easeOut=t=>1-Math.pow(1-t,3);
const _pillPos=new Map();
function _pillKey(pill){
  if(pill.dataset.pk)return pill.dataset.pk;
  if(pill.id)return '#'+pill.id;
  return [...pill.querySelectorAll('button')].map(b=>Object.keys(b.dataset)[0]||b.id||'').join('|');
}
function syncSlider(pill,instant){
  if(!pill)return;
  const on=pill.querySelector('button.on');
  let bg=pill.querySelector('.pill-bg');
  if(!on){if(bg)bg.style.opacity='0';return}
  const nx=on.offsetLeft,nw=on.offsetWidth;
  if(!nw)return;
  pill.classList.add('has-slider');
  const rows=pill.classList.contains('wraps'); // the highlight also has to follow the row
  const fresh=!bg||!pill._slInit;
  if(!bg){bg=document.createElement('span');bg.className='pill-bg';bg.setAttribute('aria-hidden','true');pill.prepend(bg)}
  if(rows){bg.style.top=on.offsetTop+'px';bg.style.height=on.offsetHeight+'px'}
  const key=_pillKey(pill),prev=key?_pillPos.get(key):null;
  if(!instant&&!REDUCED()&&fresh&&prev&&prev.w>0&&(prev.x!==nx||prev.w!==nw)){
    pill.classList.add('no-anim');
    bg.style.width=prev.w+'px';
    bg.style.transform=`translateX(${prev.x}px)`;
    bg.style.opacity='1';
    void bg.offsetWidth;
    pill._slInit=true;
    pill.classList.remove('no-anim');
    bg.style.width=nw+'px';
    bg.style.transform=`translateX(${nx}px)`;
  }else{
    const snap=instant||REDUCED()||fresh;
    if(snap)pill.classList.add('no-anim');
    bg.style.width=nw+'px';
    bg.style.transform=`translateX(${nx}px)`;
    bg.style.opacity='1';
    if(snap){void bg.offsetWidth;pill.classList.remove('no-anim');pill._slInit=true}
  }
  if(key)_pillPos.set(key,{x:nx,w:nw});
}
function syncAllSliders(instant){document.querySelectorAll('.pill.has-slider').forEach(p=>syncSlider(p,instant))}
function animCount(el,target,dur=520){
  if(!el)return;
  if(REDUCED()||!target){el.textContent=target.toLocaleString();return}
  const t0=performance.now();
  const step=now=>{const p=Math.min(1,(now-t0)/dur);el.textContent=Math.round(target*easeOut(p)).toLocaleString();if(p<1)requestAnimationFrame(step)};
  requestAnimationFrame(step);
}
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MD_LINK=/\[([^\]]+)\]\(((?:https?:\/\/|documents\/|ancestry\/media\/)(?:[^\s()]+|\([^\s()]*\))+)\)/g;
function fmtNote(s){const raw=String(s??'');let out='',last=0,m;MD_LINK.lastIndex=0;while((m=MD_LINK.exec(raw))){out+=esc(raw.slice(last,m.index))+`<a class="nlink" href="${esc(m[2])}" target="_blank" rel="noopener noreferrer">${esc(m[1])} &#8599;</a>`;last=MD_LINK.lastIndex}return out+esc(raw.slice(last))}
function fmtPlain(s){return esc(String(s??'').replace(MD_LINK,(_,lbl)=>lbl))}
const fold=s=>String(s||'').replace(/[łŁ]/g,'l').replace(/[ßẞ]/g,'ss').replace(/[đĐðÐ]/g,'d').replace(/[øØ]/g,'o').replace(/[æÆ]/g,'ae').replace(/[þÞ]/g,'th').replace(/ı/g,'i').replace(/[\u0591-\u05c7\u064b-\u065f\u0670\u02bb\u02bc]/g,'').replace(/[أإآ]/g,'ا').replace(/ی/g,'ي').replace(/ک/g,'ك').normalize('NFD').replace(/[\u0300-\u036f]/g,'').normalize('NFC').toLowerCase().replace(/ς/g,'σ');
const HAS_ES=Boolean(C.es);
/* Locale registry: English and Spanish are written inline as tr(en,es). Other languages come from
   locales/<code>.json, keyed by the English text; anything missing shows in English. */
const LOCALES=C.locales||{};
const LANGS=['en',...(HAS_ES?['es']:[]),...Object.keys(LOCALES)];
const HAS_LANGS=LANGS.length>1;
const LANG_NAMES={en:'English',es:'Español',...Object.fromEntries(Object.entries(LOCALES).map(([k,v])=>[k,v.name]))};
let lang='en';
if(HAS_LANGS){try{const ql=new URLSearchParams(location.search).get('lang');const sl=ql||localStorage.getItem('ft_lang');if(LANGS.includes(sl))lang=sl;else{const nav=(navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||'']).map(x=>String(x||'').slice(0,2).toLowerCase());lang=nav.find(x=>LANGS.includes(x))||'en'}}catch{}}
const tr=(en,es)=>lang==='es'?es:((LOCALES[lang]&&LOCALES[lang].ui[en])||en);
const stLbl=st=>lang!=='es'?({'public tree':'Unverified tree'}[st]||st):({confirmed:'confirmado',probable:'probable',inferred:'inferido','public tree':'árbol sin verificar',unproven:'sin confirmar'}[st]||st);
const _medCache=new Map();
const _MON_ES={january:'enero',february:'febrero',march:'marzo',april:'abril',may:'mayo',june:'junio',july:'julio',august:'agosto',september:'septiembre',october:'octubre',november:'noviembre',december:'diciembre',jan:'ene',feb:'feb',mar:'mar',apr:'abr',jun:'jun',jul:'jul',aug:'ago',sep:'sep',sept:'sep',oct:'oct',nov:'nov',dec:'dic'};
function medTitle(t,tEs){
  const raw=String(t??'');
  if(lang==='es'&&tEs)return String(tEs);
  if(lang!=='es'||!raw)return raw;
  if(_medCache.has(raw))return _medCache.get(raw);
  let s=raw
    .replace(/\s+[—–-]\s+Family portrait\b/gi,' — Retrato familiar')
    .replace(/\s+[—–-]\s+profile photo\b/gi,' — Foto de perfil')
    .replace(/\s+[—–-]\s+Wedding Group Photo\b/gi,' — Foto grupal de boda')
    .replace(/\s+[—–-]\s+Childhood Portrait\b/gi,' — Retrato de infancia')
    .replace(/\s+[—–-]\s+Studio Portrait\b/gi,' — Retrato de estudio')
    .replace(/\s+[—–-]\s+Outdoor Portrait\b/gi,' — Retrato al aire libre')
    .replace(/\s+[—–-]\s+Portrait\b/gi,' — Retrato')
    .replace(/\bVintage studio portrait\b/gi,'Retrato antiguo de estudio')
    .replace(/\bVintage portrait\b/gi,'Retrato antiguo')
    .replace(/\bVintage snapshot\b/gi,'Instantánea antigua')
    .replace(/\bHeadstone:/g,'Lápida:')
    .replace(/\[local photo\]/gi,'[foto local]')
    .replace(/\bmemorial portrait\b/gi,'retrato conmemorativo')
    .replace(/\byearbook portrait\b/gi,'retrato de anuario escolar')
    .replace(/\b(\d{4})\s+United States Federal Census\b/g,'Censo Federal de EE. UU. de $1')
    .replace(/\b(\d{4})\s+U\.S\.(?: Federal)? Census\b/g,'Censo de EE. UU. de $1')
    .replace(/\bNew York,\s*State Census,\s*(\d{4})\b/g,'Censo Estatal de Nueva York, $1')
    .replace(/\bNew York,\s*U\.S\.,\s*Arriving Passenger and Crew Lists \(including Castle Garden and Ellis Island\),\s*(\d{4}[-–]\d{4})\b/g,'Listas de pasajeros y tripulación llegados a Nueva York (incl. Castle Garden y Ellis Island), $1')
    .replace(/\bNew York Passenger Lists,\s*(\d{4}[-–]\d{4})\b/g,'Listas de pasajeros de Nueva York, $1')
    .replace(/\bNew York,\s*New York,\s*Voter List,\s*(\d{4})\b/g,'Lista electoral de la ciudad de Nueva York, $1')
    .replace(/\bNew York,\s*New York,\s*U\.S\.,\s*Marriage License Indexes,\s*(\d{4}[-–]\d{4})\b/g,'Índices de licencias de matrimonio de la ciudad de Nueva York, $1')
    .replace(/\bNew York City,\s*Marriage License Indexes,\s*(\d{4}[-–]\d{4})\b/g,'Índices de licencias de matrimonio de la ciudad de Nueva York, $1')
    .replace(/\bNew Jersey,\s*U\.S\.,\s*Death Index,\s*([\d,\s\-–]+)/g,'Índice de defunciones de Nueva Jersey, EE. UU., $1')
    .replace(/\bNew York,\s*U\.S\.,\s*State and Federal Naturalization Records,\s*(\d{4}[-–]\d{4})\b/g,'Registros estatales y federales de naturalización de Nueva York, EE. UU., $1')
    .replace(/\bNew York,\s*State and Federal Naturalization Records,\s*(\d{4}[-–]\d{4})\b/g,'Registros estatales y federales de naturalización de Nueva York, $1')
    .replace(/\bNew York,\s*U\.S\.,\s*Naturalization Records,\s*(\d{4}[-–]\d{4})\b/g,'Registros de naturalización de Nueva York, EE. UU., $1')
    .replace(/\bU\.S\. City Directories,\s*(\d{4}[-–]\d{4})\b/g,'Directorios de ciudades de EE. UU., $1')
    .replace(/\bU\.S\. Marine Corps Muster Rolls,\s*(\d{4}[-–]\d{4})\b/g,'Listas de revista del Cuerpo de Marines de EE. UU., $1')
    .replace(/\bU\.S\.,?\s*(?:World War II|WWII) Draft Cards Young Men,\s*(\d{4}[-–]\d{4})\b/g,'Tarjetas de reclutamiento de la II Guerra Mundial (jóvenes), EE. UU., $1')
    .replace(/\bU\.S\.,?\s*(?:World War II|WWII) Draft Registration Cards,\s*(\d{4})\b/g,'Tarjetas de registro de reclutamiento de la II Guerra Mundial, EE. UU., $1')
    .replace(/\bWorld War I Draft Registration Cards,\s*(\d{4}[-–]\d{4})\b/g,'Tarjetas de registro de reclutamiento de la I Guerra Mundial, $1')
    .replace(/\b(?:WWII|World War II) Draft Registration Card\b/g,'Tarjeta de reclutamiento de la II Guerra Mundial')
    .replace(/\b(?:WWI|World War I) Draft Registration Card\b/g,'Tarjeta de reclutamiento de la I Guerra Mundial')
    .replace(/\bPassenger Lists?\b/g,'Lista de pasajeros')
    .replace(/\bShip Manifest\b/gi,'Manifiesto de barco')
    .replace(/\bDeclaration of Intention\b/g,'Declaración de intención')
    .replace(/\bhistorical map\b/g,'mapa histórico')
    .replace(/\bbiography & descendants\b/g,'biografía y descendientes')
    .replace(/\bMarriage License & Certificate\b/g,'Licencia y certificado de matrimonio')
    .replace(/\bMoravian Church\b/g,'Iglesia Morava')
    .replace(/\bfamily group photo\b/gi,'foto grupal familiar')
    .replace(/\bfamily oval portrait collage \(with birth dates for\b/g,'collage ovalado de retratos familiares (con fechas de nacimiento de')
    .replace(/\bportrait crop\b/gi,'recorte de retrato')
    .replace(/\bphotograph with\b/gi,'fotografía con')
    .replace(/\b(?:Autobiography|Auto Biography) of\b/g,'Autobiografía de')
    .replace(/\bnewspaper clipping\b/gi,'recorte de periódico')
    .replace(/\barchived locally\b/gi,'archivado localmente')
    .replace(/\bwedding photo\b/gi,'foto de boda')
    .replace(/\bphoto with\b/gi,'foto con')
    .replace(/\b(\d{4}) Civil Death Certificate\b/g,'Acta civil de defunción de $1')
    .replace(/\bCivil Death Certificate\b/g,'Acta civil de defunción')
    .replace(/\bNYC Death Certificate\b/g,'Acta de defunción de NYC')
    .replace(/\bNYC Marriage Certificate\b/g,'Acta de matrimonio de NYC')
    .replace(/\b(\d{4}) Birth Certificate\b/g,'Partida de nacimiento de $1')
    .replace(/\b(\d{4}) Death Certificate\b/g,'Acta de defunción de $1')
    .replace(/\b(\d{4}) Marriage Certificate\b/g,'Acta de matrimonio de $1')
    .replace(/\b(\d{4}) Birth Extract\b/g,'Extracto de nacimiento de $1')
    .replace(/\b(\d{4}) Baptism of\b/g,'Bautismo de $1 de')
    .replace(/\b(\d{4}) Marriage of\b/g,'Matrimonio de $1 de')
    .replace(/\bBirth Certificate\b|\bBirth Cert\b/g,'Partida de nacimiento')
    .replace(/\bDeath Certificate\b/g,'Acta de defunción')
    .replace(/\bMarriage Certificate\b/g,'Acta de matrimonio')
    .replace(/\bBirth [Ee]xtract of\b/g,'Extracto de nacimiento de')
    .replace(/\b[Bb]irth [Ee]xtract\b/g,'Extracto de nacimiento')
    .replace(/\bBaptism(?:al)? [Ee]xtract of\b/g,'Extracto de bautismo de')
    .replace(/\bDeath [Ee]xtract of\b/g,'Extracto de defunción de')
    .replace(/\bBurial certificate of\b/g,'Certificado de sepultura de')
    .replace(/\bGravestone scan:/g,'Foto de lápida:')
    .replace(/\((?:Headstone|Gravestone)(\s+\d+)?\)/gi,'(Lápida$1)')
    .replace(/\(Portrait\)/g,'(Retrato)')
    .replace(/\(Family Photo\)/gi,'(Foto familiar)')
    .replace(/\bobituary\b/gi,'obituario')
    .replace(/\bshared photo\b/g,'foto compartida')
    .replace(/\bCalvary Cemetery\b/g,'Cementerio Calvary')
    .replace(/\[local scan\]/g,'[copia local]')
    .replace(/—\s*local scan\b/g,'— copia local')
    .replace(/\bpacket cover for\b/g,'portada del expediente de')
    .replace(/\bsurname index\b/g,'índice de apellidos')
    .replace(/\bbaptisms of two boys named\b/g,'bautismos de dos niños llamados')
    .replace(/\bbaptisms of\b/g,'bautismos de')
    .replace(/\bbaptism of\b/g,'bautismo de')
    .replace(/\bmarriage of\b/g,'matrimonio de')
    .replace(/\bfull page with banns, witnesses & signatures\b/g,'página completa con proclamas, testigos y firmas')
    .replace(/\bwith (\d{1,2} [A-Za-z]+ \d{4}) marriage margin note to\b/g,'con nota marginal de matrimonio ($1) con')
    .replace(/\bAllegati [Ff]ile to\b/g,'Expediente de allegati con')
    .replace(/\bbirth record page (\d+)\b/g,'registro de nacimiento pág. $1')
    .replace(/\bBirth Record ([A-Za-z]+) page (\d+)\b/g,'Registro de nacimiento ($1) pág. $2')
    .replace(/\bBirth Record\b/g,'Registro de nacimiento')
    .replace(/\bAct No\./g,'Acta n.º')
    .replace(/\bAct #/g,'Acta #')
    .replace(/\bno\.\s*(\d+)/g,'n.º $1')
    .replace(/\bNo\.\s*(\d+)/g,'N.º $1')
    .replace(/\bEntry (\d+)\b/g,'Partida $1')
    .replace(/\bnaming parents\b/g,'nombrando a los padres')
    .replace(/\bnaming\b/g,'mencionando')
    .replace(/\bnames surviving children\b/g,'menciona a los hijos sobrevivientes')
    .replace(/\bleft (\d+) minor children\b/g,'dejó $1 hijos menores')
    .replace(/\bleft children\b/g,'dejó hijos')
    .replace(/\bliving children\b/g,'hijos vivos')
    .replace(/\b(\d+) children\b/g,'$1 hijos')
    .replace(/\bposthumous daughter of\b/g,'hija póstuma de')
    .replace(/\bpaternal grandfather\b/g,'abuelo paterno')
    .replace(/\bconsenting grandmother\b/g,'abuela consintiente')
    .replace(/\bfirst wife of\b/g,'primera esposa de')
    .replace(/\bwidower of\b/g,'viudo de')
    .replace(/\bwidow of\b/g,'viuda de')
    .replace(/\bhusband of\b/g,'esposo de')
    .replace(/\bwife of\b/g,'esposa de')
    .replace(/\bhusband ([A-Z])/g,'esposo $1')
    .replace(/\bwife ([A-Z])/g,'esposa $1')
    .replace(/\bson of\b/g,'hijo de')
    .replace(/\bson ([A-Z])/g,'hijo $1')
    .replace(/\b(?:daughter|dau\.) of\b/g,'hija de')
    .replace(/\bhousehold of\b/g,'hogar de')
    .replace(/\bwith sons\b/g,'con hijos')
    .replace(/\bdeclarants\b/g,'declarantes')
    .replace(/\bdeclarant\b/g,'declarante')
    .replace(/\bparents\b/g,'padres')
    .replace(/\bfather\b/g,'padre')
    .replace(/\bmother\b/g,'madre')
    .replace(/\bbrother\b/g,'hermano')
    .replace(/\bsons\b/g,'hijos')
    .replace(/\bgrandson\b/g,'nieto')
    .replace(/\bbride\b/g,'novia')
    .replace(/\bgroom\b/g,'novio')
    .replace(/\bcivil marriage\b/g,'matrimonio civil')
    .replace(/\bchurch celebration\b/g,'celebración religiosa')
    .replace(/\bchurch\b/g,'iglesia')
    .replace(/\baged (\d+)\b/g,'$1 años')
    .replace(/\bage (~?\d+y \d+m \d+d|~?\d+)\b/g,'edad $1')
    .replace(/\bb(\d{4})\b/g,'n. $1')
    .replace(/\bb\.\s*/g,'n. ')
    .replace(/\bd\.\s*/g,'f. ')
    .replace(/\(born ([^)]+)\)/g,'(nac. $1)')
    .replace(/\(formerly ([^)]+)\)/g,'(antes $1)')
    .replace(/\bborn\/bap\./g,'n./baut.')
    .replace(/\bborn in\b/g,'nacido en')
    .replace(/\bborn\b/g,'n.')
    .replace(/\bdied\b/g,'f.')
    .replace(/\bDied\b/g,'Defunción')
    .replace(/\bbap\./g,'baut.')
    .replace(/\bchristened\b/g,'bautizado en')
    .replace(/\bburied in\b/g,'sepultado en')
    .replace(/\bburied\b/g,'sepultado')
    .replace(/\bsigned\b/g,'firmado')
    .replace(/\bsailed from\b/g,'zarpó de')
    .replace(/\bon the\b/g,'en el')
    .replace(/\barrived\b/g,'llegó')
    .replace(/\bemployer\b/g,'empleador')
    .replace(/\bcontact\b/g,'contacto')
    .replace(/\bresidence\b/g,'residencia')
    .replace(/\bcarpenter\b/g,'carpintero')
    .replace(/\bundertaker\b/g,'funeraria')
    .replace(/\bfront\b/g,'anverso')
    .replace(/\bback\b/g,'reverso')
    .replace(/\bmarks,/g,'marcas,')
    .replace(/\breceipt,/g,'recibo,')
    .replace(/\bcopy note\b/g,'nota de copia')
    .replace(/\bissued\b/g,'emitido el')
    .replace(/\bsignatures\b/g,'firmas')
    .replace(/\bviewer (\d+)\b/g,'visor $1')
    .replace(/\blate ([A-Z])/g,'dif. $1')
    .replace(/\bliving ([A-Z])/g,'vivo/a $1')
    .replace(/,\s*living,/g,', vivo/a,')
    .replace(/\bmarried to\b/g,'casado/a con')
    .replace(/\bmarriage to\b/g,'matrimonio con')
    .replace(/\bMarried\b/g,'Matrimonio')
    .replace(/\bmarried\b/g,'casados')
    .replace(/\bMarriage\b/g,'Matrimonio')
    .replace(/\bBaptism\b/g,'Bautismo')
    .replace(/\bBaptized\b/g,'Bautismo')
    .replace(/\bBirth\b/g,'Nacimiento')
    .replace(/\bbirth\b/g,'nacimiento')
    .replace(/\bDeath\b/g,'Defunción')
    .replace(/\bGermany\b/g,'Alemania')
    .replace(/\bItaly\b/g,'Italia')
    .replace(/\bKingdom of Naples\b/g,'Reino de Nápoles')
    .replace(/\bNaples\b/g,'Nápoles')
    .replace(/ and /g,' y ')
    .replace(/\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\b/g,(_,d,m)=>`${d} ${_MON_ES[m.toLowerCase()]||m}`)
    .replace(/\b(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\s+(\d{1,2}|\d{4})\b/g,(_,m,n)=>`${_MON_ES[m.toLowerCase()]||m} ${n}`);
  for(const [pat,rep] of (C.medTransEs||[])){try{s=s.replace(new RegExp(pat,'g'),rep)}catch{}}
  _medCache.set(raw,s);
  return s;
}
const ROOT=(C.rootIds||[]).find(id=>N[id])||ids[0], PARTNER=N[ROOT].sp.length?N[ROOT].sp[0][0]:null;
const cleanName=i=>N[i].dn||N[i].n.replace(/\s*\(.*?\)/g,'').trim();
const dispName=i=>cleanName(i)||N[i].n;
function parenNote(i){
  const ns=N[i].ns;
  if(ns){
    const [k,v]=ns;
    if(k==='born')return tr(`Born ${v}`,`Nacida ${v}`);
    if(k==='born_m')return tr(`Born ${v}`,`Nacido ${v}`);
    if(k==='formerly')return tr(`Formerly ${v}`,`Antes: ${v}`);
    if(k==='married')return tr(`${v} (by marriage)`,`${v} (por matrimonio)`);
    if(k==='married_de')return tr(`${v} (by marriage)`,`${v} (de casada)`);
    if(k==='known')return tr(`Also known as ${v}`,`También: ${v}`);
    if(k==='also')return tr(`Also recorded as ${v}`,`También: ${v}`);
    if(k==='custom')return v;
  }
  const m=N[i].n.match(/\(([^)]+)\)/);if(!m)return '';
  const t=m[1].trim();
  if(/^(married to|wife of|the son|given name|Sr\.|Jr\.|.*'s (sister|brother|wife|husband))/i.test(t))return '';
  if(/^(born|formerly|née|nee)\b/i.test(t))return t[0].toUpperCase()+t.slice(1);
  return tr('Also: ','También: ')+t;
}
const first=i=>N[i].fn!==undefined?N[i].fn:(cleanName(i).replace(/"[^"]*"\s*/g,'').trim().split(/\s+/)[0]||N[i].n.split(' ')[0]);
const last=i=>{if(N[i].ln!==undefined)return N[i].ln;const w=cleanName(i).replace(/"[^"]*"\s*/g,'').trim().split(/\s+/);return w.length>1?w.at(-1):''};
const primaryLast=i=>N[i].ps!==undefined?N[i].ps:last(i);
const shortName=i=>{
  const f=first(i),l=last(i);
  if(!l)return f;
  if(N[i].ord==='f')return /[\u3040-\u9fff\uac00-\ud7af]/.test(f+l)?`${l}${f}`:`${l} ${f}`;
  return `${f} ${l}`;
};
const cardName=(i,maxLen=22)=>{
  const d=dispName(i);
  if(d.length<=maxLen)return d;
  const s=shortName(i);
  return s.length<d.length?s:d;
};
const cls=st=>st==='confirmed'?'confirmed':st==='probable'?'probable':st==='inferred'?'inferred':st==='public tree'?'public':'unproven';
const tag=st=>`<span class="tag ${cls(st)}">${esc(stLbl(st))}</span>`;
const MOVE_CATS={migration:['Migration','Migración'],partition_displacement:['Partition displacement','Desplazamiento por la Partición'],refuge:['Refuge','Refugio'],indenture:['Indenture','Servidumbre por contrato'],sovereignty_shift:['Border change','Cambio de soberanía']};
const catLbl=k=>MOVE_CATS[k]?tr(...MOVE_CATS[k]):k;
const PREC_LBL={region:['Region only','Solo la región'],border_shift:['Borders moved; family stayed','Cambiaron las fronteras; la familia no se movió']};
const precTag=p=>PREC_LBL[p]?`<span class="tag prec-${p}">${esc(tr(...PREC_LBL[p]))}</span>`:'';
// Per-language data fields (role_hi, summary_ta, …), falling back to the English text
const xl=(o,f)=>(lang!=='en'&&o[f+'_'+lang])||o[f]||'';
const nowHtml=v=>v?` <span class="now-name">(${tr('now','hoy')} ${esc(v)})</span>`:'';
const origDateHtml=v=>v?`<span class="orig-date" title="${esc(tr('As written in the original calendar','Según el calendario original'))}">${esc(v)}</span>`:'';
const migTag=meta=>{if(!meta)return '';let out='';
  if(meta.st==='inferred'||meta.st==='probable'){const lbl=meta.st==='inferred'?tr('Inferred','Inferido'):tr('Probable','Probable');out+=`<span class="tag ${cls(meta.st)}"${meta.ba?` title="${esc(meta.ba)}"`:''}>${esc(lbl)}</span>`}
  if(meta.cat&&meta.cat!=='migration')out+=`<span class="tag cat-${esc(meta.cat)}">${esc(catLbl(meta.cat))}</span>`;
  return out+precTag(meta.pr)};
const life=n=>n.lv?(n.bt?`${tr('born','n.')} ${n.bt}`:''):n.bt&&n.dt?`${n.bt} - ${n.dt}`:n.bt?`${tr('born','n.')} ${n.bt}`:n.dt?`${tr('died','f.')} ${n.dt}`:'';
const _MON_NUM={jan:1,january:1,ene:1,enero:1,janvier:1,januar:1,gennaio:1,stycznia:1,januari:1,januarie:1,'január':1,ledna:1,janeiro:1,январь:1,января:1,січня:1,'ינואר':1,'มกราคม':1,feb:2,february:2,febrero:2,'février':2,fevrier:2,februar:2,febbraio:2,lutego:2,februari:2,februarie:2,'február':2,'února':2,fevereiro:2,февраль:2,февраля:2,лютого:2,'פברואר':2,'กุมภาพันธ์':2,mar:3,march:3,marzo:3,mars:3,'märz':3,marz:3,marca:3,maart:3,'március':3,'března':3,'março':3,marco:3,maret:3,mac:3,март:3,марта:3,березня:3,'מרץ':3,'מרס':3,'มีนาคม':3,apr:4,april:4,abr:4,abril:4,avril:4,aprile:4,kwietnia:4,'április':4,dubna:4,апрель:4,апреля:4,квітня:4,'אפריל':4,'เมษายน':4,may:5,mayo:5,mai:5,maggio:5,maja:5,mei:5,'május':5,'května':5,maio:5,май:5,мая:5,травня:5,'מאי':5,'พฤษภาคม':5,jun:6,june:6,junio:6,juin:6,juni:6,junie:6,giugno:6,czerwca:6,'június':6,'června':6,junho:6,июнь:6,июня:6,червня:6,'יוני':6,'มิถุนายน':6,jul:7,july:7,julio:7,juillet:7,juli:7,julie:7,luglio:7,lipca:7,'július':7,'července':7,julho:7,julai:7,июль:7,июля:7,липня:7,'יולי':7,'กรกฎาคม':7,aug:8,august:8,ago:8,agosto:8,'août':8,aout:8,sierpnia:8,augustus:8,augusztus:8,srpna:8,agustus:8,ogos:8,август:8,августа:8,серпня:8,'אוגוסט':8,'สิงหาคม':8,sep:9,sept:9,september:9,septiembre:9,setiembre:9,septembre:9,settembre:9,'września':9,szeptember:9,'září':9,setembro:9,сентябрь:9,сентября:9,вересня:9,'ספטמבר':9,'กันยายน':9,oct:10,october:10,octubre:10,octobre:10,oktober:10,ottobre:10,'października':10,'október':10,'října':10,outubro:10,октябрь:10,октября:10,жовтня:10,'אוקטובר':10,'ตุลาคม':10,nov:11,november:11,noviembre:11,novembre:11,listopada:11,listopadu:11,novembro:11,nopember:11,ноябрь:11,ноября:11,листопада:11,'נובמבר':11,'พฤศจิกายน':11,dec:12,december:12,dic:12,diciembre:12,'décembre':12,decembre:12,dezember:12,dicembre:12,grudnia:12,desember:12,disember:12,prosince:12,dezembro:12,декабрь:12,декабря:12,грудня:12,'דצמבר':12,'ธันวาคม':12};
const _WAREKI_BASE={明治:1867,大正:1911,昭和:1925,平成:1988,令和:2018};
const _TH_ABBR={'ม.ค.':1,'ก.พ.':2,'มี.ค.':3,'เม.ย.':4,'พ.ค.':5,'มิ.ย.':6,'ก.ค.':7,'ส.ค.':8,'ก.ย.':9,'ต.ค.':10,'พ.ย.':11,'ธ.ค.':12};
function parseDate(s,yrFallback){
  const raw=String(s||'').replace(/[๐-๙]/g,ch=>String(ch.charCodeAt(0)-0x0e50)).trim();
  if(/^(?:before|after|between|from)\b/i.test(raw))return null;
  if(/\d{4}\s*[-–]\s*\d{4}/.test(raw))return null;
  const q=/^(?:c\.|c\d|about|abt\.?|circa)\b/i.test(raw)||/\bbapti[sz]/i.test(raw);
  let m=raw.match(/(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?/);
  if(m)return {y:_WAREKI_BASE[m[1]]+(m[2]==='元'?1:+m[2]),m:m[3]?+m[3]:null,d:m[4]?+m[4]:null,q};
  m=raw.match(/(?:^|\s)(?:(\d{1,2})\s+)?(ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.)\s*(2[456]\d{2})(?:$|\s)/);
  if(m)return {y:+m[3]-543,m:_TH_ABBR[m[2]],d:m[1]?+m[1]:null,q};
  m=raw.match(/(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{2})/i);
  if(m)return {y:+m[1]-543,m:null,d:null,q};
  m=raw.match(/(\d{4})\s*年(?:\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?)?/);
  if(m)return {y:+m[1],m:m[2]?+m[2]:null,d:m[3]?+m[3]:null,q};
  m=raw.match(/\b(\d{4})\.\s*([\p{L}\p{M}]+)\s+(\d{1,2})\.?/u);
  if(m&&_MON_NUM[m[2].toLowerCase()])return {y:+m[1],m:_MON_NUM[m[2].toLowerCase()],d:+m[3],q};
  m=raw.match(/\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b/);
  if(m)return {y:+m[3],m:+m[2],d:+m[1],q};
  m=raw.match(/(?:^|[\s,])(\d{1,2})\.?\s+(?:de\s+|ב-?)?([\p{L}\p{M}]+)\.?\s+(?:de\s+)?(\d{3,4})(?:$|[\s,.])/iu);
  if(m&&_MON_NUM[m[2].toLowerCase()]){let y=+m[3];if(y>=2400&&/[\u0e00-\u0e7f]/.test(m[2]))y-=543;return {y,m:_MON_NUM[m[2].toLowerCase()],d:+m[1],q}}
  m=raw.match(/\b([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{3,4})\b/);
  if(m&&_MON_NUM[m[1].toLowerCase()])return {y:+m[3],m:_MON_NUM[m[1].toLowerCase()],d:+m[2],q};
  m=raw.match(/(?:^|[\s,])([\p{L}\p{M}]+)\.?\s+(?:de\s+)?(\d{3,4})(?:$|[\s,.])/iu);
  if(m&&_MON_NUM[m[1].toLowerCase()]){let y=+m[2];if(y>=2400&&/[\u0e00-\u0e7f]/.test(m[1]))y-=543;return {y,m:_MON_NUM[m[1].toLowerCase()],d:null,q}}
  const ym=raw.match(/\b(\d{3,4})\b/);
  let y=ym?+ym[1]:(yrFallback||null);
  if(y&&y>=5000&&y<=5999)y-=3760;
  return y?{y,m:null,d:null,q}:null;
}
const _LOC_FMT={};
function _getDateFmt(hasDay){
  const nav=(typeof navigator!=='undefined'&&navigator.language)?navigator.language:'';
  const loc=LOCALES[lang]?lang:lang==='es'?(/^es\b/i.test(nav)?nav:'es'):(nav&&!/^es\b/i.test(nav)?nav:'en-US');
  const k=loc+':'+(hasDay?1:0);
  if(!_LOC_FMT[k]){
    try{_LOC_FMT[k]=new Intl.DateTimeFormat(loc,hasDay?{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'}:{year:'numeric',month:'short',timeZone:'UTC'})}
    catch{_LOC_FMT[k]=null}
  }
  return _LOC_FMT[k];
}
function _trDatePre(pre){
  if(lang!=='es')return pre;
  const p=pre.trim().toLowerCase();
  if(p==='before')return 'antes de ';
  if(p==='after')return 'después de ';
  if(p==='baptized'||p==='baptised')return 'baut. ';
  if(p==='about'||p==='abt'||p==='abt.'||p==='circa'||p==='c.')return 'c. ';
  return pre;
}
function fmtLocDate(s){
  const raw=String(s||'').replace(/[๐-๙]/g,ch=>String(ch.charCodeAt(0)-0x0e50)).trim();
  if(!raw)return '';
  const openRng=raw.match(/^(.+?)\s*([–—-])\s*$/);
  if(openRng){
    const a=fmtLocDate(openRng[1]);
    return a!==openRng[1].trim()?`${a}–`:raw;
  }
  const rng=raw.match(/^(.+?)\s*([–—]| - )\s*(.+)$/);
  if(rng){
    const a=fmtLocDate(rng[1]),b=fmtLocDate(rng[3]);
    if(a!==rng[1].trim()||b!==rng[3].trim())return `${a} – ${b}`;
    return raw;
  }
  const preM=raw.match(/^((?:before|after|c\.|circa|abt\.?|about|est\.?|baptized|baptised)\s+)(.+)$/i);
  const pre=preM?_trDatePre(preM[1]):'',rest=preM?preM[2].trim():raw;
  let y=null,m=null,d=null;
  let rx=rest.match(/^(\d{1,2})\s+(?:de\s+)?([A-Za-z]+)\.?\s+(?:de\s+)?(\d{3,4})$/i);
  if(rx&&_MON_NUM[rx[2].toLowerCase()]){d=+rx[1];m=_MON_NUM[rx[2].toLowerCase()];y=+rx[3]}
  else if((rx=rest.match(/^([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{3,4})$/))&&_MON_NUM[rx[1].toLowerCase()]){m=_MON_NUM[rx[1].toLowerCase()];d=+rx[2];y=+rx[3]}
  else if((rx=rest.match(/^([A-Za-z]+)\.?\s+(?:de\s+)?(\d{3,4})$/i))&&_MON_NUM[rx[1].toLowerCase()]){m=_MON_NUM[rx[1].toLowerCase()];y=+rx[2]}
  if(!y||!m)return preM?(pre+rest):raw;
  const f=_getDateFmt(Boolean(d));
  if(!f)return raw;
  const dt=new Date(Date.UTC(y,m-1,d||1));
  if(y<100)dt.setUTCFullYear(y);
  return pre+f.format(dt);
}
function calcAge(n,evStr,evYr){
  if(!n||n.lv||(!n.b&&!n.bd&&!n.bt))return null;
  const b=parseDate(n.bd||n.bt,n.b);
  const e=parseDate(evStr,evYr);
  if(!b||!e)return null;
  if(n.d&&e.y>n.d)return null;
  let y=e.y-b.y;
  if(b.m&&e.m&&(e.m<b.m||(e.m===b.m&&b.d&&e.d&&e.d<b.d)))y--;
  if(y<0||y>115)return null;
  const exact=!b.q&&!e.q&&Boolean(b.m&&e.m&&(b.m!==e.m||(b.d&&e.d)));
  return {y,exact};
}
function fmtAge(a){
  if(!a)return '';
  if(a.y===0)return tr('age <1','<1 año');
  const pre=a.exact?'':'~';
  return lang==='es'?`${pre}${a.y} ${a.y===1?'año':'años'}`:`age ${pre}${a.y}`;
}
const byBirthId=(a,b)=>{
  const pa=parseDate(N[a]?.bd||N[a]?.bt,N[a]?.b),pb=parseDate(N[b]?.bd||N[b]?.bt,N[b]?.b);
  const ya=(pa&&pa.y)||9999,yb=(pb&&pb.y)||9999;
  if(ya!==yb)return ya-yb;
  const ma=(pa&&pa.m)||13,mb=(pb&&pb.m)||13;
  if(ma!==mb)return ma-mb;
  const da=(pa&&pa.d)||32,db=(pb&&pb.d)||32;
  if(da!==db)return da-db;
  return (N[a]?.n||'').localeCompare(N[b]?.n||'');
};
const kids={};ids.forEach(i=>N[i].pa.forEach(([p,st])=>(kids[p]=kids[p]||[]).push([i,st])));
Object.values(kids).forEach(arr=>arr.sort((a,b)=>byBirthId(a[0],b[0])));

/* ---------- relationships ---------- */
function up(i){const d=new Map([[i,0]]),q=[i];for(let h=0;h<q.length;h++){const k=q[h];for(const [p] of N[k].pa)if(!d.has(p)){d.set(p,d.get(k)+1);q.push(p)}}return d}
const anc={[ROOT]:up(ROOT)};if(PARTNER)anc[PARTNER]=up(PARTNER);
const great=(n,w)=>{
  if(lang==='es'){
    if(w==='parent')return n<2?'padre/madre':n===2?'abuelo/a':n===3?'bisabuelo/a':n===4?'tatarabuelo/a':`${n-2}º tatarabuelo/a`;
    return n<2?'hijo/a':n===2?'nieto/a':n===3?'bisnieto/a':n===4?'tataranieto/a':`${n-2}º tataranieto/a`;
  }
  return n<2?w:n===2?'grand'+w:(n===3?'great-grand':(n-2)+'x great-grand')+w;
};
/* Kinship words stay neutral unless the records state the relative's sex (x is 'f' or 'm') */
function gendered(w,x){
  if(!w||(x!=='f'&&x!=='m'))return w;
  const f=x==='f';
  if(lang==='es')return w.replace('padre/madre',f?'madre':'padre').replace(/o\/a(?![a-z])/g,f?'a':'o').replace(f?/\bmedio hermana/:/(?!)/,'media hermana');
  const by={'aunt or uncle':['aunt','uncle'],'niece or nephew':['niece','nephew'],sibling:['sister','brother'],parent:['mother','father'],child:['daughter','son']};
  return w.replace(/aunt or uncle|niece or nephew|sibling|parent|child/,m=>by[m][f?0:1]);
}
function blood(i,r){ // i relative to r
  if(i===r)return '';const R=anc[r]||up(r);if(R.has(i))return gendered(great(R.get(i),'parent'),N[i].x);
  const U=up(i);if(U.has(r)){return gendered(great(U.get(r),'child'),N[i].x)}
  let best=null;for(const [a,db] of U)if(R.has(a)){const da=R.get(a);if(!best||da+db<best[0]+best[1])best=[da,db]}
  return best?gendered(kinWord(best[0],best[1]),N[i].x):null}
/* a = generations from the viewer up to the shared ancestor, b = from the relative up to it */
function kinWord(a,b){
  if(!b)return great(a,'parent');if(!a)return great(b,'child');
  if(lang==='es'){
    if(a===1&&b===1)return 'hermano/a';
    if(b===1)return a===2?'tío/a':a===3?'tío/a abuelo/a':`${a-2}º tío/a abuelo/a`;
    if(a===1)return b===2?'sobrino/a':b===3?'sobrino/a nieto/a':`${b-2}º sobrino/a nieto/a`;
    const deg=Math.min(a,b)-1,rem=Math.abs(a-b);
    return (['','primo/a hermano/a','primo/a segundo/a','primo/a tercero/a'][deg]||`primo/a ${deg}º`)+(rem?` (${rem} gen.)`:'');
  }
  if(a===1&&b===1)return 'sibling';if(b===1)return (a>2?'great-'.repeat(a-2):'')+'aunt or uncle';if(a===1)return (b>2?'great-'.repeat(b-2):'')+'niece or nephew';
  const deg=Math.min(a,b)-1,rem=Math.abs(a-b);return (['','first','second','third'][deg]||deg+'th')+' cousin'+(rem?`, ${rem} removed`:'')}
let me=ROOT,authPid=null,hasExplicitMe=false,hasSavedMe=false;
const defaultMe=()=>(authPid&&N[authPid])?authPid:ROOT;
const storyDefaultMe=()=>(authPid&&N[authPid]&&!N[authPid].u13)?authPid:((C.rootIds||[]).find(id=>N[id]&&!N[id].u13)||(N[ROOT]&&N[ROOT].pa.map(x=>x[0]).find(id=>N[id]&&!N[id].u13))||ids.find(id=>N[id]&&!N[id].u13)||ROOT);
const storyMe=()=>(me&&N[me]&&!N[me].u13)?me:storyDefaultMe();
const homeFocus=()=>(N[me]&&N[me].pa.length)?me:defaultMe();
try{
  const qp=new URLSearchParams(location.search).get('me');
  const hq=(location.hash||'').split('?')[1]||'';
  const hp=hq?new URLSearchParams(hq).get('me'):null;
  const pick=(qp&&N[qp])?qp:((hp&&N[hp])?hp:null);
  if(pick){me=pick;hasExplicitMe=true}
  else{const sm=localStorage.getItem('ft_me');if(sm&&N[sm]){me=sm;hasSavedMe=true}}
}catch{}
const relCache={};
/* A connection path climbs to a parent and comes back down to reach a sibling. Read that
   pair as one step. Half-siblings need two recorded parents each with only one in common. */
function isHalf(x,y){
  const p=N[x].pa.map(e=>e[0]),q=N[y].pa.map(e=>e[0]);
  return p.length===2&&q.length===2&&p.filter(k=>q.includes(k)).length===1;
}
function foldSiblings(r,p){
  const out=[[r,null,null]];
  for(let k=0;k<p.length;k++){
    const next=p[k+1];
    if(p[k][2]==='up'&&next&&next[2]==='down'){
      const from=out.at(-1)[0];
      out.push([next[0],next[1],isHalf(from,next[0])?'half':'sib']);k++;
    }else out.push(p[k]);
  }
  return out;
}
/* Which steps of a long trail to name: both ends and every turn or marriage. Only the
   middle of a straight parent or child run is folded away (null, with the count). */
function trailShown(steps){
  const all=steps.map(s=>({s}));
  if(steps.length<=8)return all;
  const straight=k=>{const d=steps[k][2];return (d==='up'||d==='down')&&steps[k+1]&&steps[k+1][2]===d};
  const out=[];
  for(let k=0;k<steps.length;k++){
    let end=k;
    while(end>1&&end<steps.length-2&&straight(end))end++;
    if(k>1&&end-k>=2){out.push({s:null,n:end-k,dir:steps[k][2]});k=end-1}
    else out.push(all[k]);
  }
  return out;
}
/* The connection in words, from the far end back to the viewer:
   "Ana is Ben's niece or nephew. Ben is married to Cleo, Dev's great-aunt or uncle." */
function connectSummary(r,p){
  const parts=[];let from=r,a=0,b=0,half=false,prev=r;
  const close=to=>{if(a||b)parts.push({u:from,v:to,a,b,half})};
  const restart=at=>{from=at;a=0;b=0;half=false};
  for(let k=0;k<p.length;k++){
    const [id,,dir]=p[k];
    if(dir==='up'){
      if(b){close(prev);restart(prev)}
      a++;
    }else if(dir==='down'){
      if(a&&!b)half=isHalf(p[k-2]?p[k-2][0]:r,id);
      b++;
    }else{close(prev);parts.push({u:prev,v:id,tie:dir});restart(id)}
    prev=id;
  }
  close(prev);
  const ids=[...new Set([r,...parts.flatMap(x=>[x.u,x.v])])];
  // first name, then full name, then birth year, until no one else in the sentences shares it
  const clash=(f,i)=>ids.some(k=>k!==i&&f(k)===f(i));
  const nm=i=>!clash(first,i)?first(i):clash(shortName,i)&&N[i].b?`${shortName(i)} (${tr('born','n.')} ${N[i].b})`:shortName(i);
  const word=x=>{
    const g=N[x.v].x,w=kinWord(x.a,x.b);
    if(!x.half)return gendered(w,g);
    if(x.a===1&&x.b===1)return gendered(tr('half-sibling','medio hermano/a'),g);
    return lang==='es'?`${gendered(w,g)} (por un solo progenitor)`:(w.includes('cousin')?'half ':'half-')+gendered(w,g);
  };
  const out=[];
  for(let k=parts.length-1;k>=0;k--){
    const x=parts[k],u=nm(x.u),v=nm(x.v);
    if(!x.tie){out.push(tr(u.endsWith(')')?`${v} is the ${word(x)} of ${u}.`:`${v} is ${u}'s ${word(x)}.`,`${v} es ${word(x)} de ${u}.`));continue}
    const tie=x.tie==='partner'?tr(`${v} is the partner of ${u}`,`${v} es pareja de ${u}`)
      :x.tie==='ex'?tr(`${v} is the former spouse of ${u}`,`${v} es ex cónyuge de ${u}`)
      :tr(`${v} is married to ${u}`,`${v} está casado/a con ${u}`);
    const near=k&&!parts[k-1].tie&&parts[k-1].u===r?parts[k-1]:null;
    if(near){out.push(tie+tr(`, ${nm(r)}'s ${word(near)}.`,`, ${word(near)} de ${nm(r)}.`));k--}
    else out.push(tie+'.');
  }
  return out.join(' ').replace(/\b(Jr|Sr)\.\./g,'$1.');
}
/* How spouse/partner entry x of a person reads: only a marriage is "married to" */
function tieLabel(x,name){
  return x[2]==='partner'?tr(`partner of ${name}`,`pareja de ${name}`):x[2]==='divorced'?tr(`former spouse of ${name}`,`ex cónyuge de ${name}`):tr(`married to ${name}`,`casado/a con ${name}`);
}
function rel(i,baseOverride){const base=baseOverride||me||ROOT,ck=lang+':'+kinPack+':'+base+':'+i;if(ck in relCache)return relCache[ck];
  if(!anc[base])anc[base]=up(base);
  const fSp=N[base].sp.map(x=>x[0]);let t='';
  const fmtRel=(r,b)=>lang==='es'?`${b} de ${first(r)}`:`${first(r)}'s ${b}`;
  if(i===base)t='';else if(fSp.includes(i))t=tieLabel(N[base].sp[fSp.indexOf(i)],first(base));else{
    const b=blood(i,base);
    if(b)t=fmtRel(base,b);
    else{
      for(const sp of fSp){if(!anc[sp])anc[sp]=up(sp);const sb=blood(i,sp);if(sb){t=fmtRel(sp,sb);break}}
      if(!t)for(const x of N[i].sp){if(x[0]!==i&&N[x[0]]){t=tieLabel(x,dispName(x[0]));break}}
    }
  }
  const kin=kinPack?kinLabel(i,base):'';
  return relCache[ck]=kin?(t?`${t} · ${kin}`:kin):t}
function toggleMePop(on){
  const el=$('mepop'),btn=$('mebtn');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next)toggleFfPop(false);
  el.style.left='';
  el.style.top='';
  el.classList.toggle('on',next);btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next);
  if(next){$('meq').value='';meHits();void el.offsetWidth;$('meq').focus();requestAnimationFrame(()=>{if(el.classList.contains('on')&&document.activeElement!==$('meq'))$('meq').focus();if(HAS_LANGS)syncSlider($('opt-lang'),true);syncSlider($('opt-rcues'),true)})}
}
function renderMeBtn(){
  const n=N[me],img=n.img?`<img src="${esc(th(n.img))}" alt="" decoding="async">`:`<span class="ava-xs ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
  $('mebtn').innerHTML=`${img}<span id="melbl">${tr('As','Como')}: ${esc(first(me))}</span> <span class="chev">&#9662;</span>`;
  const dm=defaultMe();
  $('me-rst-wrap').hidden=me===dm;
  $('me-rst-btn').textContent=(authPid&&N[authPid])?tr('Reset to ','Volver a ')+first(authPid):tr('Reset to default','Restablecer');
  const sm=storyMe(),ms=$('me-story'),msl=$('me-story-lbl');
  if(ms&&msl){
    const showMs=Boolean(ids.length&&N[sm]&&!N[sm].u13);
    ms.hidden=!showMs;
    if(showMs)msl.textContent=tr(`Family Story · ${first(sm)}`,`Historia familiar · ${first(sm)}`);
  }
}
let meHitIdx=0;
function meHits(){
  const raw=$('meq').value,words=fold(raw.trim()).split(/\s+/).filter(Boolean);
  meHitIdx=0;
  $('meqx').hidden=!raw;
  if(!words.length){$('mehits').innerHTML='';return}
  const hay=getHay(),l=[];
  for(let idx=0;idx<hay.length&&l.length<12;idx++){
    const [i,h]=hay[idx];
    let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
    if(ok)l.push(i);
  }
  $('mehits').innerHTML=l.length?l.map((i,ix)=>ppRow(i,{attr:`data-me="${esc(i)}"`,cls:ix===0?'hi':'',right:lifeHtml(N[i])})).join(''):`<div class="sm mut" style="padding:4px">${tr('No match','Sin resultados')}</div>`;
}
function setMe(id,persist=true){
  if(id==='__ROOT__')id=defaultMe();
  if(!N[id])return;
  me=id;ffTarget=null;
  if(persist){
    try{
      if(authPid&&id===authPid)localStorage.removeItem('ft_me');
      else localStorage.setItem('ft_me',me);
    }catch{}
    hasSavedMe=Boolean(me!==authPid);
  }
  toggleMePop(false);renderMeBtn();
  ffIdx=0;ffAll=false;renderFfBtn();if($('ffpop').classList.contains('on'))renderFfPop();
  if(typeof onToryViewerChange==='function')onToryViewerChange(me);
  else if($('askpanel').classList.contains('on'))renderAsk();
  built.t=0;built.o=0;built.s=0;
  storyFilter='mine';activeStoryCh=null;storyBookCh=null;
  if(N[id].pa.length){focus=id;treeExp=null;renderOpts()}
  if(view==='tree'){drawChart();fit();mark()}
  else if(view==='timeline'){timeline();built.t=1}
  else if(view==='overview'){overview();built.o=1}
  else if(view==='story'){renderStoryReader();built.s=1}
  else if(view==='places'){drawMap()}
  if($('find').classList.contains('on'))hits();
  if(sel&&$('panel').classList.contains('on'))panel(sel,activePt,activePlf,activePmf);
  else if(activeFlist&&$('panel').classList.contains('on')){const [k,t]=activeFlist.split(':');if(k==='careers')renderCareersDrawer(t,false);else renderFactListPanel(k,t)}
  if($('lb').classList.contains('on'))showLb(0);
  syncUrl();
}
function applyAuthMe(pid){
  if(!pid||!N[pid])return;
  authPid=pid;
  if(hasExplicitMe||hasSavedMe||me===pid){renderMeBtn();return}
  const {qs}=parseHash();
  const keepFocus=Boolean(qs.get('focus')||sel);
  const keepCh=qs.get('ch')||activeStoryCh||pendingStoryCh||null;
  me=pid;ffTarget=null;
  renderMeBtn();
  ffIdx=0;ffAll=false;renderFfBtn();if($('ffpop').classList.contains('on'))renderFfPop();
  if(typeof onToryViewerChange==='function')onToryViewerChange(me);
  else if($('askpanel').classList.contains('on'))renderAsk();
  built.t=0;built.o=0;built.s=0;
  const moveFocus=!keepFocus&&N[pid].pa.length&&focus===ROOT;
  if(moveFocus){focus=pid;treeExp=null}
  renderOpts();
  if(view==='tree'){drawChart(moveFocus);if(moveFocus)fit();mark()}
  else if(view==='timeline'){const sv=$('v-timeline').scrollTop;timeline();built.t=1;$('v-timeline').scrollTop=sv}
  else if(view==='overview'){const sv=$('v-overview').scrollTop;overview();built.o=1;$('v-overview').scrollTop=sv}
  else if(view==='story'){renderStoryReader(keepCh);built.s=1}
  else if(view==='places'){drawMap(false,false)}
  if($('find').classList.contains('on'))hits();
  if(sel&&$('panel').classList.contains('on')){const st=$('panel').scrollTop;panel(sel,activePt,activePlf,activePmf);$('panel').scrollTop=st}
  else if(activeFlist&&$('panel').classList.contains('on')){const [k,t]=activeFlist.split(':');if(k==='careers')renderCareersDrawer(t,false);else renderFactListPanel(k,t)}
  if($('lb').classList.contains('on'))showLb(0);
  syncUrl();
}
/* shortest line from r up to i, using the strongest links that connect them */
function path(i,r){for(const ok of [['confirmed'],['confirmed','probable'],null]){
  const prev=new Map([[r,null]]),q=[r];for(let h=0;h<q.length;h++){const k=q[h];if(k===i)break;for(const [p,st] of N[k].pa)if((!ok||ok.includes(st))&&!prev.has(p)){prev.set(p,[k,st]);q.push(p)}}
  if(prev.has(i)&&i!==r){const out=[];for(let k=i;prev.get(k);k=prev.get(k)[0])out.unshift([k,prev.get(k)[1]]);return out}}return null}
/* shortest connection path from r to i across parent, child, and spouse links */
function connectPath(i,r){
  if(!N[i]||!N[r]||i===r)return null;
  if(!anc[r])anc[r]=up(r);
  if(anc[r].has(i)){
    const ap=path(i,r);
    return ap?ap.map(([k,st])=>[k,st,'up']):null;
  }
  for(const ok of [['confirmed'],['confirmed','probable'],null]){
    const prev=new Map([[r,null]]),q=[r];
    for(let h=0;h<q.length;h++){
      const k=q[h];
      if(k===i)break;
      const nbrs=[];
      for(const [p,st] of N[k].pa)nbrs.push([p,st,'up']);
      for(const [c,st] of (kids[k]||[]))nbrs.push([c,st,'down']);
      for(const [sp,st,rt] of N[k].sp)if(rt!=='divorced')nbrs.push([sp,st,rt==='partner'?'partner':'spouse']);
      for(const [sp,st,rt] of N[k].sp)if(rt==='divorced')nbrs.push([sp,st,'ex']);
      for(const [nxt,st,dir] of nbrs){
        if(!N[nxt]||prev.has(nxt))continue;
        if(ok&&!ok.includes(st))continue;
        prev.set(nxt,[k,st,dir]);
        q.push(nxt);
      }
    }
    if(prev.has(i)){
      const out=[];
      for(let k=i;prev.get(k);k=prev.get(k)[0]){const e=prev.get(k);out.unshift([k,e[1],e[2]])}
      return out;
    }
  }
  return null;
}
/* distinct simple ancestor paths from r up to i (pedigree collapse / multi-path kinship) */
function allPaths(i,r,limit=20){
  if(!N[i]||!N[r]||i===r)return [];
  const a=anc[r]||(anc[r]=up(r));
  if(!a.has(i))return [];
  const out=[],vis=new Set([r]);
  function dfs(cur,acc){
    if(out.length>=limit||acc.length>18)return;
    for(const [p,st] of N[cur].pa){
      if(vis.has(p))continue;
      if(p===i){out.push([...acc,[p,st]]);if(out.length>=limit)return;continue}
      if(!N[p]||!N[p].pa.length)continue;
      vis.add(p);acc.push([p,st]);dfs(p,acc);acc.pop();vis.delete(p);
      if(out.length>=limit)return;
    }
  }
  dfs(r,[]);
  out.sort((x,y)=>x.length-y.length);
  return out;
}
function locTxt(v){if(!v)return '';if(typeof v==='string')return v;return v[lang]||v.en||v.es||''}

/* ---------- pan and zoom ---------- */
function gestures(el,move,zoom,onStart,onClick){const pts=new Map();let start=null,moved=0;
  const xy=e=>[e.clientX,e.clientY];
  el.addEventListener('pointerdown',e=>{if(onStart)onStart();pts.set(e.pointerId,xy(e));if(pts.size===1){start=xy(e);moved=0}else moved=99});
  addEventListener('pointermove',e=>{if(!pts.has(e.pointerId))return;const old=pts.get(e.pointerId),now=xy(e);
    if(pts.size===2){const o=[...pts].find(([k])=>k!==e.pointerId)[1];const d0=Math.hypot(old[0]-o[0],old[1]-o[1]),d1=Math.hypot(now[0]-o[0],now[1]-o[1]);
      if(d0>0)zoom(d1/d0,(now[0]+o[0])/2,(now[1]+o[1])/2);move((now[0]-old[0])/2,(now[1]-old[1])/2)}
    else{moved=Math.max(moved,Math.hypot(now[0]-start[0],now[1]-start[1]));if(moved>6){el.classList.add('panning');move(now[0]-old[0],now[1]-old[1])}}
    pts.set(e.pointerId,now)});
  const end=e=>{pts.delete(e.pointerId);if(!pts.size)el.classList.remove('panning')};
  addEventListener('pointerup',end);addEventListener('pointercancel',end);
  // act on click, not pointerup: a panel opened on pointerup would catch the same finger's click
  el.addEventListener('click',e=>{if(moved>6)return;if(onClick)return onClick(e);const t=e.target.closest('[data-tap]');if(t)tap(t)});
  el.addEventListener('wheel',e=>{e.preventDefault();if(onStart)onStart();zoom(Math.exp(-e.deltaY*.0015),e.clientX,e.clientY)},{passive:false});
  el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){const t=e.target.closest('[data-tap]');if(t){e.preventDefault();tap(t)}}})}

/* ---------- fan & tree charts ---------- */
const DEF_GENS=innerWidth<760?5:11;
let focus=ROOT,sel=null,gens=DEF_GENS,layout='radial',colorBy='branch',legFilter=null,rcuesPref='unset',gapFilter='all',ovResFilter='all',T={x:0,y:0,k:1},box={w:1,h:1,cx:0,cy:0};
try{const sv=localStorage.getItem('ft_layout');if(sv==='radial'||sv==='tree')layout=sv}catch{}
try{const sc=localStorage.getItem('ft_color');if(['branch','confidence','country','media','career'].includes(sc))colorBy=sc}catch{}
try{const rc=localStorage.getItem('ft_rcues');if(rc==='on'||rc==='off')rcuesPref=rc}catch{}
const isResearchOn=()=>rcuesPref==='on';
const gapKindOf=id=>{
  const r=RQ[id];
  if(!r||r.ax!=='a')return 'open';
  if(r.st==='blk'||r.blk)return 'blk';
  if(r.st==='prog')return 'prog';
  if(r.st==='exh')return 'exh';
  return 'open';
};
const GAP_META={
  open:{sym:'○',en:'Not researched',es:'Sin investigar'},
  prog:{sym:'◐',en:'In progress',es:'En curso'},
  blk:{sym:'🔒',en:'Blocked',es:'Bloqueado'},
  exh:{sym:'⊘',en:'Exhausted',es:'Agotado'},
};
const GAP_SVG={
  open:'<svg class="g-ico" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="6" cy="6" r="3.8"/></svg>',
  prog:'<svg class="g-ico" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><circle cx="6" cy="6" r="3.9"/><path d="M6 2.1A3.9 3.9 0 0 0 6 9.9Z" fill="currentColor" stroke="none"/></svg>',
  blk:'<svg class="g-ico" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="2.6" y="5.4" width="6.8" height="4.8" rx="1.2"/><path d="M4.2 5.4V4a1.8 1.8 0 0 1 3.6 0v1.4"/></svg>',
  exh:'<svg class="g-ico" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><circle cx="6" cy="6" r="3.9"/><path d="M3.3 8.7L8.7 3.3"/></svg>',
};
const gapLabel=k=>{const m=GAP_META[k]||GAP_META.open;return tr(m.en,m.es)};
const gapBadge=k=>{const m=GAP_META[k]||GAP_META.open;return `${m.sym} ${tr(m.en,m.es)}`};
const gapBadgeHtml=(k,suffix='')=>`${GAP_SVG[k]||GAP_SVG.open}<span>${esc(gapLabel(k))}${suffix?esc(suffix):''}</span>`;
const showGapFor=id=>isResearchOn()&&(gapFilter==='all'||gapKindOf(id)==='open'||gapKindOf(id)==='prog');
const HAS_CAREERS=ids.some(i=>N[i].cr&&N[i].cr.length);
if(colorBy==='career'&&!HAS_CAREERS)colorBy='branch';
const CAREER_CATS=[
  ['farming','🌾','Farming & Labor','Agricultura y trabajo',/\b(contadin\w*|braccial\w*|farmer|farm\b|agricult\w*|campesin\w*|bauer|landwirt\w*|shepherd|caprar\w*|massar\w*|pastor\w*|herder|ranch\w*|vaquer\w*|fisherm\w*|pescador\w*|miner|minero|logger|lumber\w*|laborer|labourer|obrero|jornalero|peon|trabajador|horticult\w*|gardener|jardiner\w*|vintner|vineyard|planter)\b/i],
  ['craft','⚒️','Artisans & Trades','Artesanos y oficios',/\b(shoemaker|calzola\w*|cobbler|zapater\w*|schuhmacher|weaver|tejedor\w*|filatric\w*|spinner|tailor|sartor\w*|sastre|schneider|seamstress|dress\w*|modist\w*|garment|sewing|clothing|mason|murator\w*|albanil\w*|fabbricator\w*|stonecutter|scarpellin\w*|carpenter|carpinter\w*|tischler|zimmermann|woodwork\w*|cabinet\s*maker|harness\s*maker|blacksmith|ferrar\w*|herrer\w*|schmied|miller|moliner\w*|muller|baker|bakery|panader\w*|backer|butcher|carnicer\w*|metzger|potter|cooper|tanner|clockmaker|watchmaker|jeweler|goldsmith|printer|typograph\w*|pressman|mechanic|mecanic\w*|electrician|plumber|welder|machinist|factory|arsenal|mill\b|textile|artisan|craft\w*|tradesman|chauffeur|driver|teamster|wagoner|viatical\w*|railroad|railway|sailor|seaman|shipwright|dockworker|longshore\w*|janitor|custodian|porter|barber|hairdresser|cook|chef|domestic|servant|housekeeper|laundress|waiter|waitress)\b/i],
  ['business','💼','Business & Commerce','Comercio y negocios',/\b(proprietor|owner|merchant(?!\s+marine)|comerciant\w*|mercader|kaufmann|shopkeeper|grocer|dealer|broker|bank\w*|finan\w*|accountant|contador|auditor|economist|fiduciary|trustee|insurance|seguros|real estate|realtor|sales\w*|vendedor\w*|clerk|bookkeeper|cashier|manager|gerente|executive|director|president|ceo|cfo|founder|entrepreneur|empresari\w*|contractor|contratista|superintendent|innkeeper|oste|tavern|hotel|restaurateur|product manage\w*|consultant|strategist|marketing|advertis\w*|business|junk man|junk yard|stock boy)\b/i],
  ['military','🎖️','Military & Public Service','Servicio militar y público',/\b(army|navy|air force|marine corps|merchant marine|coast guard|army transport service|military|militar|veteran|soldier|soldado|soldat|private first class|corporal|sergeant|lieutenant|captain|major|colonel|general|admiral|commander|commanding officer|infantry|cavalry|artillery|tank\b|regiment|battalion|garde du corps|bodyguard|draftee|seabee|police|policia|sheriff|detective|constable|firefighter|fireman|judge|juez|magistrate|lawyer|attorney|abogado|solicitor|barrister|notary|notario|mayor|alcalde|senator|congress\w*|governor|diplomat|ambassador|civil serv\w*|government|municipal|postal|letter carrier|mail carrier|mailman|postman|traffic division)\b/i],
  ['education','🎓','Education & Coaching','Educación y entrenamiento',/\b(schoolteacher|teacher|educator|maestr\w*|docent\w*|lehrer|profesor\w*|professor|faculty|lecturer|instructor|tutor|principal|dean|headmaster|school|coach|entrenador\w*|athletic director|defensive coordinator|offensive coordinator|librarian|bibliotecari\w*|scholar|historian|archivist)\b/i],
  ['healthcare','🩺','Healthcare & Medicine','Salud y medicina',/\b(doctor|physician|medico|arzt|surgeon|cirujano|dermatolog\w*|m\.d\.|nurse|enfermer\w*|krankenschwester|pharmacist|farmaceutic\w*|apothecary|dentist|dental|hygienist|higienista|odontolog\w*|therapist|terapeuta|pathologist|psychologist|psicolog\w*|psychiatrist|midwife|partera|comadrona|veterinari\w*|paramedic|emt|hospital|clinic|medical|healthcare|optometrist|chiropractor)\b/i],
  ['stem','⚙️','Science, Eng. & Tech','Ciencia, ing. y tecnología',/\b(engineer\w*|ingenier\w*|ingenieur|scientist|cientific\w*|physicist|chemist|quimic\w*|biologist|geologist|mathematician|architect|arquitect\w*|software|developer|programmer|computer|systems|data scien\w*|analyst|technician|tecnic\w*|oil\b|petroleum|petroler\w*|energy|refinery|aviation|pilot|aerospace|telecomm\w*|researcher)\b/i],
  ['arts','🎨','Arts, Media & Athletics','Arte, medios y deporte',/\b(artist|artista|painter|pintor|sculptor|musician|music\w*|composer|singer|cantante|writer|escritor|author|journalist|periodista|editor|reporter|actor|actress|dancer|photographer|fotograf\w*|videographer|filmmaker|production assistant|producer|broadcast\w*|media|designer|disenador\w*|illustrator|athlete|player|lacrosse|baseball|football|basketball|boxer|swimmer)\b/i],
  ['other','📋','Other Documented','Otros oficios',null]
];
const CAREER_MAP=Object.fromEntries(CAREER_CATS.map(c=>[c[0],c]));
const CAREER_CLASSIFY_ORDER=['military','farming','craft','business','education','healthcare','stem','arts'].map(k=>CAREER_MAP[k]);
const MIL_CAREER_RX=CAREER_MAP.military[4];
let visLeg=new Map();
function classifyCareerEntry(c){
  if(!c)return 'other';
  if(c.category&&CAREER_MAP[c.category])return c.category;
  const role=fold(c.role||''),org=fold(c.org||''),sum=fold(c.summary||'');
  for(const [k,,,,rx] of CAREER_CLASSIFY_ORDER){if(rx&&role&&rx.test(role))return k}
  const ro=role+' '+org;
  for(const [k,,,,rx] of CAREER_CLASSIFY_ORDER){if(rx&&ro.trim()&&rx.test(ro))return k}
  for(const [k,,,,rx] of CAREER_CLASSIFY_ORDER){if(rx&&sum&&rx.test(sum))return k}
  return 'other';
}
function careerProfile(n){
  if(!n)return {primary:'none',secondary:null,cats:[],roles:[]};
  if(n._crp)return n._crp;
  const raw=n.cr||[];
  if(!raw.length)return n._crp={primary:'none',secondary:null,cats:[],roles:[]};
  const dedup=[],byKey=new Map();
  for(const c of raw){
    const role=(c.role||'').trim(),org=(c.org||'').trim(),yrs=(c.years||'').trim();
    if(!role&&!org)continue;
    const key=fold(role)+'|'+fold(org);
    const cat=classifyCareerEntry(c);
    if(byKey.has(key)){
      const ex=byKey.get(key);
      if(yrs&&!ex._yrs.includes(yrs))ex._yrs.push(yrs);
      if(!ex.summary&&c.summary)ex.summary=c.summary;
    }else{
      const item={role:role||org,org:role?org:'',years:yrs,_yrs:yrs?[yrs]:[],place:c.place||'',summary:c.summary||'',cat};
      byKey.set(key,item);dedup.push(item);
    }
  }
  for(const item of dedup){if(item._yrs.length>1)item.years=item._yrs.join(', ')}
  const cats=[];
  for(const item of dedup){if(!cats.includes(item.cat))cats.push(item.cat)}
  return n._crp={primary:cats[0]||'none',secondary:cats[1]||null,cats,roles:dedup};
}
function mediaProfile(n){
  if(!n)return {keys:['tree'],secondary:null,photoCnt:0,docCnt:0,graveCnt:0,srcCnt:0};
  if(n._mdp)return n._mdp;
  const med=n.med||[];
  const photoMed=med.filter(m=>m.k==='photo').length;
  const photoCnt=photoMed||(n.img?1:0);
  const docCnt=med.filter(m=>m.k==='doc').length;
  const graveCnt=med.filter(m=>m.k==='headstone').length;
  const srcCnt=(!n.pub&&n.s)?n.s.length:0;
  const keys=[];
  if(photoCnt)keys.push('photo');
  if(docCnt)keys.push('doc');
  if(graveCnt)keys.push('grave');
  if(srcCnt)keys.push('cited');
  if(!keys.length)keys.push('tree');
  const secondary=(keys.length>1&&(keys[1]==='doc'||keys[1]==='grave'))?keys[1]:null;
  return n._mdp={keys,secondary,photoCnt,docCnt,graveCnt,srcCnt};
}
function mediaColorOf(k){
  return k==='photo'?'var(--md-photo)':k==='doc'?'var(--md-scan)':k==='grave'?'var(--md-grave)':k==='cited'?'var(--md-rec)':'var(--md-tree)';
}
function mediaTip(n){
  const m=mediaProfile(n),parts=[];
  if(m.photoCnt)parts.push(m.photoCnt===1?tr('1 photo','1 foto'):tr(`${m.photoCnt} photos`,`${m.photoCnt} fotos`));
  if(m.docCnt)parts.push(m.docCnt===1?tr('1 scan','1 documento'):tr(`${m.docCnt} scans`,`${m.docCnt} documentos`));
  if(m.graveCnt)parts.push(m.graveCnt===1?tr('1 headstone','1 lápida'):tr(`${m.graveCnt} headstones`,`${m.graveCnt} lápidas`));
  if(m.srcCnt)parts.push(m.srcCnt===1?tr('1 source','1 fuente'):tr(`${m.srcCnt} sources`,`${m.srcCnt} fuentes`));
  return parts.length?parts.join(' · '):tr('Tree / index only','Solo árbol / índice');
}
function cellLegKeys(id,st,branchCol,isNeutralParent){
  const n=N[id];if(!n)return [];
  if(colorBy==='confidence')return [cls(st||(n.pub?'public tree':'confirmed'))];
  if(colorBy==='country')return [originOf(n)];
  if(colorBy==='media')return mediaProfile(n).keys;
  if(colorBy==='career'){
    const crp=careerProfile(n);
    return crp.cats.length?crp.cats:['none'];
  }
  if(isNeutralParent||branchCol===undefined)return [];
  return [String(branchCol)];
}
function matchesLegFilter(id,st,branchCol,isNeutralParent){
  if(!legFilter)return true;
  return cellLegKeys(id,st,branchCol,isNeutralParent).includes(legFilter);
}
const COUNTRIES={
  us:['🇺🇸','United States','Estados Unidos'],ca:['🇨🇦','Canada','Canadá'],mx:['🇲🇽','Mexico','México'],
  cu:['🇨🇺','Cuba','Cuba'],pr:['🇵🇷','Puerto Rico','Puerto Rico'],do:['🇩🇴','Dominican Republic','República Dominicana'],
  jm:['🇯🇲','Jamaica','Jamaica'],ht:['🇭🇹','Haiti','Haití'],
  tt:['🇹🇹','Trinidad and Tobago','Trinidad y Tobago'],bb:['🇧🇧','Barbados','Barbados'],
  gy:['🇬🇾','Guyana','Guyana'],bs:['🇧🇸','Bahamas','Bahamas'],gd:['🇬🇩','Grenada','Granada'],lc:['🇱🇨','Saint Lucia','Santa Lucía'],
  ve:['🇻🇪','Venezuela','Venezuela'],co:['🇨🇴','Colombia','Colombia'],br:['🇧🇷','Brazil','Brasil'],
  ar:['🇦🇷','Argentina','Argentina'],pe:['🇵🇪','Peru','Perú'],cl:['🇨🇱','Chile','Chile'],
  ec:['🇪🇨','Ecuador','Ecuador'],gt:['🇬🇹','Guatemala','Guatemala'],sv:['🇸🇻','El Salvador','El Salvador'],
  hn:['🇭🇳','Honduras','Honduras'],cr:['🇨🇷','Costa Rica','Costa Rica'],pa:['🇵🇦','Panama','Panamá'],
  uy:['🇺🇾','Uruguay','Uruguay'],bo:['🇧🇴','Bolivia','Bolivia'],py:['🇵🇾','Paraguay','Paraguay'],
  ni:['🇳🇮','Nicaragua','Nicaragua'],
  gb:['🇬🇧','United Kingdom','Reino Unido'],ie:['🇮🇪','Ireland','Irlanda'],it:['🇮🇹','Italy','Italia'],
  de:['🇩🇪','Germany','Alemania'],ch:['🇨🇭','Switzerland','Suiza'],fr:['🇫🇷','France','Francia'],
  es:['🇪🇸','Spain','España'],pt:['🇵🇹','Portugal','Portugal'],nl:['🇳🇱','Netherlands','Países Bajos'],
  be:['🇧🇪','Belgium','Bélgica'],at:['🇦🇹','Austria','Austria'],lu:['🇱🇺','Luxembourg','Luxemburgo'],
  se:['🇸🇪','Sweden','Suecia'],no:['🇳🇴','Norway','Noruega'],dk:['🇩🇰','Denmark','Dinamarca'],
  fi:['🇫🇮','Finland','Finlandia'],is:['🇮🇸','Iceland','Islandia'],gr:['🇬🇷','Greece','Grecia'],cy:['🇨🇾','Cyprus','Chipre'],
  pl:['🇵🇱','Poland','Polonia'],ru:['🇷🇺','Russia','Rusia'],ua:['🇺🇦','Ukraine','Ucrania'],
  cz:['🇨🇿','Czechia','Chequia'],sk:['🇸🇰','Slovakia','Eslovaquia'],hu:['🇭🇺','Hungary','Hungría'],
  ro:['🇷🇴','Romania','Rumania'],md:['🇲🇩','Moldova','Moldavia'],hr:['🇭🇷','Croatia','Croacia'],rs:['🇷🇸','Serbia','Serbia'],
  ba:['🇧🇦','Bosnia and Herzegovina','Bosnia y Herzegovina'],al:['🇦🇱','Albania','Albania'],mk:['🇲🇰','North Macedonia','Macedonia del Norte'],
  bg:['🇧🇬','Bulgaria','Bulgaria'],si:['🇸🇮','Slovenia','Eslovenia'],by:['🇧🇾','Belarus','Bielorrusia'],
  lt:['🇱🇹','Lithuania','Lituania'],lv:['🇱🇻','Latvia','Letonia'],ee:['🇪🇪','Estonia','Estonia'],
  cn:['🇨🇳','China','China'],tw:['🇹🇼','Taiwan','Taiwán'],jp:['🇯🇵','Japan','Japón'],
  kr:['🇰🇷','South Korea','Corea del Sur'],kp:['🇰🇵','North Korea','Corea del Norte'],vn:['🇻🇳','Vietnam','Vietnam'],ph:['🇵🇭','Philippines','Filipinas'],
  in:['🇮🇳','India','India'],pk:['🇵🇰','Pakistan','Pakistán'],bd:['🇧🇩','Bangladesh','Bangladés'],
  lk:['🇱🇰','Sri Lanka','Sri Lanka'],np:['🇳🇵','Nepal','Nepal'],
  id:['🇮🇩','Indonesia','Indonesia'],th:['🇹🇭','Thailand','Tailandia'],my:['🇲🇾','Malaysia','Malasia'],
  mm:['🇲🇲','Myanmar','Myanmar'],kh:['🇰🇭','Cambodia','Camboya'],la:['🇱🇦','Laos','Laos'],
  sg:['🇸🇬','Singapore','Singapur'],au:['🇦🇺','Australia','Australia'],nz:['🇳🇿','New Zealand','Nueva Zelanda'],
  ws:['🇼🇸','Samoa','Samoa'],to:['🇹🇴','Tonga','Tonga'],fj:['🇫🇯','Fiji','Fiyi'],
  tr:['🇹🇷','Turkey','Turquía'],lb:['🇱🇧','Lebanon','Líbano'],sy:['🇸🇾','Syria','Siria'],
  il:['🇮🇱','Israel','Israel'],ps:['🇵🇸','Palestine','Palestina'],ir:['🇮🇷','Iran','Irán'],
  iq:['🇮🇶','Iraq','Irak'],jo:['🇯🇴','Jordan','Jordania'],sa:['🇸🇦','Saudi Arabia','Arabia Saudita'],
  am:['🇦🇲','Armenia','Armenia'],ge:['🇬🇪','Georgia','Georgia'],az:['🇦🇿','Azerbaijan','Azerbaiyán'],
  kz:['🇰🇿','Kazakhstan','Kazajistán'],uz:['🇺🇿','Uzbekistan','Uzbekistán'],kg:['🇰🇬','Kyrgyzstan','Kirguistán'],
  tj:['🇹🇯','Tajikistan','Tayikistán'],tm:['🇹🇲','Turkmenistan','Turkmenistán'],
  eg:['🇪🇬','Egypt','Egipto'],ma:['🇲🇦','Morocco','Marruecos'],dz:['🇩🇿','Algeria','Argelia'],
  tn:['🇹🇳','Tunisia','Túnez'],za:['🇿🇦','South Africa','Sudáfrica'],ng:['🇳🇬','Nigeria','Nigeria'],
  gh:['🇬🇭','Ghana','Ghana'],et:['🇪🇹','Ethiopia','Etiopía'],er:['🇪🇷','Eritrea','Eritrea'],so:['🇸🇴','Somalia','Somalia'],ke:['🇰🇪','Kenya','Kenia'],
  cd:['🇨🇩','DR Congo','RD del Congo'],zw:['🇿🇼','Zimbabwe','Zimbabue'],ug:['🇺🇬','Uganda','Uganda'],
  tz:['🇹🇿','Tanzania','Tanzania'],sn:['🇸🇳','Senegal','Senegal'],cm:['🇨🇲','Cameroon','Camerún'],
  unk:['','Unknown','Desconocido']
};
const CO_EXPLICIT=new Set(['us','it','ch','de','nl','fr','pl','gb','pt','ve','at','be','es','mx','ie','ca']);
const CO_PALETTE=[...CO_EXPLICIT].map(k=>`var(--co-${k})`);
function countryColor(k){
  if(!k||k==='unk')return 'var(--co-unk)';
  if(CO_EXPLICIT.has(k))return `var(--co-${k})`;
  let h=0;
  for(let i=0;i<k.length;i++)h=((h*31)+k.charCodeAt(i))>>>0;
  return CO_PALETTE[h%CO_PALETTE.length];
}
function countryMeta(k){
  if(k&&COUNTRIES[k])return COUNTRIES[k];
  if(k&&/^[a-z]{2}$/i.test(k)){
    const u=k.toUpperCase();
    const fl=String.fromCodePoint(0x1F1E6+u.charCodeAt(0)-65,0x1F1E6+u.charCodeAt(1)-65);
    return [fl,u,u];
  }
  return COUNTRIES.unk;
}
const EXTRA_CO=Object.entries(C.extraCountries||{}).flatMap(([code,pat])=>{try{return [[code,new RegExp(pat,'i')]]}catch{return []}});
const CO_EXACT_RX=[
  ['us',/\b(united states(?: of america)?|usa|u\.s\.a?\.|estados unidos|kingdom of hawaii|indian territory)\b/],
  ['gb',/\b(united kingdom|great britain|britain|england|scotland|wales|northern ireland|reino unido)\b/],
  ['ie',/\b(ireland|irlanda|eire)\b/],
  ['ca',/\b(canada|nouvelle-france|new france|acadie|acadia|bas-canada|lower canada)\b/],
  ['mx',/\b(mexico)\b/],
  ['pr',/\b(puerto rico)\b/],
  ['cu',/\b(cuba)\b/],
  ['do',/\b(dominican republic|republica dominicana)\b/],
  ['jm',/\b(jamaica)\b/],
  ['ht',/\b(haiti)\b/],
  ['tt',/\b(trinidad|tobago)\b/],
  ['bb',/\b(barbados)\b/],
  ['gy',/\b(guyana|british guiana)\b/],
  ['bs',/\b(bahamas)\b/],
  ['gd',/\b(grenada)\b/],
  ['lc',/\b(saint lucia|st\.?\s*lucia)\b/],
  ['ve',/\b(venezuela)\b/],
  ['co',/\b(colombia)\b/],
  ['br',/\b(brazil|brasil)\b/],
  ['ar',/\b(argentina)\b/],
  ['pe',/\b(peru)\b/],
  ['cl',/\b(chile)\b/],
  ['ec',/\b(ecuador)\b/],
  ['gt',/\b(guatemala)\b/],
  ['sv',/\b(el salvador)\b/],
  ['hn',/\b(honduras)\b/],
  ['cr',/\b(costa rica)\b/],
  ['pa',/\b(panama)\b/],
  ['uy',/\b(uruguay)\b/],
  ['bo',/\b(bolivia)\b/],
  ['py',/\b(paraguay)\b/],
  ['ni',/\b(nicaragua)\b/],
  ['it',/\b(italy|italia|two sicilies|due sicilie|kingdom of naples)\b/],
  ['de',/\b(germany|deutschland|alemania|holy roman empire)\b/],
  ['ch',/\b(switzerland|schweiz|suisse|suiza)\b/],
  ['fr',/\b(france|francia)\b/],
  ['es',/\b(spain|espana)\b/],
  ['pt',/\b(portugal)\b/],
  ['nl',/\b(netherlands|holland|paises bajos)\b/],
  ['be',/\b(belgium|belgie|belgique|belgica)\b/],
  ['at',/\b(austria|osterreich)\b/],
  ['lu',/\b(luxembourg|luxemburgo)\b/],
  ['se',/\b(sweden|sverige|suecia)\b/],
  ['no',/\b(norway|norge|noruega)\b/],
  ['dk',/\b(denmark|danmark|dinamarca)\b/],
  ['fi',/\b(finland|suomi|finlandia)\b/],
  ['is',/\b(iceland|islandia)\b/],
  ['gr',/\b(greece|hellas|grecia|salonika)\b|(?:^|[\s,،;(])(?:ελλαδα|ελλασ|αθηνα|θεσσαλονικη)(?:$|[\s,،;)])/],
  ['cy',/\b(cyprus|chipre|nicosia|limassol)\b|(?:^|[\s,،;(])(?:κυπροσ)(?:$|[\s,،;)])/],
  ['pl',/\b(poland|polska|polonia)\b/],
  ['ru',/\b(russia|russian empire|ussr|soviet union|rusia)\b|(?:^|[\s,،、，;(])(?:россия|россииская империя|ссср|москва|ленинград|санкт-петербург|екатеринбург)(?:$|[\s,،、，;)])/],
  ['ua',/\b(ukraine|ucrania|czernowitz|bukovina)\b|(?:^|[\s,،、，;(])(?:украина|украіна|урср|киів|киев|львів|харків|одеса|одесса)(?:$|[\s,،、，;)])/],
  ['md',/\b(moldova|moldavia|kishinev|chisinau|bessarabia)\b/],
  ['cz',/\b(czechia|czech republic|cesko|ceska republika|czechoslovakia|bohemia|moravia|chequia)\b/],
  ['sk',/\b(slovakia|eslovaquia)\b/],
  ['hu',/\b(hungary|magyarorszag|hungria)\b/],
  ['ro',/\b(romania|rumania)\b/],
  ['hr',/\b(croatia|hrvatska|croacia)\b/],
  ['rs',/\b(serbia|srbija|yugoslavia)\b/],
  ['ba',/\b(bosnia|herzegovina|bosna|sarajevo)\b/],
  ['al',/\b(albania|shqiperia|tirana)\b/],
  ['mk',/\b(north macedonia|macedonia del norte|skopje)\b/],
  ['bg',/\b(bulgaria)\b|(?:^|[\s,،;(])(?:българия)(?:$|[\s,،;)])/],
  ['si',/\b(slovenia|eslovenia)\b/],
  ['by',/\b(belarus|byelorussia|bielorrusia)\b|(?:^|[\s,،、，;(])(?:беларусь|білорусь|мінськ|минск)(?:$|[\s,،、，;)])/],
  ['lt',/\b(lithuania|lituania|vilnius|vilna|kaunas)\b/],
  ['lv',/\b(latvia|letonia)\b/],
  ['ee',/\b(estonia)\b/],
  ['tw',/\b(taiwan|formosa)\b|(?:台湾|台灣|臺灣|台北|臺北|新竹|高雄)/],
  ['cn',/\b(china|hong kong|macau)\b|(?:中国|中國|北京|上海|广东|廣東|台山|福建|廈門|厦门|香港|澳門|澳门)/],
  ['jp',/\b(japan|japon|ryukyu)\b|(?:日本|東京|大阪|京都|広島|沖縄|北海道)/],
  ['kp',/\b(north korea|pyongyang|hwanghae)\b|(?:^|[\s,،;(])(?:평양|조선)(?:$|[\s,،;)])/],
  ['kr',/\b(south korea|korea|corea|joseon)\b|(?:^|[\s,،;(])(?:한국|대한민국|서울|부산)(?:$|[\s,،;)])/],
  ['vn',/\b(vietnam|viet nam|french indochina|indochina|cochinchina|annam|tonkin|saigon|sai gon)\b/],
  ['ph',/\b(philippines|philippine islands|filipinas)\b/],
  ['bd',/\b(bangladesh|banglades|east pakistan)\b|(?:^|[\s,،;(])(?:বাংলাদেশ|ঢাকা)(?:$|[\s,،;)])/],
  ['pk',/\b(pakistan|west pakistan)\b|(?:^|[\s,،;(])(?:پاكستان|لاہور|كراچي)(?:$|[\s,،;)])/],
  ['in',/\b(india)\b|(?:^|[\s,،;(])(?:भारत|मुंबई|दिल्ली|कोलकाता|महाराष्ट्र|पश्चिम बंगाल|ভারত|কলকাতা|இந்தியா|தமிழ்நாடு|சென்னை)(?:$|[\s,،;)])/],
  ['lk',/\b(sri lanka|ceylon)\b/],
  ['np',/\b(nepal)\b/],
  ['id',/\b(indonesia|dutch east indies|batavia)\b/],
  ['th',/\b(thailand|siam|tailandia)\b|(?:ประเทศไทย|กรุงเทพมหานคร)/],
  ['my',/\b(malaysia|malaya|malasia)\b/],
  ['mm',/\b(myanmar|burma|birmania|rangoon|yangon)\b/],
  ['kh',/\b(cambodia|camboya|phnom penh)\b/],
  ['la',/\b(laos|vientiane)\b/],
  ['sg',/\b(singapore|singapur)\b/],
  ['au',/\b(australia)\b/],
  ['nz',/\b(new zealand|nueva zelanda|aotearoa)\b/],
  ['ws',/\b(samoa|apia)\b/],
  ['to',/\b(tonga|nukualofa)\b/],
  ['fj',/\b(fiji|fiyi|suva)\b/],
  ['tr',/\b(turkey|turkiye|turquia)\b/],
  ['lb',/\b(lebanon|libano)\b|(?:^|[\s,،;(])(?:لبنان|بيروت)(?:$|[\s,،;)])/],
  ['sy',/\b(syria|siria)\b|(?:^|[\s,،;(])(?:سوريا|دمشق|حلب)(?:$|[\s,،;)])/],
  ['il',/\b(israel|tel aviv)\b|(?:^|[\s,،;(])(?:ישראל|ארץ ישראל|תל אביב|חיפה)(?:$|[\s,،;)])/],
  ['ps',/\b(palestine|palestina)\b|(?:^|[\s,،;(])(?:فلسطين|القدس)(?:$|[\s,،;)])/],
  ['ir',/\b(iran|persia)\b|(?:^|[\s,،;(])(?:ايران|تهران)(?:$|[\s,،;)])/],
  ['iq',/\b(iraq|irak)\b|(?:^|[\s,،;(])(?:العراق|بغداد)(?:$|[\s,،;)])/],
  ['jo',/\b(jordan|jordania)\b/],
  ['sa',/\b(saudi arabia|arabia saudita)\b/],
  ['am',/\b(armenia)\b|(?:^|[\s,،;(])(?:հայաստան|երևան|армения|ереван)(?:$|[\s,،;)])/],
  ['ge',/\b(georgia|tiflis)\b|(?:^|[\s,،;(])(?:საქართველო|თბილისი|грузия|тбилиси)(?:$|[\s,،;)])/],
  ['az',/\b(azerbaijan|azerbaiyan)\b|(?:^|[\s,،;(])(?:azərbaycan|азербайджан|баку)(?:$|[\s,،;)])/],
  ['kz',/\b(kazakhstan|kazajistan)\b|(?:^|[\s,،;(])(?:қазақстан|алматы)(?:$|[\s,،;)])/],
  ['uz',/\b(uzbekistan|ozbekiston|toshkent)\b|(?:^|[\s,،;(])(?:ўзбекистон|ташкент)(?:$|[\s,،;)])/],
  ['kg',/\b(kyrgyzstan)\b/],
  ['tj',/\b(tajikistan)\b/],
  ['tm',/\b(turkmenistan)\b/],
  ['eg',/\b(egypt|egipto)\b|(?:^|[\s,،;(])(?:مصر|القاهرة)(?:$|[\s,،;)])/],
  ['ma',/\b(morocco|marruecos)\b|(?:^|[\s,،;(])(?:المغرب)(?:$|[\s,،;)])/],
  ['dz',/\b(algeria|argelia)\b/],
  ['tn',/\b(tunisia|tunez)\b/],
  ['za',/\b(south africa|sudafrica|suid-afrika|transvaal|kaapstad)\b/],
  ['ng',/\b(nigeria)\b/],
  ['gh',/\b(ghana|gold coast)\b/],
  ['et',/\b(ethiopia|etiopia|abyssinia)\b|(?:^|[\s,،;(])(?:ኢትዮጵያ|አዲስ አበባ)(?:$|[\s,،;)])/],
  ['er',/\b(eritrea|asmara)\b/],
  ['so',/\b(somalia|mogadishu)\b/],
  ['ke',/\b(kenya|kenia)\b/],
  ['cd',/\b(dr congo|democratic republic of the congo|zaire)\b/],
  ['zw',/\b(zimbabwe|rhodesia)\b/],
  ['ug',/\b(uganda)\b/],
  ['tz',/\b(tanzania|tanganyika)\b/],
  ['sn',/\b(senegal)\b/],
  ['cm',/\b(cameroon)\b/]
];
const CO_REGION_RX=[
  ['us',/\b(new york|brooklyn|queens|manhattan|bronx|long island|new jersey|illinois|indiana|ohio|pennsylvania|virginia|maryland|connecticut|massachusetts|california|florida|texas|georgia|michigan|wisconsin|missouri|kentucky|tennessee|north carolina|south carolina|delaware|north dakota|south dakota|alabama|alaska|arizona|arkansas|hawaii|idaho|louisiana|mississippi|montana|nevada|new hampshire|new mexico|oklahoma|rhode island|utah|west virginia|wyoming|vermont|maine|oregon|washington|colorado|minnesota|iowa|kansas|nebraska|chicago|boston|philadelphia|atlanta|seattle|detroit|cleveland|pittsburgh|milwaukee)\b/],
  ['it',/\b(campania|salerno|napoli|naples|avellino|benevento|caserta|calabria|sicily|sicilia|palermo|molise|lazio|roma|rome|tuscany|florence|firenze|lombardy|milan|milano|piedmont|turin|veneto|venice|venezia|puglia|apulia|bari|messina|catania|agrigento|basilicata|abruzzo|marche|umbria|sardinia|sardegna|emilia|liguria|genoa|genova|bologna)\b/],
  ['ch',/\b(bern|zurich|basel|geneva|aargau|lucerne)\b/],
  ['de',/\b(hesse|hessen|prussia|preussen|bavaria|bayern|wurttemberg|baden|saxony|saxe|hanover|westphalia|rhineland|alsace|palatinate|franconia|swabia|berlin|hamburg|munich|munchen|frankfurt|nuremberg|cologne)\b/],
  ['at',/\b(styria|steiermark|tyrol|tirol|salzburg|vienna|wien|graz)\b/],
  ['be',/\b(antwerp|brussels|bruxelles|ghent|bruges)\b/],
  ['nl',/\b(dutch|utrecht|gelderland|brabant|flanders|amsterdam|rotterdam)\b/],
  ['fr',/\b(french|paris|normandy|lorraine|burgundy|aquitaine|champagne|lyon|marseille)\b/],
  ['pl',/\b(polish|silesia|galicia|pomerania|warsaw|krakow|gdansk)\b/],
  ['ie',/\b(dublin|cork|galway|limerick|kerry|mayo|donegal|tipperary|kilkenny)\b/],
  ['gb',/\b(london|edinburgh|glasgow|manchester|liverpool|birmingham|belfast|cardiff|yorkshire|lancashire|cornwall|devon)\b/],
  ['ca',/\b(ontario|quebec|nova scotia|new brunswick|british columbia|alberta|manitoba|saskatchewan|newfoundland|toronto|montreal|vancouver|ottawa)\b/],
  ['pt',/\b(portuguese|lisbon|lisboa|porto|azores|acores|madeira)\b/],
  ['ve',/\b(caracas|maracaibo|zulia|merida|aragua|anzoategui|bolivar|sucre|miranda|carabobo)\b/],
  ['es',/\b(madrid|seville|sevilla|andalusia|andalucia|barcelona|catalonia|bilbao|granada|toledo|triana|castile|asturias)\b/],
  ['mx',/\b(oaxaca|veracruz|jalisco|guadalajara|monterrey|puebla|yucatan|chihuahua|guanajuato|michoacan|sonora|sinaloa|chiapas)\b/],
  ['au',/\b(new south wales|victoria|queensland|tasmania|sydney|melbourne|brisbane|perth|adelaide)\b/],
  ['nz',/\b(auckland|wellington|christchurch|otago)\b/],
  ['se',/\b(stockholm|gothenburg|malmo|smaland|skane)\b/],
  ['no',/\b(oslo|bergen|trondheim|stavanger|telemark)\b/],
  ['dk',/\b(copenhagen|kobenhavn|jutland|aarhus)\b/],
  ['jp',/\b(tokyo|edo|osaka|kyoto|yokohama|hiroshima|okinawa|hokkaido)\b/],
  ['cn',/\b(beijing|shanghai|guangdong|canton|fujian|guangzhou|sichuan|zhejiang)\b/],
  ['pk',/\b(lahore|karachi|rawalpindi|islamabad|sindh)\b/],
  ['bd',/\b(dhaka|dacca|chittagong|sylhet)\b/],
  ['in',/\b(punjab|gujarat|mumbai|bombay|delhi|calcutta|kolkata|madras|chennai|kerala|tamil nadu|bengal)\b/],
  ['ph',/\b(manila|cebu|luzon|iloilo|cavite|davao|ilocos|visayas|mindanao|bulacan|pampanga|batangas|laguna|negros|pangasinan|baguio|zamboanga)\b/],
  ['br',/\b(sao paulo|rio de janeiro|bahia|minas gerais)\b/],
  ['ar',/\b(buenos aires|cordoba|rosario|mendoza)\b/],
  ['co',/\b(bogota|medellin|antioquia|cartagena|cali)\b/],
  ['lb',/\b(beirut|mount lebanon|tripoli)\b/],
  ['sy',/\b(damascus|aleppo)\b/],
  ['ps',/\b(jerusalem|gaza|nablus|jaffa|haifa)\b/],
  ['eg',/\b(cairo|alexandria|dakahlia)\b/],
  ['iq',/\b(baghdad|basra|mosul)\b/],
  ['ir',/\b(tehran|isfahan|shiraz)\b/],
  ['jo',/\b(amman)\b/],
  ['sa',/\b(riyadh|jeddah|mecca|medina)\b/],
  ['tr',/\b(istanbul|constantinople|izmir|smyrna|ankara)\b/],
  ['is',/\b(reykjavik)\b/],
  ['ru',/\b(moscow|st\.? petersburg|saint petersburg|leningrad|petrograd|stalingrad|volgograd|sverdlovsk|yekaterinburg|siberia|ussr|soviet union)\b/],
  ['ua',/\b(kyiv|kiev|odessa|lviv|kharkiv)\b/],
  ['cz',/\b(prague|praha|brno)\b/],
  ['hu',/\b(budapest|debrecen)\b/],
  ['gr',/\b(athens|thessaloniki|crete|peloponnese)\b/]
];
const _CAUCASUS_GE=/\b(tbilisi|batumi|kutaisi|rustavi|gori|sukhumi|zugdidi|telavi|poti|tiflis|adjara|imereti|kakheti|abkhazia|samegrelo|guria|kartli|caucasus)\b/;
function countryOfPlace(raw){
  const s=fold(raw||'').trim();
  if(!s)return 'unk';
  for(const [code,rx] of EXTRA_CO){if(rx.test(s))return code}
  const parts=s.split(/[,،、，]/).map(p=>p.trim()).filter(Boolean);
  const tail=parts[parts.length-1]||s;
  if(tail==='island')return 'is';
  if(tail==='georgia'&&parts.length>=2&&!_CAUCASUS_GE.test(s))return 'us';
  if((tail==='korea'||tail==='joseon'||tail==='british india'||tail==='russian empire')&&parts.length>=2){const pre=parts.slice(0,-1).join(', ');for(const [code,rx] of CO_EXACT_RX){if(rx.test(pre))return code}for(const [code,rx] of CO_REGION_RX){if(rx.test(pre))return code}}
  for(const [code,rx] of CO_EXACT_RX){if(rx.test(tail))return code}
  for(const [code,rx] of CO_EXACT_RX){if(rx.test(s))return code}
  for(const [code,rx] of CO_REGION_RX){if(rx.test(s))return code}
  if(/\bottoman empire\b/.test(s))return 'tr';
  return 'unk';
}
function originOf(n){
  if(n._co)return n._co;
  const c=countryOfPlace(n.bp||'');
  return n._co=(c!=='unk'?c:countryOfPlace(n.pl||''));
}
function fmtMigration(orig,dest,plain){
  const fc=countryOfPlace(orig),tc=countryOfPlace(dest);
  const ff=(COUNTRIES[fc]||[])[0]||'',tf=(COUNTRIES[tc]||[])[0]||'';
  const oTxt=orig?((ff?ff+' ':'')+(plain?orig:esc(orig))):'';
  const dTxt=dest?((tf?tf+' ':'')+(plain?dest:esc(dest))):'';
  if(oTxt&&dTxt)return plain?`${oTxt} → ${dTxt}`:`${oTxt} &rarr; ${dTxt}`;
  return dTxt||oTxt;
}
const AVA_PH_SVG='<svg viewBox="0 0 40 40" fill="none" aria-hidden="true"><circle cx="20" cy="20" r="17.2" stroke="currentColor" stroke-opacity=".2" stroke-width=".85"/><circle cx="20" cy="15.2" r="5.6" fill="currentColor" fill-opacity=".68"/><path d="M9.5 34.8c1.1-6.2 5.2-9.6 10.5-9.6s9.4 3.4 10.5 9.6" fill="currentColor" fill-opacity=".54"/></svg>';
function avaHtml(n,cls,alt='',extra=''){
  if(n&&n.img&&!String(n.img).startsWith('documents/places/'))return `<img class="${cls}" src="${esc(th(n.img))}" alt="${esc(alt)}"${extra}>`;
  return `<span class="${cls} ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
}
// People are shown four ways, chosen by room: a name in a sentence, a chip, a one-line row, or a card.
// Chips and rows carry class "pp" so they open the same preview card as a name in a story.
function lifeHtml(n,withAge=false){
  const born=flagHtml(n,true)+esc(n.bt);
  if(n.lv)return n.bt?`${tr('born','n.')} ${born}`:'';
  const died=deathFlagHtml(n,true)+esc(n.dt);
  const age=withAge?fmtAge(calcAge(n,n.dd||n.dt,n.d)):'';
  if(n.bt&&n.dt)return `${born} &ndash; ${died}${age?` · ${esc(age)}`:''}`;
  return n.bt?`${tr('born','n.')} ${born}`:n.dt?`${tr('died','f.')} ${died}`:'';
}
const faceHtml=(i,cls)=>avaHtml(N[i],cls,'',' loading="lazy" decoding="async"');
function ppChip(i,{label,cls='chip',attr=`data-go="${esc(i)}"`,extra=''}={}){
  return `<button type="button" class="${cls} pp pp-chip" ${attr}>${faceHtml(i,'ava-xs')}<span>${label||esc(dispName(i))}</span>${extra}</button>`;
}
// sub and right are HTML
function ppRow(i,{attr=`data-go="${esc(i)}"`,cls='',sub='',right=''}={}){
  return `<button type="button" class="pp pp-row ${cls}" ${attr}>${faceHtml(i,'ava-sm')}<span class="pp-n"><span class="pp-nm">${esc(dispName(i))}</span>${nativeHtml(i)}${sub?`<small>${sub}</small>`:''}</span>${right?`<span class="pp-m">${right}</span>`:''}</button>`;
}
// The body of a card: face, name, relation, lifespan with age
const nativeHtml=i=>N[i]&&N[i].nn?`<span class="native" dir="auto"${N[i].nn.l?` lang="${esc(N[i].nn.l)}"`:''}>${esc(N[i].nn.t)}</span>`:'';
const heritageWords=n=>[n.nn?n.nn.t:'',...(n.hp||[]).map(x=>x[1]),...(n.lt||[]).map(x=>x.join(' ')),n.bpn||'',n.dpn||'',
  // moves carry the current name of old cities in their last, optional field
  ...(n.ev||[]).map(r=>{const m=r[r.length-1];return `${m?.now||''} ${m?.fnow||''}`.trim()})].join(' ');
function ppCardInner(i,extra=''){
  const r=rel(i);
  return avaHtml(N[i],'pp-av')+`<div><b>${esc(dispName(i))}</b>${nativeHtml(i)}${[r?esc(r):'',lifeHtml(N[i],true),extra?esc(extra):''].filter(Boolean).join('<br>')}</div>`;
}
/* Before 1947 "British India" covered what are now several countries, so no one modern flag is right */
const preSplit=(place,year)=>year>0&&year<1947&&/british (india|raj)|(bombay|madras|bengal) presidency/i.test(place||'');
function birthFlag(n){
  if(!n||preSplit(n.bp,n.b))return null;
  const co=originOf(n);
  if(co==='unk'||!COUNTRIES[co]||!COUNTRIES[co][0])return null;
  return {code:co,flag:COUNTRIES[co][0],name:tr(COUNTRIES[co][1],COUNTRIES[co][2])};
}
function flagHtml(n,lead=false){
  const bf=birthFlag(n);
  if(!bf)return '';
  const lbl=tr(`Born in ${bf.name}`,`Nacido/a en ${bf.name}`);
  return `<span class="${lead?'bflag-lead':'bflag'}" title="${esc(lbl)}" aria-label="${esc(lbl)}">${bf.flag}</span>`;
}
function deathFlagHtml(n,lead=false){
  if(!n||!n.dp||preSplit(n.dp,n.d))return '';
  const dc=countryOfPlace(n.dp),co=COUNTRIES[dc];
  if(!co||!co[0])return '';
  const lbl=tr(`Died in ${co[1]}`,`Falleció en ${co[2]}`);
  return `<span class="${lead?'bflag-lead':'bflag'}" title="${esc(lbl)}" aria-label="${esc(lbl)}">${co[0]}</span>`;
}
function lifeFlagHtml(n){
  const l=life(n),bf=birthFlag(n);
  if(!bf)return esc(l);
  if(n.bt)return flagHtml(n,true)+esc(l);
  const bornTag=`${tr('born','n.')}${flagHtml(n)}`;
  return l?`${esc(l)} · ${bornTag}`:bornTag;
}
function cellFill(id,st,branchCol,isNeutralParent){
  const keys=cellLegKeys(id,st,branchCol,isNeutralParent);
  for(const k of keys)visLeg.set(k,(visLeg.get(k)||0)+1);
  if(legFilter&&!keys.includes(legFilter))return 'var(--cr-none)';
  const k=legFilter||keys[0];
  if(colorBy==='confidence'){
    return k==='confirmed'?'var(--st-conf)':k==='probable'?'var(--st-prob)':k==='public'?'var(--st-pub)':'var(--st-unp)';
  }
  if(colorBy==='country')return countryColor(k);
  if(colorBy==='media')return mediaColorOf(k);
  if(colorBy==='career'){
    if(legFilter==='none')return 'var(--cr-other)';
    return `var(--cr-${k||'none'})`;
  }
  if(isNeutralParent)return 'var(--card)';
  return branchCol!==undefined?`var(--c${branchCol})`:'var(--card)';
}
const COLOR_OPTS=[
  ['branch','Branch','Rama','Family branch','Rama familiar'],
  ['confidence','Confidence','Confianza','Confidence','Confianza'],
  ['country','Country','País','Birth country','País de nacimiento'],
  ['media','Records','Registros','Records & photos','Registros y fotos'],
  ...(HAS_CAREERS?[['career','Career','Carrera','Career category','Categoría laboral']]:[])
];
const genStatsCache=new Map();
function genStats(rootId){
  if(genStatsCache.has(rootId))return genStatsCache.get(rootId);
  const u=anc[rootId]||(anc[rootId]=up(rootId)),byG=[];let maxG=0;
  for(const [id,d] of u){if(d===0)continue;byG[d]=(byG[d]||0)+1;if(d>maxG)maxG=d}
  let cum=0;const cumByG=[0];
  for(let g=1;g<=maxG;g++){cum+=(byG[g]||0);cumByG[g]=cum}
  const res={byG,cumByG,maxG,total:cum};genStatsCache.set(rootId,res);return res;
}
function toggleLegMenu(on){
  const el=$('leg-menu'),btn=$('leg-cb-btn');
  if(!el||!btn)return;
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){toggleOpts(false);toggleFfPop(false);toggleMePop(false)}
  el.classList.toggle('on',next);
  btn.setAttribute('aria-expanded',String(next));
}
function toggleOpts(on){
  const el=$('opts'),btn=$('optbtn');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next)toggleLegMenu(false);
  el.classList.toggle('on',next);
  btn.setAttribute('aria-expanded',String(next));
  btn.classList.toggle('on',next);
  if(next)requestAnimationFrame(()=>{const gp=$('opt-gaps')?.querySelector('.pill');if(gp)syncSlider(gp,true)});
}
function renderOpts(){
  const st=genStats(focus),sl=$('genslider'),cur=Math.max(1,Math.min(gens,st.maxG||1));
  const multi=st.maxG>1;
  sl.hidden=!multi;$('gscale').hidden=!multi;$('gspark').hidden=!st.maxG;
  if(multi){sl.min=1;sl.max=st.maxG;sl.value=cur}
  const shown=st.cumByG[cur]||0;
  $('gen-val').textContent=st.total?tr(`${cur} gen · ${shown} of ${st.total} people`,`${cur} gen. · ${shown} de ${st.total} personas`):tr('No ancestors recorded','Sin antepasados registrados');
  $('gen-max').textContent=tr(`${st.maxG} gen (all)`,`${st.maxG} gen. (todo)`);
  const peak=Math.max(1,...st.byG.slice(1).filter(Boolean));
  let bars='';
  for(let g=1;g<=st.maxG;g++){
    const c=st.byG[g]||0,h=c?Math.max(14,Math.round(Math.sqrt(c/peak)*100)):6;
    bars+=`<i class="${g<=cur?'on':''}" style="height:${h}%" title="${tr(`Gen ${g}: ${c} people`,`Gen. ${g}: ${c} personas`)}"></i>`;
  }
  $('gspark').innerHTML=bars;
  $('optlbl').textContent=tr('Display','Vista');
  const tchips=[],home=homeFocus();
  if(focus&&focus!==home&&N[focus]){
    const cn=dispName(focus),nm=cn.length>18?shortName(focus):cn;
    tchips.push(`<button type="button" class="fchip fchip-focus" data-tclr="focus" title="${esc(tr('Back to ','Volver a ')+first(home))}"><span class="fchip-lbl">${esc(nm)}</span> <span class="fx" aria-hidden="true">&times;</span></button>`);
  }
  if(multi&&cur!==Math.min(DEF_GENS,st.maxG))tchips.push(`<button type="button" class="fchip" data-tclr="gens">${cur} ${tr('gen','gen.')} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if(layout==='tree'&&(descExp.size>0||famExp.size>0))tchips.push(`<button type="button" class="fchip" data-tclr="fam">${tr('Extended','Extendida')} <span class="fx" aria-hidden="true">&times;</span></button>`);
  if($('tree-chips'))$('tree-chips').innerHTML=tchips.join('');
  const gp=$('opt-gaps-pill');
  if(gp){
    const curMode=!isResearchOn()?'off':(gapFilter==='all'?'all':'active');
    const lbls={off:tr('Off','Ocultas'),active:tr('Active','Activas'),all:tr('All','Todas')};
    gp.querySelectorAll('button').forEach(b=>{
      const k=b.dataset.gf;
      b.textContent=lbls[k]||b.textContent;
      const on=k===curMode;
      b.classList.toggle('on',on);
      b.setAttribute('aria-pressed',String(on));
    });
    if($('gaps-help')){
      $('gaps-help').textContent=curMode==='off'
        ?tr('Hidden — showing family tree only.','Ocultas — mostrando solo el árbol familiar.')
        :curMode==='active'
          ?tr('Showing Not researched & In progress only.','Mostrando solo Sin investigar y En curso.')
          :tr('Showing all 4 statuses — tap any status in the legend to filter.','Mostrando los 4 estados — toca cualquiera en la leyenda para filtrar.');
    }
    requestAnimationFrame(()=>syncSlider(gp));
  }
  if($('opt-br-wrap')){$('opt-br-wrap').hidden=layout!=='tree';const on=descExp.size>0||famExp.size>0;$('opt-fam').innerHTML=`<button data-fm="0" class="${!on?'on':''}">${tr('Direct line','Línea directa')}</button><button data-fm="1" class="${on?'on':''}">${tr('Show children & siblings','Mostrar hijos y hermanos')}</button>`}
}
