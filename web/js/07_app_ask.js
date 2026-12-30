function renderTabs(){
  $('tabs').innerHTML=TABS.map(([k,en,es])=>`<button data-tab="${k}" class="${view===k?'on':''}" aria-current="${view===k?'page':'false'}">${esc(tr(en,es))}</button>`).join('');
  requestAnimationFrame(()=>syncSlider($('tabs'),true));
}
function applyLang(){
  if(!HAS_ES)lang='en';
  document.documentElement.lang=lang;
  document.title=tr('Family Tree','Árbol Familiar');
  $('home').textContent=tr('Family Tree','Árbol Familiar');
  if($('mebtn'))$('mebtn').title=HAS_ES?tr('View as & language settings','Ver como e idioma'):'View as & settings';
  if($('og-lang'))$('og-lang').hidden=!HAS_ES;
  if($('l-lang'))$('l-lang').textContent=tr('Language','Idioma');
  document.querySelectorAll('#opt-lang button').forEach(b=>b.classList.toggle('on',b.dataset.lang===lang));
  if($('l-rcues'))$('l-rcues').textContent=tr('Research clues','Pistas de investigación');
  if($('opt-rcues')){
    const rb=$('opt-rcues').querySelectorAll('button');
    if(rb[0]){rb[0].textContent=tr('Off (clean)','No (vista limpia)');rb[0].classList.toggle('on',!isResearchOn())}
    if(rb[1]){rb[1].textContent=tr('On (show leads)','Sí (mostrar pistas)');rb[1].classList.toggle('on',isResearchOn())}
  }
  if($('rcues-help'))$('rcues-help').textContent=tr('Show open leads, exhausted archives, and where family help is needed across the site.','Muestra líneas sin investigar, archivos agotados y dónde la familia puede ayudar.');
  requestAnimationFrame(()=>{if(HAS_ES)syncSlider($('opt-lang'));syncSlider($('opt-rcues'))});
  $('srchlbl').textContent=tr('Search','Buscar');
  $('open').setAttribute('aria-label',tr('Search','Buscar'));
  if($('find-t'))$('find-t').textContent=tr('Search','Buscar');
  if($('find-sub'))$('find-sub').textContent=tr('Names, towns, years, or jobs','Nombres, lugares, años u oficios');
  $('me-t').textContent=tr('View relationships as','Ver parentescos como');
  $('me-sub').textContent=tr('Pick yourself or any relative to see how everyone connects to you.','Elígete a ti o a cualquier familiar para ver cómo se conectan contigo.');
  $('meq').placeholder=tr('Search any name…','Buscar cualquier nombre…');
  $('me-rst-btn').textContent=(authPid&&N[authPid])?tr('Reset to ','Volver a ')+first(authPid):tr('Reset to default','Restablecer');
  $('signout').textContent=tr('Sign out','Cerrar sesión');
  $('l-gens').textContent=tr('Generations','Generaciones');
  $('gen-min').textContent=tr('1 gen','1 gen.');
  $('l-gaps').textContent=tr('Missing parents','Padres faltantes');
  $('l-ext').textContent=tr('Extended family','Familia extendida');
  $('ly-fan').textContent=tr('Fan','Abanico');
  $('ly-tree').textContent=tr('Classic','Clásico');
  $('fit').textContent=tr('Fit','Ajustar');
  $('l-mbr').textContent=tr('Family branch','Rama familiar');
  $('mq').placeholder=tr("Or search any person's line…",'O busca la línea de alguien…');
  $('l-mborn').textContent=tr('Time period','Período');
  $('l-msh').textContent=tr('Places shown','Lugares mostrados');
  if($('l-mlay'))$('l-mlay').textContent=tr('Map display','Mostrar en el mapa');
  if($('mopt-title'))$('mopt-title').textContent=tr('Filters','Filtros');
  if($('mt-lbl'))$('mt-lbl').textContent=tr('Through','Hasta');
  if($('mt-play'))$('mt-play').setAttribute('aria-label',tlPlaying?tr('Pause','Pausar'):tr('Play through time','Reproducir a través del tiempo'));
  if($('mt-spd')){$('mt-spd').title=tr('Playback speed','Velocidad de reproducción');$('mt-spd').setAttribute('aria-label',tr('Playback speed','Velocidad de reproducción'))}
  if($('mt-rec')){$('mt-rec').title=_recActive?tr('Stop recording & download','Detener y descargar'):tr('Record & download video','Grabar y descargar video');$('mt-rec').setAttribute('aria-label',tr('Record and download video','Grabar y descargar video'))}
  if($('mt-x')){$('mt-x').title=tr('Reset to today','Restablecer a hoy');$('mt-x').setAttribute('aria-label',tr('Reset playback','Restablecer reproducción'))}
  if($('mjourlbl'))$('mjourlbl').textContent=tr('Journeys','Rutas');
  if($('mplaylbl'))$('mplaylbl').textContent=tr('Play','Reproducir');
  if($('map-cv'))$('map-cv').setAttribute('aria-label',tr('Map of family places','Mapa de lugares familiares'));
  if($('maptime'))$('maptime').setAttribute('aria-label',tr('Playback through time','Reproducción a través del tiempo'));
  if($('mapopts'))$('mapopts').setAttribute('aria-label',tr('Map filters','Filtros del mapa'));
  if($('reg-pop'))$('reg-pop').setAttribute('aria-label',tr('Select region','Seleccionar región'));
  $('m-rst').textContent=tr('Reset filters','Restablecer filtros');
  $('mfit').textContent=tr('Fit','Ajustar');
  $('q').placeholder=tr('Search a name, town, or year','Buscar un nombre, lugar o año');
  $('lb-x').innerHTML='&times; '+tr('Close','Cerrar');
  $('lb-open').innerHTML=tr('Open original','Abrir original')+' &#8599;';
  $('lb-ext').innerHTML=tr('Original archive','Archivo original')+' &#8599;';
  if($('me-priv-lbl'))$('me-priv-lbl').textContent=tr('Data privacy','Privacidad de datos');
  if($('me-welc')){const wc=D.W&&D.W[lang==='es'?'es':'en'];$('me-welc').hidden=!D.W;if(wc&&$('me-welc-lbl'))$('me-welc-lbl').textContent=wc.menuLabel||tr('Welcome guide','Guía de bienvenida')}
  if($('welcome')&&$('welcome').classList.contains('on'))renderWelcome();
  if($('asklbl'))$('asklbl').textContent=tr('Ask','Preguntar');
  if($('ask-t'))$('ask-t').textContent=tr('Ask the Tree','Pregunta al árbol');
  if($('ask-clr'))$('ask-clr').textContent=tr('Clear','Limpiar');
  if($('ask-in'))$('ask-in').placeholder=tr('Ask anything about the family…','Pregunta lo que quieras sobre la familia…');
  for(const k in relCache)delete relCache[k];
  renderTabs();renderRegions();renderMeBtn();renderOpts();renderFfBtn();
  if($('ffpop').classList.contains('on'))renderFfPop();
  if($('askpanel').classList.contains('on'))renderAsk();
  built.t=0;built.o=0;built.s=0;
  if(view==='tree'){drawChart();mark()}
  else if(view==='story'){renderStoryReader(activeStoryCh);built.s=1}
  else if(view==='timeline'){timeline();built.t=1}
  else if(view==='places'){drawMap()}
  else if(view==='overview'){overview();built.o=1}
  if($('find').classList.contains('on'))hits();
  if(sel&&$('panel').classList.contains('on'))panel(sel,activePt,activePlf,activePmf);
  else if(activeFlist&&$('panel').classList.contains('on')){const [k,t]=activeFlist.split(':');if(k==='careers')renderCareersDrawer(t,false);else renderFactListPanel(k,t)}
  if($('lb').classList.contains('on'))showLb(0);
  syncUrl();
}
function parseHash(){
  const raw=location.hash.slice(1);
  const qi=raw.indexOf('?');
  const path=qi>=0?raw.slice(0,qi):raw;
  const qs=qi>=0?new URLSearchParams(raw.slice(qi+1)):new URLSearchParams();
  const [vRaw,pRaw]=path.split('/');
  let v=TABS.some(t=>t[0]===vRaw)?vRaw:'tree';
  if(vRaw==='map'){v='places'}
  if(vRaw==='records'){v='overview';qs.set('tab','records')}
  else if(vRaw==='overview'&&qs.get('st')==='1'){v='story'}
  let p=null;
  if(pRaw){try{const dp=decodeURIComponent(pRaw);if(N[dp])p=dp}catch{}}
  return {v,p,qs};
}
function buildHash(v,p,drawer){
  const qs=new URLSearchParams();
  if(me&&me!==defaultMe())qs.set('me',me);
  if(v==='tree'){
    if(focus&&focus!==homeFocus())qs.set('focus',focus);
    if(layout!=='radial')qs.set('ly',layout);
    if(colorBy!=='branch')qs.set('cb',colorBy);
    if(legFilter)qs.set('lf',legFilter);
    if(gens!==DEF_GENS)qs.set('g',String(gens));
    if(isResearchOn())qs.set('rcues','1');
    else if(rcuesPref==='off')qs.set('rcues','0');
  }else if(v==='places'){
    if(curReg)qs.set('reg',curReg);
    if(mapReady&&!(drawer&&drawer.fly)){qs.set('lat',M.lat.toFixed(2));qs.set('lon',M.lon.toFixed(2));qs.set('k',M.k.toFixed(1))}
    if(mapBranch!=='all'){const br=mapBranch==='one'?onlyId:mapBranch;if(br)qs.set('br',br)}
    if(mapMinYr!==null)qs.set('y0',String(mapMinYr));
    if(mapMaxYr!==null)qs.set('y1',String(mapMaxYr));
    if(mapEndpoints)qs.set('ep','1');
    if(showArcs)qs.set('arcs','1');
    if(showHeat)qs.set('heat','1');
    if(!showPhotoPins)qs.set('photos','0');
  }else if(v==='timeline'){
    if(tlView==='stories')qs.set('tlv','stories');
    if(tmode!=='anc')qs.set('tm',tmode);
    if(tkind!=='all')qs.set('tk',tkind);
    if(tdir!=='asc')qs.set('dir',tdir);
    if(tlLine)qs.set('line',tlLine);
    if(tlMaxYr)qs.set('max',String(tlMaxYr));
    if(tlConfOnly)qs.set('conf','1');
  }else if(v==='overview'){
    if(ovMode==='records'){
      qs.set('tab','records');
      if(rmode!=='gal')qs.set('rm',rmode);
      if(gkind!=='all')qs.set('gk',gkind);
      if(galLine)qs.set('line',galLine);
    }else if(ovMode==='research'&&isResearchOn()){
      qs.set('tab','research');
    }
  }else if(v==='story'){
    if(storyFilter==='all'){
      const {mine,ext}=buildPersonalChapters(storyMe());
      if(mine.length>0&&ext.length>0)qs.set('sf','all');
    }
    if(activeStoryCh)qs.set('ch',activeStoryCh);
  }
  if($('lb')&&$('lb').classList.contains('on')&&lbList[lbIdx]&&lbList[lbIdx].u){
    qs.set('doc',lbList[lbIdx].u);
    if(lbTab==='text')qs.set('dt','text');
  }
  const dr=drawer||{place:activePlace,flist:activeFlist,gap:activeGap,pt:activePt,plf:activePlf,pmf:activePmf};
  if(p){if(dr.pt)qs.set('pt',dr.pt);if(dr.plf&&dr.pt==='life')qs.set('plf',dr.plf);if(dr.pmf&&dr.pt==='media')qs.set('pmf',dr.pmf)}
  else{
    if(v==='places'&&dr.place)qs.set('place',dr.place);
    else if(dr.flist)qs.set('flist',dr.flist);
    else if(v==='tree'&&dr.gap)qs.set('gap',dr.gap);
  }
  const q=qs.toString();
  return '#'+v+(p?'/'+encodeURIComponent(p):'')+(q?'?'+q:'');
}
function syncUrl(){
  if(!view)return;
  const h=buildHash(view,sel);
  if(location.hash!==h){try{history.replaceState(null,'',h)}catch{}}
}
function schedUrlSync(){
  clearTimeout(urlSyncTm);
  urlSyncTm=setTimeout(syncUrl,240);
}
function go(v,p=null,drawer=null){
  const dr=p?{place:null,flist:null,gap:null,pt:null}:(drawer||{place:null,flist:null,gap:null,pt:null});
  const h=buildHash(v,p,dr);
  if(location.hash!==h){depth++;location.hash=h}
  else render();
}
function render(){
  const {v,p,qs}=parseHash();
  const qMe=qs.get('me');
  if(qMe&&N[qMe]&&qMe!==me){me=qMe;renderMeBtn();renderFfBtn()}
  const prevRc=rcuesPref;
  if(qs.has('rcues'))rcuesPref=qs.get('rcues')==='1'?'on':'off';
  else if(qs.has('gaps'))rcuesPref=qs.get('gaps')==='0'?'off':'on';
  const rcChanged=rcuesPref!==prevRc;
  if(rcChanged){
    if(!isResearchOn()&&(legFilter==='__gap_open'||legFilter==='__gap_exh'))legFilter=null;
    if(!isResearchOn()&&ovMode==='research')ovMode='dash';
    if(v!=='tree')treeDirty=true;
    built.o=0;built.s=0;
    syncRcuesUi();
  }

  const viewChanged=v!==view;
  if(viewChanged){
    if(view==='places'){hideMapHover();if(tlPlaying)stopTimeLapse(false);toggleMapOpts(false);if($('reg-pop'))$('reg-pop').classList.remove('on');if($('reg-dd-btn'))$('reg-dd-btn').setAttribute('aria-expanded','false')}
    if(view==='tree')toggleOpts(false);
    view=v;
    document.querySelectorAll('.view').forEach(e=>e.classList.toggle('on',e.id==='v-'+v));
    if($('tlscrub'))$('tlscrub').classList.toggle('on',v==='timeline');
    document.querySelectorAll('[data-tab]').forEach(b=>{b.classList.toggle('on',b.dataset.tab===v);b.setAttribute('aria-current',b.dataset.tab===v?'page':'false')});
    requestAnimationFrame(()=>syncSlider($('tabs')));
  }

  if(v==='tree'){
    const prevFocus=focus,prevLy=layout,prevCb=colorBy,prevLf=legFilter,prevG=gens;
    const qF=qs.get('focus');
    if(qF&&N[qF])focus=qF;
    else if(!viewChanged&&!qs.has('focus'))focus=homeFocus();
    const qLy=qs.get('ly');if(qLy==='radial'||qLy==='tree')layout=qLy;
    const qCb=qs.get('cb');if(['branch','confidence','country','media'].includes(qCb)||(qCb==='career'&&HAS_CAREERS))colorBy=qCb;
    const qLf=qs.get('lf')||(colorBy==='career'?qs.get('cf'):null);
    legFilter=qLf||null;
    if(qs.has('g')){const g=+qs.get('g');if(g>=1&&g<=20)gens=g}
    if(viewChanged||treeDirty||focus!==prevFocus||layout!==prevLy||colorBy!==prevCb||legFilter!==prevLf||gens!==prevG||rcChanged){
      const needFit=viewChanged||treeDirty||focus!==prevFocus||layout!==prevLy;
      if(focus!==prevFocus)treeExp=null;
      treeDirty=false;
      drawChart(true);kin();renderOpts();if(needFit)fit(false);
    }
  }else if(v==='timeline'){
    const rawTm=qs.get('tm');
    const nTm=rawTm==='all'?'all':'anc';
    const rawTk=qs.get('tk')||'all';
    const nTk=rawTk==='arrived'?'migrated':rawTk;
    const nDir=qs.get('dir')==='desc'?'desc':(qs.get('dir')==='asc'?'asc':tdir);
    const nLine=qs.get('line')&&N[qs.get('line')]?qs.get('line'):null;
    const nMax=qs.has('max')&&+qs.get('max')?+qs.get('max'):null;
    const nConf=qs.get('conf')==='1';
    const nTlv=qs.get('tlv')==='stories'?'stories':'events';
    if(nTlv!==tlView||nTm!==tmode||nTk!==tkind||nDir!==tdir||nLine!==tlLine||nMax!==tlMaxYr||nConf!==tlConfOnly){
      tlView=nTlv;tmode=nTm;tkind=nTk;tdir=nDir;tlLine=nLine;tlMaxYr=nMax;tlConfOnly=nConf;built.t=0;
    }
    if(!built.t){timeline();built.t=1}
  }else if(v==='overview'){
    const rawTab=qs.get('tab');
    const nOv=rawTab==='records'?'records':(rawTab==='research'&&isResearchOn()?'research':'dash');
    const nRm=qs.get('rm')==='src'?'src':'gal';
    const nGk=qs.get('gk')||'all';
    const nLine=qs.get('line')&&N[qs.get('line')]?qs.get('line'):null;
    if(nOv!==ovMode||(nOv==='records'&&(nRm!==rmode||nGk!==gkind||nLine!==galLine))){
      ovMode=nOv;
      if(nOv==='records'){rmode=nRm;gkind=nGk;galLine=nLine}
      built.o=0;
    }
    if(!built.o){overview();built.o=1}
  }else if(v==='story'){
    const qSf=qs.get('sf')==='all'?'all':'mine';
    const qCh=qs.get('ch')||pendingStoryCh;
    if(qSf!==storyFilter){storyFilter=qSf;built.s=0}
    if(!built.s){
      if(qCh)activeStoryCh=qCh;
      renderStoryReader(qCh);pendingStoryCh=null;
      built.s=1;
    }else if(qCh&&(qCh!==activeStoryCh||pendingStoryCh)){
      pendingStoryCh=null;
      if($('ch-'+qCh))jumpToStoryCh(qCh,false);
      else{activeStoryCh=qCh;renderStoryReader(qCh)}
    }
  }else if(v==='places'){
    const qReg=qs.get('reg');
    if(qReg&&REG[qReg])curReg=qReg;
    const qBr=qs.get('br');
    if(qBr&&N[qBr]){
      const std=mapBranches().some(([k])=>k===qBr);
      if(std){mapBranch=qBr;onlyId=null}else{onlyId=qBr;mapBranch='one'}
    }else if(qs.has('br')||viewChanged||!built.m){mapBranch='all';onlyId=null}
    mapMinYr=qs.has('y0')&&isFinite(+qs.get('y0'))?+qs.get('y0'):null;
    mapMaxYr=qs.has('y1')&&isFinite(+qs.get('y1'))?+qs.get('y1'):null;
    mapEndpoints=qs.get('ep')==='1';
    showArcs=qs.get('arcs')==='1';
    showHeat=qs.get('heat')==='1';
    showPhotoPins=qs.get('photos')!=='0';
    const hasCam=qs.has('lat')&&qs.has('lon')&&qs.has('k')&&isFinite(+qs.get('lat'))&&isFinite(+qs.get('lon'))&&isFinite(+qs.get('k'));
    if(hasCam){
      built.m=1;
      stopMapAnim();
      M=clampMap({lat:+qs.get('lat'),lon:+qs.get('lon'),k:+qs.get('k')});
      if($('regions')){document.querySelectorAll('#regions button').forEach(x=>x.classList.toggle('on',x.dataset.reg===curReg));requestAnimationFrame(()=>syncSlider($('regions'),true))}
      if($('reg-dd-lbl'))$('reg-dd-lbl').textContent=tr(...(REG_LBL[curReg]||[curReg,curReg]));
      if($('reg-pop'))$('reg-pop').querySelectorAll('button').forEach(x=>x.classList.toggle('on',x.dataset.reg===curReg));
      drawMap(false,false);
    }else if(!built.m){
      built.m=1;curReg='World';renderRegions();drawMap(false,false);fitMapPins(false);
    }else if(viewChanged){
      drawMap(false,true);if($('regions'))requestAnimationFrame(()=>syncSlider($('regions'),true));
    }else{
      drawMap(false,false);
    }
  }

  if(p){
    document.body.classList.toggle('place-open',v==='places');
    activePlace=null;activeFlist=null;activeGap=null;activePt=qs.get('pt')||null;activePlf=qs.get('plf')||null;activePmf=qs.get('pmf')||null;
    panel(p,activePt,activePlf,activePmf);
  }else if(v==='places'&&qs.get('place')){
    const pl=qs.get('place');
    activePlace=pl;activeFlist=null;activeGap=null;activePt=null;
    let px=pins.findIndex(q=>q.name===pl||q.places.some(g=>g.name===pl));
    if(px>=0){
      const hasCam=qs.has('lat')&&qs.has('lon')&&qs.has('k');
      if(!hasCam&&pins[px].places[0]){
        const plObj=pins[px].places.find(g=>g.name===pl)||pins[px].places[0];
        const ll=plObj.ll;
        M=clampMap({lat:ll[0],lon:ll[1],k:45});
        drawMap(false,false);
        px=pins.findIndex(q=>q.name===pl||q.places.some(g=>g.name===pl));
      }
      if(px>=0){renderPinList(px);if(innerWidth>860&&pins[px])drawMap(false,false)}
      else{$('panel').classList.remove('on');document.body.classList.remove('place-open');sel=null}
    }else{$('panel').classList.remove('on');document.body.classList.remove('place-open');sel=null}
  }else if(qs.get('flist')){
    document.body.classList.remove('place-open');
    const fl=qs.get('flist'),[kind,tid]=fl.split(':');
    activeFlist=fl;activePlace=null;activeGap=null;activePt=null;
    renderFactListPanel(kind,tid);
  }else if(v==='tree'&&qs.get('gap')&&N[qs.get('gap')]){
    document.body.classList.remove('place-open');
    activeGap=qs.get('gap');activePlace=null;activeFlist=null;activePt=null;
    renderGapPanel(activeGap);
  }else{
    activePlace=null;activeFlist=null;activeGap=null;activePt=null;
    $('panel').classList.remove('on');document.body.classList.remove('place-open');sel=null;mark();
  }
  const qDoc=qs.get('doc');
  if(qDoc&&safeHref(qDoc)){
    const curU=$('lb').classList.contains('on')&&lbList[lbIdx]?lbList[lbIdx].u:null;
    if(curU!==qDoc)openLbUrl(qDoc);
    const qDt=qs.get('dt');if(qDt==='text'&&lbTab!=='text'){lbTab='text';if(lbList[lbIdx])renderLbSide(lbList[lbIdx])}
  }
}
addEventListener('hashchange',render);
function setFocus(i){focus=i;treeExp=null;treeDirty=true;built.t=0;renderOpts()}
function tap(t){toggleOpts(false);toggleLegMenu(false);if(t.dataset.exp)return toggleBranch(t.dataset.exp);if(t.dataset.fam)return toggleFam(t.dataset.fam);if(t.dataset.desc)return toggleDesc(t.dataset.desc);if(t.dataset.gap)return gapPanel(t.dataset.gap);if(t.dataset.pin!==undefined)pinList(+t.dataset.pin);else go('tree',t.dataset.i)}
document.addEventListener('click',e=>{
  const lbuEl=e.target.closest('[data-lburl]');if(lbuEl){const bx=lbuEl.dataset.lbbox?lbuEl.dataset.lbbox.split(',').map(Number):null;return openLbUrl(lbuEl.dataset.lburl,bx)}
  const lbEl=e.target.closest('[data-lb]');if(lbEl){const [src,ix]=lbEl.dataset.lb.split(':');const list=src==='p'?curMed:src==='g'?curGal:src==='pl'?placeMed:src==='st'?storyMed:featGal;return openLb(list,+ix)}
  const lbsEl=e.target.closest('[data-lbs]');if(lbsEl){const k=lbsEl.dataset.lbs,s=S[k];if(s){const {imgs}=srcMedia(s);if(imgs.length){const eu=/^https?:\/\//.test(s.u||'')?s.u:'';return openLb(imgs.map(u=>{const g=GAL.find(x=>x.u===u);return {u,t:s.t,eu:eu||(g&&g.eu)||''}}),0)}}}
  if($('opts').classList.contains('on')&&!e.target.closest('#opts')&&!e.target.closest('#optbtn'))toggleOpts(false);
  if($('leg-menu')&&$('leg-menu').classList.contains('on')&&!e.target.closest('#leg-menu')&&!e.target.closest('#leg-cb-btn'))toggleLegMenu(false);
  if($('mapopts').classList.contains('on')&&!e.target.closest('#mapopts')&&!e.target.closest('#moptbtn'))toggleMapOpts(false);
  if($('reg-pop')&&$('reg-pop').classList.contains('on')&&!e.target.closest('#reg-pop')&&!e.target.closest('#reg-dd-btn')){$('reg-pop').classList.remove('on');if($('reg-dd-btn'))$('reg-dd-btn').setAttribute('aria-expanded','false')}
  if(e.target.id==='map-scrim'){toggleMapOpts(false);return}
  if($('mepop').classList.contains('on')&&!e.target.closest('#mepop')&&!e.target.closest('#mebtn')&&!e.target.closest('#ff-sw'))toggleMePop(false);
  if(e.target.id==='priv')return togglePrivacy(false);
  if(e.target.id==='welcome')return toggleWelcome(false);
  if(e.target.id==='contrib-modal')return closeContribModal();
  const t=e.target.closest('button');if(!t)return;const d=t.dataset;
  if(t.id==='cm-close')return closeContribModal();
  if(d.ct){contribType=d.ct;document.querySelectorAll('#cm-chips button').forEach(b=>b.classList.toggle('on',b.dataset.ct===contribType));return}
  if(t.id==='cm-copy')return copyContribNote();
  if(d.rctog){
    const box=t.parentElement,sh=box&&box.querySelector('.rc-short'),fl=box&&box.querySelector('.rc-full');
    if(sh&&fl){const exp=fl.hidden;fl.hidden=!exp;sh.hidden=exp;t.setAttribute('aria-expanded',String(exp));t.textContent=exp?tr('Show less','Ver menos'):tr('Read more','Leer más')}
    return;
  }
  if(d.contrib)return openContribModal(d.contrib,d.contribCh||'');
  if(d.rc){
    rcuesPref=d.rc==='on'?'on':'off';
    try{localStorage.setItem('ft_rcues',rcuesPref)}catch{}
    if(!isResearchOn()&&(legFilter==='__gap_open'||legFilter==='__gap_exh'))legFilter=null;
    const jumpRes=isResearchOn()&&view==='overview'&&t.closest('.optin-card');
    const leftRes=!isResearchOn()&&ovMode==='research';
    if(leftRes)ovMode='dash';
    else if(jumpRes)ovMode='research';
    syncRcuesUi();
    if(view==='tree'){drawChart(false);renderOpts();mark()}else treeDirty=true;
    if(view==='places'){drawMap(false,false)}
    if(view==='overview'){
      const sv=(jumpRes||leftRes)?0:$('v-overview').scrollTop;
      overview();built.o=1;
      $('v-overview').scrollTop=sv;
    }else built.o=0;
    if(view==='story'){
      const sv=$('v-story').scrollTop;
      renderStoryReader(storyView==='book'?activeStoryCh:null);
      built.s=1;
      $('v-story').scrollTop=sv;
      if(storyView!=='book'&&activeStoryCh){
        document.querySelectorAll('.st-nav').forEach(b=>b.classList.toggle('on',b.dataset.stjump===activeStoryCh));
      }
    }else built.s=0;
    if(!isResearchOn()&&activeGap&&$('panel').classList.contains('on')){
      activeGap=null;$('panel').classList.remove('on');mark();
    }else if(sel&&$('panel').classList.contains('on')){
      const ps=$('panel').scrollTop;
      panel(sel,activePt,activePlf,activePmf);
      $('panel').scrollTop=ps;
    }
    syncUrl();return;
  }
  if(d.gf){gapFilter=d.gf;drawChart(false);renderOpts();mark();return}
  if(d.privacy){if($('welcome')&&$('welcome').classList.contains('on'))toggleWelcome(false);return togglePrivacy(true)}
  if(t.id==='priv-x')return togglePrivacy(false);
  if(d.welcome)return toggleWelcome(true);
  if(t.id==='welcome-x'||t.id==='welcome-cta')return toggleWelcome(false);
  if(d.lang){if(!HAS_ES&&d.lang!=='en')return;lang=d.lang;try{localStorage.setItem('ft_lang',lang)}catch{}applyLang();return}
  if(t.id==='askbtn'){askFocus=null;askOffer=false;return toggleAsk()}
  if(d.askp)return askAbout(d.askp);
  if(t.id==='ask-x')return toggleAsk(false);
  if(t.id==='ask-clr'){if(askAbort){askAbort.abort();askAbort=null}askBusy=false;askMsgs=[];askFocus=null;askOffer=false;askQuote=null;renderAsk();$('ask-in').focus();return}
  if(t.id==='ask-unquote'){askQuote=null;renderAsk();$('ask-in').focus();return}
  if(d.askretry){const u=askMsgs[askMsgs.length-2];if(u&&!askBusy){askMsgs.splice(-2);sendAsk(u.text,u.quote||null)}return}
  if(d.askq){sendAsk(d.askq);return}
  if(t.id==='ffbtn')return toggleFfPop();
  if(t.id==='ff-x')return toggleFfPop(false);
  if(t.id==='find-x')return search(false);
  if(t.id==='ff-sw'){toggleFfPop(false);toggleMePop(true);return}
  if(t.id==='ff-pick-btn'){ffPickOpen=!ffPickOpen;const pk=$('ff-pick');if(pk){pk.hidden=!ffPickOpen;t.setAttribute('aria-expanded',String(ffPickOpen));if(ffPickOpen&&$('ffq'))$('ffq').focus()}return}
  if(d.ffp){const pid=d.ffp==='__ME__'?null:d.ffp;ffPickOpen=false;renderFfPop(pid===me?null:pid);return}
  if(d.ff){
    if(d.ff==='all'){ffAll=!ffAll;renderOvFacts();return}
    if(!ffList.length)ffList=buildFacts(me);
    if(d.ff==='rand'&&ffList.length>1){let n=ffIdx;while(n===ffIdx)n=Math.floor(Math.random()*ffList.length);ffIdx=n}
    else ffIdx=(ffIdx+(+d.ff)+ffList.length)%ffList.length;
    if($('ffpop').classList.contains('on'))renderFfPop();
    if(view==='overview')renderOvFacts();
    return;
  }
  if(d.fsearch){toggleFfPop(false);const [tid,term]=d.fsearch.includes('|')?d.fsearch.split('|'):[null,d.fsearch];searchLine=tid&&N[tid]?tid:null;search(true,term);return}
  if(d.flist){toggleFfPop(false);const [kind,tid]=d.flist.split('|');factListPanel(kind,tid);return}
  if(d.crCat!==undefined){crDrawerState.cat=d.crCat;renderCareersDrawer(crDrawerState.tid,false);return}
  if(d.crEra!==undefined){crDrawerState.era=(!d.crEra||crDrawerState.era===d.crEra)?null:d.crEra;renderCareersDrawer(crDrawerState.tid,false);return}
  if(d.crMode){crDrawerState.mode=d.crMode;renderCareersDrawer(crDrawerState.tid,false);return}
  if(t.id==='s-clr'){searchLine=null;hits();$('q').focus();return}
  if(t.id==='gal-clr'){galLine=null;records();syncUrl();return}
  if(t.id==='tl-clr'){tlLine=null;tlMaxYr=null;tlConfOnly=false;timeline();syncUrl();return}
  if(d.galLine){toggleFfPop(false);ovMode='records';rmode='gal';gkind='all';galLine=d.galLine;built.o=0;return go('overview')}
  if(d.recJump){toggleFfPop(false);const [tid,rf]=d.recJump.split('|');ovMode='records';if(rf==='cited'){rmode='src';gkind='all';galLine=null}else{rmode='gal';gkind=rf==='photo'?'photo':rf==='doc'?'doc':rf==='grave'?'headstone':'all';galLine=tid&&N[tid]?tid:null}built.o=0;return go('overview')}
  if(d.tlFilter){toggleFfPop(false);const [tid,tk,my,cf]=d.tlFilter.split('|');tlView='events';tlLine=tid&&N[tid]?tid:null;tkind=tk==='arrived'?'migrated':(tk||'all');tlMaxYr=my?+my:null;tlConfOnly=cf==='conf';tmode='all';built.t=0;return go('timeline')}
  if(d.mapPlace){toggleFfPop(false);const [tid,pl]=d.mapPlace.split('|');onlyId=tid;mapBranch='one';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;go('places',null,{place:pl,fly:1});return}
  if(t.id==='leg-cb-btn')return toggleLegMenu();
  if(t.id==='optbtn')return toggleOpts();
  if(t.id==='moptbtn')return toggleMapOpts();
  if(t.id==='mopt-x')return toggleMapOpts(false);
  if(t.id==='reg-dd-btn'){
    const pop=$('reg-pop'),on=!pop.classList.contains('on');
    pop.classList.toggle('on',on);t.setAttribute('aria-expanded',String(on));
    if(on){const r=t.getBoundingClientRect();pop.style.left=Math.max(10,r.left)+'px';pop.style.bottom=(innerHeight-r.top+8)+'px'}
    return;
  }
  if(d.reg&&t.closest('#reg-pop')){$('reg-pop').classList.remove('on');if($('reg-dd-btn'))$('reg-dd-btn').setAttribute('aria-expanded','false');region(d.reg,true);return}
  if(t.id==='mjourbtn'){tlSavedArcs=null;showArcs=!showArcs;drawMap(false,false);syncUrl();return}
  if(t.id==='mt-play'){if(tlPlaying)stopTimeLapse(false);else playTimeLapse();return}
  if(t.id==='mt-rec'){toggleMapRecord();return}
  if(t.id==='mt-spd'){tlSpeed=TL_SPEEDS[(TL_SPEEDS.indexOf(tlSpeed)+1)%TL_SPEEDS.length];try{localStorage.setItem('ft_tlspeed',String(tlSpeed))}catch{}syncTlSpeed();if(tlPlaying)startTlTimer();return}
  if(t.id==='mt-x'){stopTimeLapse(true);return}
  if(d.mclr){
    if(d.mclr==='branch'){mapBranch='all';onlyId=null}
    else if(d.mclr==='yr'){mapMinYr=null;mapMaxYr=null}
    else if(d.mclr==='ep'){mapEndpoints=false}
    else if(d.mclr==='heat'){showHeat=false}
    drawMap(false,true);syncUrl();return;
  }
  if(d.tclr){
    if(d.tclr==='gens'){gens=DEF_GENS;drawChart(true);renderOpts();fit(true);syncUrl()}
    else if(d.tclr==='fam'){descExp.clear();famExp.clear();drawChart(true);renderOpts();fit(true)}
    return;
  }
  if(d.ml){if(d.ml==='photos')showPhotoPins=!showPhotoPins;else if(d.ml==='heat')showHeat=!showHeat;else if(d.ml==='arcs')showArcs=!showArcs;drawMap(false,false);syncUrl();return}
  if(d.fly){const [coords,nm]=d.fly.split('|');const [la,lo]=coords.split(',').map(Number);flyToPlace(la,lo,nm);return}
  if(t.id==='mebtn')return toggleMePop();
  if(t.id==='mfit')return fitMapPins(true);
  if(t.id==='m-rst'){stopTimeLapse(false);tlActive=false;$('maptime').classList.remove('on');tlSaved=null;mapBranch='all';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;onlyId=null;drawMap(false,true);syncUrl();return}
  if(d.mf!==undefined){mapEndpoints=d.mf==='1';clampMapYears();drawMap(false,true);syncUrl();return}
  if(d.mb){mapBranch=d.mb;$('mq').value='';$('mqx').hidden=true;$('m-hits').hidden=true;clampMapYears();drawMap(false,true);syncUrl();return}
  if(d.msel){onlyId=d.msel;mapBranch='one';$('mq').value='';$('mqx').hidden=true;$('m-hits').hidden=true;clampMapYears();drawMap(false,true);fitMapPins(true);syncUrl();return}
  if(t.id==='lb-x'||t.id==='lb-sx')return closeLb();if(t.id==='lb-prev')return stepLb(-1);if(t.id==='lb-next')return stepLb(1);
  if(t.id==='lb-zi')return zoomLb(1.5);if(t.id==='lb-zo')return zoomLb(1/1.5);if(t.id==='lb-zr')return resetLb();
  if(t.id==='map-toast-x')return hideMapToast();
  if(d.lbback)return popLbHistory();
  if(d.lbtab){lbTab=d.lbtab;renderLbSide(lbList[lbIdx]);syncUrl();return}
  if(d.lbtxt){lbTxtMode=d.lbtxt;renderLbSide(lbList[lbIdx]);return}
  if(d.co!==undefined){const bx=d.cobox?d.cobox.split(',').map(Number):null;if(bx&&bx.length===4)focusLbBox(bx,d.co);return}
  if(d.lbcmp){openLbUrl(d.lbcmp,null,true);return}
  if(d.mptog){const ml=$('mp-list');if(ml)ml.hidden=!ml.hidden;return}
  if(d.ovm){ovMode=d.ovm;if(d.rm)rmode=d.rm;overview();$('v-overview').scrollTop=0;syncUrl();return}
  if(d.stf){
    let targetCh=activeStoryCh;
    const {mine,ext}=buildPersonalChapters(storyMe());
    if(d.stf==='mine'){
      const inMine=Boolean(activeStoryCh&&mine.some(x=>x.ch.id===activeStoryCh));
      if(!inMine){activeStoryCh=null;targetCh=null;if(storyView==='book'&&storyBookCh!=='cover')storyBookCh='cover'}
    }else if(d.stf==='all'){
      const firstExt=ext[0]&&ext[0].ch.id;
      if(storyView==='scroll'&&firstExt)targetCh=firstExt;
      else if(storyView==='book'&&storyBookCh==='end'&&firstExt){storyBookCh=firstExt;targetCh=firstExt}
    }
    storyFilter=d.stf;storyTocOpen=false;renderStoryReader(targetCh);syncUrl();return;
  }
  if(d.stv){
    if(d.stv!==storyView){
      storyView=d.stv;storyTocOpen=false;
      try{localStorage.setItem('ft_story_view',storyView)}catch{}
      if(storyView==='book'){
        const v=$('v-story');
        const curEl=document.querySelector('.st-rail .st-nav.on');
        const curId=activeStoryCh||(curEl&&curEl.dataset.stjump)||null;
        const firstEl=document.querySelector('.st-ch');
        const firstId=firstEl&&firstEl.id.replace(/^ch-/,'');
        storyBookCh=(curId&&((v&&v.scrollTop>120)||(firstId&&curId!==firstId)))?curId:'cover';
        renderStoryReader(storyBookCh==='cover'?null:storyBookCh);
      }else{
        const backCh=storyBookCh&&storyBookCh!=='cover'&&storyBookCh!=='end'?storyBookCh:null;
        renderStoryReader(backCh);
      }
      syncUrl();
    }
    return;
  }
  if(t.id==='st-toc-btn'){storyTocOpen=!storyTocOpen;const toc=$('st-btoc');if(toc)toc.hidden=!storyTocOpen;t.setAttribute('aria-expanded',String(storyTocOpen));return}
  if(d.stjump){jumpToStoryCh(d.stjump,true);return}
  if(d.fn){const el=$(d.fn);if(el){const dt=el.closest('details');if(dt)dt.open=true;el.scrollIntoView({behavior:REDUCED()?'auto':'smooth',block:'center'});el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1250)}return}
  if(d.stch){toggleFfPop(false);toggleAsk(false);toggleMePop(false);search(false);pendingStoryCh=d.stch;activeStoryCh=d.stch;built.s=0;go('story');return}
  if(d.stff){toggleFfPop(true,d.stff);return}
  if(d.stask){askChapter(d.stask,d.stq);return}
  if(d.tlv){tlView=d.tlv;timeline();syncUrl();return}
  if(d.tlf){tlStoryFilter=d.tlf;renderTimelineStories();return}
  if(t.id==='me-story'){toggleMePop(false);storyFilter='mine';activeStoryCh=null;pendingStoryCh=null;storyBookCh=null;built.s=0;return go('story')}
  if(d.plt){placeTab=d.plt;if(placePin)renderPinList(placeK,placePin);return}
  if(t.id==='x')return go(view);if(t.id==='bk')return depth>0?(depth--,history.back()):go(view);
  if(d.tab){toggleOpts(false);toggleLegMenu(false);if(d.stfReset==='mine'){storyFilter='mine';activeStoryCh=null;pendingStoryCh=null;storyBookCh=null;built.s=0}if(view==='overview'&&d.tab==='overview'&&ovMode!=='dash'&&!sel&&!activeFlist&&!activeGap){ovMode='dash';overview();$('v-overview').scrollTop=0;syncUrl();return}if(d.rm){rmode=d.rm;ovMode='records';built.o=0}return go(d.tab)}if(t.id==='home'){toggleOpts(false);toggleLegMenu(false);setFocus(homeFocus());go('tree');return}if(t.id==='open'){toggleOpts(false);toggleLegMenu(false);return search()}if(t.id==='fit')return fit(true);
  if(d.ly){layout=d.ly;try{localStorage.setItem('ft_layout',layout)}catch{}drawChart(true);renderOpts();fit(false);mark();syncUrl();return}
  if(d.cb){colorBy=d.cb;legFilter=null;try{localStorage.setItem('ft_color',colorBy)}catch{}toggleLegMenu(false);recolorChart();renderOpts();mark();syncUrl();return}
  if(d.lf!==undefined){legFilter=(!d.lf||legFilter===d.lf)?null:d.lf;recolorChart();mark();syncUrl();return}
  if(d.treeCareer!==undefined){const [tid,cat]=d.treeCareer.split('|');if(tid&&N[tid]&&tid!==focus)setFocus(tid);colorBy='career';legFilter=(cat&&CAREER_MAP[cat])?cat:null;try{localStorage.setItem('ft_color','career')}catch{}go('tree');return}
  if(d.fm!==undefined){if(d.fm==='0'){famExp.clear();descExp.clear()}else{lastPedIds.forEach(k=>descExp.add(k))}drawChart(true);renderOpts();fit(true);mark();return}
  if(d.copy){const u=location.origin+location.pathname+(sel===d.copy?location.hash:buildHash(view||'tree',d.copy));if(navigator.clipboard)navigator.clipboard.writeText(u).catch(()=>{});t.innerHTML=`&#10003; <span>${tr('Copied','Copiado')}</span>`;t.classList.add('done');setTimeout(()=>{t.innerHTML=LINK_ICO;t.classList.remove('done')},1400);return}
  if(d.top!==undefined){$('panel').scrollTo({top:0,behavior:REDUCED()?'auto':'smooth'});return}
  if(d.pt){
    const pn=$('panel');
    activePt=d.pt;
    pn.querySelectorAll('.ptabs [data-pt]').forEach(b=>b.classList.toggle('on',b.dataset.pt===d.pt));
    pn.querySelectorAll('[data-pane]').forEach(p=>p.hidden=p.dataset.pane!==d.pt);
    if(d.pmf){
      activePmf=d.pmf;
      const mp=pn.querySelector('[data-pseg="media"]');
      if(mp){mp.querySelectorAll('[data-pmf]').forEach(b=>b.classList.toggle('on',b.dataset.pmf===d.pmf));}
      pn.querySelectorAll('.pmed-grid .mcard').forEach(c=>{
        c.hidden=(d.pmf==='photo'&&c.dataset.mphoto!=='1')||(d.pmf==='annot'&&c.dataset.mannot!=='1')||(d.pmf==='rec'&&c.dataset.mcat!=='rec');
      });
    }
    requestAnimationFrame(()=>pn.querySelectorAll(`[data-pane="${d.pt}"] .pseg-wrap .pill`).forEach(pl=>syncSlider(pl,true)));
    syncPanelBar();syncUrl();return;
  }
  if(d.plf){
    const pn=$('panel');
    activePlf=d.plf;
    const lp=pn.querySelector('[data-pseg="life"]');
    if(lp){lp.querySelectorAll('[data-plf]').forEach(b=>b.classList.toggle('on',b.dataset.plf===d.plf));syncSlider(lp)}
    pn.querySelectorAll('[data-lfp]').forEach(p=>p.hidden=p.dataset.lfp!==d.plf);
    syncUrl();return;
  }
  if(d.pmf){
    const pn=$('panel');
    activePmf=d.pmf;
    const mp=pn.querySelector('[data-pseg="media"]');
    if(mp){mp.querySelectorAll('[data-pmf]').forEach(b=>b.classList.toggle('on',b.dataset.pmf===d.pmf));syncSlider(mp)}
    pn.querySelectorAll('.pmed-grid .mcard').forEach(c=>{
      c.hidden=(d.pmf==='photo'&&c.dataset.mphoto!=='1')||(d.pmf==='annot'&&c.dataset.mannot!=='1')||(d.pmf==='rec'&&c.dataset.mcat!=='rec');
    });
    syncUrl();return;
  }
  if(d.pmtfold){
    const box=t.closest('.pmt-lin'),mid=box&&box.querySelector('[data-pmtmid]');
    if(mid){mid.hidden=false;t.remove()}
    return;
  }
  if(d.ptog){
    const pn=$('panel'),box=pn.querySelector(`[data-ptog-box="${d.ptog}"]`);
    if(box){
      const open=box.hidden;box.hidden=!open;
      t.setAttribute('aria-expanded',open?'true':'false');
      const ch=t.querySelector('.pchev');if(ch)ch.classList.toggle('open',open);
    }
    return;
  }
  if(d.srcg!==undefined){
    const pn=$('panel'),grp=pn.querySelector(`[data-srcgbox="${d.srcg}"]`);
    if(grp){
      const open=grp.dataset.open!=='1';grp.dataset.open=open?'1':'0';
      grp.querySelectorAll('[data-srcx="1"]').forEach(it=>it.hidden=!open);
      t.setAttribute('aria-expanded',open?'true':'false');
      const sp=t.querySelector('span');if(sp)sp.textContent=open?tr('Show fewer','Mostrar menos'):tr(`Show all ${d.srccnt}`,`Ver los ${d.srccnt}`);
      const ch=t.querySelector('.pchev');if(ch)ch.classList.toggle('open',open);
    }
    return;
  }
  if(d.me){setMe(d.me);return}
  if(d.fc){setFocus(d.fc);go('tree');return}
  if(d.gn){gens=+d.gn;drawChart(false);renderOpts();fit(true);mark();syncUrl();return}
  if(d.z){const [w,f]=d.z.split(':');return w==='fan'?zoomFan(+f,innerWidth/2,innerHeight/2,true):zoomMap(+f,innerWidth/2,innerHeight/2,true)}
  if(d.go){toggleOpts(false);toggleLegMenu(false);if(innerWidth<1160)toggleFfPop(false);if(innerWidth<1160)toggleAsk(false);closeLb();search(false);return go(view,d.go)}
  if(d.stfull){toggleFfPop(false);return openStoryOnTree(d.stfull)}
  if(d.center){toggleFfPop(false);const cid=d.center,kidsOnly=!N[cid].pa.length&&kids[cid]&&kids[cid].length;if(kidsOnly){layout='tree';try{localStorage.setItem('ft_layout',layout)}catch{}}setFocus(cid);if(kidsOnly){initTreeExp(Math.min(3,gens));descExp.add(cid)}return go('tree')}
  if(d.map){toggleFfPop(false);onlyId=d.map;mapBranch='one';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;built.m=1;go('places');setTimeout(()=>{drawMap(false,true);fitMapPins(true)},30);return}
  if(d.zpin!==undefined){const p=placePin,la=p.places.map(g=>g.ll[0]),lo=p.places.map(g=>g.ll[1]),m=$('map'),cnt=p.places.length,nm=p.name;activePlace=null;$('panel').classList.remove('on');
    const target={lat:(Math.min(...la)+Math.max(...la))/2,lon:(Math.min(...lo)+Math.max(...lo))/2,k:Math.min(6000,Math.max(M.k*1.8,.55*Math.min(m.clientWidth/((Math.max(...lo)-Math.min(...lo))*KX||1),m.clientHeight/(Math.max(...la)-Math.min(...la)||1))))};
    return animateMapTo(target,400,()=>showMapToast(tr(`Showing ${cnt} places near ${nm} — tap any pin to inspect`,`Mostrando ${cnt} lugares cerca de ${nm} — toca cualquier punto para ver`)))}
  if(d.rm){rmode=d.rm;records();syncUrl();return}
  if(d.gk){rmode='gal';gkind=d.gk;records();syncUrl();return}
  if(d.tm){tmode=d.tm;timeline();syncUrl();return}
  if(d.tdir){tdir=d.tdir;try{localStorage.setItem('ft_tdir',tdir)}catch{}timeline();syncUrl();return}
  if(d.tk){tkind=d.tk;timeline();syncUrl();return}
  if(d.jump){const ky=+d.jump;let c=$('c'+ky);if(!c){const idx=tlEv.findIndex(e=>Math.floor(e[0]/100)*100===ky);if(idx>=0){tlLim=Math.max(tlLim,idx+60);renderTlRows();c=$('c'+ky)}}if(c){c.scrollIntoView({behavior:REDUCED()?'auto':'smooth',block:'center'});c.classList.remove('flash');void c.offsetWidth;c.classList.add('flash');setTimeout(()=>c.classList.remove('flash'),1250)}return}});
/* search (lazy pre-sorted index so initial page load & keystrokes are sub-ms) */
let _hay=null;
function getHay(){
  if(!_hay){
    const sorted=[...ids].sort((a,b)=>!!N[a].pub-!!N[b].pub||N[a].g-N[b].g);
    _hay=sorted.map(i=>[i,fold(N[i].n+' '+(N[i].on||[]).map(o=>o.name).join(' ')+' '+N[i].bp+' '+(N[i].b||'')+' '+(N[i].cr||[]).map(c=>(c.role||'')+' '+(c.org||'')).join(' '))]);
  }
  return _hay;
}
let hitIdx=0,searchLine=null;
function quickJumps(){const s=[ROOT];N[ROOT].pa.forEach(([p])=>{s.push(p);N[p].pa.forEach(([g])=>s.push(g))});ids.filter(i=>N[i].img&&!s.includes(i)).slice(0,5).forEach(i=>s.push(i));return s}
function hits(){const words=fold($('q').value.trim()).split(/\s+/).filter(Boolean);hitIdx=0;
  const lineSet=searchLine&&N[searchLine]?(anc[searchLine]||(anc[searchLine]=up(searchLine))):null;
  let l;
  if(words.length){
    const hay=getHay();l=[];
    for(let idx=0;idx<hay.length;idx++){
      const [i,h]=hay[idx];
      if(lineSet&&(!lineSet.has(i)||i===searchLine))continue;
      let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
      if(ok)l.push(i);
    }
  }else l=quickJumps();
  const scopeChip=lineSet?`<div style="padding:6px 2px 2px"><button class="chip" id="s-clr" style="margin:0;border-color:var(--ac);color:var(--ac)">${tr(`In ${esc(first(searchLine))}'s ancestors (${l.length})`,`En antepasados de ${esc(first(searchLine))} (${l.length})`)} &times;</button></div>`:'';
  $('hits').innerHTML=scopeChip+(!words.length?`<div class="sm mut" style="padding:8px 4px 2px">${tr('Quick jumps','Accesos rápidos')}</div>`:'')+(l.length?l.slice(0,30).map((i,ix)=>per(i).replace('class="per"','class="per'+(ix===0?' hi':'')+'"')).join(''):`<p class="mut">${tr('No one by that name, town, or year.','Nadie coincide con ese nombre, lugar o año.')}</p>`)+(l.length>30?`<p class="mut">${tr(`${l.length-30} more. Keep typing.`,`${l.length-30} más. Sigue escribiendo.`)}</p>`:'')}
function search(on,preset){
  const el=$('find'),btn=$('open');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleMePop(false);toggleAsk(false);toggleFfPop(false);if(innerWidth<1160&&$('panel').classList.contains('on'))go(view);if(preset===undefined)searchLine=null;$('q').value=preset||'';hits();setTimeout(()=>$('q').focus(),40)}
  else searchLine=null;
  el.classList.toggle('on',next);
  if(btn){btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next)}
  syncDrawer();
}
let qt;
$('q').oninput=()=>{clearTimeout(qt);qt=setTimeout(hits,40)};$('q').onkeydown=e=>{const bs=[...$('hits').querySelectorAll('[data-go]')];if(!bs.length)return;
  if(e.key==='ArrowDown'){e.preventDefault();hitIdx=(hitIdx+1)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===hitIdx));bs[hitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='ArrowUp'){e.preventDefault();hitIdx=(hitIdx-1+bs.length)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===hitIdx));bs[hitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'){e.preventDefault();(bs[hitIdx]||bs[0]).click()}};
addEventListener('keydown',e=>{const typing=/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
  if($('lb').classList.contains('on')){if(e.key==='Escape')return closeLb();if(e.key==='ArrowLeft')return stepLb(-1);if(e.key==='ArrowRight')return stepLb(1);if(e.key==='='||e.key==='+')return zoomLb(1.4);if(e.key==='-')return zoomLb(1/1.4);if(e.key==='0')return resetLb();return}
  if((e.key==='k'&&(e.metaKey||e.ctrlKey))||(e.key==='/'&&!typing)){e.preventDefault();search(true);return}
  if(e.key==='Escape'){if($('contrib-modal')&&$('contrib-modal').classList.contains('on'))return closeContribModal();if($('welcome')&&$('welcome').classList.contains('on'))return toggleWelcome(false);if($('priv').classList.contains('on'))return togglePrivacy(false);if($('askpanel').classList.contains('on'))toggleAsk(false);else if($('ffpop').classList.contains('on')){if(ffPickOpen){ffPickOpen=false;const pk=$('ff-pick'),pb=$('ff-pick-btn');if(pk)pk.hidden=true;if(pb)pb.setAttribute('aria-expanded','false')}else toggleFfPop(false)}else if($('mepop').classList.contains('on'))toggleMePop(false);else if($('leg-menu')&&$('leg-menu').classList.contains('on'))toggleLegMenu(false);else if($('opts').classList.contains('on'))toggleOpts(false);else if($('mapopts').classList.contains('on'))toggleMapOpts(false);else if($('find').classList.contains('on'))search(false);else if($('panel').classList.contains('on'))go(view);else if(storyTocOpen){storyTocOpen=false;const toc=$('st-btoc'),tb=$('st-toc-btn');if(toc)toc.hidden=true;if(tb)tb.setAttribute('aria-expanded','false')}return}
  if(typing||e.metaKey||e.ctrlKey||e.altKey)return;
  if(view==='story'&&storyView==='book'&&!$('panel').classList.contains('on')&&!$('ffpop').classList.contains('on')&&!$('askpanel').classList.contains('on')&&!$('find').classList.contains('on')){
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      const btn=document.querySelector(e.key==='ArrowLeft'?'.st-bnav .st-bprev':'.st-bnav .st-bnext, .st-cover .st-bnext');
      if(btn){e.preventDefault();btn.click();return}
    }
  }
  if(e.key>='1'&&e.key<='5'){const tb=TABS[+e.key-1];if(tb)go(tb[0]);return}
  if(view==='tree'){if(e.key==='f'||e.key==='F')fit(true);else if(e.key==='='||e.key==='+')zoomFan(1.25,innerWidth/2,innerHeight/2,true);else if(e.key==='-')zoomFan(0.8,innerWidth/2,innerHeight/2,true)}
  else if(view==='places'){if(e.key==='f'||e.key==='F')region(curReg,true);else if(e.key==='='||e.key==='+')zoomMap(1.4,innerWidth/2,innerHeight/2,true);else if(e.key==='-')zoomMap(0.7,innerWidth/2,innerHeight/2,true)}});
