function renderTabs(){
  $('tabs').innerHTML=TABS.map(([k,en,es])=>`<button data-tab="${k}" class="${view===k?'on':''}" aria-current="${view===k?'page':'false'}">${esc(tr(en,es))}</button>`).join('');
  requestAnimationFrame(()=>syncSlider($('tabs'),true));
}
function applyLang(){
  if(!LANGS.includes(lang))lang='en';
  document.documentElement.lang=lang;
  document.title=tr('Family Tree','Árbol Familiar');
  $('home').textContent=tr('Family Tree','Árbol Familiar');
  if($('mebtn'))$('mebtn').title=HAS_LANGS?tr('View as & language settings','Ver como e idioma'):'View as & settings';
  if($('og-lang'))$('og-lang').hidden=!HAS_LANGS;
  if($('opt-lang')&&$('opt-lang').dataset.built!==LANGS.join()){$('opt-lang').dataset.built=LANGS.join();$('opt-lang').innerHTML=LANGS.map(k=>`<button data-lang="${esc(k)}">${esc(LANG_NAMES[k])}</button>`).join('')}
  if($('og-kin')){
    $('og-kin').hidden=!KIN_CHOICES.length;
    $('l-kin').textContent=tr('Kinship words','Palabras de parentesco');
    $('kin-help').textContent=tr('Adds family words such as Chacha or Athai beside the English relation.','Añade palabras familiares como Chacha o Athai junto al parentesco.');
    $('opt-kin').innerHTML=[['',tr('English only','Solo español')],...KIN_CHOICES.map(k=>[k,KIN_PACKS[k].label])].map(([k,l])=>`<button type="button" class="chip${kinPack===k?' on':''}" data-kin="${k}" aria-pressed="${kinPack===k}">${esc(l)}</button>`).join('');
  }
  if($('l-lang'))$('l-lang').textContent=tr('Language','Idioma');
  document.querySelectorAll('#opt-lang button').forEach(b=>b.classList.toggle('on',b.dataset.lang===lang));
  if($('l-rcues'))$('l-rcues').textContent=tr('Research clues','Pistas de investigación');
  if($('opt-rcues')){
    const rb=$('opt-rcues').querySelectorAll('button');
    if(rb[0]){rb[0].textContent=tr('Off (clean)','No (vista limpia)');rb[0].classList.toggle('on',!isResearchOn())}
    if(rb[1]){rb[1].textContent=tr('On (show leads)','Sí (mostrar pistas)');rb[1].classList.toggle('on',isResearchOn())}
  }
  if($('rcues-help'))$('rcues-help').textContent=tr('Show open leads, exhausted archives, and where family help is needed across the site.','Muestra líneas sin investigar, archivos agotados y dónde la familia puede ayudar.');
  requestAnimationFrame(()=>{if(HAS_LANGS)syncSlider($('opt-lang'));syncSlider($('opt-rcues'))});
  $('srchlbl').textContent=tr('Search','Buscar');
  $('open').setAttribute('aria-label',tr('Search','Buscar'));
  if($('find-t'))$('find-t').textContent=tr('Search','Buscar');
  if($('find-sub'))$('find-sub').textContent=PETS.length?tr('Names, towns, years, jobs, or pets','Nombres, lugares, años, oficios o mascotas'):tr('Names, towns, years, or jobs','Nombres, lugares, años u oficios');
  $('me-t').textContent=tr('View relationships as','Ver parentescos como');
  $('me-sub').textContent=tr('Pick yourself or any relative to see how everyone connects to you.','Elígete a ti o a cualquier familiar para ver cómo se conectan contigo.');
  $('meq').placeholder=tr('Search any name…','Buscar cualquier nombre…');
  $('me-rst-btn').textContent=(authPid&&N[authPid])?tr('Reset to ','Volver a ')+first(authPid):tr('Reset to default','Restablecer');
  $('signout').textContent=tr('Sign out','Cerrar sesión');
  $('l-gens').textContent=tr('Generations','Generaciones');
  $('gen-min').textContent=tr('1 gen','1 gen.');
  $('l-gaps').textContent=tr('Research clues','Pistas de investigación');
  $('l-ext').textContent=tr('Extended family','Familia extendida');
  $('ly-fan').textContent=tr('Fan','Abanico');
  $('ly-tree').textContent=tr('Classic','Clásico');
  $('fit').textContent=tr('Fit','Ajustar');
  $('l-mbr').textContent=tr('Family branch','Rama familiar');
  $('mq').placeholder=tr("Or search any person's line…",'O busca la línea de alguien…');
  $('l-mborn').textContent=tr('Time period','Período');
  $('l-msh').textContent=tr('Places shown','Lugares mostrados');
  if($('lb'))$('lb').setAttribute('aria-label',tr('Image viewer','Visor de imágenes'));
  if($('lb-zo'))$('lb-zo').setAttribute('aria-label',tr('Zoom out','Alejar'));
  if($('lb-zr'))$('lb-zr').setAttribute('aria-label',tr('Reset zoom','Restablecer zoom'));
  if($('lb-zi'))$('lb-zi').setAttribute('aria-label',tr('Zoom in','Acercar'));
  if($('lb-prev'))$('lb-prev').setAttribute('aria-label',tr('Previous','Anterior'));
  if($('lb-next'))$('lb-next').setAttribute('aria-label',tr('Next','Siguiente'));
  if($('lb-x')){$('lb-x').setAttribute('aria-label',tr('Close','Cerrar'));$('lb-x').innerHTML=`&times; ${tr('Close','Cerrar')}`}
  if($('lb-wipe-x'))$('lb-wipe-x').innerHTML=`&times; ${tr('Exit','Salir')}`;
  if($('lb-wipe-line'))$('lb-wipe-line').setAttribute('aria-label',tr('Split compare','Comparación dividida'));
  if($('lb-side'))$('lb-side').setAttribute('aria-label',tr('Details','Detalles'));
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
  $('q').placeholder=PETS.length?tr('Search a name, town, year, or pet','Buscar un nombre, lugar, año o mascota'):tr('Search a name, town, or year','Buscar un nombre, lugar o año');
  $('lb-x').innerHTML='&times; '+tr('Close','Cerrar');
  $('lb-open').innerHTML=tr('Open original','Abrir original')+' &#8599;';
  $('lb-ext').innerHTML=tr('Original archive','Archivo original')+' &#8599;';
  if($('me-priv-lbl'))$('me-priv-lbl').textContent=tr('Data privacy','Privacidad de datos');
  if($('me-welc')){const wc=D.W&&D.W[lang==='es'?'es':'en'];$('me-welc').hidden=!D.W;if(wc&&$('me-welc-lbl'))$('me-welc-lbl').textContent=wc.menuLabel||tr('Welcome guide','Guía de bienvenida')}
  if($('launchbtn')){const lc=launchCfg();$('launchbtn').hidden=!lc;if(lc){const nl=lc.navLabel||tr('Build yours','Crea el tuyo');if($('launchlbl'))$('launchlbl').textContent=nl;$('launchbtn').title=lc.title||nl;$('launchbtn').setAttribute('aria-label',lc.title||nl)}}
  if($('me-launch')){const lc=launchCfg();$('me-launch').hidden=!lc;if(lc&&$('me-launch-lbl'))$('me-launch-lbl').textContent=lc.menuLabel||tr('Build your own tree','Crea tu propio árbol')}
  if($('welcome')&&$('welcome').classList.contains('on'))renderWelcome();
  if($('launch')&&$('launch').classList.contains('on'))renderLaunch();
  if($('asklbl'))$('asklbl').textContent=askName();
  if($('askbtn'))$('askbtn').title=`${askName()} · ${tr('Family historian','Historiadora familiar')}`;
  if($('ask-t'))$('ask-t').textContent=askName();
  if($('ask-clr'))$('ask-clr').textContent=tr('Start over','Empezar de nuevo');
  if($('ask-expand')){const lbl=askWide?tr('Standard width','Ancho estándar'):tr('Widen reading panel','Ampliar panel de lectura');$('ask-expand').title=lbl;$('ask-expand').setAttribute('aria-label',lbl)}
  if($('ask-latest'))$('ask-latest').innerHTML='&darr; '+tr('Latest','Más reciente');
  if($('ask-in'))$('ask-in').placeholder=tr(`Ask ${askName()} anything about the family…`,`Pregunta a ${askName()} sobre la familia…`);
  if(typeof renderAskFooter==='function')renderAskFooter();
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
  if($('find').classList.contains('on')){renderFindScope(true);hits()}
  if(sel&&$('panel').classList.contains('on'))panel(sel,activePt,activePlf,activePmf);
  else if(activePet&&$('panel').classList.contains('on'))petPanel(activePet,activePt);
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
  if(kinPack)qs.set('kin',kinPack);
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
    if(mapCat)qs.set('mcat',mapCat);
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
  const dr=drawer||{place:activePlace,flist:activeFlist,gap:activeGap,pet:activePet,pt:activePt,plf:activePlf,pmf:activePmf};
  if(p){if(dr.pt)qs.set('pt',dr.pt);if(dr.plf&&dr.pt==='life')qs.set('plf',dr.plf);if(dr.pmf&&dr.pt==='media')qs.set('pmf',dr.pmf)}
  else{
    if(v==='places'&&dr.place)qs.set('place',dr.place);
    else if(dr.pet){qs.set('pet',dr.pet);if(dr.pt)qs.set('pt',dr.pt)}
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
  const dr=p?{place:null,flist:null,gap:null,pet:null,pt:null}:(drawer||{place:null,flist:null,gap:null,pet:null,pt:null});
  const h=buildHash(v,p,dr);
  if(location.hash!==h){depth++;location.hash=h}
  else render();
}
function render(){
  const {v,p,qs}=parseHash();
  const qMe=qs.get('me');
  if(qMe&&N[qMe]&&qMe!==me){me=qMe;renderMeBtn();renderFfBtn()}
  const qKin=qs.get('kin');
  if(qKin!==null&&qKin!==kinPack&&(!qKin||KIN_CHOICES.includes(qKin))){
    kinPack=qKin;
    for(const k in relCache)delete relCache[k];
    if($('opt-kin'))document.querySelectorAll('#opt-kin button').forEach(b=>{const on=b.dataset.kin===kinPack;b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on))});
    treeDirty=true;built.t=0;built.o=0;built.s=0;
  }
  const prevRc=rcuesPref;
  if(qs.has('rcues'))rcuesPref=qs.get('rcues')==='1'?'on':'off';
  else if(qs.has('gaps'))rcuesPref=qs.get('gaps')==='0'?'off':'on';
  const rcChanged=rcuesPref!==prevRc;
  if(rcChanged){
    if(!isResearchOn()&&legFilter&&legFilter.startsWith('__gap_'))legFilter=null;
    if(!isResearchOn()&&ovMode==='research')ovMode='dash';
    if(v!=='tree')treeDirty=true;
    built.o=0;built.s=0;
    syncRcuesUi();
  }

  const viewChanged=v!==view;
  if(viewChanged){
    if(view==='places'){hideMapHover();if(tlPlaying)stopTimeLapse(false);toggleMapOpts(false);if($('reg-pop'))$('reg-pop').classList.remove('on');if($('reg-dd-btn'))$('reg-dd-btn').setAttribute('aria-expanded','false')}
    if(view==='tree')toggleOpts(false);
    if(view==='story'&&storyFs)setStoryFs(false);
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
    const qMcat=qs.get('mcat')||'';mapCat=MAP_CATS.includes(qMcat)?qMcat:'';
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
    activePlace=null;activeFlist=null;activeGap=null;activePet=null;activePt=qs.get('pt')||null;activePlf=qs.get('plf')||null;activePmf=qs.get('pmf')||null;
    panel(p,activePt,activePlf,activePmf);
  }else if(qs.get('pet')&&PET_BY_ID[qs.get('pet')]){
    document.body.classList.remove('place-open');
    activePet=qs.get('pet');activePlace=null;activeFlist=null;activeGap=null;activePt=qs.get('pt')||null;
    petPanel(activePet,activePt);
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
    activePlace=null;activeFlist=null;activeGap=null;activePet=null;activePt=null;
    $('panel').classList.remove('on');document.body.classList.remove('place-open');sel=null;mark();
  }
  if($('askpanel')&&$('askpanel').classList.contains('on'))renderSuggestBar();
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
  if(e.target.id==='ask-backdrop'){toggleAsk(false);return}
  if($('mepop').classList.contains('on')&&!e.target.closest('#mepop')&&!e.target.closest('#mebtn')&&!e.target.closest('#ff-sw')&&!e.target.closest('#ask-viewer-link'))toggleMePop(false);
  if(e.target.id==='priv')return togglePrivacy(false);
  if(e.target.id==='welcome')return toggleWelcome(false);
  if(e.target.id==='launch')return toggleLaunch(false);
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
    if(!isResearchOn()&&legFilter&&legFilter.startsWith('__gap_'))legFilter=null;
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
    if($('askpanel')&&$('askpanel').classList.contains('on'))renderSuggestBar();
    syncUrl();return;
  }
  if(d.gf){
    const prevRc=rcuesPref;
    if(d.gf==='off'){
      rcuesPref='off';
      try{localStorage.setItem('ft_rcues','off')}catch{}
      if(legFilter&&legFilter.startsWith('__gap_'))legFilter=null;
      if(ovMode==='research')ovMode='dash';
      if(activeGap&&$('panel').classList.contains('on')){activeGap=null;$('panel').classList.remove('on')}
    }else{
      gapFilter=d.gf==='all'?'all':'active';
      if(!isResearchOn()){
        rcuesPref='on';
        try{localStorage.setItem('ft_rcues','on')}catch{}
      }
      if(gapFilter==='active'&&(legFilter==='__gap_blk'||legFilter==='__gap_exh'))legFilter=null;
    }
    if(rcuesPref!==prevRc){built.o=0;built.s=0;syncRcuesUi()}
    drawChart(false);renderOpts();mark();syncUrl();return;
  }
  if(d.privacy){if($('welcome')&&$('welcome').classList.contains('on'))toggleWelcome(false);return togglePrivacy(true,d.privacy==='tory'?'tory':'')}
  if(t.id==='priv-x')return togglePrivacy(false);
  if(d.welcome)return toggleWelcome(true);
  if(t.id==='welcome-x'||t.id==='welcome-cta')return toggleWelcome(false);
  if(d.launch){if($('welcome')&&$('welcome').classList.contains('on'))toggleWelcome(false);return toggleLaunch(true)}
  if(t.id==='launch-x')return toggleLaunch(false);
  if(d.copyLaunch)return copyLaunchPrompt(t);
  if(d.kin!==undefined){kinPack=KIN_CHOICES.includes(d.kin)?d.kin:'';try{localStorage.setItem('ft_kin',kinPack)}catch{}applyLang();return}
  if(d.lang){if(!LANGS.includes(d.lang))return;lang=d.lang;try{localStorage.setItem('ft_lang',lang)}catch{}applyLang();return}
  if(t.id==='askbtn'){askFocus=null;askOffer=false;askAttach=null;askReturn=null;return toggleAsk()}
  if(t.id==='ask-viewer-link'){toggleMePop();return}
  if(t.id==='ask-expand'){askWide=!askWide;syncToryLayout();const lbl=askWide?tr('Standard width','Ancho estándar'):tr('Widen reading panel','Ampliar panel de lectura');t.title=lbl;t.setAttribute('aria-label',lbl);return}
  if(t.id==='ask-latest'){scrollAskBottom(true);return}
  if(d.askBack){returnFromTory();return}
  if(d.lbreturn){lbReturn=false;closeLb();toggleAsk(true);return}
  if(d.askLburl){
    const bx=d.lbbox?d.lbbox.split(',').map(Number):null;
    lbReturn=true;
    openLbUrl(d.askLburl,bx);
    if(bx&&bx.length===4){
      const img=$('lb-img'),st=$('lb-stage'),b=$('lb-box');
      const applyCropNow=()=>{
        if(!img||!st||!b||!$('lb').classList.contains('on'))return false;
        void img.offsetWidth;
        if(!img.complete||!img.naturalWidth||!img.offsetWidth||!img.offsetHeight)return false;
        const [x,y,w,h]=bx;
        const bw=img.offsetWidth,bh=img.offsetHeight,sw=st.clientWidth||innerWidth,sh=st.clientHeight||innerHeight;
        const z=Math.max(1.5,Math.min(5.2,Math.min((sw*0.72)/(bw*Math.max(w,0.06)),(sh*0.72)/(bh*Math.max(h,0.05)))));
        const cx=(x+w/2-0.5)*bw,cy=(y+h/2-0.5)*bh;
        lbActiveCo='_crop';lbPendingBox=null;
        lbZ=z;lbX=-cx*z;lbY=-cy*z;
        applyLb(true);
        return true;
      };
      if(!applyCropNow()&&img){
        img.addEventListener('load',()=>{if($('lb').classList.contains('on'))applyCropNow()},{once:true});
      }
    }
    return;
  }
  if(d.askp)return askAbout(d.askp);
  if(d.fsc){searchScope=d.fsc;renderFindScope(false);hits();return}
  if(d.pet){search(false);return go(view,null,{pet:d.pet})}
  if(d.copyPet){const u=location.origin+location.pathname+buildHash(view,null,{pet:d.copyPet});navigator.clipboard?.writeText(u).then(()=>{t.classList.add('ok');setTimeout(()=>t.classList.remove('ok'),1200)}).catch(()=>{});return}
  if(d.askPet){const pt=PET_BY_ID[d.askPet];if(pt&&askEnabled){askFocus=null;askAttach=null;askQuote=null;toggleAsk(true);sendAsk(tr(`Tell me about ${pt.n}, the family ${petSpLbl(pt.sp).toLowerCase()}.`,`Cuéntame sobre ${pt.n}, la mascota de la familia.`))}return}
  if(d.petSp){
    ovPetSp=d.petSp;
    const pp=$('ov-pet-sp');
    if(pp){
      pp.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.petSp===ovPetSp));
      syncSlider(pp);
    }
    const grid=$('ov-pet-grid');
    if(grid){
      const visPets=ovPetSp==='all'?PETS:PETS.filter(x=>(x.sp||'other')===ovPetSp);
      grid.innerHTML=visPets.map((pt,ix)=>{
        const br=lang==='es'?(pt.br_es||pt.br||petSpLbl(pt.sp)):(pt.br||petSpLbl(pt.sp));
        const lf=petLife(pt);
        const sum=lang==='es'?(pt.sum_es||pt.sum||''):(pt.sum||'');
        const traits=(lang==='es'&&pt.tr_es&&pt.tr_es.length?pt.tr_es:(pt.tr||[])).slice(0,3);
        const owners=(pt.ow||[]).filter(oid=>N[oid]&&!N[oid].u13);
        const av=pt.img?`<img class="pet-card-ava" src="${esc(th(pt.img))}" alt="${esc(pt.n)}" loading="lazy" decoding="async">`:`<span class="pet-card-ava pet-sp-ico" aria-hidden="true">${petIco(pt.sp)}</span>`;
        return `<div class="rec pet-card stagger" style="--d:${ix*30}ms"><button type="button" class="pet-card-top" data-pet="${esc(pt.id)}">${av}<div class="pet-card-hd"><h4>${esc(pt.n)}</h4><div class="sm mut">${esc([br,lf].filter(Boolean).join(' · '))}</div></div><span class="pet-chev" aria-hidden="true">&#8250;</span></button>${sum?`<p class="pet-card-sum">${esc(sum)}</p>`:''}${traits.length?`<div class="pet-card-tr">${traits.map(x=>`<span class="ltag">${esc(x)}</span>`).join('')}</div>`:''}${owners.length?`<div class="pet-card-ow">${owners.map(oid=>ppChip(oid,{label:esc(shortName(oid))})).join('')}</div>`:''}</div>`;
      }).join('');
    }
    return;
  }
  if(d.askDoc)return askDocument(d.askDoc);
  if(d.askPlace)return askPlace(d.askPlace);
  if(d.askPub)return askWithPrompt(d.askPub,tr('What records would verify this?','¿Qué registros verificarían esto?'));
  if(d.askGap)return askWithPrompt(d.askGap,tr("What archives aren't online yet?",'¿Qué archivos aún no están en línea?'));
  if(d.askFact){if(!askEnabled)return;askFocus=null;askAttach=null;askQuote=null;toggleAsk(true);sendAsk(tr(`Tell me more about this: ${d.askFact}`,`Cuéntame más sobre esto: ${d.askFact}`));return}
  if(d.askFactMore){pushNextToryFact();return}
  if(d.askCopy!==undefined){copyToryMsg(+d.askCopy,t);return}
  if(d.askSrcTog!==undefined){
    const msgEl=t.closest('.msg-hist'),pan=msgEl&&msgEl.querySelector('.src-tray-panel');
    if(pan){const op=pan.hidden;pan.hidden=!op;t.setAttribute('aria-expanded',String(op));const ch=t.querySelector('.ask-chev');if(ch)ch.textContent=op?'▾':'▸'}
    return;
  }
  if(d.askSignin){location.href='/login.html';return}
  if(t.id==='ask-x')return toggleAsk(false);
  if(t.id==='ask-clr'){clearToryConversation();return}
  if(t.id==='ask-unquote'){askQuote=null;askAttach=null;renderAsk();if(askEnabled&&matchMedia('(pointer:fine)').matches)$('ask-in').focus();return}
  if(d.askretry){const u=askMsgs[askMsgs.length-2];if(u&&!askBusy){askMsgs.splice(-2);sendAsk(u.text,u.quote||null,u.mentions||null)}return}
  if(d.askMapStop){
    const [pid,latStr,lonStr,placeName]=d.askMapStop.split('|');
    const la=parseFloat(latStr),lo=parseFloat(lonStr);
    toggleOpts(false);toggleLegMenu(false);
    if(innerWidth<1360)toggleFfPop(false);
    if(innerWidth<1360)toggleAsk(false);
    if(pid&&N[pid]&&!N[pid].u13){onlyId=pid;mapBranch='one'}
    else{onlyId=null;mapBranch='all'}
    mapMinYr=null;mapMaxYr=null;mapEndpoints=false;built.m=1;
    go('places');
    setTimeout(()=>{
      drawMap(false,true);
      if(isFinite(la)&&isFinite(lo))animateMapTo({lat:la,lon:lo,k:Math.max(M.k,35)},420,()=>{
        const px=pins.findIndex(p=>p.name===placeName||p.places.some(g=>g.name===placeName||(Math.abs(g.ll[0]-la)<0.15&&Math.abs(g.ll[1]-lo)<0.15)));
        if(px>=0)pinList(px);
      });
    },30);
    return;
  }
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
  if(d.fsearch){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const [tid,term]=d.fsearch.includes('|')?d.fsearch.split('|'):[null,d.fsearch];searchLine=tid&&N[tid]?tid:null;search(true,term);return}
  if(d.flist){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const [kind,tid]=d.flist.split('|');factListPanel(kind,tid);return}
  if(d.crCat!==undefined){crDrawerState.cat=d.crCat;renderCareersDrawer(crDrawerState.tid,false);return}
  if(d.crEra!==undefined){crDrawerState.era=(!d.crEra||crDrawerState.era===d.crEra)?null:d.crEra;renderCareersDrawer(crDrawerState.tid,false);return}
  if(d.crMode){crDrawerState.mode=d.crMode;renderCareersDrawer(crDrawerState.tid,false);return}
  if(t.id==='s-clr'){searchLine=null;hits();$('q').focus();return}
  if(t.id==='gal-clr'){galLine=null;records();syncUrl();return}
  if(t.id==='tl-clr'){tlLine=null;tlMaxYr=null;tlConfOnly=false;timeline();syncUrl();return}
  if(d.galLine){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);ovMode='records';rmode='gal';gkind='all';galLine=d.galLine;built.o=0;return go('overview')}
  if(d.recJump){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const [tid,rf]=d.recJump.split('|');ovMode='records';if(rf==='cited'){rmode='src';gkind='all';galLine=null}else{rmode='gal';gkind=rf==='photo'?'photo':rf==='doc'?'doc':rf==='grave'?'headstone':'all';galLine=tid&&N[tid]?tid:null}built.o=0;return go('overview')}
  if(d.tlFilter){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const [tid,tk,my,cf]=d.tlFilter.split('|');tlView='events';tlLine=tid&&N[tid]?tid:null;tkind=tk==='arrived'?'migrated':(tk||'all');tlMaxYr=my?+my:null;tlConfOnly=cf==='conf';tmode='all';built.t=0;return go('timeline')}
  if(d.mapPlace){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const [tid,pl]=d.mapPlace.split('|');onlyId=tid;mapBranch='one';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;go('places',null,{place:pl,fly:1});return}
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
    else if(d.mclr==='cat'){mapCat=''}
    else if(d.mclr==='heat'){showHeat=false}
    else if(d.mclr==='ov'){setMapOverlay(null,false);return}
    drawMap(false,true);syncUrl();return;
  }
  if(d.tclr){
    if(d.tclr==='focus'){setFocus(homeFocus());go('tree');return}
    if(d.tclr==='gens'){gens=DEF_GENS;drawChart(true);renderOpts();fit(true);syncUrl()}
    else if(d.tclr==='fam'){descExp.clear();famExp.clear();drawChart(true);renderOpts();fit(true)}
    return;
  }
  if(d.ml){if(d.ml==='photos')showPhotoPins=!showPhotoPins;else if(d.ml==='heat')showHeat=!showHeat;else if(d.ml==='arcs')showArcs=!showArcs;drawMap(false,false);syncUrl();return}
  if(d.fly){const [coords,nm]=d.fly.split('|');const [la,lo]=coords.split(',').map(Number);flyToPlace(la,lo,nm);return}
  if(t.id==='mebtn')return toggleMePop();
  if(t.id==='mfit')return fitMapPins(true);
  if(t.id==='m-rst'){stopTimeLapse(false);tlActive=false;$('maptime').classList.remove('on');tlSaved=null;mapBranch='all';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;mapCat='';onlyId=null;drawMap(false,true);syncUrl();return}
  if(d.mcat2!==undefined){mapCat=d.mcat2;if(mapCat)showArcs=true;clampMapYears();drawMap(false,true);if(mapCat)fitMapPins(true);syncUrl();return}
  if(d.mf!==undefined){mapEndpoints=d.mf==='1';clampMapYears();drawMap(false,true);syncUrl();return}
  if(d.mb){mapBranch=d.mb;$('mq').value='';$('mqx').hidden=true;$('m-hits').hidden=true;clampMapYears();drawMap(false,true);syncUrl();return}
  if(d.msel){onlyId=d.msel;mapBranch='one';$('mq').value='';$('mqx').hidden=true;$('m-hits').hidden=true;clampMapYears();drawMap(false,true);fitMapPins(true);syncUrl();return}
  if(t.id==='lb-x'||t.id==='lb-sx')return closeLb();if(t.id==='lb-prev')return stepLb(-1);if(t.id==='lb-next')return stepLb(1);
  if(t.id==='lb-sexp'){const lb=$('lb');if(lb){const on=lb.classList.toggle('sheet-exp');t.setAttribute('aria-expanded',String(on));t.setAttribute('aria-label',on?tr('Collapse details','Contraer detalles'):tr('Expand details','Ampliar detalles'));t.innerHTML=on?'&#9662;':'&#9652;'}return}
  if(t.id==='lb-zi')return zoomLb(1.5);if(t.id==='lb-zo')return zoomLb(1/1.5);if(t.id==='lb-zr')return resetLb();
  if(t.id==='map-toast-x')return hideMapToast();
  if(d.lbback)return popLbHistory();
  if(d.lbtab){lbTab=d.lbtab;renderLbSide(lbList[lbIdx]);syncUrl();return}
  if(d.lbtxt){lbTxtMode=d.lbtxt;renderLbSide(lbList[lbIdx]);return}
  if(d.lbmore){lbShowAllPpl=true;renderLbSide(lbList[lbIdx]);return}
  if(d.co!==undefined){const bx=d.cobox?d.cobox.split(',').map(Number):null;if(bx&&bx.length===4){const lb=$('lb');if(lb&&lb.classList.contains('sheet-exp')){lb.classList.remove('sheet-exp');const eb=$('lb-sexp');if(eb){eb.setAttribute('aria-expanded','false');eb.setAttribute('aria-label',tr('Expand details','Ampliar detalles'));eb.innerHTML='&#9652;'}}focusLbBox(bx,d.co)}return}
  if(d.lbcmp){openLbUrl(d.lbcmp,null,true);return}
  if(t.id==='lb-wipe-toggle'||d.lbwipetog){toggleLbWipe();return}
  if(t.id==='lb-wipe-x'){exitLbWipe();return}
  if(d.mov){setMapOverlay(d.mov,true);toggleMapOpts(false);return}
  if(d.movmode){mapOvMode=d.movmode;syncMapOvBar();renderMapCanvas();return}
  if(t.id==='mapov-zoom'){zoomToOverlay(getActiveMapOv());return}
  if(t.id==='mapov-x'){setMapOverlay(null,false);return}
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
      else if(storyView==='book'&&(storyBookCh==='end'||d.stfGo)&&firstExt){storyBookCh=firstExt;targetCh=firstExt}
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
  if(d.stfs!==undefined){setStoryFs(!storyFs);return}
  if(t.id==='st-toc-btn'){storyTocOpen=!storyTocOpen;const toc=$('st-btoc');if(toc)toc.hidden=!storyTocOpen;t.setAttribute('aria-expanded',String(storyTocOpen));return}
  if(d.stjump){jumpToStoryCh(d.stjump,true);return}
  if(d.stsrc){const dt=$(d.stsrc);if(dt){dt.open=!dt.open;t.setAttribute('aria-expanded',String(dt.open));t.classList.toggle('open',dt.open)}return}
  if(d.fn){const el=$(d.fn);if(el){const dt=el.closest('details');if(dt){dt.open=true;if(dt.id){const sb=document.querySelector(`[data-stsrc="${dt.id}"]`);if(sb){sb.setAttribute('aria-expanded','true');sb.classList.add('open')}}}el.scrollIntoView({behavior:REDUCED()?'auto':'smooth',block:'center'});el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1250)}return}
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
  if(d.gn){gens=+d.gn;drawChart(false);renderOpts();fit(true);mark();syncUrl();return}
  if(d.z){const [w,f]=d.z.split(':');return w==='fan'?zoomFan(+f,innerWidth/2,innerHeight/2,true):zoomMap(+f,innerWidth/2,innerHeight/2,true)}
  if(d.go){toggleOpts(false);toggleLegMenu(false);if(innerWidth<1360)toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);closeLb();search(false);return go(view,d.go)}
  if(d.stfull){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);return openStoryOnTree(d.stfull)}
  if(d.center){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);const cid=d.center,kidsOnly=!N[cid].pa.length&&kids[cid]&&kids[cid].length;if(kidsOnly){layout='tree';try{localStorage.setItem('ft_layout',layout)}catch{}}setFocus(cid);if(kidsOnly){initTreeExp(Math.min(3,gens));descExp.add(cid)}return go('tree')}
  if(d.map){toggleFfPop(false);if(innerWidth<1360)toggleAsk(false);onlyId=d.map;mapBranch='one';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;built.m=1;go('places');setTimeout(()=>{drawMap(false,true);fitMapPins(true)},30);return}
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
    _hay=sorted.map(i=>[i,fold(N[i].n+' '+(N[i].on||[]).map(o=>o.name).join(' ')+' '+N[i].bp+' '+(N[i].b||'')+' '+(N[i].cr||[]).map(c=>(c.role||'')+' '+(c.org||'')).join(' ')+' '+heritageWords(N[i]))]);
  }
  return _hay;
}
let hitIdx=0,searchLine=null,searchScope='all';
function renderFindScope(instant=false){
  const wrap=$('find-scope-wrap'),pl=$('find-scope');
  if(!wrap||!pl)return;
  const show=Boolean(PETS.length&&!searchLine);
  wrap.hidden=!show;
  if(!show)return;
  if(!['all','people','pets'].includes(searchScope))searchScope='all';
  const lbls={all:tr('All','Todos'),people:tr('People','Personas'),pets:`${tr('Pets','Mascotas')} <b>${PETS.length}</b>`};
  pl.querySelectorAll('button[data-fsc]').forEach(b=>{
    const k=b.dataset.fsc;
    b.innerHTML=lbls[k]||k;
    const on=k===searchScope;
    b.classList.toggle('on',on);
    b.setAttribute('aria-selected',String(on));
  });
  requestAnimationFrame(()=>syncSlider(pl,instant));
}
function quickJumps(){const s=[ROOT];N[ROOT].pa.forEach(([p])=>{s.push(p);N[p].pa.forEach(([g])=>s.push(g))});ids.filter(i=>N[i].img&&!s.includes(i)).slice(0,5).forEach(i=>s.push(i));return s}
function hits(){const words=fold($('q').value.trim()).split(/\s+/).filter(Boolean);hitIdx=0;
  const lineSet=searchLine&&N[searchLine]?(anc[searchLine]||(anc[searchLine]=up(searchLine))):null;
  const scope=lineSet?'people':(PETS.length?searchScope:'people');
  let l=[];
  if(scope!=='pets'){
    if(words.length){
      const hay=getHay();
      for(let idx=0;idx<hay.length;idx++){
        const [i,h]=hay[idx];
        if(lineSet&&(!lineSet.has(i)||i===searchLine))continue;
        let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
        if(ok)l.push(i);
      }
    }else l=quickJumps();
  }
  let directPets=[],ownerPets=[];
  if(scope!=='people'&&!lineSet&&PETS.length){
    if(words.length){
      for(const pt of PETS){
        const directHay=fold([pt.n,(pt.on||[]).join(' '),pt.sp,petSpLbl(pt.sp),petSpLbl(pt.sp,true),pt.br||'',pt.br_es||'',pt.co||'',pt.co_es||'',(pt.tr||[]).join(' '),(pt.tr_es||[]).join(' '),pt.sum||'',pt.sum_es||'',(pt.no||[]).join(' '),'pet','pets','mascota','mascotas'].join(' '));
        if(words.every(w=>directHay.includes(w))){directPets.push(pt);continue}
        const owNames=(pt.ow||[]).map(oid=>N[oid]?N[oid].n:'').join(' ');
        if(owNames&&words.every(w=>(directHay+' '+fold(owNames)).includes(w)))ownerPets.push(pt);
      }
    }else if(scope==='pets'){
      directPets=[...PETS];
    }
  }
  const petMatches=[...directPets,...ownerPets];
  const petsFirst=scope==='pets'||directPets.length>0||!l.length;
  const showSecHd=scope==='all'&&words.length>0&&petMatches.length>0&&l.length>0;
  const petBlock=petMatches.length?(showSecHd?`<div class="sm mut" style="padding:8px 4px 2px">${tr('Pets','Mascotas')} (${petMatches.length})</div>`:'')+petMatches.map((pt,ix)=>petRow(pt,petsFirst&&ix===0)).join(''):'';
  const pplBlock=l.length?(showSecHd?`<div class="sm mut" style="padding:8px 4px 2px">${tr('People','Personas')} (${l.length})</div>`:'')+l.slice(0,30).map((i,ix)=>per(i).replace('class="per"','class="per'+((!petsFirst||!petMatches.length)&&ix===0?' hi':'')+'"')).join(''):'';
  const scopeChip=lineSet?`<div style="padding:6px 2px 2px"><button class="chip" id="s-clr" style="margin:0;border-color:var(--ac);color:var(--ac)">${tr(`In ${esc(first(searchLine))}'s ancestors (${l.length})`,`En antepasados de ${esc(first(searchLine))} (${l.length})`)} &times;</button></div>`:'';
  const emptyHdr=!words.length?(scope==='pets'?`<div class="sm mut" style="padding:8px 4px 2px">${tr(`All family pets (${petMatches.length})`,`Todas las mascotas (${petMatches.length})`)}</div>`:`<div class="sm mut" style="padding:8px 4px 2px">${tr('Quick jumps','Accesos rápidos')}</div>`):'';
  const bodyHtml=petsFirst?(petBlock+pplBlock):(pplBlock+petBlock);
  const noMatch=scope==='pets'?tr('No pets match that search.','Ninguna mascota coincide con esa búsqueda.'):(scope==='all'&&PETS.length?tr('No people or pets match that search.','Ninguna persona ni mascota coincide con esa búsqueda.'):tr('No one by that name, town, or year.','Nadie coincide con ese nombre, lugar o año.'));
  $('hits').innerHTML=scopeChip+emptyHdr+(bodyHtml||`<p class="mut">${noMatch}</p>`)+(l.length>30?`<p class="mut">${tr(`${l.length-30} more. Keep typing.`,`${l.length-30} más. Sigue escribiendo.`)}</p>`:'')}
