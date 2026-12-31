/* ---------- viewer-side kinship vocabulary packs ----------
   English stays the main label. A pack adds the family word beside it ("uncle · Chacha").
   Keys use anthropology shorthand, read from the viewer: F father, M mother, B brother,
   Z sister, S son, D daughter, H husband, W wife. "+" means elder and "-" younger:
   on B/Z it compares that sibling with the viewer-side person they are sibling to.
   A term is [romanised, native script]. To add a language, add one entry to KIN_PACKS. */
const KIN_PACKS={
  hi:{label:'Hindi (North Indian)',lang:'hi',t:{
    F:['Papa','पापा'],M:['Maa','माँ'],FF:['Dada','दादा'],FM:['Dadi','दादी'],MF:['Nana','नाना'],MM:['Nani','नानी'],
    FFF:['Pardada','परदादा'],FFM:['Pardadi','परदादी'],FMF:['Pardada','परदादा'],FMM:['Pardadi','परदादी'],MFF:['Parnana','परनाना'],MFM:['Parnani','परनानी'],MMF:['Parnana','परनाना'],MMM:['Parnani','परनानी'],
    'B+':['Bhaiya','भैया'],'B-':['Chhota bhai','छोटा भाई'],B:['Bhai','भाई'],'Z+':['Didi','दीदी'],'Z-':['Chhoti behen','छोटी बहन'],Z:['Behen','बहन'],
    'FB+':['Tau','ताऊ'],'FB-':['Chacha','चाचा'],'FB+W':['Tai','ताई'],'FB-W':['Chachi','चाची'],
    FZ:['Bua','बुआ'],FZH:['Phupha','फूफा'],MB:['Mama','मामा'],MBW:['Mami','मामी'],MZ:['Mausi','मौसी'],MZH:['Mausa','मौसा'],
    FBS:['Chachera bhai','चचेरा भाई'],FBD:['Chacheri behen','चचेरी बहन'],FZS:['Phuphera bhai','फुफेरा भाई'],FZD:['Phupheri behen','फुफेरी बहन'],
    MBS:['Mamera bhai','ममेरा भाई'],MBD:['Mameri behen','ममेरी बहन'],MZS:['Mausera bhai','मौसेरा भाई'],MZD:['Mauseri behen','मौसेरी बहन'],
    S:['Beta','बेटा'],D:['Beti','बेटी'],SS:['Pota','पोता'],SD:['Poti','पोती'],DS:['Nati','नाती'],DD:['Natin','नातिन'],SW:['Bahu','बहू'],DH:['Damad','दामाद'],
    BS:['Bhatija','भतीजा'],BD:['Bhatiji','भतीजी'],ZS:['Bhanja','भांजा'],ZD:['Bhanji','भांजी'],
    H:['Pati','पति'],W:['Patni','पत्नी'],HF:['Sasur','ससुर'],WF:['Sasur','ससुर'],HM:['Saas','सास'],WM:['Saas','सास'],
    'HB+':['Jeth','जेठ'],'HB-':['Devar','देवर'],HZ:['Nanad','ननद'],WB:['Saala','साला'],WZ:['Saali','साली'],
    'B+W':['Bhabhi','भाभी'],'Z+H':['Jija','जीजा'],'Z-H':['Behnoi','बहनोई'],'HB+W':['Jethani','जेठानी'],'HB-W':['Devrani','देवरानी'],WZH:['Saarhu','साढ़ू']}},
  pa:{label:'Punjabi',lang:'pa',t:{
    F:['Papa','ਪਾਪਾ'],M:['Maa','ਮਾਂ'],FF:['Dada','ਦਾਦਾ'],FM:['Dadi','ਦਾਦੀ'],MF:['Nana','ਨਾਨਾ'],MM:['Nani','ਨਾਨੀ'],
    FFF:['Pardada','ਪੜਦਾਦਾ'],FFM:['Pardadi','ਪੜਦਾਦੀ'],FMF:['Pardada','ਪੜਦਾਦਾ'],FMM:['Pardadi','ਪੜਦਾਦੀ'],MFF:['Parnana','ਪੜਨਾਨਾ'],MFM:['Parnani','ਪੜਨਾਨੀ'],MMF:['Parnana','ਪੜਨਾਨਾ'],MMM:['Parnani','ਪੜਨਾਨੀ'],
    'B+':['Veer','ਵੀਰ'],'B-':['Chhota veer','ਛੋਟਾ ਵੀਰ'],B:['Bhra','ਭਰਾ'],'Z+':['Bhain ji','ਭੈਣ ਜੀ'],'Z-':['Chhoti bhain','ਛੋਟੀ ਭੈਣ'],Z:['Bhain','ਭੈਣ'],
    'FB+':['Taya','ਤਾਇਆ'],'FB-':['Chacha','ਚਾਚਾ'],'FB+W':['Tai','ਤਾਈ'],'FB-W':['Chachi','ਚਾਚੀ'],
    FZ:['Bhua','ਭੂਆ'],FZH:['Phuphar','ਫੁੱਫੜ'],MB:['Mama','ਮਾਮਾ'],MBW:['Mami','ਮਾਮੀ'],MZ:['Masi','ਮਾਸੀ'],MZH:['Masar','ਮਾਸੜ'],
    FBS:['Chachera bhra','ਚਚੇਰਾ ਭਰਾ'],FBD:['Chacheri bhain','ਚਚੇਰੀ ਭੈਣ'],FZS:['Phuphera bhra','ਫੁਫੇਰਾ ਭਰਾ'],FZD:['Phupheri bhain','ਫੁਫੇਰੀ ਭੈਣ'],
    MBS:['Mamera bhra','ਮਮੇਰਾ ਭਰਾ'],MBD:['Mameri bhain','ਮਮੇਰੀ ਭੈਣ'],MZS:['Masera bhra','ਮਸੇਰਾ ਭਰਾ'],MZD:['Maseri bhain','ਮਸੇਰੀ ਭੈਣ'],
    S:['Puttar','ਪੁੱਤਰ'],D:['Dhee','ਧੀ'],SS:['Pota','ਪੋਤਾ'],SD:['Poti','ਪੋਤੀ'],DS:['Dohta','ਦੋਹਤਾ'],DD:['Dohti','ਦੋਹਤੀ'],SW:['Nooh','ਨੂੰਹ'],DH:['Jawai','ਜਵਾਈ'],
    BS:['Bhatija','ਭਤੀਜਾ'],BD:['Bhatiji','ਭਤੀਜੀ'],ZS:['Bhanja','ਭਾਣਜਾ'],ZD:['Bhanji','ਭਾਣਜੀ'],
    H:['Gharwala','ਘਰਵਾਲਾ'],W:['Gharwali','ਘਰਵਾਲੀ'],HF:['Sahura','ਸਹੁਰਾ'],WF:['Sahura','ਸਹੁਰਾ'],HM:['Sass','ਸੱਸ'],WM:['Sass','ਸੱਸ'],
    'HB+':['Jeth','ਜੇਠ'],'HB-':['Dior','ਦਿਓਰ'],HZ:['Nanaan','ਨਨਾਣ'],WB:['Saala','ਸਾਲਾ'],WZ:['Saali','ਸਾਲੀ'],
    'B+W':['Bharjai','ਭਰਜਾਈ'],'Z+H':['Jija','ਜੀਜਾ'],'Z-H':['Bhanoiya','ਭਣੋਈਆ'],'HB+W':['Jethani','ਜਠਾਣੀ'],'HB-W':['Darani','ਦਰਾਣੀ'],WZH:['Sandhu','ਸਾਂਢੂ']}},
  ta:{label:'Tamil',lang:'ta',dravidian:true,t:{
    F:['Appa','அப்பா'],M:['Amma','அம்மா'],FF:['Thatha','தாத்தா'],MF:['Thatha','தாத்தா'],FM:['Paati','பாட்டி'],MM:['Paati','பாட்டி'],
    GGF:['Kollu thatha','கொள்ளுத் தாத்தா'],GGM:['Kollu paati','கொள்ளுப் பாட்டி'],
    'B+':['Anna','அண்ணா'],'B-':['Thambi','தம்பி'],'Z+':['Akka','அக்கா'],'Z-':['Thangai','தங்கை'],
    'FB+':['Periyappa','பெரியப்பா'],'FB-':['Chithappa','சித்தப்பா'],'FB+W':['Periyamma','பெரியம்மா'],'FB-W':['Chithi','சித்தி'],
    'MZ+':['Periyamma','பெரியம்மா'],'MZ-':['Chithi','சித்தி'],'MZ+H':['Periyappa','பெரியப்பா'],'MZ-H':['Chithappa','சித்தப்பா'],
    MB:['Mama','மாமா'],MBW:['Mami','மாமி'],FZ:['Athai','அத்தை'],FZH:['Mama','மாமா'],
    FZS:['Athai paiyan','அத்தை பையன்'],FZD:['Athai ponnu','அத்தை பொண்ணு'],MBS:['Mama paiyan','மாமா பையன்'],MBD:['Mama ponnu','மாமா பொண்ணு'],
    S:['Magan','மகன்'],D:['Magal','மகள்'],CS:['Peran','பேரன்'],CD:['Pethi','பேத்தி'],SW:['Marumagal','மருமகள்'],DH:['Marumagan','மருமகன்'],
    xS:['Marumagan','மருமகன்'],xD:['Marumagal','மருமகள்'],
    H:['Kanavar','கணவர்'],W:['Manaivi','மனைவி'],HF:['Mamanar','மாமனார்'],WF:['Mamanar','மாமனார்'],HM:['Mamiyar','மாமியார்'],WM:['Mamiyar','மாமியார்'],'B+W':['Anni','அண்ணி'],
    'HB-':['Kozhundhan','கொழுந்தன்'],HZ:['Nathanar','நாத்தனார்'],WB:['Machan','மச்சான்'],'WZ-':['Kozhunthiyal','கொழுந்தியாள்'],'Z+H':['Athan','அத்தான்']}},
  kn:{label:'Kannada',lang:'kn',dravidian:true,menOnly:['xS','xD'],t:{
    F:['Appa','ಅಪ್ಪ'],M:['Amma','ಅಮ್ಮ'],FF:['Thatha','ತಾತ'],MF:['Thatha','ತಾತ'],FM:['Ajji','ಅಜ್ಜಿ'],MM:['Ajji','ಅಜ್ಜಿ'],
    GGF:['Muttajja','ಮುತ್ತಜ್ಜ'],GGM:['Muttajji','ಮುತ್ತಜ್ಜಿ'],
    'B+':['Anna','ಅಣ್ಣ'],'B-':['Thamma','ತಮ್ಮ'],'Z+':['Akka','ಅಕ್ಕ'],'Z-':['Thangi','ತಂಗಿ'],
    'FB+':['Doddappa','ದೊಡ್ಡಪ್ಪ'],'FB-':['Chikkappa','ಚಿಕ್ಕಪ್ಪ'],'FB+W':['Doddamma','ದೊಡ್ಡಮ್ಮ'],'FB-W':['Chikkamma','ಚಿಕ್ಕಮ್ಮ'],
    'MZ+':['Doddamma','ದೊಡ್ಡಮ್ಮ'],'MZ-':['Chikkamma','ಚಿಕ್ಕಮ್ಮ'],'MZ+H':['Doddappa','ದೊಡ್ಡಪ್ಪ'],'MZ-H':['Chikkappa','ಚಿಕ್ಕಪ್ಪ'],
    MB:['Mava','ಮಾವ'],MBW:['Atte','ಅತ್ತೆ'],FZ:['Atte','ಅತ್ತೆ'],FZH:['Mava','ಮಾವ'],
    S:['Maga','ಮಗ'],D:['Magalu','ಮಗಳು'],CS:['Mommaga','ಮೊಮ್ಮಗ'],CD:['Mommagalu','ಮೊಮ್ಮಗಳು'],SW:['Sose','ಸೊಸೆ'],DH:['Aliya','ಅಳಿಯ'],
    xS:['Sodaraliya','ಸೋದರಳಿಯ'],xD:['Sodara sose','ಸೋದರಸೊಸೆ'],
    'xc:mB+':['Bhava','ಭಾವ'],'xc:mB-':['Maiduna','ಮೈದುನ'],'xc:fB-':['Maiduna','ಮೈದುನ'],
    'xc:mZ+':['Attige','ಅತ್ತಿಗೆ'],'xc:mZ-':['Nadini','ನಾದಿನಿ'],
    H:['Ganda','ಗಂಡ'],W:['Hendati','ಹೆಂಡತಿ'],HF:['Mava','ಮಾವ'],WF:['Mava','ಮಾವ'],HM:['Atte','ಅತ್ತೆ'],WM:['Atte','ಅತ್ತೆ'],'B+W':['Attige','ಅತ್ತಿಗೆ'],
    'HB+':['Bhava','ಭಾವ'],'HB-':['Maiduna','ಮೈದುನ'],'HZ+':['Attige','ಅತ್ತಿಗೆ'],'HZ-':['Nadini','ನಾದಿನಿ'],'WZ+':['Attige','ಅತ್ತಿಗೆ'],'B-W':['Nadini','ನಾದಿನಿ'],'WB+':['Bhava','ಭಾವ'],'WB-':['Bhavamaida','ಭಾವಮೈದ'],'WZ-':['Nadini','ನಾದಿನಿ'],'Z+H':['Bhava','ಭಾವ']}},
  ml:{label:'Malayalam',lang:'ml',dravidian:true,oppositeCrossOnly:true,menOnly:['Z+H','Z-H'],t:{
    F:['Achan','അച്ഛൻ'],M:['Amma','അമ്മ'],FF:['Muthachan','മുത്തച്ഛൻ'],MF:['Muthachan','മുത്തച്ഛൻ'],FM:['Muthassi','മുത്തശ്ശി'],MM:['Muthassi','മുത്തശ്ശി'],
    'B+':['Chettan','ചേട്ടൻ'],'B-':['Aniyan','അനിയൻ'],'Z+':['Chechi','ചേച്ചി'],'Z-':['Aniyathi','അനിയത്തി'],
    'FB+':['Valiyachan','വല്യച്ഛൻ'],'FB-':['Cheriyachan','ചെറിയച്ഛൻ'],'FB+W':['Valiyamma','വല്യമ്മ'],'FB-W':['Cheriyamma','ചെറിയമ്മ'],
    'MZ+':['Valiyamma','വല്യമ്മ'],'MZ-':['Cheriyamma','ചെറിയമ്മ'],'MZ+H':['Valiyachan','വല്യച്ഛൻ'],'MZ-H':['Cheriyachan','ചെറിയച്ഛൻ'],
    MB:['Ammavan','അമ്മാവൻ'],MBW:['Ammayi','അമ്മായി'],FZ:['Appachi / Ammayi','അപ്പച്ചി / അമ്മായി'],
    S:['Makan','മകൻ'],D:['Makal','മകൾ'],CS:['Kochumakan','കൊച്ചുമകൻ'],CD:['Kochumakal','കൊച്ചുമകൾ'],SW:['Marumakal','മരുമകൾ'],DH:['Marumakan','മരുമകൻ'],
    xS:['Marumakan','മരുമകൻ'],xD:['Marumakal','മരുമകൾ'],
    H:['Bharthavu','ഭർത്താവ്'],W:['Bharya','ഭാര്യ'],HF:['Ammayiyachan','അമ്മായിയച്ഛൻ'],WF:['Ammayiyachan','അമ്മായിയച്ഛൻ'],HM:['Ammayiyamma','അമ്മായിയമ്മ'],WM:['Ammayiyamma','അമ്മായിയമ്മ'],
    HZ:['Nathoon','നാത്തൂൻ'],WB:['Aliyan','അളിയൻ'],'Z+H':['Aliyan','അളിയൻ'],'Z-H':['Aliyan','അളിയൻ']}},
  te:{label:'Telugu',lang:'te',dravidian:true,t:{
    F:['Nanna','నాన్న'],M:['Amma','అమ్మ'],FF:['Thatayya','తాతయ్య'],MF:['Thatayya','తాతయ్య'],FM:['Nanamma','నానమ్మ'],MM:['Ammamma','అమ్మమ్మ'],
    'B+':['Annayya','అన్నయ్య'],'B-':['Thammudu','తమ్ముడు'],'Z+':['Akka','అక్క'],'Z-':['Chelli','చెల్లి'],
    'FB+':['Pedananna','పెదనాన్న'],'FB-':['Babai','బాబాయ్'],'FB+W':['Peddamma','పెద్దమ్మ'],'FB-W':['Pinni','పిన్ని'],
    'MZ+':['Peddamma','పెద్దమ్మ'],'MZ-':['Pinni','పిన్ని'],'MZ+H':['Pedananna','పెదనాన్న'],'MZ-H':['Babai','బాబాయ్'],
    MB:['Mavayya','మావయ్య'],MBW:['Atta','అత్త'],FZ:['Atta','అత్త'],FZH:['Mavayya','మావయ్య'],
    S:['Koduku','కొడుకు'],D:['Koothuru','కూతురు'],CS:['Manavadu','మనవడు'],CD:['Manavaralu','మనవరాలు'],SW:['Kodalu','కోడలు'],DH:['Alludu','అల్లుడు'],
    xS:['Menalludu','మేనల్లుడు'],xD:['Menakodalu','మేనకోడలు'],
    'xc:mB+':['Bava','బావ'],'xc:fB+':['Bava','బావ'],
    'xc:mZ+':['Vadina','వదిన'],'xc:mZ-':['Maradalu','మరదలు'],'xc:fZ+':['Vadina','వదిన'],
    H:['Bharta','భర్త'],W:['Bharya','భార్య'],HF:['Mavayya','మావయ్య'],WF:['Mavayya','మావయ్య'],HM:['Atta','అత్త'],WM:['Atta','అత్త'],
    'HB+':['Bava','బావ'],'HB-':['Maridi','మరిది'],HZ:['Adapaduchu','ఆడపడుచు'],'WB+':['Bava','బావ'],'WB-':['Bavamaridi','బావమరిది'],'WZ+':['Vadina','వదిన'],'WZ-':['Maradalu','మరదలు'],'Z+H':['Bava','బావ'],'B+W':['Vadina','వదిన'],'B-W':['Maradalu','మరదలు']}}
};
const KIN_CHOICES=Object.keys(KIN_PACKS).filter(k=>!Array.isArray(C.kinPacks)||C.kinPacks.includes(k));
let kinPack='';
try{const qk=new URLSearchParams(location.search).get('kin');const sk=qk!==null?qk:localStorage.getItem('ft_kin');if(sk&&KIN_CHOICES.includes(sk))kinPack=sk}catch{}
const _sexL=(i,m,f)=>N[i].x==='m'?m:N[i].x==='f'?f:'';
/* 1 = a is elder than b, -1 = younger, 0 = the records do not say */
function elderThan(a,b){
  // recorded birth order settles it for siblings, with or without birth years
  const A=N[a],B=N[b];
  // (full siblings only: half-siblings may be numbered separately for each mother or father)
  const full=A.pa.length?A.pa.length===B.pa.length&&A.pa.every(x=>B.pa.some(y=>y[0]===x[0])):(A.sb||[]).includes(b)||(B.sb||[]).includes(a);
  if(A.bo&&B.bo&&A.bo!==B.bo&&full)return A.bo<B.bo?1:-1;
  const ra=A.bd||A.bt,rb=B.bd||B.bt;
  // "before" and "after" dates cannot order two people
  if([ra,rb].some(x=>/^\s*(?:bef|aft)\b/i.test(x||'')))return 0;
  const pa=parseDate(ra,A.b),pb=parseDate(rb,B.b);
  if(!pa||!pb||!pa.y||!pb.y)return 0;
  // nor can approximate dates a few years apart
  if((pa.q||pb.q)&&Math.abs(pa.y-pb.y)<=5)return 0;
  if(pa.y!==pb.y)return pa.y<pb.y?1:-1;
  if(pa.m&&pb.m&&pa.m!==pb.m)return pa.m<pb.m?1:-1;
  if(pa.m&&pb.m&&pa.d&&pb.d&&pa.d!==pb.d)return pa.d<pb.d?1:-1;
  return 0;
}
/* Blood relation of t seen from e, or null when a needed sex is not recorded */
function kinBlood(e,t){
  if(e===t)return null;
  const E=up(e),T=up(t);
  let best=null;
  for(const [a,da] of E)if(T.has(a)){const db=T.get(a);if(!best||da+db<best[1]+best[2])best=[a,da,db]}
  const chain=(from,to)=>from===to?[from]:[from,...(path(to,from)||[]).map(x=>x[0])];
  let up_,down;
  if(best){up_=chain(e,best[0]);down=chain(t,best[0])}
  else{
    // siblings recorded without parents
    const own=[...up(e).keys()].find(a=>(N[a].sb||[]).some(s=>T.has(s)));
    if(own===undefined)return null;
    const other=N[own].sb.find(s=>T.has(s));
    up_=[...chain(e,own),null];down=[...chain(t,other),null];
  }
  const da=up_.length-1,db=down.length-1;
  const res={ups:'',sib:'',age:0,downs:'',vsEgo:0,viaM:false,viaT:false};
  const upTo=db?da-1:da;
  for(let k=1;k<=upTo;k++){const s=_sexL(up_[k],'F','M');if(!s)return null;res.ups+=s}
  if(da&&db){
    const mine=up_[da-1],theirs=down[db-1];
    res.sib=_sexL(theirs,'B','Z');if(!res.sib)return null;
    res.age=elderThan(theirs,mine);
    res.vsEgo=elderThan(t,e);
  }
  for(let k=db-(da?2:1);k>=0;k--){const s=_sexL(down[k],'S','D');if(!s)return null;res.downs+=s}
  res.up=up_;res.down=down;
  return res;
}
/* Same-generation cousins: is the link "cross" in the Dravidian sense? Siblings never are;
   otherwise compare the sexes of the two parents, flipping if they are cross cousins themselves. */