/* controls */
if(me!==ROOT&&N[me].pa.length)focus=me;
renderMeBtn();
renderOpts();
$('meq').oninput=meHits;
$('meqx').onclick=()=>{$('meq').value='';meHits();$('meq').focus()};
$('meq').onkeydown=e=>{const bs=[...$('mehits').querySelectorAll('[data-me]')];if(!bs.length)return;
  if(e.key==='ArrowDown'){e.preventDefault();meHitIdx=(meHitIdx+1)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===meHitIdx));bs[meHitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='ArrowUp'){e.preventDefault();meHitIdx=(meHitIdx-1+bs.length)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===meHitIdx));bs[meHitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'){e.preventDefault();(bs[meHitIdx]||bs[0]).click()}};
let genTimer=0;
const applyGens=()=>{clearTimeout(genTimer);if(layout==='tree')initTreeExp(Math.min(gens,8));drawChart(false);renderOpts();fit(false);mark();syncUrl()};
$('genslider').oninput=e=>{gens=+e.target.value;renderOpts();clearTimeout(genTimer);genTimer=setTimeout(applyGens,110)};
$('genslider').onchange=applyGens;
function fitMapPins(animate=true){
  // fit every dot the map draws (births, moves, events, resting places), clear of header and dock
  const lls=getMapGroups().rawGroups.map(g=>g.ll);
  if(!lls.length)return drawMap(false,true);
  const las=lls.map(x=>x[0]),los=lls.map(x=>x[1]),m=$('map'),W=mapVisibleW(),H=m.clientHeight||innerHeight;
  const la0=Math.min(...las),la1=Math.max(...las),lo0=Math.min(...los),lo1=Math.max(...los);
  let top=innerWidth<=860?96:88,bot=innerWidth<=860?124:84;
  const side=innerWidth<=860?40:64;
  const fitK=Math.min((W-side*2)/((lo1-lo0)*KX||1e-9),Math.max(80,H-top-bot)/((la1-la0)||1e-9));
  const k=Math.max(mapMinK(),(la1-la0<0.05&&lo1-lo0<0.05)?60:Math.min(120,fitK));
  const lat=(la0+la1)/2+(top-bot)/2/k,lon=(lo0+lo1)/2;
  const target=clampMap({lat,lon,k});
  if(animate&&mapReady)animateMapTo(target,440);else{stopMapAnim();M=target;drawMap(false,true);schedUrlSync()}
}
function mapHits(){
  const raw=$('mq').value,words=fold(raw.trim()).split(/\s+/).filter(Boolean);
  $('mqx').hidden=!raw;
  if(!words.length){$('m-hits').hidden=true;return}
  const hay=getHay(),l=[];
  for(let idx=0;idx<hay.length&&l.length<8;idx++){
    const [i,h]=hay[idx];
    let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
    if(ok)l.push(i);
  }
  $('m-hits').hidden=false;
  $('m-hits').innerHTML=l.length?l.map(i=>ppRow(i,{attr:`data-msel="${esc(i)}"`,sub:esc(rel(i)),right:lifeHtml(N[i])})).join(''):`<div class="sm mut" style="padding:4px">${tr('No match','Sin resultados')}</div>`;
}
$('mq').oninput=mapHits;
$('mqx').onclick=()=>{$('mq').value='';mapHits();$('mq').focus()};
$('yrmin').oninput=e=>{
  if(tlActive){stopTimeLapse(false);tlActive=false;tlSaved=null;document.body.classList.remove('tl-on');$('maptime').classList.remove('on')}
  const {lo,hi}=mapYearBounds(),v=+e.target.value;
  mapMinYr=v<=lo?null:v;
  if(mapMaxYr!==null&&v>mapMaxYr)mapMaxYr=v>=hi?null:v;
  schedMap();
};
$('yrmax').oninput=e=>{
  if(tlActive){stopTimeLapse(false);tlActive=false;tlSaved=null;document.body.classList.remove('tl-on');$('maptime').classList.remove('on')}
  const {lo,hi}=mapYearBounds(),v=+e.target.value;
  mapMaxYr=v>=hi?null:v;
  if(mapMinYr!==null&&v<mapMinYr)mapMinYr=v<=lo?null:v;
  schedMap();
};
$('mt-scrub').oninput=e=>{
  const {hi}=mapYearBounds(),v=+e.target.value;
  if(v>=hi){stopTimeLapse(true);return}
  if(!tlActive){
    tlSaved=[mapMinYr,mapMaxYr];tlSavedArcs=showArcs;
    prevArcKeys=new Set();arcAnimMap.clear();popRipples=[];prevClusterSig='';prevPinsSnap=[];glideMap.clear();
    tlActive=true;document.body.classList.add('tl-on');$('maptime').classList.add('on');mapMinYr=null;
  }
  stopTimeLapse(false);mapMaxYr=v;schedMap();
};
renderRegions();
if($('regions'))$('regions').onclick=e=>{if(e.target.dataset&&e.target.dataset.reg)region(e.target.dataset.reg,true)};
let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>{renderOpts();renderFfBtn();syncAllSliders(true);if(view==='tree')fit(false);if(view==='places'){M=clampMap(M);drawMap(true,false)}},150)});
function maybeShowWelcome(){
  if(!D.W)return;
  const k='ft_welcome_'+(D.W.v||'1');
  let seen=false;try{seen=!!localStorage.getItem(k)}catch{}
  if(!seen)toggleWelcome(true);
}
if(location.protocol.startsWith('http')){
  fetch('/api/auth/me').then(r=>r.ok?r.json():null).then(d=>{
    if(d&&d.email){
      $('me-auth').hidden=false;$('me-email').textContent=d.email;
      if(d.pid&&N[d.pid])applyAuthMe(d.pid);
    }
    maybeShowWelcome();
  }).catch(()=>{maybeShowWelcome()});
}else{maybeShowWelcome()}
/* ---------- ask the tree (AI family historian) ---------- */
let askMsgs=[],askBusy=false,askFocus=null,askOffer=false,askAbort=null,askQuote=null;
// Attach a passage to the next question and leave the typing to the user
function askQuoting(quote){
  askQuote=quote;askFocus=null;askOffer=false;
  toggleAsk(true);
  $('ask-log').scrollTop=$('ask-log').scrollHeight;
  $('ask-in').focus({preventScroll:true});
}
function askChapter(id,suggest){
  const art=$('ch-'+id);if(!art)return;
  const text=[...art.querySelectorAll('.st-sub,.st-p,.st-quote')].map(el=>el.textContent.replace(/\[\d+\]/g,'').trim()).filter(Boolean).join('\n').slice(0,6000);
  const h=art.querySelector('h2');
  askQuoting({text,label:h?h.textContent.trim():'',whole:true,suggest:suggest||''});
}
function askAbout(i){
  askFocus=i;askOffer=true;askQuote=null;
  toggleAsk(true);
  $('ask-log').scrollTop=$('ask-log').scrollHeight;
}
function personQs(i){
  const nm=dispName(i),f=first(i);
  return [
    tr(`Tell me about ${nm}`,`Cuéntame sobre ${nm}`),
    i!==me?tr(`How is ${nm} related to ${first(me)}?`,`¿Qué parentesco tiene ${nm} con ${first(me)}?`):'',
    tr(`What don't we know yet about ${f}'s side?`,`¿Qué no sabemos todavía sobre la rama de ${f}?`),
    tr(`I have information to share about ${nm}`,`Tengo información sobre ${nm}`)
  ].filter(Boolean);
}
function renderWelcome(){
  if(!D.W)return;
  const w=D.W[lang==='es'?'es':'en']||D.W.en;
  const items=(w.items||[]).map(it=>typeof it==='string'?`<li>${esc(it)}</li>`:`<li>${it.label?`<strong>${esc(it.label)}:</strong> `:''}${esc(it.text||'')}</li>`).join('');
  const langCtl=HAS_ES?`<div class="w-lang" role="group" aria-label="Language"><button data-lang="en" class="${lang!=='es'?'on':''}">EN</button><button data-lang="es" class="${lang==='es'?'on':''}">ES</button></div>`:'';
  $('welcome-box').innerHTML=
    `<div class="w-hd"><h2 id="welcome-t">${esc(w.title||'')}</h2><div class="w-ctl">${langCtl}<button class="ib" id="welcome-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div></div>`+
    (w.intro?`<p class="w-intro">${esc(w.intro)}</p>`:'')+
    (items?`<ul class="w-list">${items}</ul>`:'')+
    (w.privacyNote?`<p class="w-priv">${esc(w.privacyNote)}<button type="button" data-privacy="1">${tr('Data privacy','Privacidad de datos')}</button></p>`:'')+
    `<button class="w-cta" id="welcome-cta" type="button">${esc(w.cta||tr('Start exploring','Comenzar a explorar'))}</button>`;
}
function toggleWelcome(on){
  if(!D.W)return;
  if(on){renderWelcome();toggleMePop(false)}
  else{try{localStorage.setItem('ft_welcome_'+(D.W.v||'1'),'1')}catch{}}
  $('welcome').classList.toggle('on',on);
  if(on){$('welcome-box').scrollTop=0;const cta=$('welcome-cta');if(cta)cta.focus()}
}
function togglePrivacy(on){
  if(on){const p=D.P[lang==='es'?'es':'en'];
    $('priv-box').innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><h2 id="priv-t">${esc(p.title)}</h2><button class="ib" id="priv-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div><p class="mut">${esc(p.intro)}</p>`+p.sections.map(s=>`<h3>${esc(s.h)}</h3><ul>${s.items.map(i=>`<li>${esc(i)}</li>`).join('')}</ul>`).join('');
    toggleMePop(false)}
  $('priv').classList.toggle('on',on);
  if(on){$('priv-box').scrollTop=0;$('priv-x').focus()}
}
function toggleAsk(on){
  const el=$('askpanel'),btn=$('askbtn');if(!el||!btn)return;
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){
    toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleFfPop(false);search(false);toggleMePop(false);
    if(innerWidth<1160&&$('panel').classList.contains('on'))go(view);
    renderAsk();if(matchMedia('(pointer:fine)').matches)setTimeout(()=>$('ask-in').focus(),40);
  }
  el.classList.toggle('on',next);
  syncDrawer();
  btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next);
  fitAsk();
}
// Phone keyboards cover the page without resizing it, so fit the chat to the area still visible
function fitAsk(){
  const el=$('askpanel'),v=window.visualViewport;if(!el||!v)return;
  const kb=el.classList.contains('on')&&innerWidth<=860&&v.scale<1.05&&innerHeight-v.height>120;
  el.style.top=kb?v.offsetTop+'px':'';
  el.style.height=kb?v.height+'px':'';
  el.style.bottom=kb?'auto':'';
}
if(window.visualViewport)['resize','scroll'].forEach(e=>visualViewport.addEventListener(e,fitAsk));
function fmtInline(raw){
  // Strip bold/italic wrappers around [[id|Name]] so chips stay clean
  let s=esc(String(raw||'')).replace(/\*\*(\[\[[^\]|]+\|[^\]]+\]\])\*\*/g,'$1').replace(/\*(\[\[[^\]|]+\|[^\]]+\]\])\*/g,'$1');
  const tokens=[];
  const stash=html=>{const k=`\u0000T${tokens.length}\u0000`;tokens.push(html);return k};
  // Protect inline code, person chips, and links before applying bold/italic
  s=s.replace(/`([^`]+)`/g,(_,c)=>stash(`<code>${c}</code>`));
  s=s.replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g,(_,id,nm)=>stash(N[id]?ppChip(id,{cls:'pchip',label:nm}):`<strong>${nm}</strong>`));
  s=s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,(_,lbl,u)=>stash(`<a class="nlink" href="${u}" target="_blank" rel="noopener noreferrer">${lbl} &#8599;</a>`));
  s=s.replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>');
  s=s.replace(/__([^_]+)__/g,'<strong>$1</strong>');
  s=s.replace(/(^|[\s([—–-])\*([^*\n]+?)\*(?=[\s.,;:!?)\]—–-]|$)/g,'$1<em>$2</em>');
  s=s.replace(/\u0000T(\d+)\u0000/g,(_,i)=>tokens[+i]);
  return s;
}
function fmtAsk(raw){
  const lines=String(raw||'').replace(/\r\n/g,'\n').split('\n');
  const out=[];
  let listType=null,para=[];
  const flushPara=()=>{if(para.length){out.push(`<p>${fmtInline(para.join(' '))}</p>`);para=[]}};
  const closeList=()=>{if(listType){out.push(`</${listType}>`);listType=null}};
  for(const ln of lines){
    const t=ln.trim();
    if(!t){flushPara();closeList();continue}
    if(/^(-{3,}|\*{3,})$/.test(t)){flushPara();closeList();out.push('<hr>');continue}
    const hm=t.match(/^(#{1,4})\s+(.*)$/);
    if(hm){flushPara();closeList();const tag=hm[1].length<=2?'h3':'h4';out.push(`<${tag}>${fmtInline(hm[2])}</${tag}>`);continue}
    const bq=t.match(/^>\s?(.*)$/);
    if(bq){flushPara();closeList();out.push(`<blockquote>${fmtInline(bq[1])}</blockquote>`);continue}
    const ul=ln.match(/^\s*[-*•]\s+(.*)$/);
    if(ul){flushPara();if(listType!=='ul'){closeList();out.push('<ul>');listType='ul'}out.push(`<li>${fmtInline(ul[1])}</li>`);continue}
    const ol=ln.match(/^\s*\d+[.)]\s+(.*)$/);
    if(ol){flushPara();if(listType!=='ol'){closeList();out.push('<ol>');listType='ol'}out.push(`<li>${fmtInline(ol[1])}</li>`);continue}
    closeList();para.push(t);
  }
  flushPara();closeList();
  return out.join('')||'';
}
function renderTrace(m){
  let h='';
  const steps=m.steps||[];
  const activeStep=steps.find(s=>!s.done);
  if(steps.length){
    const open=m.streaming&&!m.text?' open':'';
    const hd=activeStep
      ?`<span class="ask-spin"></span><span>${esc(activeStep.label)}…</span>`
      :`<span class="ask-ok">&#10003;</span><span>${tr(`Checked ${steps.length} family record${steps.length===1?'':'s'}`,`Se consultaron ${steps.length} registro${steps.length===1?'':'s'}`)}</span>`;
    h+=`<details class="ask-trace"${open}><summary>${hd}<span class="ask-chev">&#9662;</span></summary><div class="ask-step-list">`+
      steps.map(s=>`<div class="ask-step"><span class="st-l">${s.done?'<span class="ask-ok">&#10003;</span>':'<span class="ask-spin"></span>'}<span>${esc(s.label)}</span></span>${s.summary?`<span class="st-r">${esc(s.summary)}</span>`:''}</div>`).join('')+
      `</div></details>`;
  }
  if(m.thinking){
    const open=m.streaming&&!m.text?' open':'';
    const hd=m.streaming&&!m.text
      ?`<span class="ask-spin"></span><span>${tr('Thinking…','Pensando…')}</span>`
      :`<span>&#10022; ${tr('Thought process','Razonamiento')}</span>`;
    h+=`<details class="ask-trace"${open}><summary>${hd}<span class="ask-chev">&#9662;</span></summary><div class="ask-think-txt">${esc(m.thinking)}</div></details>`;
  }
  return h;
}
let askRaf=0;
function schedAskRender(){if(!askRaf)askRaf=requestAnimationFrame(()=>{askRaf=0;renderAsk()})}
function askQuoteHtml(q){
  return q.whole?`<b>${tr('About the chapter','Sobre el capítulo')}</b><span>${esc(q.label)}</span>`
    :`${q.label?`<b>${esc(q.label)}</b>`:''}<span>&ldquo;${esc(q.text)}&rdquo;</span>`;
}
// While an answer is on its way the send button becomes a stop button
function syncAskSend(){
  const b=$('ask-send');
  b.innerHTML=askBusy?'&#9632;':'&#8593;';
  b.setAttribute('aria-label',askBusy?tr('Stop','Detener'):tr('Send','Enviar'));
  b.title=askBusy?tr('Stop','Detener'):'';
}
function stopAsk(){if(askAbort)askAbort.abort()}
function renderAsk(){
  syncAskSend();
  const nm=first(me);
  $('ask-sub').textContent=tr(`Framed for ${nm} · Grounded in tree records`,`Desde ${nm} · Basado en los registros`);
  $('ask-clr').hidden=!askMsgs.length;
  const log=$('ask-log');
  $('ask-in').placeholder=askFocus?tr(`Ask about ${first(askFocus)}…`,`Pregunta sobre ${first(askFocus)}…`):tr('Ask anything about the family…','Pregunta sobre la familia…');
  const qb=$('ask-quote');
  qb.hidden=!askQuote;
  qb.innerHTML=askQuote?`<div class="ask-quote-t">${askQuoteHtml(askQuote)}</div><button type="button" class="ib" id="ask-unquote" aria-label="${tr('Remove quoted text','Quitar el texto citado')}">&times;</button>`:'';
  if(askQuote)$('ask-in').placeholder=askQuote.whole?tr('Ask a question about this chapter…','Pregunta algo sobre este capítulo…'):tr('Ask a question about this text…','Pregunta algo sobre este texto…');
  const suggest=askQuote&&askQuote.suggest&&!askBusy?`<div class="ask-starters"><button data-askq="${esc(askQuote.suggest)}">${esc(askQuote.suggest)}</button></div>`:'';
  const offer=askOffer&&askFocus&&!askBusy?`<div class="ask-starters">${personQs(askFocus).map(q=>`<button data-askq="${esc(q)}">${esc(q)}</button>`).join('')}</div>`:'';
  if(!askMsgs.length&&!askBusy){
    if(askQuote){log.innerHTML=`<div class="sm mut">${askQuote.suggest?tr('Type your question below, or pick this one.','Escribe tu pregunta abajo o elige esta.'):tr('Type your question below.','Escribe tu pregunta abajo.')}</div>`+suggest;return}
    if(offer){log.innerHTML=`<div class="sm mut">${tr('About','Sobre')} ${esc(dispName(askFocus))}</div>`+offer;return}
    const qs=lang==='es'?[
      `¿De qué países y pueblos vienen los antepasados de ${nm}?`,
      `¿Quién es el antepasado confirmado más antiguo de ${nm}?`,
      `¿Quiénes en la familia de ${nm} emigraron a Estados Unidos?`,
      `¿Quién es el antepasado más antiguo con fotografía?`,
      `¿Cómo se protege la privacidad de los datos de la familia?`
    ]:[
      `Where in the world do ${nm}'s ancestors come from?`,
      `Who is ${nm}'s oldest confirmed ancestor?`,
      `Which ancestors in ${nm}'s line immigrated to the U.S.?`,
      `Who is the oldest ancestor we have a photo of?`,
      `How is our family's data kept private?`
    ];
    log.innerHTML=`<div class="sm mut">${tr(`Ask anything about ${esc(nm)}'s ancestors, towns, records, or how relatives connect.`,`Pregunta cualquier cosa sobre los antepasados de ${esc(nm)}, sus pueblos, registros o cómo se conectan los familiares.`)}</div>
    <div class="ask-starters">${qs.map(q=>`<button data-askq="${esc(q)}">${esc(q)}</button>`).join('')}</div>`;
    return;
  }
  log.innerHTML=askMsgs.map(m=>{
    if(m.role==='user')return `<div class="ask-msg u">${m.quote?`<div class="ask-q">${askQuoteHtml(m.quote)}</div>`:''}${esc(m.text)}</div>`;
    const trace=renderTrace(m);
    const active=(m.steps||[]).some(s=>!s.done);
    const liveHint=m.streaming&&!m.text?`<div class="ask-live"><span class="ask-spin"></span><span>${active?tr('Looking up records…','Consultando registros…'):(m.steps&&m.steps.length?tr('Thinking & writing answer…','Pensando y redactando…'):tr('Thinking…','Pensando…'))}</span></div>`:'';
    const body=m.text?fmtAsk(m.text):liveHint;
    const stopped=m.stopped?`<div class="ask-stopped">${tr('Stopped.','Detenido.')}</div>`:'';
    const retry=(m.err||m.stopped)&&!askBusy&&m===askMsgs[askMsgs.length-1]?`<button type="button" class="chip ask-retry" data-askretry="1">&#8635; ${tr('Try again','Intentar de nuevo')}</button>`:'';
    return `<div class="ask-msg m${m.err?' err':''}${m.streaming&&m.text?' streaming':''}">${trace}${body}${stopped}${retry}</div>`;
  }).join('')+offer+suggest;
  log.scrollTop=log.scrollHeight;
}
async function sendAsk(text,quote){
  const q=String(text||'').trim();
  if(!q||askBusy)return;
  if(quote===undefined){quote=askQuote;askQuote=null}
  // The server takes 2000 characters a message; a passage already discussed is shortened to keep the request small
  const turn=(m,max)=>({role:'user',text:m.text.slice(0,2000),...(m.quote?{quote:{label:m.quote.label,text:m.quote.text.slice(0,max)}}:{})});
  // Build clean history skipping failed user/assistant pairs so retries don't send broken turns
  const history=[];
  for(let i=0;i<askMsgs.length;i++){
    const m=askMsgs[i];
    if(m.role==='user'){
      const nx=askMsgs[i+1];
      if(nx&&nx.role==='model'&&!nx.err&&nx.text){history.push(turn(m,1500),{role:'model',text:nx.text.slice(0,i+2===askMsgs.length?8000:2000)});i++}
      // A follow-up to a question that just failed still needs to know what it was about
      else if(i+2===askMsgs.length)history.push(turn(m,1500),{role:'model',text:'(No answer was produced for that question.)'});
    }
  }
  const asked={role:'user',text:q,quote:quote?{text:quote.text,label:quote.label,whole:quote.whole}:null};
  history.push(turn(asked,6000));
  askMsgs.push(asked);
  const live={role:'model',text:'',steps:[],thinking:'',streaming:true};
  askMsgs.push(live);
  askBusy=true;askOffer=false;
  const ctrl=new AbortController();
  askAbort=ctrl;
  $('ask-in').value='';$('ask-in').style.height='';
  renderAsk();
  let finished=false;
  try{
    const resp=await fetch('/api/ask',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({me,lang,focus:askFocus,messages:history.slice(-12)}),
      signal:ctrl.signal
    });
    const ct=resp.headers.get('content-type')||'';
    if(resp.status===401||(resp.redirected&&resp.url.includes('/login'))){
      throw new Error(tr('Your session expired. Please sign in again.','Tu sesión venció. Inicia sesión de nuevo.'));
    }
    if(!resp.ok){
      const d=await resp.json().catch(()=>({}));
      throw new Error(d.error||`HTTP ${resp.status}`);
    }
    if(ct.includes('text/event-stream')&&resp.body){
      const reader=resp.body.getReader(),dec=new TextDecoder();
      let buf='';
      const handle=line=>{
        const t=line.trim();
        if(!t.startsWith('data:'))return;
        let ev;try{ev=JSON.parse(t.slice(5).trim())}catch{return}
        if(ev.type==='tool_start'){live.steps.push({id:ev.id,label:ev.label,done:false,summary:''});schedAskRender()}
        else if(ev.type==='tool_done'){
          const st=live.steps.find(s=>s.id===ev.id&&!s.done)||live.steps.at(-1);
          if(st){st.done=true;st.summary=ev.summary||''}
          schedAskRender();
        }
        else if(ev.type==='thinking'){live.thinking+=(ev.text||'');schedAskRender()}
        else if(ev.type==='delta'){live.text+=(ev.text||'');schedAskRender()}
        else if(ev.type==='error'){live.err=true;live.text=(live.text?live.text+'\n\n':'')+(ev.error||'Error');schedAskRender()}
        if(ev.type==='done'||ev.type==='error')finished=true;
      };
      while(true){
        const {done,value}=await reader.read();
        if(done)break;
        buf+=dec.decode(value,{stream:true});
        let nl;
        while((nl=buf.indexOf('\n'))>=0){handle(buf.slice(0,nl));buf=buf.slice(nl+1)}
      }
      if(buf.trim())handle(buf);
    }else if(ct.includes('application/json')){
      const data=await resp.json().catch(()=>({}));
      live.text=data.reply||'';
    }else{
      throw new Error(tr('Unexpected response from assistant. Please refresh and try again.','Respuesta inesperada del asistente. Recarga e intenta de nuevo.'));
    }
    if(live.text&&!live.err&&!finished&&ct.includes('text/event-stream')){
      live.text+='\n\n*'+tr('This answer was cut off before it finished.','La respuesta se cortó antes de terminar.')+'*';
    }
    if(!live.text&&!live.err){
      live.err=true;
      live.text=tr('The connection closed before an answer finished. Please try again.','La conexión se cerró antes de terminar la respuesta. Intenta de nuevo.');
    }
  }catch(err){
    if(err&&err.name==='AbortError'){live.stopped=true;return}
    live.err=true;
    live.text=location.protocol==='file:'?tr('The AI assistant works on the live hosted site (needs /api/ask).','El asistente funciona en el sitio publicado (requiere /api/ask).'):(err.message||tr('Could not reach the assistant.','No se pudo conectar con el asistente.'));
  }finally{
    for(const s of live.steps)s.done=true;
    live.streaming=false;
    if(askAbort===ctrl){askAbort=null;askBusy=false;renderAsk()}
  }
}
$('ask-form').onsubmit=e=>{e.preventDefault();if(askBusy)return stopAsk();sendAsk($('ask-in').value)};
$('ask-in').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendAsk($('ask-in').value)}};
$('ask-in').oninput=e=>{e.target.style.height='auto';e.target.style.height=Math.min(110,e.target.scrollHeight)+'px'};