function search(on,preset){
  const el=$('find'),btn=$('open');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleMePop(false);toggleAsk(false);toggleFfPop(false);if(innerWidth<1160&&$('panel').classList.contains('on'))go(view);if(preset===undefined)searchLine=null;$('q').value=preset||'';renderFindScope(true);hits();setTimeout(()=>$('q').focus(),40)}
  else searchLine=null;
  el.classList.toggle('on',next);
  if(btn){btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next)}
  syncDrawer();
}
let qt;
$('q').oninput=()=>{clearTimeout(qt);qt=setTimeout(hits,40)};$('q').onkeydown=e=>{const bs=[...$('hits').querySelectorAll('[data-go],[data-pet]')];if(!bs.length)return;
  if(e.key==='ArrowDown'){e.preventDefault();hitIdx=(hitIdx+1)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===hitIdx));bs[hitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='ArrowUp'){e.preventDefault();hitIdx=(hitIdx-1+bs.length)%bs.length;bs.forEach((b,k)=>b.classList.toggle('hi',k===hitIdx));bs[hitIdx].scrollIntoView({block:'nearest'})}
  else if(e.key==='Enter'){e.preventDefault();(bs[hitIdx]||bs[0]).click()}};
addEventListener('keydown',e=>{const typing=/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
  if($('lb').classList.contains('on')&&!($('contrib-modal')&&$('contrib-modal').classList.contains('on'))){
    if(e.key==='Tab'){
      const f=[...$('lb').querySelectorAll('button:not([disabled]):not([hidden]),a[href]:not([hidden]),[tabindex]:not([tabindex="-1"]):not([hidden])')].filter(el=>el.offsetParent!==null);
      if(f.length){const i=f.indexOf(document.activeElement);e.preventDefault();f[e.shiftKey?(i<=0?f.length-1:i-1):(i<0||i>=f.length-1?0:i+1)].focus()}
      return;
    }
    if(e.key==='Escape')return closeLb();if(e.key==='ArrowLeft')return stepLb(-1);if(e.key==='ArrowRight')return stepLb(1);if(e.key==='='||e.key==='+')return zoomLb(1.4);if(e.key==='-')return zoomLb(1/1.4);if(e.key==='0')return resetLb();return}
  if((e.key==='k'&&(e.metaKey||e.ctrlKey))||(e.key==='/'&&!typing)){e.preventDefault();search(true);return}
  if(e.key==='Escape'){if($('contrib-modal')&&$('contrib-modal').classList.contains('on'))return closeContribModal();if($('launch')&&$('launch').classList.contains('on'))return toggleLaunch(false);if($('welcome')&&$('welcome').classList.contains('on'))return toggleWelcome(false);if($('priv').classList.contains('on'))return togglePrivacy(false);if($('askpanel').classList.contains('on'))toggleAsk(false);else if($('ffpop').classList.contains('on')){if(ffPickOpen){ffPickOpen=false;const pk=$('ff-pick'),pb=$('ff-pick-btn');if(pk)pk.hidden=true;if(pb)pb.setAttribute('aria-expanded','false')}else toggleFfPop(false)}else if($('mepop').classList.contains('on'))toggleMePop(false);else if($('leg-menu')&&$('leg-menu').classList.contains('on'))toggleLegMenu(false);else if($('opts').classList.contains('on'))toggleOpts(false);else if($('mapopts').classList.contains('on'))toggleMapOpts(false);else if($('find').classList.contains('on'))search(false);else if($('panel').classList.contains('on'))go(view);else if(storyTocOpen){storyTocOpen=false;const toc=$('st-btoc'),tb=$('st-toc-btn');if(toc)toc.hidden=true;if(tb)tb.setAttribute('aria-expanded','false')}else if(view==='story'&&storyFs){setStoryFs(false)}return}
  if(typing||e.metaKey||e.ctrlKey||e.altKey)return;
  if(view==='story'&&storyView==='book'&&!$('panel').classList.contains('on')&&!$('ffpop').classList.contains('on')&&!$('askpanel').classList.contains('on')&&!$('find').classList.contains('on')){
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      const btn=document.querySelector(e.key==='ArrowLeft'?'.st-bnav .st-bprev':'.st-upnext.st-bnext, .st-bnav .st-bnext, .st-cover .st-bnext');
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
  let top=innerWidth<=860?136:156,bot=innerWidth<=860?124:84;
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
let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(()=>{renderOpts();renderFfBtn();syncAllSliders(true);if(typeof syncToryLayout==='function')syncToryLayout();if(view==='tree')fit(false);if(view==='places'){M=clampMap(M);drawMap(true,false)}},150)});
function maybeShowWelcome(){
  if(!D.W)return;
  if($('lb')&&$('lb').classList.contains('on'))return;
  if(/[?&]doc=/.test(location.hash))return;
  const k='ft_welcome_'+(D.W.v||'1');
  let seen=false;try{seen=!!localStorage.getItem(k)}catch{}
  if(!seen)toggleWelcome(true);
}
function refreshAskEnabledUi(){
  if(view==='overview')renderOvFacts();
  if(view==='story'){built.s=0;renderStoryReader(activeStoryCh);built.s=1}
  if($('panel').classList.contains('on')){
    if(sel)panel(sel,activePt,activePlf,activePmf);
    else if(activePlace&&placePin)renderPinList(placeK,placePin);
    else if(activeGap)renderGapPanel(activeGap);
  }
  if($('lb').classList.contains('on')&&lbList[lbIdx])renderLbSide(lbList[lbIdx]);
  if($('askpanel').classList.contains('on'))renderAsk();
}
if(location.protocol.startsWith('http')){
  fetch('/api/auth/me').then(r=>r.ok?r.json():null).then(d=>{
    if(d){
      const nextAsk=Boolean(d.askEnabled);
      if(nextAsk!==askEnabled){askEnabled=nextAsk;refreshAskEnabledUi()}
      if(d.email){
        $('me-auth').hidden=false;$('me-email').textContent=d.email;
        if(d.pid&&N[d.pid])applyAuthMe(d.pid);
      }
    }
    maybeShowWelcome();
  }).catch(()=>{maybeShowWelcome()});
}else{maybeShowWelcome()}
/* ---------- Tory (Family Historian + Unified Fun Facts) ---------- */
let askMsgs=[],askBusy=false,askFocus=null,askOffer=false,askAbort=null,askQuote=null,askAttach=null;
let askWide=false,askFactTarget=null,askFactOpenIdx=-1,askFactCursor=1,askUserScrolledUp=false,askReturn=null,lbReturn=false,lastClearedMsgs=null;
const askMentions=new Map();
let askMentionList=[],askMentionIdx=0,askMentionRange=null;
let askSlowTimer=null,askLiveNode=null,askToastTimer=null;

function showAskToast(msg,undoFn){
  const el=$('ask-toast'),m=$('ask-toast-msg'),ub=$('ask-toast-undo');
  if(!el||!m||!ub)return;
  m.textContent=msg;
  if(undoFn){
    ub.hidden=false;ub.textContent=tr('Undo','Deshacer');
    ub.onclick=()=>{el.hidden=true;undoFn()};
  }else{ub.hidden=true;ub.onclick=null}
  el.hidden=false;
  clearTimeout(askToastTimer);
  askToastTimer=setTimeout(()=>{el.hidden=true},undoFn?4200:2200);
}
function syncToryLayout(){
  const askOn=$('askpanel')&&$('askpanel').classList.contains('on');
  const panelOn=$('panel')&&$('panel').classList.contains('on');
  const lbOn=$('lb')&&$('lb').classList.contains('on');
  const canTwoPane=innerWidth>=1360;
  const both=Boolean(askOn&&panelOn&&canTwoPane&&!lbOn);
  document.body.classList.toggle('ask-both',both);
  document.body.classList.toggle('ask-wide',Boolean(askWide&&!both));
  if($('ask-backdrop'))$('ask-backdrop').classList.toggle('on',Boolean(askOn&&innerWidth<=860));
  if($('ask-expand'))$('ask-expand').setAttribute('aria-pressed',String(Boolean(askWide&&!both)));
  const cr=$('ask-crumb');
  if(cr){
    if(askOn&&askReturn&&!both){
      cr.hidden=false;
      cr.innerHTML=`<button type="button" data-ask-back="1">&larr; ${tr('Back to','Volver a')} ${esc(askReturn.label)}</button>`;
    }else{cr.hidden=true;cr.innerHTML=''}
  }
}
function returnFromTory(){
  const ret=askReturn;askReturn=null;
  toggleAsk(false);
  if(!ret)return;
  if(ret.kind==='doc'&&ret.url){openLbUrl(ret.url)}
  else if(ret.kind==='person'&&ret.id&&N[ret.id]){go(view||'tree',ret.id)}
  else if(ret.kind==='place'&&ret.name){go('places',null,{place:ret.name})}
}
function pickRandomToryFact(){
  const facts=getToryFacts();
  if(!facts.length){askFactOpenIdx=0;askFactCursor=0;return}
  let idx=Math.floor(Math.random()*facts.length);
  if(facts.length>1&&idx===askFactOpenIdx)idx=(idx+1+Math.floor(Math.random()*(facts.length-1)))%facts.length;
  askFactOpenIdx=idx;
  askFactCursor=(idx+1)%facts.length;
}
function onToryViewerChange(newMe){
  askFactTarget=null;askFactOpenIdx=-1;pickRandomToryFact();
  if(askMsgs.length>0){
    askMsgs.push({role:'divider',viewerName:first(newMe),anim:true});
  }
  if($('askpanel')&&$('askpanel').classList.contains('on'))renderAsk();
}
function openToryFacts(forId){
  askFactTarget=(forId&&N[forId])?forId:null;
  pickRandomToryFact();
  askFocus=null;askOffer=false;askQuote=null;askAttach=null;
  if(askMsgs.length){
    pushNextToryFact();
    toggleAsk(true);
  }else{
    toggleAsk(true);
  }
}
function getToryFacts(targetId){
  const tid=targetId||askFactTarget||me;
  return buildFacts(tid).map(f=>{
    // Strictly skip any u13 portrait
    let safeImg=f.img||'';
    if(safeImg){
      const match=f.attr&&f.attr.match(/data-go="([^"]+)"/);
      if(match&&N[match[1]]&&N[match[1]].u13)safeImg='';
    }
    return {...f,img:safeImg};
  });
}
function renderToryFactCard(f){
  const vis=f.img?`<img class="tory-ff-ava" src="${esc(th(f.img))}" alt="" loading="lazy" decoding="async">`:`<div class="tory-ff-ico" aria-hidden="true">${f.ico}</div>`;
  const actBtn=f.act?`<button type="button" class="tory-ff-chip pri" ${f.attr}>${esc(f.act)} &rarr;</button>`:'';
  const askBtn=askEnabled?`<button type="button" class="tory-ff-chip ask-cta" data-ask-fact="${esc(f.h)}">${tr('Tell me more','Cuéntame más')}</button>`:'';
  return `<div class="tory-ff-card">${vis}<div class="tory-ff-body"><span class="tory-ff-kicker">${f.ico} ${esc(f.tag)}</span><div class="tory-ff-title">${esc(f.h)}</div><div class="tory-ff-hook">${esc(f.p)}</div><div class="tory-ff-acts">${actBtn}${askBtn}</div></div></div>`;
}
function pushNextToryFact(){
  const facts=getToryFacts();
  if(!facts.length)return;
  const idx=askFactCursor%facts.length;
  askFactCursor=(idx+1)%facts.length;
  const f=facts[idx];
  askMsgs.push({role:'user',text:tr('Show me another fun fact','Cuéntame otro dato curioso'),anim:true});
  askMsgs.push({role:'model',kind:'fact',fact:f,text:`${f.h}\n\n${f.p}`,steps:[],sources:[],cards:[],followups:[],anim:true});
  renderAsk();
  scrollAskBottom(true);
}
function clearToryConversation(){
  if(askAbort){askAbort.abort();askAbort=null}
  clearTimeout(askSlowTimer);askSlowTimer=null;
  askBusy=false;askLiveNode=null;
  if(askMsgs.length){
    const prev=askMsgs.slice();
    lastClearedMsgs=prev;
    showAskToast(tr('Conversation cleared','Conversación reiniciada'),()=>{
      askMsgs=prev;lastClearedMsgs=null;renderAsk();scrollAskBottom(true);
    });
  }
  askMsgs=[];askFocus=null;askOffer=false;askQuote=null;askAttach=null;askReturn=null;pickRandomToryFact();
  renderAsk();
  if(askEnabled&&matchMedia('(pointer:fine)').matches)$('ask-in').focus();
}
function askQuoting(quote){
  if(!askEnabled)return;
  askQuote=quote;
  askAttach={kind:quote.whole?'chapter':'quote',title:quote.label||tr('Selected passage','Fragmento seleccionado'),sub:quote.whole?tr('Family Story chapter','Capítulo de Historia familiar'):'',excerpt:quote.whole?'':quote.text};
  askFocus=null;askOffer=false;
  toggleAsk(true);
  scrollAskBottom(false);
  if(matchMedia('(pointer:fine)').matches)$('ask-in').focus({preventScroll:true});
}
function askChapter(id,suggest){
  if(!askEnabled)return;
  const art=$('ch-'+id);if(!art)return;
  const text=[...art.querySelectorAll('.st-sub,.st-p,.st-quote')].map(el=>el.textContent.replace(/\[\d+\]/g,'').trim()).filter(Boolean).join('\n').slice(0,6000);
  const h=art.querySelector('h2');
  const title=h?h.textContent.trim():'';
  askQuote={text,label:title,whole:true,suggest:suggest||''};
  askAttach={kind:'chapter',title,sub:tr('Family Story chapter','Capítulo de Historia familiar'),suggest:suggest||''};
  askFocus=null;askOffer=false;askReturn=null;
  toggleAsk(true);
  scrollAskBottom(false);
  if(matchMedia('(pointer:fine)').matches)$('ask-in').focus({preventScroll:true});
}
function askAbout(i){
  if(!askEnabled||!N[i]||N[i].u13)return;
  askFocus=i;askOffer=true;askQuote=null;
  askAttach={kind:'person',id:i,title:dispName(i),sub:[rel(i),life(N[i])].filter(Boolean).join(' · '),img:N[i].img||''};
  if(innerWidth<1360&&$('panel').classList.contains('on'))askReturn={kind:'person',id:i,label:dispName(i)};
  else askReturn=null;
  toggleAsk(true);
  scrollAskBottom(false);
}
function askWithPrompt(i,prompt){
  if(!askEnabled||!N[i]||N[i].u13)return;
  askFocus=i;askOffer=false;askQuote=null;
  askAttach={kind:'person',id:i,title:dispName(i),sub:[rel(i),life(N[i])].filter(Boolean).join(' · '),img:N[i].img||''};
  if(innerWidth<1360&&$('panel').classList.contains('on'))askReturn={kind:'person',id:i,label:dispName(i)};
  toggleAsk(true);
  sendAsk(prompt);
}
function askDocument(url){
  if(!askEnabled||!url)return;
  const ann=ANNOT[url],g=GAL.find(x=>x.u===url);
  const title=(ann&&ann.title?locTxt(ann.title):medTitle((g&&g.t)||url.split('/').pop()));
  const meta=ann?[ann.date,ann.archive].filter(Boolean).join(' · '):'';
  const snippet=ann&&(ann.summary?locTxt(ann.summary):(ann.translation?locTxt(ann.translation):ann.transcription))||'';
  const qText=[title,meta,snippet].filter(Boolean).join('\n').slice(0,4000);
  askQuote={text:qText,label:title,whole:true};
  askAttach={kind:'doc',url,title,sub:meta||tr('Archived record','Registro archivado'),img:url};
  askFocus=(ann&&ann.people&&ann.people[0]&&N[ann.people[0]]&&!N[ann.people[0]].u13)?ann.people[0]:null;
  askOffer=false;
  askReturn={kind:'doc',url,label:tr('document','documento')};
  closeLb();
  toggleAsk(true);
  scrollAskBottom(false);
  if(matchMedia('(pointer:fine)').matches)$('ask-in').focus({preventScroll:true});
}
function askPlace(placeName){
  if(!askEnabled||!placeName)return;
  const filterBits=[];
  if(mapBranch&&mapBranch!=='all'){
    const bId=mapBranch==='one'?onlyId:mapBranch;
    if(bId&&N[bId])filterBits.push(tr(`${first(bId)}'s line`,`línea de ${first(bId)}`));
  }
  if(mapMinYr||mapMaxYr)filterBits.push(`${mapMinYr||''}–${mapMaxYr||tr('today','hoy')}`);
  const sub=filterBits.length?filterBits.join(' · '):tr('Places map','Mapa de lugares');
  askQuote={text:tr(`Place: ${placeName}${filterBits.length?` (${filterBits.join(', ')})`:''}`,`Lugar: ${placeName}${filterBits.length?` (${filterBits.join(', ')})`:''}`),label:placeName,whole:true};
  askAttach={kind:'place',name:placeName,title:placeName,sub};
  askFocus=null;askOffer=false;
  if(innerWidth<1360&&$('panel').classList.contains('on'))askReturn={kind:'place',name:placeName,label:placeName};
  else askReturn=null;
  toggleAsk(true);
  scrollAskBottom(false);
  if(matchMedia('(pointer:fine)').matches)$('ask-in').focus({preventScroll:true});
}
function personQs(i){
  const nm=dispName(i),f=first(i),n=N[i];
  const qs=[tr(`Tell me about ${nm}`,`Cuéntame sobre ${nm}`)];
  if(i!==me)qs.push(tr(`How is ${nm} related to ${first(me)}?`,`¿Qué parentesco tiene ${nm} con ${first(me)}?`));
  else qs.push(tr(`Where do ${f}'s ancestors come from?`,`¿De dónde vienen los antepasados de ${f}?`));
  if(isResearchOn()&&n&&!n.lv&&(RQ[i]||n.pa.length<2)){
    qs.push(tr(`What records are still missing for ${f}'s line?`,`¿Qué registros faltan todavía en la línea de ${f}?`));
  }else{
    qs.push(tr(`What records and towns tell ${f}'s story?`,`¿Qué registros y lugares cuentan la historia de ${f}?`));
  }
  return qs.slice(0,3);
}
function buildDynamicStarters(){
  const nm=first(me);
  if(!askEnabled){
    return getToryFacts().length?[{kind:'fact',label:tr('Show me another fun fact','Otro dato curioso')}]:[];
  }
  if(askAttach){
    if(askAttach.kind==='person'&&askAttach.id&&N[askAttach.id]){
      const q=personQs(askAttach.id)[0];
      return q?[{kind:'q',label:q}]:[];
    }
    if(askAttach.kind==='doc'){
      return [{kind:'q',label:tr('Summarize this record','Resume este registro')}];
    }
    if(askAttach.kind==='place'){
      const pl=String(askAttach.title||'').split(',')[0].trim()||askAttach.title;
      return [{kind:'q',label:tr(`Who lived in ${pl}?`,`¿Quiénes vivieron en ${pl}?`)}];
    }
    if(askAttach.kind==='chapter'){
      const s=askAttach.suggest&&askAttach.suggest.length<=46?askAttach.suggest:'';
      return [{kind:'q',label:s||tr('What records back up this chapter?','¿Qué registros respaldan este capítulo?')}];
    }
    return [{kind:'q',label:tr('Explain this in context','Explica esto en contexto')}];
  }
  // If user just asked for a fun fact, keep offering another fun fact
  const lastMsg=askMsgs.length?askMsgs[askMsgs.length-1]:null;
  if(lastMsg&&lastMsg.kind==='fact'&&getToryFacts().length){
    return [{kind:'fact',label:tr('Show me another fun fact','Otro dato curioso')}];
  }
  // After a live Tory reply, show its single best follow-up
  const lastModel=[...askMsgs].reverse().find(m=>m.role==='model'&&m.kind!=='fact'&&!m.err&&!m.streaming);
  if(lastModel&&lastModel.followups&&lastModel.followups.length){
    for(const rawQ of lastModel.followups){
      const q=String(rawQ||'').trim();
      if(!q)continue;
      const isFact=/fun fact|dato curioso/i.test(q);
      if(isFact){if(getToryFacts().length)return [{kind:'fact',label:q}];continue}
      return [{kind:'q',label:q}];
    }
  }
  // Fresh open: 1 short, high-signal option tailored to the active surface
  if(sel&&N[sel]&&!N[sel].u13){
    const pn=first(sel);
    return [{kind:'q',label:tr(`Tell me ${pn}'s story`,`Cuéntame la historia de ${pn}`)}];
  }
  if(view==='places'){
    if(activePlace){
      const pl=String(activePlace).split(',')[0].trim()||activePlace;
      return [{kind:'q',label:tr(`Who lived in ${pl}?`,`¿Quiénes vivieron en ${pl}?`)}];
    }
    return [{kind:'q',label:tr(`Where do ${nm}'s roots come from?`,`¿De dónde vienen las raíces de ${nm}?`)}];
  }
  if(view==='story'){
    return [{kind:'q',label:tr('What records back up this chapter?','¿Qué registros respaldan este capítulo?')}];
  }
  if(view==='timeline'){
    return [{kind:'q',label:tr('What were the biggest migration eras?','¿Cuáles fueron las grandes migraciones?')}];
  }
  if(getToryFacts().length){
    return [{kind:'fact',label:tr('Show me another fun fact','Otro dato curioso')}];
  }
  if(view==='tree'){
    return [{kind:'q',label:isResearchOn()
      ?tr('Which branches have open leads?','¿Qué ramas tienen pistas abiertas?')
      :tr(`Who is ${nm}'s oldest ancestor?`,`¿Quién es el antepasado más antiguo de ${nm}?`)}];
  }
  return [{kind:'q',label:tr(`Where do ${nm}'s roots come from?`,`¿De dónde vienen las raíces de ${nm}?`)}];
}
function launchCfg(){
  if(!D.L||!D.L.prompt)return null;
  return D.L[lang==='es'?'es':'en']||D.L.en||{};
}
function copyLaunchPrompt(btn){
  if(!D.L||!D.L.prompt)return;
  const lc=launchCfg()||{};
  const done=()=>{
    if(!btn)return;
    const orig=btn.dataset.origLbl||btn.textContent;
    btn.dataset.origLbl=orig;
    btn.classList.add('copied');
    btn.textContent='✓ '+(lc.copiedLabel||tr('Copied!','¡Copiado!'));
    clearTimeout(btn._cpTm);
    btn._cpTm=setTimeout(()=>{btn.classList.remove('copied');btn.textContent=orig},2200);
  };
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(D.L.prompt).then(done).catch(()=>{
      const ta=document.createElement('textarea');ta.value=D.L.prompt;ta.style.cssText='position:fixed;opacity:0';
      document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done()}catch{}ta.remove();
    });
  }else{
    const ta=document.createElement('textarea');ta.value=D.L.prompt;ta.style.cssText='position:fixed;opacity:0';
    document.body.appendChild(ta);ta.select();try{document.execCommand('copy');done()}catch{}ta.remove();
  }
}
function renderLaunch(){
  const lc=launchCfg();if(!lc)return;
  const repo=D.L.repoUrl?`<a class="l-sec" href="${esc(D.L.repoUrl)}" target="_blank" rel="noopener noreferrer">${esc(lc.repoLabel||'GitHub')} &#8599;</a>`:'';
  $('launch-box').innerHTML=
    `<div class="l-hd"><div>${lc.badge?`<div class="l-badge">${esc(lc.badge)}</div>`:''}<h2 id="launch-t">${esc(lc.title||tr('Build your own private family tree','Crea tu propio árbol familiar privado'))}</h2></div><button class="ib" id="launch-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>`+
    (lc.subtitle?`<p class="l-sub">${esc(lc.subtitle)}</p>`:'')+
    `<div class="l-acts"><button type="button" class="l-copy" id="launch-copy" data-copy-launch="1">${esc(lc.copyLabel||tr('Copy agent prompt','Copiar prompt'))}</button>${repo}</div>`+
    `<pre class="l-pre" id="launch-pre">${esc(D.L.prompt)}</pre>`;
}
function toggleLaunch(on){
  if(!launchCfg())return;
  if(on){renderLaunch();toggleMePop(false)}
  $('launch').classList.toggle('on',on);
  if(on){$('launch-box').scrollTop=0;const b=$('launch-copy');if(b)b.focus()}
}
function renderWelcome(){
  if(!D.W)return;
  const w=D.W[lang==='es'?'es':'en']||D.W.en;
  const items=(w.items||[]).map(it=>typeof it==='string'?`<li>${esc(it)}</li>`:`<li>${it.label?`<strong>${esc(it.label)}:</strong> `:''}${esc(it.text||'')}</li>`).join('');
  const langCtl=HAS_ES?`<div class="w-lang" role="group" aria-label="Language"><button data-lang="en" class="${lang!=='es'?'on':''}">EN</button><button data-lang="es" class="${lang==='es'?'on':''}">ES</button></div>`:'';
  const lc=launchCfg();
  const launchHtml=lc?`<div class="w-launch"><div class="w-launch-hd"><span>&#10022; ${esc(lc.welcomeLabel||lc.cardTitle||tr('Build your own','Crea el tuyo'))}</span>${D.L.repoUrl?`<a href="${esc(D.L.repoUrl)}" target="_blank" rel="noopener noreferrer">${esc(lc.repoLabel||'GitHub')} &#8599;</a>`:''}</div>${lc.welcomeText?`<p>${esc(lc.welcomeText)}</p>`:''}<div class="w-launch-acts"><button type="button" class="l-copy" data-copy-launch="1">${esc(lc.copyLabel||tr('Copy agent prompt','Copiar prompt'))}</button><button type="button" class="l-sec" data-launch="1">${esc(lc.viewLabel||tr('View prompt','Ver prompt'))}</button></div></div>`:'';
  $('welcome-box').innerHTML=
    `<div class="w-hd"><h2 id="welcome-t">${esc(w.title||'')}</h2><div class="w-ctl">${langCtl}<button class="ib" id="welcome-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div></div>`+
    (w.intro?`<p class="w-intro">${esc(w.intro)}</p>`:'')+
    (items?`<ul class="w-list">${items}</ul>`:'')+
    launchHtml+
    (w.privacyNote?`<p class="w-priv">${esc(w.privacyNote)}<button type="button" data-privacy="1">${tr('Data privacy','Privacidad de datos')}</button></p>`:'')+
    `<button class="w-cta" id="welcome-cta" type="button">${esc(w.cta||tr('Start exploring','Comenzar a explorar'))}</button>`;
}
function toggleWelcome(on){
  if(!D.W)return;
  if(on){renderWelcome();toggleMePop(false)}
  else{try{localStorage.setItem('ft_welcome_'+(D.W.v||'1'),'1')}catch{}}
  $('welcome').classList.toggle('on',on);
  if(on){$('welcome-box').scrollTop=0;const cta=$('welcome-cta');if(cta)cta.focus()}
  else if(view==='story'&&storyView==='book'&&storyBookCh==='cover'&&$('v-story')){$('v-story').scrollTop=0}
}
function togglePrivacy(on,mode){
  if(on){const p=D.P[lang==='es'?'es':'en'];
    const nm=esc(askName());
    const howHtml=mode==='tory'?`<div class="priv-how"><h3>${tr(`How ${nm} works`,`Cómo funciona ${nm}`)}</h3><ul>`
      +`<li>${tr(`${nm} reads only from this site's saved family records, stories, and annotated scans — never the open web.`,`${nm} consulta solo los registros, historias y documentos anotados guardados en este sitio, nunca la web abierta.`)}</li>`
      +`<li>${tr(`Chatting with ${nm} is read-only and never edits or changes anything in the tree.`,`Conversar con ${nm} es de solo lectura y nunca modifica nada en el árbol.`)}</li>`
      +`<li>${tr(`${nm} can make mistakes — always check the linked sources and profile chips for important details.`,`${nm} puede equivocarse; revisa siempre las fuentes enlazadas y los perfiles para confirmar detalles importantes.`)}</li>`
      +`<li>${tr(`Living relatives' cities and private details stay hidden, and children under 13 are never searched or shown.`,`Las ciudades y datos privados de familiares vivos permanecen ocultos, y los menores de 13 años nunca se muestran ni buscan.`)}</li>`
      +`</ul></div><hr style="border:0;border-top:1px solid var(--line);margin:14px 0">`:'';
    $('priv-box').innerHTML=`<div style="display:flex;justify-content:space-between;align-items:center;gap:8px"><h2 id="priv-t">${mode==='tory'?tr(`How ${nm} works & Privacy`,`Cómo funciona ${nm} y privacidad`):esc(p.title)}</h2><button class="ib" id="priv-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>${howHtml}<p class="mut">${esc(p.intro)}</p>`+p.sections.map(s=>`<h3>${esc(s.h)}</h3><ul>${s.items.map(i=>`<li>${esc(i)}</li>`).join('')}</ul>`).join('');
    toggleMePop(false)}
  $('priv').classList.toggle('on',on);
  if(on){$('priv-box').scrollTop=0;$('priv-x').focus()}
}
function toggleAsk(on){
  const el=$('askpanel'),btn=$('askbtn');if(!el||!btn)return;
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){
    toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleFfPop(false);search(false);toggleMePop(false);
    if(innerWidth<1360&&$('panel').classList.contains('on'))go(view);
    if(!askMsgs.length)pickRandomToryFact();
    renderAsk();
    if(askEnabled&&matchMedia('(pointer:fine)').matches)setTimeout(()=>{$('ask-in')&&$('ask-in').focus()},40);
  }
  el.classList.toggle('on',next);
  syncDrawer();
  btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next);
  fitAsk();
}
function scrollAskBottom(smooth){
  const log=$('ask-log');if(!log)return;
  askUserScrolledUp=false;
  if($('ask-latest'))$('ask-latest').hidden=true;
  if(smooth&&!REDUCED())log.scrollTo({top:log.scrollHeight,behavior:'smooth'});
  else log.scrollTop=log.scrollHeight;
}
$('ask-log').addEventListener('scroll',()=>{
  const log=$('ask-log');if(!log)return;
  const gap=log.scrollHeight-log.scrollTop-log.clientHeight;
  askUserScrolledUp=gap>48;
  if($('ask-latest'))$('ask-latest').hidden=!askUserScrolledUp||(!askBusy&&!askMsgs.length);
},{passive:true});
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
  // Repair stray newlines/whitespace inside [[id|Name]] tokens before HTML escaping
  const normalized=String(raw||'').replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g,(_,id,nm)=>`[[${id.replace(/[\r\n\s]+/g,'')}|${nm.replace(/[\r\n]+/g,' ').trim()}]]`);
  // Escape raw HTML first, then protect inline code before chip/link/markdown formatting
  let s=esc(normalized);
  const tokens=[];
  const stash=html=>{const k=`\u0000T${tokens.length}\u0000`;tokens.push(html);return k};
  s=s.replace(/`([^`]+)`/g,(_,c)=>{
    const cm=c.trim().match(/^(?:\*{1,2}|_{1,2})?\[\[([^\[\]|]+)\|([^\[\]]+)\]\](?:\*{1,2}|_{1,2})?$/);
    if(cm){
      const cid=String(cm[1]||'').replace(/[\r\n\s]+/g,'');
      if(cid&&N[cid])return stash(N[cid].u13?esc(first(cid)):ppChip(cid,{cls:'pchip',label:cm[2]}));
    }
    return stash(`<code>${c}</code>`);
  });
  // Repair unclosed [[id|Name before end-of-line/string so truncated chips still resolve cleanly
  s=s.replace(/\[\[([^\[\]|\r\n]+)\|([^\[\]\r\n]+?)(?=\r?\n|$)/g,(_,id,nm)=>`[[${id.replace(/\s+/g,'')}|${nm.trim()}]]`);
  for(let k=0;k<2;k++)s=s.replace(/(?:\*{1,2}|_{1,2})(\[\[[^\]|]+\|[^\]]+\]\])(?:\*{1,2}|_{1,2})/g,'$1');
  s=s.replace(/\[\[([^\[\]|]+)\|([^\[\]]+)\]\]/g,(_,id,nm)=>{
    const cid=String(id||'').replace(/[\r\n\s]+/g,'');
    if(cid&&N[cid]){
      if(N[cid].u13)return stash(esc(first(cid)));
      return stash(ppChip(cid,{cls:'pchip',label:nm}));
    }
    return stash(`<strong>${nm}</strong>`);
  });
  // Strip any leftover malformed/nested chip brackets so raw [[ or ]] never leak into prose
  s=s.replace(/\[\[[^\]\r\n|]*\|/g,'').replace(/\[\[|\]\]/g,'');
  s=s.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,(_,lbl,u)=>{
    if(/^\s*(?:javascript|data|vbscript):/i.test(u))return lbl;
    return stash(`<a class="nlink" href="${u}" target="_blank" rel="noopener noreferrer">${lbl} &#8599;</a>`);
  });
  s=s.replace(/\*\*([^*]+)\*\*/g,'<strong>$1</strong>');
  s=s.replace(/(^|[^\w])__([^\s_](?:[^_]*[^\s_])?)__(?=[^\w]|$)/g,'$1<strong>$2</strong>');
  s=s.replace(/(^|[\s([—–-])\*([^*\n]+?)\*(?=[\s.,;:!?)\]—–-]|$)/g,'$1<em>$2</em>');
  s=s.replace(/(^|[\s([—–-])_([^_\n]+?)_(?=[\s.,;:!?)\]—–-]|$)/g,'$1<em>$2</em>');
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
function calmStepLabel(raw){
  const s=String(raw||'').trim();
  if(!s)return tr('Checking family records','Consultando registros familiares');
  if(/^[a-z0-9_]+$/.test(s)){
    const map={
      search_people:tr('Searching people in the tree','Buscando personas en el árbol'),
      get_person:tr('Reading person record','Leyendo registro personal'),
      get_relationship:tr('Tracing family connection','Trazando parentesco'),
      get_ancestors:tr('Walking ancestor lines','Recorriendo líneas ancestrales'),
      get_descendants:tr('Checking descendants','Revisando descendientes'),
      get_place:tr('Checking family places','Consultando lugares familiares'),
      get_sources:tr('Reviewing historical sources','Revisando fuentes históricas'),
      get_stories:tr('Reading family stories','Leyendo historias familiares')
    };
    return map[s]||tr('Checking family records','Consultando registros familiares');
  }
  return s;
}
function findMatchingPlaceScenes(replyText,cards=[]){
  const mapTexts=(Array.isArray(cards)?cards:[]).filter(c=>c&&c.type==='map').flatMap(c=>[
    c.title||'',
    ...(Array.isArray(c.places)?c.places:[]).flatMap(p=>[p&&p.label||'',p&&p.place||'']),
    ...(Array.isArray(c.migrations)?c.migrations:[]).flatMap(m=>[m&&m.name||'',m&&m.from||'',m&&m.to||''])
  ]).filter(Boolean);
  const cleanReply=String(replyText||'').replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g,'$2');
  const combined=[cleanReply,...mapTexts].join(' | ').trim();
  if(!combined)return [];
  const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const hay=norm(combined);
  const escRx=w=>w.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const hasWord=w=>w.length>=4&&new RegExp(`(?:^|[^\\p{L}\\p{N}])${escRx(w)}(?:$|[^\\p{L}\\p{N}])`,'u').test(hay);
  const stopRe=/^(1[6-9]\d\d|20\d\d|19\d\ds|c19\d\d|from|with|tower|water|street|building|square|photo|postcard|panorama|upper|town|fair|bridge|library|valley|deck|ships?|city|state|county|united|states|italy|germany|switzerland|spain|france|england|place|archive)$/;
  const matchPlaceStr=plStr=>{
    const np=norm(plStr).trim();
    if(!np||np.length<4)return false;
    const segs=np.split(',').map(x=>x.trim()).filter(Boolean);
    if(segs.length>=2){
      const pair=`${segs[0]}, ${segs[1]}`;
      if(pair.length>=6&&hay.includes(pair))return true;
    }
    const lead=segs[0]||'';
    if(lead.length>=4&&!stopRe.test(lead)&&hasWord(lead))return true;
    return false;
  };
  const out=[],seen=new Set();
  if(typeof STORY!=='undefined'&&STORY&&Array.isArray(STORY.chapters)){
    for(const ch of STORY.chapters){
      for(const b of (ch.blocks||[])){
        const u=safeHref(b&&b.type==='scene'&&(b.url||b.img||b.src||b.u)||'');
        if(!u||seen.has(u)||!/^documents\/places\//i.test(u))continue;
        const cap=locTxt(b.cap||b.caption||'');
        const capAll=[cap,b.caption&&b.caption.en,b.caption&&b.caption.es].filter(Boolean).join(' ');
        const stem=norm(u.replace(/^.*\//,'').replace(/\.[^.]+$/,'').replace(/[_-]+/g,' '));
        const words=stem.split(/\s+/).filter(w=>w.length>=4&&!stopRe.test(w));
        const capHead=norm(capAll).split(/[,—–·.()]/)[0].trim();
        const hit=(words.length&&words.some(hasWord))
          ||(capHead.length>=5&&hay.includes(capHead))
          ||(b.place&&matchPlaceStr(b.place))
          ||(b.place_es&&matchPlaceStr(b.place_es));
        if(hit){
          seen.add(u);
          out.push({u,cap:cap||locTxt(ch.title||''),credit:locTxt(b.credit||''),source:safeHref(b.source||'')});
          if(out.length>=2)return out;
        }
      }
    }
  }
  const pc=C&&C.placeContext;
  if(pc&&typeof pc==='object'){
    for(const [town,cfg] of Object.entries(pc)){
      const ph=cfg&&cfg.photo;
      const u=safeHref(ph&&(ph.url||ph.u)||'');
      if(!u||seen.has(u))continue;
      if(matchPlaceStr(town)||(ph.place&&matchPlaceStr(ph.place))){
        seen.add(u);
        const cap=locTxt(ph.caption||'')||town;
        out.push({u,cap,credit:locTxt(ph.credit||''),source:safeHref(ph.source||'')});
        if(out.length>=2)return out;
      }
    }
  }
  return out;
}
let _askPlaceLLIdx=null;
function _getPlaceLLIdx(){
  if(_askPlaceLLIdx)return _askPlaceLLIdx;
  const idx=new Map();
  const add=(k,ll)=>{
    if(!k||!Array.isArray(ll)||ll.length!==2||!isFinite(+ll[0])||!isFinite(+ll[1]))return;
    const fk=fold(String(k)).trim();
    if(fk&&!idx.has(fk))idx.set(fk,[+ll[0],+ll[1]]);
  };
  for(const src of [D.place_ll,D.PLL]){
    if(src&&typeof src==='object'){
      for(const [k,v] of Object.entries(src))add(k,v);
    }
  }
  if(PL&&typeof PL==='object'){
    for(const obj of Object.values(PL)){
      if(obj&&Array.isArray(obj.ll)){
        if(obj.p)add(obj.p,obj.ll);
        if(obj.pe)add(obj.pe,obj.ll);
      }
    }
  }
  _askPlaceLLIdx=idx;
  return idx;
}
function _fmtMapLabel(placeStr,rawLbl){
  const clean=s=>String(s||'').replace(/\s+/g,' ').trim();
  let lbl=clean(rawLbl);
  if(!lbl){
    const segs=clean(placeStr).split(',').map(x=>x.trim()).filter(Boolean);
    lbl=segs.length>=2?`${segs[0]}, ${segs[1]}`:(segs[0]||'');
  }
  return lbl;
}
function _truncMapLabel(lbl,maxLen=36){
  const s=String(lbl||'').trim();
  if(s.length<=maxLen)return s;
  const cut=s.slice(0,maxLen-1);
  const sp=Math.max(cut.lastIndexOf(','),cut.lastIndexOf(' '));
  return (sp>12?cut.slice(0,sp):cut).replace(/[,\s]+$/,'')+'…';
}
function _inferDocBadge(c,ann,title){
  const rawType=String(c.doc_type||c.kind||(ann&&ann.type)||'').toLowerCase();
  const hay=fold(`${rawType} ${title||''}`);
  let kind='';
  if(/\b(birth|baptis|nacimiento|bautismo)\b/.test(hay))kind=tr('Birth record','Nacimiento');
  else if(/\b(marriage|wedding|license|matrimonio|boda|licencia)\b/.test(hay))kind=tr('Marriage record','Matrimonio');
  else if(/\b(death|burial|obituary|headstone|gravestone|defuncion|sepultura|lapida)\b/.test(hay))kind=tr('Death / burial','Defunción');
  else if(/\b(manifest|passenger|ship|arrival|immigration|pasajeros|manifiesto|barco)\b/.test(hay))kind=tr('Ship manifest','Manifiesto');
  else if(/\b(census|censo)\b/.test(hay))kind=tr('Census','Censo');
  else if(/\b(naturaliz|citizenship|ciudadania)\b/.test(hay))kind=tr('Naturalization','Naturalización');
  else if(/\b(military|draft|muster|enlistment|militar|reclutamiento)\b/.test(hay))kind=tr('Military record','Militar');
  else if(/\b(news|clipping|newspaper|periodico|recorte)\b/.test(hay))kind=tr('Newspaper','Periódico');
  else kind=tr('Archival record','Documento');
  const yrM=String(c.date||(ann&&ann.date)||title||'').match(/\b(1[5-9]\d{2}|20\d{2})\b/);
  return yrM?`${kind} · ${yrM[1]}`:kind;
}
function renderRichCards(cards,replyText=''){
  if(!cards||!cards.length)return '';
  const hasMapCard=cards.some(c=>c&&c.type==='map');
  const placeScenes=hasMapCard?findMatchingPlaceScenes(replyText,cards):[];
  const renderSceneGrid=scenes=>`<div class="rich-photos-grid rich-scenes-grid${scenes.length===1?' single':''}">${scenes.map(sc=>`<figure class="rich-photo-card"><button type="button" class="rich-photo-btn" data-ask-lburl="${esc(sc.u)}" aria-label="${esc(sc.cap||tr('Historical place','Lugar histórico'))}"><img src="${esc(th(sc.u))}" alt="${esc(sc.cap||'')}" decoding="async"></button><figcaption class="rich-photo-cap"><span class="rich-photo-name">${esc(sc.cap||tr('Historical place','Lugar histórico'))}</span><span>${esc(sc.credit?`${tr('Historical scene','Escena histórica')} · ${sc.credit}`:tr('Archive place photo','Foto histórica del lugar'))}</span></figcaption></figure>`).join('')}</div>`;
  const html=cards.map(c=>{
    if(!c||!c.type)return '';
    if(c.type==='photos'){
      const pids=(Array.isArray(c.ids)?c.ids:[]).filter(id=>id&&N[id]&&!N[id].u13);
      const photos=[];
      const seenU=new Set();
      const yrSpan=n=>n?(n.lv?(n.b?`${tr('b.','n.')} ${n.b}`:''):[n.b||'',n.d||''].filter(Boolean).join('–')):'';
      // Pass 1: primary portrait for every mentioned person so nobody gets crowded out
      const maxPhotos=c.compact?4:6;
      for(const id of pids){
        const n=N[id];
        if(n.img&&!seenU.has(n.img)&&photos.length<maxPhotos){
          seenU.add(n.img);
          photos.push({u:n.img,id,name:dispName(id),sub:yrSpan(n)});
        }
      }
      // Pass 2: for explicit photo/appearance queries, fill remaining slots with archived family photos
      if(!c.compact){
        for(let round=0;round<2&&photos.length<maxPhotos;round++){
          for(const id of pids){
            const n=N[id];
            const fams=(n.med||[]).filter(m=>m&&m.k==='photo'&&m.u&&!seenU.has(m.u));
            if(fams[0]&&photos.length<maxPhotos){
              seenU.add(fams[0].u);
              photos.push({u:fams[0].u,id,name:dispName(id),sub:fams[0].t?medTitle(fams[0].t):yrSpan(n)});
            }
          }
        }
      }
      if(!photos.length)return '';
      return `<div class="rich-photos-grid${photos.length===1?' single':''}">${photos.map(ph=>`<figure class="rich-photo-card"><button type="button" class="rich-photo-btn" data-ask-lburl="${esc(ph.u)}" aria-label="${esc(ph.name)}"><img src="${esc(th(ph.u))}" alt="${esc(ph.name)}" decoding="async"></button><figcaption class="rich-photo-cap">${ph.id?`<button type="button" class="rich-photo-name" data-go="${esc(ph.id)}">${esc(ph.name)}</button>`:`<span class="rich-photo-name">${esc(ph.name)}</span>`}${ph.sub?`<span>${esc(ph.sub)}</span>`:''}</figcaption></figure>`).join('')}</div>`;
    }
    if(c.type==='map'){
      const GEO_C={
        'alabama':[32.8,-86.8],'alaska':[64.2,-152.5],'arizona':[34.2,-111.7],'arkansas':[34.8,-92.2],'california':[36.8,-119.4],'colorado':[39.0,-105.5],'connecticut':[41.6,-72.7],'delaware':[39.0,-75.5],'florida':[28.1,-81.6],'georgia':[32.7,-83.4],'hawaii':[20.8,-156.3],'idaho':[44.2,-114.5],'illinois':[40.0,-89.2],'indiana':[39.8,-86.1],'iowa':[42.0,-93.5],'kansas':[38.5,-98.3],'kentucky':[37.5,-85.3],'louisiana':[31.0,-91.9],'maine':[45.3,-69.0],'maryland':[39.0,-76.7],'massachusetts':[42.3,-71.8],'michigan':[44.3,-85.6],'minnesota':[46.3,-94.3],'mississippi':[32.7,-89.7],'missouri':[38.3,-92.5],'montana':[46.9,-110.4],'nebraska':[41.5,-99.8],'nevada':[39.3,-116.6],'new hampshire':[43.7,-71.6],'new jersey':[40.1,-74.4],'new mexico':[34.4,-106.1],'new york':[42.9,-75.5],'north carolina':[35.6,-79.4],'north dakota':[47.4,-100.5],'ohio':[40.4,-82.8],'oklahoma':[35.6,-97.5],'oregon':[44.0,-120.5],'pennsylvania':[40.9,-77.8],'rhode island':[41.7,-71.5],'south carolina':[33.8,-80.9],'south dakota':[44.4,-100.2],'tennessee':[35.8,-86.4],'texas':[31.5,-99.3],'utah':[39.3,-111.7],'vermont':[44.0,-72.7],'virginia':[37.5,-78.7],'washington':[47.4,-120.5],'west virginia':[38.6,-80.6],'wisconsin':[44.6,-89.7],'wyoming':[43.0,-107.5],'district of columbia':[38.9,-77.0],
        'italy':[42.5,12.5],'venezuela':[8.0,-66.0],'germany':[51.1,10.4],'switzerland':[46.8,8.2],'spain':[40.4,-3.7],'mexico':[23.6,-102.5],'united states':[39.5,-98.3],'usa':[39.5,-98.3],'u.s.':[39.5,-98.3],'canada':[56.1,-106.3],'united kingdom':[54.0,-2.0],'england':[52.5,-1.5],'scotland':[56.5,-4.2],'ireland':[53.4,-8.2],'france':[46.6,2.2],'poland':[52.0,19.1],'austria':[47.5,14.5],'netherlands':[52.1,5.3],'belgium':[50.5,4.5],'portugal':[39.4,-8.2]
      };
      const lookupLL=(placeStr,pid)=>{
        const raw=fold(String(placeStr||'')).trim();
        const parts=raw.split(',').map(s=>s.trim()).filter(Boolean);
        const lead=parts[0]||'';
        const matchStr=cand=>{
          const fc=fold(String(cand||'')).trim();
          if(!fc)return false;
          if(!raw)return true;
          return fc===raw||(lead&&lead.length>=3&&(fc===lead||fc.startsWith(lead+',')||fc.includes(lead)));
        };
        const safePid=pid&&N[pid]&&!N[pid].u13?pid:null;
        if(safePid){
          const pn=N[safePid];
          if(Array.isArray(pn.ll)&&pn.ll.length===2&&(!raw||matchStr(pn.pl)||matchStr(pn.bp)))return pn.ll;
          if(Array.isArray(pn.dll)&&pn.dll.length===2&&(matchStr(pn.dpl)||matchStr(pn.dp)))return pn.dll;
          if(Array.isArray(pn.bll)&&pn.bll.length===2&&(matchStr(pn.bpl)||matchStr(pn.bur)))return pn.bll;
          for(const cr of (pn.cr||[])){
            if(cr&&Array.isArray(cr.ll)&&cr.ll.length===2&&(matchStr(cr.place)||matchStr(cr.org)))return cr.ll;
          }
          for(const ed of (pn.ed||[])){
            if(ed&&Array.isArray(ed.ll)&&ed.ll.length===2&&(matchStr(ed.place)||matchStr(ed.school)))return ed.ll;
          }
          for(const ev of (pn.ev||[])){
            if(Array.isArray(ev[5])&&ev[5].length===2&&(matchStr(ev[6])||matchStr(ev[3])))return ev[5];
            if(Array.isArray(ev[7])&&ev[7].length===2&&(matchStr(ev[8])||matchStr(ev[4])))return ev[7];
          }
        }
        if(!raw)return null;
        const pIdx=_getPlaceLLIdx();
        if(pIdx.has(raw))return pIdx.get(raw);
        for(const p of parts){if(p.length>=4&&pIdx.has(p))return pIdx.get(p)}
        const tail=parts.length>=2?parts[parts.length-1]:'';
        let fuzzyMatch=null;
        for(const id of ids){
          const n=N[id];if(!n||n.u13)continue;
          const checks=[
            [n.ll,n.pl,n.bp],
            [n.dll,n.dpl,n.dp],
            [n.bll,n.bpl,n.bur],
            ...(n.cr||[]).map(x=>x&&[x.ll,x.place,x.org]).filter(Boolean),
            ...(n.ed||[]).map(x=>x&&[x.ll,x.place,x.school]).filter(Boolean),
            ...(n.ev||[]).flatMap(e=>[[e[5],e[6],e[3]],[e[7],e[8],e[4]]])
          ];
          for(const [ll,a,b] of checks){
            if(!Array.isArray(ll)||ll.length!==2)continue;
            const fa=fold(a||'').trim(),fb=fold(b||'').trim();
            if((fa&&fa===raw)||(fb&&fb===raw))return ll;
            if(!fuzzyMatch&&lead.length>=4){
              const faLead=fa.split(',')[0].trim(),fbLead=fb.split(',')[0].trim();
              if((faLead===lead||fbLead===lead)&&(!tail||fa.includes(tail)||fb.includes(tail)))fuzzyMatch=ll;
            }
          }
        }
        if(fuzzyMatch)return fuzzyMatch;
        if(GEO_C[raw])return GEO_C[raw];
        for(const part of parts){
          if(GEO_C[part])return GEO_C[part];
          if(part.length===2&&typeof US_ST_ABBR!=='undefined'&&US_ST_ABBR[part]){
            const stName=US_ST_ABBR[part].toLowerCase();
            if(GEO_C[stName])return GEO_C[stName];
          }
        }
        return null;
      };
      const rawMigs=Array.isArray(c.migrations)?c.migrations:[];
      const rawPlaces=Array.isArray(c.places)&&c.places.length?c.places:[];
      const stopCandidates=[];
      const seenStops=new Set();
      const pushStop=(plObj)=>{
        if(!plObj||!plObj.place)return;
        const pid=plObj.personId&&N[plObj.personId]&&!N[plObj.personId].u13?plObj.personId:null;
        const ll=Array.isArray(plObj.ll)&&plObj.ll.length===2?plObj.ll:lookupLL(plObj.place,pid);
        if(!ll)return;
        const lbl=_fmtMapLabel(plObj.place,plObj.label);
        const key=`${ll[0].toFixed(3)},${ll[1].toFixed(3)}|${fold(lbl)}`;
        if(seenStops.has(key))return;
        seenStops.add(key);
        stopCandidates.push({lat:+ll[0],lon:+ll[1],label:lbl,place:plObj.place,years:String(plObj.years||''),kind:plObj.kind||'',personId:pid});
      };
      for(const pl of rawPlaces)pushStop(pl);
      if(!stopCandidates.length&&rawMigs.length){
        for(const mg of rawMigs){
          const mPid=mg&&(mg.personId||mg.id||c.personId);
          const mYr=mg&&mg.year?String(mg.year):'';
          if(mg&&mg.from)pushStop({place:mg.from,years:mYr,kind:'origin',personId:mPid});
          if(mg&&mg.to)pushStop({place:mg.to,years:mYr,kind:'destination',personId:mPid});
        }
      }
      if(stopCandidates.length){
        const pts=stopCandidates;
        const arcPairs=[];
        for(const mg of rawMigs){
          if(!mg||!mg.from||!mg.to)continue;
          const mPid=mg.personId||mg.id||c.personId;
          const fLL=lookupLL(mg.from,mPid),tLL=lookupLL(mg.to,mPid);
          if(fLL&&tLL&&Math.hypot(fLL[0]-tLL[0],fLL[1]-tLL[1])>0.25)arcPairs.push([fLL,tLL]);
        }
        if(!arcPairs.length&&pts.length>=2){
          const uniquePids=new Set(pts.map(p=>p.personId).filter(Boolean));
          if(uniquePids.size<=1&&(c.mode==='migrations'||pts.some(p=>p.years))){
            for(let k=0;k<pts.length-1;k++){
              if(Math.hypot(pts[k].lat-pts[k+1].lat,pts[k].lon-pts[k+1].lon)>0.25){
                arcPairs.push([[pts[k].lat,pts[k].lon],[pts[k+1].lat,pts[k+1].lon]]);
              }
            }
          }
        }
        const allLons=[...pts.map(p=>p.lon),...arcPairs.flatMap(([a,b])=>[a[1],b[1]])];
        const allLats=[...pts.map(p=>p.lat),...arcPairs.flatMap(([a,b])=>[a[0],b[0]])];
        const midLo=(Math.min(...allLons)+Math.max(...allLons))/2,midLa=(Math.min(...allLats)+Math.max(...allLats))/2;
        const kx=Math.max(0.35,Math.cos(midLa*Math.PI/180));
        const spanLo=Math.max(16,(Math.max(...allLons)-Math.min(...allLons))*1.62);
        const spanLa=Math.max(9,(Math.max(...allLats)-Math.min(...allLats))*1.72);
        const W=420,H=pts.length>=3?172:152,sc=Math.min((W-88)/(spanLo*kx),(H-48)/spanLa);
        const px=lo=>W/2+(lo-midLo)*kx*sc,py=la=>H/2-(la-midLa)*sc;
        const halfLo=(W/2)/(kx*sc)+10,halfLa=(H/2)/sc+10;
        const lo0=midLo-halfLo,lo1=midLo+halfLo,la0=midLa-halfLa,la1=midLa+halfLa;
        const decRing=item=>{
          if(Array.isArray(item))return item;
          const out=[];let idx=0,len=item.length,x=0,y=0;
          while(idx<len){let b,sh=0,res=0;do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);x+=(res&1)?~(res>>1):(res>>1);sh=0;res=0;do{b=item.charCodeAt(idx++)-63;res|=(b&31)<<sh;sh+=5}while(b>=32);y+=(res&1)?~(res>>1):(res>>1);out.push([x*0.01,y*0.01])}
          return out;
        };
        const toPaths=(arr,close=true)=>(arr||[]).map(r=>{
          const coords=decRing(r);if(!coords||!coords.length)return '';
          let hit=false;for(let k=0;k<coords.length;k++){const [o,l]=coords[k];if(o>=lo0&&o<=lo1&&l>=la0&&l<=la1){hit=true;break}}
          return hit?'M'+coords.map(([o,l])=>`${px(o).toFixed(1)},${py(l).toFixed(1)}`).join('L')+(close?'Z':''):'';
        }).filter(Boolean).join('');
        const land=toPaths(D.R,true),borders=toPaths(D.B,false);
        const arcsHtml=arcPairs.map(([a,b])=>{
          const x1=px(a[1]),y1=py(a[0]),x2=px(b[1]),y2=py(b[0]);
          const dist=Math.hypot(x2-x1,y2-y1);
          const lift=Math.min(44,Math.max(12,dist*0.24));
          const cx=(x1+x2)/2,cy=Math.max(10,(y1+y2)/2-lift);
          return `<path class="rm-arc map-arc" d="M${x1.toFixed(1)} ${y1.toFixed(1)} Q${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}"/>`;
        }).join('');
        const placedBoxes=[];
        const pinCoords=pts.map(p=>({x:px(p.lon),y:py(p.lat)}));
        // Separate co-located or near-overlapping pins with a deterministic pixel offset so stop numbers stay readable
        const pinGroups=[];
        for(let i=0;i<pinCoords.length;i++){
          const pc=pinCoords[i];
          let grp=pinGroups.find(g=>Math.hypot(pc.x-g.cx,pc.y-g.cy)<8);
          if(!grp){grp={cx:pc.x,cy:pc.y,idxs:[]};pinGroups.push(grp)}
          grp.idxs.push(i);
        }
        for(const grp of pinGroups){
          const k=grp.idxs.length;
          if(k<2)continue;
          if(k===2){
            const [i0,i1]=grp.idxs;
            pinCoords[i0].x=Math.max(10,Math.min(W-10,grp.cx-9.5));
            pinCoords[i1].x=Math.max(10,Math.min(W-10,grp.cx+9.5));
          }else{
            const rad=Math.min(18,9+k*1.5);
            grp.idxs.forEach((pi,j)=>{
              const ang=-Math.PI/2+(2*Math.PI*j)/k;
              pinCoords[pi].x=Math.max(10,Math.min(W-10,grp.cx+rad*Math.cos(ang)));
              pinCoords[pi].y=Math.max(10,Math.min(H-10,grp.cy+rad*Math.sin(ang)));
            });
          }
        }
        const dots=pts.map((p,idx)=>{
          const x=pinCoords[idx].x,y=pinCoords[idx].y;
          const shortTxt=_truncMapLabel(p.label,pts.length>=4?28:36);
          const estW=Math.min(200,Math.max(42,shortTxt.length*6.8+8));
          const estH=15;
          const offsets=[
            [10,4,'start'],[-10,4,'end'],[0,-12,'middle'],[0,20,'middle'],
            [10,-11,'start'],[10,19,'start'],[-10,-11,'end'],[-10,19,'end'],
            [0,-28,'middle'],[0,35,'middle'],
            [14,-26,'start'],[-14,-26,'end'],[14,33,'start'],[-14,33,'end'],
            [0,-44,'middle'],[0,50,'middle'],
            [18,-42,'start'],[-18,-42,'end'],[18,48,'start'],[-18,48,'end'],
            [0,-58,'middle'],[0,64,'middle']
          ];
          let chosen=null,bestScore=Infinity;
          for(const [dx,dy,anchor] of offsets){
            const rawBx=anchor==='start'?x+dx:(anchor==='end'?x+dx-estW:x+dx-estW/2);
            const rawBy=y+dy-11;
            const bx0=Math.max(6,Math.min(W-estW-6,rawBx));
            const by0=Math.max(4,Math.min(H-estH-4,rawBy));
            let boxOverlap=0;
            for(const [ax0,ay0,aw,ah] of placedBoxes){
              const ix=Math.max(0,Math.min(bx0+estW+6,ax0+aw)-Math.max(bx0,ax0));
              const iy=Math.max(0,Math.min(by0+estH+4,ay0+ah)-Math.max(by0,ay0));
              boxOverlap+=ix*iy;
            }
            let pinOverlap=0;
            for(const pc of pinCoords){
              const ix=Math.max(0,Math.min(bx0+estW+3,pc.x+9)-Math.max(bx0-3,pc.x-9));
              const iy=Math.max(0,Math.min(by0+estH+2,pc.y+9)-Math.max(by0-2,pc.y-9));
              pinOverlap+=ix*iy;
            }
            const clampShift=Math.hypot(bx0-rawBx,by0-rawBy);
            const dist=Math.hypot(dx,dy)+clampShift*1.5;
            const score=boxOverlap*120+pinOverlap*180+dist*0.05;
            if(score<bestScore){
              bestScore=score;
              const tx=anchor==='start'?bx0:(anchor==='end'?bx0+estW:bx0+estW/2);
              chosen={bx:bx0,by:by0,tx,ty:by0+11,anchor,dist};
            }
          }
          placedBoxes.push([chosen.bx,chosen.by,estW,estH]);
          const lx=Math.max(chosen.bx,Math.min(chosen.bx+estW,x)),ly=Math.max(chosen.by,Math.min(chosen.by+estH,y));
          const leader=Math.hypot(lx-x,ly-y)>15?`<line class="rm-leader" x1="${x.toFixed(1)}" y1="${y.toFixed(1)}" x2="${lx.toFixed(1)}" y2="${ly.toFixed(1)}"/>`:'';
          const numBadge=pts.length>=2?`<text class="rm-pin-num" x="${x.toFixed(1)}" y="${(y+0.5).toFixed(1)}" text-anchor="middle" dominant-baseline="central" font-size="8.5" font-weight="700" fill="var(--aci)">${idx+1}</text>`:'';
          const rDot=pts.length>=2?6.8:4.8;
          return `<g class="rm-pin" data-map-pin="${idx}"><title>${esc(p.place)}</title>${leader}<circle class="rm-pin-halo" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rDot+4.5}" fill="var(--ac)" opacity=".2"/><circle class="rm-pin-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rDot}" fill="var(--ac)" stroke="var(--card)" stroke-width="1.8"/>${numBadge}<text class="rm-lbl" x="${chosen.tx.toFixed(1)}" y="${chosen.ty.toFixed(1)}" text-anchor="${chosen.anchor}" font-size="10.5" font-weight="600" fill="var(--ink)">${esc(shortTxt)}</text></g>`;
        }).join('');
        const p0=pts[0];
        const ctaPid=pts.find(p=>p.personId&&N[p.personId]&&!N[p.personId].u13)?.personId;
        const ctaAttr=ctaPid?`data-map="${esc(ctaPid)}"`:'data-tab="places"';
        const stopsHtml=pts.map((p,idx)=>{
          const stopMeta=[p.years].filter(Boolean).join('');
          return `<button type="button" class="rich-map-stop" data-map-stop="${idx}" data-ask-map-stop="${esc(p.personId||'')}|${p.lat.toFixed(4)}|${p.lon.toFixed(4)}|${esc(p.place)}" title="${esc(p.place)}">${pts.length>=2?`<span class="rms-num">${idx+1}</span>`:''}<span class="rms-lbl">${esc(p.label)}</span>${stopMeta?`<span class="rms-yr">${esc(stopMeta)}</span>`:''}</button>`;
        }).join('');
        return `<div class="rich-map-card"><svg class="rich-map-svg${pts.length>=3?' is-tall':''}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><rect x="0" y="0" width="${W}" height="${H}" fill="var(--sea)"/>${land?`<path class="rm-land" d="${land}"/>`:''}${borders?`<path class="rm-border" d="${borders}"/>`:''}${arcsHtml}${dots}</svg><div class="rich-map-ft"><div class="rich-map-stops">${stopsHtml}</div><div class="rich-map-ft-row"><span class="rich-map-meta" title="${esc(p0.place)}"><strong>${esc(pts.length>1?`${pts.length} ${tr('places','lugares')}`:p0.label)}</strong><span>${esc(pts.length>1?pts.map(p=>p.label).join(' · '):[p0.place,p0.years].filter(Boolean).join(' · '))}</span></span><button type="button" class="rich-card-cta" ${ctaAttr}>${tr('View on Places map','Ver en el mapa')} &rarr;</button></div></div></div>`;
      }
      const m0=rawMigs[0]||c;
      const from=m0.from||m0.origin||'',to=m0.to||m0.destination||'';
      const fromLbl=_fmtMapLabel(from,''),toLbl=_fmtMapLabel(to,'');
      const shortLbl=fromLbl&&toLbl?`${fromLbl} → ${toLbl}`:(c.label||c.title||tr('Migration route','Ruta migratoria'));
      const fullLbl=from&&to?`${from} → ${to}`:(c.label||shortLbl);
      const yr=m0.year?String(m0.year):(rawMigs.length>1?tr(`${rawMigs.length} journeys`,`${rawMigs.length} viajes`):'');
      const rawPid=m0.personId||m0.id||c.personId;
      const pid=rawPid&&N[rawPid]&&!N[rawPid].u13?rawPid:null;
      const ctaAttr=pid?`data-map="${esc(pid)}"`:'data-tab="places"';
      return `<div class="rich-map-card"><svg class="rich-map-svg" viewBox="0 0 420 116" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><rect x="0" y="0" width="420" height="116" fill="var(--sea)"/><path class="rm-land" d="M0,18 C36,16 68,26 84,48 C72,62 66,80 58,96 L0,104 Z"/><path class="rm-land" d="M284,18 C322,6 376,10 420,24 L420,88 C392,82 374,76 362,90 C350,86 338,74 322,72 C306,78 288,78 278,66 C276,50 292,36 284,18 Z"/><path class="rm-arc map-arc" d="M352 72 Q210 14 74 64"/><circle cx="352" cy="72" r="5" fill="var(--ac)" stroke="var(--card)" stroke-width="2"/><circle cx="74" cy="64" r="5" fill="var(--card)" stroke="var(--ac)" stroke-width="2.2"/>${fromLbl?`<text class="rm-lbl" x="344" y="96" text-anchor="end" font-size="10.5" font-weight="600" fill="var(--ink)">${esc(_truncMapLabel(fromLbl,32))}</text>`:''}${toLbl?`<text class="rm-lbl" x="74" y="88" text-anchor="start" font-size="10.5" font-weight="600" fill="var(--ink)">${esc(_truncMapLabel(toLbl,32))}</text>`:''}</svg><div class="rich-map-ft"><div class="rich-map-ft-row"><span class="rich-map-meta" title="${esc(fullLbl)}"><strong>${esc(shortLbl)}</strong>${yr?`<span>${esc(yr)}</span>`:''}</span><button type="button" class="rich-card-cta" ${ctaAttr}>${tr('View on Places map','Ver en el mapa')} &rarr;</button></div></div></div>`;
    }
    if(c.type==='doc'){
      const u=safeHref(c.doc_key||c.url||c.img||'');if(!u)return '';
      const ann=ANNOT[u];
      if(c.personId&&N[c.personId]&&N[c.personId].u13)return '';
      if(ann&&Array.isArray(ann.people)&&ann.people.length&&ann.people.every(pid=>N[pid]&&N[pid].u13))return '';
      const title=c.title||(ann&&ann.title?locTxt(ann.title):medTitle(u.split('/').pop()));
      const arch=[c.date,c.archive||(ann&&ann.archive)].filter(Boolean).join(' · ');
      const snip=c.snippet||c.excerpt||(ann&&ann.summary?locTxt(ann.summary):'');
      const firstCoBox=ann&&ann.callouts&&ann.callouts[0]&&Array.isArray(ann.callouts[0].box)&&ann.callouts[0].box.length===4?ann.callouts[0].box:null;
      const box=Array.isArray(c.box)&&c.box.length===4?c.box:(Array.isArray(c.hlBox)&&c.hlBox.length===4?c.hlBox:firstCoBox);
      const hl=box?`<span class="rich-doc-hl" style="left:${box[0]*100}%;top:${box[1]*100}%;width:${box[2]*100}%;height:${box[3]*100}%"></span>`:'';
      const badge=_inferDocBadge(c,ann,title);
      const hlTag=box?`<span class="rich-doc-hl-tag">${tr('Callout highlighted','Extracto marcado')}</span>`:'';
      const thumbSrc=th(c.img||u);
      return `<button type="button" class="rich-doc-card" data-ask-lburl="${esc(u)}"${box?` data-lbbox="${box.join(',')}"`:''}><span class="rich-doc-thumb-wrap"><img src="${esc(thumbSrc)}" alt="" decoding="async">${hl}</span><span class="rich-doc-info"><span class="rich-doc-head"><span class="rich-doc-badges"><span class="rich-doc-badge">${esc(badge)}</span>${hlTag}</span><span class="rich-doc-title">${esc(title)}</span>${arch?`<span class="rich-doc-arch">${esc(arch)}</span>`:''}</span>${snip?`<span class="rich-doc-snip">&ldquo;${esc(snip)}&rdquo;</span>`:''}<span class="rich-card-cta">${tr('Inspect full record','Ver registro completo')} &rarr;</span></span></button>`;
    }
    if(c.type==='people'){
      const rawList=Array.isArray(c.items)?c.items.map(x=>typeof x==='string'?x:x&&x.id):(c.ids||c.people||[]);
      const pids=rawList.filter(id=>id&&N[id]&&!N[id].u13);
      if(!pids.length)return '';
      const tiles=pids.slice(0,6).map(id=>{
        const n=N[id];
        const av=n.img?`<img src="${esc(th(n.img))}" alt="" loading="lazy" decoding="async">`:`<span class="rpt-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
        const subTxt=[life(n),!n.lv&&n.pl?n.pl.split(',')[0]:''].filter(Boolean).join(' · ');
        return `<button type="button" class="rich-person-tile" data-go="${esc(id)}">${av}<span class="rpt-meta"><span class="rpt-name">${esc(dispName(id))}</span>${subTxt?`<span class="rpt-sub">${esc(subTxt)}</span>`:''}</span></button>`;
      }).join('');
      return `<div class="rich-people-strip${pids.length>=3?' cols-3':''}">${tiles}</div>`;
    }
    return '';
  }).filter(Boolean);
  if(placeScenes.length){
    html.push(renderSceneGrid(placeScenes));
  }
  if(!html.length)return '';
  return `<div class="rich-cards-grid${html.length>=2?' pair':''}">${html.join('')}</div>`;
}
function renderTorySourceChip(s){
  if(!s)return '';
  const title=s.title||s.t||s.label||'';
  const meta=s.meta||s.archive||s.date||'';
  const url=safeHref(s.url||s.u||'');
  const isLoc=url&&/^(documents\/|ancestry\/media\/)/.test(url)&&/\.(jpe?g|png|webp)$/i.test(url);
  if(isLoc){
    const box=Array.isArray(s.box)&&s.box.length===4?` data-lbbox="${s.box.join(',')}"`:'';
    const isPhoto=/\/(family_photos|portraits|karen_photos)\//i.test(url)||/\(family.*photo/i.test(title);
    const badge=isPhoto?tr('View photo','Ver foto'):tr('View scan','Ver acta');
    return `<button type="button" class="src-chip" data-ask-lburl="${esc(url)}"${box} title="${esc(title)}"><span class="src-l"><span class="src-t">${esc(title)}</span>${meta?`<span class="src-meta">${esc(meta)}</span>`:''}</span><span class="src-badge">${badge}</span></button>`;
  }
  if(url){
    return `<a class="src-chip" href="${esc(url)}" target="_blank" rel="noopener noreferrer" title="${esc(title)}"><span class="src-l"><span class="src-t">${esc(title)}</span>${meta?`<span class="src-meta">${esc(meta)}</span>`:''}</span><span class="src-badge" aria-hidden="true">&#8599;</span></a>`;
  }
  return `<div class="src-chip" title="${esc(title)}"><span class="src-l"><span class="src-t">${esc(title)}</span>${meta?`<span class="src-meta">${esc(meta)}</span>`:''}</span></div>`;
}
function buildCopyText(m){
  if(!m)return '';
  let txt=String(m.text||'');
  txt=txt.replace(/\[\[[^\]|]+\|([^\]]+)\]\]/g,'$1');
  txt=txt.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,'$1 ($2)');
  txt=txt.replace(/\*\*([^*]+)\*\*/g,'$1').replace(/__([^_]+)__/g,'$1').replace(/`([^`]+)`/g,'$1');
  txt=txt.replace(/^#{1,4}\s+/gm,'').trim();
  const srcs=(m.sources||[]).map(s=>s&&(s.title||s.t||s.label)).filter(Boolean);
  if(srcs.length){
    txt+='\n\n'+tr('Sources:','Fuentes:')+'\n'+srcs.map(s=>'- '+s).join('\n');
  }
  return txt;
}
async function copyToryMsg(idx,btn){
  const m=askMsgs[idx];if(!m)return;
  const ok=await copyPlainText(buildCopyText(m));
  if(ok&&btn){
    const prev=btn.innerHTML;
    btn.classList.add('done');
    btn.innerHTML=`&#10003; <span>${tr('Copied','Copiado')}</span>`;
    setTimeout(()=>{if(btn.isConnected){btn.classList.remove('done');btn.innerHTML=prev}},1600);
  }
}
function renderHistInner(m,idx){
  if(m.kind==='fact'&&m.fact){
    const metaBar=`<div class="hist-meta-bar"><span class="sm mut">${tr('From tree records','De los registros del árbol')}</span><button type="button" class="copy-btn" data-ask-copy="${idx}">${COPY_ICO}<span>${tr('Copy','Copiar')}</span></button></div>`;
    return renderToryFactCard(m.fact)+metaBar;
  }
  if(m.err401){
    return `<div class="ask-state-card"><div class="ask-state-ico" aria-hidden="true">&#128274;</div><h3>${tr('Your session expired','Tu sesión venció')}</h3><p>${tr('Please sign in again to continue asking questions about the family tree.','Inicia sesión de nuevo para seguir consultando el árbol familiar.')}</p><button type="button" class="act on" data-ask-signin="1">${tr('Sign in again','Iniciar sesión')}</button></div>`;
  }
  const steps=m.steps||[],sources=m.sources||[],cards=m.cards||[];
  const activeStep=steps.find(s=>!s.done);
  let progHtml='';
  if(m.streaming&&!m.text){
    const cue=activeStep?calmStepLabel(activeStep.label):(steps.length?tr('Putting the answer together…','Redactando la respuesta…'):tr('Checking the family tree…','Consultando el árbol familiar…'));
    const slow=m.slow?`<div class="hist-slow">${tr('Still checking records — this can take a few seconds…','Aún revisando registros — esto puede tomar unos segundos…')}</div>`:'';
    progHtml=`<div class="hist-progress"><span class="breathe-dot" aria-hidden="true"></span><div><div>${esc(cue)}</div>${slow}</div></div>`;
  }
  const proseHtml=m.text?`<div class="hist-prose${m.streaming?' streaming':''}">${fmtAsk(m.text)}</div>`:'';
  const cardsHtml=renderRichCards(cards,m.text||'');
  const stoppedHtml=m.stopped?`<div class="hist-stopped"><span>${tr('Stopped early.','Detenido antes de terminar.')}</span>${!askBusy&&m===askMsgs[askMsgs.length-1]?`<button type="button" class="chip" style="margin:0" data-askretry="1">&#8635; ${tr('Try again','Intentar de nuevo')}</button>`:''}</div>`:'';
  const retryHtml=(m.err&&!m.err401&&!m.stopped&&!askBusy&&m===askMsgs[askMsgs.length-1])?`<div><button type="button" class="chip ask-retry" data-askretry="1">&#8635; ${tr('Try again','Intentar de nuevo')}</button></div>`:'';
  let footerHtml='';
  if(!m.streaming&&m.text&&!m.err401){
    const srcCount=sources.length;
    const srcToggle=srcCount
      ?`<button type="button" class="src-tray-toggle" data-ask-src-tog="${idx}" aria-expanded="false"><span class="ask-chev" aria-hidden="true">&#9656;</span><span>${tr(`Sources checked (${srcCount})`,`Fuentes consultadas (${srcCount})`)}</span></button>`
      :`<span></span>`;
    const copyBtn=`<button type="button" class="copy-btn" data-ask-copy="${idx}">${COPY_ICO}<span>${tr('Copy','Copiar')}</span></button>`;
    const traySteps=steps.length?`<div class="hist-steps">${steps.map(s=>`<div>&#10003; ${esc(calmStepLabel(s.label))}${s.summary?` — <span class="mut">${esc(s.summary)}</span>`:''}</div>`).join('')}</div>`:'';
    const traySrcs=sources.length?`<div class="src-tray-list">${sources.map(renderTorySourceChip).join('')}</div>`:'';
    const tray=srcCount?`<div class="src-tray-panel" hidden>${traySrcs}${traySteps}</div>`:'';
    footerHtml=`<div class="hist-meta-bar">${srcToggle}${copyBtn}</div>${tray}`;
  }
  return progHtml+proseHtml+cardsHtml+stoppedHtml+retryHtml+footerHtml;
}
function renderAskFooter(){
  const ft=$('ask-foot');if(!ft)return;
  ft.innerHTML=lang==='es'
    ?`${esc(askName())} puede equivocarse &middot; <button type="button" class="ask-foot-how" data-privacy="tory">Cómo funciona y privacidad</button>`
    :`${esc(askName())} can make mistakes &middot; <button type="button" class="ask-foot-how" data-privacy="tory">How this works &amp; Privacy</button>`;
}
function renderSuggestBar(){
  const bar=$('ask-suggest');if(!bar)return;
  if(askBusy){bar.innerHTML='';bar.hidden=true;return}
  const pills=buildDynamicStarters();
  bar.hidden=!pills.length;
  bar.innerHTML=pills.map(p=>p.kind==='fact'
    ?`<button type="button" class="sug-pill is-fact" data-ask-fact-more="1">${esc(p.label)}</button>`
    :`<button type="button" class="sug-pill" data-askq="${esc(p.label)}">${esc(p.label)}</button>`
  ).join('');
}
function renderAttachCard(){
  const qb=$('ask-quote');if(!qb)return;
  if(!askAttach&&!askQuote){qb.hidden=true;qb.innerHTML='';return}
  const att=askAttach||{kind:'quote',title:askQuote.label||tr('Selected passage','Fragmento'),excerpt:askQuote.text};
  const thumb=att.img?`<img class="att-thumb" src="${esc(th(att.img))}" alt="">`:`<span class="att-glyph" aria-hidden="true">${TORY_ICO}</span>`;
  const kindLbl=att.kind==='person'?tr('Person','Persona'):att.kind==='doc'?tr('Document','Documento'):att.kind==='place'?tr('Place','Lugar'):att.kind==='chapter'?tr('Story chapter','Capítulo'):tr('Quoted text','Texto citado');
  const exHtml=att.excerpt?`<div class="att-excerpt">&ldquo;${esc(att.excerpt.slice(0,180))}${att.excerpt.length>180?'…':''}&rdquo;</div>`:'';
  qb.hidden=false;
  qb.innerHTML=`<div class="att-card">${thumb}<div class="att-meta"><span class="att-k">${esc(kindLbl)}</span><span class="att-t">${esc(att.title)}</span>${att.sub?`<span class="att-s">${esc(att.sub)}</span>`:''}${exHtml}</div><button type="button" class="ib att-x" id="ask-unquote" aria-label="${tr('Remove attachment','Quitar contexto')}">&times;</button></div>`;
}
function syncAskSend(){
  const b=$('ask-send');if(!b)return;
  if(askBusy){
    b.className='ask-stop';
    b.innerHTML=`<span class="stop-sq" aria-hidden="true"></span><span>${tr('Stop','Detener')}</span>`;
    b.setAttribute('aria-label',tr('Stop','Detener'));
    b.title=tr('Stop','Detener');
  }else{
    b.className='ask-send';
    b.innerHTML='&#8593;';
    b.setAttribute('aria-label',tr('Send','Enviar'));
    b.title=tr('Send','Enviar');
  }
}
function stopAsk(){if(askAbort)askAbort.abort()}
let askLiveRaf=0;
function schedLivePatch(){
  if(!askLiveRaf)askLiveRaf=requestAnimationFrame(()=>{askLiveRaf=0;patchLiveMsg()});
}
function patchLiveMsg(){
  if(!askLiveNode||!askMsgs.length)return;
  const idx=askMsgs.length-1,m=askMsgs[idx];
  if(!m||m.role!=='model')return;
  askLiveNode.className=`msg-hist${m.err&&!m.err401?' err':''}`;
  askLiveNode.innerHTML=renderHistInner(m,idx);
  if(!askUserScrolledUp)scrollAskBottom(false);
  else if($('ask-latest'))$('ask-latest').hidden=false;
}
function renderAsk(){
  syncAskSend();
  syncToryLayout();
  renderAskFooter();
  const nm=first(me);
  $('ask-sub').innerHTML=`${esc(tr('Family historian','Historiadora familiar'))} &middot; ${esc(tr('Framed for','Desde'))} <button type="button" id="ask-viewer-link">${esc(nm)}</button>`;
  $('ask-clr').hidden=!askMsgs.length;
  $('ask-form').hidden=!askEnabled;
  if($('ask-in')){
    $('ask-in').placeholder=askAttach
      ?tr(`Ask ${askName()} about ${askAttach.title}…`,`Pregunta a ${askName()} sobre ${askAttach.title}…`)
      :tr(`Ask ${askName()} anything about the family…`,`Pregunta a ${askName()} sobre la familia…`);
  }
  renderAttachCard();
  renderSuggestBar();

  const thread=$('ask-thread');if(!thread)return;
  let html='';
  if(!askMsgs.length){
    const facts=getToryFacts();
    if(facts.length&&(askFactOpenIdx<0||askFactOpenIdx>=facts.length))pickRandomToryFact();
    const openFacts=facts.length?[facts[askFactOpenIdx]]:[];
    const greet=askAttach
      ?tr(`I have <strong>${esc(askAttach.title)}</strong> ready. Pick a question below or ask anything you'd like to know.`,`Tengo <strong>${esc(askAttach.title)}</strong> a mano. Elige una pregunta abajo o pregúntame lo que quieras.`)
      :tr(`Hi! I'm ${esc(askName())}, your family historian. Here ${openFacts.length===1?'is a highlight':'are a couple of highlights'} from ${esc(first(askFactTarget||me))}'s tree:`,
          `¡Hola! Soy ${esc(askName())}, tu historiadora familiar. Aquí tienes ${openFacts.length===1?'un dato':'un par de datos'} del árbol de ${esc(first(askFactTarget||me))}:`);
    const cardsHtml=openFacts.length&&!askAttach?`<div class="tory-ff-grid${openFacts.length>1?' multi':''}">${openFacts.map(renderToryFactCard).join('')}</div>`:'';
    const offlineNote=!askEnabled?`<div class="offline-mini-banner"><div><strong>${tr('Fun facts work right here','Los datos curiosos funcionan aquí')}</strong>${tr(`Live Q&A with ${esc(askName())} is only enabled on your own deployed site (once you connect an API key).`,`Las preguntas en vivo con ${esc(askName())} solo están disponibles en tu propio sitio publicado (cuando conectas una clave de API).`)}</div></div>`:'';
    html=`<div class="tory-open-msg"><p class="tory-greet">${greet}</p>${cardsHtml}${offlineNote}</div>`;
    askLiveNode=null;
    thread.innerHTML=html;
    scrollAskBottom(false);
    return;
  }

  // Render full thread once (streaming updates patch ONLY askLiveNode!)
  thread.innerHTML=askMsgs.map((m,idx)=>{
    const animCls=m.anim?' msg-enter':'';
    m.anim=false;
    if(m.role==='divider')return `<div class="msg-divider${animCls}"><span>${tr(`Now framed for ${esc(m.viewerName)}`,`Ahora desde ${esc(m.viewerName)}`)}</span></div>`;
    if(m.role==='user'){
      let uTxt=esc(m.text);
      if(m.mentions&&m.mentions.length){
        for(const mn of m.mentions){
          const tok='@'+esc(mn.name);
          if(uTxt.includes(tok))uTxt=uTxt.split(tok).join(`<span class="u-mention">${tok}</span>`);
        }
      }
      return `<div class="msg-user${animCls}">${m.quote&&!m.quote.whole?`<div class="ask-q"><b>${esc(m.quote.label||'')}</b><span>&ldquo;${esc(m.quote.text)}&rdquo;</span></div>`:''}${uTxt}</div>`;
    }
    return `<div class="msg-hist${m.err&&!m.err401?' err':''}${animCls}" data-msg-idx="${idx}">${renderHistInner(m,idx)}</div>`;
  }).join('');
  askLiveNode=askBusy?thread.querySelector(`[data-msg-idx="${askMsgs.length-1}"]`):null;
  if(!askUserScrolledUp)scrollAskBottom(false);
}
async function sendAsk(text,quote,presetMentions){
  const q=String(text||'').trim();
  if(!q||askBusy||!askEnabled)return;
  hideAskMentions();
  const usedMentions=[];
  const seenMentionIds=new Set();
  const pushMention=(mId,mName)=>{
    if(!mId||!mName||seenMentionIds.has(mId)||usedMentions.length>=6)return;
    if(N[mId]&&!N[mId].u13&&q.includes('@'+mName)){
      seenMentionIds.add(mId);
      usedMentions.push({id:mId,name:mName});
    }
  };
  if(Array.isArray(presetMentions)){
    for(const mn of presetMentions)if(mn)pushMention(mn.id,mn.name);
  }
  for(const [mName,mId] of askMentions.entries())pushMention(mId,mName);
  askMentions.clear();
  const sentCtx=askAttach?{kind:askAttach.kind,id:askAttach.id||'',label:askAttach.title||'',meta:askAttach.sub||''}:null;
  if(quote===undefined){quote=askQuote;askQuote=null;askAttach=null}
  const turn=(m,max)=>({role:'user',text:m.text.slice(0,2000),...(m.quote?{quote:{label:m.quote.label,text:m.quote.text.slice(0,max)}}:{})});
  // Build clean history skipping failed, stopped, or offline-fact turns
  const history=[];
  for(let i=0;i<askMsgs.length;i++){
    const m=askMsgs[i];
    if(m.role==='user'){
      const nx=askMsgs[i+1];
      if(nx&&nx.role==='model'&&!nx.err&&!nx.stopped&&nx.kind!=='fact'&&nx.text){
        history.push(turn(m,1500),{role:'model',text:nx.text.slice(0,i+2===askMsgs.length?8000:2000)});
        i++;
      }
    }
  }
  const asked={role:'user',text:q,mentions:usedMentions,quote:quote?{text:quote.text,label:quote.label,whole:quote.whole}:null,anim:true};
  history.push(turn(asked,6000));
  askMsgs.push(asked);
  const live={role:'model',text:'',steps:[],sources:[],cards:[],followups:[],thinking:'',streaming:true,slow:false,anim:true};
  askMsgs.push(live);
  askBusy=true;askOffer=false;askUserScrolledUp=false;
  const ctrl=new AbortController();
  askAbort=ctrl;
  $('ask-in').value='';$('ask-in').style.height='';
  renderAsk();
  clearTimeout(askSlowTimer);
  askSlowTimer=setTimeout(()=>{if(askBusy&&live.streaming&&!live.text){live.slow=true;schedLivePatch()}},6000);
  let finished=false;
  try{
    const resp=await fetch('/api/ask',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({me,lang,focus:askFocus,context:sentCtx,mentions:usedMentions,researchOn:isResearchOn(),messages:history.slice(-12)}),
      signal:ctrl.signal
    });
    const ct=resp.headers.get('content-type')||'';
    if(resp.status===401||(resp.redirected&&resp.url.includes('/login'))){
      live.err=true;live.err401=true;finished=true;return;
    }
    if(resp.status===429){
      throw new Error(tr('Too many questions in a short time — please wait a moment and try again.','Demasiadas preguntas en poco tiempo — espera un momento e intenta de nuevo.'));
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
        if(ev.type==='tool_start'){live.steps.push({id:ev.id,label:ev.label||ev.name||'',done:false,summary:''});schedLivePatch()}
        else if(ev.type==='tool_done'){
          const st=live.steps.find(s=>s.id===ev.id&&!s.done)||live.steps.at(-1);
          if(st){st.done=true;st.summary=ev.summary||''}
          schedLivePatch();
        }
        else if(ev.type==='thinking'){live.thinking+=(ev.text||'')}
        else if(ev.type==='delta'){live.text+=(ev.text||'');schedLivePatch()}
        else if(ev.type==='sources'&&Array.isArray(ev.items||ev.sources)){live.sources=ev.items||ev.sources;schedLivePatch()}
        else if(ev.type==='cards'&&Array.isArray(ev.items||ev.cards)){live.cards=ev.items||ev.cards;schedLivePatch()}
        else if(ev.type==='followups'&&Array.isArray(ev.items||ev.questions)){live.followups=ev.items||ev.questions}
        else if(ev.type==='error'){live.err=true;live.text=(live.text?live.text+'\n\n':'')+(ev.error||'Error');schedLivePatch()}
        if(ev.type==='done'||ev.type==='error')finished=true;
      };
      while(true){
        const {done,value}=await reader.read();
        if(done)break;
        buf+=dec.decode(value,{stream:true});
        let nl;
        while((nl=buf.indexOf('\n'))>=0){handle(buf.slice(0,nl));buf=buf.slice(nl+1)}
        if(finished){try{reader.cancel()}catch{}break}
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
    live.text=location.protocol==='file:'?tr(`Live Q&A with ${askName()} works on the hosted site.`,`Las preguntas en vivo con ${askName()} funcionan en el sitio publicado.`):(err.message||tr('Could not reach the assistant.','No se pudo conectar con el asistente.'));
  }finally{
    clearTimeout(askSlowTimer);askSlowTimer=null;
    for(const s of live.steps)s.done=true;
    live.streaming=false;
    if(askAbort===ctrl){
      askAbort=null;askBusy=false;
      patchLiveMsg();
      askLiveNode=null;
      syncAskSend();
      renderSuggestBar();
      if($('ask-latest'))$('ask-latest').hidden=!askUserScrolledUp;
    }
  }
}
function hideAskMentions(){
  const box=$('ask-mentions');
  if(box){box.hidden=true;box.innerHTML=''}
  askMentionList=[];askMentionIdx=0;askMentionRange=null;
}
function pickAskMention(pid){
  const inp=$('ask-in');
  if(!inp||!N[pid]||N[pid].u13||!askMentionRange)return hideAskMentions();
  const nm=dispName(pid);
  const before=inp.value.slice(0,askMentionRange.start);
  const after=inp.value.slice(askMentionRange.end);
  const inserted='@'+nm+' ';
  inp.value=before+inserted+after;
  askMentions.set(nm,pid);
  const pos=before.length+inserted.length;
  inp.setSelectionRange(pos,pos);
  inp.style.height='auto';inp.style.height=Math.min(110,inp.scrollHeight)+'px';
  hideAskMentions();
  inp.focus();
}
function renderAskMentions(){
  const box=$('ask-mentions');if(!box)return;
  if(!askMentionList.length){hideAskMentions();return}
  box.hidden=false;
  box.innerHTML=`<div class="ask-mentions-h">${tr('Tag a person','Etiquetar a una persona')}</div>`+askMentionList.map((pid,idx)=>{
    const n=N[pid],ava=n.img?`<img class="am-ava" src="${esc(th(n.img))}" alt="">`:`<span class="am-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
    const yr=n.lv?(n.b?`${tr('b.','n.')} ${n.b}`:''):[n.b||'',n.d||''].filter(Boolean).join('–');
    const town=!n.lv?String(n.pl||n.bp||'').split(',')[0].trim():'';
    const sub=[yr,rel(pid),town].filter(Boolean).join(' · ');
    return `<button type="button" class="am-item${idx===askMentionIdx?' on':''}" role="option" aria-selected="${idx===askMentionIdx}" data-am-id="${esc(pid)}">${ava}<span class="am-meta"><span class="am-name">${esc(dispName(pid))}</span>${sub?`<span class="am-sub">${esc(sub)}</span>`:''}</span></button>`;
  }).join('');
  const active=box.querySelector('.am-item.on');
  if(active)active.scrollIntoView({block:'nearest'});
}
function updateAskMentions(){
  const inp=$('ask-in');
  if(!inp||!askEnabled||askBusy)return hideAskMentions();
  const pos=inp.selectionStart??inp.value.length;
  const before=inp.value.slice(0,pos);
  const m=before.match(/(?:^|\s)@([^\n@]{0,32})$/);
  if(!m)return hideAskMentions();
  const atPos=before.lastIndexOf('@');
  const q=fold(m[1].trim());
  const closeSet=new Set([me,sel,...(N[me]?(N[me].pa||[]).map(x=>x[0]):[]),...(N[me]?(N[me].sp||[]).map(x=>x[0]):[]),...(N[me]?(kids[me]||[]).map(x=>x[0]):[])].filter(Boolean));
  const scored=[];
  for(const pid of ids){
    const n=N[pid];
    if(!n||n.u13)continue;
    const dn=fold(dispName(pid));
    const aliases=(n.on||[]).map(a=>fold(String(a.name||'')));
    const isClose=closeSet.has(pid)?0:1;
    if(!q){
      scored.push([isClose,0,pid]);
      continue;
    }
    if(dn.startsWith(q))scored.push([0,isClose,pid]);
    else if(dn.split(/\s+/).some(w=>w.startsWith(q)))scored.push([1,isClose,pid]);
    else if(aliases.some(a=>a.startsWith(q)||a.split(/\s+/).some(w=>w.startsWith(q))))scored.push([2,isClose,pid]);
    else if(dn.includes(q)||aliases.some(a=>a.includes(q)))scored.push([3,isClose,pid]);
  }
  scored.sort((a,b)=>a[0]-b[0]||a[1]-b[1]||(N[a[2]].b||9999)-(N[b[2]].b||9999)||dispName(a[2]).localeCompare(dispName(b[2])));
  askMentionList=scored.slice(0,7).map(x=>x[2]);
  askMentionIdx=0;
  askMentionRange={start:atPos,end:pos};
  renderAskMentions();
}
if($('ask-thread')){
  let _askPeekChip=null,_askPeekAt=0;
  const syncMapPinHi=(ev,on)=>{
    const btn=ev.target&&ev.target.closest&&ev.target.closest('.rich-map-stop[data-map-stop]');
    if(!btn)return;
    const card=btn.closest('.rich-map-card');
    const pin=card&&card.querySelector(`.rm-pin[data-map-pin="${btn.dataset.mapStop}"]`);
    if(pin)pin.classList.toggle('is-hi',on);
  };
  const syncChipPeek=(ev,on)=>{
    const chip=ev.target&&ev.target.closest&&ev.target.closest('.pchip[data-go]');
    if(!chip)return;
    if(on){
      if(ev.pointerType==='touch')return;
      _askPeekChip=chip;_askPeekAt=performance.now();
      if(typeof showPeek==='function')showPeek(chip.dataset.go,chip.getBoundingClientRect(),false);
    }else if(!chip.contains(ev.relatedTarget)){
      if(_askPeekChip===chip)_askPeekChip=null;
      if(typeof hidePeek==='function')hidePeek();
    }
  };
  $('ask-thread').addEventListener('pointerover',ev=>{syncMapPinHi(ev,true);syncChipPeek(ev,true)});
  $('ask-thread').addEventListener('pointerout',ev=>{syncMapPinHi(ev,false);syncChipPeek(ev,false)});
  $('ask-thread').addEventListener('mouseover',ev=>syncChipPeek(ev,true));
  $('ask-thread').addEventListener('mouseout',ev=>syncChipPeek(ev,false));
  $('ask-thread').addEventListener('focusin',ev=>{syncMapPinHi(ev,true);syncChipPeek(ev,true)});
  $('ask-thread').addEventListener('focusout',ev=>{syncMapPinHi(ev,false);syncChipPeek(ev,false)});
  if($('ask-log')){
    $('ask-log').addEventListener('scroll',()=>{
      if(_askPeekChip&&_askPeekChip.isConnected&&performance.now()-_askPeekAt<300&&_askPeekChip.matches(':hover')){
        if(typeof showPeek==='function')showPeek(_askPeekChip.dataset.go,_askPeekChip.getBoundingClientRect(),false);
      }else{
        _askPeekChip=null;
      }
    },{passive:true});
  }
}
if($('ask-mentions')){
  $('ask-mentions').addEventListener('mousedown',e=>{
    const b=e.target.closest('[data-am-id]');
    if(b){e.preventDefault();pickAskMention(b.dataset.amId)}
  });
}
$('ask-form').onsubmit=e=>{e.preventDefault();if(askBusy)return stopAsk();sendAsk($('ask-in').value)};
$('ask-in').onkeydown=e=>{
  if(askMentionList.length){
    if(e.key==='ArrowDown'){e.preventDefault();askMentionIdx=(askMentionIdx+1)%askMentionList.length;return renderAskMentions()}
    if(e.key==='ArrowUp'){e.preventDefault();askMentionIdx=(askMentionIdx-1+askMentionList.length)%askMentionList.length;return renderAskMentions()}
    if(e.key==='Enter'||e.key==='Tab'){e.preventDefault();return pickAskMention(askMentionList[askMentionIdx])}
    if(e.key==='Escape'){e.preventDefault();e.stopPropagation();return hideAskMentions()}
  }
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendAsk($('ask-in').value)}
};
$('ask-in').oninput=e=>{e.target.style.height='auto';e.target.style.height=Math.min(110,e.target.scrollHeight)+'px';updateAskMentions()};
$('ask-in').addEventListener('click',updateAskMentions);
$('ask-in').addEventListener('blur',()=>setTimeout(hideAskMentions,150));

/* ---------- highlight text, then Ask Tory about it ---------- */
const selBtn=document.createElement('button');
selBtn.id='selask';selBtn.type='button';selBtn.hidden=true;
document.body.appendChild(selBtn);
let selPick=null,selTimer=0;
function readSelection(){
  if(!askEnabled)return null;
  const sel=window.getSelection();
  if(!sel||sel.isCollapsed||!sel.rangeCount)return null;
  const text=sel.toString().replace(/\[\d+\]/g,'').replace(/\n{3,}/g,'\n\n').trim();
  if(text.length<3)return null;
  const range=sel.getRangeAt(0),node=range.commonAncestorContainer,el=node.nodeType===1?node:node.parentElement;
  const box=el&&el.closest('#v-overview,#v-story,#v-timeline,#panel,#lb-side .lb-txt,#ask-log .msg-hist');
  if(!box||el.closest('input,textarea'))return null;
  const rects=range.getClientRects(),rect=rects.length?rects[rects.length-1]:range.getBoundingClientRect();
  const isLbTxt=box.classList.contains('lb-txt');
  const head=isLbTxt?document.querySelector('#lb-side .lb-shd h3'):((el.closest('.st-ch')||(box.id==='panel'?box:null))?.querySelector('h2'));
  const label=box.classList.contains('msg-hist')?tr('Earlier answer','Respuesta anterior'):(head?head.textContent.trim():'');
  return {text:text.slice(0,2000),label,rect,fromLb:isLbTxt};
}
function placeSelBtn(){
  const pick=readSelection();
  selPick=pick;
  if(!pick||pick.rect.bottom<0||pick.rect.top>innerHeight){selBtn.hidden=true;return}
  selBtn.innerHTML=`${TORY_ICO}<span>${tr(`Ask ${esc(askName())} about this`,`Preguntar a ${esc(askName())} sobre esto`)}</span>`;
  selBtn.hidden=false;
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
  if(pick.fromLb&&lbList[lbIdx]){askReturn={kind:'doc',url:lbList[lbIdx].u,label:tr('document','documento')};closeLb()}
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
