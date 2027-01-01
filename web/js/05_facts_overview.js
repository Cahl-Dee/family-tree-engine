function _storyChapterLookup(baseId){
  const viewer=(baseId&&N[baseId]&&!N[baseId].u13)?baseId:storyMe();
  const key=`${lang}:${viewer}`;
  if(_stLookupCache.has(key))return _stLookupCache.get(key);
  const {mine,ext}=buildPersonalChapters(viewer);
  const ordered=[
    ...mine.filter(x=>!x.auto&&!x.isClose),
    ...ext.filter(x=>!x.auto&&!x.isClose),
    ...mine.filter(x=>x.auto),
    ...ext.filter(x=>x.auto),
  ];
  const byPid=new Map(),chText=new Map(),chTowns=new Map();
  for(const item of ordered){
    const ch=item.ch;
    const pids=new Set(_chapterPids(ch));
    for(const pid of pids){if(!byPid.has(pid))byPid.set(pid,ch.id)}
    if(item.auto&&ch.branch_person&&N[ch.branch_person]){
      const u=anc[ch.branch_person]||(anc[ch.branch_person]=up(ch.branch_person));
      for(const pid of u.keys()){if(!byPid.has(pid))byPid.set(pid,ch.id)}
    }
    const tParts=[locTxt(ch.title),locTxt(ch.subtitle)];
    const towns=new Set();
    for(const pid of pids){const pl=N[pid]&&N[pid].pl;if(pl&&!BROAD_PL.has(pl))towns.add(fold(pl.split(',')[0].trim()))}
    for(const b of ch.blocks||[]){
      if(b.type==='p'||b.type==='quote')tParts.push(locTxt(b));
      else if(b.type==='map')for(const pt of b.points||[]){if(pt.label){tParts.push(pt.label);towns.add(fold(String(pt.label).split(',')[0].trim()))}}
      else if(b.type==='scene'&&b.caption)tParts.push(locTxt(b.caption));
    }
    chText.set(ch.id,fold(tParts.join(' ')));
    chTowns.set(ch.id,towns);
  }
  const res={ordered,byPid,chText,chTowns};
  _stLookupCache.set(key,res);
  return res;
}
function _storyChapterFor(pids,baseId){
  const list=Array.isArray(pids)?pids:[pids];
  if(!list.length)return null;
  const {byPid}=_storyChapterLookup(baseId);
  for(const pid of list){
    if(pid&&byPid.has(pid))return byPid.get(pid);
  }
  return null;
}
function _storyChapterForTown(townName,baseId){
  const raw=String(townName||'').split(',')[0].trim();
  const tk=fold(raw);
  if(!tk||tk.length<3||BROAD_PL.has(raw))return null;
  const rx=new RegExp(`(?:^|[^a-z0-9])${tk.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')}(?:$|[^a-z0-9])`);
  const {ordered,chText,chTowns}=_storyChapterLookup(baseId);
  for(const item of ordered){
    if(item.auto)continue;
    const cid=item.ch.id;
    if((chTowns.get(cid)&&chTowns.get(cid).has(tk))||rx.test(chText.get(cid)||''))return cid;
  }
  for(const item of ordered){
    if(!item.auto)continue;
    const cid=item.ch.id;
    if((chTowns.get(cid)&&chTowns.get(cid).has(tk))||rx.test(chText.get(cid)||''))return cid;
  }
  return null;
}
function _pinStoryChapters(p){
  if(!p||!STORY||!STORY.chapters)return [];
  const {ordered,chText}=_storyChapterLookup(storyMe());
  const written=ordered.filter(x=>!x.auto&&!x.isClose);
  const tokens=new Set();
  const addTok=s=>{const raw=String(s||'').split(',')[0].trim(),f=fold(raw);if(f&&f.length>=3&&!BROAD_PL.has(raw))tokens.add(f)};
  addTok(p.name);
  (p.places||[]).forEach(g=>addTok(g.name));
  const pinPeople=new Set(p.ids||[]);
  const rxs=[...tokens].map(tk=>new RegExp(`(?:^|[^a-z0-9])${tk.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')}(?:$|[^a-z0-9])`));
  const out=[],seen=new Set();
  for(const item of written){
    const ch=item.ch;
    if(seen.has(ch.id))continue;
    const txt=chText.get(ch.id)||'';
    const mapHit=(ch.blocks||[]).some(b=>b.type==='map'&&(b.points||[]).some(pt=>tokens.has(fold(String(pt.label||'').split(',')[0].trim()))));
    const txtHit=rxs.some(rx=>rx.test(txt));
    const pplHit=_chapterPids(ch).filter(pid=>pinPeople.has(pid)).length>=2;
    if(mapHit||txtHit||pplHit){seen.add(ch.id);out.push(ch);if(out.length>=4)break}
  }
  return out;
}
function buildFacts(baseId){
  const base=baseId||me||ROOT;
  let target=base,viaSp=null;
  let u=anc[target]||(anc[target]=up(target));
  if(u.size<=1&&N[base].sp.length){
    const sp=N[base].sp[0][0];
    if(sp&&N[sp]){const su=anc[sp]||(anc[sp]=up(sp));if(su.size>1){target=sp;viaSp=sp;u=su}}
  }
  const info=_analyzeLine(target,u);
  const {ancList,confQ,longLived,chameleon,journeys,youngMigs,bigFams,bestDyn,oldestConf}=info;
  const name=first(base),tName=first(target);
  const posEn=viaSp?`${name}'s family (through ${tName})`:`${name}'s`;
  const posEs=viaSp?`de ${name} (por ${tName})`:`de ${name}`;
  const out=[];
  if(!ancList.length)return out;

  // 1. Longest-lived ancestor + historical eyewitness span
  if(longLived){
    const [lid,la]=longLived,n=N[lid],rTxt=rel(lid),pre=la.exact?'':'~';
    const span=histSpan(n.b,n.d);
    out.push({
      k:'longevity',ico:'🎂',tag:tr('Longevity record','Récord de longevidad'),img:n.img||'',stch:_storyChapterFor(lid,target),
      h:tr(`Longest documented life: ${pre}${la.y} years`,`Vida más larga documentada: ${pre}${la.y} años`),
      p:span
        ?tr(`${dispName(lid)}${rTxt?` (${rTxt})`:''} lived from ${n.b} to ${n.d} — ${span}.`,`${dispName(lid)}${rTxt?` (${rTxt})`:''} vivió de ${n.b} a ${n.d}: ${span}.`)
        :tr(`${dispName(lid)}${rTxt?` (${rTxt})`:''} lived from ${n.b} to ${n.d}, the longest documented lifespan in ${posEn} direct line.`,`${dispName(lid)}${rTxt?` (${rTxt})`:''} vivió de ${n.b} a ${n.d}, la vida más larga documentada en la línea ${posEs}.`),
      act:tr(`View ${first(lid)}`,`Ver a ${first(lid)}`),attr:`data-go="${esc(lid)}"`
    });
  }

  // 2. Name chameleon (most recorded name/spelling variants across records)
  if(chameleon){
    const n=N[chameleon],cnt=n.on.length,rTxt=rel(chameleon);
    const sample=n.on.map(o=>o.name).filter(Boolean).slice(0,3);
    const more=cnt-sample.length;
    out.push({
      k:'aliases',ico:'🎭',tag:tr('Name chameleon','Camaleón de nombres'),img:n.img||'',stch:_storyChapterFor(chameleon,target),
      h:tr(`${dispName(chameleon)} went by ${cnt} names in records`,`${dispName(chameleon)} apareció con ${cnt} nombres`),
      p:tr(`Clerks recorded ${first(chameleon)}${rTxt?` (${rTxt})`:''} as “${sample.join('”, “')}”${more>0?` and ${more} more`:''}.`,`En los registros, ${first(chameleon)}${rTxt?` (${rTxt})`:''} figura como «${sample.join('», «')}»${more>0?` y ${more} más`:''}.`),
      act:tr(`View ${first(chameleon)}`,`Ver a ${first(chameleon)}`),attr:`data-go="${esc(chameleon)}"`
    });
  }

  // 3. Youngest documented migrant (boldest leap)
  const arrivals=journeys.filter(([,i])=>i!==target);
  const ancYoungMigs=youngMigs.filter(([,,,i])=>i!==target);
  if(ancYoungMigs.length){
    const [ageY,exact,yr,yid,loc,orig]=ancYoungMigs[0],rTxt=rel(yid),rt=fmtMigration(orig,loc,true),pre=exact?'':'~';
    out.push({
      k:'young_migrant',ico:'🎒',tag:tr('Boldest leap','Salto más valiente'),img:N[yid].img||'',stch:_storyChapterFor(yid,target),
      h:tr(`Migrated at just age ${pre}${ageY}`,`Emigró con solo ${pre}${ageY} años`),
      p:tr(`${dispName(yid)}${rTxt?` (${rTxt})`:''} made the move in ${yr}${rt?` — ${rt}`:''}.`,`${dispName(yid)}${rTxt?` (${rTxt})`:''} emprendió el viaje en ${yr}${rt?` — ${rt}`:''}.`),
      act:tr(`View ${first(yid)}`,`Ver a ${first(yid)}`),attr:`data-go="${esc(yid)}"`
    });
  }

  // 4. Full house (largest documented family / most children)
  const ancBigFams=bigFams.filter(([i])=>i!==target);
  if(ancBigFams.length){
    const [topId,topC]=ancBigFams[0];
    const spPair=(N[topId].sp||[]).map(([s])=>s).find(s=>u.has(s)&&(kids[s]||[]).length===topC);
    const coupleSet=new Set([topId,spPair].filter(Boolean));
    const tiedOthers=[];
    const seenTie=new Set(coupleSet);
    for(const [id,c] of ancBigFams){
      if(c!==topC||seenTie.has(id))continue;
      tiedOthers.push(id);seenTie.add(id);
      for(const [s] of N[id].sp||[])if((kids[s]||[]).length===topC)seenTie.add(s);
    }
    const whoLbl=spPair?`${dispName(topId)} & ${dispName(spPair)}`:dispName(topId);
    const rTxt=spPair?'':rel(topId);
    const tieTxt=tiedOthers.length?tr(` — tied with ${tiedOthers.length} other ${tiedOthers.length===1?'family':'families'} in ${posEn} line`,` — empatado con ${tiedOthers.length} ${tiedOthers.length===1?'otra familia':'otras familias'} en la línea ${posEs}`):tr(` — the largest recorded family in ${posEn} line`,` — la familia más numerosa registrada en la línea ${posEs}`);
    out.push({
      k:'big_family',ico:'🏡',tag:tr('Full house','Casa llena'),img:N[topId].img||(spPair&&N[spPair].img)||'',stch:_storyChapterFor([topId,spPair].filter(Boolean),target),
      h:tr(`${topC} children under one roof`,`${topC} hijos bajo un mismo techo`),
      p:tr(`${whoLbl}${rTxt?` (${rTxt})`:''} raised ${topC} children${tieTxt}.`,`${whoLbl}${rTxt?` (${rTxt})`:''} criaron ${topC} hijos${tieTxt}.`),
      act:tr(`View ${first(topId)}`,`Ver a ${first(topId)}`),attr:`data-go="${esc(topId)}"`
    });
  }

  // 5. Birthday twins across generations (exact month+day, non-living, non-baptism)
  const bdayMap=new Map();
  for(const [i] of ancList){
    const n=N[i];if(n.lv||n.pub||!n.bd)continue;
    const p=parseDate(n.bd,n.b);
    if(!p||p.q||!p.m||!p.d)continue;
    const k=`${p.m}-${p.d}`;
    if(!bdayMap.has(k))bdayMap.set(k,[]);
    bdayMap.get(k).push([i,p.y,p.m,p.d]);
  }
  const bdayGroups=[...bdayMap.values()].filter(g=>g.length>=2).map(g=>{
    g.sort((a,b)=>a[1]-b[1]);
    return {g,span:g[g.length-1][1]-g[0][1]};
  }).sort((a,b)=>b.g.length-a.g.length||b.span-a.span);
  if(bdayGroups.length){
    const {g,span}=bdayGroups[0];
    const [,y0,mo,da]=g[0],yrLast=g[g.length-1][1];
    const dateEn=`${MON_EN[mo]} ${da}`,dateEs=`${da} de ${MON_ES[mo]}`;
    const namesEn=g.slice(0,3).map(([i,y])=>`${dispName(i)} (${y})`).join(g.length===2?' and ':', ');
    const namesEs=g.slice(0,3).map(([i,y])=>`${dispName(i)} (${y})`).join(g.length===2?' y ':', ');
    const leadId=g[g.length-1][0];
    out.push({
      k:'bday_twins',ico:'🎉',tag:tr('Birthday twins','Cumpleaños compartido'),img:N[leadId].img||N[g[0][0]].img||'',stch:_storyChapterFor(g.map(([i])=>i),target),
      h:span>=10
        ?tr(`Same birthday, ${span} years apart: ${dateEn}`,`Mismo cumpleaños, ${span} años aparte: ${dateEs}`)
        :tr(`${g.length} ancestors share a ${dateEn} birthday`,`${g.length} antepasados nacieron un ${dateEs}`),
      p:tr(`${namesEn} were all born on ${dateEn}${yrLast>y0?` — spanning ${y0} to ${yrLast}`:''}.`,`${namesEs} nacieron el ${dateEs}${yrLast>y0?` — entre ${y0} y ${yrLast}`:''}.`),
      act:tr(`View ${first(leadId)}`,`Ver a ${first(leadId)}`),attr:`data-go="${esc(leadId)}"`
    });
  }

  // 6. Unbroken hometown dynasty (consecutive non-public generations in the same town)
  if(bestDyn.len>=4&&bestDyn.id&&bestDyn.id!==target){
    const rTxt=rel(bestDyn.id);
    out.push({
      k:'town_streak',ico:'🏛️',tag:tr('Hometown dynasty','Dinastía local'),img:N[bestDyn.id].img||'',stch:_storyChapterFor(bestDyn.id,target)||_storyChapterForTown(bestDyn.town,target),
      h:tr(`${bestDyn.len} straight generations in ${bestDyn.town}`,`${bestDyn.len} generaciones seguidas en ${bestDyn.town}`),
      p:tr(`From ${dispName(bestDyn.id)}${rTxt?` (${rTxt})`:''} back through ${bestDyn.len-1} more documented generations, this branch stayed rooted in ${bestDyn.town}.`,`Desde ${dispName(bestDyn.id)}${rTxt?` (${rTxt})`:''} hasta ${bestDyn.len-1} generaciones atrás, esta rama permaneció en ${bestDyn.town}.`),
      act:tr(`See ${bestDyn.town} on map`,`Ver ${bestDyn.town} en el mapa`),attr:`data-map-place="${esc(target)}|${esc(bestDyn.town)}"`
    });
  }

  // 7. Military service across the family line
  const carAnc=info.carAnc.filter(i=>i!==target);
  const milAnc=info.milAnc.filter(i=>i!==target);
  if(milAnc.length){
    const topMil=milAnc.slice(0,2).map(i=>{const mc=N[i].cr.find(c=>MIL_CAREER_RX.test(`${c.role||''} ${c.org||''}`))||N[i].cr[0];return `${dispName(i)} (${mc.role})`}).join(tr(' and ',' y '));
    out.push({
      k:'military',ico:'🎖️',tag:tr('Military service','Servicio militar'),img:N[milAnc[0]].img||'',stch:_storyChapterFor(milAnc,target),
      h:tr(`${milAnc.length} ancestor${milAnc.length===1?'':'s'} served in the military`,`${milAnc.length} antepasado${milAnc.length===1?'':'s'} sirvieron en las fuerzas armadas`),
      p:tr(`Documented service includes ${topMil}${milAnc.length>2?` and ${milAnc.length-2} more`:''}.`,`El servicio documentado incluye a ${topMil}${milAnc.length>2?` y ${milAnc.length-2} más`:''}.`),
      act:milAnc.length>1?tr(`See all ${milAnc.length} veterans`,`Ver los ${milAnc.length} veteranos`):tr(`View ${first(milAnc[0])}`,`Ver a ${first(milAnc[0])}`),
      attr:milAnc.length>1?`data-flist="military|${esc(target)}"`:`data-go="${esc(milAnc[0])}"`
    });
  }

  // 8. Ancestors in the news & historical press (spotlighting an actual headline)
  const newsAnc=info.newsAnc.filter(i=>i!==target);
  if(newsAnc.length){
    const totNews=newsAnc.reduce((a,i)=>a+N[i].nw.length,0);
    const allClips=newsAnc.flatMap(i=>N[i].nw.map(w=>({i,w,isObit:/obituar|funeral|guestbook|memorial/i.test(`${w.title||''} ${w.publication||''}`)})));
    allClips.sort((a,b)=>(a.isObit-b.isObit)||((N[a.i].b||9999)-(N[b.i].b||9999)));
    const spot=allClips[0];
    const pubMeta=[spot.w.publication,spot.w.date].filter(Boolean).join(', ');
    out.push({
      k:'news',ico:'📰',tag:tr('In the news','En las noticias'),img:N[spot.i].img||'',stch:_storyChapterFor([spot.i,...newsAnc],target),
      h:tr(`${newsAnc.length} ancestor${newsAnc.length===1?'':'s'} in newspapers & historical press`,`${newsAnc.length} antepasado${newsAnc.length===1?'':'s'} en prensa y registros históricos`),
      p:spot.w.title
        ?tr(`Including “${spot.w.title}”${pubMeta?` (${pubMeta})`:''} about ${dispName(spot.i)} — ${totNews} press clip${totNews===1?'':'s'} in total.`,`Incluyendo «${spot.w.title}»${pubMeta?` (${pubMeta})`:''} sobre ${dispName(spot.i)} — ${totNews} recorte${totNews===1?'':'s'} en total.`)
        :tr(`${totNews} article${totNews===1?'':'s'}, obituaries, and historical records across ${newsAnc.length} ancestors.`,`${totNews} artículo${totNews===1?'':'s'}, obituarios y registros históricos de ${newsAnc.length} antepasados.`),
      act:newsAnc.length>1?tr(`See all ${newsAnc.length} in the news`,`Ver los ${newsAnc.length} en prensa`):tr(`View ${first(spot.i)}`,`Ver a ${first(spot.i)}`),
      attr:newsAnc.length>1?`data-flist="news|${esc(target)}"`:`data-go="${esc(spot.i)}"`
    });
  }

  // 9. Earliest documented occupation
  const oldestCar=carAnc.filter(i=>!N[i].lv&&!N[i].pub&&N[i].b).sort((a,b)=>N[a].b-N[b].b)[0];
  if(oldestCar){
    const n=N[oldestCar],c0=careerProfile(n).roles[0]||n.cr[0],rTxt=rel(oldestCar);
    out.push({
      k:'oldest_career',ico:'⚒️',tag:tr('Earliest documented trade','Oficio más antiguo'),img:n.img||'',stch:_storyChapterFor(oldestCar,target),
      h:tr(`Earliest known occupation: born ${n.bt}`,`Oficio más antiguo documentado: n. ${n.bt}`),
      p:tr(`${dispName(oldestCar)}${rTxt?` (${rTxt})`:''} worked as ${c0.role}${c0.years?` (${c0.years})`:''} — the earliest recorded trade in ${posEn} line.`,`${dispName(oldestCar)}${rTxt?` (${rTxt})`:''} trabajó como ${c0.role}${c0.years?` (${c0.years})`:''}, el oficio más antiguo registrado en la línea ${posEs}.`),
      act:tr(`View ${first(oldestCar)}`,`Ver a ${first(oldestCar)}`),attr:`data-go="${esc(oldestCar)}"`,
      act2:tr('Browse careers','Ver carreras'),attr2:`data-flist="careers|${esc(target)}"`
    });
  }

  // 10. Family trades & careers breakdown
  if(carAnc.length>=2){
    const catCnt=new Map();
    for(const i of carAnc){for(const k of careerProfile(N[i]).cats)catCnt.set(k,(catCnt.get(k)||0)+1)}
    const counts=[...catCnt.entries()].filter(([k])=>k!=='other').sort((a,b)=>b[1]-a[1]).map(([k,cnt])=>[k,tr(CAREER_MAP[k][2],CAREER_MAP[k][3]).toLowerCase(),cnt]);
    const topTxt=counts.slice(0,2).map(([,lbl,cnt])=>`${cnt} in ${lbl}`).join(tr(' and ',' y '));
    const topTxtEs=counts.slice(0,2).map(([,lbl,cnt])=>`${cnt} en ${lbl}`).join(' y ');
    const sampleRoles=[];
    for(const i of carAnc){const r=careerProfile(N[i]).roles[0]?.role;if(r&&!sampleRoles.includes(r)&&sampleRoles.length<3)sampleRoles.push(r)}
    out.push({
      k:'careers',ico:'💼',tag:tr('Family trades','Oficios y carreras'),stch:_storyChapterFor(carAnc,target),
      h:tr(`${carAnc.length} ancestors have documented careers`,`${carAnc.length} antepasados tienen oficios o carreras documentados`),
      p:counts.length
        ?tr(`Led by ${topTxt} — explore by category, era, or directly on the tree.`,`Liderado por ${topTxtEs} — explora por categoría, época o directamente en el árbol.`)
        :tr(`Including ${sampleRoles.join(', ')} across ${posEn} family line.`,`Incluyendo ${sampleRoles.join(', ')} en la línea ${posEs}.`),
      act:tr(`Explore ${carAnc.length} careers`,`Explorar ${carAnc.length} carreras`),attr:`data-flist="careers|${esc(target)}"`
    });
  }

  // 11. Star of the archive (most documented ancestor)
  const topDoc=ancList.map(([i])=>[i,(N[i].s||[]).length,(N[i].med||[]).length]).filter(([i,sc])=>!N[i].lv&&!N[i].pub&&sc>=8).sort((a,b)=>b[1]-a[1]||b[2]-a[2])[0];
  if(topDoc){
    const [did,sc,mc]=topDoc,rTxt=rel(did);
    out.push({
      k:'most_documented',ico:'📚',tag:tr('Star of the archive','Estrella del archivo'),img:N[did].img||'',stch:_storyChapterFor(did,target),
      h:tr(`${sc} cited records for one ancestor`,`${sc} registros históricos de un solo antepasado`),
      p:tr(`${dispName(did)}${rTxt?` (${rTxt})`:''} is the most documented person in ${posEn} line${mc>=2?`, with ${mc} preserved photos & scans`:''}.`,`${dispName(did)}${rTxt?` (${rTxt})`:''} es la persona mejor documentada en la línea ${posEs}${mc>=2?`, con ${mc} fotos y actas conservadas`:''}.`),
      act:tr(`View ${first(did)}`,`Ver a ${first(did)}`),attr:`data-go="${esc(did)}"`
    });
  }

  // 12. Oldest confirmed ancestor (Time machine)
  if(oldestConf){
    const n=N[oldestConf],yrs=new Date().getFullYear()-n.b,d=u.get(oldestConf);
    const rTxt=rel(oldestConf)||(lang==='es'?`${d} generaciones arriba`:`${d} generations up`);
    out.push({
      k:'time',ico:'⏳',tag:tr('Time machine','Máquina del tiempo'),img:n.img||'',stch:_storyChapterFor(oldestConf,target),
      h:tr(`${posEn} deepest verified roots go back ${yrs} years`,`Las raíces confirmadas ${posEs} llegan ${yrs} años atrás`),
      p:tr(`${dispName(oldestConf)} (${rTxt}) was born in ${n.bt}${n.pl?` in ${n.pl}`:''} — confirmed by historical records.`,`${dispName(oldestConf)} (${rTxt}) nació en ${n.bt}${n.pl?` en ${n.pl}`:''}, confirmado con registros históricos.`),
      act:tr(`View ${first(oldestConf)}`,`Ver a ${first(oldestConf)}`),attr:`data-go="${esc(oldestConf)}"`
    });
  }

  // 13. Oldest face you can see (Earliest portrait)
  const oldestPic=ancList.map(([i])=>i).filter(i=>N[i].img&&!N[i].lv&&N[i].b).sort((a,b)=>N[a].b-N[b].b)[0];
  if(oldestPic){
    const n=N[oldestPic],rTxt=rel(oldestPic);
    out.push({
      k:'photo',ico:'📷',tag:tr('Oldest portrait','Retrato más antiguo'),img:n.img,stch:_storyChapterFor(oldestPic,target),
      h:tr(`The earliest face you can see: born ${n.bt}`,`El rostro más antiguo que puedes ver: n. ${n.bt}`),
      p:tr(`${dispName(oldestPic)}${rTxt?` (${rTxt})`:''} is the earliest ancestor in ${posEn} line with an archived photograph.`,`${dispName(oldestPic)}${rTxt?` (${rTxt})`:''} es el antepasado más antiguo en la línea ${posEs} con fotografía archivada.`),
      act:tr(`View ${first(oldestPic)}`,`Ver a ${first(oldestPic)}`),attr:`data-go="${esc(oldestPic)}"`
    });
  }

  // 14. Ocean crossers (documented Migration events)
  if(arrivals.length){
    arrivals.sort((a,b)=>a[0]-b[0]);
    const [yr,aid,dt,loc,orig]=arrivals[0],rTxt=rel(aid),ag=fmtAge(calcAge(N[aid],dt||String(yr),yr)),rt=fmtMigration(orig,loc,true);
    out.push({
      k:'arrival',ico:'🚢',tag:tr('Ocean crossers','Viajes migratorios'),img:N[aid].img||'',stch:_storyChapterFor(arrivals.map(([,i])=>i),target),
      h:tr(`${arrivals.length} documented immigrant journey${arrivals.length===1?'':'s'}`,`${arrivals.length} viaje${arrivals.length===1?'':'s'} migratorio${arrivals.length===1?'':'s'} documentado${arrivals.length===1?'':'s'}`),
      p:tr(`The earliest recorded migration in ${posEn} line was ${dispName(aid)}${rTxt?` (${rTxt})`:''} in ${yr}${ag?` (${ag})`:''}${rt?` — ${rt}`:''}.`,`La migración más antigua registrada en la línea ${posEs} fue la de ${dispName(aid)}${rTxt?` (${rTxt})`:''} en ${yr}${ag?` (${ag})`:''}${rt?` — ${rt}`:''}.`),
      act:arrivals.length>1?tr(`See all ${arrivals.length} migrations`,`Ver las ${arrivals.length} migraciones`):tr(`View ${first(aid)}`,`Ver a ${first(aid)}`),
      attr:arrivals.length>1?`data-tl-filter="${esc(target)}|migrated||"`:`data-go="${esc(aid)}"`
    });
  }

  // 15. Global passport (Countries)
  const coCnt=new Map();
  ancList.forEach(([i])=>{const c=originOf(N[i]);if(c!=='unk')coCnt.set(c,(coCnt.get(c)||0)+1)});
  if(coCnt.size>=2){
    const sorted=[...coCnt.entries()].sort((a,b)=>b[1]-a[1]);
    const flags=sorted.map(([c])=>countryMeta(c)[0]).filter(Boolean).join(' ');
    const [topC,topN]=sorted[0],topM=countryMeta(topC),topNm=tr(topM[1],topM[2]);
    const topCoPids=ancList.map(([i])=>i).filter(i=>originOf(N[i])===topC);
    out.push({
      k:'countries',ico:'🌍',tag:tr('Global passport','Pasaporte ancestral'),stch:_storyChapterFor(topCoPids,target),
      h:tr(`${posEn} roots span ${coCnt.size} countries`,`Las raíces ${posEs} abarcan ${coCnt.size} países`),
      p:tr(`${flags} — led by ${topNm} (${topN} ancestors in the tree).`,`${flags} — liderado por ${topNm} (${topN} antepasados en el árbol).`),
      act:tr('Explore on map','Explorar en el mapa'),attr:`data-map="${esc(target)}"`
    });
  }

  // 16. Furthest-flung roots (Haversine distance)
  const pts=[];const seenPl=new Set();
  ancList.forEach(([i])=>{const n=N[i];if(n.ll&&n.pl&&!seenPl.has(n.pl)){seenPl.add(n.pl);pts.push([n.pl,n.ll])}});
  let bestD=0,pair=null;
  for(let a=0;a<pts.length;a++)for(let b=a+1;b<pts.length;b++){
    const d=haversineKm(pts[a][1],pts[b][1]);
    if(d>bestD){bestD=d;pair=[pts[a][0],pts[b][0]]}
  }
  if(pair&&bestD>400){
    const distTxt=lang==='es'?`${Math.round(bestD).toLocaleString()} km`:`${Math.round(bestD*0.621371).toLocaleString()} miles`;
    out.push({
      k:'distance',ico:'🧭',tag:tr('Across the map','A través del mapa'),stch:_storyChapterForTown(pair[0],target)||_storyChapterForTown(pair[1],target),
      h:tr(`${distTxt} separate ${posEn} furthest roots`,`${distTxt} separan las raíces más lejanas ${posEs}`),
      p:tr(`From ${pair[0]} to ${pair[1]}, ${posEn} family story spans oceans and continents.`,`Desde ${pair[0]} hasta ${pair[1]}, la historia familiar ${posEs} cruza océanos y continentes.`),
      act:tr('Open map','Abrir mapa'),attr:`data-map="${esc(target)}"`
    });
  }

  // 17. Ancestral stronghold (Most repeated town)
  const plCnt=new Map();
  ancList.forEach(([i])=>{const pl=N[i].pl;if(pl&&!BROAD_PL.has(pl))plCnt.set(pl,(plCnt.get(pl)||0)+1)});
  const topPl=[...plCnt.entries()].sort((a,b)=>b[1]-a[1])[0];
  if(topPl&&topPl[1]>=3){
    const topPlPids=ancList.map(([i])=>i).filter(i=>N[i].pl===topPl[0]);
    out.push({
      k:'town',ico:'📍',tag:tr('Ancestral hometown','Pueblo ancestral'),stch:_storyChapterForTown(topPl[0],target)||_storyChapterFor(topPlPids,target),
      h:tr(`${topPl[0]} appears ${topPl[1]} times in ${posEn} tree`,`${topPl[0]} aparece ${topPl[1]} veces en el árbol ${posEs}`),
      p:tr(`More of ${posEn} ancestors were born in or near ${topPl[0]} than any other single town.`,`Más antepasados ${posEs} nacieron en ${topPl[0]} o sus alrededores que en cualquier otro pueblo.`),
      act:tr(`See ${topPl[0]} on map`,`Ver ${topPl[0]} en el mapa`),attr:`data-map-place="${esc(target)}|${esc(topPl[0])}"`
    });
  }

  // 18. Most common family first name
  const fnCnt=new Map();
  const skipFn=new Set(['unknown','private','n.n.','infant','unnamed','child','mrs','mrs.','mr','mr.','miss','dr','frau','ehefrau','herr','freiherr','von','van','de','di','[...]']);
  ancList.forEach(([i])=>{const fn=first(i);if(fn&&fn.length>1&&!skipFn.has(fn.toLowerCase()))fnCnt.set(fn,(fnCnt.get(fn)||0)+1)});
  const topFn=[...fnCnt.entries()].sort((a,b)=>b[1]-a[1])[0];
  if(topFn&&topFn[1]>=3){
    const topFnPids=ancList.map(([i])=>i).filter(i=>first(i)===topFn[0]);
    out.push({
      k:'topname',ico:'✨',tag:tr('Name tradition','Tradición de nombres'),stch:_storyChapterFor(topFnPids,target),
      h:tr(`“${topFn[0]}” is the #1 name in ${posEn} ancestry`,`«${topFn[0]}» es el nombre más común en el árbol ${posEs}`),
      p:tr(`It repeats ${topFn[1]} times across ${posEn} ancestors — passed down across generations.`,`Se repite ${topFn[1]} veces entre los antepasados ${posEs}, pasando de generación en generación.`),
      act:tr(`See all ${topFn[1]} “${topFn[0]}”`,`Ver los ${topFn[1]} «${topFn[0]}»`),attr:`data-fsearch="${esc(target)}|${esc(topFn[0])}"`
    });
  }

  // 19. Namesake check
  const myF=fold(first(base));
  const sameName=ancList.map(([i])=>i).filter(i=>fold(first(i))===myF).sort((a,b)=>(N[a].b||9999)-(N[b].b||9999));
  if(sameName.length){
    const ea=sameName[0],rTxt=rel(ea);
    out.push({
      k:'namesake',ico:'🪞',tag:tr('Family namesake','Tocayo familiar'),img:N[ea].img||'',stch:_storyChapterFor(sameName,target),
      h:tr(`${name} shares a first name with ${sameName.length} ancestor${sameName.length===1?'':'s'}`,`${name} comparte nombre con ${sameName.length} antepasado${sameName.length===1?'':'s'}`),
      p:tr(`The earliest namesake in the tree is ${dispName(ea)}${rTxt?` (${rTxt})`:''}${N[ea].bt?`, born ${N[ea].bt}`:''}.`,`El más antiguo en el árbol es ${dispName(ea)}${rTxt?` (${rTxt})`:''}${N[ea].bt?`, n. ${N[ea].bt}`:''}.`),
      act:sameName.length>1?tr(`See all ${sameName.length}`,`Ver los ${sameName.length}`):tr(`View ${first(ea)}`,`Ver a ${first(ea)}`),
      attr:sameName.length>1?`data-fsearch="${esc(target)}|${esc(first(base))}"`:`data-go="${esc(ea)}"`
    });
  }

  // 20. Pre-1776 verified ancestors
  const pre1776=confQ.filter(i=>i!==target&&!N[i].pub&&N[i].b&&N[i].b<1776);
  if(pre1776.length>=2){
    out.push({
      k:'era',ico:'📜',tag:tr('Before 1776','Antes de 1776'),stch:_storyChapterFor(pre1776,target),
      h:tr(`${pre1776.length} of ${posEn} verified ancestors were born before 1776`,`${pre1776.length} antepasados confirmados ${posEs} nacieron antes de 1776`),
      p:tr(`Before 1776, ${posEn} family was already recorded in parish and civil books.`,`Antes de 1776, la familia ${posEs} ya figuraba en libros parroquiales y civiles.`),
      act:tr(`See all ${pre1776.length} on timeline`,`Ver los ${pre1776.length} en cronología`),attr:`data-tl-filter="${esc(target)}|born|1775|conf"`
    });
  }

  // 21. Archived photos & scans in this person's line
  let maxG=0;
  for(const [,d] of u)if(d>maxG)maxG=d;
  const galCnt=GAL.filter(x=>x.i&&u.has(x.i)).length;
  if(galCnt>=3){
    const galPids=GAL.filter(x=>x.i&&u.has(x.i)).map(x=>x.i);
    out.push({
      k:'archive',ico:'🗂️',tag:tr('Preserved archive','Archivo familiar'),stch:_storyChapterFor(galPids,target),
      h:tr(`${galCnt} original photos & scans in ${posEn} line`,`${galCnt} fotos y documentos originales en la línea ${posEs}`),
      p:tr(`Original certificates, parish records, and family portraits preserved across ${maxG} generations.`,`Partidas originales, registros parroquiales y retratos familiares conservados a lo largo de ${maxG} generaciones.`),
      act:tr(`Browse ${galCnt} items`,`Ver los ${galCnt} elementos`),attr:`data-gal-line="${esc(target)}"`
    });
  }

  return out;
}
let crDrawerState={tid:null,cat:'all',era:null,mode:'gen'};
function careerCardHtml(id){
  const n=N[id],crp=careerProfile(n);
  const subParts=[esc(rel(id)),lifeHtml(n,true)].filter(Boolean).join('<br>');
  const pills=crp.roles.map(r=>{
    const meta=[r.org,r.years].filter(Boolean).join(' · ');
    return `<span class="cr-pill"><i class="cr-dot" style="background:var(--cr-${r.cat})"></i><span class="cr-pill-role">${esc(r.role)}</span>${meta?`<span class="cr-pill-meta">· ${esc(meta)}</span>`:''}</span>`;
  }).join('');
  return `<button class="cr-card" data-go="${esc(id)}"><div class="cr-card-hd">${avaHtml(n,'pp-av')}<div style="min-width:0"><div class="cr-card-nm">${esc(dispName(id))}</div>${subParts?`<div class="cr-card-sub">${subParts}</div>`:''}</div></div><div class="cr-pills">${pills}</div></button>`;
}
function renderCareersDrawer(tid,reset=false){
  const target=tid&&N[tid]?tid:me||ROOT;
  if(reset||crDrawerState.tid!==target){crDrawerState={tid:target,cat:'all',era:null,mode:'gen'}}
  const u=anc[target]||(anc[target]=up(target));
  const ancList=[...u.entries()].filter(([,d])=>d>0).sort((a,b)=>a[1]-b[1]||(N[a[0]].b||9999)-(N[b[0]].b||9999)).map(([i])=>i).filter(i=>careerProfile(N[i]).roles.length);
  const useAll=!ancList.length;
  const fullList=useAll?ids.filter(i=>careerProfile(N[i]).roles.length).sort((a,b)=>(N[a].b||9999)-(N[b].b||9999)):ancList;
  if(!fullList.length)return;

  // Build adaptive era/generation bins for "Generations of work" strip
  const withYr=fullList.filter(i=>N[i].b).length;
  const useEras=withYr>=4&&withYr/fullList.length>=0.55;
  const binDefs=useEras?[
    ['pre1850',tr('Before 1850','Antes de 1850'),i=>N[i].b&&N[i].b<1850],
    ['1850s','1850 – 1899',i=>N[i].b>=1850&&N[i].b<1900],
    ['1900s','1900 – 1949',i=>N[i].b>=1900&&N[i].b<1950],
    ['1950p',tr('1950 & later','1950+'),i=>N[i].b>=1950]
  ]:[
    ['g12',tr('Gen 1–2','Gen. 1–2'),i=>(u.get(i)||99)<=2],
    ['g34',tr('Gen 3–4','Gen. 3–4'),i=>{const d=u.get(i)||99;return d>=3&&d<=4}],
    ['g5p',tr('Gen 5+','Gen. 5+'),i=>(u.get(i)||0)>=5]
  ];
  const bins=binDefs.map(([k,lbl,fn])=>{
    const items=fullList.filter(fn);
    const byCat=new Map();
    for(const i of items){const p=careerProfile(N[i]).primary;byCat.set(p,(byCat.get(p)||0)+1)}
    return {k,lbl,fn,items,byCat};
  }).filter(b=>b.items.length>0);
  if(crDrawerState.era&&!bins.some(b=>b.k===crDrawerState.era))crDrawerState.era=null;

  const eraBin=crDrawerState.era?bins.find(b=>b.k===crDrawerState.era):null;
  const afterEra=eraBin?eraBin.items:fullList;

  // Category counts (over current era selection so chips stay accurate)
  const catCnt=new Map();
  for(const i of afterEra){for(const k of careerProfile(N[i]).cats)catCnt.set(k,(catCnt.get(k)||0)+1)}
  const catRows=[...catCnt.entries()].sort((a,b)=>b[1]-a[1]);
  if(crDrawerState.cat!=='all'&&!catCnt.has(crDrawerState.cat))crDrawerState.cat='all';

  const shown=crDrawerState.cat==='all'?afterEra:afterEra.filter(i=>careerProfile(N[i]).cats.includes(crDrawerState.cat));

  // Era strip HTML (only if >=2 populated bins)
  let eraHtml='';
  if(bins.length>=2){
    const maxBin=Math.max(1,...bins.map(b=>b.items.length));
    const rowsHtml=bins.map(b=>{
      const on=crDrawerState.era===b.k,dim=Boolean(crDrawerState.era&&!on);
      const segs=[...b.byCat.entries()].sort((a,b2)=>b2[1]-a[1]).map(([ck,cnt])=>{
        const [,ico,en,es]=CAREER_MAP[ck]||CAREER_MAP.other;
        const pct=Math.max(3,Math.round(cnt/b.items.length*100));
        return `<span class="cr-era-seg" style="width:${pct}%;background:var(--cr-${ck})" title="${esc(`${ico} ${tr(en,es)}: ${cnt}`)}"></span>`;
      }).join('');
      const barW=Math.max(24,Math.round(b.items.length/maxBin*100));
      return `<button type="button" class="cr-era-row${on?' on':''}${dim?' dim':''}" data-cr-era="${b.k}" aria-pressed="${on}"><span class="cr-era-lbl">${esc(b.lbl)}</span><span class="cr-era-bar" style="width:${barW}%">${segs}</span><span class="cr-era-n">${b.items.length}</span></button>`;
    }).join('');
    eraHtml=`<div class="cr-era-box"><div class="cr-era-hd"><span>${esc(useEras?tr('Careers across eras','Carreras por época'):tr('Careers across generations','Carreras por generación'))}</span>${crDrawerState.era?`<button type="button" class="chip" style="margin:0;padding:2px 8px;font-size:11px" data-cr-era="">${esc(tr('All eras','Todas'))}</button>`:''}</div>${rowsHtml}</div>`;
  }

  // Category chips HTML
  const chipsHtml=`<div class="cr-chips"><button type="button" class="cr-chip${crDrawerState.cat==='all'?' on':''}" data-cr-cat="all">${esc(tr('All','Todos'))} <span class="cr-cnt">${afterEra.length}</span></button>`+catRows.map(([ck,cnt])=>{
    const [,ico,en,es]=CAREER_MAP[ck]||CAREER_MAP.other;
    return `<button type="button" class="cr-chip${crDrawerState.cat===ck?' on':''}" data-cr-cat="${ck}"><i class="cr-dot" style="background:var(--cr-${ck})"></i>${ico} ${esc(tr(en,es))} <span class="cr-cnt">${cnt}</span></button>`;
  }).join('')+'</div>';

  // Sort / group controls
  const ctrlHtml=`<div class="cr-ctrl"><span class="sm mut">${esc(tr(`Showing ${shown.length} of ${fullList.length}`,`Mostrando ${shown.length} de ${fullList.length}`))}</span><div class="cr-seg" role="group" aria-label="${esc(tr('Sort careers','Ordenar carreras'))}"><button type="button" class="${crDrawerState.mode==='gen'?'on':''}" data-cr-mode="gen">${esc(tr('Closest','Cercanos'))}</button><button type="button" class="${crDrawerState.mode==='cat'?'on':''}" data-cr-mode="cat">${esc(tr('By category','Por categoría'))}</button><button type="button" class="${crDrawerState.mode==='yr'?'on':''}" data-cr-mode="yr">${esc(tr('Oldest','Más antiguos'))}</button></div></div>`;

  // Cards HTML
  let cardsHtml='';
  if(crDrawerState.mode==='cat'&&crDrawerState.cat==='all'){
    const groups=new Map();
    for(const i of shown){const p=careerProfile(N[i]).primary;if(!groups.has(p))groups.set(p,[]);groups.get(p).push(i)}
    cardsHtml=[...groups.entries()].sort((a,b)=>b[1].length-a[1].length).map(([ck,items])=>{
      const [,ico,en,es]=CAREER_MAP[ck]||CAREER_MAP.other;
      return `<div class="cr-grp-h"><i class="cr-dot" style="background:var(--cr-${ck})"></i><span>${ico} ${esc(tr(en,es))}</span><span class="cr-cnt">(${items.length})</span></div>`+items.map(careerCardHtml).join('');
    }).join('');
  }else{
    const ordered=crDrawerState.mode==='yr'?[...shown].sort((a,b)=>(N[a].b||9999)-(N[b].b||9999)):shown;
    cardsHtml=ordered.map(careerCardHtml).join('');
  }

  const title=useAll?tr('Documented careers','Carreras documentadas'):tr(`Careers in ${first(target)}'s line`,`Carreras en la línea de ${first(target)}`);
  const catCountTot=new Set(fullList.flatMap(i=>careerProfile(N[i]).cats)).size;
  const subTxt=tr(`${fullList.length} people across ${catCountTot} categories`,`${fullList.length} personas en ${catCountTot} categorías`);
  const treeBtnLbl=crDrawerState.cat!=='all'
    ?tr(`Show on tree`,`Ver en el árbol`)
    :tr(`Color tree by career`,`Colorear árbol por carrera`);
  const treeBtn=`<button type="button" class="chip" style="margin:0" data-tree-career="${esc(target)}|${crDrawerState.cat==='all'?'':esc(crDrawerState.cat)}">${esc(treeBtnLbl)} &rarr;</button>`;

  sel=null;
  const el=$('panel'),wasOpen=el.classList.contains('on');
  const prevScroll=wasOpen&&!reset?el.scrollTop:0;
  el.innerHTML=`<div${wasOpen&&reset?' class="panel-inner"':''}><div class="bar"><span></span><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div><h2>${esc(title)}</h2><div class="cr-top"><span class="mut sm">${esc(subTxt)}</span>${treeBtn}</div>${eraHtml}${chipsHtml}${ctrlHtml}${cardsHtml}</div>`;
  el.classList.add('on');el.scrollTop=prevScroll;
}
function renderFactListPanel(kind,tid){
  if(kind==='careers')return renderCareersDrawer(tid,true);
  const target=tid&&N[tid]?tid:me||ROOT;
  const u=anc[target]||(anc[target]=up(target));
  const ancIds=[...u.entries()].filter(([,d])=>d>0).sort((a,b)=>a[1]-b[1]||(N[a[0]].b||9999)-(N[b[0]].b||9999)).map(([i])=>i);
  let title='',subTxt='',rows=[];
  if(kind==='military'){
    const list=ancIds.filter(i=>N[i].cr&&N[i].cr.some(c=>MIL_CAREER_RX.test(`${c.role||''} ${c.org||''}`)));
    title=tr(`Military service in ${first(target)}'s line`,`Servicio militar en la línea de ${first(target)}`);
    subTxt=tr(`${list.length} documented veterans`,`${list.length} veteranos documentados`);
    rows=list.map(i=>careerCardHtml(i));
  }else if(kind==='news'){
    const list=ancIds.filter(i=>N[i].nw&&N[i].nw.length);
    title=tr(`In the news (${first(target)}'s line)`,`En las noticias (línea de ${first(target)})`);
    subTxt=tr(`${list.length} ancestors in newspapers & historical press`,`${list.length} antepasados en prensa y registros históricos`);
    rows=list.map(i=>per(i,null,null,N[i].nw[0]&&N[i].nw[0].title?N[i].nw[0].title:''));
  }
  if(!rows.length)return;
  sel=null;
  const el=$('panel'),wasOpen=el.classList.contains('on');
  el.innerHTML=`<div${wasOpen?' class="panel-inner"':''}><div class="bar"><span></span><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div><h2>${esc(title)}</h2><div class="mut" style="margin-bottom:10px">${esc(subTxt)}</div>`+rows.join('')+'</div>';
  el.classList.add('on');el.scrollTop=0;
}
function factListPanel(kind,tid){
  go(view||'tree',null,{flist:`${kind}:${tid||me||ROOT}`});
}
let ffTarget=null,ffPickOpen=false;
function ffWhoPill(pid,idAttr,prefixEn,prefixEs,expanded=false){
  const n=N[pid],img=n&&n.img?`<img src="${esc(th(n.img))}" alt="" decoding="async">`:`<span class="ava-xs ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
  return `<button type="button" class="ff-who" id="${idAttr}" aria-expanded="${expanded?'true':'false'}">${img}<span class="ff-who-lbl">${tr(prefixEn,prefixEs)}: ${esc(first(pid))}</span><span class="chev" aria-hidden="true">&#9662;</span></button>`;
}
function ffQuickPicks(target){
  const out=[],add=id=>{if(id&&N[id]&&!out.includes(id)&&id!==target)out.push(id)};
  add(me);
  if(N[me]){N[me].pa.forEach(([p])=>add(p));N[me].sp.forEach(([s])=>add(s));(N[me].sb||[]).forEach(add)}
  if(N[ROOT]){add(ROOT);N[ROOT].pa.forEach(([p])=>add(p))}
  return out.slice(0,6);
}
function ffHits(){
  const inp=$('ffq'),clr=$('ffqx'),box=$('ffhits');if(!inp||!box)return;
  const raw=inp.value,words=fold(raw.trim()).split(/\s+/).filter(Boolean);
  if(clr)clr.hidden=!raw;
  if(!words.length){box.innerHTML='';return}
  const hay=getHay(),l=[];
  for(let idx=0;idx<hay.length&&l.length<12;idx++){
    const [i,h]=hay[idx];
    let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
    if(ok)l.push(i);
  }
  box.innerHTML=l.length?l.map(i=>ppRow(i,{attr:`data-ffp="${esc(i)}"`,right:lifeHtml(N[i])})).join(''):`<div class="sm mut" style="padding:4px">${tr('No match','Sin resultados')}</div>`;
}
function ffCardHtml(f,idx,total,compact){
  const vis=f.img?`<img class="ff-ava" src="${esc(th(f.img))}" alt="" loading="lazy" decoding="async">`:`<div class="ff-ico" aria-hidden="true">${f.ico}</div>`;
  const askMore=(askEnabled&&!compact)?`<button type="button" class="ff-ask-more" data-ask-fact="${esc(f.h)}">${tr(`Ask ${esc(askName())} more`,`Preguntar más a ${esc(askName())}`)} &rarr;</button>`:'';
  const nav=total>1?`<div class="ff-nav"><button data-ff="-1" aria-label="${tr('Previous fact','Dato anterior')}">&lsaquo;</button><button data-ff="1" aria-label="${tr('Next fact','Siguiente dato')}">&rsaquo;</button><button data-ff="rand" title="${tr('Surprise me','Sorpréndeme')}">&#8635; ${compact?'':tr('Shuffle','Otro')}</button>${askMore}</div>`:(askMore?`<div class="ff-nav">${askMore}</div>`:'');
  const act2Btn=f.act2?`<button class="chip" style="margin:0" ${f.attr2}>${esc(f.act2)} &rarr;</button>`:'';
  const stBtn=f.stch?`<button class="chip" style="margin:0" data-stch="${esc(f.stch)}">${tr('Read in Story','Leer historia')} &rarr;</button>`:'';
  return `<div class="ff-card">
    <div class="ff-top"><span class="ff-tag">${f.ico} ${esc(f.tag)}</span>${total>1?`<span class="ff-cnt">${idx+1} / ${total}</span>`:''}</div>
    <div class="ff-body">${vis}<div><div class="ff-h">${esc(f.h)}</div><div class="ff-p">${esc(f.p)}</div></div></div>
    <div class="ff-ft"><div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;min-width:0">${f.act?`<button class="act" ${f.attr} title="${esc(f.act)}"><span class="ff-act-lbl">${esc(f.act)}</span><span class="ff-act-arr" aria-hidden="true">&rarr;</span></button>`:''}${act2Btn}${stBtn}</div>${nav}</div>
  </div>`;
}
function renderFfBtn(){
  const lbl=$('ffbtn-lbl'),btn=$('ffbtn');
  if(lbl)lbl.textContent=tr('Facts','Datos');
  if(btn){const t=tr('Fun facts','Datos curiosos');btn.title=t;btn.setAttribute('aria-label',t)}
}
function syncDrawer(){
  const open=['find','askpanel','ffpop'].some(id=>$(id)&&$(id).classList.contains('on'));
  document.body.classList.toggle('ask-open',open);
  if(typeof syncToryLayout==='function')syncToryLayout();
}
function renderFfPop(forId){
  if(forId!==undefined){ffTarget=forId&&N[forId]?forId:null;ffPickOpen=false}
  const target=ffTarget&&N[ffTarget]?ffTarget:me;
  ffList=buildFacts(target);
  const ico=`<svg class="ico" style="width:18px;height:18px;color:var(--ac)" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5.5 11.2c-.3-1.2-1.8-2.2-1.8-4.4a4.3 4.3 0 1 1 8.6 0c0 2.2-1.5 3.2-1.8 4.4"/><path d="M6 11.5h4M6.5 13.8h3"/></svg>`;
  const sub=ffList.length?tr(`${ffList.length} facts`,`${ffList.length} datos`):tr('No facts yet','Aún sin datos');
  const whoPill=ffWhoPill(target,'ff-pick-btn','For','Para',ffPickOpen);
  const hd=`<div class="ask-hd"><div><h2>${ico} <span>${esc(tr('Fun facts','Datos curiosos'))}</span></h2><div class="ask-sub">${esc(sub)}</div></div><div style="display:flex;gap:6px;align-items:center">${whoPill}<button class="ib" id="ff-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div></div>`;
  const qpicks=ffQuickPicks(target);
  const rstBtn=target!==me?`<button type="button" class="chip" data-ffp="__ME__" style="margin:0;border-color:var(--ac);color:var(--ac)">${tr(`Reset to ${esc(first(me))}`,`Volver a ${esc(first(me))}`)}</button>`:'';
  const pickHtml=`<div id="ff-pick"${ffPickOpen?'':' hidden'}><div class="og-l">${tr('View fun facts for','Ver datos curiosos de')}</div><div class="fwrap"><input id="ffq" placeholder="${tr('Search any name…','Buscar cualquier nombre…')}" autocomplete="off" style="padding:8px 28px 8px 11px;font-size:14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);width:100%"><button type="button" class="fclr" id="ffqx" hidden aria-label="${tr('Clear','Limpiar')}">&times;</button></div><div id="ffhits"></div>${qpicks.length||rstBtn?`<div id="ff-qchips">${rstBtn}${qpicks.map(id=>`<button type="button" class="chip pp-chip" data-ffp="${esc(id)}" style="margin:0">${N[id].img?`<img class="ava-xs" src="${esc(th(N[id].img))}" alt="" decoding="async">`:`<span class="ava-xs ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`}<span>${esc(first(id))}</span></button>`).join('')}</div>`:''}</div>`;
  const body=ffList.length?ffList.map((f,i)=>ffCardHtml(f,i,1,true)).join(''):`<div class="sm mut">${tr('No facts available for this person yet.','Aún no hay datos disponibles para esta persona.')}</div>`;
  $('ffpop').innerHTML=hd+pickHtml+`<div class="ff-list">${body}</div>`;
  const fq=$('ffq'),fqx=$('ffqx');
  if(fq){
    fq.oninput=ffHits;
    fq.onkeydown=e=>{if(e.key==='Enter'){const b=$('ffhits')&&$('ffhits').querySelector('[data-ffp]');if(b)b.click()}};
    if(ffPickOpen)setTimeout(()=>fq.focus(),30);
  }
  if(fqx)fqx.onclick=()=>{if(fq){fq.value='';ffHits();fq.focus()}};
}
function toggleFfPop(on,forId=null){
  if(on===true&&typeof openToryFacts==='function'){
    const el=$('ffpop');if(el)el.classList.remove('on');
    openToryFacts(forId);
    return;
  }
  const el=$('ffpop'),btn=$('ffbtn');if(!el)return;
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){
    if(typeof openToryFacts==='function'){openToryFacts(forId);return}
    toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleMePop(false);toggleAsk(false);search(false);if(innerWidth<1360&&$('panel').classList.contains('on'))go(view);renderFfPop(forId);
  }
  else{ffPickOpen=false;if(forId===null)ffTarget=null}
  el.classList.toggle('on',next);if(btn){btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next)}
  syncDrawer();
}
function renderOvFacts(){
  const box=$('ov-ff');if(!box)return;
  ffList=buildFacts(me);
  if(!ffList.length){box.innerHTML='';return}
  ffIdx=((ffIdx%ffList.length)+ffList.length)%ffList.length;
  const body=ffAll?`<div class="ff-grid">${ffList.map((f,i)=>ffCardHtml(f,i,1,true)).join('')}</div>`:ffCardHtml(ffList[ffIdx],ffIdx,ffList.length,false);
  box.innerHTML=`<div class="ff-wrap">
    <div class="ff-hd">
      <h3>${TORY_ICO} ${tr(`From ${esc(askName())}'s notes for ${esc(first(me))}`,`De las notas de ${esc(askName())} para ${esc(first(me))}`)}</h3>
      <div class="ff-acts">
        ${ffWhoPill(me,'ff-sw','As','Como',false)}
        <button class="chip" data-ff="all" style="margin:0">${ffAll?tr('Show one','Ver uno'):tr(`See all (${ffList.length})`,`Ver todos (${ffList.length})`)}</button>
      </div>
    </div>${body}</div>`;
}

/* ---------- overview ---------- */
let featGal=[];
let ovMode='dash',storyScrollBound=false,storyFilter='mine',storyView='book',storyBookCh=null,storyTocOpen=false,storyFs=false,storySwipeBound=false,pendingStoryCh=null,activeStoryCh=null,storyMed=[];
try{const sv=localStorage.getItem('ft_story_view');if(sv==='book'||sv==='scroll')storyView=sv}catch{}