/* ---------- highlight text, then Ask about it ---------- */
const selBtn=document.createElement('button');
selBtn.id='selask';selBtn.type='button';selBtn.hidden=true;
document.body.appendChild(selBtn);
let selPick=null,selTimer=0;
function readSelection(){
  const sel=window.getSelection();
  if(!sel||sel.isCollapsed||!sel.rangeCount)return null;
  const text=sel.toString().replace(/\[\d+\]/g,'').replace(/\n{3,}/g,'\n\n').trim();
  if(text.length<3)return null;
  const range=sel.getRangeAt(0),node=range.commonAncestorContainer,el=node.nodeType===1?node:node.parentElement;
  const box=el&&el.closest('#v-overview,#v-story,#v-timeline,#panel,#ask-log .ask-msg.m');
  if(!box||el.closest('input,textarea'))return null;
  const rects=range.getClientRects(),rect=rects.length?rects[rects.length-1]:range.getBoundingClientRect();
  const head=(el.closest('.st-ch')||(box.id==='panel'?box:null))?.querySelector('h2');
  const label=box.classList.contains('ask-msg')?tr('Earlier answer','Respuesta anterior'):(head?head.textContent.trim():'');
  return {text:text.slice(0,2000),label,rect};
}
function placeSelBtn(){
  const pick=readSelection();
  selPick=pick;
  if(!pick||pick.rect.bottom<0||pick.rect.top>innerHeight){selBtn.hidden=true;return}
  selBtn.innerHTML=`<span class="sp">&#10022;</span>${tr('Ask about this','Preguntar sobre esto')}`;
  selBtn.hidden=false;
  // Below the selection on touch screens, where the system menu sits above it
  const touch=matchMedia('(pointer:coarse)').matches,w=selBtn.offsetWidth,h=selBtn.offsetHeight;
  let y=touch?pick.rect.bottom+14:pick.rect.top-h-8;
  if(y<8)y=pick.rect.bottom+8;
  selBtn.style.top=Math.min(y,innerHeight-h-8)+'px';
  selBtn.style.left=Math.max(8,Math.min(pick.rect.right-w/2,innerWidth-w-8))+'px';
}
const schedSelBtn=()=>{clearTimeout(selTimer);selTimer=setTimeout(placeSelBtn,180)};
document.addEventListener('selectionchange',schedSelBtn);
document.addEventListener('scroll',()=>{if(!selBtn.hidden)schedSelBtn()},{capture:true,passive:true});
addEventListener('resize',schedSelBtn);
selBtn.onpointerdown=e=>e.preventDefault();
selBtn.onclick=e=>{
  e.stopPropagation();
  const pick=selPick;if(!pick)return;
  selBtn.hidden=true;window.getSelection().removeAllRanges();
  askQuoting({text:pick.text,label:pick.label});
};