function kinCross(a,b){
  const r=kinBlood(a,b);
  if(!r||r.up.length<3||r.up.length!==r.down.length)return false;
  const p=r.up[1],q=r.down[1];
  return (N[p].x!==N[q].x)!==kinCross(p,q);
}
/* Family words treat wider relatives like close ones: a parent's cousin as a parent's sibling,
   a second cousin as a cousin, a grandparent's brother as a grandparent. */
function kinReduce(pack,r,e,t){
  const da=r.up.length-1,db=r.down.length-1,st=_sexL(t,'F','M');
  if(db<1||!st)return r;
  // no source settles what the North Indian packs call a paternal grandmother's brother
  if(da===db+2&&!pack.dravidian&&r.ups.startsWith('FM')&&st==='F')return r;
  if(da===db+2)return {...r,ups:_sexL(r.up[1],'F','M')+st,sib:'',downs:'',age:0,asGrand:true};
  const second=da===db&&da>=3,parentsCousin=da===db+1&&db>=2,cousinsChild=db===da+1&&da>=2;
  if(!second&&!parentsCousin&&!cousinsChild)return r;
  const mine=cousinsChild?e:r.up[1],theirs=parentsCousin?t:r.down[1];
  const side=_sexL(mine,'F','M'),sex=_sexL(theirs,'B','Z');
  if(!side||!sex)return r;
  const cross=!!pack.dravidian&&!second&&kinCross(mine,theirs);
  const flip=s=>({F:'M',M:'F',B:'Z',Z:'B'})[s];
  const age=elderThan(theirs,mine),vsEgo=elderThan(t,e);
  if(second){
    const x=!!pack.dravidian&&kinCross(e,t),par=side==='F'?'B':'Z';
    return {...r,ups:x?(sex==='Z'?'F':'M'):side,sib:pack.dravidian?(x?sex:par):sex,downs:_sexL(t,'S','D'),age,vsEgo};
  }
  if(parentsCousin)return {...r,ups:cross?flip(side):side,sib:sex,downs:'',age,vsEgo};
  return {...r,ups:'',sib:cross?flip(sex):sex,downs:_sexL(t,'S','D'),age,vsEgo};
}
const kinCode=r=>r.ups+r.sib+(r.sib?(r.age>0?'+':r.age<0?'-':''):'')+r.downs;
/* Terms for a blood relation: one, or two when elder/younger is unknown */
function kinTermsBlood(pack,r,e,t){
  const T=pack.t,code=kinCode(r),one=k=>T[k]?[T[k]]:[];
  if(!r.sib){
    if(r.ups){
      if(T[r.ups])return one(r.ups);
      if(r.ups.length===3)return one(r.ups[2]==='F'?'GGF':'GGM');
      return [];
    }
    if(T[r.downs])return one(r.downs);
    return r.downs.length===2?one('C'+r.downs[1]):[];
  }
  const exact=c=>{
    if(T[c])return one(c);
    const plain=c.replace(/[+-]/,'');
    if(T[plain])return one(plain);
    if(!/[+-]/.test(c)){
      const at=c.search(/[BZ]/)+1,both=['+','-'].map(s=>T[c.slice(0,at)+s+c.slice(at)]).filter(Boolean);
      return both.length===2?both:[];
    }
    return [];
  };
  const ex=N[e].x;
  if(pack.dravidian){
    const cousin=r.ups.length===1&&r.downs.length===1;
    if(cousin){
      const parallel=(r.ups==='F'&&r.sib==='B')||(r.ups==='M'&&r.sib==='Z');
      const sx=r.downs==='S'?'B':'Z';
      // parallel cousins are called exactly like siblings, ranked by their age against the viewer
      if(parallel)return exact(sx+(r.vsEgo>0?'+':r.vsEgo<0?'-':''));
      if(T[code.replace(/[+-]/,'')])return one(code.replace(/[+-]/,''));
      if(!ex)return [];
      if(pack.oppositeCrossOnly)return N[t].x!==ex?one('xc'+r.downs):[];
      const base='xc:'+ex+sx;
      if(r.vsEgo)return one(base+(r.vsEgo>0?'+':'-'));
      return T[base+'+']&&T[base+'-']?[T[base+'+'],T[base+'-']]:[];
    }
    // a sibling's child: "cross" when the sibling's sex differs from the viewer's
    if(!r.ups&&r.downs.length===1){
      if(!ex)return [];
      const same=(r.sib==='B')===(ex==='m');
      return one(same?r.downs:'x'+r.downs);
    }
  }
  return exact(code);
}
/* Every term that fits t seen from e: blood first, then one marriage step */
function kinTerms(t,e){
  let pack=KIN_PACKS[kinPack];
  if(!pack||!N[t]||!N[e]||t===e)return [];
  if(pack.menOnly&&N[e].x!=='m')pack={...pack,t:Object.fromEntries(Object.entries(pack.t).filter(([k])=>!pack.menOnly.includes(k)))};
  // family words for in-laws assume a marriage: partners get them only when the
  // relationship says so (family_words, on either person's record)
  const asked=(i,j)=>N[i].sp.some(x=>x[0]===j&&x[3]==='family_words');
  const spouses=i=>N[i].sp.filter(x=>x[2]!=='divorced'&&N[x[0]]&&(x[2]!=='partner'||asked(i,x[0])||asked(x[0],i))).map(x=>x[0]);
  const HW=i=>_sexL(i,'H','W');
  const lookup=c=>{
    if(pack.t[c])return [pack.t[c]];
    if(!/[+-]/.test(c)){
      const at=c.search(/[BZ]/)+1;
      const both=at?['+','-'].map(s=>pack.t[c.slice(0,at)+s+c.slice(at)]).filter(Boolean):[];
      if(both.length)return both.length===2?both:[];
    }
    const plain=c.replace(/[+-]/,'');
    return pack.t[plain]?[pack.t[plain]]:[];
  };
  if(spouses(e).includes(t))return HW(t)?lookup(HW(t)):[];
  const near=(a,z)=>{const r=kinBlood(a,z);return r&&kinReduce(pack,r,a,z)};
  const b=near(e,t);
  if(b)return kinTermsBlood(pack,b,e,t);
  // married to a blood relative: FB-W "Chachi", FZH "Phupha", SW "Bahu"
  for(const s of spouses(t)){
    const r=near(e,s);
    if(!r||!HW(t))continue;
    // a great-uncle's wife is called like a grandmother on the same side
    if(r.asGrand){const got=lookup(r.ups[0]+_sexL(t,'F','M'));if(got.length)return got;continue}
    let got=lookup(kinCode(r)+HW(t));
    // a cousin's wife or husband is called like a sibling's
    const cousin=r.ups.length===1&&r.downs.length===1;
    const parallel=cousin&&((r.ups==='F'&&r.sib==='B')||(r.ups==='M'&&r.sib==='Z'));
    if(!got.length&&cousin&&(!pack.dravidian||parallel)){
      const age=elderThan(s,e);
      got=lookup((r.downs==='S'?'B':'Z')+(age>0?'+':age<0?'-':'')+HW(t));
    }
    if(got.length)return got;
  }
  // the viewer's spouse's relative: WF "Sasur", HB- "Devar"
  for(const s of spouses(e)){
    const r=near(s,t);
    if(r&&HW(s)){
      const got=lookup(HW(s)+kinCode(r));
      if(got.length)return got;
    }
    for(const u of spouses(t)){
      const q=near(s,u);
      if(q&&HW(s)&&HW(t)){const got=lookup(HW(s)+kinCode(q)+HW(t));if(got.length)return got}
    }
  }
  return [];
}
function kinLabel(t,e){
  const terms=kinTerms(t,e);
  if(!terms.length)return '';
  const uniq=k=>[...new Set(terms.map(x=>x[k]))].join(' / ');
  return `${uniq(0)} (${uniq(1)})`;
}