let contribType='photo',contribCtx=null;
function syncRcuesUi(){
  if($('opt-rcues')){
    const rb=$('opt-rcues').querySelectorAll('button');
    if(rb[0])rb[0].classList.toggle('on',!isResearchOn());
    if(rb[1])rb[1].classList.toggle('on',isResearchOn());
    requestAnimationFrame(()=>syncSlider($('opt-rcues')));
  }
  const mb=$('mebtn');
  if(mb){
    let dot=mb.querySelector('.rc-dot');
    if(isResearchOn()){if(!dot){dot=document.createElement('span');dot.className='rc-dot';dot.title=tr('Research clues on','Pistas de investigación activas');mb.insertBefore(dot,mb.querySelector('.chev'))}}
    else if(dot)dot.remove();
  }
}
function openContribModal(targetId,chTitle){
  const m=$('contrib-modal');if(!m)return;
  const adm=C.admin||'Carl',isStory=targetId==='__STORY__';
  const nd=!isStory&&N[targetId]?N[targetId]:null;
  if(nd&&nd.u13)return;
  const rq=nd?RQ[targetId]:null;
  const title=chTitle||(nd?dispName(targetId):tr('Family Story','Historia Familiar'));
  const hint=rq&&(rq.next||rq.sum)?(rq.next||rq.sum):(nd?tr('Parents, dates, old photos, or family stories.','Padres, fechas, fotos antiguas o historias familiares.'):tr('Stories, old photos, corrections, or feedback.','Historias, fotos antiguas, correcciones o comentarios.'));
  contribCtx={title,hint};
  $('cm-title').textContent=tr('Share a clue or photo','Compartir pista o foto');
  $('cm-sub').textContent=tr(`Send a note to ${adm} — nothing changes automatically without verification.`,`Envía una nota a ${adm} — nada se publica sin verificación.`);
  $('cm-ctx').innerHTML=`<strong>${esc(title)}</strong><br><span class="mut">${esc(hint)}</span>`;
  const chips=[['photo',tr('📷 Old photo','📷 Foto antigua')],['story',tr('💬 Story / memory','💬 Historia / recuerdo')],['fix',tr('✏️ Name / date fix','✏️ Corrección')],['doc',tr('📄 Document / scan','📄 Documento / acta')]];
  $('cm-chips').innerHTML=chips.map(([k,lbl])=>`<button type="button" data-ct="${k}" class="${contribType===k?'on':''}">${lbl}</button>`).join('');
  $('cm-txt').placeholder=tr('What do you remember or have? (e.g., a name, hometown, old photo, or family paper)','¿Qué recuerdas o tienes? (nombre, pueblo, foto antigua o papel familiar)');
  $('cm-txt').value='';
  $('cm-priv').textContent=tr('Privacy note: Please don’t paste exact birth dates, street addresses, or photos of living children under 13 here.','Privacidad: no pegues fechas exactas de nacimiento, direcciones ni fotos de menores de 13 años.');
  $('cm-copy').textContent=tr(`Copy note for ${adm}`,`Copiar nota para ${adm}`);
  const mail=$('cm-mail');
  if(C.adminEmail){mail.hidden=false;mail.textContent=tr(`Email ${adm} ↗`,`Enviar correo a ${adm} ↗`);mail.href=`mailto:${encodeURIComponent(C.adminEmail)}?subject=${encodeURIComponent(tr('Family Tree clue: ','Pista familiar: ')+title)}`}
  else mail.hidden=true;
  $('cm-fb').hidden=true;$('cm-fb').className='sm mut';
  m.classList.add('on');
  setTimeout(()=>$('cm-txt').focus(),60);
}
function closeContribModal(){const m=$('contrib-modal');if(m)m.classList.remove('on')}
async function copyContribNote(){
  const val=$('cm-txt').value.trim(),fb=$('cm-fb');
  if(!val){fb.textContent=tr('Please write a short note first before copying.','Escribe una breve nota antes de copiarla.');fb.className='cm-err';fb.hidden=false;$('cm-txt').focus();return}
  const msg=`[${contribType}] ${contribCtx?contribCtx.title:'Family Tree'}\n${val}`;
  try{await navigator.clipboard.writeText(msg)}catch{}
  fb.textContent=tr('Copied! Paste into WhatsApp, iMessage, or email.','¡Copiado! Pégalo en WhatsApp, iMessage o correo.');
  fb.className='sm mut';fb.hidden=false;
}

$('signout').onclick=()=>{try{localStorage.removeItem('ft_me')}catch{}fetch('/api/auth/logout',{method:'POST'}).finally(()=>location.replace('/login.html'))};
applyLang();
syncRcuesUi();
render();
