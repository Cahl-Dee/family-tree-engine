#!/usr/bin/env python3
"""Build explorer.html: fan tree, records, timeline, places, overview.
Usage: python3 explorer.py [--data DIR] [--out DIR] [countries-50m.json]
Reads people.json, sources.json, optional site.json / site_rules.json, and map_outlines.json
from DIR (default: current folder) and writes explorer.html, login.html, child_photos.txt,
and api/_tree_data.json + api/_config.json to OUT (default: current folder).
Map outlines come from the npm package world-atlas; without the file the last outlines are reused.
Living people are reduced to names, relationships and source titles here, at build time,
so their other details are never written into the HTML."""
import datetime, html as _html, importlib.util, json, os, pathlib, re, sys, unicodedata

ENGINE_ROOT = pathlib.Path(__file__).resolve().parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))
from geocoder import DEFAULT_GEO, Geocoder, collect_effective_birthplaces
from privacy_rules import US_ST, check_living_pii_text, is_private_site_source as _is_private_src, living_place, load_site_and_rules

args = sys.argv[1:]
DATA = pathlib.Path('.')
OUT = None
DO_GEOCODE = False
if '--geocode' in args:
    args.remove('--geocode')
    DO_GEOCODE = True
if '--data' in args:
    i = args.index('--data'); DATA = pathlib.Path(args[i+1]); del args[i:i+2]
if '--out' in args:
    i = args.index('--out'); OUT = pathlib.Path(args[i+1]); del args[i:i+2]
DATA = DATA.resolve()
DATA_STR = str(DATA)
OUT = OUT.resolve() if OUT else pathlib.Path('.').resolve()
OUT.mkdir(parents=True, exist_ok=True)

_safe_local_cache = {}
def _safe_local(u):
    if not u or not isinstance(u, str): return None
    u = u.strip()
    if u in _safe_local_cache: return _safe_local_cache[u]
    res = None
    if u.startswith(('documents/', 'ancestry/media/')) and not u.startswith('/') and '..' not in u.split('/'):
        full = os.path.join(DATA_STR, u)
        if os.path.isfile(full):
            if os.path.islink(full):
                fp = pathlib.Path(full).resolve()
                try:
                    fp.relative_to(DATA)
                    res = fp
                except ValueError:
                    pass
            else:
                res = full
    _safe_local_cache[u] = res
    return res

def _js_json(obj):
    return (
        json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
        .replace('</', '<\\/')
        .replace('\u2028', '\\u2028')
        .replace('\u2029', '\\u2029')
    )

def _subst_vars(obj, mapping, es=False):
    if isinstance(obj, str):
        for k, v in mapping.items():
            obj = obj.replace(k, v)
        if es:
            obj = re.sub(r'\ba el\b', 'al', obj)
        return obj
    if isinstance(obj, list): return [_subst_vars(x, mapping, es) for x in obj]
    if isinstance(obj, dict): return {k: _subst_vars(v, mapping, es or k == 'es') for k, v in obj.items()}
    return obj

def _subst_admin(obj, admin_name, es=False):
    return _subst_vars(obj, {'{admin_name}': admin_name}, es=es)

load = lambda f: json.loads((DATA / f).read_text(encoding='utf-8'))
SITE, RULES = load_site_and_rules(DATA)
P = load('people.json')
S = load('sources.json')

# Optional external ancestor snapshot (e.g. FamilySearch snapshot + optional review filter module)
M = {}
_msnap = RULES.get('maternal_snapshot') or {}
if _msnap.get('file') and (DATA / _msnap['file']).exists():
    M = load(_msnap['file'])
    _rev_mod = _msnap.get('review_module')
    if _rev_mod and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', str(_rev_mod)):
        _mod_path = (DATA / f'{_rev_mod}.py').resolve()
        if _mod_path.exists() and _mod_path.parent == DATA:
            _spec = importlib.util.spec_from_file_location(_rev_mod, _mod_path)
            _mod = importlib.util.module_from_spec(_spec)
            _spec.loader.exec_module(_mod)
            if hasattr(_mod, 'reviewed'):
                M = _mod.reviewed(M)

def _enc_polyline_rings(raw_rings):
    if not raw_rings or isinstance(raw_rings[0], str):
        return raw_rings
    _chr = chr
    _round = round
    enc = []
    for r in raw_rings:
        px = py = 0
        s = []
        for x, y in r:
            ix = int(_round(x * 100))
            iy = int(_round(y * 100))
            if s and ix == px and iy == py:
                continue
            for v in (ix - px, iy - py):
                v = ~(v << 1) if v < 0 else (v << 1)
                while v >= 0x20:
                    s.append(_chr((0x20 | (v & 0x1f)) + 63))
                    v >>= 5
                s.append(_chr(v + 63))
            px, py = ix, iy
        if len(s) >= 6:
            enc.append(''.join(s))
    return enc

# ---------- map outlines ----------
if args:
    T=json.load(open(args[0])); sc,tr=T['transform']['scale'],T['transform']['translate']; arcs=[]
    for a in T['arcs']:
        x=y=0; pts=[]
        for dx,dy in a: x+=dx;y+=dy; pts.append((round(x*sc[0]+tr[0],2),round(y*sc[1]+tr[1],2)))
        arcs.append(pts)
    rings=[]
    def ring(ix):
        out=[]
        for i in ix:
            seg=arcs[i] if i>=0 else arcs[~i][::-1]
            out+=seg[1:] if out else seg
        return out
    def unwrap(r):
        # keep longitude continuous across the date line, otherwise land is smeared across the map
        out=[r[0]]
        for x,y in r[1:]:
            while x-out[-1][0]>180: x-=360
            while x-out[-1][0]<-180: x+=360
            out.append((round(x,2),y))
        return out
    def thin(r,step):
        out=[r[0]]
        for p in r[1:-1]:
            if abs(p[0]-out[-1][0])+abs(p[1]-out[-1][1])>=step: out.append(p)
        return out+[r[-1]]
    def clip_x(r,xmin=-180.0,xmax=180.0):
        # Sutherland-Hodgman clip to [-180, 180] so antimeridian polygons (e.g. Russia) split cleanly instead of duplicating
        def clip_edge(pts,inside,ix):
            if not pts: return []
            out=[]; prev=pts[-1]; pin=inside(prev)
            for cur in pts:
                cin=inside(cur)
                if cin:
                    if not pin: out.append(ix(prev,cur))
                    out.append(cur)
                elif pin: out.append(ix(prev,cur))
                prev,pin=cur,cin
            return out
        def ix(b):
            return lambda a,c:(round(b,2),round(a[1]+(0.0 if c[0]==a[0] else (b-a[0])/(c[0]-a[0]))*(c[1]-a[1]),2))
        pts=r[:-1] if len(r)>1 and r[0]==r[-1] else list(r)
        pts=clip_edge(pts,lambda p:p[0]>=xmin,ix(xmin))
        pts=clip_edge(pts,lambda p:p[0]<=xmax,ix(xmax))
        return pts+[pts[0]] if len(pts)>=3 else []
    for g in T['objects']['countries']['geometries']:
        if g.get('properties',{}).get('name')=='Antarctica': continue
        polys=g['arcs'] if g['type']=='MultiPolygon' else [g['arcs']] if g['type']=='Polygon' else []
        for poly in polys:
            r=unwrap(ring(poly[0])); xs=[p[0] for p in r]; ys=[p[1] for p in r]
            size=max(max(xs)-min(xs),max(ys)-min(ys))
            # finer outlines around the Atlantic, coarser elsewhere
            near=max(xs)>-95 and min(xs)<30 and max(ys)>0 and min(ys)<58
            if size<(0.15 if near else 1.2) and len(polys)>1: continue
            r=thin(r,0.06 if near else 0.45)
            if len(r)<4: continue
            cands=[r]
            if max(xs)>180: cands.append([(round(x-360,2),y) for x,y in r])
            if min(xs)<-180: cands.append([(round(x+360,2),y) for x,y in r])
            for cand in cands:
                cr=clip_x(cand)
                if len(cr)>=4: rings.append(cr)
    rings = _enc_polyline_rings(rings)
    (OUT / 'map_outlines.json').write_text(json.dumps(rings, separators=(',', ':')), encoding='utf-8')
    outline_file = OUT / 'map_outlines.json'
else:
    outline_file = DATA / 'map_outlines.json'
    _eng_outline = ENGINE_ROOT / 'map_outlines.json'
    if not outline_file.exists():
        outline_file = _eng_outline
    elif _eng_outline.exists() and outline_file != _eng_outline and outline_file.stat().st_size == 631455:
        outline_file = _eng_outline
    rings = json.loads(outline_file.read_text(encoding='utf-8'))
    if rings and isinstance(rings[0], list):
        rings = _enc_polyline_rings(rings)

admin1_file = DATA / 'map_admin1.json'
_eng_admin1 = ENGINE_ROOT / 'map_admin1.json'
if not admin1_file.exists() and _eng_admin1.exists():
    admin1_file = _eng_admin1
admin1 = json.loads(admin1_file.read_text(encoding='utf-8')) if admin1_file.exists() else []

# ---------- geocoder: cache -> site_rules.json -> world Admin-1 gazetteer -> DEFAULT_GEO -> country ----------
GEOCODER = Geocoder(DATA, RULES)
if DO_GEOCODE:
    GEOCODER.geocode_missing([eff for _, eff in collect_effective_birthplaces(DATA, RULES)])
def geo(s):
    return GEOCODER.geo(s)

_YR_RE = re.compile(r'\d{3,4}')
_WHEN_C_RE = re.compile(r'\s*(?:c\d|c\.|about|abt|circa|from)', re.I)
def yr(s):
    if not s: return None
    m = _YR_RE.findall(s)
    return int(m[-1]) if m else None
def when(s):
    y = yr(s)
    if not y: return ''
    low = s.strip().lower()
    q = 'c. ' if _WHEN_C_RE.match(s) else ('before ' if low.startswith('before') else ('after ' if low.startswith('after') else ''))
    return q + str(y)

# Living people are shown with state and country only, never a town or city.
def state_only_place(bp):
    return living_place(bp, RULES)
_ST = '|'.join(re.escape(k) for k in sorted(US_ST, key=len, reverse=True))
_TW = r"(?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)|St\.)(?: (?:[A-Z](?:[a-z][\w'-]*|'[A-Z][a-z][\w'-]*)))*"
_CRED = r"(?:CCC-SLP|SLP|RN|LCSW|LMHC|LMSW|Ph\.?D|M\.?D|D\.?O|M\.?S|M\.?A|M\.?S\.?W|B\.?S|B\.?A|B\.?S\.?E\.?E|M\.?B\.?A|M\.?Ed|Ed\.?D|Psy\.?D|J\.?D|CPA|Esq|Jr|Sr|II|III|IV|DDS|DVM|DPT|OTR|PT|NP|PE|PA-C|FACS|FACP)"
_US_TOWN = re.compile(rf"\b{_TW}(?: and {_TW})*, ({_ST})(?!\w)(?!\s*,\s*(?:{_CRED}|{_ST})(?!\w))")
_STATE_FORMER_RE = re.compile(r'(([A-Z][a-z]+(?: [A-Z][a-z]+)?, USA)) \(formerly \2\)')
_STATE_ALSO_RE = re.compile(r'(([A-Z][a-z]+(?: [A-Z][a-z]+)?, USA)) \(also \2, ')
LIVING_PLACE_EDITS = [tuple(x) for x in RULES.get('living_place_edits', [])]
def state_only_text(s):
    if not s: return ''
    for a, b in LIVING_PLACE_EDITS: s = s.replace(a, b)
    s = _US_TOWN.sub(lambda m: US_ST[m.group(1)] + ', USA', s)
    s = _STATE_FORMER_RE.sub(r'\1', s)
    s = _STATE_ALSO_RE.sub(r'\1 (', s)
    return s

# Living: no sign of death, and explicit living flag or born after 1916 or (no birth year and a recent generation).
def living(born,died,gen,explicit_lv=False):
    if died: return False
    if explicit_lv: return True
    y=yr(born)
    if born and 'living' in born.lower(): return True
    return y>=1917 if y else gen<=3
_SAFE_CITY_NUM_RE = re.compile(r'\b\d+\b')
def safe_city(bp):
    bp=(bp or '').strip()
    if not bp or _SAFE_CITY_NUM_RE.search(bp): return ''
    return bp
# The only note sentences kept for living people: bare relationship statements.
REL=re.compile(r"^(First cousin|Cousin on the [\w ]+ side|[\w]+'s (wife|husband|father|mother|brother|sister|aunt|uncle|son|daughter|cousin)(, born [A-Z]\w+)?|Other relatives on the wedding list: .*|Also spelled \w+)\.?$")
_REL_SPLIT_RE = re.compile(r'(?<=\.)\s+(?=[A-Z])')
def relnotes(notes):
    out=[]
    for n in notes:
        if n.startswith('Other relatives on the wedding list'): out.append(n); continue
        keep=[x for x in _REL_SPLIT_RE.split(n) if REL.match(x)]
        if keep: out.append(' '.join(keep))
    return out

# Keep personal/private provenance in the repo (sources.json / people.json) without surfacing it on the hosted site.
CLEAN_SITE_TITLES = dict(RULES.get('clean_site_titles', {}))
def is_private_site_source(sid, title=''):
    return _is_private_src(sid, title, RULES)

NOTE_DROP_SUBSTRINGS = tuple(s.lower() for s in RULES.get('note_drop_substrings', ['wedding list', 'wedding & engagement lists']))
NOTE_REGEX_REPLACEMENTS = [(re.compile(pat), rep) for pat, rep in RULES.get('note_regex_replacements', [])]
NOTE_LITERAL_REPLACEMENTS = [tuple(x) for x in RULES.get('note_literal_replacements', [])]
def clean_site_notes(notes):
    if not notes: return []
    out = []
    for n in notes:
        nl = n.lower()
        if any(sub in nl for sub in NOTE_DROP_SUBSTRINGS):
            continue
        s_val = n
        for pat_re, rep in NOTE_REGEX_REPLACEMENTS:
            s_val = pat_re.sub(rep, s_val)
        for old, new in NOTE_LITERAL_REPLACEMENTS:
            s_val = s_val.replace(old, new)
        s_val = s_val.strip()
        if s_val: out.append(s_val)
    return out

OTHER_NAME_WHERE_REGEX = [(re.compile(pat), rep) for pat, rep in RULES.get('other_name_where_regex_replacements', [])]
OTHER_NAME_WHERE_EXACT = {k.lower(): v for k, v in (RULES.get('other_name_where_exact_replacements') or {'family address book': 'family nickname'}).items()}
def clean_site_other_names(ons):
    out = []
    for on in ons:
        if not isinstance(on, dict): continue
        w = on.get('where', '')
        for pat_re, rep in OTHER_NAME_WHERE_REGEX:
            w = pat_re.sub(rep, w)
        wl = w.strip().lower()
        if wl in OTHER_NAME_WHERE_EXACT:
            w = OTHER_NAME_WHERE_EXACT[wl]
        out.append({**on, 'where': w.strip()})
    return out

SRC = {k: {'t': CLEAN_SITE_TITLES.get(k, v['title']), 'u': v.get('url', '')} for k, v in S.items() if not is_private_site_source(k, v.get('title', ''))}
pidof = {p['id']: p['id'] for p in P if 'fs_' + p['id'] in p.get('sources', [])}
pidof.update(_msnap.get('links') or {})
back = {v: k for k, v in pidof.items()}
N={}
_EXACT_ALPHA_RE = re.compile(r'[A-Za-z]{3,}')
_EXACT_QUAL_RE = re.compile(r'^(?:c\.|about|abt|circa|before|after|between|from)\b', re.I)
def exact_date(s):
    s=(s or '').strip()
    if not s: return ''
    y=when(s)
    # Return full date when it contains more detail than just the year (e.g. day/month)
    return s if s.lower()!=y.lower() and _EXACT_ALPHA_RE.search(s) and not _EXACT_QUAL_RE.match(s) else ''

_ROMAN_NUMS={'I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII'}
_LOWER_PARTICLES={'von','van','de','del','della','dello','degli','di','da','do','dos','das','la','las','los','y','zu','zum','zur','den','der','ter','ten','le','du','des'}
_SURNAME_PARTICLES={'de','del','della','dello','degli','di','da','do','dos','das','von','van','zu','zum','zur','la','le','lo','du','des','san','santa','st.','al','el','bin','ibn','ben','bint','abu','mac','mc','ap','ab'}
_TWO_WORD_PARTICLES={('van','der'),('van','den'),('van','de'),('van','het'),("van","'t"),('de','la'),('de','los'),('de','las'),('de','lo'),('del','la'),('de','le'),('da','silva')}
_SUFFIX_RE=re.compile(r'^(Jr\.?|Sr\.?|II|III|IV|V)$',re.I)
# Destinations where married women traditionally adopt spouse's surname (common-law English-speaking countries, excluding Quebec)
_MARRIED_DEST_RE=re.compile(
    r'\b(new york|brooklyn|queens|manhattan|bronx|long island|new jersey|illinois|ohio|indiana|'
    r'pennsylvania|california|florida|texas|connecticut|massachusetts|virginia|michigan|wisconsin|'
    r'missouri|minnesota|washington|oregon|colorado|georgia|maryland|north carolina|south carolina|'
    r'united states|u\.s\.|usa|bellmore|amityville|smithtown|olney|richland county|'
    r'united kingdom|england|scotland|wales|northern ireland|london|manchester|liverpool|birmingham|'
    r'australia|sydney|melbourne|brisbane|perth|adelaide|new zealand|auckland|wellington|'
    r'ontario|toronto|british columbia|vancouver|alberta|calgary|manitoba|nova scotia|saskatchewan|'
    r'arrived\s+in\s+(?:the\s+)?(?:u\.s\.|new york|nyc|america|canada|australia|england)|'
    r'(?:emigrat|immigrat)\w*\s+(?:to\s+(?:the\s+)?(?:u\.s\.|united states|america|new york|england|australia|new zealand)|aboard\s+s\.s\.)|'
    r'ellis island|st\.\s*john cemetery|nyc\s+(?:death|marriage)|died\s+in\s+(?:brooklyn|manhattan|queens|new york|new jersey|bellmore|illinois|london|toronto|sydney))(?:\b|(?=\s|$|[.,;]))',
    re.I,
)
# Regions where women legally/historically keep their birth surname on civil and parish records
_ITALY_LOC_RE=re.compile(
    r'\b(italy|italia|piedmont|piemonte|lombardy|lombardia|veneto|liguria|emilia[-\s]romagna|tuscany|toscana|'
    r'umbria|marche|lazio|abruzzo|molise|campania|puglia|apulia|basilicata|calabria|sicily|sicilia|sardinia|sardegna|'
    r'friuli|trentino|valle d[\'’]aosta|salerno|napoli|naples|padula|ottaviano|cosenza|scalea|palermo|agrigento|naro|'
    r'itri|latina|campobasso|gragnano|san giuseppe|san gennarello|collesano|milano|milan|roma|rome|torino|turin|venice|venezia|firenze|florence|bologna|genova|genoa|bari|catania|messina)\b',
    re.I,
)
_SPANISH_LOC_RE=re.compile(
    r'\b(venezuela|caracas|bol[ií]var|aragua|sucre|monagas|margarita|nueva esparta|anzo[aá]tegui|cagua|cumanacoa|caicara|santa ana|tacarigua|zulia|maracaibo|m[eé]rida|'
    r'spain|espa[nñ]a|madrid|barcelona|sevilla|seville|valencia|galicia|andaluc[ií]a|catalonia|catalu[nñ]a|asturias|basque|navarra|arag[oó]n|'
    r'mexico|m[eé]xico|colombia|bogot[aá]|peru|per[uú]|lima|argentina|buenos aires|chile|santiago|cuba|habana|havana|puerto rico|ecuador|quito|'
    r'uruguay|montevideo|paraguay|bolivia|guatemala|honduras|el salvador|nicaragua|costa rica|panama|panam[aá]|dominican republic|rep[uú]blica dominicana)\b',
    re.I,
)
_PORTUGUESE_LOC_RE=re.compile(
    r'\b(portugal|lisbon|lisboa|porto|coimbra|algarve|madeira|azores|a[cç]ores|'
    r'brazil|brasil|s[aã]o paulo|rio de janeiro|bahia|minas gerais|pernambuco|par[aá]|cear[aá]|paraná|rio grande do sul|'
    r'angola|mozambique|mo[cç]ambique|cabo verde|cape verde)\b',
    re.I,
)
_KEEP_BIRTH_OTHER_RE=re.compile(
    r'\b(france|paris|lyon|marseille|normandy|normandie|brittany|bretagne|provence|aquitaine|lorraine|burgundy|bourgogne|'
    r'belgium|belgique|belgi[eë]|brussels|bruxelles|antwerp|flanders|wallonia|'
    r'netherlands|holland|nederland|amsterdam|rotterdam|utrecht|gelderland|brabant|zeeland|friesland|'
    r'quebec|qu[eé]bec|montr[eé]al|trois-rivi[eè]res|nouvelle-france|new france|'
    r'greece|hellas|athens|thessaloniki|crete|peloponnese|'
    r'iceland|[ií]sland|reykjav[ií]k|'
    r'china|beijing|shanghai|guangdong|canton|fujian|taiwan|hong kong|'
    r'korea|seoul|busan|pyongyang|vietnam|hanoi|saigon|ho chi minh|'
    r'lebanon|beirut|syria|damascus|aleppo|egypt|cairo|alexandria|jordan|palestine|iraq|baghdad|morocco|algeria|tunisia|saudi arabia|yemen|oman|kuwait)\b',
    re.I,
)
_FAMILY_FIRST_LOC_RE=re.compile(
    r'\b(china|beijing|shanghai|guangdong|canton|fujian|taiwan|hong kong|'
    r'japan|tokyo|osaka|kyoto|yokohama|hiroshima|nagasaki|okinawa|hokkaido|'
    r'korea|seoul|busan|pyongyang|vietnam|hanoi|saigon|ho chi minh|hungary|magyarorsz[aá]g|budapest)\b',
    re.I,
)
_VIETNAMESE_SURNAMES={'nguyen','tran','le','pham','hoang','huynh','phan','vu','vo','dang','bui','do','ho','ngo','duong','ly','truong','dinh','doan','lam','mai','trinh','dao','cao','luong','thai','ha','ta'}
_CJK_RE=re.compile(r'[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]')
_CJK_2CHAR_SURNAMES={'歐陽','欧阳','司馬','司马','上官','諸葛','诸葛','司徒','東方','东方','皇甫','夏侯','尉遲','尉迟','公孫','公孙','慕容','長孫','长孙','宇文','남궁','황보','제갈','사공','선우','독고','서문'}
_COMMON_GIVEN_FOLDED={
    'maria','jose','antonio','ramon','luis','juan','carlos','francisco','manuel','rafael','miguel','pedro',
    'alberto','gregorio','bartolo','rosa','elena','luisa','isabel','margarita','josefina','herminia',
    'coromoto','berenice','melicia','leocadia','yamile','lenin','hugo','yamil','biase','pantaleon',
    'trinidad','angeles','lourdes','morella','pilar','monica','asuntina','guillermina','carmen','nieves',
    'teofila','aracelis','patricia','madeleine','victor','trino','omar','gladys','iris','ana','neila',
    'neyda','marta','mariely','soraya','farid','giuseppe','carmelo','arquimedes','eufrasio','carmela',
    'andrea','ramona','andreina','andres','jesus','alfredo','doroteo','emma','petronio','donato',
    'delfina','juana','marbella','gabriela','zeferina','pablo','petra','julia','pastor','cruz','fermin',
    'teresa','carol','elizabeth','elisabeth','anna','frances','catherine','margaret','helen','mary',
    'joao','paulo','lucas','mateus','gabriel','beatriz','camila','fernanda','juliana','mariana',
}

def _fold_name(s):
    return unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode('ascii').lower()

def _slavic_stem(tok):
    """Normalize Slavic feminine surname endings (Ivanova->ivanov, Kowalska->kowalski, Novakova->novak) for graph matching."""
    t=_fold_name(tok)
    for suf,rep in (('skaya','sky'),('ska','ski'),('cka','cki'),('ova',''),('eva',''),('ina','')):
        if len(t)>len(suf)+2 and t.endswith(suf):
            return t[:-len(suf)]+rep
    return t

def _surn_match(toks_a, toks_b):
    if toks_a & toks_b: return True
    sa={_slavic_stem(t) for t in toks_a}
    sb={_slavic_stem(t) for t in toks_b}
    return bool(sa & sb)

def norm_allcaps_name(name):
    tokens=(name or '').split()
    out=[]
    for idx,tok in enumerate(tokens):
        bare=tok.rstrip('.,')
        punct=tok[len(bare):]
        if len(bare)>=2 and bare.isalpha() and bare==bare.upper() and bare not in _ROMAN_NUMS:
            low=bare.lower()
            out.append((low if (low in _LOWER_PARTICLES and idx>0) else bare[0]+bare[1:].lower())+punct)
        else:
            out.append(tok)
    return ' '.join(out)

def _surname_tokens(name):
    s=re.sub(r'\s*"[^"]*"\s*',' ',name or '')
    s=re.sub(r'\(([^)]+)\)',r' \1 ',s)
    ws=[_fold_name(w) for w in s.split() if w and not _SUFFIX_RE.match(w)]
    return set(ws[1:]) if len(ws)>1 else set()

def apply_localized_names(N_map, raw_people, site_cfg=None):
    raw_by_id={p['id']:p for p in raw_people}
    default_order=((site_cfg or {}).get('name_conventions') or {}).get('default_order','given-first')
    children={}
    for pid,n in N_map.items():
        for par_id,_ in n.get('pa',[]):
            children.setdefault(par_id,[]).append(pid)

    def _keeps_birth_locale(pid):
        rp=raw_by_id.get(pid) or {}
        n=N_map[pid]
        bp=rp.get('birthplace') or n.get('bp') or ''
        dp=rp.get('deathplace') or ''
        bur=rp.get('buried') or n.get('bur') or ''
        notes=' '.join(list(rp.get('notes') or n.get('no') or [])+list(rp.get('public_notes') or []))
        notes_self=re.sub(r'(?:confirmed on|mother of|father of)[^.]*?(?:marriage|certificate|record)[^.]*\.?','',notes,flags=re.I)
        # Icelandic / historical Scandinavian patronymics (-dotter/-datter/-dottir) keep birth patronymic
        raw_n=n.get('n') or ''
        if re.search(r'\b\w+(?:d[oó]ttir|dotter|datter)\b',raw_n,re.I):
            return 'keep'
        if _MARRIED_DEST_RE.search(f'{dp} {bur} {notes_self}'):
            return None
        loc_txt=f'{bp} {dp} {bur}'
        if _SPANISH_LOC_RE.search(loc_txt): return 'spanish'
        if _PORTUGUESE_LOC_RE.search(loc_txt): return 'keep'
        if _ITALY_LOC_RE.search(bp): return 'keep'
        if _KEEP_BIRTH_OTHER_RE.search(bp): return 'keep'
        if not bp:
            if _SPANISH_LOC_RE.search(notes_self): return 'spanish'
            if _PORTUGUESE_LOC_RE.search(notes_self) or _ITALY_LOC_RE.search(notes_self) or _KEEP_BIRTH_OTHER_RE.search(notes_self):
                return 'keep'
            ch_bps=[(raw_by_id.get(c) or {}).get('birthplace') or N_map[c].get('bp','') for c in children.get(pid,[]) if c in N_map]
            non_empty=[x for x in ch_bps if x]
            if non_empty and all(_SPANISH_LOC_RE.search(x) for x in non_empty): return 'spanish'
            if non_empty and all(_ITALY_LOC_RE.search(x) or _PORTUGUESE_LOC_RE.search(x) or _KEEP_BIRTH_OTHER_RE.search(x) for x in non_empty):
                return 'keep'
        return None

    def _loc_culture(pid, rx):
        rp=raw_by_id.get(pid) or {}
        n=N_map[pid]
        if rx.search(f"{rp.get('birthplace') or n.get('bp','')} {rp.get('deathplace','')} {rp.get('buried') or n.get('bur','')}"):
            return True
        notes=' '.join(list(rp.get('notes') or n.get('no') or [])+list(rp.get('public_notes') or []))
        if rx.search(notes):
            return True
        rel_ids=[p for p,_ in n.get('pa',[])]+[s[0] for s in n.get('sp',[])]+children.get(pid,[])
        for rid in rel_ids:
            rr=raw_by_id.get(rid) or {}
            rn=N_map.get(rid) or {}
            if rx.search(f"{rr.get('birthplace') or rn.get('bp','')} {rr.get('deathplace','')}"):
                return True
        return False

    for pid,n in N_map.items():
        rp=raw_by_id.get(pid) or {}
        raw=(n.get('n') or '').strip()
        dn=(rp.get('display_name') or raw).strip()
        ns=None
        if rp.get('name_note'):
            nn=rp['name_note']
            ns=nn if isinstance(nn,list) and len(nn)==2 else ['custom',str(nn)]
        m=re.search(r'\(([^)]+)\)',raw)
        if m and not rp.get('display_name'):
            inner=m.group(1).strip()
            before=raw[:m.start()].strip()
            after=raw[m.end():].strip()
            if re.match(r'^(Sr\.|Jr\.)$',inner,re.I):
                dn=f'{before} {inner}'.strip()
            elif re.match(r"^(married to|wife of|the son|given name|.*'s (sister|brother|wife|husband))",inner,re.I):
                dn=f'{before} {after}'.strip()
            elif re.match(r'^born\s+',inner,re.I):
                dn=f'{before} {after}'.strip()
                ns=ns or ['born',re.sub(r'^born\s+','',inner,flags=re.I).strip()]
            elif re.match(r'^formerly\s+',inner,re.I):
                dn=f'{before} {after}'.strip()
                ns=ns or ['formerly',re.sub(r'^formerly\s+','',inner,flags=re.I).strip()]
            elif re.match(r'^n[eé]e\s+',inner,re.I):
                dn=f'{before} {after}'.strip()
                ns=ns or ['born',re.sub(r'^n[eé]e\s+','',inner,flags=re.I).strip()]
            elif re.match(r'^de\s+',inner,re.I) and not after:
                dn=before
                ns=ns or ['married_de',inner]
            elif before and after:
                par_surns=set()
                for par_id,_ in n.get('pa',[]):
                    if par_id in N_map: par_surns|=_surname_tokens(N_map[par_id]['n'])
                sp_surns=set()
                for sp_e in n.get('sp',[]):
                    if sp_e[0] in N_map: sp_surns|=_surname_tokens(N_map[sp_e[0]]['n'])
                after_toks={_fold_name(w) for w in after.split() if w}
                inner_toks={_fold_name(w) for w in inner.split() if w}
                is_maiden=True
                if _surn_match(after_toks,par_surns) and not _surn_match(inner_toks,par_surns) and not _surn_match(after_toks,sp_surns):
                    is_maiden=False
                if not _surn_match(inner_toks,par_surns):
                    for sp_e in n.get('sp',[]):
                        sp_n=N_map.get(sp_e[0])
                        if sp_n:
                            sm=re.search(r'\(([^)]+)\)\s+(.+)$',sp_n.get('n',''))
                            if sm and _surn_match({_fold_name(sm.group(2).strip())},after_toks):
                                is_maiden=False
                if len(inner.split())>=2 and inner.split()[0].lower() not in _SURNAME_PARTICLES:
                    is_maiden=False
                if not is_maiden:
                    dn=f'{before} {after}'.strip()
                    ns=ns or ['known',inner]
                elif before in ('[...]','?','Unknown','N.N.'):
                    dn=f'{before} {after}'.strip()
                    ns=ns or ['born',inner]
                else:
                    loc=_keeps_birth_locale(pid)
                    if loc=='spanish':
                        dn=f'{before} {inner}'.strip()
                        ns=ns or ['married_de',f'de {after}']
                    elif loc=='keep':
                        dn=f'{before} {inner}'.strip()
                        ns=ns or ['married',after]
                    else:
                        dn=f'{before} {after}'.strip()
                        ns=ns or ['born',inner]
            elif before and not after:
                dn=before
                par_surns=set()
                for par_id,_ in n.get('pa',[]):
                    if par_id in N_map: par_surns|=_surname_tokens(N_map[par_id]['n'])
                if par_surns and _surn_match({_fold_name(w) for w in inner.split()},par_surns):
                    ns=ns or ['born_m',inner]
                else:
                    ns=ns or ['also',inner]

        noq=re.sub(r'\s*"[^"]*"\s*',' ',dn).strip()
        ws=noq.split()
        order=rp.get('name_order') or default_order
        is_cjk=bool(_CJK_RE.search(noq))
        is_viet=bool(ws and len(ws)>=2 and _fold_name(ws[0]) in _VIETNAMESE_SURNAMES and _loc_culture(pid,_FAMILY_FIRST_LOC_RE))
        if not rp.get('name_order') and (is_cjk or is_viet):
            order='family-first'
        ord_flag='f' if order=='family-first' else ''

        fn,ln,ps='','',''
        if not ws:
            pass
        elif ord_flag=='f' and len(ws)==1 and is_cjk and len(noq)>=2:
            # Spaceless CJK / Hangul: Family name (1 or 2 chars) + Given name
            if len(noq)>=3 and noq[:2] in _CJK_2CHAR_SURNAMES:
                ln,fn=noq[:2],noq[2:]
            elif len(noq)==4 and not any('\uac00'<=c<='\ud7af' for c in noq):
                # 4-char Japanese Kanji (e.g. 田中太郎) -> 2+2
                ln,fn=noq[:2],noq[2:]
            else:
                ln,fn=noq[:1],noq[1:]
            ps=ln
        elif ord_flag=='f' and len(ws)>=2:
            # Spaced family-first: Chinese/Korean/Japanese/Hungarian/Vietnamese
            ln=ws[0]; ps=ln
            fn=ws[-1] if (is_viet and len(ws)>=3) else ' '.join(ws[1:])
        elif len(ws)==1:
            fn=ws[0]
        elif re.search(r'\((wife of|married to)\b',raw,re.I):
            fn=noq
        else:
            suffix=''
            if len(ws)>=3 and _SUFFIX_RE.match(ws[-1]):
                suffix=ws.pop()
            is_port=_loc_culture(pid,_PORTUGUESE_LOC_RE) and not _loc_culture(pid,_SPANISH_LOC_RE)
            is_span=_loc_culture(pid,_SPANISH_LOC_RE)
            if len(ws)>=4 and ws[-2]=='de' and _fold_name(ws[-3]) not in _COMMON_GIVEN_FOLDED:
                fn=ws[0]; ln=' '.join(ws[-3:]); ps=ws[-3]
            elif len(ws)>=4 and (ws[-3].lower(),ws[-2].lower()) in _TWO_WORD_PARTICLES:
                fn=ws[0]; base_ln=' '.join(ws[-3:]); ln=base_ln+(f' {suffix}' if suffix else ''); ps=base_ln
            elif len(ws)>=3 and ws[-2].lower() in _SURNAME_PARTICLES:
                fn=ws[0]; base_ln=f'{ws[-2]} {ws[-1]}'; ln=base_ln+(f' {suffix}' if suffix else ''); ps=base_ln
            elif (len(ws)>=3 and not suffix and (is_span or is_port)
                  and _fold_name(ws[-2]) not in _COMMON_GIVEN_FOLDED
                  and ws[-2].lower() not in _SURNAME_PARTICLES and not ws[-2].endswith('.')
                  and not (ns and ns[0] in ('born','formerly'))
                  and not _MARRIED_DEST_RE.search(f"{rp.get('birthplace') or n.get('bp','')} {rp.get('deathplace','')}")):
                is_two=True
                if len(ws)==3:
                    rel_ids=[p for p,_ in n.get('pa',[])]+children.get(pid,[])
                    for p,_ in n.get('pa',[]): rel_ids+=children.get(p,[])
                    rel_surns=set()
                    for rid in rel_ids:
                        if rid!=pid and rid in N_map: rel_surns|=_surname_tokens(N_map[rid]['n'])
                    w1f=_fold_name(ws[-2])
                    if not _surn_match({w1f},rel_surns) and not re.search(r'[aeio]z$',w1f):
                        is_two=False
                if is_two:
                    fn=ws[0]; ln=f'{ws[-2]} {ws[-1]}'
                    # Spanish: paternal (first) surname is primary; Portuguese/Brazilian: paternal (last) surname is primary
                    ps=ws[-1] if is_port else ws[-2]
                else:
                    fn=ws[0]; ln=ws[-1]; ps=ws[-1]
            else:
                fn=ws[0]; ln=ws[-1]+(f' {suffix}' if suffix else ''); ps=ws[-1]

        # Apply explicit per-person overrides if provided in people.json
        if rp.get('given_name') is not None: fn=str(rp['given_name']).strip()
        if rp.get('surname') is not None: ln=str(rp['surname']).strip()
        if rp.get('primary_surname') is not None: ps=str(rp['primary_surname']).strip()

        if dn!=raw: n['dn']=dn
        if ns: n['ns']=ns
        if ord_flag: n['ord']=ord_flag
        def_ws=noq.split()
        def_fn=def_ws[0] if def_ws else ''
        def_ln=def_ws[-1] if len(def_ws)>1 else ''
        if fn!=def_fn: n['fn']=fn
        if ln!=def_ln: n['ln']=ln
        if ps and ps!=ln and ps!=re.sub(r'\s+(Jr\.?|Sr\.?|II|III|IV|V)$','',ln,flags=re.I): n['ps']=ps

for p in P:
    N[p['id']]={'n':p['name'],'g':p['gen'],'born':p.get('born',''),'died':p.get('died',''),'bp':p.get('birthplace',''),'dp':p.get('deathplace',''),'bur':p.get('buried',''),
        'pa':[[r['id'],r['status']] for r in p.get('parents',[])],'sp':[[r['id'],r['status']]+(['divorced'] if r.get('divorced') else (['partner'] if r.get('partner') else [])) for r in p.get('spouses',[])],
        'no':list(p.get('notes',[])),'pno':list(p.get('public_notes',[])),'on':p.get('other_names',[]),'cr':list(p.get('careers',[])),'ed':list(p.get('education',[])),'nw':list(p.get('news',[])),'s':list(p.get('sources',[])),'sb':list(p.get('siblings',[])),'_lv':bool(p.get('living')),'_mig':list(p.get('migrations',[])),'_ev':list(p.get('ev',[]))}
    if p.get('sex') in ('f','m'): N[p['id']]['x']=p['sex']
for pid,v in M.items():
    if not isinstance(v, dict) or not v.get('gen') or 'Oops, something went wrong' in v.get('name','') or v.get('name','')=='Private Information': continue
    i=back.get(pid,pid); ys=v['dates'].split('–')
    par=[[back.get(x,x),'public tree'] for x in v['parents'] if x in M and M[x]['gen'] and 'Oops, something went wrong' not in M[x].get('name','') and M[x].get('name','')!='Private Information']
    if i in N:
        have={a for a,_ in N[i]['pa']}; N[i]['pa']+=[x for x in par if x[0] not in have]
    else:
        nm_clean=norm_allcaps_name(v['name'])
        key='fs_'+pid; SRC.setdefault(key,{'t':'FamilySearch public tree: '+nm_clean,'u':f'https://ancestors.familysearch.org/en/{pid}/x'})
        b=ys[0]; d=ys[1] if len(ys)>1 else ''
        note='From the public FamilySearch tree.'+(' Before 1550: unverified, likely wrong somewhere.' if (yr(b) or 9999)<1550 else '')
        N[i]={'n':nm_clean,'g':v['gen'],'born':b,'died':d,'bp':v['place'],'bur':'','pa':par,'sp':[],'no':[note],'s':[key],'pub':1}
for i,n in N.items():
    n['pa']=[x for x in n['pa'] if x[0] in N]; n['sp']=[x for x in n['sp'] if x[0] in N]
    born,died,pno,explicit_lv,migs,raw_ev=n.pop('born'),n.pop('died'),n.pop('pno',[]),n.pop('_lv',False),n.pop('_mig',[]),n.pop('_ev',[])
    for x in pno:
        if x not in n['no']: n['no'].append(x)
    if living(born,died,n['g'],explicit_lv):
        bp=state_only_place(safe_city(n['bp'])); ll,pl=geo(bp)
        n.pop('dp',None)
        n.update({'lv':1,'b':yr(born),'d':None,'bt':when(born),'dt':'','bd':'','dd':'','bp':bp,'bur':'','ll':ll,'pl':pl})
        # Privacy-safe state/country-level moves for living adults (under-13 wiped later)
        if migs:
            ev_lv=[]
            for m in migs:
                if not isinstance(m,dict): continue
                to_st=state_only_place(safe_city(m.get('to') or ''))
                fr_st=state_only_place(safe_city(m.get('from') or ''))
                if not to_st or (fr_st and to_st.lower()==fr_st.lower()) or (not fr_st and bp and to_st.lower()==bp.lower()): continue
                dt=when(m.get('date') or '')
                y=yr(dt) or 0
                tll,tpl=geo(to_st)
                fll,fpl=geo(fr_st) if fr_st else (None,None)
                st=(m.get('status') or '').strip().lower()
                ba=safe_city((m.get('basis') or '').strip())
                if ba and check_living_pii_text(ba,f'{i}.migrations.basis',RULES): ba=''
                meta={}
                if st in ('inferred','probable'): meta['st']=st
                if ba: meta['ba']=ba
                row=[y,'Migration',dt,to_st,fr_st]
                if tll or meta: row+=[tll,tpl,fll,fpl]
                if meta: row.append(meta)
                ev_lv.append(row)
            if ev_lv:
                n['ev']=ev_lv
    else:
        ll,pl=geo(n['bp'])
        if not n.get('dp'): n.pop('dp',None)
        n.update({'b':yr(born),'d':yr(died),'bt':when(born),'dt':when(died),'bd':exact_date(born),'dd':exact_date(died),'ll':ll,'pl':pl})
        if n.get('dp'):
            dll,dpl=geo(n['dp'])
            if dll: n['dll'],n['dpl']=dll,dpl
        if n.get('bur'):
            bll,bpl=geo(n['bur'])
            if bll: n['bll'],n['bpl']=bll,bpl
        ev_cur=[]
        if migs:
            for m in migs:
                if not isinstance(m,dict): continue
                dt=(m.get('date') or '').strip(); y=yr(dt) or 0
                to_p=(m.get('to') or '').strip(); fr_p=(m.get('from') or '').strip()
                if not to_p and not fr_p: continue
                tll,tpl=geo(to_p); fll,fpl=geo(fr_p) if fr_p else (None,None)
                st=(m.get('status') or '').strip().lower()
                ba=(m.get('basis') or '').strip()
                meta={}
                if st in ('inferred','probable'): meta['st']=st
                if ba: meta['ba']=ba
                row=[y,'Migration',dt,to_p,fr_p]
                if tll or fll or meta: row+=[tll,tpl,fll,fpl]
                if meta: row.append(meta)
                ev_cur.append(row)
            if ev_cur: n['_has_curated_mig']=True
        if raw_ev:
            for e in raw_ev:
                if not isinstance(e,dict): continue
                ft=(e.get('type') or '').strip()
                dt=(e.get('date') or '').strip(); y=yr(dt) or 0
                loc=(e.get('place') or '').strip()
                orig=(e.get('from') or '').strip()
                if not ft: continue
                ell,epl=geo(loc); fll,fpl=geo(orig) if orig else (None,None)
                row=[y,ft,dt,loc,orig]
                if ell or fll: row+=[ell,epl,fll,fpl]
                ev_cur.append(row)
            n['_has_curated_ev']=True
        if ev_cur:
            n['ev']=sorted(ev_cur,key=lambda x:(x[0] or 9999,x[1],x[2]))
# sibling links both ways (for people whose parents are not known)
for i,n in list(N.items()):
    n['sb']=[x for x in n.get('sb',[]) if x in N]
    for j in n['sb']:
        if i not in N[j].setdefault('sb',[]): N[j]['sb'].append(i)
# spouse links both ways
for i,n in list(N.items()):
    for entry in n['sp']:
        j,st,extra=entry[0],entry[1],entry[2:]
        if i not in [a[0] for a in N[j]['sp']]: N[j]['sp'].append([i,st]+extra)
apply_localized_names(N, P, SITE)

# ---------- Optional Ancestry media, portraits & life events (deceased people only) ----------
ANC_MAP = {k: [tuple(x) for x in v] for k, v in (RULES.get('ancestry_map') or {}).items()}
ANC_MEDIA_TREES = set(RULES.get('ancestry_media_trees') or [])
ANC_PLACE_REGEX_FIXES = [tuple(x) for x in RULES.get('ancestry_place_regex_fixes', [])]
GALLERY = []
_gal_seen = {}
def _ext_http(u):
    u = (u or '').strip() if isinstance(u, str) else ''
    return u if u.startswith(('http://', 'https://')) else ''

_local_ext_url = {}
for _sk, _sv in S.items():
    if _sk not in SRC or _sv.get('shows_child'): continue
    _eu = _ext_http(SRC[_sk].get('u'))
    _lf = (_sv.get('local_file') or '').strip() if isinstance(_sv.get('local_file'), str) else ''
    if _eu and _lf and _lf not in _local_ext_url:
        _local_ext_url[_lf] = _eu

def _add_gal(u, t, k, pid='', eu=''):
    if not _safe_local(u): return
    eu = _ext_http(eu) or _local_ext_url.get(u, '')
    prev = _gal_seen.get(u)
    if prev is not None:
        if eu and not prev.get('eu'):
            prev['eu'] = eu
        return
    item = {'u': u, 't': t, 'k': k, 'i': pid}
    if eu: item['eu'] = eu
    _gal_seen[u] = item
    GALLERY.append(item)

def _add_med(n, u, t, k, eu=''):
    eu = _ext_http(eu) or _local_ext_url.get(u, '')
    for m in n.get('med', []):
        if m['u'] == u:
            if eu and not m.get('eu'): m['eu'] = eu
            return
    item = {'u': u, 't': t, 'k': k}
    if eu: item['eu'] = eu
    n.setdefault('med', []).append(item)

# Attach local family portraits from people.json (living and deceased)
for p in P:
    pid = p['id']; u = p.get('photo', '')
    if u and pid in N and _safe_local(u):
        n = N[pid]
        if not n.get('img'):
            n['img'] = u
        title = f"{n.get('dn', n['n'])} — Family portrait"
        _add_med(n, u, title, 'photo')
        _add_gal(u, title, 'photo', pid)

# Attach optional local documents/ scans from site_rules.json
DOC_LINKS = {k: [tuple(x) for x in v] for k, v in (RULES.get('doc_links') or {}).items()}
for pid, docs in DOC_LINKS.items():
    if pid in N and not N[pid].get('lv'):
        for u, t in docs:
            if _safe_local(u):
                _add_med(N[pid], u, t, 'doc')
                _add_gal(u, t, 'doc', pid)

anc_trees_p=DATA/'ancestry'/'ancestry_trees_full.json'
anc_man_p=DATA/'ancestry'/'media_manifest.json'
if anc_trees_p.exists() and anc_man_p.exists():
    AT=json.loads(anc_trees_p.read_text(encoding='utf-8')).get('trees',{})
    AM=json.loads(anc_man_p.read_text(encoding='utf-8')).get('uploaded_media',[])
    m_by_id={x['id']:x for x in AM if x.get('local_path') and (DATA/x['local_path']).exists()}
    def _clean_title(t,person):
        t=re.sub(r'\bbXXXX\b|\bbxxxx\b','',t or '').strip()
        t=re.sub(r'\s+',' ',t)
        return t or person
    _MON={'january':'Jan','february':'Feb','march':'Mar','april':'Apr','may':'May','june':'Jun',
          'july':'Jul','august':'Aug','september':'Sep','october':'Oct','november':'Nov','december':'Dec',
          'jan':'Jan','feb':'Feb','mar':'Mar','apr':'Apr','jun':'Jun','jul':'Jul','aug':'Aug','sep':'Sep','sept':'Sep','oct':'Oct','nov':'Nov','dec':'Dec'}
    def _clean_date(dt):
        s=re.sub(r'\s+',' ',(dt or '').strip())
        if not s: return ''
        m=re.match(r'^([A-Za-z]+)\.?\s+0?(\d{1,2})[.,]?\s+(\d{4})$',s)
        if m and m.group(1).lower() in _MON:
            return f"{int(m.group(2))} {_MON[m.group(1).lower()]} {m.group(3)}"
        m=re.match(r'^0?(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{4})$',s)
        if m and m.group(2).lower() in _MON:
            return f"{int(m.group(1))} {_MON[m.group(2).lower()]} {m.group(3)}"
        m=re.match(r'^([A-Za-z]+)\.?\s+(\d{4})$',s)
        if m and m.group(1).lower() in _MON:
            return f"{_MON[m.group(1).lower()]} {m.group(2)}"
        s=re.sub(r'^(?:abt\.?|about|circa)\s+','c. ',s,flags=re.I)
        s=re.sub(r'(\d{4})\s*-\s*(\d{4})',r'\1–\2',s)
        return s
    def _clean_place(pl):
        s=re.sub(r'\s+',' ',(pl or '').strip())
        if not s: return ''
        s=re.sub(r'\bCementary\b','Cemetery',s,flags=re.I)
        for pat, rep in ANC_PLACE_REGEX_FIXES:
            s = re.sub(pat, rep, s, flags=re.I)
        s=re.sub(r'^Ad\s+\d+\s*,\s*','',s,flags=re.I)
        s=re.sub(r'\s*,\s*',', ',s)
        s=re.sub(r'(?:,\s*){2,}',', ',s)
        return s.strip(' ,')
    def _clean_desc(ds):
        s=re.sub(r'\s+',' ',(ds or '').strip())
        if not s: return ''
        low=s.lower()
        if 'relation to head' in low or 'marital status' in low or re.match(r'^\d{4}\s*census$',low):
            return ''
        return _clean_place(s)
    def _loc_key(loc):
        k=re.sub(r'[^a-z0-9]+',' ',(loc or '').lower()).strip()
        return k[:32]
    for pid,refs in ANC_MAP.items():
        if pid not in N or N[pid].get('lv'): continue
        n=N[pid]; seen_u={x['u'] for x in n.get('med',[])}; has_mig=bool(n.get('_has_curated_mig')); ev_map={}
        for ex in n.get('ev',[]):
            ev_map[(ex[1],ex[0],_loc_key(ex[3]))]=ex
        for tkey,apid in refs:
            ap=AT.get(tkey,{}).get('people',{}).get(apid)
            if not ap or ap.get('isLiving'): continue
            if not ANC_MEDIA_TREES or tkey in ANC_MEDIA_TREES:
                for m in ap.get('media',[]):
                    mi=m_by_id.get(m['id'])
                    if not mi: continue
                    u=mi['local_path']
                    is_photo=(m.get('kind')=='profile')
                    ct=_clean_title(m.get('title',''),n['n'])
                    if is_photo and not n.get('img'):
                        n['img']=u
                    if u not in seen_u:
                        seen_u.add(u)
                        kind_str='photo' if is_photo else 'doc'
                        _add_med(n,u,ct,kind_str)
                        _add_gal(u,ct,kind_str,pid)
            # Dated life milestones (Migration/Arrival/Immigration, Marriage, Residence, Military) + Burial/Death place
            for f in ap.get('facts',[]):
                ft=f.get('type','')
                if ft not in ('Arrival','Immigration','Marriage','Residence','Burial','Death','Military'): continue
                if ft in ('Arrival','Immigration') and has_mig: continue
                dt=_clean_date(f.get('date') or '')
                pl=_clean_place(f.get('place') or '')
                ds=_clean_desc(f.get('desc') or '')
                if ft=='Death':
                    if not n.get('dp') and pl:
                        n['dp']=pl
                        dll,dpl=geo(pl)
                        if dll: n['dll'],n['dpl']=dll,dpl
                    continue
                if ft=='Burial':
                    if not n.get('bur') and pl:
                        bur_loc=f'{pl}, {ds}' if (ds and ds.lower() not in pl.lower()) else pl
                        n['bur']=f'{bur_loc} ({dt})' if dt else bur_loc
                        bll,bpl=geo(bur_loc)
                        if bll: n['bll'],n['bpl']=bll,bpl
                    continue
                if n.get('_has_curated_ev'): continue
                y=yr(dt)
                if not y: continue
                if ds and pl and ds.lower() not in pl.lower():
                    loc=f'{ds}, {pl}'
                else:
                    loc=pl or ds
                if ft=='Residence' and not loc: continue
                if ft in ('Arrival','Immigration') and not loc and not n.get('bp'): continue
                ell,epl=geo(loc)
                if ft in ('Arrival','Immigration'):
                    ft='Migration'
                    orig=n.get('bp','')
                    fll,fpl=geo(orig) if orig else (None,None)
                    key=(ft,y,_loc_key(loc))
                    cand=[y,ft,dt,loc,orig,ell,epl,fll,fpl] if (ell or fll) else [y,ft,dt,loc,orig]
                elif ft=='Residence':
                    # Deduplicate Ancestry Residence spam to one entry per distinct non-birthplace city
                    if n.get('pl') and epl and epl.lower()==n['pl'].lower(): continue
                    city_k=(epl or _loc_key(loc)).lower()
                    key=(ft,city_k)
                    cand=[y,ft,dt,loc,'',ell,epl,None,None] if ell else [y,ft,dt,loc,'']
                else:
                    key=(ft,y)
                    cand=[y,ft,dt,loc,'',ell,epl,None,None] if ell else [y,ft,dt,loc,'']
                prev=ev_map.get(key)
                if not prev or (ft=='Residence' and y<prev[0]) or (ft!='Residence' and (len(dt),len(loc))>(len(prev[2]),len(prev[3]))):
                    ev_map[key]=cand
        if ev_map and not n.get('_has_curated_ev'):
            n['ev']=sorted(ev_map.values(),key=lambda x:(x[0] or 9999,x[1],x[2]))
    # Cross-sync Marriage events between single-spouse deceased couples when only one spouse had the fact
    for pid,n in N.items():
        if n.get('lv') or len(n['sp'])!=1 or len(n['sp'][0])>2: continue
        sid=n['sp'][0][0]
        sn=N.get(sid)
        if not sn or sn.get('lv') or len(sn['sp'])!=1 or len(sn['sp'][0])>2: continue
        my_m=[e for e in n.get('ev',[]) if e[1]=='Marriage']
        if not my_m: continue
        sp_ev=sn.setdefault('ev',[])
        sp_my=[e[0] for e in sp_ev if e[1]=='Marriage']
        added=False
        for e in my_m:
            if not any(abs(y-e[0])<=1 for y in sp_my):
                sp_ev.append(list(e))
                sp_my.append(e[0])
                added=True
        if added:
            sn['ev']=sorted(sp_ev,key=lambda x:(x[0],x[1],x[2]))
    for n in N.values():
        n.pop('_has_curated_mig',None)
        n.pop('_has_curated_ev',None)
    for mi in AM:
        if ANC_MEDIA_TREES and mi.get('tree') not in ANC_MEDIA_TREES: continue
        u=mi.get('local_path','')
        if not u or u in _gal_seen or not (DATA/u).exists(): continue
        k='photo' if mi.get('kind')=='profile' else 'doc'
        _add_gal(u,_clean_title(mi.get('title',''),mi.get('person','')),k,'')

    # Wire Ancestry primary record scans (censuses, manifests, WWII draft cards, voter lists)
    anc_rec_p=DATA/'ancestry'/'records_manifest.json'
    if anc_rec_p.exists():
        # Map Ancestry (tree, record_id) and fallback (tree, fullName) -> local people.json id
        anc_rec_to_pid={}; anc_name_to_pid={}
        for pid,refs in ANC_MAP.items():
            if pid not in N or N[pid].get('lv'): continue
            for tkey,apid in refs:
                ap=AT.get(tkey,{}).get('people',{}).get(apid)
                if not ap or ap.get('isLiving'): continue
                for s in ap.get('sources',[]):
                    if s.get('dbId') and s.get('imageId'):
                        anc_rec_to_pid[(tkey,f"{s['dbId']}_{s['imageId']}")]=pid
                if ap.get('fullName'):
                    anc_name_to_pid.setdefault((tkey,ap['fullName'].strip().lower()),pid)
        for rec in json.loads(anc_rec_p.read_text(encoding='utf-8')):
            u=rec.get('local_path','')
            if not u or not (DATA/u).exists(): continue
            tkey=rec.get('tree','')
            pid=rec.get('person_id') or anc_rec_to_pid.get((tkey,rec.get('id',''))) or anc_name_to_pid.get((tkey,(rec.get('person') or '').strip().lower()),'')
            title=f"{rec.get('person','')} — {rec.get('title','Record')}".strip(' —')
            sk=rec.get('source_key','')
            if sk in S and (S[sk].get('shows_child') or is_private_site_source(sk, S[sk].get('title', ''))):
                eu=''
            else:
                eu=_ext_http(SRC.get(sk,{}).get('u')) or _ext_http(rec.get('url')) or _local_ext_url.get(u,'')
            if pid and pid in N and not N[pid].get('lv'):
                _add_med(N[pid],u,title,'doc',eu)
            _add_gal(u,title,'doc',pid,eu)

# Living people: no exact birth/baptism dates on the site, only the year.
_MON=r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*'
_YEAR_ONLY_RE=re.compile(r'\b\d{1,2} '+_MON+r' ((?:19|20)\d\d)\b')
def _year_only(s): return _YEAR_ONLY_RE.sub(r'\1',s)

# Wire external portraits/scans, FamilySearch primary scans, and Find a Grave headstone/memorial photos
for mf_rel in ('documents/external_manifest.json','documents/familysearch_manifest.json','documents/findagrave_manifest.json'):
    mf_p=DATA/mf_rel
    if not mf_p.exists(): continue
    for it in json.loads(mf_p.read_text(encoding='utf-8')):
        u=it.get('local_path','')
        if not u or not (DATA/u).exists(): continue
        k=it.get('kind','doc')
        if k not in ('photo','doc','headstone'): k='doc'
        t=it.get('title','') or pathlib.Path(u).stem
        allow_lv=bool(it.get('allow_living')) and k in ('photo','doc')
        raw_pids=it.get('person_ids') or []
        pids=[pid for pid in raw_pids if pid in N and (allow_lv or not N[pid].get('lv'))]
        if raw_pids and not pids: continue
        if allow_lv and k=='doc':
            t=state_only_text(_year_only(t))
        sk=it.get('source_key','')
        if sk in S and (S[sk].get('shows_child') or is_private_site_source(sk, S[sk].get('title', ''))):
            eu=''
        else:
            eu=_ext_http(SRC.get(sk,{}).get('u')) or _ext_http(it.get('url')) or _local_ext_url.get(u,'')
        for pid in pids:
            if k=='photo' and not N[pid].get('img'):
                N[pid]['img']=u
            _add_med(N[pid],u,t,k,eu)
        _add_gal(u,t,k,pids[0] if pids else '',eu)
        if sk in SRC:
            lst=SRC[sk].setdefault('l',[])
            if u not in lst: lst.append(u)

# Attach sources.json local_file (e.g. archived PDFs, HTML opinions, or companion scans)
for sk,sv in S.items():
    if sk not in SRC: continue
    lf=sv.get('local_file','')
    if lf and (DATA/lf).exists():
        lst=SRC[sk].setdefault('l',[])
        if lf not in lst: lst.append(lf)

# Auto-attach any local documents/ or local_file image referenced in sources.json (e.g. documents/bern/*.png)
_DOC_IMG_RE=re.compile(r'^documents/.+\.(?:jpe?g|png|webp)$',re.I)
_IMG_SUFFIX_RE=re.compile(r'\.(?:jpe?g|png|webp)$',re.I)
for pid,n in N.items():
    if n.get('lv'): continue
    for sid in n.get('s',[]):
        if S.get(sid,{}).get('shows_child'): continue
        src_obj=SRC.get(sid,{})
        cands=[]
        u=src_obj.get('u','')
        if u and _DOC_IMG_RE.match(u): cands.append(u)
        for lf in src_obj.get('l',[]):
            if _IMG_SUFFIX_RE.search(lf) and lf not in cands: cands.append(lf)
        for img_u in cands:
            if _safe_local(img_u):
                t=src_obj.get('t','') or pathlib.Path(img_u).stem
                eu=_ext_http(src_obj.get('u')) or _local_ext_url.get(img_u,'')
                _add_med(n,img_u,t,'doc',eu)
                _add_gal(img_u,t,'doc',pid,eu)

for n in N.values():
    n['s']=[k for k in n['s'] if k in SRC]
    n['no']=clean_site_notes(n['no'])
    if n.get('on'): n['on']=clean_site_other_names(n['on'])
# Children under 13 are never shown with a photo. A person counts as under 13 if flagged "under13" in
# people.json, born within the last 13 years, or living in the youngest generations with no birth year
# (set "adult": true to override that last case). Images that include a child need "shows_child": true in sources.json.
_THIS_YEAR=datetime.date.today().year
def _is_child(p):
    if p.get('died') or p.get('adult'): return False
    y=yr(p.get('born',''))
    if y: return _THIS_YEAR-y<=13
    if p.get('under13'): return True
    return bool(p.get('living')) and p.get('gen',1)<=0
KIDS_=[p for p in P if _is_child(p)]
_kid_ids={p['id'] for p in KIDS_}
CHILD_PHOTOS={p['photo'] for p in KIDS_ if p.get('photo')}|{v['url'] for v in S.values() if v.get('shows_child') and v.get('url')}|{v['local_file'] for v in S.values() if v.get('shows_child') and v.get('local_file')}
CHILD_PHOTOS|={u for i in _kid_ids if i in N for u in [N[i].get('img')]+[m['u'] for m in N[i].get('med',[]) if m['k']=='photo'] if u}
# adult portraits are never blocked just because they also appear on a child's profile
CHILD_PHOTOS-={p['photo'] for p in P if p.get('photo') and p['id'] not in _kid_ids}
for i,n in N.items():
    if i in _kid_ids: n.pop('img',None)
    elif n.get('img') in CHILD_PHOTOS: n.pop('img')
    if n.get('med'): n['med']=[m for m in n['med'] if m['u'] not in CHILD_PHOTOS and not (i in _kid_ids and m['k']=='photo')]
GALLERY[:]=[g for g in GALLERY if g['u'] not in CHILD_PHOTOS and g['i'] not in _kid_ids]
for k,v in list(SRC.items()):
    if v.get('u') in CHILD_PHOTOS: del SRC[k]; continue
    if v.get('l'):
        v['l']=[u for u in v['l'] if u not in CHILD_PHOTOS]
        if not v['l']: del v['l']
for n in N.values(): n['s']=[k for k in n['s'] if S.get(k,{}).get('url') not in CHILD_PHOTOS]
# children show by name and family relationship only
for i in _kid_ids:
    if i in N: N[i].update({'u13':1,'x':None,'no':[],'on':[],'cr':[],'ed':[],'nw':[],'s':[],'ev':[],'med':[],'b':None,'bt':'','bp':'','dp':'','pl':None,'ll':None,'dll':None,'dpl':None,'bll':None,'bpl':None,'bur':''})
# the deploy step deletes these files so they are not reachable by address either
(OUT / 'child_photos.txt').write_text(''.join(u + '\n' for u in sorted(u for u in CHILD_PHOTOS if _safe_local(u))), encoding='utf-8')
used={k for n in N.values() for k in n['s']}|{c['source'] for n in N.values() for c in n.get('cr',[]) if c.get('source') in SRC}|{e['source'] for n in N.values() for e in n.get('ed',[]) if e.get('source') in SRC}|{w['source'] for n in N.values() for w in n.get('nw',[]) if w.get('source') in SRC}
_BIRTHY=re.compile(r'\b(born|birth|bapti[sz]|b\. )',re.I)
_TRIM_SPLIT_RE=re.compile(r'((?<!\bb)\. |; )')
def _trim(s): return ''.join(_year_only(x) if _BIRTHY.search(x) else x for x in _TRIM_SPLIT_RE.split(s))
def _compile_date_scrub(dates):
    if not dates: return None
    parts=[]
    for d in sorted(dates):
        day,mon,yy=d.split()
        parts.append(rf'{day} {mon[:3]}[a-z]* {yy}')
    return re.compile(r'\b(?:'+'|'.join(parts)+r')\b')
_last_year=lambda m: m.group(0).rsplit(' ',1)[1]
# Collect those dates first, so copies in a relative's notes are trimmed too.
_DOB=re.compile(r'(?:\bborn|\bb\.|\bbapti[sz]ed)\s+(\d{1,2} '+_MON+r' (?:19|20)\d\d)',re.I)
_lvd={d for n in N.values() if n.get('lv') for x in n.get('no',[]) for d in _DOB.findall(x)}
_lvd_re=_compile_date_scrub(_lvd)
for n in N.values():
    no=n.get('no')
    if not no: continue
    if n.get('lv'): no=[_trim(x) for x in no]
    if _lvd_re: no=[_lvd_re.sub(_last_year,x) for x in no]
    n['no']=no
_dead={k for n in N.values() if not n.get('lv') for k in n.get('s',[])}|{c['source'] for n in N.values() if not n.get('lv') for c in n.get('cr',[]) if c.get('source') in SRC}|{e['source'] for n in N.values() if not n.get('lv') for e in n.get('ed',[]) if e.get('source') in SRC}|{w['source'] for n in N.values() if not n.get('lv') for w in n.get('nw',[]) if w.get('source') in SRC}
_more=set()
_lv_lfs=set()
_lv_eus={_ext_http(v.get('url')) for v in S.values() if v.get('shows_child') and _ext_http(v.get('url'))}
for k in used:
    if k in SRC and k not in _dead and k not in (RULES.get('living_record_literal_replacements') or {}):
        _lv_lfs.update(SRC[k].pop('l', []) or [])
        if _ext_http(SRC[k].get('u')): _lv_eus.add(_ext_http(SRC[k].get('u')))
        _more.update(_DOB.findall(SRC[k]['t']))
        SRC[k]['t']=state_only_text(_year_only(SRC[k]['t']))
# Optional dataset-specific living record title year-only scrubbing
for k in RULES.get('living_record_year_only_ids', []):
    if k in SRC: SRC[k]['t'] = _year_only(SRC[k]['t'])
for n in N.values():
    if n.get('cr'):
        n['cr']=[{k:v for k,v in c.items() if k!='source' or v in SRC} for c in n['cr']]
    if n.get('ed'):
        n['ed']=[{k:v for k,v in e.items() if k!='source' or v in SRC} for e in n['ed']]
    if n.get('nw'):
        n['nw']=[{k:v for k,v in w.items() if k!='source' or v in SRC} for w in n['nw']]
    if n.get('lv'):
        n['no']=[state_only_text(x) for x in n.get('no',[])]
        if n.get('cr'):
            n['cr']=[{**c,
                **({'role': state_only_text(_trim(c['role']))} if c.get('role') else {}),
                **({'org': state_only_text(_trim(c['org']))} if c.get('org') else {}),
                **({'place': state_only_place(safe_city(state_only_text(c['place'])))} if c.get('place') else {}),
                **({'summary': state_only_text(_trim(c['summary']))} if c.get('summary') else {}),
                'story': None} for c in n['cr']]
        if n.get('ed'):
            n['ed']=[{**e,
                **({'school': state_only_text(_trim(e['school']))} if e.get('school') else {}),
                **({'program': state_only_text(_trim(e['program']))} if e.get('program') else {}),
                **({'place': state_only_place(safe_city(state_only_text(e['place'])))} if e.get('place') else {}),
                **({'summary': state_only_text(_trim(e['summary']))} if e.get('summary') else {})} for e in n['ed']]
        if n.get('nw'):
            n['nw']=[{**w,
                **({'title': state_only_text(_trim(w['title']))} if w.get('title') else {}),
                **({'publication': state_only_text(_trim(w['publication']))} if w.get('publication') else {}),
                **({'summary': state_only_text(_trim(w['summary']))} if w.get('summary') else {})} for w in n['nw']]
LIVING_RECORDS = RULES.get('living_records', [])
LIVING_RECORD_LITERAL = RULES.get('living_record_literal_replacements', {})
for k in LIVING_RECORDS:
    if k not in SRC: continue
    if k in LIVING_RECORD_LITERAL:
        for old, new in LIVING_RECORD_LITERAL[k]:
            SRC[k]['t'] = SRC[k]['t'].replace(old, new)
        continue
    _lv_lfs.update(SRC[k].pop('l', []) or [])
    if _ext_http(SRC[k].get('u')): _lv_eus.add(_ext_http(SRC[k].get('u')))
    _more.update(_DOB.findall(SRC[k]['t']))
    SRC[k]['t'] = state_only_text(_year_only(SRC[k]['t']))
if _lv_lfs:
    GALLERY[:] = [g for g in GALLERY if g['u'] not in _lv_lfs]
    for n in N.values():
        if n.get('med'): n['med'] = [m for m in n['med'] if m['u'] not in _lv_lfs]
if _lv_eus:
    for g in GALLERY:
        if g.get('eu') in _lv_eus: g.pop('eu', None)
    for n in N.values():
        for m in n.get('med', []):
            if m.get('eu') in _lv_eus: m.pop('eu', None)
_more_re=_compile_date_scrub(_more)
if _more_re:
    for n in N.values():
        if n.get('no'): n['no'] = [_more_re.sub(_last_year, x) for x in n['no']]

_admin_name = SITE.get('admin_name') or 'the site administrator'
_admin_name_es = SITE.get('admin_name_es') or SITE.get('admin_name') or 'el administrador del sitio'
if (DATA / 'privacy.json').exists():
    PRIV = json.loads((DATA / 'privacy.json').read_text(encoding='utf-8'))
elif (DATA / 'api' / '_privacy.json').exists():
    PRIV = json.loads((DATA / 'api' / '_privacy.json').read_text(encoding='utf-8'))
else:
    _priv_raw = json.loads((ENGINE_ROOT / 'api' / '_privacy.default.json').read_text(encoding='utf-8'))
    PRIV = {
        k: _subst_admin(v, _admin_name_es if k == 'es' else _admin_name, es=(k == 'es'))
        for k, v in _priv_raw.items()
    }

_site_title = SITE.get('title') or 'Family Tree'
_site_title_es = SITE.get('title_es') or 'Árbol Familiar'
_WELCOME_DEFAULT = {
    'v': '1',
    'en': {
        'title': 'Welcome to {title}',
        'intro': "A private, growing archive of our family's photos, records, and stories across generations.",
        'items': [
            {'label': 'Make it personal', 'text': 'Open the As: menu to pick yourself and see how everyone connects—or switch languages.'},
            {'label': 'Tree, Map & Timeline', 'text': 'Tap anyone in Fan or Classic view, explore Places, or browse the Timeline.'},
            {'label': '✦ Ask the Tree', 'text': 'Tap Ask to chat with the AI historian about relatives, places, or records.'},
            {'label': 'Help grow it', 'text': 'Spot a fix or have photos to share? Reach out to {admin_name} anytime.'},
        ],
        'privacyNote': "Living people's birthdays and addresses are hidden; kids under 13 appear by name only.",
        'cta': 'Start exploring',
        'menuLabel': 'Welcome guide',
    },
    'es': {
        'title': 'Bienvenidos a {title_es}',
        'intro': 'Un archivo privado y en crecimiento con fotos, registros e historias de nuestra familia.',
        'items': [
            {'label': 'Hazlo personal', 'text': 'Abre el menú Como: para elegirte y ver cómo se conectan todos, o cambiar de idioma.'},
            {'label': 'Árbol, Mapa y Cronología', 'text': 'Toca a alguien en Abanico o Clásico, explora Lugares o recorre la Cronología.'},
            {'label': '✦ Preguntar al árbol', 'text': 'Toca Preguntar para chatear con el historiador con IA sobre familiares o registros.'},
            {'label': 'Ayuda a crecerlo', 'text': '¿Ves un error o tienes fotos para compartir? Avísale a {admin_name_es} cuando quieras.'},
        ],
        'privacyNote': 'Ocultamos fechas y direcciones de personas vivas; menores de 13 años solo muestran nombre.',
        'cta': 'Comenzar a explorar',
        'menuLabel': 'Guía de bienvenida',
    },
}
_welcome_cfg = SITE.get('welcome', True)
if _welcome_cfg is False or (isinstance(_welcome_cfg, dict) and _welcome_cfg.get('enabled') is False):
    WELCOME = None
else:
    _w_vars = {
        '{title}': _site_title,
        '{title_es}': _site_title_es,
        '{admin_name}': _admin_name,
        '{admin_name_es}': _admin_name_es,
    }
    _w = {
        'v': str((_welcome_cfg.get('version') if isinstance(_welcome_cfg, dict) else None) or _WELCOME_DEFAULT['v']),
        'en': dict(_WELCOME_DEFAULT['en']),
        'es': dict(_WELCOME_DEFAULT['es']),
    }
    if isinstance(_welcome_cfg, dict):
        for _lk in ('en', 'es'):
            if isinstance(_welcome_cfg.get(_lk), dict):
                _w[_lk].update(_welcome_cfg[_lk])
    WELCOME = _subst_vars(_w, _w_vars)

SITE_JS = {
    'title': _site_title,
    'titleEs': _site_title_es,
    'admin': _admin_name,
    'adminEs': _admin_name_es,
    'rootIds': SITE.get('root_ids') or [],
    'overviewSubEn': SITE.get('overview_subtitle_en') or "Explore {first}'s family history and records.",
    'overviewSubEs': SITE.get('overview_subtitle_es') or "Explora la historia familiar y los registros de {first}.",
    'defaultRegion': SITE.get('default_region') or 'World',
    'regions': SITE.get('map_regions') or {
        'NorthAmerica': [-130, -60, 14, 62],
        'SouthAmerica': [-82, -34, -56, 14],
        'Europe': [-11, 35, 35, 65],
        'MiddleEast': [26, 62, 12, 42],
        'Africa': [-20, 52, -36, 36],
        'Asia': [60, 148, -10, 56],
        'Oceania': [110, 180, -48, 0],
        'World': [-168, 180, -58, 84],
    },
    'regionLabels': SITE.get('map_region_labels') or {
        'NorthAmerica': ['North America', 'Norteamérica'],
        'SouthAmerica': ['South America', 'Sudamérica'],
        'Europe': ['Europe', 'Europa'],
        'MiddleEast': ['Middle East', 'Medio Oriente'],
        'Africa': ['Africa', 'África'],
        'Asia': ['Asia', 'Asia'],
        'Oceania': ['Oceania', 'Oceanía'],
        'World': ['World', 'Mundo'],
    },
    'extraCountries': RULES.get('country_patterns_by_code') or {},
    'broadPlaces': RULES.get('broad_places') or [],
    'placeContext': {},
    'extraRecordDomains': RULES.get('extra_record_domains') or [],
    'medTransEs': RULES.get('media_title_translations_es') or [],
}
_img_ext_re = re.compile(r'\.(?:jpe?g|png|webp)$', re.I)
def _thumb_rel(u):
    return 'thumbs/' + re.sub(r'\.[^.]+$', '.jpg', u)

_thumb_cands = set()
for _n in N.values():
    if _n.get('img'):
        _thumb_cands.add(_n['img'])
    for _m in _n.get('med', []):
        if _m.get('u'):
            _thumb_cands.add(_m['u'])
for _g in GALLERY:
    if _g.get('u'):
        _thumb_cands.add(_g['u'])
for _k in used:
    _s = SRC.get(_k) or {}
    if _s.get('u'):
        _thumb_cands.add(_s['u'])
    for _lf in _s.get('l', []):
        _thumb_cands.add(_lf)

TH = sorted(
    u for u in _thumb_cands
    if isinstance(u, str)
    and u not in CHILD_PHOTOS
    and 'private_archive' not in u.lower()
    and _img_ext_re.search(u)
    and _safe_local(u)
    and (DATA / _thumb_rel(u)).is_file()
)
def _compact_node(v):
    out = {'n': v['n'], 'g': v['g']}
    for k in ('dn', 'ns', 'fn', 'ln', 'ps', 'ord'):
        if k in v:
            out[k] = v[k]
    for k in ('lv', 'u13', 'b', 'd', 'bt', 'dt', 'bd', 'dd', 'bp', 'dp', 'pl', 'll', 'dll', 'dpl', 'bll', 'bpl', 'bur', 'pa', 'sp', 'sb', 'no', 'on', 'cr', 'ed', 'nw', 's', 'pub', 'ev', 'img', 'med', 'x'):
        val = v.get(k)
        if val:
            out[k] = val
    return out

def _compact_src(v):
    out = {'t': v['t']}
    if v.get('u'): out['u'] = v['u']
    if v.get('l'): out['l'] = v['l']
    return out

_compact_N = {k: _compact_node(v) for k, v in N.items()}
_compact_S = {k: _compact_src(v) for k, v in SRC.items() if k in used}

def _safe_local_asset(u):
    if not isinstance(u, str): return ''
    u = u.strip()
    if not u or '..' in u or not (u.startswith('documents/') or u.startswith('ancestry/media/')):
        return ''
    if u in CHILD_PHOTOS: return ''
    try:
        p = (DATA / u).resolve()
        if not str(p).startswith(str(DATA.resolve())) or not p.exists():
            return ''
    except Exception:
        return ''
    return u


def _place_context():
    """site_rules.json place_context, keeping a town's photo only when it is a safe local file."""
    out = {}
    for town, v in (RULES.get('place_context') or {}).items():
        if not isinstance(v, dict):
            continue
        v, ph = dict(v), v.get('photo')
        v.pop('photo', None)
        if isinstance(ph, dict) and _safe_local_asset(ph.get('url', '')):
            v['photo'] = {k: ph.get(k) or '' for k in ('url', 'caption', 'credit', 'source')}
        out[town] = v
    return out


SITE_JS['placeContext'] = _place_context()


def _crossing_note():
    """site_rules.json crossing_note: what an emigrant voyage was like, shown once in a reader's story."""
    v = RULES.get('crossing_note')
    if not isinstance(v, dict) or not v.get('en'):
        return None
    ph = v.get('photo')
    safe = isinstance(ph, dict) and _safe_local_asset(ph.get('url', ''))
    return {'en': v['en'], 'es': v.get('es') or v['en'],
            'photo': {k: ph.get(k) or '' for k in ('url', 'caption', 'credit', 'source')} if safe else None}


SITE_JS['crossingNote'] = _crossing_note()

ANNOTATIONS = {}
_ann_file = DATA / 'documents' / 'annotations.json'
if _ann_file.exists():
    try:
        _raw_ann = json.loads(_ann_file.read_text(encoding='utf-8'))
        if isinstance(_raw_ann, dict):
            for _u, _a in _raw_ann.items():
                _su = _safe_local_asset(_u)
                if not _su or not isinstance(_a, dict): continue
                _clean = {}
                for _k in ('title', 'date', 'archive', 'lang', 'summary', 'transcription', 'translation', 'notes'):
                    if _a.get(_k): _clean[_k] = _a[_k]
                if isinstance(_a.get('people'), list):
                    _ppl = [pid for pid in _a['people'] if pid in N and pid not in _kid_ids]
                    if _ppl: _clean['people'] = _ppl
                if isinstance(_a.get('callouts'), list):
                    _cs = []
                    for _c in _a['callouts']:
                        if not isinstance(_c, dict): continue
                        _cc = {k: v for k, v in _c.items() if k in ('id', 'label', 'detail', 'box') and v is not None}
                        if _c.get('person') in N and _c.get('person') not in _kid_ids:
                            _cc['person'] = _c['person']
                        if _cc.get('label'):
                            _cs.append(_cc)
                    if _cs: _clean['callouts'] = _cs
                if isinstance(_a.get('compare'), list):
                    _cmps = []
                    for _cm in _a['compare']:
                        if not isinstance(_cm, dict): continue
                        _cu = _safe_local_asset(_cm.get('url', ''))
                        if _cu and _cm.get('label'):
                            _cmps.append({'url': _cu, 'label': _cm['label']})
                    if _cmps: _clean['compare'] = _cmps
                if _clean:
                    ANNOTATIONS[_su] = _clean
    except Exception as _e:
        print(f'warning: skipping documents/annotations.json: {_e}', file=sys.stderr)

STORIES = None
_st_file = DATA / 'stories.json'
if _st_file.exists():
    try:
        _raw_st = json.loads(_st_file.read_text(encoding='utf-8'))
        if isinstance(_raw_st, dict):
            def _scrub_kid_links(txt):
                if not isinstance(txt, str) or not _kid_ids: return txt
                return re.sub(r'\[\[([^|\]]+)\|([^\]]+)\]\]', lambda m: m.group(2) if m.group(1) in _kid_ids else m.group(0), txt)
            _chs = []
            for _ch in _raw_st.get('chapters') or []:
                if not isinstance(_ch, dict) or not _ch.get('id'): continue
                _blks = []
                for _b in _ch.get('blocks') or []:
                    if not isinstance(_b, dict): continue
                    _bt = _b.get('type')
                    if _bt == 'p':
                        _blks.append({'type': 'p', 'en': _scrub_kid_links(_b.get('en', '')), 'es': _scrub_kid_links(_b.get('es', ''))})
                    elif _bt == 'crop':
                        _cu = _safe_local_asset(_b.get('url', ''))
                        if _cu and isinstance(_b.get('box'), list) and len(_b['box']) == 4:
                            _blks.append({'type': 'crop', 'url': _cu, 'box': _b['box'], 'caption': _b.get('caption') or {}})
                    elif _bt == 'scene':
                        _su = _safe_local_asset(_b.get('url', ''))
                        if _su:
                            _blks.append({'type': 'scene', 'url': _su, 'caption': _b.get('caption') or {}, 'credit': _b.get('credit', ''), 'source': _b.get('source', '')})
                    elif _bt == 'map' and isinstance(_b.get('points'), list) and len(_b['points']) >= 2:
                        _blks.append({'type': 'map', 'title': _b.get('title') or {}, 'points': _b['points']})
                    elif _bt == 'quote':
                        _blks.append({'type': 'quote', 'en': _scrub_kid_links(_b.get('en', '')), 'es': _scrub_kid_links(_b.get('es', '')), 'cite': _b.get('cite', '')})
                    elif _bt == 'scans' and isinstance(_b.get('items'), list):
                        _sit = []
                        for _it in _b['items']:
                            if not isinstance(_it, dict): continue
                            _su = _safe_local_asset(_it.get('u', ''))
                            if _su: _sit.append({'u': _su, 't': _it.get('t', ''), 'k': _it.get('k', 'doc')})
                        if _sit: _blks.append({'type': 'scans', 'items': _sit})
                _srcs = [sid for sid in (_ch.get('sources') or []) if sid in SRC]
                for sid in _srcs: used.add(sid)
                _bp = _ch.get('branch_person')
                _chs.append({
                    'id': _ch['id'], 'num': _ch.get('num', len(_chs) + 1), 'years': _ch.get('years', ''),
                    'title': _ch.get('title') or {}, 'subtitle': _ch.get('subtitle') or {},
                    'branch_person': _bp if (_bp in N and _bp not in _kid_ids) else None,
                    'map_region': _ch.get('map_region', ''), 'before': str(_ch.get('before') or ''),
                    'ask_prompt': _ch.get('ask_prompt') or {}, 'tree': bool(_ch.get('tree')),
                    'tree_roles': {pid: {'en': str(r.get('en') or ''), 'es': str(r.get('es') or '')}
                                   for pid, r in (_ch.get('tree_roles') or {}).items()
                                   if pid in N and pid not in _kid_ids and isinstance(r, dict)},
                    'blocks': _blks, 'sources': _srcs,
                })
            _tl = []
            for _ti in _raw_st.get('timeline') or []:
                if not isinstance(_ti, dict) or not _ti.get('year'): continue
                _item = {
                    'year': _ti['year'],
                    'title': _ti.get('title') or {},
                    'body': _ti.get('body') or {},
                    'people': [pid for pid in (_ti.get('people') or []) if pid in N and pid not in _kid_ids],
                    'chapter': _ti.get('chapter', ''),
                }
                _iu = _safe_local_asset(_ti.get('image', ''))
                if _iu: _item['image'] = _iu
                _tl.append(_item)
            if _chs or _tl:
                STORIES = {'title': _raw_st.get('title') or {}, 'subtitle': _raw_st.get('subtitle') or {}, 'chapters': _chs, 'timeline': _tl}
                _compact_S = {k: _compact_src(v) for k, v in SRC.items() if k in used}
    except Exception as _e:
        print(f'warning: skipping stories.json: {_e}', file=sys.stderr)

_payload = {'C': SITE_JS, 'P': PRIV, 'W': WELCOME, 'N': _compact_N, 'S': _compact_S, 'R': rings, 'B': admin1, 'G': GALLERY, 'TH': TH}
if ANNOTATIONS: _payload['A'] = ANNOTATIONS
if STORIES: _payload['ST'] = STORIES
data = _js_json(_payload)

H=r'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow">
<title>__TITLE__</title><style>
:root{color-scheme:light dark;--bg:#f8f7f2;--card:#fffefb;--ink:#1f211d;--mut:#6b6d65;--line:#1f211d1f;--ac:#2e4a46;--aci:#fff;--land:#fbfaf6;--sea:#e3ecea;
--c0:#e3d8c6;--c1:#cfe4cd;--c2:#ccdce8;--c3:#eccfce;--c4:#ddd5ea;--edge:#4b4a42;
--st-conf:#bfe2d0;--st-prob:#ebd7a7;--st-pub:#d7dbe2;--st-unp:#ecc5bc;
--co-us:#ccdce8;--co-it:#cfe4cd;--co-ch:#eccfce;--co-de:#e5d7b8;--co-nl:#f2d1b3;--co-fr:#d6d4ec;--co-pl:#ebd0dc;--co-gb:#c6e2df;--co-pt:#d9e2be;--co-ve:#f0dfb8;--co-at:#e6d4d8;--co-be:#e8dcb9;--co-unk:#e7e5de;
--md-photo:#f0c49b;--md-scan:#bfe2d0;--md-grave:#d9d4e6;--md-rec:#ccdce8;--md-tree:#e4e2db;
--cr-farming:#cfe4cd;--cr-craft:#e5d3b3;--cr-business:#ccdce8;--cr-military:#ecc5bc;--cr-education:#ddd2ec;--cr-healthcare:#bee3dc;--cr-stem:#c6d9ee;--cr-arts:#f2d1b3;--cr-other:#dcdad0;--cr-none:#efede6;
--serif:"Iowan Old Style","Palatino Linotype",Palatino,"Source Serif 4",Georgia,serif;
--ease-out:cubic-bezier(0.22,1,0.36,1);--ease-spring:cubic-bezier(0.34,1.35,0.64,1);--ease-in-out:cubic-bezier(0.4,0,0.2,1);
--dur-fast:150ms;--dur-med:260ms;--dur-slow:380ms}
@media(prefers-color-scheme:dark){:root{--bg:#141513;--card:#1e201d;--ink:#ecebe4;--mut:#a2a49b;--line:#ecebe426;--ac:#a9cfc6;--aci:#10201d;--land:#222420;--sea:#172022;
--c0:#4d4435;--c1:#304a33;--c2:#2e4355;--c3:#543535;--c4:#41385a;--edge:#d5d3c8;
--st-conf:#255343;--st-prob:#634d22;--st-pub:#2b313a;--st-unp:#613029;
--co-us:#2c455c;--co-it:#2d4d35;--co-ch:#5a3335;--co-de:#574829;--co-nl:#694225;--co-fr:#3d3a61;--co-pl:#5c3347;--co-gb:#264f4c;--co-pt:#43502b;--co-ve:#5e4e26;--co-at:#55353d;--co-be:#594b28;--co-unk:#272925;
--md-photo:#7c4a22;--md-scan:#255343;--md-grave:#443b57;--md-rec:#2c455c;--md-tree:#282a26;
--cr-farming:#2c4d35;--cr-craft:#594626;--cr-business:#2b445b;--cr-military:#5f332d;--cr-education:#443760;--cr-healthcare:#24524c;--cr-stem:#284160;--cr-arts:#694225;--cr-other:#3b3d37;--cr-none:#20221f}}
*{box-sizing:border-box}[hidden]{display:none!important}html,body{margin:0;height:100%;overflow:hidden;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
button,input,select{font:inherit;color:inherit}button{cursor:pointer;background:none;border:0;padding:0}a{color:var(--ac)}
:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.cell:focus,.hub:focus,.pin:focus{outline:none}
h1,h2,h3{font-family:var(--serif);font-weight:500;line-height:1.2;margin:0}
.pill{position:relative;background:color-mix(in srgb,var(--card) 92%,transparent);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border:1px solid var(--line);border-radius:999px;box-shadow:0 4px 20px #00000018;display:flex;align-items:center;gap:2px;padding:4px}
.pill .pill-bg{position:absolute;z-index:0;top:4px;left:0;height:calc(100% - 8px);border-radius:999px;background:var(--ac);pointer-events:none;transition:transform 280ms var(--ease-out),width 280ms var(--ease-out),opacity 180ms ease;will-change:transform,width;opacity:0}
.pill.no-anim .pill-bg{transition:none!important}
.pill button,.pill select{position:relative;z-index:1;border-radius:999px;padding:7px 13px;white-space:nowrap;background:none;border:0;min-height:36px;font-size:14px;display:inline-flex;align-items:center;gap:6px;transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.pill button:active{transform:scale(.96)}
.ico{width:15px;height:15px;flex-shrink:0}
.chev{display:inline-block;transition:transform 220ms var(--ease-out);line-height:1}
button[aria-expanded="true"] .chev{transform:rotate(180deg)}
.pill button:hover{background:color-mix(in srgb,var(--ink) 7%,transparent)}
.pill button.on{background:var(--ac);color:var(--aci)}
.pill.has-slider button.on,.pill.has-slider button.on:hover{background:transparent;color:var(--aci)}
header{position:fixed;z-index:6;top:max(12px,env(safe-area-inset-top));left:14px;right:14px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:10px;pointer-events:none}
header>*{pointer-events:auto}
header>.h-l{justify-self:start;min-width:0;max-width:100%}header>.h-r{justify-self:end;display:flex;align-items:center;gap:8px}
#mebtn{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;font-size:13.5px;min-width:0}
#melbl{overflow:hidden;text-overflow:ellipsis}
#mebtn img{width:20px;height:20px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:1px solid var(--line);flex-shrink:0}
#mepop{position:fixed;z-index:10;top:calc(max(12px,env(safe-area-inset-top)) + 52px);left:14px;width:min(320px,calc(100vw - 24px));background:color-mix(in srgb,var(--card) 96%,transparent);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid var(--line);border-radius:18px;box-shadow:0 12px 40px #00000033;padding:12px 14px;display:grid;gap:8px;opacity:0;visibility:hidden;pointer-events:none;transform-origin:top left;transform:translateY(-8px) scale(.97);transition:opacity 180ms var(--ease-out),transform 220ms var(--ease-out),visibility 0s linear 220ms}
#mepop.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateY(0) scale(1);transition:opacity 200ms var(--ease-out),transform 240ms var(--ease-out),visibility 0s}
#mehits{display:grid;gap:3px;max-height:220px;overflow:auto}
#mehits button:active{transform:scale(.985)}
#home{font:italic 500 18px var(--serif);padding:5px 12px}
nav{justify-self:center}
.view{position:fixed;inset:0;display:none}body:has(.scroll.on) main::before{content:"";position:fixed;z-index:4;left:0;right:0;top:0;height:74px;background:linear-gradient(var(--bg) 60%,transparent);pointer-events:none}.view.on{display:block;animation:stageIn 220ms var(--ease-out) both}.view.scroll.on{animation:viewIn 240ms var(--ease-out) both}
.scroll{overflow:auto;padding:82px 16px 120px}.col{max-width:760px;margin:0 auto}
.stage{width:100%;height:100%;display:block;touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none}
.stage.panning{cursor:grabbing}
.stage-cv{position:absolute;inset:0;width:100%;height:100%;display:block;touch-action:none;cursor:grab;user-select:none;-webkit-user-select:none;transform-origin:0 0;will-change:transform}
.stage-cv.panning{cursor:grabbing}
.stage-cv.hover{cursor:pointer}
#v-tree{overflow:hidden}
#fan,#map{position:absolute;inset:0;pointer-events:none;background:none}
#tree-tip{position:fixed;z-index:9;pointer-events:none;background:color-mix(in srgb,var(--card) 96%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border:1px solid var(--line);border-radius:10px;padding:5px 10px;font-size:12.5px;color:var(--ink);box-shadow:0 6px 20px #00000024;max-width:300px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;opacity:0;transform:translate(-50%,calc(-100% - 10px));transition:opacity 110ms ease}
#tree-tip.on{opacity:1}
.dock{position:fixed;z-index:5;left:50%;transform:translateX(-50%);bottom:max(14px,env(safe-area-inset-bottom));display:flex;align-items:center;gap:8px;max-width:calc(100vw - 28px)}
.zoombar{position:fixed;z-index:5;right:14px;bottom:max(14px,env(safe-area-inset-bottom))}
.tools{position:fixed;z-index:5;left:50%;transform:translateX(-50%);bottom:max(14px,env(safe-area-inset-bottom));display:flex;flex-wrap:wrap;justify-content:center;gap:8px;max-width:calc(100vw - 28px)}
.legend{position:fixed;z-index:4;left:14px;bottom:max(14px,env(safe-area-inset-bottom));font-size:12.5px;color:var(--ink);display:grid;gap:5px;pointer-events:none;background:color-mix(in srgb,var(--card) 92%,transparent);backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);border:1px solid var(--line);border-radius:14px;padding:9px 13px;box-shadow:0 4px 16px #00000018;transition:opacity 200ms ease}
#v-tree .legend{z-index:6;pointer-events:auto;gap:6px}
.legend .leg-items{display:grid;gap:5px}
.legend .leg-items.leg-swap{animation:legendIn 220ms var(--ease-out) both}
#v-places .legend{bottom:max(14px,env(safe-area-inset-bottom));top:auto;max-width:300px;color:var(--mut)}
.leg-hd{position:relative;margin:-2px -4px 1px}
.leg-btn{width:100%;display:flex;align-items:center;gap:6px;padding:4px 8px;border-radius:9px;border:1px solid transparent;background:color-mix(in srgb,var(--bg) 55%,transparent);color:var(--ink);font-size:12px;font-weight:600;text-align:left;cursor:pointer;transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease}
.leg-btn:hover,.leg-btn[aria-expanded="true"]{background:var(--bg);border-color:var(--line)}
.leg-btn .leg-k{font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
.leg-btn .leg-v{color:var(--ink);white-space:nowrap}
.leg-btn .chev{margin-left:auto;font-size:11px;color:var(--mut)}
.leg-menu{position:absolute;left:0;bottom:calc(100% + 8px);min-width:196px;background:color-mix(in srgb,var(--card) 97%,transparent);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid var(--line);border-radius:14px;box-shadow:0 12px 36px #00000033;padding:5px;display:grid;gap:2px;opacity:0;visibility:hidden;pointer-events:none;transform-origin:bottom left;transform:translateY(6px) scale(.97);transition:opacity 160ms var(--ease-out),transform 200ms var(--ease-out),visibility 0s linear 200ms}
.leg-menu.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateY(0) scale(1);transition:opacity 180ms var(--ease-out),transform 220ms var(--ease-out),visibility 0s}
.leg-menu button{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;padding:7px 10px;border-radius:9px;border:0;background:transparent;color:var(--ink);font-size:13px;text-align:left;white-space:nowrap;cursor:pointer;transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease}
.leg-menu button:hover{background:color-mix(in srgb,var(--ac) 12%,transparent)}
.leg-menu button.on{background:color-mix(in srgb,var(--ac) 16%,transparent);color:var(--ac);font-weight:600}
.leg-menu .leg-chk{font-size:12px;opacity:0}.leg-menu button.on .leg-chk{opacity:1}
.legend .leg-h{font-size:10.5px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin-bottom:1px}
.legend .leg-tip{font-size:11px;color:var(--mut);margin-top:2px;padding-top:5px;border-top:1px solid var(--line)}
.legend .leg-items span{display:flex;align-items:center;gap:8px}
.legend .leg-items button.leg-f{display:flex;align-items:center;gap:7px;width:calc(100% + 12px);padding:3px 6px;margin:-2px -6px;border-radius:8px;border:1px solid transparent;text-align:left;font-size:12.5px;white-space:nowrap;color:var(--ink);transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease,opacity var(--dur-fast) ease}
.legend .leg-items button.leg-f:hover{background:color-mix(in srgb,var(--ac) 11%,transparent)}
.legend .leg-items button.leg-f.on{background:color-mix(in srgb,var(--ac) 16%,transparent);border-color:color-mix(in srgb,var(--ac) 45%,transparent);font-weight:600}
.legend .leg-items button.leg-f.dim{opacity:.46}
.legend .leg-items .leg-cnt{margin-left:auto;padding-left:8px;font-size:11px;color:var(--mut);font-variant-numeric:tabular-nums}
.legend .leg-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:2px;padding-top:5px;border-top:1px solid var(--line);font-size:11.5px}
.legend .leg-foot button{color:var(--ac);font-weight:600;padding:2px 4px;border-radius:6px}
.legend .leg-foot button:hover{background:color-mix(in srgb,var(--ac) 12%,transparent)}
.cr-top{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px}
.cr-era-box{background:color-mix(in srgb,var(--bg) 72%,var(--card));border:1px solid var(--line);border-radius:14px;padding:10px 12px;margin:0 0 12px;display:grid;gap:7px}
.cr-era-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}
.cr-era-row{display:grid;grid-template-columns:86px 1fr 26px;align-items:center;gap:8px;width:100%;padding:3px 5px;margin:0 -5px;border-radius:8px;border:1px solid transparent;text-align:left;transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease,opacity var(--dur-fast) ease}
.cr-era-row:hover{background:color-mix(in srgb,var(--ac) 8%,transparent)}
.cr-era-row.on{background:color-mix(in srgb,var(--ac) 13%,transparent);border-color:color-mix(in srgb,var(--ac) 40%,transparent)}
.cr-era-row.dim{opacity:.42}
.cr-era-lbl{font-size:12px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cr-era-bar{display:flex;height:12px;border-radius:999px;overflow:hidden;background:color-mix(in srgb,var(--ink) 7%,transparent);gap:1px}
.cr-era-seg{height:100%;min-width:4px;transition:width 240ms var(--ease-out)}
.cr-era-n{font-size:11.5px;color:var(--mut);text-align:right;font-variant-numeric:tabular-nums}
.cr-chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}
.cr-chip{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg);font-size:12.5px;color:var(--ink);transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease,color var(--dur-fast) ease}
.cr-chip:hover{border-color:var(--ac)}
.cr-chip.on{background:var(--ac);border-color:var(--ac);color:var(--aci);font-weight:600}
.cr-chip.on .cr-cnt{color:var(--aci);opacity:.85}
.cr-cnt{font-size:11.5px;color:var(--mut);font-variant-numeric:tabular-nums}
.cr-dot{display:inline-block;width:9px;height:9px;border-radius:50%;border:1px solid color-mix(in srgb,var(--edge) 35%,transparent);flex-shrink:0}
@media(prefers-color-scheme:dark){.cr-dot,.cr-era-seg{filter:brightness(1.2) saturate(1.15)}}
.cr-ctrl{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 0 10px;flex-wrap:wrap}
.cr-seg{display:inline-flex;background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:2px;gap:2px}
.cr-seg button{padding:4px 10px;border-radius:999px;font-size:12px;color:var(--mut);transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease}
.cr-seg button.on{background:var(--ac);color:var(--aci);font-weight:600}
.cr-grp-h{display:flex;align-items:center;gap:7px;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);margin:14px 0 6px;padding-bottom:4px;border-bottom:1px solid var(--line)}
.cr-card{display:grid;gap:7px;width:100%;text-align:left;padding:10px 12px;margin:0 0 8px;border-radius:14px;border:1px solid var(--line);background:var(--bg);transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.cr-card:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 5%,var(--bg))}
.cr-card:active{transform:scale(.99)}
.cr-card-hd{display:flex;align-items:center;gap:10px;min-width:0}
.cr-card-nm{font-weight:600;font-size:14.5px;line-height:1.25;color:var(--ink)}
.cr-card-sub{font-size:12px;color:var(--mut);line-height:1.3;margin-top:1px}
.cr-pills{display:flex;flex-wrap:wrap;gap:5px;padding-left:44px}
.cr-pill{display:inline-flex;align-items:center;gap:6px;padding:4px 9px;border-radius:9px;background:var(--card);border:1px solid var(--line);font-size:12.5px;line-height:1.3;color:var(--ink);max-width:100%}
.cr-pill-role{font-weight:500}
.cr-pill-meta{color:var(--mut);font-size:11.5px}
.leg-sw{display:inline-block;width:14px;height:14px;border-radius:4px;border:1px solid color-mix(in srgb,var(--edge) 38%,transparent);flex-shrink:0}
@media(prefers-color-scheme:dark){.leg-sw{filter:brightness(1.22) saturate(1.15)}}
#opts,#mapopts{position:fixed;z-index:7;left:50%;bottom:calc(max(14px,env(safe-area-inset-bottom)) + 54px);width:min(416px,calc(100vw - 24px));background:color-mix(in srgb,var(--card) 96%,transparent);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid var(--line);border-radius:18px;box-shadow:0 12px 40px #00000033;padding:14px 16px;display:grid;gap:12px;opacity:0;visibility:hidden;pointer-events:none;transform-origin:bottom center;transform:translateX(-50%) translateY(10px) scale(.97);transition:opacity 180ms var(--ease-out),transform 220ms var(--ease-out),visibility 0s linear 220ms}
#opts.on,#mapopts.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateX(-50%) translateY(0) scale(1);transition:opacity 200ms var(--ease-out),transform 250ms var(--ease-out),visibility 0s}
.og{display:grid;gap:6px}
#priv,#welcome{position:fixed;inset:0;z-index:80;display:grid;place-items:center;padding:16px;background:#0008;opacity:0;visibility:hidden;pointer-events:none;backdrop-filter:blur(0px);-webkit-backdrop-filter:blur(0px);transition:opacity 180ms ease,backdrop-filter 220ms ease,visibility 0s linear 200ms}#priv.on,#welcome.on{opacity:1;visibility:visible;pointer-events:auto;backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px);transition:opacity 200ms ease,backdrop-filter 240ms ease,visibility 0s}
#priv-box,#welcome-box{width:min(560px,100%);max-height:88vh;overflow:auto;background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:20px;padding:20px 22px;overscroll-behavior:contain;box-shadow:0 20px 60px #00000044;transform:translateY(10px) scale(.97);opacity:0;transition:transform 240ms var(--ease-out),opacity 180ms ease}
#priv.on #priv-box,#welcome.on #welcome-box{transform:translateY(0) scale(1);opacity:1}
#priv-box h2{font-size:22px;margin:0}#priv-box h3{font:500 16.5px var(--serif);margin:16px 0 4px}#priv-box ul{margin:0;padding-left:18px}#priv-box li{margin:4px 0;font-size:14px;line-height:1.5}
#welcome-box{width:min(480px,100%);padding:16px 18px}
#welcome-box .w-hd{display:flex;justify-content:space-between;align-items:center;gap:8px}
#welcome-box h2{font-size:19px;line-height:1.2;margin:0}
#welcome-box .w-ctl{display:flex;align-items:center;gap:6px;flex-shrink:0}
#welcome-box .w-lang{display:inline-flex;border:1px solid var(--line);border-radius:999px;padding:2px;background:var(--bg);gap:2px}
#welcome-box .w-lang button{border:0;border-radius:999px;padding:2px 7px;font-size:11.5px;background:transparent;color:var(--mut)}
#welcome-box .w-lang button.on{background:var(--ac);color:var(--aci)}
#welcome-box .w-intro{margin:8px 0 10px;font-size:13.5px;line-height:1.4;color:var(--mut)}
#welcome-box .w-list{margin:0;padding:0;list-style:none;display:grid;gap:7px}
#welcome-box .w-list li{font-size:13px;line-height:1.38;padding:7px 10px;border-radius:11px;background:var(--bg);border:1px solid var(--line)}
#welcome-box .w-list strong{color:var(--ink);font-weight:600}
#welcome-box .w-priv{margin:10px 0 12px;font-size:12px;line-height:1.38;color:var(--mut)}
#welcome-box .w-priv button{color:var(--ac);text-decoration:underline;text-underline-offset:2px;font-size:12px;padding:0;margin-left:4px}
#welcome-box .w-cta{width:100%;padding:10px 16px;border-radius:12px;background:var(--ac);color:var(--aci);font-size:14px;font-weight:500;text-align:center;transition:opacity 140ms ease,transform 120ms var(--ease-out)}
#welcome-box .w-cta:hover{opacity:.92}#welcome-box .w-cta:active{transform:scale(.98)}
.priv-ft{margin:28px 0 0;text-align:center}
.priv-link{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border:none;border-radius:999px;background:transparent;color:var(--mut);font-size:13px;transition:color var(--dur-fast) ease,background-color var(--dur-fast) ease}
.priv-link:hover{color:var(--ink);background:color-mix(in srgb,var(--ink) 6%,transparent)}
.priv-link .ico{width:14px;height:14px;flex-shrink:0}
.me-sep{border-top:1px solid var(--line);padding-top:6px;margin-top:2px}
.me-row{display:flex;align-items:center;gap:8px;width:calc(100% + 12px);margin:0 -6px;padding:7px 6px;border:none;border-radius:10px;background:transparent;color:var(--ink);font-size:13.5px;text-align:left;transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.me-row:hover{background:color-mix(in srgb,var(--ink) 7%,transparent)}
.me-row:active{transform:scale(.988)}
.me-row .ico{width:15px;height:15px;color:var(--mut);flex-shrink:0;transition:color var(--dur-fast) ease}
.me-row:hover .ico{color:var(--ac)}
.me-row .me-chev{margin-left:auto;color:var(--mut);font-size:15px;line-height:1;transition:transform 180ms var(--ease-out),color var(--dur-fast) ease}
.me-row:hover .me-chev{color:var(--ink);transform:translateX(2px)}
.og-l{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
.seg-row{display:flex;flex-wrap:nowrap;gap:5px}
.seg-row.wrap{flex-wrap:wrap}
.seg-row button{border:1px solid var(--line);border-radius:999px;padding:6px 10px;font-size:12.5px;white-space:nowrap;background:var(--bg);color:var(--ink);transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease,border-color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.seg-row button:hover{border-color:var(--edge)}
.seg-row button:active{transform:scale(.95)}
.seg-row button.on{background:var(--ac);color:var(--aci);border-color:var(--ac)}
#optbtn,#moptbtn{display:flex;align-items:center;gap:6px;padding:7px 14px}#optbtn .dot,#moptbtn .dot{width:7px;height:7px;border-radius:50%;background:var(--ac);transition:opacity 200ms ease,transform 220ms var(--ease-spring)}
#moptbtn .dot{opacity:.35;transform:scale(.85)}#moptbtn.active .dot{opacity:1;transform:scale(1.1)}
.og-h{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.og-val{font-size:12px;color:var(--ink);font-variant-numeric:tabular-nums}
.gspark{display:flex;align-items:flex-end;gap:2px;height:28px;padding:2px 0}.gspark i{flex:1;min-width:2px;border-radius:2px 2px 0 0;background:var(--line);transition:background .16s ease,height 240ms var(--ease-out)}
.gspark i.on{background:var(--ac)}
#genslider{width:100%;accent-color:var(--ac);cursor:pointer;margin:2px 0 0}
.drange{position:relative;height:24px;display:flex;align-items:center}
.dr-track{position:absolute;left:0;right:0;height:5px;border-radius:999px;background:var(--line)}
.dr-fill{position:absolute;height:5px;border-radius:999px;background:var(--ac)}
.drange input[type=range]{position:absolute;left:0;top:0;width:100%;height:100%;margin:0;-webkit-appearance:none;appearance:none;background:none;pointer-events:none}
.drange input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;pointer-events:auto;width:16px;height:16px;border-radius:50%;background:var(--ac);border:2px solid var(--card);box-shadow:0 1px 4px #0005;cursor:grab}
.drange input[type=range]::-moz-range-thumb{pointer-events:auto;width:16px;height:16px;border-radius:50%;background:var(--ac);border:2px solid var(--card);box-shadow:0 1px 4px #0005;cursor:grab}
.gscale{display:flex;justify-content:space-between;font-size:11px;color:var(--mut)}
.cell{cursor:pointer}.cell path{stroke:var(--edge);stroke-width:.75;stroke-opacity:.42;transition:fill 280ms var(--ease-in-out),stroke 180ms ease,stroke-width 180ms ease,stroke-opacity 180ms ease,filter 180ms ease}
.cell text{fill:var(--ink);font-family:var(--serif);pointer-events:none;text-anchor:middle}.cell text .y{fill:var(--mut);font-family:system-ui,sans-serif;font-size:.72em}
.cell.gap{cursor:pointer}.cell.gap path,.cell.gap rect{fill:color-mix(in srgb,var(--st-prob) 16%,transparent);stroke:var(--st-prob);stroke-dasharray:4 4;stroke-opacity:.85;stroke-width:1.2}.cell.gap:hover path,.cell.gap:hover rect{stroke-opacity:1;fill:color-mix(in srgb,var(--st-prob) 28%,transparent)}.cell.gap text{fill:var(--mut);font-style:italic}
.cell:not(.gap):hover path,.cell:not(.gap):hover rect{filter:brightness(1.04)}
@media(prefers-color-scheme:dark){.cell:not(.gap):hover path,.cell:not(.gap):hover rect{filter:brightness(1.14)}}
.cell:hover path,.cell.sel path,.cell:hover rect,.cell.sel rect{stroke-opacity:1;stroke-width:2.2}.cell.sel path,.cell.sel rect{stroke:var(--ac);stroke-width:3.5;filter:drop-shadow(0 0 8px color-mix(in srgb,var(--ac) 36%,transparent))}
.cell rect{stroke:var(--edge);stroke-width:1;stroke-opacity:.42;vector-effect:non-scaling-stroke;transition:fill 280ms var(--ease-in-out),stroke 180ms ease,stroke-width 180ms ease,stroke-opacity 180ms ease,filter 180ms ease}
.cell.gap rect{fill:none;stroke-dasharray:3 5;stroke-opacity:.35}
.edge{fill:none;stroke:var(--edge);stroke-width:1.3;stroke-opacity:.42;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.edge.spouse{stroke:var(--ac);stroke-width:2;stroke-opacity:.75}
.edge.desc{stroke:var(--ac);stroke-width:1.5;stroke-opacity:.72}
.edge.fam{stroke:var(--ac);stroke-width:1.25;stroke-dasharray:4 3;stroke-opacity:.68}
.famgrp{fill:color-mix(in srgb,var(--ac) 7%,var(--bg));stroke:var(--ac);stroke-width:1.1;stroke-opacity:.35;stroke-dasharray:4 4;vector-effect:non-scaling-stroke;filter:drop-shadow(0 6px 18px #00000022)}
.famhdr{fill:var(--mut);font:600 10px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.06em;pointer-events:none}
.fambtn{cursor:pointer}.fambtn rect{fill:var(--card);stroke:var(--ac);stroke-width:1.1;stroke-opacity:.7;vector-effect:non-scaling-stroke;transform-box:fill-box;transform-origin:center;transition:fill 160ms ease,stroke 160ms ease,transform 180ms var(--ease-spring)}
.fambtn:hover rect{transform:scale(1.06)}.fambtn:active rect{transform:scale(.95)}
.fambtn text{fill:var(--ink);font:600 10.5px system-ui,sans-serif;text-anchor:middle;dominant-baseline:central;pointer-events:none}
.fambtn.open rect{fill:var(--ac);stroke:var(--ac)}.fambtn.open text{fill:var(--aci)}
.pin.frontier circle{fill:#c9833a}
.genlbl{fill:var(--mut);font:600 11px system-ui,sans-serif;text-transform:uppercase;letter-spacing:.06em;text-anchor:middle;pointer-events:none;opacity:.75}
.pcard text{text-anchor:start}.pcard .pn{fill:var(--ink);font-family:var(--serif);font-size:13.5px;font-weight:500}.pcard .pm{fill:var(--mut);font-family:system-ui,sans-serif;font-size:11px}
.pcard:hover rect{filter:drop-shadow(0 4px 12px #0000001e)}
.expbtn{cursor:pointer}.expbtn rect{fill:var(--card);stroke:var(--edge);stroke-width:1.1;stroke-opacity:.65;vector-effect:non-scaling-stroke;transform-box:fill-box;transform-origin:center;transition:fill 160ms ease,stroke 160ms ease,stroke-width 160ms ease,transform 180ms var(--ease-spring)}
.expbtn text{fill:var(--ink);font:600 10.5px system-ui,sans-serif;text-anchor:middle;dominant-baseline:central;pointer-events:none;transition:fill 160ms ease}
.expbtn.closed rect{fill:var(--ac);stroke:var(--ac);stroke-opacity:1;filter:drop-shadow(0 2px 5px #0000001e)}.expbtn.closed text{fill:var(--aci)}
.expbtn.desc.closed rect{fill:color-mix(in srgb,var(--ac) 13%,var(--card));stroke:var(--ac);stroke-width:1.25;stroke-opacity:.88;filter:none}.expbtn.desc.closed text{fill:var(--ac)}
.expbtn.desc.closed:hover rect{fill:var(--ac);stroke-opacity:1}.expbtn.desc.closed:hover text{fill:var(--aci)}
.expbtn.desc:not(.closed) rect{fill:var(--ac);stroke:var(--ac);stroke-opacity:1}.expbtn.desc:not(.closed) text{fill:var(--aci)}
.expbtn:hover rect{stroke:var(--ac);stroke-opacity:1;stroke-width:1.8;transform:scale(1.1)}
.expbtn:active rect{transform:scale(.94)}
.hub{cursor:pointer}.hub circle{fill:var(--card);stroke:var(--line);vector-effect:non-scaling-stroke;transform-box:fill-box;transform-origin:center;transition:stroke 200ms ease,stroke-width 200ms ease,transform 220ms var(--ease-spring),filter 200ms ease}.hub:hover circle{stroke:var(--ac);stroke-width:2;transform:scale(1.04);filter:drop-shadow(0 4px 14px #00000018)}.hub text{text-anchor:middle;fill:var(--ink);font:500 15px var(--serif);pointer-events:none}
.fan-anim .cell{opacity:0;animation:fanCellIn 260ms var(--ease-out) both;animation-delay:var(--d,0ms)}
.tree-anim .pcard,.tree-anim .edge,.tree-anim .expbtn,.tree-anim .fambtn{opacity:0;animation:fanCellIn 220ms var(--ease-out) both;animation-delay:var(--d,0ms)}
.node-new{opacity:0;animation:fanCellIn 240ms var(--ease-out) both}
.line{display:inline-block;width:26px;border-top:2px solid var(--edge)}.line.probable{border-top-style:dashed}.line.unproven{border-top:3px dotted #b4572f}.line.public{border-top:2px dotted var(--mut)}
.tag{display:inline-block;font-size:11.5px;border:1px solid var(--edge);border-radius:999px;padding:0 8px;white-space:nowrap}
.tag.probable{border-style:dashed}.tag.inferred{border-style:dashed;color:var(--mut);font-size:10.5px;padding:0 6px}.tag.unproven{border:1.5px dotted #b4572f;color:#b4572f}.tag.public{border-style:dotted;color:var(--mut)}
.life-top .tag{margin-left:6px;vertical-align:middle}
#panel{position:fixed;z-index:9;top:calc(max(12px,env(safe-area-inset-top)) + 54px);right:10px;bottom:10px;width:min(500px,calc(100vw - 20px));background:var(--card);border:1px solid var(--line);border-radius:22px;box-shadow:0 8px 40px #0000002b;overflow-y:auto;overflow-x:hidden;scrollbar-gutter:stable;padding:0 22px 28px;display:block;overscroll-behavior:contain;overflow-wrap:anywhere;opacity:0;visibility:hidden;pointer-events:none;transform:translateX(calc(100% + 24px));transition:transform 300ms var(--ease-out),opacity 200ms var(--ease-out),right 280ms var(--ease-out),width 280ms var(--ease-out),visibility 0s linear 300ms;will-change:transform,opacity}
body.ask-open #panel{right:522px;width:min(460px,calc(100vw - 542px))}
#panel.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateX(0);transition:transform 320ms var(--ease-out),opacity 220ms var(--ease-out),right 280ms var(--ease-out),width 280ms var(--ease-out),visibility 0s}
.panel-inner{animation:panelBodyIn 220ms var(--ease-out) both}
#panel h2{font-size:27px}#panel h3{font-size:18px;margin:22px 0 6px}
.bar{display:flex;align-items:center;gap:8px;position:sticky;top:0;height:58px;background:var(--card);margin:0 -22px 6px;padding:10px 14px;z-index:3}
.bar.stuck:not(:has(~ .ptabs)){box-shadow:inset 0 -1px 0 var(--line)}
.bar-t{flex:1;min-width:0;text-align:left;padding:0 2px;opacity:0;transform:translateY(4px);pointer-events:none;transition:opacity 180ms var(--ease-out),transform 180ms var(--ease-out)}
.bar.stuck .bar-t{opacity:1;transform:none;pointer-events:auto}
.bar-t:hover .bar-n{color:var(--ac)}
.bar-n{display:block;font:500 17px/1.2 var(--serif);color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:color var(--dur-fast) ease}
.bar-s{display:block;font-size:11.5px;line-height:1.2;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ib{width:38px;height:38px;flex-shrink:0;border:1px solid var(--line);border-radius:50%;background:var(--card);transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease,transform 120ms var(--ease-out),color var(--dur-fast) ease}
.ib:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ink) 6%,var(--card))}
.ib:active{transform:scale(.92)}
.ib.cp{display:inline-flex;align-items:center;justify-content:center;gap:5px}.ib.cp.done{width:auto;border-radius:999px;padding:0 13px;font-size:13px;background:var(--ac);color:var(--aci);border-color:var(--ac)}
.asme{display:block;padding:6px 0 0;font-size:13px;color:var(--ac);text-align:left;text-decoration:underline;text-underline-offset:3px;transition:opacity var(--dur-fast) ease}.asme:hover{opacity:.78}
.act{border:1px solid var(--line);border-radius:999px;padding:8px 16px;transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease,border-color var(--dur-fast) ease,transform 120ms var(--ease-out)}.act:hover{border-color:var(--ac)}.act:active{transform:scale(.96)}.act.on{background:var(--ac);color:var(--aci);border-color:var(--ac)}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}.mut{color:var(--mut)}.sm{font-size:13px}
.row.acts{flex-wrap:wrap;gap:5px}.row.acts .act{flex:none;white-space:nowrap;padding:5px 10px;font-size:12.5px}
.per:active{transform:scale(.988)}
.step{margin-left:14px;border-left:2px solid var(--edge);padding:3px 0 3px 12px}.step.probable{border-left-style:dashed}.step.unproven{border-left:3px dotted #b4572f}.step.public{border-left:2px dotted var(--mut)}
.find-bar{padding:12px 16px 6px}
#q,#rq{width:100%;border:1px solid var(--line);border-radius:12px;background:var(--bg);padding:11px 14px;font-size:16px;transition:border-color var(--dur-fast) ease}#q:focus,#rq:focus{border-color:var(--ac)}#hits{flex:1;overflow:auto;padding:4px 16px 16px;overscroll-behavior:contain}
.seg{display:flex;justify-content:center;align-items:center;flex-wrap:wrap;gap:8px;margin:0 0 14px}
#tlscrub{position:fixed;z-index:5;right:12px;top:86px;bottom:26px;width:54px;touch-action:none;user-select:none;-webkit-user-select:none;cursor:ns-resize;opacity:0;pointer-events:none;transition:opacity 180ms ease}
#tlscrub.ready.on{opacity:1;pointer-events:auto}
body:has(#panel.on) #tlscrub,body.ask-open #tlscrub{opacity:0!important;pointer-events:none!important}
#tlscrub .ts-rail{position:absolute;right:5px;top:0;bottom:0;width:3px;border-radius:999px;background:var(--line);transition:width 150ms ease,background-color 150ms ease}
#tlscrub:hover .ts-rail,#tlscrub.drag .ts-rail{width:5px;right:4px;background:color-mix(in srgb,var(--ac) 28%,var(--line))}
#ts-ticks{position:absolute;inset:0;pointer-events:none}
#ts-ticks span{position:absolute;right:14px;transform:translateY(-50%);font:600 10.5px system-ui,sans-serif;color:var(--mut);letter-spacing:.01em;font-variant-numeric:tabular-nums;padding:1px 5px;border-radius:999px;background:color-mix(in srgb,var(--bg) 82%,transparent);transition:color 140ms ease,opacity 140ms ease}
#tlscrub:hover #ts-ticks span,#tlscrub.drag #ts-ticks span{color:var(--ink)}
#ts-thumb{position:absolute;right:3px;top:0;width:7px;height:28px;border-radius:999px;background:var(--ac);transform:translateY(-50%);box-shadow:0 2px 8px #00000033;pointer-events:none;transition:width 140ms ease,height 140ms ease}
#tlscrub:hover #ts-thumb,#tlscrub.drag #ts-thumb{width:10px;right:1.5px;height:34px}
#ts-tip{position:absolute;right:60px;top:0;transform:translateY(-50%) scale(.92);background:var(--ac);color:var(--aci);font:600 13.5px var(--serif);padding:5px 12px;border-radius:999px;white-space:nowrap;box-shadow:0 6px 20px #00000038;pointer-events:none;opacity:0;transition:opacity 140ms ease,transform 140ms var(--ease-out);font-variant-numeric:tabular-nums}
#tlscrub.showtip #ts-tip,#tlscrub.drag #ts-tip{opacity:1;transform:translateY(-50%) scale(1)}
.ev{display:grid;grid-template-columns:76px 1fr;gap:12px;border-radius:10px;transition:background-color 200ms ease}.ev.flash{animation:jumpFlash 1.2s var(--ease-out)}.ev .yr{font:26px var(--serif);color:var(--mut);text-align:right;padding-top:2px}
.ev .body{border-left:1px solid var(--line);padding:0 0 22px 16px}
.hist{display:flex;align-items:flex-end;gap:3px;height:120px;margin:4px 0 24px}.hist button{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:flex-end;height:100%;font-size:10.5px;color:var(--mut);transition:color var(--dur-fast) ease}
.hist button:hover{color:var(--ink)}
.hist i{display:block;background:var(--ac);opacity:.72;border-radius:3px 3px 0 0;margin:2px 0;transform-origin:bottom;animation:barGrow 420ms var(--ease-out) both;animation-delay:var(--d,0ms);transition:opacity var(--dur-fast) ease,transform 180ms var(--ease-out)}
.hist button:hover i{opacity:1;transform:scaleY(1.06)}
.rec{border:1px solid var(--line);background:var(--card);border-radius:14px;padding:12px 14px;margin:8px 0;overflow-wrap:anywhere;transition:border-color var(--dur-fast) ease,box-shadow 200ms var(--ease-out),transform 200ms var(--ease-out)}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:4px 11px;margin:6px 6px 0 0;font-size:13px;text-align:left;transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.chip:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 7%,transparent)}
.chip:active{transform:scale(.95)}
.nlink{color:var(--ac);text-decoration:underline;text-underline-offset:2px;text-decoration-thickness:1.2px;font-weight:500;transition:opacity var(--dur-fast) ease}
.nlink:hover{opacity:.78}
.src-list{display:grid;gap:6px;margin:6px 0 2px}
.src-chip{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;border:1px solid var(--line);border-radius:12px;padding:8px 11px;background:var(--bg);color:var(--ink);text-decoration:none;font-size:13.5px;line-height:1.35;transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease,transform 140ms var(--ease-out)}
.src-chip:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 7%,var(--bg))}
.src-chip:active{transform:scale(.988)}
.src-chip .src-t{color:var(--ac);font-weight:500}
.src-chip .src-host{display:block;font-size:11.5px;color:var(--mut);margin-top:2px}
.src-chip .src-arr{color:var(--ac);font-size:14px;flex-shrink:0;line-height:1.2;transition:transform 180ms var(--ease-out)}
.src-chip:hover .src-arr{transform:translate(2px,-2px)}
.src-plain{border:1px solid var(--line);border-radius:12px;padding:7px 11px;font-size:13px;line-height:1.35;color:var(--mut)}
.src-chip.has-scan{padding:0;align-items:stretch;overflow:hidden}
.src-chip.has-scan:active{transform:none}
.src-chip .src-main{flex:1;min-width:0;display:flex;align-items:flex-start;justify-content:space-between;gap:10px;padding:8px 11px;text-align:left;text-decoration:none;color:inherit}
.src-chip .src-ext{display:inline-flex;align-items:center;padding:8px 10px;border-left:1px solid var(--line);font-size:12px;color:var(--mut);text-decoration:none;white-space:nowrap;flex-shrink:0;transition:color var(--dur-fast) ease,background-color var(--dur-fast) ease}
.src-chip .src-ext:hover{color:var(--ac);background:color-mix(in srgb,var(--ac) 10%,transparent)}
.scan-btn{display:inline-flex;align-items:center;gap:4px;border:1px solid color-mix(in srgb,var(--ac) 38%,var(--line));background:color-mix(in srgb,var(--ac) 9%,transparent);color:var(--ac);border-radius:999px;padding:2px 9px;margin-left:8px;font-size:12px;font-weight:500;text-decoration:none;vertical-align:baseline;transition:background-color var(--dur-fast) ease,border-color var(--dur-fast) ease}
.scan-btn:hover{background:color-mix(in srgb,var(--ac) 16%,transparent);border-color:var(--ac)}
summary{cursor:pointer;font:500 20px var(--serif);margin:24px 0 8px;transition:color var(--dur-fast) ease}
summary:hover{color:var(--ac)}
details[open]>:not(summary){animation:fadeUp 220ms var(--ease-out) both}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:10px}
.sw{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:8px;border:1px solid var(--line)}
#map-cv{background:var(--sea)}#map .land{fill:var(--land);stroke:var(--edge);stroke-opacity:.24;stroke-width:1;vector-effect:non-scaling-stroke}
#map .grat{fill:none;stroke:var(--edge);stroke-opacity:.07;stroke-width:1;vector-effect:non-scaling-stroke}
#map .wframe{fill:none;stroke:var(--edge);stroke-opacity:.14;stroke-width:1;vector-effect:non-scaling-stroke}
#map .heat{pointer-events:none;mix-blend-mode:normal;opacity:.85;transition:opacity 240ms ease}
#map .arc{fill:none;stroke:var(--ac);stroke-linecap:round;pointer-events:none;transition:opacity 200ms ease,stroke-width 200ms ease}
#map .arc-base{opacity:.34}
#map .arc-flow{opacity:.65;stroke-dasharray:5 11;animation:arcFlow 2.6s linear infinite}
#map .arc-dot{fill:var(--ac);opacity:.72;pointer-events:none;transition:opacity 200ms ease}
#map.arc-focus .arc-base{opacity:.09}#map.arc-focus .arc-flow{opacity:.12}#map.arc-focus .arc-dot{opacity:.15}
#map.arc-focus .arc-base.hi{opacity:.88}#map.arc-focus .arc-flow.hi{opacity:1}#map.arc-focus .arc-dot.hi{opacity:1}
@keyframes arcFlow{from{stroke-dashoffset:32}to{stroke-dashoffset:0}}
@media(prefers-reduced-motion:reduce){#map .arc-flow{animation:none;stroke-dasharray:none;opacity:.35}}
.pin{cursor:pointer}.pin .pin-i{transform-box:fill-box;transform-origin:center;transition:transform 200ms var(--ease-spring)}.pin-anim .pin .pin-i{opacity:0;animation:pinPop 300ms var(--ease-spring) both;animation-delay:var(--d,0ms)}
.pin:hover .pin-i{transform:scale(1.12)}
.pin circle.pbg{fill:var(--ac);stroke:var(--card);stroke-width:2.2;filter:drop-shadow(0 2px 6px #00000038);transition:stroke-width 180ms ease,filter 180ms ease}
.pin:hover circle.pbg{stroke-width:2.8;filter:drop-shadow(0 4px 12px color-mix(in srgb,var(--ac) 50%,#00000044))}
.pin circle.pring{fill:var(--card);stroke:var(--card);stroke-width:2.6;filter:drop-shadow(0 3px 10px #00000048);transition:stroke 180ms ease,filter 180ms ease}
.pin:hover circle.pring{stroke:var(--ac);filter:drop-shadow(0 4px 14px color-mix(in srgb,var(--ac) 55%,#00000044))}
.pin .pbadge rect{fill:var(--ac);stroke:var(--card);stroke-width:1.6}
.pin .pbadge text{fill:var(--aci);font-size:10.5px;font-weight:700;text-anchor:middle;dominant-baseline:central;pointer-events:none}
.pin.frontier circle.pbg,.pin.frontier .pbadge rect{fill:#c9833a}
.pin .n{fill:var(--aci);font-size:12px;font-weight:600;text-anchor:middle;pointer-events:none}
.pin .l{fill:var(--ink);font-size:12px;font-weight:500;text-anchor:middle;paint-order:stroke;stroke:var(--land);stroke-width:3.5px;stroke-linejoin:round;pointer-events:none}
#maphover{position:fixed;z-index:8;pointer-events:none;min-width:190px;max-width:270px;background:color-mix(in srgb,var(--card) 96%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid var(--line);border-radius:14px;box-shadow:0 10px 30px #00000033;padding:9px 12px;opacity:0;transform:translate(-50%,-100%) translateY(-10px) scale(.96);transition:opacity 140ms var(--ease-out),transform 160ms var(--ease-out);will-change:transform,opacity}
#maphover.on{opacity:1;transform:translate(-50%,-100%) translateY(-14px) scale(1)}
#maphover .mh-t{font:500 15px var(--serif);color:var(--ink);display:flex;align-items:center;gap:5px;line-height:1.25}
#maphover .mh-m{font-size:12px;color:var(--mut);margin-top:2px}
#maphover .mh-faces{display:flex;align-items:center;margin-top:7px}
#maphover .mh-faces img{width:26px;height:26px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:2px solid var(--card);margin-left:-6px;background:var(--bg)}
#maphover .mh-faces img:first-child{margin-left:0}
#maphover .mh-names{font-size:11.5px;color:var(--ink);margin-top:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#maptime{position:fixed;z-index:6;top:calc(max(12px,env(safe-area-inset-top)) + 54px);left:50%;transform:translateX(-50%) translateY(-8px);background:color-mix(in srgb,var(--card) 95%,transparent);backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);border:1px solid var(--line);border-radius:999px;box-shadow:0 8px 28px #00000028;padding:6px 10px 6px 14px;display:flex;align-items:center;gap:10px;max-width:calc(100vw - 24px);opacity:0;visibility:hidden;pointer-events:none;transition:opacity 200ms var(--ease-out),transform 220ms var(--ease-out),visibility 0s linear 220ms}
#maptime.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateX(-50%) translateY(0);transition:opacity 200ms var(--ease-out),transform 220ms var(--ease-out),visibility 0s}
#maptime .mt-yr{font:500 20px var(--serif);font-variant-numeric:tabular-nums;color:var(--ink);min-width:52px}
#maptime .mt-cnt{font-size:12px;color:var(--mut);white-space:nowrap}
#maptime input[type=range]{width:min(210px,34vw);accent-color:var(--ac);cursor:pointer;margin:0}
#maptime .mt-btn{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:var(--ac);color:var(--aci);font-size:12px;flex-shrink:0;transition:transform 120ms var(--ease-out)}
#maptime .mt-btn:active{transform:scale(.92)}
#maptime .mt-spd{height:26px;padding:0 8px;border-radius:999px;border:1px solid var(--line);background:color-mix(in srgb,var(--ink) 5%,transparent);color:var(--ink);font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;flex-shrink:0;transition:background-color 140ms ease,border-color 140ms ease,transform 120ms var(--ease-out)}
#maptime .mt-spd:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 12%,transparent)}
#maptime .mt-spd:active{transform:scale(.94)}
#maptime .mt-x{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;color:var(--mut);font-size:17px;flex-shrink:0}
#maptime .mt-x:hover{color:var(--ink);background:color-mix(in srgb,var(--ink) 7%,transparent)}
.pfaces{display:flex;gap:8px;overflow-x:auto;padding:8px 0 4px;margin:4px 0 6px;scrollbar-width:none}.pfaces::-webkit-scrollbar{display:none}
.pface{flex:0 0 74px;display:flex;flex-direction:column;align-items:center;gap:4px;text-align:center;transition:transform 160ms var(--ease-out)}
.pface:hover{transform:translateY(-2px)}.pface:active{transform:scale(.96)}
.pface img{width:54px;height:54px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:2px solid var(--line);background:var(--bg);transition:border-color 160ms ease}
.pface:hover img{border-color:var(--ac)}
.pface span{font-size:11.5px;line-height:1.2;color:var(--ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;width:100%}
.pconn{margin:8px 0 4px}.pconn-h{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin-bottom:3px}
#mplaybtn.on,#mjourbtn.on{background:var(--ac);color:var(--aci)}
.cell:focus-visible path,.cell:focus-visible rect,.hub:focus-visible circle{stroke:var(--ac);stroke-width:3;stroke-opacity:1}
.pin:focus-visible circle{stroke:var(--ink);stroke-width:3}
.ph{display:flex;gap:14px;align-items:center;margin-top:4px}
.ava{width:68px;height:68px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:2px solid var(--line);flex-shrink:0;cursor:zoom-in;background:var(--bg);transition:transform 220ms var(--ease-out),border-color 180ms ease,box-shadow 220ms ease}
.ava:hover{transform:scale(1.05);border-color:var(--ac);box-shadow:0 4px 16px #00000022}
.ava-sm{width:34px;height:34px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:1px solid var(--line);flex-shrink:0;background:var(--bg)}
.ava-xs{width:20px;height:20px;border-radius:50%;border:1px solid var(--line);flex-shrink:0;background:var(--bg)}
.ava-ph{display:inline-grid;place-items:center;background:radial-gradient(circle at 38% 28%,color-mix(in srgb,var(--ac) 7%,var(--card)),color-mix(in srgb,var(--ac) 16%,var(--bg)) 88%);border-color:color-mix(in srgb,var(--ac) 26%,var(--line));color:color-mix(in srgb,var(--ac) 62%,var(--mut));overflow:hidden}
.ava.ava-ph{cursor:default}.ava.ava-ph:hover{transform:none;border-color:color-mix(in srgb,var(--ac) 26%,var(--line));box-shadow:none}
.ava-ph svg{width:100%;height:100%;display:block}
.bflag{display:inline-block;margin-left:5px;font-size:.92em;line-height:1;vertical-align:-.04em}
.bflag-lead{display:inline-block;margin-right:6px;font-size:1em;line-height:1;vertical-align:-.06em}
.per-l{display:flex;align-items:center;gap:10px;min-width:0}
.mstrip{display:flex;gap:10px;overflow-x:auto;padding:4px 0 8px;scroll-snap-type:x proximity}
.mcard{flex:0 0 132px;scroll-snap-align:start;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--bg);text-align:left;display:flex;flex-direction:column;transition:transform 200ms var(--ease-out),border-color var(--dur-fast) ease,box-shadow 200ms var(--ease-out)}
.mcard:hover{transform:translateY(-2px);border-color:var(--ac);box-shadow:0 6px 18px #00000016}
.mcard:active{transform:scale(.97)}
.mcard img{width:100%;height:96px;object-fit:cover;object-position:50% 25%;display:block;background:var(--line);transition:transform 320ms var(--ease-out)}
.mcard:hover img{transform:scale(1.05)}
.mcard span{font-size:11.5px;line-height:1.25;padding:6px 8px;color:var(--ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.life-list{position:relative;margin:10px 0 4px 10px;padding-left:18px;display:grid;gap:8px}
.life-ev{position:relative;border:1px solid var(--line);border-radius:11px;padding:8px 11px;background:var(--bg);scroll-margin-top:72px;transition:border-color 150ms ease}
.life-ev::before{content:"";position:absolute;z-index:1;left:-23px;top:13px;width:10px;height:10px;border-radius:50%;background:var(--ac);border:2px solid var(--card);box-sizing:border-box}
.life-ev::after{content:"";position:absolute;z-index:0;left:-19px;top:18px;bottom:-28px;width:2px;background:var(--line)}
.life-ev:last-child.k-died::after,.life-ev:last-child.k-buried::after{display:none}
.life-ev:last-child:not(.k-died):not(.k-buried)::after{bottom:-4px;background:linear-gradient(to bottom,var(--line) 45%,transparent)}
.life-ev.k-born::before{background:#2a855e}
.life-ev.k-migration::before{background:#2d74ad}
.life-ev.k-marriage::before{background:#b07818}
.life-ev.k-child::before{background:var(--ac)}
.life-ev.k-residence::before,.life-ev.k-spouse_died::before{background:var(--mut)}
.life-ev.k-career::before{background:#7a5fa8}
.life-ev.k-military::before{background:#b85c38}
.life-ev.k-died::before{background:color-mix(in srgb,var(--ink) 62%,var(--mut))}
.life-ev.k-buried::before{background:var(--bg);border-color:var(--mut)}
.life-top{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.life-kind{display:inline-flex;align-items:center;font-size:10.5px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;padding:2px 7px;border-radius:999px;background:color-mix(in srgb,var(--ac) 13%,transparent);color:var(--ac);line-height:1.35}
.life-ev.k-born .life-kind{background:color-mix(in srgb,#2a855e 14%,transparent);color:#1f6b4b}
.life-ev.k-migration .life-kind{background:color-mix(in srgb,#2d74ad 14%,transparent);color:#1e5a8a}
.life-ev.k-marriage .life-kind{background:color-mix(in srgb,#b07818 15%,transparent);color:#8a5b10}
.life-ev.k-residence .life-kind,.life-ev.k-spouse_died .life-kind,.life-ev.k-buried .life-kind{background:color-mix(in srgb,var(--mut) 15%,transparent);color:var(--mut)}
.life-ev.k-career .life-kind{background:color-mix(in srgb,#7a5fa8 15%,transparent);color:#6b4c9a}
.life-ev.k-military .life-kind{background:color-mix(in srgb,#b85c38 15%,transparent);color:#a84a28}
.life-ev.k-died .life-kind{background:color-mix(in srgb,var(--ink) 12%,transparent);color:var(--ink)}
@media(prefers-color-scheme:dark){.life-ev.k-born::before{background:#6cc99e}.life-ev.k-migration::before{background:#7cb6e6}.life-ev.k-marriage::before{background:#e2ba64}.life-ev.k-career::before{background:#b29cd9}.life-ev.k-military::before{background:#e08b67}.life-ev.k-born .life-kind{background:color-mix(in srgb,#6cc99e 18%,transparent);color:#85dbb3}.life-ev.k-migration .life-kind{background:color-mix(in srgb,#7cb6e6 18%,transparent);color:#97c9f0}.life-ev.k-marriage .life-kind{background:color-mix(in srgb,#e2ba64 18%,transparent);color:#edd082}.life-ev.k-career .life-kind{background:color-mix(in srgb,#b29cd9 18%,transparent);color:#c7b4e8}.life-ev.k-military .life-kind{background:color-mix(in srgb,#e08b67 18%,transparent);color:#e89d7c}}
.life-when{display:inline-flex;align-items:baseline;gap:6px;flex-wrap:wrap;justify-content:flex-end;font-variant-numeric:tabular-nums;margin-left:auto}
.life-dt{font-size:13px;font-weight:600;color:var(--ink)}
.life-age{font-size:11.5px;color:var(--mut)}
.life-body{margin-top:5px;font-size:13.5px;line-height:1.42;color:var(--ink)}
.life-sub{margin-top:2px;font-size:12.5px;line-height:1.38;color:var(--mut)}
.life-link{color:var(--ink);font-weight:600;text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--ac) 45%,transparent);text-underline-offset:2px;text-align:left;transition:color 140ms ease,text-decoration-color 140ms ease}
.life-link:hover{color:var(--ac);text-decoration-color:var(--ac)}
.career-list,.news-list{display:grid;gap:8px;margin:6px 0 4px}
.career-card{border:1px solid var(--line);border-radius:11px;padding:9px 12px;background:var(--bg)}
.career-top{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:6px}
.career-role{font-weight:600;font-size:14px;color:var(--ink)}
.career-badges{display:flex;align-items:center;gap:5px;flex-wrap:wrap;flex-shrink:0}
.career-yrs{font-size:11.5px;font-weight:600;color:var(--ac);background:color-mix(in srgb,var(--ac) 12%,transparent);padding:2px 7px;border-radius:999px}
.career-meta{font-size:12.5px;color:var(--mut);margin-top:2px}
.career-sum{font-size:13px;line-height:1.4;margin-top:5px;color:var(--ink)}
.career-src{font-size:11.5px;color:var(--mut);margin-top:6px;line-height:1.35}
.career-src a,.career-src button{color:var(--ac);text-decoration:underline;text-underline-offset:2px;text-align:left;font-size:inherit}
.news-card{display:block;border:1px solid var(--line);border-radius:11px;padding:9px 12px;background:var(--bg);text-decoration:none;color:inherit;transition:border-color .16s ease,transform .16s ease,box-shadow .16s ease}
a.news-card:hover{border-color:var(--ac);transform:translateY(-1px);box-shadow:0 4px 14px #00000014}
.news-meta{font-size:11.5px;font-weight:600;color:var(--ac);letter-spacing:.01em;display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.news-title{font-weight:600;font-size:14px;line-height:1.35;margin-top:3px;color:var(--ink)}
.news-sum{font-size:13px;line-height:1.4;margin-top:4px;color:var(--mut)}
.news-src{font-size:11.5px;color:var(--mut);margin-top:5px;line-height:1.35}
.ggrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:12px;margin-top:12px}
.gcard{position:relative;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--card);text-align:left;display:flex;flex-direction:column;transition:transform 220ms var(--ease-out),box-shadow 220ms var(--ease-out),border-color var(--dur-fast) ease}
.gcard.stagger,.stat.stagger,.bcard.stagger{opacity:0;animation:fadeUp 320ms var(--ease-out) both;animation-delay:var(--d,0ms)}
.gcard:hover{transform:translateY(-3px);border-color:color-mix(in srgb,var(--ac) 50%,var(--line));box-shadow:0 10px 26px #00000018}
.gcard:active{transform:translateY(-1px) scale(.985)}
.gcard img{width:100%;height:155px;object-fit:cover;object-position:50% 22%;display:block;background:var(--bg);transition:transform 340ms var(--ease-out)}
.gcard:hover img{transform:scale(1.045)}
.gcard .gc-tag{position:absolute;z-index:1;top:8px;left:8px;font-size:10.5px;font-weight:600;padding:2px 7px;border-radius:999px;background:rgba(16,18,16,.72);color:#fff;backdrop-filter:blur(4px);letter-spacing:.02em}
.gcard .gc-tag.photo{background:rgba(146,84,32,.86)}
.gcard .gc-b{padding:9px 11px;display:grid;gap:3px}
.gcard .gc-t{font-size:13px;font-weight:500;line-height:1.3;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.gcard .gc-m{font-size:11.5px;color:var(--mut)}
.kbd{font:500 11px system-ui,sans-serif;color:var(--mut);border:1px solid var(--line);border-radius:5px;padding:1px 5px;margin-left:4px;line-height:1.2}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:14px 0 20px}
.stat{border:1px solid var(--line);background:var(--card);border-radius:16px;padding:14px 16px;text-align:left;display:grid;gap:2px;transition:transform 200ms var(--ease-out),border-color var(--dur-fast) ease,box-shadow 200ms var(--ease-out)}
.stat:hover{transform:translateY(-2px);border-color:var(--ac);box-shadow:0 8px 22px #00000014}
.stat:active{transform:scale(.98)}
.stat b{font:500 26px var(--serif);color:var(--ink);line-height:1.1;font-variant-numeric:tabular-nums}
.stat span{font-size:12.5px;color:var(--mut)}
.bcard{border-top-width:4px}
.bcard:hover{transform:translateY(-2px);box-shadow:0 8px 22px #00000012}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px 12px;background:var(--bg);border:1px solid var(--line);border-radius:14px;padding:10px 12px;margin-top:12px}
.facts div{display:grid;gap:1px}.facts small{font-size:10.5px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}.facts span{font-size:13px;line-height:1.35}
.ff-wrap{margin:18px 0 22px}
.ff-hd{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.ff-hd h3{font-size:21px;display:flex;align-items:center;gap:7px}
.ff-hd .ff-acts{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.ff-card{position:relative;border:1px solid var(--line);background:linear-gradient(135deg,color-mix(in srgb,var(--ac) 9%,var(--card)),var(--card) 62%);border-radius:18px;padding:18px 20px;display:grid;gap:10px;box-shadow:0 4px 20px #0000000c;animation:fadeUp 220ms var(--ease-out) both}
.ff-top{display:flex;align-items:center;justify-content:space-between;gap:10px}
.ff-tag{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--ac)}
.ff-cnt{font-size:12px;color:var(--mut);font-variant-numeric:tabular-nums}
.ff-body{display:flex;gap:14px;align-items:center}
.ff-ava{width:54px;height:54px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:2px solid var(--line);flex-shrink:0;background:var(--bg)}
.ff-ico{width:46px;height:46px;border-radius:14px;background:color-mix(in srgb,var(--ac) 14%,var(--bg));border:1px solid var(--line);display:grid;place-items:center;font-size:22px;flex-shrink:0}
.ff-h{font:500 20px/1.25 var(--serif);color:var(--ink)}
.ff-p{font-size:14px;line-height:1.5;color:var(--mut);margin-top:3px}
.ff-ft{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:nowrap;min-width:0;min-height:36px;padding-top:4px}
.ff-ft .act{display:inline-flex;align-items:center;gap:5px;min-width:0;max-width:100%;padding:7px 14px;font-size:13.5px}
.ff-ft .act .ff-act-lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ff-ft .act .ff-act-arr{flex-shrink:0}
.ff-nav{display:flex;align-items:center;gap:5px;flex-shrink:0;margin-left:auto}
.ff-nav button{border:1px solid var(--line);background:var(--bg);border-radius:999px;padding:5px 11px;font-size:13px;color:var(--ink);transition:border-color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.ff-nav button:hover{border-color:var(--ac)}
.ff-nav button:active{transform:scale(.95)}
.ff-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:10px}
.ff-grid .ff-card{padding:14px 16px}.ff-grid .ff-h{font-size:17px}
#ffbtn{display:inline-flex;align-items:center;gap:5px}
#ffbtn .ico{color:var(--ac)}#ffbtn.on .ico{color:inherit}
.ff-list{flex:1;overflow:auto;padding:14px 16px 18px;display:grid;gap:10px;align-content:start;overscroll-behavior:contain}
#ffpop .ff-h{font-size:17px}#ffpop .ff-p{font-size:13.5px}
.ff-who{display:inline-flex;align-items:center;gap:6px;margin:0;padding:4px 10px 4px 5px;font-size:12.5px;border-radius:999px;border:1px solid var(--line);background:var(--bg);color:var(--ink);cursor:pointer;max-width:200px;transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease}
.ff-who:hover,.ff-who[aria-expanded="true"]{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 8%,var(--bg))}
.ff-who img,.ff-who .ava-xs{width:20px;height:20px;border-radius:50%;object-fit:cover;object-position:50% 22%;border:1px solid var(--line);flex-shrink:0}
.ff-who .ff-who-lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ff-who .chev{font-size:10px;opacity:.65;flex-shrink:0}
#ff-pick{padding:12px 16px;border-bottom:1px solid var(--line);background:color-mix(in srgb,var(--bg) 65%,var(--card));display:grid;gap:8px}
#ff-pick[hidden]{display:none}
#ffhits{display:grid;gap:4px;max-height:220px;overflow:auto}
#ff-qchips{display:flex;flex-wrap:wrap;gap:6px}
@media(max-width:520px){.ff-ft{flex-direction:column;align-items:flex-start;gap:10px}.ff-nav{align-self:flex-end}}
.trail{display:flex;flex-wrap:wrap;align-items:center;gap:5px 4px;margin-top:8px}
.trail .chip{margin:0;padding:3px 9px;font-size:12.5px}
.trail .arr{color:var(--mut);font-size:11px;line-height:1;padding:0 2px;white-space:nowrap;user-select:none}
.trail .arr-sp,.trail .arr-sib{font-style:italic;opacity:.9}
.trail .hop{display:inline-flex;align-items:center;gap:4px}
.conn-sum{margin:8px 0 0}
.ptabs{position:sticky;top:57px;display:flex;gap:2px;margin:12px -22px 14px;padding:0 22px;border-bottom:1px solid var(--line);background:var(--card);z-index:2;overflow-x:auto;scrollbar-width:none}.ptabs::-webkit-scrollbar{display:none}
.ptabs button{position:relative;padding:9px 9px 10px;font-size:13.5px;font-weight:500;color:var(--mut);border-bottom:2px solid transparent;margin-bottom:-1px;white-space:nowrap;transition:color var(--dur-fast) ease,border-color 200ms var(--ease-out)}
.ptabs button:hover{color:var(--ink)}
.ptabs button.on{color:var(--ink);border-bottom-color:var(--ac)}
.ptabs button b{font-weight:500;opacity:.65;font-size:11.5px;margin-left:3px}
.ptab{animation:fadeUp 180ms var(--ease-out) both}
.ptab h3:first-child{margin-top:4px}
.pvitals{margin-top:10px;padding-top:9px;border-top:1px solid var(--line);display:grid;gap:4px}
.pvital{display:grid;grid-template-columns:50px 1fr;gap:8px;align-items:baseline;font-size:13px;line-height:1.38}
.pvital small{font-size:10.5px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}
.pvital.is-bur span{color:var(--mut);font-size:12.5px}
.pchev{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;border-radius:999px;background:color-mix(in srgb,var(--ink) 6%,transparent);color:var(--ink);flex-shrink:0;transition:transform 220ms var(--ease-out),background-color 150ms ease,color 150ms ease}
.pchev svg{width:15px;height:15px;display:block}
.pchev.open{transform:rotate(180deg);background:color-mix(in srgb,var(--ac) 14%,transparent);color:var(--ac)}
.paka-btn{display:inline-flex;align-items:center;gap:6px;margin-top:4px;font-size:12px;color:var(--mut);text-align:left}
.paka-btn:hover{color:var(--ink)}
.paka-btn strong{color:var(--ink);font-weight:500}
.paka-box{margin-top:8px;padding:8px 11px;border-radius:11px;background:var(--bg);border:1px solid var(--line);display:grid;gap:4px;font-size:12.5px;animation:fadeUp 160ms var(--ease-out) both}
.pov-card{background:var(--bg);border:1px solid var(--line);border-radius:14px;padding:10px 12px;display:grid;gap:9px;margin-bottom:14px}
.pconn-btn{width:100%;display:flex;align-items:center;justify-content:space-between;gap:10px;text-align:left}
.pconn-btn .pconn-l{min-width:0;flex:1}
.pconn-btn .pconn-main{font-size:13px;font-weight:500;color:var(--ink)}
.pconn-btn .pconn-sub{font-size:12px;color:var(--mut);line-height:1.38;margin-top:2px}
.pconn-btn .pconn-r{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:600;color:var(--ac);flex-shrink:0}
.pconn-body{padding-top:9px;border-top:1px solid var(--line);animation:fadeUp 160ms var(--ease-out) both}
.pmt-box{border:1px solid var(--line);border-radius:12px;background:var(--card);padding:10px 8px;overflow-x:auto}
.pmt-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;padding:0 4px}
.pmt-hd small{font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
.pmt-stage{position:relative;margin:0 auto}
.pmt-svg{position:absolute;inset:0;pointer-events:none}
.pmt-lbl{position:absolute;font-size:9.5px;font-style:italic;font-weight:600;color:var(--ac);background:var(--card);padding:0 4px;transform:translate(-50%,-100%);pointer-events:none;white-space:nowrap}
.pmt-card{position:absolute;display:flex;align-items:center;gap:6px;padding:4px 7px;border-radius:10px;border:1px solid var(--line);background:var(--card);text-align:left;cursor:pointer;box-shadow:0 1px 4px #0000000d;transition:border-color 140ms ease,transform 140ms var(--ease-out)}
.pmt-card:hover{border-color:var(--ac);transform:translateY(-1px)}
.pmt-card.is-target{border:1.5px solid var(--ac);background:color-mix(in srgb,var(--ac) 9%,var(--card))}
.pmt-card.is-me{border:1.5px solid var(--ink)}
.pmt-card .pmt-t{min-width:0;flex:1}
.pmt-card b{display:block;font-size:11px;font-weight:600;line-height:1.2;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pmt-card small{display:block;font-size:9.5px;line-height:1.2;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-top:1px}
.pmt-card.is-target small{color:var(--ac)}
.pmt-fold-btn{display:inline-flex;align-items:center;justify-content:center;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:600;color:var(--ac);background:var(--bg);border:1px solid var(--ac);cursor:pointer}
.pmt-fold-btn:hover{background:color-mix(in srgb,var(--ac) 12%,var(--bg))}
.pmt-lin{display:flex;flex-direction:column;align-items:center;gap:0}
.pmt-lin .pmt-card{position:static;width:180px}
.pmt-lin .pmt-stem{width:1.5px;height:14px;background:var(--line)}
.pmt-lin .pmt-stem.dashed{background:none;border-left:1.5px dashed var(--mut)}
.pfam-sec{padding-top:9px;border-top:1px solid var(--line);display:grid;gap:6px}
.pfam-hd{display:flex;align-items:center;justify-content:space-between;gap:8px}
.pfam-hd small{font-size:10.5px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
.pfam-hd button{font-size:12px;font-weight:600;color:var(--ac)}
.pfam-hd button:hover{text-decoration:underline}
.pfam-row{display:grid;grid-template-columns:58px 1fr;gap:4px 8px;align-items:baseline}
.pfam-row small{font-size:11.5px;color:var(--mut)}
.pfam-chips{display:flex;flex-wrap:wrap;align-items:center;gap:5px;min-width:0}
.pfam-chips .chip{margin:0;padding:2px 8px 2px 3px;font-size:12px}
.pfam-more{font-size:12px;font-weight:500;color:var(--ac);padding:2px 4px}
.pfam-more:hover{text-decoration:underline}
.ppriv-box{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:9px 12px;font-size:12.5px;line-height:1.45;color:var(--mut);margin-bottom:14px}
.ppriv-box button{color:var(--ac);font-weight:500;text-decoration:underline;text-underline-offset:2px;margin-left:4px}
.pnotes-tog{display:inline-flex;align-items:center;gap:7px;margin-top:6px;font-size:13px;font-weight:600;color:var(--ac)}
.pnotes-tog:hover{text-decoration:underline}
.pnotes-more{margin-top:8px;padding-left:12px;border-left:2px solid var(--line);animation:fadeUp 160ms var(--ease-out) both}
.pnotes-more p{font-size:13.5px;color:var(--mut);margin:0 0 8px}.pnotes-more p:last-child{margin-bottom:0}
.pstory-list{display:grid;gap:6px;margin-top:6px}
.pstory-card{display:flex;align-items:center;justify-content:space-between;gap:10px;width:100%;padding:9px 12px;border-radius:12px;background:var(--bg);border:1px solid var(--line);text-align:left;transition:border-color 150ms ease,transform 140ms var(--ease-out)}
.pstory-card:hover{border-color:var(--ac);transform:translateY(-1px)}
.pstory-card b{display:block;font-size:13.5px;font-weight:600;color:var(--ink)}
.pstory-card small{display:block;font-size:12px;color:var(--mut);margin-top:1px}
.pstory-card span{font-size:12px;font-weight:600;color:var(--ac);flex-shrink:0}
.psec-hd{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:18px 0 6px}
.psec-hd h3{margin:0!important}
.psec-hd button{font-size:12.5px;font-weight:600;color:var(--ac);white-space:nowrap}
.psec-hd button:hover{text-decoration:underline}
.pseg-wrap{margin:0 0 12px;overflow-x:auto;scrollbar-width:none}.pseg-wrap::-webkit-scrollbar{display:none}
.pseg-wrap .pill{display:inline-flex;padding:3px;gap:2px;background:var(--bg);box-shadow:none}
.pseg-wrap .pill button{padding:5px 11px;min-height:30px;font-size:12.5px}
.pseg-wrap .pill button b{font-weight:500;opacity:.7;font-size:11px;margin-left:3px}
.pmed-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin-top:4px}
.pmed-grid .mcard{flex:none;width:100%}.pmed-grid .mcard img{height:108px}
.life-ev.k-school::before{background:#5a7a9e}
.life-ev.k-school .life-kind{background:color-mix(in srgb,#5a7a9e 15%,transparent);color:#3c5d82}
@media(prefers-color-scheme:dark){.life-ev.k-school::before{background:#8eb3db}.life-ev.k-school .life-kind{background:color-mix(in srgb,#8eb3db 18%,transparent);color:#a8c7ea}}
.psrc-q{width:100%;border:1px solid var(--line);border-radius:11px;background:var(--bg);padding:8px 12px;font-size:13.5px;margin-bottom:10px;color:var(--ink)}
.psrc-q:focus{border-color:var(--ac)}
.psrc-banner{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:8px 12px;border-radius:12px;margin-bottom:10px;background:color-mix(in srgb,var(--ac) 8%,var(--card));border:1px solid color-mix(in srgb,var(--ac) 26%,var(--line));font-size:12.5px;text-align:left;transition:border-color 150ms ease}
.psrc-banner:hover{border-color:var(--ac)}
.psrc-banner span:last-child{font-weight:600;color:var(--ac);flex-shrink:0}
.psrc-ghd{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:12px;margin-bottom:4px}
.psrc-ghd small{font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
.psrc-ghd button{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:600;color:var(--ac)}
.fwrap{position:relative;margin-top:4px}.fwrap input{padding-right:34px}
.fclr{position:absolute;right:8px;top:50%;transform:translateY(-50%);width:24px;height:24px;border-radius:50%;color:var(--mut);display:grid;place-items:center;font-size:16px}
.fclr:hover{background:var(--line);color:var(--ink)}
.ev-dot{display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:6px;vertical-align:middle}
.ev-dot.born{background:var(--st-conf)}.ev-dot.married{background:var(--st-prob)}.ev-dot.arrived,.ev-dot.migrated{background:var(--co-us)}.ev-dot.died{background:var(--mut)}
#hits .per.hi{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 10%,var(--card))}
#m-hits{display:grid;gap:3px;max-height:140px;overflow:auto;margin-top:4px}
#lb{position:fixed;inset:0;z-index:20;background:rgba(12,13,11,.94);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:max(58px,calc(env(safe-area-inset-top) + 52px)) 16px max(16px,env(safe-area-inset-bottom));color:#fff;user-select:none;-webkit-user-select:none;opacity:0;visibility:hidden;pointer-events:none;transition:opacity 220ms var(--ease-out),visibility 0s linear 220ms}
#lb.on{opacity:1;visibility:visible;pointer-events:auto;transition:opacity 240ms var(--ease-out),visibility 0s}
#lb-stage{flex:1;width:100%;min-height:0;display:grid;place-items:center;overflow:hidden;touch-action:none;position:relative}
#lb img{max-width:92vw;max-height:72vh;object-fit:contain;border-radius:10px;box-shadow:0 12px 50px #0009;background:#111;transform-origin:center center;transition:transform .16s var(--ease-out);cursor:zoom-in;will-change:transform}
#lb img.lb-pop{animation:lbPop 240ms var(--ease-out) backwards}
#lb img.lb-next{animation:lbSlideR 220ms var(--ease-out) backwards}
#lb img.lb-prev{animation:lbSlideL 220ms var(--ease-out) backwards}
#lb.zoomed img{cursor:grab}#lb.dragging img,#lb.live img{transition:none}#lb.dragging img{cursor:grabbing}
#lb .lb-top{position:fixed;z-index:2;top:max(12px,env(safe-area-inset-top));left:14px;right:14px;display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px}
#lb #lb-cnt{grid-column:1;justify-self:start}#lb #lb-x{grid-column:3;justify-self:end}
#lb .lb-z{grid-column:2;display:flex;align-items:center;gap:4px}
#lb .lb-cap{margin-top:10px;text-align:center;max-width:680px;display:grid;gap:6px;justify-items:center;z-index:2}
#lb .lb-btn{background:rgba(255,255,255,.14);color:#fff;border:1px solid rgba(255,255,255,.22);border-radius:999px;padding:7px 13px;font-size:13.5px;text-decoration:none;transition:background-color 150ms ease,transform 120ms var(--ease-out)}
#lb .lb-btn:hover{background:rgba(255,255,255,.24)}
#lb .lb-btn:active{transform:scale(.95)}
#lb .lb-nav{position:fixed;z-index:2;top:50%;transform:translateY(-50%);width:44px;height:44px;border-radius:50%;background:rgba(255,255,255,.14);color:#fff;font-size:22px;display:grid;place-items:center;transition:background-color 150ms ease,transform 160ms var(--ease-out)}
#lb .lb-nav:hover{background:rgba(255,255,255,.26);transform:translateY(-50%) scale(1.07)}
#lb .lb-nav:active{transform:translateY(-50%) scale(.94)}
#lb #lb-prev{left:14px}#lb #lb-next{right:14px}
#lb-body{flex:1;width:100%;min-height:0;display:flex;align-items:stretch;gap:14px;position:relative}
#lb-stage .lb-nav{position:absolute;top:50%;transform:translateY(-50%)}
#lb-wrap{position:relative;display:inline-flex;align-items:center;justify-content:center;transform-origin:center center;transition:transform .28s var(--ease-out);will-change:transform}
#lb.dragging #lb-wrap,#lb.live #lb-wrap{transition:none}
#lb-wrap img{display:block;transition:none}
#lb-box{position:absolute;border:2.5px solid #f4c95d;background:rgba(244,201,93,.16);border-radius:6px;box-shadow:0 0 0 2px rgba(0,0,0,.55),0 0 24px rgba(244,201,93,.55);pointer-events:none;transition:all 260ms var(--ease-out);z-index:2}
#lb.has-doc{align-items:stretch;padding:max(56px,calc(env(safe-area-inset-top) + 50px)) 16px max(14px,env(safe-area-inset-bottom))}
#lb.has-doc #lb-stage{flex:1;min-width:0}
#lb.has-doc #lb-stage{grid-template:minmax(0,1fr)/minmax(0,1fr)}#lb.has-doc #lb-wrap{max-width:100%;min-width:0}
#lb.has-doc img{max-width:100%;max-height:calc(100vh - 96px);min-width:0}
#lb.has-doc .lb-top{right:calc(min(500px,42vw) + 30px)}
#lb.has-doc #lb-x{display:none}
#lb.has-doc .lb-cap{display:none}
@keyframes lbFade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
#lb-side{width:min(500px,42vw);flex:0 0 min(500px,42vw);background:rgba(24,25,22,.96);border:1px solid rgba(255,255,255,.14);border-radius:22px;display:flex;flex-direction:column;overflow:hidden;text-align:left;color:#f3f2ed;user-select:text;-webkit-user-select:text;opacity:0;transform:translateX(24px);transition:transform 300ms var(--ease-out),opacity 220ms var(--ease-out)}
#lb.on.has-doc #lb-side{opacity:1;transform:translateX(0)}
#lb-side[hidden]{display:none}
.lb-sback{display:flex;align-items:center;justify-content:space-between;gap:8px;width:100%;padding:10px 18px;background:rgba(244,201,93,.14);border-bottom:1px solid rgba(244,201,93,.28);color:#f7dfa0;font-size:12.5px;font-weight:500;text-align:left}
.lb-sback:hover{background:rgba(244,201,93,.24)}
.lb-shd{padding:16px 20px 12px;display:flex;align-items:flex-start;justify-content:space-between;gap:12px}
.lb-shd h3{margin:0;font-size:17px;line-height:1.3;color:#fff;font-family:"Iowan Old Style",Palatino,Georgia,serif}
.lb-sx{flex:0 0 auto;width:30px;height:30px;border-radius:50%;background:rgba(255,255,255,.12);color:#fff;font-size:18px;display:grid;place-items:center;transition:background-color 140ms ease,transform 120ms var(--ease-out)}
.lb-sx:hover{background:rgba(255,255,255,.24)}.lb-sx:active{transform:scale(.92)}
.lb-stabs{display:flex;gap:6px;padding:0 20px;border-bottom:1px solid rgba(255,255,255,.14)}
.lb-stabs button{padding:9px 10px 10px;font-size:13.5px;font-weight:500;color:rgba(255,255,255,.62);border-bottom:2px solid transparent;margin-bottom:-1px;white-space:nowrap;background:transparent;transition:color 150ms ease,border-color 180ms var(--ease-out)}
.lb-stabs button:hover{color:#fff}
.lb-stabs button.on{color:#fff;border-bottom-color:#f4c95d}
.lb-sbody{flex:1;overflow:auto;padding:16px 20px;display:flex;flex-direction:column;gap:12px;font-size:14px;line-height:1.58;overscroll-behavior:contain;animation:lbFade 200ms var(--ease-out)}
#lb-txt-pill{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.16);align-self:flex-start}
#lb-txt-pill .slider{background:#f4c95d}
#lb-txt-pill button{color:rgba(255,255,255,.78);font-size:12.5px;padding:5px 13px}
#lb-txt-pill button.on{color:#161714;font-weight:600}
.lb-sfoot{padding:12px 20px;border-top:1px solid rgba(255,255,255,.1);display:flex;gap:8px;flex-wrap:wrap;background:rgba(255,255,255,.02)}
.lb-sfoot a{font-size:12.5px;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);color:#fff;text-decoration:none;transition:background-color 140ms ease}
.lb-sfoot a:hover{background:rgba(255,255,255,.2)}
.lb-smeta{font-size:12px;color:rgba(255,255,255,.62);line-height:1.45;margin-top:4px}
.lb-sh{font-size:10.5px;text-transform:uppercase;letter-spacing:.07em;color:rgba(255,255,255,.52);font-weight:600;margin-top:4px}
.lb-callouts{display:flex;flex-direction:column;gap:7px}
.lb-co{display:flex;flex-direction:column;gap:2px;text-align:left;padding:9px 12px;border-radius:12px;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.05);color:#fff;transition:border-color 150ms ease,background-color 150ms ease,transform 120ms var(--ease-out)}
.lb-co:hover{border-color:rgba(244,201,93,.65);background:rgba(244,201,93,.1)}
.lb-co:active{transform:scale(.99)}
.lb-co.on{border-color:#f4c95d;background:rgba(244,201,93,.18)}
.lb-co b{font-size:13.5px;font-weight:600;display:flex;align-items:center;justify-content:space-between;gap:6px}
.lb-co small{font-size:12.5px;color:rgba(255,255,255,.74);line-height:1.45}
.lb-chips{display:flex;flex-wrap:wrap;gap:6px}
.lb-chip{padding:5px 11px;border-radius:999px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16);color:#fff;font-size:12.5px;transition:background-color 140ms ease}
.lb-chip:hover{background:rgba(255,255,255,.22)}
.lb-cmp{display:flex;flex-direction:column;gap:6px}
.lb-cmp button{text-align:left;padding:9px 12px;border-radius:11px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.16);color:#f3f2ed;font-size:13px;display:flex;align-items:center;justify-content:space-between;gap:8px;transition:background-color 140ms ease,border-color 140ms ease}
.lb-cmp button:hover{background:rgba(255,255,255,.13);border-color:rgba(244,201,93,.55)}
.lb-txt{white-space:pre-wrap;font-family:"Iowan Old Style",Palatino,Georgia,serif;font-size:14.5px;line-height:1.7;color:#f6f4ec;background:rgba(255,255,255,.04);padding:14px 16px;border-radius:12px;border:1px solid rgba(255,255,255,.1);animation:lbFade 180ms var(--ease-out)}
.lb-note{font-size:12.5px;color:rgba(255,255,255,.78);background:rgba(244,201,93,.08);border-left:2.5px solid #f4c95d;padding:9px 12px;border-radius:0 10px 10px 0}
.doc-tag{position:absolute;top:7px;right:7px;background:rgba(20,22,19,.82);color:#f4c95d;font-size:10.5px;font-weight:600;padding:2px 7px;border-radius:999px;backdrop-filter:blur(4px);pointer-events:none;letter-spacing:.02em}
.mcard{position:relative}
@media(max-width:960px){
  #lb.has-doc .lb-top{right:14px}
  #lb.has-doc #lb-body{flex-direction:column}
  #lb.has-doc img{max-height:40vh}
  #lb-side{width:100%;flex:0 0 auto;max-height:46vh;border-radius:20px 20px 0 0;transform:translateY(24px)}
  #lb.on.has-doc #lb-side{transform:translateY(0)}
}
/* illustrated family story reader */
#overview.story-mode{max-width:1200px}
.st-banner{margin:16px 0 6px;padding:18px 20px;border-radius:18px;border:1px solid var(--line);background:linear-gradient(135deg,color-mix(in srgb,var(--ac) 9%,var(--card)),var(--card));display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
.st-banner h3{margin:0 0 4px;font-size:19px}
.st-banner p{margin:0;color:var(--mut);font-size:13.5px;max-width:520px}
.st-wrap{display:grid;grid-template-columns:clamp(200px,24vw,290px) minmax(0,1fr);gap:36px;align-items:start;margin-top:16px}
.st-rail{position:sticky;top:0;max-height:calc(100dvh - 106px);overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin;scrollbar-color:var(--line) transparent;display:flex;flex-direction:column;gap:4px;padding-right:14px;border-right:1px solid var(--line)}
.st-rail-h{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);font-weight:600;margin:0 0 6px 8px}
.st-nav{flex-shrink:0;text-align:left;padding:7px 10px;border-radius:10px;font-size:13px;line-height:1.35;color:var(--mut);border:1px solid transparent;transition:background-color 140ms ease,color 140ms ease}
.st-nav:hover{background:var(--line);color:var(--ink)}
.st-nav.on{background:color-mix(in srgb,var(--ac) 12%,var(--card));color:var(--ink);font-weight:600;border-color:color-mix(in srgb,var(--ac) 28%,transparent)}
.st-nav small{display:block;font-size:11px;color:var(--mut);font-weight:400}
.st-prog{position:sticky;bottom:6px;flex:0 0 3px;box-shadow:0 0 0 6px var(--bg);height:3px;background:var(--line);border-radius:99px;overflow:hidden;margin:10px 8px 4px}
.st-prog i{display:block;height:100%;width:0%;background:var(--ac);transition:width 120ms linear}
.st-art{max-width:860px;width:100%;display:flex;flex-direction:column;gap:34px}
.st-ch{scroll-margin-top:86px;padding-bottom:24px;border-bottom:1px solid var(--line)}
.st-ch:last-child{border-bottom:none}
.st-kicker{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--ac);font-weight:600;margin-bottom:4px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.st-badge{font-size:11px;text-transform:none;letter-spacing:0;font-weight:500;padding:2px 8px;border-radius:999px;background:color-mix(in srgb,var(--ac) 12%,var(--card));color:var(--ac)}
.st-div{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut);font-weight:600;padding:8px 0 4px;border-top:2px solid var(--line);margin-top:4px}
.st-fam{margin:16px 0;border:1px solid var(--line);border-radius:14px;background:var(--card);padding:2px 16px}
.st-fgrp{display:grid;grid-template-columns:130px 1fr;gap:12px;align-items:baseline;padding:11px 0}
.st-fgrp+.st-fgrp{border-top:1px solid var(--line)}
.st-fgrp h4{margin:0;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:var(--mut);font-weight:600}
.st-fgrp .chips{display:flex;flex-wrap:wrap;gap:6px}
@media(max-width:560px){.st-fgrp{grid-template-columns:1fr;gap:7px}}
.st-ch h2{font-size:clamp(24px,3.2vw,31px);line-height:1.2;margin:0 0 6px}
.st-sub{font-size:15px;color:var(--mut);margin:0 0 16px;font-style:italic;font-family:"Iowan Old Style",Palatino,Georgia,serif}
.st-p{font-family:"Iowan Old Style",Palatino,Georgia,serif;font-size:16.5px;line-height:1.72;margin:0 0 12px;color:var(--ink)}
.st-plink{display:inline;padding:0;margin:0;border:0;background:none;color:inherit;font:inherit;vertical-align:baseline;cursor:pointer;text-decoration:underline;text-decoration-color:color-mix(in srgb,var(--ac) 55%,transparent);text-decoration-thickness:1px;text-underline-offset:3px}
.st-plink:hover{color:var(--ac);text-decoration-color:currentColor}
.fn-ref{display:inline-block;font-family:system-ui,-apple-system,sans-serif;font-size:10.5px;font-weight:600;color:var(--ac);vertical-align:super;margin-left:1px;padding:0 3px;cursor:pointer;text-decoration:none}
.fn-ref:hover{text-decoration:underline}
.st-rec{display:flex;align-items:baseline;gap:8px;margin:-2px 0 18px;padding:2px 0;border:0;background:none;text-align:left;font-size:13px;line-height:1.5;color:var(--mut);cursor:pointer}
.st-rec svg{flex:0 0 12px;align-self:flex-start;margin-top:3px;color:var(--ac)}
.st-rec:hover,.st-recs summary:hover .st-rec{color:var(--ink)}
.st-rec-go{color:var(--ac)}
.st-recs{margin:-2px 0 18px}
.st-recs summary{list-style:none;cursor:pointer}
.st-recs summary::-webkit-details-marker{display:none}
.st-recs summary .st-rec{margin:0}
.st-recs summary .st-rec-go{display:inline-block;transition:transform 140ms ease}
.st-recs[open] summary .st-rec-go{transform:rotate(90deg)}
.st-recs .mstrip{margin-top:10px}
.st-pics{display:flex;flex-wrap:wrap;gap:16px;margin:8px 0 22px}
.st-pics figure{margin:0;flex:1 1 200px;max-width:320px}
.st-pics button{display:block;width:100%;padding:0;border:0;background:none;cursor:zoom-in}
.st-pics figure:only-child{max-width:560px;margin:0 auto;text-align:center}
.st-pics figure:only-child img{width:auto;max-width:100%;height:auto;max-height:520px;margin:0 auto}
.st-pics img{display:block;width:100%;height:260px;object-fit:cover;object-position:50% 25%;border-radius:4px}
.st-pics figcaption{margin-top:7px;font-size:12.5px;line-height:1.45;color:var(--mut);font-style:italic;font-family:"Iowan Old Style",Palatino,Georgia,serif}
.st-line{margin:-6px 0 20px;font-size:12.5px;line-height:1.9;color:var(--mut)}
.st-line button{padding:0;border:0;background:none;font:inherit;color:inherit;cursor:pointer}
.st-line button:hover{color:var(--ac);text-decoration:underline}
.st-line i{font-style:normal;opacity:.45;margin:0 6px}
.st-line .mid,.st-line.open .more{display:none}
.st-line.open .mid{display:inline}
.st-line .more button{text-decoration:underline dotted;text-underline-offset:3px}
#st-peek{position:fixed;z-index:200;display:flex;gap:10px;align-items:center;max-width:300px;padding:9px 13px 9px 9px;border-radius:12px;border:1px solid var(--line);background:var(--card);box-shadow:0 8px 28px #0003;font-size:12.5px;line-height:1.4;color:var(--mut);pointer-events:none}
#st-peek[hidden]{display:none}
#st-peek b,.mh-card b{display:block;font-size:13.5px;color:var(--ink)}
.pp-av{width:44px;height:44px;border-radius:50%;object-fit:cover;object-position:50% 22%;flex:0 0 44px;color:var(--mut);border:1px solid var(--line)}
.mh-card{display:flex;gap:10px;align-items:center;margin-top:6px;font-size:12px;line-height:1.4;color:var(--mut)}
.pp-row{display:flex;align-items:center;gap:10px;width:100%;text-align:left;color:var(--ink);padding:6px 10px;border-radius:12px;border:1px solid var(--line);background:var(--bg);font-size:13.5px;line-height:1.35;transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease}
.pp-row .ev-dot{margin-right:5px}
.pp-row b{font-weight:600}
.pp-row:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 6%,var(--bg))}
.pp-n{flex:1;min-width:0;overflow-wrap:anywhere}
.pp-nm{display:block}
.pp-n small,.pp-m{color:var(--mut);font-size:12px}
.pp-n small{display:block}
.pp-m{flex:none;white-space:nowrap;text-align:right;font-size:11.5px}
.pp-row .bflag-lead{margin-right:3px}
.pp-chip{display:inline-flex;align-items:center;gap:6px;vertical-align:middle}
.chip.pp-chip{padding:3px 11px 3px 3px}
.pp-chip img.ava-xs{object-fit:cover;object-position:50% 22%}
.per{margin:6px 0;min-height:44px;background:var(--card)}
.pl-ev{margin-bottom:7px}
.ev-row{margin-bottom:0}
.st-scene{margin:18px auto;max-width:440px}
.st-scene button{display:block;width:fit-content;max-width:100%;margin:0 auto;padding:0;border:0;background:none;cursor:zoom-in}
.st-scene img{display:block;width:auto;height:auto;max-width:100%;max-height:360px;margin:0 auto;border-radius:10px}
.st-scene figcaption{margin-top:6px;font-size:13px;color:var(--mut);text-align:center}
.st-scene small{display:block;font-size:11px;opacity:.8}
.st-scene small a{color:inherit}
.st-map{margin:16px 0;border:1px solid var(--line);border-radius:14px;overflow:hidden;background:var(--sea)}
.st-map svg{display:block;width:100%;height:auto}
.st-map-cap{padding:8px 14px;font-size:12.5px;color:var(--mut);background:var(--card);border-top:1px solid var(--line);display:flex;justify-content:space-between;align-items:center}
.st-quote{margin:16px 0;padding:14px 18px;border-left:3px solid var(--ac);background:color-mix(in srgb,var(--ac) 6%,var(--card));border-radius:0 12px 12px 0;font-family:"Iowan Old Style",Palatino,Georgia,serif;font-size:17px;line-height:1.6}
.st-quote cite{display:block;margin-top:6px;font-family:system-ui,-apple-system,sans-serif;font-style:normal;font-size:12px;color:var(--mut)}
.st-fn{margin-top:14px;padding-top:12px;border-top:1px dashed var(--line);font-size:12.5px;color:var(--mut)}
.st-fn summary{cursor:pointer;margin:0;padding:0;font:600 12.5px/1.6 system-ui,-apple-system,sans-serif}
.st-fn summary:hover{color:var(--ink)}
.st-fn ol{margin:6px 0 0;padding-left:20px;display:flex;flex-direction:column;gap:4px}
.st-fn li{scroll-margin-top:96px;border-radius:6px;padding:2px 4px;margin:0 -4px}
.st-fn li.flash{animation:jumpFlash 1.2s var(--ease-out)}
.st-fn a,.st-fn button{color:var(--ac);text-decoration:underline;font-size:12.5px;text-align:left}
.st-tree{margin:16px 0;border:1px solid var(--line);border-radius:14px;background:var(--card);overflow:hidden}
.st-tree figcaption{padding:10px 14px 0;font-size:11px;text-transform:uppercase;letter-spacing:.07em;color:var(--mut);font-weight:600}
.st-tree-scroll{overflow-x:auto}.st-tree canvas{display:block;margin:0 auto}
.st-tree .vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.st-tree-note{display:none;margin:0;padding:0 14px 10px;text-align:center;font-size:12px;color:var(--mut)}.st-tree.unsure .st-tree-note{display:block}
.st-tree-also{display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:8px 14px 12px;border-top:1px solid var(--line);font-size:12.5px;color:var(--mut)}
.st-tree-also .chip{margin:0}
.st-acts{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.st-stepnav{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:14px;padding-top:12px;border-top:1px dashed var(--line);flex-wrap:wrap}
.st-step{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:500;color:var(--mut);max-width:48%;text-align:left}
.st-step.next{margin-left:auto;text-align:right;color:var(--ac);font-weight:600}
.st-step:hover{color:var(--ac);text-decoration:underline}
.st-step span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
@media(max-width:860px){
  .st-wrap{grid-template-columns:minmax(0,1fr);gap:14px}
  .st-rail{position:static;max-height:none;max-width:100%;overflow-y:visible;flex-direction:row;overflow-x:auto;border-right:none;border-bottom:1px solid var(--line);padding:0 0 10px;gap:6px}
  .st-rail-h,.st-prog{display:none}
  .st-nav{flex:0 0 auto;max-width:240px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
}
/* timeline stories */
.tl-stories{display:flex;flex-direction:column;gap:14px;margin-top:12px}
.tl-st{display:grid;grid-template-columns:76px 1fr;gap:14px;padding:16px;border-radius:16px;border:1px solid var(--line);background:var(--card)}
.tl-st-yr{font-family:"Iowan Old Style",Palatino,Georgia,serif;font-size:22px;font-weight:700;color:var(--ac);line-height:1.1}
.tl-st-body h3{margin:0 0 6px;font-size:17px}
.tl-st-body p{margin:0 0 10px;font-size:14px;line-height:1.6;color:var(--ink)}
.tl-st-img{width:100%;max-height:190px;object-fit:cover;border-radius:10px;border:1px solid var(--line);margin-bottom:10px;cursor:zoom-in;display:block}
.tl-st-foot{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;padding-top:10px;margin-top:6px;border-top:1px solid var(--line)}
.tl-st-ppl{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;font-size:12.5px;color:var(--mut)}
.tl-st-ch{font-size:12.5px;font-weight:600;color:var(--ac);white-space:nowrap;padding:0;background:none;border:none;margin-left:auto}
.tl-st-ch:hover{text-decoration:underline}
@media(max-width:600px){.tl-st{grid-template-columns:1fr;gap:6px}}
/* place zoom toast */
#map-toast{position:fixed;z-index:8;top:calc(max(12px,env(safe-area-inset-top)) + 58px);left:50%;transform:translateX(-50%);background:var(--card);border:1px solid var(--line);box-shadow:0 8px 28px #00000024;border-radius:999px;padding:7px 14px;font-size:13px;color:var(--ink);display:flex;align-items:center;gap:10px;max-width:calc(100vw - 28px)}
#map-toast[hidden]{display:none}
#map-toast button{font-size:16px;line-height:1;color:var(--mut);padding:0 2px}
#map-toast button:hover{color:var(--ink)}
/* place inspector upgrades & multi-path kinship */
.pl-filter{width:100%;padding:8px 12px;border-radius:11px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font-size:13.5px;margin:10px 0 8px}
.pl-tabs{display:flex;gap:6px;margin:8px 0 10px}
.pl-tabs button{flex:1;padding:6px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg);font-size:12.5px;font-weight:500;color:var(--mut)}
.pl-tabs button.on{background:var(--ac);color:var(--aci);border-color:var(--ac)}
.mp-btn{margin-top:8px;padding:4px 10px;border-radius:999px;border:1px solid var(--line);background:var(--bg);font-size:12px;color:var(--ac);font-weight:500}
.mp-btn:hover{border-color:var(--ac)}
.mp-list{margin-top:8px;display:flex;flex-direction:column;gap:8px;padding:10px;border-radius:12px;background:var(--bg);border:1px solid var(--line)}
.mp-row{display:flex;flex-direction:column;gap:4px;padding-bottom:8px;border-bottom:1px dashed var(--line)}
.mp-row:last-child{padding-bottom:0;border-bottom:none}
#askbtn{display:inline-flex;align-items:center;gap:5px}
#askbtn .sp{color:var(--ac);font-size:13.5px;line-height:1}#askbtn.on .sp{color:inherit}
#askpanel,#ffpop,#find{position:fixed;z-index:10;top:calc(max(12px,env(safe-area-inset-top)) + 54px);right:10px;bottom:10px;width:min(500px,calc(100vw - 20px));background:var(--card);border:1px solid var(--line);border-radius:22px;box-shadow:0 12px 44px #00000033;display:flex;flex-direction:column;overflow:hidden;opacity:0;visibility:hidden;pointer-events:none;transform:translateX(calc(100% + 24px));transition:transform 300ms var(--ease-out),opacity 200ms var(--ease-out),visibility 0s linear 300ms;will-change:transform,opacity}
#askpanel.on,#ffpop.on,#find.on{opacity:1;visibility:visible;pointer-events:auto;transform:translateX(0);transition:transform 320ms var(--ease-out),opacity 220ms var(--ease-out),visibility 0s}
@media(max-width:1159px){body.ask-open #panel{right:10px;width:min(500px,calc(100vw - 20px))}}
.ask-hd{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:14px 16px 12px;border-bottom:1px solid var(--line)}
.ask-hd h2{font-size:20px;display:flex;align-items:center;gap:6px}
.ask-hd .ask-sub{font-size:12px;color:var(--mut)}
.ask-log{flex:1;overflow:auto;padding:14px 16px;display:flex;flex-direction:column;gap:12px;overscroll-behavior:contain}
.ask-msg{max-width:94%;padding:10px 13px;border-radius:16px;font-size:14px;line-height:1.55;overflow-wrap:break-word}
.ask-msg.u{align-self:flex-end;background:var(--ac);color:var(--aci);border-bottom-right-radius:5px}
.ask-msg.m{align-self:flex-start;background:var(--bg);border:1px solid var(--line);color:var(--ink);border-bottom-left-radius:5px;width:94%}
.ask-msg.m p{margin:0 0 8px}.ask-msg.m p:last-child{margin-bottom:0}
.ask-msg.m h3,.ask-msg.m h4{font-family:var(--serif);font-weight:500;margin:12px 0 5px;line-height:1.25;color:var(--ink)}
.ask-msg.m h3{font-size:16.5px}.ask-msg.m h4{font-size:15px}
.ask-msg.m h3:first-child,.ask-msg.m h4:first-child{margin-top:0}
.ask-msg.m ul,.ask-msg.m ol{margin:4px 0 9px 19px;padding:0}.ask-msg.m li{margin:4px 0}
.ask-msg.m blockquote{margin:6px 0 8px;padding:4px 10px;border-left:2px solid var(--ac);color:var(--mut);font-size:13.5px}
.ask-msg.m hr{border:0;border-top:1px solid var(--line);margin:10px 0}
.ask-msg.m code{font:500 12.5px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--card);border:1px solid var(--line);border-radius:5px;padding:1px 5px}
.ask-msg .pchip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--ac);background:color-mix(in srgb,var(--ac) 11%,var(--card));color:var(--ink);border-radius:999px;padding:1px 9px 1px 2px;font-size:12.5px;font-weight:500;margin:1px 2px;vertical-align:baseline;cursor:pointer;line-height:1.35;transition:background-color var(--dur-fast) ease,color var(--dur-fast) ease,transform 120ms var(--ease-out)}
.ask-msg .pchip:hover{background:var(--ac);color:var(--aci)}
.ask-msg .pchip:active{transform:scale(.95)}
.ask-msg.err{border-color:#b4572f;color:#b4572f}
.ask-trace{margin:0 0 8px;border:1px solid var(--line);border-radius:12px;background:var(--card);padding:6px 10px;font-size:12.5px}
.ask-trace summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:7px;color:var(--mut);font:500 12.5px system-ui,sans-serif;margin:0;user-select:none}
.ask-trace summary>span:not(.ask-spin):not(.ask-ok):not(.ask-chev){min-width:0;overflow-wrap:break-word}
.ask-trace summary::-webkit-details-marker{display:none}
.ask-trace summary .ask-chev{margin-left:auto;font-size:11px;flex-shrink:0;transition:transform .15s}
.ask-trace[open] summary .ask-chev{transform:rotate(180deg)}
.ask-step-list{display:grid;gap:6px;margin-top:7px;padding-top:7px;border-top:1px solid var(--line)}
.ask-step{display:flex;align-items:flex-start;justify-content:space-between;flex-wrap:wrap;gap:2px 10px;font-size:12px;line-height:1.4;color:var(--ink)}
.ask-step .st-l{display:flex;align-items:flex-start;gap:6px;flex:1 1 150px;min-width:0;overflow-wrap:break-word}
.ask-step .st-l .ask-ok{margin-top:2px}
.ask-step .st-l .ask-spin{margin-top:3px}
.ask-step .st-r{color:var(--mut);font-size:11.5px;margin-left:auto;text-align:right;max-width:100%;overflow-wrap:break-word}
.ask-think-txt{margin-top:6px;padding-top:6px;border-top:1px solid var(--line);color:var(--mut);font-size:12px;line-height:1.45;white-space:pre-wrap;max-height:140px;overflow:auto}
@keyframes askSpin{to{transform:rotate(360deg)}}
.ask-spin{display:inline-block;width:11px;height:11px;border:1.6px solid var(--line);border-top-color:var(--ac);border-radius:50%;animation:askSpin .7s linear infinite;flex-shrink:0}
.ask-ok{color:var(--ac);font-weight:700;font-size:12px;line-height:1;flex-shrink:0}
.ask-live{display:flex;align-items:center;gap:8px;color:var(--mut);font-size:13px;padding:2px 0}
.ask-msg.m.streaming>:last-child::after{content:"▍";display:inline-block;margin-left:2px;color:var(--ac);animation:askPulse .9s infinite ease-in-out}
.ask-starters{display:grid;gap:7px;margin-top:4px}
.ask-starters button{text-align:left;padding:9px 12px;border-radius:12px;border:1px solid var(--line);background:var(--bg);font-size:13.5px;line-height:1.35;color:var(--ink);transition:border-color var(--dur-fast) ease,background-color var(--dur-fast) ease,transform 140ms var(--ease-out)}
.ask-starters button:hover{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 8%,var(--bg));transform:translateX(2px)}
.ask-starters button:active{transform:scale(.985)}
.ask-ft{padding:10px 12px;border-top:1px solid var(--line);display:flex;gap:8px;align-items:flex-end;background:var(--card)}
.ask-quote{display:flex;align-items:flex-start;gap:8px;margin:0;padding:9px 12px 0;border-top:1px solid var(--line);background:var(--card)}
.ask-quote[hidden]{display:none}
.ask-quote+.ask-ft{border-top:0}
.ask-quote-t{flex:1;min-width:0;border-left:2px solid var(--ac);padding:1px 0 1px 9px;font-size:12.5px;line-height:1.4;color:var(--mut)}
.ask-quote-t b{display:block;color:var(--ink);font-weight:500}
.ask-quote-t span,.ask-msg .ask-q span{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.ask-quote .ib{flex-shrink:0}
.ask-msg .ask-q{border-left:2px solid currentColor;padding-left:8px;margin-bottom:6px;font-size:12.5px;line-height:1.4;opacity:.8}
.ask-msg .ask-q b{display:block;font-weight:600}
.ask-stopped{color:var(--mut);font-size:12.5px;margin-top:6px}
.ask-retry{margin:8px 0 0}
#selask{position:fixed;z-index:12;display:inline-flex;align-items:center;gap:5px;padding:7px 13px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink);font-size:13.5px;font-weight:500;box-shadow:0 6px 20px #00000040;white-space:nowrap}
#selask[hidden]{display:none}
#selask .sp{color:var(--ac)}
.ask-ft textarea{flex:1;resize:none;max-height:110px;min-height:40px;padding:9px 12px;border-radius:14px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:inherit;font-size:14.5px;line-height:1.35;outline:none;transition:border-color var(--dur-fast) ease}
.ask-ft textarea:focus{border-color:var(--ac)}
.ask-ft .ask-send{width:40px;height:40px;border-radius:50%;background:var(--ac);color:var(--aci);display:grid;place-items:center;font-size:17px;flex-shrink:0;transition:transform 140ms var(--ease-out),opacity 150ms ease}
.ask-ft .ask-send:hover:not(:disabled){transform:scale(1.06)}
.ask-ft .ask-send:active:not(:disabled){transform:scale(.93)}
.ask-ft .ask-send:disabled{opacity:.45;cursor:default}
@keyframes askPulse{0%,80%,100%{opacity:.25}40%{opacity:1}}
@keyframes viewIn{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:none}}
@keyframes stageIn{from{opacity:0;transform:scale(.988)}to{opacity:1;transform:none}}
@keyframes fadeUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes panelBodyIn{from{opacity:0;transform:translateX(8px)}to{opacity:1;transform:none}}
@keyframes fanCellIn{from{opacity:0}to{opacity:1}}
@keyframes pinPop{from{opacity:0;transform:scale(.5)}to{opacity:1;transform:scale(1)}}
@keyframes barGrow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes lbPop{from{opacity:0;transform:scale(.94)}to{opacity:1;transform:none}}
@keyframes lbSlideR{from{opacity:0;transform:translateX(26px) scale(.98)}to{opacity:1;transform:none}}
@keyframes lbSlideL{from{opacity:0;transform:translateX(-26px) scale(.98)}to{opacity:1;transform:none}}
@keyframes jumpFlash{0%{background:color-mix(in srgb,var(--ac) 20%,transparent)}100%{background:transparent}}
@keyframes legendIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.ask-dots span{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--mut);margin:0 2px;animation:askPulse 1.2s infinite ease-in-out}
.ask-dots span:nth-child(2){animation-delay:.2s}.ask-dots span:nth-child(3){animation-delay:.4s}
@media(max-width:860px){
 .kbd,.s-lbl{display:none}
 #open{padding:7px 11px}
 #home{padding:5px 9px;font-size:16.5px}
 #mebtn{padding:5px 9px;font-size:13px}
 #melbl{max-width:108px}
 #mepop{left:10px;top:calc(max(10px,env(safe-area-inset-top)) + 52px)}
 #askbtn .ask-lbl,#ffbtn .ff-lbl{display:none}
 #askpanel,#ffpop,#find{top:auto;left:0;right:0;bottom:0;width:auto;max-width:none;height:82vh;border-radius:22px 22px 0 0;z-index:11;transform:translateY(100%)}
 #askpanel.on,#ffpop.on,#find.on{transform:translateY(0)}
 .ask-ft textarea{font-size:16px}
 .stats{grid-template-columns:1fr;gap:8px}
 #v-places .legend{top:62px;bottom:auto;left:10px;right:10px;max-width:none}
 #v-places .dock{flex-wrap:wrap;justify-content:center;gap:6px}
 #v-places .dock .pill button{padding:6px 10px;font-size:13px}
 #mjourlbl,#mplaylbl{display:none}
 #maptime{top:auto;bottom:calc(max(8px,env(safe-area-inset-bottom)) + 114px);padding:5px 8px 5px 12px;gap:7px}
 #maptime .mt-yr{font-size:17px;min-width:44px}
 #maptime .mt-cnt{display:none}
 #maphover{display:none!important}
 header{grid-template-columns:1fr auto;top:max(10px,env(safe-area-inset-top));left:10px;right:10px}
 nav{position:fixed;z-index:6;left:8px;right:8px;bottom:max(8px,env(safe-area-inset-bottom))}
 nav .pill{justify-content:space-between;width:100%}nav .pill button{padding:7px 8px;font-size:13px;flex:1;justify-content:center;text-align:center}
 .dock{bottom:calc(max(8px,env(safe-area-inset-bottom)) + 56px)}
 .zoombar{display:none}
 #opts,#mapopts{bottom:calc(max(8px,env(safe-area-inset-bottom)) + 110px)}
 .tools{bottom:calc(max(8px,env(safe-area-inset-bottom)) + 56px);gap:6px}.tools .pill button,.tools .pill select{padding:5px 9px;font-size:13px}
 #v-tree .legend{top:62px;bottom:auto;left:10px;right:10px;display:flex;align-items:center;gap:8px;padding:5px 8px}
 #v-tree .legend .leg-hd{margin:0;flex-shrink:0}
 #v-tree .legend .leg-btn{width:auto;padding:4px 8px;border-color:var(--line);border-radius:999px;font-size:12px}
 #v-tree .legend .leg-btn .leg-k{display:none}
 #v-tree .legend .leg-menu{top:calc(100% + 6px);bottom:auto;transform-origin:top left;transform:translateY(-6px) scale(.97)}
 #v-tree .legend .leg-menu.on{transform:translateY(0) scale(1)}
 #v-tree .legend .leg-items{display:flex;align-items:center;gap:10px;overflow-x:auto;scrollbar-width:none;white-space:nowrap;min-width:0;flex:1}
 #v-tree .legend .leg-items::-webkit-scrollbar{display:none}
 #v-tree .legend .leg-items span{flex-shrink:0;gap:6px;font-size:12px}
 #v-tree .legend .leg-items button.leg-f{flex-shrink:0;width:auto;margin:0;padding:3px 7px;font-size:12px}
 #v-tree .legend .leg-h,#v-tree .legend .leg-tip,#v-tree .legend .leg-foot{display:none}
 .ggrid{grid-template-columns:repeat(auto-fill,minmax(145px,1fr));gap:10px}
 .gcard img{height:130px}
 #panel{top:auto;left:0;right:0;bottom:0;width:auto;max-height:80%;border-radius:22px 22px 0 0;z-index:11;transform:translateY(100%)}
 #panel.on{transform:translateY(0)}
 body.ask-open #panel{right:0;width:auto}
 .ev{grid-template-columns:52px 1fr;gap:8px}.ev .yr{font-size:19px}.scroll{padding-bottom:150px}
 #v-timeline{padding-right:52px}
 #tlscrub{right:6px;top:72px;bottom:calc(max(8px,env(safe-area-inset-bottom)) + 68px);width:44px}
 #ts-ticks span{font-size:9.5px;right:11px}#ts-tip{right:48px}
}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
</style></head><body>
<header>
 <div class="pill h-l"><button id="home">Family Tree</button><button id="mebtn" aria-expanded="false" aria-controls="mepop" title="View as &amp; language settings"><span id="melbl">As: …</span> <span class="chev">&#9662;</span></button></div>
 <nav><div class="pill" id="tabs"></div></nav>
 <div class="h-r">
  <div class="pill"><button id="open" aria-expanded="false" aria-controls="find" aria-label="Search"><svg class="ico" style="width:16px;height:16px" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.6"/><path d="M10.5 10.5L14 14"/></svg><span class="s-lbl" id="srchlbl">Search</span><kbd class="kbd">/</kbd></button><button id="askbtn" aria-expanded="false" aria-controls="askpanel" title="Ask questions about the family tree"><span class="sp">&#10022;</span><span class="ask-lbl" id="asklbl">Ask</span></button><button id="ffbtn" aria-expanded="false" aria-controls="ffpop" aria-label="Fun facts" title="Fun facts"><svg class="ico" style="width:15px;height:15px" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5.5 11.2c-.3-1.2-1.8-2.2-1.8-4.4a4.3 4.3 0 1 1 8.6 0c0 2.2-1.5 3.2-1.8 4.4"/><path d="M6 11.5h4M6.5 13.8h3"/></svg><span class="ff-lbl" id="ffbtn-lbl">Facts</span></button></div>
 </div>
</header>
<div id="mepop" role="dialog" aria-label="View relationships as">
 <div class="og-l" id="me-t">View relationships as</div>
 <div class="sm mut" id="me-sub" style="margin-top:-4px">Pick yourself or any relative to see how everyone connects to you.</div>
 <div class="fwrap"><input id="meq" placeholder="Search any name…" autocomplete="off" style="padding:8px 28px 8px 11px;font-size:14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);width:100%"><button class="fclr" id="meqx" hidden aria-label="Clear">&times;</button></div>
 <div id="mehits"></div>
 <div id="me-rst-wrap" hidden><button class="chip" id="me-rst-btn" data-me="__ROOT__" style="margin:0">Reset</button></div>
 <div class="og" style="border-top:1px solid var(--line);padding-top:10px;margin-top:2px"><div class="og-l" id="l-lang">Language</div><div class="seg-row" id="opt-lang"><button data-lang="en">English</button><button data-lang="es">Español</button></div></div>
 <div class="me-sep"><button class="me-row" id="me-story" hidden><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 3.5h4.2a1.8 1.8 0 0 1 1.3.6 1.8 1.8 0 0 1 1.3-.6h4.2v9H9.3a1.8 1.8 0 0 0-1.3.6 1.8 1.8 0 0 0-1.3-.6H2.5z"/></svg><span id="me-story-lbl">Family Story</span><span class="me-chev" aria-hidden="true">&#8250;</span></button><button class="me-row" data-welcome="1" id="me-welc" hidden><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="8" r="6.25"/><path d="M8 7.2v3.6M8 4.8h.01"/></svg><span id="me-welc-lbl">Welcome guide</span><span class="me-chev" aria-hidden="true">&#8250;</span></button><button class="me-row" data-privacy="1" id="me-priv"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.75L13 3.8v3.7c0 3.25-2.1 5.75-5 6.75-2.9-1-5-3.5-5-6.75V3.8L8 1.75z"/></svg><span id="me-priv-lbl">Data privacy</span><span class="me-chev" aria-hidden="true">&#8250;</span></button></div>
 <div id="me-auth" hidden style="border-top:1px solid var(--line);padding-top:8px;display:flex;justify-content:space-between;align-items:center;gap:8px"><span id="me-email" class="sm mut" style="overflow:hidden;text-overflow:ellipsis"></span><button class="chip" id="signout" style="margin:0;flex-shrink:0">Sign out</button></div>
</div>
<main>
<section class="view" id="v-tree"><canvas class="stage-cv" id="fan-cv" role="img" aria-label="Ancestor chart"></canvas><svg class="stage" id="fan" aria-hidden="true"><g id="fang"></g></svg><div id="tree-tip" aria-hidden="true"></div><div class="legend" id="legend"></div>
 <div id="opts" role="dialog" aria-label="Display options">
  <div class="og">
   <div class="og-h"><span class="og-l" id="l-gens">Generations</span><span class="og-val" id="gen-val"></span></div>
   <div class="gspark" id="gspark" aria-hidden="true"></div>
   <input type="range" id="genslider" min="1" max="20" value="10" aria-label="Generations shown">
   <div class="gscale" id="gscale"><span id="gen-min">1 gen</span><span id="gen-max"></span></div>
  </div>
  <div class="og"><div class="og-l" id="l-gaps">Research gaps</div><div class="seg-row" id="opt-gaps"></div></div>
  <div class="og" id="opt-br-wrap" hidden><div class="og-l" id="l-ext">Extended family</div><div class="seg-row" id="opt-fam"></div></div>
 </div>
 <div class="dock">
  <div class="pill" id="whodock" role="group" aria-label="Whose tree"></div>
  <div class="pill" id="layout" role="group" aria-label="Chart layout"><button data-ly="radial" class="on"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"><path d="M2 12A6 6 0 0 1 14 12"/><path d="M4.5 12A3.5 3.5 0 0 1 11.5 12"/><path d="M8 6v2.5M4.2 7.6l1.7 1.7M11.8 7.6l-1.7 1.7"/><circle cx="8" cy="12" r="1.4" fill="currentColor" stroke="none"/></svg><span id="ly-fan">Fan</span></button><button data-ly="tree"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><rect x="1.2" y="6.2" width="4.2" height="3.6" rx="1"/><rect x="10.6" y="2.2" width="4.2" height="3.6" rx="1"/><rect x="10.6" y="10.2" width="4.2" height="3.6" rx="1"/><path d="M5.4 8h2.6M8 4v8M8 4h2.6M8 12h2.6"/></svg><span id="ly-tree">Classic</span></button></div>
  <div class="pill"><button id="optbtn" aria-expanded="false" aria-controls="opts"><span class="dot"></span><span id="optlbl">Display</span> <span class="chev">&#9662;</span></button></div>
 </div>
 <div class="zoombar"><div class="pill"><button data-z="fan:0.8" aria-label="Zoom out">&minus;</button><button id="fit">Fit</button><button data-z="fan:1.25" aria-label="Zoom in">+</button></div></div>
</section>
<section class="view scroll" id="v-records"><div class="col" id="records"></div></section>
<section class="view scroll" id="v-timeline"><div class="col" id="timeline"></div></section>
<section class="view" id="v-places"><canvas class="stage-cv" id="map-cv" role="img" aria-label="Map of birthplaces"></canvas><svg class="stage" id="map" aria-hidden="true"></svg>
 <div id="maphover" aria-hidden="true"></div>
 <div id="maptime" role="region" aria-label="Time-lapse playback">
  <button class="mt-btn" id="mt-play" aria-label="Play or pause">&#9646;&#9646;</button>
  <span class="mt-yr" id="mt-yr">1850</span>
  <input type="range" id="mt-scrub" min="1550" max="2000" step="10" value="2000" aria-label="Time-lapse year">
  <span class="mt-cnt" id="mt-cnt"></span>
  <button class="mt-spd" id="mt-spd" aria-label="Playback speed" title="Playback speed">1&times;</button>
  <button class="mt-x" id="mt-x" aria-label="Exit time-lapse">&times;</button>
 </div>
 <div class="legend" id="mapnote"></div>
 <div id="map-toast" hidden></div>
 <div id="mapopts" role="dialog" aria-label="Map filters">
  <div class="og"><div class="og-l" id="l-mbr">Family branch</div><div class="seg-row wrap" id="m-branch"></div><div class="fwrap"><input id="mq" placeholder="Or search any person's line…" autocomplete="off" style="width:100%;padding:7px 28px 7px 11px;font-size:13px;border-radius:10px;border:1px solid var(--line);background:var(--bg)"><button class="fclr" id="mqx" hidden aria-label="Clear">&times;</button></div><div id="m-hits" hidden></div></div>
  <div class="og">
   <div class="og-h"><span class="og-l" id="l-mborn">Born between</span><span class="og-val" id="m-yrval"></span></div>
   <div class="gspark" id="m-spark" aria-hidden="true"></div>
   <div class="drange"><div class="dr-track"></div><div class="dr-fill" id="dr-fill"></div><input type="range" id="yrmin" min="1500" max="2000" step="25" value="1500" aria-label="Born from year"><input type="range" id="yrmax" min="1500" max="2000" step="25" value="2000" aria-label="Born to year"></div>
   <div class="gscale" id="m-yrscale"><span>1500</span><span>1750</span><span>2000</span></div>
  </div>
  <div class="og"><div class="og-l" id="l-msh">Places shown</div><div class="seg-row" id="m-front"></div></div>
  <div class="og"><div class="og-l" id="l-mlay">Map layers</div><div class="seg-row wrap" id="m-layers"></div></div>
  <div class="og" id="m-rst-wrap" hidden><div class="seg-row"><button id="m-rst">Reset filters</button></div></div>
 </div>
 <div class="dock">
  <div class="pill" id="regions" role="group" aria-label="Map region"></div>
  <div class="pill">
   <button id="mjourbtn" aria-pressed="true" title="Show family migration journeys"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M2.5 11.5Q8 2.5 13.5 9.5"/><circle cx="2.5" cy="11.5" r="1.4" fill="currentColor" stroke="none"/><circle cx="13.5" cy="9.5" r="1.4" fill="currentColor" stroke="none"/></svg><span id="mjourlbl">Journeys</span></button>
   <button id="mplaybtn" aria-pressed="false" title="Play through time"><svg class="ico" viewBox="0 0 16 16" fill="currentColor"><path d="M4.5 3.2v9.6l8-4.8z"/></svg><span id="mplaylbl">Play</span></button>
   <button id="moptbtn" aria-expanded="false" aria-controls="mapopts"><span class="dot"></span><span id="moptlbl">Filters</span> <span class="chev">&#9662;</span></button>
  </div>
 </div>
 <div class="zoombar"><div class="pill"><button data-z="map:0.7" aria-label="Zoom out">&minus;</button><button id="mfit">Fit</button><button data-z="map:1.4" aria-label="Zoom in">+</button></div></div></section>
<section class="view scroll" id="v-overview"><div class="col" id="overview"></div></section>
</main>
<aside id="panel" aria-label="Person details"></aside>
<div id="tlscrub" role="slider" aria-label="Jump to year" tabindex="0"><div class="ts-rail"></div><div id="ts-ticks"></div><div id="ts-thumb"></div><div id="ts-tip"></div></div>
<aside id="askpanel" role="dialog" aria-label="Ask the Family Tree">
 <div class="ask-hd">
  <div><h2><span style="color:var(--ac)">&#10022;</span> <span id="ask-t">Ask the Tree</span></h2><div class="ask-sub" id="ask-sub"></div></div>
  <div style="display:flex;gap:6px;align-items:center"><button class="chip" id="ask-clr" style="margin:0" hidden>Clear</button><button class="ib" id="ask-x" aria-label="Close">&times;</button></div>
 </div>
 <div class="ask-log" id="ask-log"></div>
 <div class="ask-quote" id="ask-quote" hidden></div>
<form class="ask-ft" id="ask-form">
  <textarea id="ask-in" rows="1" placeholder="Ask anything about the family…"></textarea>
  <button class="ask-send" id="ask-send" type="submit" aria-label="Send">&#8593;</button>
 </form>
</aside>
<aside id="ffpop" role="dialog" aria-label="Fun facts"></aside>
<aside id="find" role="dialog" aria-label="Search">
 <div class="ask-hd">
  <div><h2><svg class="ico" style="width:18px;height:18px;color:var(--ac)" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.6"/><path d="M10.5 10.5L14 14"/></svg> <span id="find-t">Search</span></h2><div class="ask-sub" id="find-sub">Names, towns, years, or jobs</div></div>
  <button class="ib" id="find-x" aria-label="Close">&times;</button>
 </div>
 <div class="find-bar"><input id="q" placeholder="Search a name, town, or year" autocomplete="off"></div>
 <div id="hits"></div>
</aside>
<div id="priv" role="dialog" aria-modal="true" aria-labelledby="priv-t"><div id="priv-box"></div></div>
<div id="welcome" role="dialog" aria-modal="true" aria-labelledby="welcome-t"><div id="welcome-box"></div></div>
<div id="lb" role="dialog" aria-modal="true" aria-label="Image viewer"><div class="lb-top"><span id="lb-cnt" class="sm" style="opacity:.75"></span><div class="lb-z"><button class="lb-btn" id="lb-zo" aria-label="Zoom out">&minus;</button><button class="lb-btn" id="lb-zr" aria-label="Reset zoom">100%</button><button class="lb-btn" id="lb-zi" aria-label="Zoom in">+</button></div><button class="lb-btn" id="lb-x" aria-label="Close">&times; Close</button></div><div id="lb-body"><div id="lb-stage"><button class="lb-nav" id="lb-prev" aria-label="Previous">&lsaquo;</button><div id="lb-wrap"><img id="lb-img" alt="" draggable="false"><div id="lb-box" hidden></div></div><button class="lb-nav" id="lb-next" aria-label="Next">&rsaquo;</button></div><aside id="lb-side" hidden aria-label="Document inspector"></aside></div><div class="lb-cap"><div id="lb-title" style="font-size:15px"></div><div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:center"><button class="lb-btn" id="lb-who" hidden></button><a class="lb-btn" id="lb-open" target="_blank" rel="noopener noreferrer">Open original &#8599;</a><a class="lb-btn" id="lb-ext" target="_blank" rel="noopener noreferrer" hidden>Original archive &#8599;</a></div></div></div>
<script>
const D=__DATA__,N=D.N,S=D.S,GAL=D.G||[],TH=new Set(D.TH||[]),C=D.C||{},ANNOT=D.A||{},STORY=D.ST||null,$=id=>document.getElementById(id),ids=Object.keys(N);
for(let _k=0;_k<ids.length;_k++){const _n=N[ids[_k]];if(!_n.pa)_n.pa=[];if(!_n.sp)_n.sp=[];if(!_n.no)_n.no=[];if(!_n.s)_n.s=[];if(_n.bp===undefined)_n.bp='';if(_n.bt===undefined)_n.bt='';if(_n.dt===undefined)_n.dt='';if(_n.bd===undefined)_n.bd='';if(_n.dd===undefined)_n.dd='';if(_n.bur===undefined)_n.bur='';if(_n.pl===undefined)_n.pl=null;if(_n.ll===undefined)_n.ll=null;if(_n.b===undefined)_n.b=null;if(_n.d===undefined)_n.d=null}
for(const _sk in S){if(S[_sk].u===undefined)S[_sk].u=''}
const th=u=>TH.has(u)?'thumbs/'+u.replace(/\.[^.]+$/i,'.jpg'):u;
const safeHref=u=>/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(String(u||''))&&!String(u||'').includes('..')?String(u):'';
const REDUCED=()=>matchMedia('(prefers-reduced-motion:reduce)').matches;
const easeOut=t=>1-Math.pow(1-t,3);
function syncSlider(pill,instant){
  if(!pill)return;
  const on=pill.querySelector('button.on');
  let bg=pill.querySelector('.pill-bg');
  if(!on){if(bg)bg.style.opacity='0';return}
  pill.classList.add('has-slider');
  if(!bg){bg=document.createElement('span');bg.className='pill-bg';bg.setAttribute('aria-hidden','true');pill.prepend(bg)}
  const snap=instant||REDUCED()||!pill._slInit;
  if(snap)pill.classList.add('no-anim');
  bg.style.width=on.offsetWidth+'px';
  bg.style.transform=`translateX(${on.offsetLeft}px)`;
  bg.style.opacity='1';
  if(snap){void bg.offsetWidth;pill.classList.remove('no-anim');pill._slInit=true}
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
const fold=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
let lang='en';
try{const sl=localStorage.getItem('ft_lang');if(sl==='en'||sl==='es')lang=sl;else{const nav=(navigator.languages&&navigator.languages.length?navigator.languages:[navigator.language||'']).map(x=>String(x||''));if(nav.some(x=>/^es\b/i.test(x)))lang='es'}}catch{}
const tr=(en,es)=>lang==='es'?es:en;
const stLbl=st=>lang!=='es'?st:({confirmed:'confirmado',probable:'probable',inferred:'inferido','public tree':'árbol público',unproven:'sin confirmar'}[st]||st);
const _medCache=new Map();
const _MON_ES={january:'enero',february:'febrero',march:'marzo',april:'abril',may:'mayo',june:'junio',july:'julio',august:'agosto',september:'septiembre',october:'octubre',november:'noviembre',december:'diciembre',jan:'ene',feb:'feb',mar:'mar',apr:'abr',jun:'jun',jul:'jul',aug:'ago',sep:'sep',sept:'sep',oct:'oct',nov:'nov',dec:'dic'};
function medTitle(t){
  const raw=String(t??'');
  if(lang!=='es'||!raw)return raw;
  if(_medCache.has(raw))return _medCache.get(raw);
  let s=raw
    .replace(/\s+[—–-]\s+Family portrait\b/gi,' — Retrato familiar')
    .replace(/\s+[—–-]\s+profile photo\b/gi,' — Foto de perfil')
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
const migTag=meta=>{if(!meta||(meta.st!=='inferred'&&meta.st!=='probable'))return '';const lbl=meta.st==='inferred'?tr('Inferred','Inferido'):tr('Probable','Probable');return `<span class="tag ${cls(meta.st)}"${meta.ba?` title="${esc(meta.ba)}"`:''}>${esc(lbl)}</span>`};
const life=n=>n.lv?(n.bt?`${tr('born','n.')} ${n.bt}`:''):n.bt&&n.dt?`${n.bt} - ${n.dt}`:n.bt?`${tr('born','n.')} ${n.bt}`:n.dt?`${tr('died','f.')} ${n.dt}`:'';
const _MON_NUM={jan:1,january:1,feb:2,february:2,mar:3,march:3,apr:4,april:4,may:5,jun:6,june:6,jul:7,july:7,aug:8,august:8,sep:9,sept:9,september:9,oct:10,october:10,nov:11,november:11,dec:12,december:12};
function parseDate(s,yrFallback){
  const raw=String(s||'').trim();
  if(/^(?:before|after|between|from)\b/i.test(raw))return null;
  if(/\d{4}\s*[-–]\s*\d{4}/.test(raw))return null;
  const q=/^(?:c\.|c\d|about|abt\.?|circa)\b/i.test(raw)||/\bbapti[sz]/i.test(raw);
  let m=raw.match(/\b(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{3,4})\b/);
  if(m&&_MON_NUM[m[2].toLowerCase()])return {y:+m[3],m:_MON_NUM[m[2].toLowerCase()],d:+m[1],q};
  m=raw.match(/\b([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{3,4})\b/);
  if(m&&_MON_NUM[m[1].toLowerCase()])return {y:+m[3],m:_MON_NUM[m[1].toLowerCase()],d:+m[2],q};
  m=raw.match(/\b([A-Za-z]+)\.?\s+(\d{3,4})\b/);
  if(m&&_MON_NUM[m[1].toLowerCase()])return {y:+m[2],m:_MON_NUM[m[1].toLowerCase()],d:null,q};
  const ym=raw.match(/\b(\d{3,4})\b/);
  const y=ym?+ym[1]:(yrFallback||null);
  return y?{y,m:null,d:null,q}:null;
}
const _LOC_FMT={};
function _getDateFmt(hasDay){
  const nav=(typeof navigator!=='undefined'&&navigator.language)?navigator.language:'';
  const loc=lang==='es'?(/^es\b/i.test(nav)?nav:'es'):(nav&&!/^es\b/i.test(nav)?nav:'en-US');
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
  const raw=String(s||'').trim();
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
  let rx=rest.match(/^(\d{1,2})\s+([A-Za-z]+)\.?\s+(\d{3,4})$/);
  if(rx&&_MON_NUM[rx[2].toLowerCase()]){d=+rx[1];m=_MON_NUM[rx[2].toLowerCase()];y=+rx[3]}
  else if((rx=rest.match(/^([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{3,4})$/))&&_MON_NUM[rx[1].toLowerCase()]){m=_MON_NUM[rx[1].toLowerCase()];d=+rx[2];y=+rx[3]}
  else if((rx=rest.match(/^([A-Za-z]+)\.?\s+(\d{3,4})$/))&&_MON_NUM[rx[1].toLowerCase()]){m=_MON_NUM[rx[1].toLowerCase()];y=+rx[2]}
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
function rel(i){const base=me||ROOT,ck=lang+':'+base+':'+i;if(ck in relCache)return relCache[ck];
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
  }return relCache[ck]=t}
function toggleMePop(on){
  const el=$('mepop'),btn=$('mebtn');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next)toggleFfPop(false);
  el.classList.toggle('on',next);btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next);
  if(next){$('meq').value='';meHits();$('meq').focus()}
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
    if(showMs)msl.textContent=tr(`${first(sm)}'s Family Story`,`Historia familiar de ${first(sm)}`);
  }
}
function meHits(){
  const raw=$('meq').value,words=fold(raw.trim()).split(/\s+/).filter(Boolean);
  $('meqx').hidden=!raw;
  if(!words.length){$('mehits').innerHTML='';return}
  const hay=getHay(),l=[];
  for(let idx=0;idx<hay.length&&l.length<12;idx++){
    const [i,h]=hay[idx];
    let ok=true;for(let w=0;w<words.length;w++){if(!h.includes(words[w])){ok=false;break}}
    if(ok)l.push(i);
  }
  $('mehits').innerHTML=l.length?l.map(i=>ppRow(i,{attr:`data-me="${esc(i)}"`,right:lifeHtml(N[i])})).join(''):`<div class="sm mut" style="padding:4px">${tr('No match','Sin resultados')}</div>`;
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
  if($('askpanel').classList.contains('on'))renderAsk();
  built.t=0;built.o=0;
  if(N[id].pa.length){focus=id;treeExp=null;renderOpts()}
  if(view==='tree'){drawChart();fit();mark()}
  else if(view==='timeline'){timeline();built.t=1}
  else if(view==='overview'){overview();built.o=1}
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
  if($('askpanel').classList.contains('on'))renderAsk();
  built.t=0;built.o=0;
  const moveFocus=!keepFocus&&N[pid].pa.length&&focus===ROOT;
  if(moveFocus){focus=pid;treeExp=null;renderOpts()}
  if(view==='tree'){drawChart(moveFocus);if(moveFocus)fit();mark()}
  else if(view==='timeline'){const sv=$('v-timeline').scrollTop;timeline();built.t=1;$('v-timeline').scrollTop=sv}
  else if(view==='overview'){
    if(ovMode==='story'){renderStoryReader(keepCh);built.o=1}
    else{const sv=$('v-overview').scrollTop;overview();built.o=1;$('v-overview').scrollTop=sv}
  }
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
let focus=ROOT,sel=null,gens=DEF_GENS,layout='radial',colorBy='branch',legFilter=null,showGaps=true,T={x:0,y:0,k:1},box={w:1,h:1,cx:0,cy:0};
try{const sv=localStorage.getItem('ft_layout');if(sv==='radial'||sv==='tree')layout=sv}catch{}
try{const sc=localStorage.getItem('ft_color');if(['branch','confidence','country','media','career'].includes(sc))colorBy=sc}catch{}
try{const sg=localStorage.getItem('ft_gaps');if(sg==='0')showGaps=false}catch{}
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
  us:['🇺🇸','United States','Estados Unidos'],it:['🇮🇹','Italy','Italia'],ch:['🇨🇭','Switzerland','Suiza'],de:['🇩🇪','Germany','Alemania'],
  nl:['🇳🇱','Netherlands','Países Bajos'],fr:['🇫🇷','France','Francia'],pl:['🇵🇱','Poland','Polonia'],gb:['🇬🇧','United Kingdom','Reino Unido'],
  pt:['🇵🇹','Portugal','Portugal'],ve:['🇻🇪','Venezuela','Venezuela'],at:['🇦🇹','Austria','Austria'],be:['🇧🇪','Belgium','Bélgica'],unk:['','Unknown','Desconocido']
};
const EXTRA_CO=Object.entries(C.extraCountries||{}).flatMap(([code,pat])=>{try{return [[code,new RegExp(pat,'i')]]}catch{return []}});
function countryOfPlace(raw){
  const s=fold(raw||'');
  if(!s.trim())return 'unk';
  for(const [code,rx] of EXTRA_CO){if(rx.test(s))return code}
  if(/\b(italy|italia|campania|salerno|napoli|naples|avellino|benevento|caserta|calabria|sicily|sicilia|palermo|molise|lazio|roma|rome|tuscany|lombardy|piedmont|veneto)\b/.test(s))return 'it';
  if(/\b(switzerland|schweiz|suisse|bern|zurich|basel|geneva|aargau|lucerne)\b/.test(s))return 'ch';
  if(/\b(germany|deutschland|holy roman empire|hesse|hessen|prussia|preussen|bavaria|bayern|wurttemberg|baden|saxony|saxe|hanover|westphalia|rhineland|alsace|palatinate|franconia|swabia|berlin|hamburg|munich)\b/.test(s))return 'de';
  if(/\b(united states|usa|u\.s\.|new york|brooklyn|queens|manhattan|bronx|long island|new jersey|illinois|indiana|ohio|pennsylvania|virginia|maryland|connecticut|massachusetts|california|florida|texas|michigan|wisconsin|missouri|kentucky|tennessee|north carolina|south carolina|georgia|delaware|north dakota|south dakota|alabama|alaska|arizona|arkansas|hawaii|idaho|louisiana|mississippi|montana|nevada|new hampshire|new mexico|oklahoma|rhode island|utah|west virginia|wyoming|vermont|maine|oregon|washington|colorado|minnesota|iowa|kansas|nebraska)\b/.test(s))return 'us';
  if(/\b(austria|osterreich|styria|steiermark|tyrol|tirol|salzburg|vienna|wien|graz)\b/.test(s))return 'at';
  if(/\b(belgium|belgie|belgique|antwerp|brussels|bruxelles|ghent|bruges)\b/.test(s))return 'be';
  if(/\b(netherlands|holland|dutch|utrecht|gelderland|brabant|flanders|amsterdam|rotterdam)\b/.test(s))return 'nl';
  if(/\b(france|french|paris|normandy|lorraine|burgundy|aquitaine|champagne|lyon|marseille)\b/.test(s))return 'fr';
  if(/\b(poland|polish|silesia|galicia|pomerania|warsaw|krakow)\b/.test(s))return 'pl';
  if(/\b(united kingdom|england|scotland|wales|ireland|britain|london|edinburgh|dublin)\b/.test(s))return 'gb';
  if(/\b(portugal|portuguese|lisbon|porto|azores)\b/.test(s))return 'pt';
  if(/\b(venezuela|caracas|maracaibo|valencia|zulia|merida|aragua|anzoategui|bolivar|sucre|miranda)\b/.test(s))return 've';
  return 'unk';
}
function originOf(n){
  if(n._co)return n._co;
  return n._co=countryOfPlace((n.bp||'')+' '+(n.pl||''));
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
  if(n&&n.img)return `<img class="${cls}" src="${esc(th(n.img))}" alt="${esc(alt)}"${extra}>`;
  return `<span class="${cls} ava-ph" aria-hidden="true">${AVA_PH_SVG}</span>`;
}
// People are shown four ways, chosen by room: a name in a sentence, a chip, a one-line row, or a card.
// Chips and rows carry class "pp" so they open the same preview card as a name in a story.
function lifeHtml(n,withAge=false){
  const born=flagHtml(n,true)+esc(n.bt);
  if(n.lv)return n.bt?`${tr('born','n.')} ${born}`:'';
  const dc=countryOfPlace(n.dp),co=COUNTRIES[dc];
  const lbl=co&&co[0]?tr(`Died in ${co[1]}`,`Falleció en ${co[2]}`):'';
  const died=(lbl?`<span class="bflag-lead" title="${esc(lbl)}" aria-label="${esc(lbl)}">${co[0]}</span>`:'')+esc(n.dt);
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
  return `<button type="button" class="pp pp-row ${cls}" ${attr}>${faceHtml(i,'ava-sm')}<span class="pp-n"><span class="pp-nm">${esc(dispName(i))}</span>${sub?`<small>${sub}</small>`:''}</span>${right?`<span class="pp-m">${right}</span>`:''}</button>`;
}
// The body of a card: face, name, relation, lifespan with age
function ppCardInner(i,extra=''){
  const r=rel(i);
  return avaHtml(N[i],'pp-av')+`<div><b>${esc(dispName(i))}</b>${[r?esc(r):'',lifeHtml(N[i],true),extra?esc(extra):''].filter(Boolean).join('<br>')}</div>`;
}
function birthFlag(n){
  if(!n)return null;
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
  if(!n||!n.dp)return '';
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
  if(colorBy==='country')return `var(--co-${k||'unk'})`;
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
}
function renderWho(){
  const w=$('whodock');
  const home=homeFocus(),homePartner=N[home]&&N[home].sp.length?N[home].sp[0][0]:null;
  if(!homePartner&&focus===home){w.hidden=true;return}
  w.hidden=false;
  const mode=(focus===home||(homePartner&&focus===homePartner))?'pair':'one';
  if(w._mode!==mode){w._mode=mode;w._slInit=false}
  if(mode==='pair'){
    w.innerHTML=[home,homePartner].filter(Boolean).map(i=>`<button data-fc="${esc(i)}" class="${focus===i?'on':''}">${esc(first(i))}</button>`).join('');
  }else{
    const cn=dispName(focus),nm=cn.length>16?shortName(focus):cn;
    w.innerHTML=`<button data-fc="${esc(home)}" title="${esc(tr('Back to ','Volver a ')+first(home))}">&larr; ${esc(first(home))}</button><button class="on" data-go="${esc(focus)}">${esc(nm)}</button>`;
  }
  requestAnimationFrame(()=>syncSlider(w));
}
function renderOpts(){
  renderWho();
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
  $('optlbl').textContent=innerWidth<580?tr('Display','Vista'):`${tr('Display','Vista')} · ${cur>=st.maxG?tr('All','Todo'):cur+tr(' gen',' gen.')}`;
  if($('opt-gaps'))$('opt-gaps').innerHTML=`<button data-gp="1" class="${showGaps?'on':''}">${tr('Show ? markers','Mostrar ?')}</button><button data-gp="0" class="${!showGaps?'on':''}">${tr('Hide','Ocultar')}</button>`;
  if($('opt-br-wrap')){$('opt-br-wrap').hidden=layout!=='tree';const on=descExp.size>0||famExp.size>0;$('opt-fam').innerHTML=`<button data-fm="0" class="${!on?'on':''}">${tr('Direct line','Línea directa')}</button><button data-fm="1" class="${on?'on':''}">${tr('Show children & siblings','Mostrar hijos y hermanos')}</button>`}
}
function renderLegend(animate){
  const el=$('legend');
  const co=COLOR_OPTS.find(([k])=>k===colorBy)||COLOR_OPTS[0];
  const lbl=tr(co[1],co[2]);
  const hd=`<div class="leg-hd"><button class="leg-btn" id="leg-cb-btn" type="button" aria-haspopup="listbox" aria-expanded="false" aria-controls="leg-menu" title="${esc(tr('Color by','Colorear por'))}"><span class="leg-k">${esc(tr('Color','Color'))}</span><span class="leg-v">${esc(lbl)}</span><span class="chev">&#9662;</span></button><div class="leg-menu" id="leg-menu" role="listbox" aria-label="${esc(tr('Color by','Colorear por'))}">${COLOR_OPTS.map(([k,,,fen,fes])=>`<button type="button" role="option" aria-selected="${colorBy===k}" data-cb="${k}" class="${colorBy===k?'on':''}"><span>${esc(tr(fen,fes))}</span><span class="leg-chk" aria-hidden="true">&#10003;</span></button>`).join('')}</div></div>`;
  const rowBtn=(k,swCol,label,cnt)=>{
    const on=legFilter===k,dim=Boolean(legFilter&&!on);
    return `<button type="button" class="leg-f${on?' on':''}${dim?' dim':''}" data-lf="${esc(k)}" aria-pressed="${on}"><i class="leg-sw" style="background:${swCol}"></i><span>${label}</span>${cnt!==undefined?`<span class="leg-cnt">${cnt}</span>`:''}</button>`;
  };
  const setLeg=(body,rightAct='')=>{
    const left=legFilter
      ?`<button type="button" data-lf="">${esc(tr('Show all','Ver todos'))}</button>`
      :`<span class="mut">${esc(tr('Tap to filter','Toca para filtrar'))}</span>`;
    const foot=`<div class="leg-foot">${left}${rightAct}</div>`;
    el.innerHTML=hd+`<div class="leg-items">${body}</div>`+foot;
    if(animate&&!REDUCED()){const it=el.querySelector('.leg-items');if(it){it.classList.remove('leg-swap');void it.offsetWidth;it.classList.add('leg-swap')}}
  };
  if(colorBy==='confidence'){
    const defs=[
      ['confirmed','var(--st-conf)',tr('Confirmed by records','Confirmado con registros')],
      ['probable','var(--st-prob)',tr('Probable link','Vínculo probable')],
      ['public','var(--st-pub)',tr('Public tree (unchecked)','Árbol público (sin verificar)')],
      ['unproven','var(--st-unp)',tr('Unproven','Sin confirmar')]
    ];
    const rows=defs.filter(([k])=>visLeg.has(k)).map(([k,v,l])=>rowBtn(k,v,esc(l),visLeg.get(k)));
    setLeg(rows.join(''));
    return;
  }
  if(colorBy==='country'){
    const rows=[...visLeg.entries()].filter(([k])=>k!=='unk').sort((a,b)=>b[1]-a[1]).map(([k,cnt])=>{
      const [fl,en,es]=COUNTRIES[k]||COUNTRIES.unk;
      return rowBtn(k,`var(--co-${k})`,esc(`${fl?fl+' ':''}${tr(en,es)}`),cnt);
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
    'co-pt','co-ve','co-at','co-be','co-unk','md-photo','md-scan','md-grave','md-rec','md-tree',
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
function fanLabelLayout(name,years,r0,r1,a0,a1,id){
  const mid=(a0+a1)/2,r=(r0+r1)/2,high=r*(a1-a0)*Math.PI/180,w=r1-r0;
  const minH=gens>16?4.2:2.8;
  if(high<minH)return null;
  const clean=(id&&N[id]?cardName(id,20):name.replace(/\s*\(.*?\)/g,'').trim()),words=clean.split(/\s+/).filter(Boolean);
  if(!words.length)return null;
  const sizeOf=ls=>{let mx=0;for(let i=0;i<ls.length;i++)if(ls[i].length>mx)mx=ls[i].length;return Math.min(14,(w-10)/(mx*.48),high/(ls.length*1.15+.25))};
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
  if(fs<(gens>16?3.2:2.4))return null;
  fs=Math.max(2.5,Math.round(fs*2)/2); // quantize to 0.5px steps to avoid CoreText/Skia glyph atlas thrash
  const yrLine=years&&high>fs*(lines.length+1.3)?years:'';
  const midRad=mid*Math.PI/180,flip=Math.cos(midRad)<0,rotRad=(flip?mid+180:mid)*Math.PI/180;
  return {lines,yrLine,fs,yrFs:Math.max(2,Math.round(fs*0.74*2)/2),cx:r*Math.cos(midRad),cy:r*Math.sin(midRad),cos:Math.cos(rotRad),sin:Math.sin(rotRad)};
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
      if(!s){s=secs[si]={bx0:Infinity,by0:Infinity,bx1:-Infinity,by1:-Infinity,fills:new Map(),strokePath:new Path2D(),hatchPath:null,gapPath:null,cells:[],arcSum:0}}
      if(c.bx0<s.bx0)s.bx0=c.bx0;if(c.by0<s.by0)s.by0=c.by0;if(c.bx1>s.bx1)s.bx1=c.bx1;if(c.by1>s.by1)s.by1=c.by1;
      s.cells.push(c);
      s.arcSum+=(c.a1r-c.a0r);
      const wp=new Path2D();
      wp.arc(0,0,c.r1,c.a0r,c.a1r);
      wp.arc(0,0,c.r0,c.a1r,c.a0r,true);
      wp.closePath();
      if(c.gap){
        if(!s.gapPath)s.gapPath=new Path2D();
        s.gapPath.addPath(wp);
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
      if(s.gapPath){
        ctx.fillStyle=thm.dark?'rgba(236,235,228,0.03)':'rgba(31,33,29,0.03)';
        ctx.fill(s.gapPath);
        ctx.save();ctx.setLineDash([4,3]);ctx.strokeStyle=thm.line;ctx.lineWidth=sw;ctx.stroke(s.gapPath);ctx.restore();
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
  function build(i,g,seen){if(g>gens)return [];const pa=N[i].pa,wantGap=showGaps&&g<=5&&!N[i].pub,n=wantGap?Math.max(2,pa.length):pa.length,ch=[];
    for(let k=0;k<n;k++){const [p,st]=pa[k]||[];
      if(!p){if(wantGap)ch.push({p:null,of:i,st:null,g,k,w:1/midR(g),ch:[]});continue}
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
        const lbl=fanLabelLayout(tr('? Still searching','? Aún buscando'),'',r0,r1,b0,b1);
        const item={p:null,of:c.of,gap:true,st:null,g,col:0,np:false,r0,r1,a0:b0,a1:b1,a0r:b0*D2R,a1r:b1*D2R,r:(r0+r1)/2,fill:'var(--bg)',lbl,bx0,by0,bx1,by1};
        fanRings[g].push(item);fanCells.push(item);grow(r1,b0,b1);continue;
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
  const maxMeta=bf?maxCh+4:maxCh+5;
  const meta=rawMeta.length>maxMeta?rawMeta.slice(0,maxMeta-1).replace(/[\uD800-\uDBFF]$/,'').replace(/\s*·\s*born[^·]*$/,'')+'…':rawMeta;
  const title=`${dispName(id)}${rel(id)?' ('+rel(id)+')':''}${bf?' · '+tr(`Born in ${bf.name}`,`Nacido/a en ${bf.name}`):''}`;
  return {lines:ls,meta,imgUrl:n2.img||'',title};
}
const ROLE_H=24;
function paintPedCard(ctx,c,thm,k,isSel,isHov,repaint){
  rrect(ctx,c.x,c.y,c.w,c.h,12);
  if(c.gap){
    ctx.fillStyle=thm.dark?'rgba(236,235,228,0.04)':'rgba(31,33,29,0.03)';ctx.fill();
    ctx.save();ctx.setLineDash([4,3]);ctx.strokeStyle=isHov?thm.ac:thm.line;ctx.lineWidth=isHov?1.8:1.2;ctx.stroke();ctx.restore();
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
    const tx=c.gap?c.x+14:c.x+56;
    const ls=c.lines;
    const topY=c.gap?c.y+28:c.y+(ls.length===1?(c.meta?26:35):(c.meta?20:26));
    ctx.font=`600 13px ${thm.sans}`;
    ctx.fillStyle=c.gap?thm.mut:thm.ink;
    for(let li=0;li<ls.length;li++)ctx.fillText(ls[li],tx,topY+li*15);
    if(c.meta){
      ctx.font=`400 11.2px ${thm.sans}`;ctx.fillStyle=thm.mut;
      ctx.fillText(c.meta,tx,c.gap?c.y+45:topY+ls.length*15+2);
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
    if(showGaps&&!N[id].pub&&g<Math.min(4,gens)&&(isExp||(!isSpRoot&&rawPa.length===0))&&rawPa.length<2){
      for(let m=rawPa.length;m<2;m++)ch.push({id:null,of:id,g:g+1,slot,st:null,ch:[],canExp:false,isExp:false,x:(g+1)*(CW+XG),y:0});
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
      const title=tr(`Parent of ${dispName(node.of)} not yet found — tap for details`,`Padre/madre de ${dispName(node.of)} aún sin encontrar — toca para ver detalles`);
      const card={id:null,of:node.of,gap:true,x:node.x,y:node.y,w:CW,h:CH,col:0,st:'',np:false,isRoot:false,fill:'var(--bg)',lines:[tr('? Still searching','? Aún buscando')],meta:tr('Parent of ','Padre/madre de ')+first(node.of),imgUrl:'',title};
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
  let selCell=null,hovCell=null;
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
          if(!c.gap&&c.p===sel)selCell=c;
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
        if(s.gapPath){
          ctx.fillStyle=thm.dark?'rgba(236,235,228,0.03)':'rgba(31,33,29,0.03)';
          ctx.fill(s.gapPath);
          if(avgPxH>=2){ctx.save();ctx.setLineDash([4,3]);ctx.strokeStyle=thm.line;ctx.lineWidth=strokeW;ctx.stroke(s.gapPath);ctx.restore()}
        }
        const cells=s.cells;
        const mayLabel=midR*s.avgArcRad*k>=5.0||g<=5;
        for(let ci=0;ci<cells.length;ci++){
          const c=cells[ci];
          if(!c.gap&&c.p===sel)selCell=c;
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
    const nameBuckets=new Map(),yrBuckets=new Map();
    for(let i=0;i<labelCands.length;i++){
      const c=labelCands[i],lb=c.lbl;
      const fk=lb.fs+(c.gap?1000:0);
      let nb=nameBuckets.get(fk);if(!nb){nb=[];nameBuckets.set(fk,nb)}nb.push(c);
      if(!activeGesture&&lb.yrLine&&lb.yrFs*k>=5.8){
        let yb=yrBuckets.get(lb.yrFs);if(!yb){yb=[];yrBuckets.set(lb.yrFs,yb)}yb.push(c);
      }
    }
    const sk=k*dpr;
    ctx.textAlign='center';ctx.textBaseline='middle';
    for(const [fk,list] of nameBuckets){
      const isGap=fk>=1000,fs=isGap?fk-1000:fk;
      ctx.font=`500 ${fs}px ${thm.sans}`;
      ctx.fillStyle=isGap?thm.mut:thm.ink;
      const sFs=fs*k,alphaFs=Math.min(1,(sFs-6.2)/2.8);
      for(let i=0;i<list.length;i++){
        const c=list[i],lb=c.lbl,pxH=c.r*(c.a1r-c.a0r)*k;
        let al=Math.min(alphaFs,(pxH-8.5)/3.5);
        if(!c.gap&&legFilter&&!matchesLegFilter(c.p,c.st,c.col,c.np))al*=0.35;
        if(al<=0.02)continue;
        ctx.globalAlpha=al;
        const a=lb.cos*sk,b=lb.sin*sk;
        ctx.setTransform(a,b,-b,a,(ox+lb.cx*k)*dpr,(oy+lb.cy*k)*dpr);
        const ls=lb.lines,nTot=ls.length+(lb.yrLine?1:0),lh=fs*1.08;
        for(let li=0;li<ls.length;li++)ctx.fillText(ls[li],0,(li-(nTot-1)/2)*lh);
      }
    }
    if(yrBuckets.size){
      ctx.fillStyle=thm.mut;
      for(const [yfs,list] of yrBuckets){
        ctx.font=`400 ${yfs}px ${thm.sans}`;
        for(let i=0;i<list.length;i++){
          const c=list[i],lb=c.lbl,pxH=c.r*(c.a1r-c.a0r)*k;
          let al=Math.min(1,(lb.fs*k-6.2)/2.8,(pxH-8.5)/3.5);
          if(!c.gap&&legFilter&&!matchesLegFilter(c.p,c.st,c.col,c.np))al*=0.35;
          if(al<=0.02)continue;
          ctx.globalAlpha=al;
          const a=lb.cos*sk,b=lb.sin*sk;
          ctx.setTransform(a,b,-b,a,(ox+lb.cx*k)*dpr,(oy+lb.cy*k)*dpr);
          const ls=lb.lines,nTot=ls.length+1,lh=lb.fs*1.08;
          ctx.fillText(lb.yrLine,0,(ls.length-(nTot-1)/2)*lh);
        }
      }
    }
    ctx.globalAlpha=1;
    ctx.setTransform(dpr,0,0,dpr,0,0);
    ctx.translate(ox,oy);
    ctx.scale(k,k);
  }

  for(const hi of [hovCell,selCell]){
    if(!hi)continue;
    ctx.beginPath();
    ctx.arc(0,0,hi.r1,hi.a0r,hi.a1r);
    ctx.arc(0,0,hi.r0,hi.a1r,hi.a0r,true);
    ctx.closePath();
    ctx.strokeStyle=thm.ac;
    ctx.lineWidth=(hi===selCell?2.8:1.8)*invK;
    ctx.stroke();
  }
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
      ctx.font=`500 16px ${thm.serif}`;
      ctx.fillText(topTxt,0,botTxt?-7:0);
      if(botTxt){const lnSz=botTxt.length>12?10.5:12;ctx.font=`400 ${lnSz}px ${thm.sans}`;ctx.fillStyle=thm.mut;ctx.fillText(botTxt,0,12)}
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
      const isDim=!c.gap&&legFilter&&!matchesLegFilter(c.id,c.st,c.col,c.np);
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
      const extraTip=c.gap?'':(colorBy==='career'?careerProfile(N[c.p]).roles.slice(0,2).map(r=>r.role).join(' · '):colorBy==='media'?mediaTip(N[c.p]):'');
      const title=c.gap
        ?tr(`Parent of ${dispName(c.of)} not yet found`,`Padre/madre de ${dispName(c.of)} aún sin encontrar`)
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
  if(!it||!it.u)return false;
  if(ANNOT[it.u])return true;
  if(it.k==='doc'||it.k==='headstone')return true;
  const g=GAL.find(x=>x.u===it.u);
  if(g&&(g.k==='doc'||g.k==='headstone'))return true;
  return false;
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
function renderLbSide(it){
  const lb=$('lb'),side=$('lb-side');
  const ann=it&&ANNOT[it.u];
  if(!isDocItem(it)){lb.classList.remove('has-doc');side.hidden=true;side.innerHTML='';return}
  lb.classList.add('has-doc');side.hidden=false;
  const ttl=ann&&ann.title?locTxt(ann.title):medTitle(it.t||'');
  const topBar=lbHistory.length?`<button type="button" class="lb-sback" data-lbback="1"><span>&larr; ${tr('Back to','Volver a')} ${esc(lbHistory[lbHistory.length-1].title)}</span></button>`:'';
  const meta=ann?[ann.date,ann.lang,ann.archive].filter(Boolean).map(esc).join(' · '):'';
  const hd=`<div class="lb-shd"><div><h3>${esc(ttl)}</h3>${meta?`<div class="lb-smeta">${meta}</div>`:''}</div><button type="button" class="lb-sx" id="lb-sx" aria-label="${tr('Close','Cerrar')}">&times;</button></div>`;
  const hasTxt=Boolean(ann&&(ann.transcription||ann.translation));
  if(lbTab==='text'&&!hasTxt)lbTab='inspect';
  const tabs=hasTxt?`<div class="lb-stabs" role="tablist">
    <button type="button" data-lbtab="inspect" class="${lbTab==='inspect'?'on':''}">${tr('Inspect','Inspeccionar')}</button>
    <button type="button" data-lbtab="text" class="${lbTab==='text'?'on':''}">${tr('Parsed text','Texto transcrito')}</button>
  </div>`:'';
  let body='';
  if(lbTab==='inspect'){
    if(ann&&ann.summary)body+=`<div>${esc(locTxt(ann.summary))}</div>`;
    if(ann&&ann.callouts&&ann.callouts.length){
      body+=`<div class="lb-sh">${tr('Click to zoom into record','Toca para acercar en el acta')}</div><div class="lb-callouts">`+
        ann.callouts.map((c,ix)=>{
          const cid=c.id||String(ix);
          const on=lbActiveCo===cid?' on':'';
          return `<button type="button" class="lb-co${on}" data-co="${esc(cid)}" data-cobox="${c.box?c.box.join(','):''}"><b><span>${esc(locTxt(c.label))}</span><span style="opacity:.6;font-size:11px">&#8981;</span></b>${c.detail?`<small>${esc(locTxt(c.detail))}</small>`:''}</button>`;
        }).join('')+'</div>';
    }
    const ppl=[...peopleInDoc(it.u,it.i)].sort(byBirthId);
    if(ppl.length){
      body+=`<div class="lb-sh">${tr('People in this record','Personas en este registro')}</div><div class="lb-chips">`+
        ppl.map(pid=>{
          const r=rel(pid);
          return ppChip(pid,{cls:'lb-chip',extra:r?`<span style="opacity:.65">· ${esc(r)}</span>`:''});
        }).join('')+'</div>';
    }
    if(ann&&ann.notes)body+=`<div class="lb-note">${esc(locTxt(ann.notes))}</div>`;
    if(ann&&ann.compare&&ann.compare.length){
      body+=`<div class="lb-sh">${tr('Related records','Registros relacionados')}</div><div class="lb-cmp">`+
        ann.compare.map(cm=>{
          const lbl=locTxt(cm.label).replace(/^(?:Compare|Comparar):\s*/i,'');
          return `<button type="button" data-lbcmp="${esc(cm.url)}"><span>${esc(lbl)}</span><span>&rarr;</span></button>`;
        }).join('')+'</div>';
    }
    if(!ann){
      const srcs=sourcesForDoc(it.u);
      if(srcs.length){
        body+=`<div class="lb-sh">${tr('Source citation','Cita de fuente')}</div>`+srcs.map(s=>`<div class="lb-smeta" style="color:rgba(255,255,255,.8)">${esc(s.t)}</div>`).join('');
      }
    }
  }else if(ann){
    const origLang=String(ann.lang||'');
    const sameLang=(lang==='en'&&/^english\b/i.test(origLang))||(lang==='es'&&/^(spanish|español)\b/i.test(origLang));
    const origLbl=origLang?`${tr('Original','Original')} (${origLang})`:tr('Original','Original');
    const trLbl=lang==='es'?'Español':'English';
    const hasOrig=Boolean(ann.transcription),hasTr=Boolean(ann.translation);
    if(sameLang){
      const txt=(hasOrig?ann.transcription:locTxt(ann.translation))||'';
      body+=`<div class="lb-txt">${esc(txt)}</div>`;
    }else{
      if(lbTxtMode==='trans'&&!hasTr)lbTxtMode='orig';
      if(lbTxtMode==='orig'&&!hasOrig)lbTxtMode='trans';
      if(hasOrig&&hasTr){
        body+=`<div class="pill" id="lb-txt-pill">
          <button type="button" data-lbtxt="trans" class="${lbTxtMode==='trans'?'on':''}">${esc(trLbl)}</button>
          <button type="button" data-lbtxt="orig" class="${lbTxtMode==='orig'?'on':''}">${esc(origLbl)}</button>
        </div>`;
      }
      const txt=lbTxtMode==='orig'?(ann.transcription||''):locTxt(ann.translation);
      body+=`<div class="lb-txt">${esc(txt)}</div>`;
    }
    if(ann.notes)body+=`<div class="lb-note">${esc(locTxt(ann.notes))}</div>`;
  }
  const origHref=safeHref(it.u)||'#';
  const extUrl=it.eu&&/^https?:\/\//.test(it.eu)?safeHref(it.eu):'';
  const foot=`<div class="lb-sfoot"><a href="${esc(origHref)}" target="_blank" rel="noopener noreferrer">${tr('Open original','Abrir original')} &#8599;</a>${extUrl?`<a href="${esc(extUrl)}" target="_blank" rel="noopener noreferrer">${tr('Original archive','Archivo original')} &#8599;</a>`:''}</div>`;
  side.innerHTML=topBar+hd+tabs+`<div class="lb-sbody">${body}</div>`+foot;
  if($('lb-txt-pill'))requestAnimationFrame(()=>syncSlider($('lb-txt-pill'),true));
}
function openLbUrl(url,box=null,pushHistory=false){
  if(pushHistory&&lbList.length&&lbList[lbIdx]){
    const cur=lbList[lbIdx],cAnn=ANNOT[cur.u];
    lbHistory.push({list:lbList,idx:lbIdx,title:(cAnn&&cAnn.title?locTxt(cAnn.title):medTitle(cur.t||''))});
  }else if(!pushHistory){
    lbHistory=[];
  }
  const g=GAL.find(x=>x.u===url)||storyMed.find(x=>x.u===url);
  const ann=ANNOT[url];
  const item=g?{...g}:{u:url,k:'doc',t:ann?locTxt(ann.title):url.split('/').pop(),i:(ann&&ann.people&&ann.people[0])||''};
  lbList=[item];lbIdx=0;lbTab='inspect';clearTimeout(lbTimer);showLb(0);$('lb').classList.add('on');syncUrl();
  if(box&&box.length===4)focusLbBox(box,'_crop');
}
function popLbHistory(){
  const prev=lbHistory.pop();if(!prev)return;
  lbList=prev.list;lbIdx=prev.idx;lbTab='inspect';showLb(-1);syncUrl();
}
function resetLb(){lbZ=1;lbX=0;lbY=0;hideLbBox();applyLb()}
function openLb(list,idx){if(!list||!list.length)return;clearTimeout(lbTimer);lbHistory=[];lbList=list;lbIdx=((idx%list.length)+list.length)%list.length;lbTab='inspect';showLb(0);$('lb').classList.add('on');syncUrl()}
function showLb(dir=0){resetLb();lbPendingBox=null;const it=lbList[lbIdx],img=$('lb-img'),ann=it&&ANNOT[it.u],ttl=ann&&ann.title?locTxt(ann.title):medTitle(it.t||'');
  img.classList.remove('lb-pop','lb-next','lb-prev');
  img.src=it.u;img.alt=ttl;
  if(!REDUCED()){void img.offsetWidth;img.classList.add(dir>0?'lb-next':dir<0?'lb-prev':'lb-pop')}
  $('lb-title').textContent=ttl;
  $('lb-cnt').textContent=lbList.length>1?tr(`${lbIdx+1} of ${lbList.length}`,`${lbIdx+1} de ${lbList.length}`):'';
  $('lb-prev').hidden=lbList.length<2;$('lb-next').hidden=lbList.length<2;
  const openEl=$('lb-open'),ou=safeHref(it.u);
  if(ou){openEl.href=ou;openEl.hidden=false}else{openEl.hidden=true;openEl.removeAttribute('href')}
  const extEl=$('lb-ext'),eu=it.eu&&/^https?:\/\//.test(it.eu)?safeHref(it.eu):'';
  if(eu){extEl.href=eu;extEl.hidden=false;extEl.innerHTML=tr('Original archive','Archivo original')+' &#8599;'}else{extEl.hidden=true;extEl.removeAttribute('href')}
  const w=$('lb-who');if(it.i&&N[it.i]){w.hidden=false;w.textContent=tr('View ','Ver ')+dispName(it.i);w.dataset.go=it.i}else w.hidden=true;
  renderLbSide(it)}
$('lb-img').addEventListener('load',()=>{if(lbPendingBox){const pb=lbPendingBox;lbPendingBox=null;focusLbBox(pb.box,pb.coId)}});
function closeLb(){lbHistory=[];$('lb').classList.remove('on','zoomed','dragging','live','has-doc');$('lb-side').hidden=true;clearTimeout(lbTimer);lbTimer=setTimeout(()=>{if(!$('lb').classList.contains('on'))$('lb-img').src=''},240);resetLb();syncUrl()}
function stepLb(d){if(!lbList.length)return;lbIdx=(lbIdx+d+lbList.length)%lbList.length;showLb(d);syncUrl()}
(()=>{
  const lb=$('lb'),st=$('lb-stage'),img=$('lb-img'),pts=new Map();let start=null,moved=0,gScale=1;
  img.addEventListener('animationend',()=>img.classList.remove('lb-pop','lb-next','lb-prev'));
  const xy=e=>[e.clientX,e.clientY];
  st.addEventListener('pointerdown',e=>{if(e.target!==img&&e.target!==st)return;if(e.target===img)e.preventDefault();pts.set(e.pointerId,xy(e));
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
function kind(k){const s=S[k],u=s.u||'',ls=s.l||[];if(!u&&!ls.length)return 'Private family sources';if(k.startsWith('fg_')||/findagrave/.test(u))return 'Gravestone memorials';if(REC_RX.test(u)||ls.some(isLocPath))return 'Government and church records';if(k.startsWith('fs_')||/ancestors\.familysearch|ancestry\.com\/family-tree/.test(u))return 'Public family tree (leads, not proof)';return 'Obituaries, bios and profiles'}
const ORDER=['Government and church records','Gravestone memorials','Obituaries, bios and profiles','Private family sources','Public family tree (leads, not proof)'];
const kindLbl=g=>lang!=='es'?g:({'Government and church records':'Registros civiles y parroquiales','Gravestone memorials':'Lápidas y memoriales','Obituaries, bios and profiles':'Obituarios, biografías y perfiles','Private family sources':'Fuentes familiares privadas','Public family tree (leads, not proof)':'Árbol público (pistas, no prueba)'}[g]||g);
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
const srcItem=k=>{
  const s=S[k],{imgs,doc}=srcMedia(s);
  const ext=/^https?:\/\//.test(s.u||'');
  const host=ext?srcHost(s.u):'';
  if(imgs.length){
    const subLbl=imgs.length>1?tr(`View archived scan (${imgs.length} pages)`,`Ver documento archivado (${imgs.length} págs.)`):tr('View archived scan','Ver documento archivado');
    if(ext){
      return `<div class="src-chip has-scan"><button type="button" class="src-main" data-lbs="${esc(k)}"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${esc(subLbl)}</span></span></button><a class="src-ext" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Open original source','Abrir fuente original')}">${esc(host||tr('Link','Enlace'))} &#8599;</a></div>`;
    }
    return `<button type="button" class="src-chip" style="width:100%;text-align:left" data-lbs="${esc(k)}"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${esc(subLbl)}</span></span><span class="src-arr" aria-hidden="true">&#128269;</span></button>`;
  }
  if(doc&&ext){
    const isPdf=/\.pdf$/i.test(doc);
    return `<div class="src-chip has-scan"><a class="src-main" href="${esc(doc)}" target="_blank" rel="noopener noreferrer"><span><span class="src-t">${esc(s.t)}</span><span class="src-host">${isPdf?tr('Open archived PDF','Abrir PDF archivado'):tr('Open archived document','Abrir documento archivado')}</span></span></a><a class="src-ext" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Open original source','Abrir fuente original')}">${esc(host||tr('Link','Enlace'))} &#8599;</a></div>`;
  }
  if(/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(s.u)){
    const h=srcHost(s.u);
    return `<a class="src-chip" href="${esc(s.u)}" target="_blank" rel="noopener noreferrer" title="${tr('Opens source','Abrir fuente')}"><span><span class="src-t">${esc(s.t)}</span>${h?`<span class="src-host">${esc(h)}</span>`:''}</span><span class="src-arr" aria-hidden="true">&#8599;</span></a>`;
  }
  return `<div class="src-plain">${esc(s.t)}</div>`;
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
function renderGapPanel(id){
  const n=N[id],el=$('panel');if(!n)return;sel=null;
  const miss=2-n.pa.length;
  el.innerHTML=`<div class="bar"><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${tr('Still searching','Aún buscando')}</span></button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div>
  <h2>${tr('Still searching','Aún buscando')}</h2>
  <div class="mut">${miss===2?tr(`Parents of ${esc(dispName(id))} not yet found`,`Padres de ${esc(dispName(id))} aún sin encontrar`):tr(`1 parent of ${esc(dispName(id))} not yet found`,`1 padre/madre de ${esc(dispName(id))} aún sin encontrar`)}</div>
  <div class="facts"><div><small>${tr('Branch','Rama')}</small><span>${esc(dispName(id))}${rel(id)?' ('+esc(rel(id))+')':''}</span></div>${n.bp||n.bt?`<div><small>${tr('Known era / place','Época / lugar conocido')}</small><span>${esc([life(n),n.bp].filter(Boolean).join(' · '))}</span></div>`:''}</div>
  <p style="margin-top:14px">${lang==='es'?`Todavía no hemos encontrado ${miss===2?'a los padres':'al otro padre/madre'} de <strong>${esc(dispName(id))}</strong> en los registros. Si tienes historias familiares, fotos antiguas, partidas o nombres que ayuden a continuar esta línea, ¡avísale ${esc((C.adminEs||C.admin||'el administrador del sitio').replace(/^el\s+/i,'al ').replace(/^(?!al )/i,'a '))}!`:`We haven't found ${miss===2?'either parent':'the other parent'} of <strong>${esc(dispName(id))}</strong> in the records yet. If you have family stories, old photos, certificates, or names that could help break through this wall, let ${esc(C.admin||'the site administrator')} know!`}</p>
  <div class="row"><button class="act" data-go="${esc(id)}">${tr(`View ${esc(first(id))}'s profile`,`Ver perfil de ${esc(first(id))}`)}</button></div>`;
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
  <div class="ph">${avaEl}<div><h2>${esc(dispName(i))}</h2>${pn?`<div class="sm mut">${esc(pn)}</div>`:''}<div class="mut">${hdrSub}</div>${akaHdr}</div></div>${akaBox}`;
  const vitals=[];
  if(n.bd||n.bt||n.bp){
    const bDt=fmtLocDate(n.bd||n.bt||'');
    const bpPart=n.bp?(flagHtml(n,true)+esc(n.bp)):'';
    const bParts=[bDt?esc(bDt):'',bpPart].filter(Boolean);
    vitals.push(`<div class="pvital"><small>${tr('Born','Nac.')}</small><span>${bParts.join(' · ')}</span></div>`);
  }
  const deathAge=fmtAge(calcAge(n,n.dd||n.dt,n.d));
  if(n.dd||n.dt||n.dp){
    const dDt=fmtLocDate(n.dd||n.dt||'');
    const dDate=dDt?(dDt+(deathAge?` (${deathAge})`:'')):'';
    const dpPart=n.dp?(deathFlagHtml(n,true)+esc(n.dp)):'';
    const dParts=[dDate?esc(dDate):'',dpPart].filter(Boolean);
    vitals.push(`<div class="pvital"><small>${tr('Died','Fall.')}</small><span>${dParts.join(' · ')}</span></div>`);
  }
  if(n.bur)vitals.push(`<div class="pvital is-bur"><small>${tr('Buried','Sepult.')}</small><span>${esc(n.bur)}</span></div>`);
  if(vitals.length)h+=`<div class="pvitals">${vitals.join('')}</div>`;
  const hasMap=Boolean(n.ll)||[...up(i).keys()].some(k=>N[k].ll);
  h+=`<div class="row acts">${n.pa.length||(kids[i]&&kids[i].length)?`<button class="act" data-center="${esc(i)}">${n.pa.length?tr('Ancestor tree','Su árbol'):tr('View in tree','Ver en árbol')}</button>`:''}${hasMap?`<button class="act" data-map="${esc(i)}">${tr('Ancestor map','Su mapa')}</button>`:''}<button class="act" data-askp="${esc(i)}" aria-label="${tr('Ask about','Preguntar sobre')} ${esc(dispName(i))}">&#10022; ${tr('Ask','Preguntar')}</button>${me===i?'':`<button class="act" data-me="${esc(i)}">${tr(`View site as ${esc(first(i))}`,`Ver sitio como ${esc(first(i))}`)} &rarr;</button>`}</div>`;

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
      const body=n.bp?(flagHtml(n,true)+esc(n.bp)):'';
      pushEv('born',tr('Born','Nacimiento'),dt,n.b,0,body,'',false);
    }
    const rawEv=(n.ev||[]);
    const marrCount=rawEv.filter(e=>e[1]==='Marriage').length;
    const singleSp=n.sp.length===1&&n.sp[0][2]!=='divorced'&&marrCount===1?n.sp[0][0]:null;
    rawEv.forEach(([y,ft,dt,loc,orig,,,,,meta])=>{
      const ds=dt||(y?String(y):tr('Later','Posterior'));
      const sy=y||9998;
      if(ft==='Migration'||ft==='Arrival'||ft==='Immigration'){
        const rt=fmtMigration(orig,loc);
        const mSub=(meta&&meta.ba)?esc(meta.ba):'';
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
        pushEv('other',esc(ft),ds,sy,5,loc?esc(loc):'','',true);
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
      const body=n.dp?(deathFlagHtml(n,true)+esc(n.dp)):'';
      pushEv('died',tr('Died','Fallecimiento'),dt,n.d,8,body,'',true);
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
    else if(cnt.public===p.length)parts.push(`<span title="${tr('From an unverified public tree','De un árbol público sin verificar')}">${tr('Unverified (public tree)','Sin verificar (árbol público)')}</span>`);
    else if(cnt.unproven===p.length)parts.push(tr('Unproven','Sin confirmar'));
    else{
      if(cnt.confirmed)parts.push(`${cnt.confirmed} ${tr('confirmed',cnt.confirmed===1?'confirmado':'confirmados')}`);
      if(cnt.probable)parts.push(`${cnt.probable} ${tr('probable',cnt.probable===1?'probable':'probables')}`);
      if(cnt.public)parts.push(`<span title="${tr('From an unverified public tree','De un árbol público sin verificar')}">${cnt.public} ${tr('unverified','sin verificar')}</span>`);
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
  if(n.sp.length)immRows.push([n.sp.length>1?tr('Spouses','Cónyuges'):tr('Spouse','Cónyuge'),n.sp.map(([k])=>k),3]);
  if(paList.length)immRows.push([tr('Parents','Padres'),paList.map(([k])=>k),2]);
  if(kidList.length)immRows.push([tr('Children','Hijos'),kidList.map(([k])=>k),3]);
  if(immRows.length){
    ovCardParts.push(`<div class="${ovCardParts.length?'pfam-sec':''}"><div class="pfam-hd"><small>${tr('Immediate family','Familia cercana')}</small><button type="button" data-pt="family">${tr('All family','Toda la familia')} &rarr;</button></div>`+
      immRows.map(([lbl,arr,lim])=>{
        const chips=arr.slice(0,lim).map(k=>ppChip(k,{label:esc(shortName(k))})).join('');
        const more=arr.length>lim?`<button type="button" class="pfam-more" data-pt="family">+${arr.length-lim} ${tr('more','más')}</button>`:'';
        return `<div class="pfam-row"><small>${lbl}</small><div class="pfam-chips">${chips}${more}</div></div>`;
      }).join('')+'</div>');
  }
  if(ovCardParts.length)oH+=`<div class="pov-card">${ovCardParts.join('')}</div>`;
  if(n.lv){
    oH+=`<div class="ppriv-box">${tr('Living or presumed living: exact birth dates, street addresses, and contact details are omitted.','Persona viva o presuntamente viva: se omiten fechas exactas de nacimiento, direcciones y datos de contacto.')}<button type="button" data-privacy="1">${tr('Learn more about data privacy.','Más sobre privacidad de datos.')}</button></div>`;
  }
  if(n.no.length){
    let leadEnd=1,leadChars=n.no[0].length;
    while(leadEnd<n.no.length&&leadChars<260&&leadEnd<3){leadChars+=n.no[leadEnd].length;leadEnd++}
    oH+=`<h3>${tr('What we know','Lo que sabemos')}</h3>`+n.no.slice(0,leadEnd).map(t=>`<p>${fmtNote(t)}</p>`).join('');
    if(n.no.length>leadEnd){
      const rem=n.no.length-leadEnd;
      oH+=`<button type="button" class="pnotes-tog" data-ptog="notes" aria-expanded="false"><span>${tr(`More notes (+${rem})`,`Más notas (+${rem})`)}</span>${PCHEV}</button><div class="pnotes-more" data-ptog-box="notes" hidden>`+n.no.slice(leadEnd).map(t=>`<p>${fmtNote(t)}</p>`).join('')+'</div>';
    }
  }
  const hasMediaTab=curMed.length>=4;
  if(curMed.length){
    const prevMed=hasMediaTab?curMed.slice(0,6):curMed;
    oH+=`<div class="psec-hd"><h3>${tr('Photos &amp; Documents','Fotos y documentos')} (${curMed.length})</h3>${hasMediaTab?`<button type="button" data-pt="media">${tr(`Browse all ${curMed.length}`,`Ver los ${curMed.length}`)} &rarr;</button>`:''}</div><div class="mstrip">`+prevMed.map((m,idx)=>{const mt=medTitle(m.t);const tagA=ANNOT[m.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button class="mcard" data-lb="p:${idx}">${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`}).join('')+'</div>';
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
        const meta=[c.org,c.place].filter(Boolean).map(esc).join(' · ');
        const badges=(c.years?`<span class="career-yrs">${esc(fmtLocDate(c.years))}</span>`:'')+(c.confidence?tag(c.confidence):'');
        return `<div class="career-card"><div class="career-top"><span class="career-role">${esc(c.role||'')}</span>${badges?`<span class="career-badges">${badges}</span>`:''}</div>${meta?`<div class="career-meta">${meta}</div>`:''}${c.summary?`<div class="career-sum">${fmtNote(c.summary)}</div>`:''}${renderSrcRef(c.source)}</div>`;
      }).join('')+'</div></div>';
    }
    if(sortedEd.length){
      lH+=`<div data-lfp="school"${defLf==='school'?'':' hidden'}><h3>${tr('Education','Educación')}</h3><div class="career-list">`+sortedEd.map(e=>{
        const meta=[e.program,e.place].filter(Boolean).map(esc).join(' · ');
        const badges=(e.years?`<span class="career-yrs">${esc(fmtLocDate(e.years))}</span>`:'')+(e.confidence?tag(e.confidence):'');
        return `<div class="career-card"><div class="career-top"><span class="career-role">${esc(e.school||'')}</span>${badges?`<span class="career-badges">${badges}</span>`:''}</div>${meta?`<div class="career-meta">${meta}</div>`:''}${e.summary?`<div class="career-sum">${fmtNote(e.summary)}</div>`:''}${renderSrcRef(e.source)}</div>`;
      }).join('')+'</div></div>';
    }
    if(n.nw&&n.nw.length){
      lH+=`<div data-lfp="news"${defLf==='news'?'':' hidden'}><h3>${tr('In the News','En las noticias')} (${n.nw.length})</h3><div class="news-list">`+n.nw.map(w=>{
        const meta=[w.publication,w.date?fmtLocDate(w.date):''].filter(Boolean).map(esc).join(' · ');
        const conf=w.confidence?tag(w.confidence):'';
        const metaRow=(meta||conf)?`<div class="news-meta">${meta?`<span>${meta}</span>`:''}${conf}</div>`:'';
        const u=safeHref(w.url||(w.source&&S[w.source]?S[w.source].u:''));
        const srcObj=w.source&&S[w.source]?S[w.source]:null;
        const srcHtml=srcObj?`<div class="news-src">${tr('Source','Fuente')}: ${esc(srcObj.t)}</div>`:'';
        const inner=`${metaRow}<div class="news-title">${esc(w.title||'')}${u?' &#8599;':''}</div>${w.summary?`<div class="news-sum">${u?fmtPlain(w.summary):fmtNote(w.summary)}</div>`:''}${srcHtml}`;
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
    mH+=`<div class="pseg-wrap"><div class="pill" data-pseg="media" role="tablist">`+mSubs.map(([k,lbl,cnt])=>`<button type="button" role="tab" data-pmf="${k}" class="${defMf===k?'on':''}">${lbl}<b>${cnt}</b></button>`).join('')+'</div></div>';
    mH+=`<div class="pmed-grid">`+curMed.map((m,idx)=>{
      const mt=medTitle(m.t);const isA=Boolean(ANNOT[m.u]);const cat=m.k==='photo'?'photo':(isA?'annot':'rec');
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
      const items=l.map((k,ix)=>`<div class="psrc-it" data-srcgi="${gi}" data-srct="${esc(fold(S[k].t))}"${big&&ix>=4?' hidden data-srcx="1"':''}>${srcItem(k)}</div>`).join('');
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
const mark=()=>{if(view==='tree')schedPlace()};

/* ---------- records & photo gallery ---------- */
let rmode='gal',gkind='all',curGal=[],galLim=60,srcWho=null,galLine=null;
function records(){if(!srcWho){srcWho={};ids.forEach(i=>N[i].s.forEach(k=>S[k]&&(srcWho[k]=srcWho[k]||[]).push(i)));Object.values(srcWho).forEach(arr=>arr.sort(byBirthId))}
  const who=srcWho,srcCount=Object.keys(who).length;galLim=60;
  const lineSet=galLine&&N[galLine]?(anc[galLine]||(anc[galLine]=up(galLine))):null;
  const baseGal=lineSet?GAL.filter(x=>x.i&&lineSet.has(x.i)):GAL;
  $('records').innerHTML=`<div class="seg"><div class="pill"><button data-rm="gal" class="${rmode==='gal'?'on':''}">${tr('Photos &amp; Scans','Fotos y documentos')} (${GAL.length})</button><button data-rm="src" class="${rmode==='src'?'on':''}">${tr('All Sources','Todas las fuentes')} (${srcCount})</button></div></div>
  <h2 style="font-size:30px">${rmode==='gal'?tr('Photos &amp; Historical Scans','Fotos y documentos históricos'):tr('Records &amp; Sources','Registros y fuentes')}</h2>
  <p class="mut">${rmode==='gal'?tr('Original birth certificates, parish baptisms, marriage records, and family photographs. Tap any image to zoom in.','Partidas de nacimiento, bautismos parroquiales, actas de matrimonio y fotografías familiares. Toca cualquier imagen para ampliarla.'):tr('Every source in the tree and who it supports. Links open the original site.','Cada fuente en el árbol y a quién respalda. Los enlaces abren el sitio original.')}</p>
  ${rmode==='gal'&&lineSet?`<div class="row" style="margin:0 0 10px"><button class="act on" id="gal-clr">${tr(`Filtered: ${esc(first(galLine))}'s line (${baseGal.length})`,`Filtro: línea de ${esc(first(galLine))} (${baseGal.length})`)} &times;</button></div>`:''}
  ${rmode==='gal'?`<div class="row" style="margin:0 0 10px"><button class="act${gkind==='all'?' on':''}" aria-pressed="${gkind==='all'}" data-gk="all">${tr('All','Todo')} (${baseGal.length})</button><button class="act${gkind==='photo'?' on':''}" aria-pressed="${gkind==='photo'}" data-gk="photo">${tr('Family Photos','Fotos familiares')} (${baseGal.filter(x=>x.k==='photo').length})</button><button class="act${gkind==='doc'?' on':''}" aria-pressed="${gkind==='doc'}" data-gk="doc">${tr('Certificates &amp; Records','Actas y registros')} (${baseGal.filter(x=>x.k==='doc').length})</button><button class="act${gkind==='headstone'?' on':''}" aria-pressed="${gkind==='headstone'}" data-gk="headstone">${tr('Headstones','Lápidas')} (${baseGal.filter(x=>x.k==='headstone').length})</button></div>`:''}
  <div class="fwrap"><input id="rq" placeholder="${rmode==='gal'?tr('Filter photos & scans by name, year or document type','Filtrar fotos y documentos por nombre, año o tipo'):tr('Filter by person, place or title','Filtrar por persona, lugar o título')}"><button class="fclr" id="rqx" hidden aria-label="${tr('Clear filter','Limpiar filtro')}">&times;</button></div><div class="sm mut" id="rcnt" style="margin:6px 0 4px"></div><div id="rlist"></div>`;
  const renderGal=()=>{
    const kLbl=k=>k==='photo'?tr('Photo','Foto'):k==='headstone'?tr('Headstone','Lápida'):tr('Scan','Doc.');
    const slice=curGal.slice(0,galLim);
    $('rcnt').textContent=tr(`Showing ${slice.length} of ${curGal.length} items`,`Mostrando ${slice.length} de ${curGal.length} elementos`);
    $('rlist').innerHTML=slice.length?`<div class="ggrid">`+slice.map((x,idx)=>{const xt=medTitle(x.t);return `<button class="gcard${idx<20?' stagger':''}" style="${idx<20?`--d:${idx*22}ms`:''}" data-lb="g:${idx}"><span class="gc-tag${x.k==='photo'?' photo':''}">${kLbl(x.k)}</span><img src="${esc(th(x.u))}" alt="${esc(xt)}" loading="lazy" decoding="async"><div class="gc-b"><div class="gc-t">${esc(xt)}</div><div class="gc-m">${x.i&&N[x.i]?esc(dispName(x.i)):(x.k==='photo'?tr('Family photo','Foto familiar'):x.k==='headstone'?tr('Headstone','Lápida'):tr('Historical scan','Documento histórico'))}</div></div></button>`}).join('')+'</div>'+(curGal.length>galLim?`<div class="row" style="justify-content:center;margin-top:16px"><button class="act" id="galmore">${tr(`Show more (${curGal.length-galLim} remaining)`,`Mostrar más (quedan ${curGal.length-galLim})`)}</button></div>`:''):`<p class="mut">${tr('No photos or scans match that filter.','Ninguna foto o documento coincide con ese filtro.')}</p>`;
    const gm=$('galmore');if(gm)gm.onclick=()=>{galLim+=60;renderGal()};
  };
  const draw=()=>{const raw=$('rq').value,v=fold(raw.trim());$('rqx').hidden=!raw;galLim=60;
    if(rmode==='gal'){
      curGal=baseGal.filter(x=>{
        if(gkind!=='all'&&x.k!==gkind)return false;
        if(!v)return true;
        if(!x._f)x._f=fold(x.t+' '+medTitle(x.t)+' '+(x.i&&N[x.i]?N[x.i].n+' '+N[x.i].bp:''));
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
  $('rq').oninput=()=>{clearTimeout(rqt);rqt=setTimeout(draw,80)};$('rqx').onclick=()=>{$('rq').value='';draw();$('rq').focus()};draw();requestAnimationFrame(()=>syncSlider($('records').querySelector('.seg .pill'),true))}

/* ---------- timeline ---------- */
let tmode='anc',tkind='all',tdir='asc',tlEv=[],tlLim=120,tlLine=null,tlMaxYr=null,tlConfOnly=false;
try{const sd=localStorage.getItem('ft_tdir');if(sd==='asc'||sd==='desc')tdir=sd}catch{}
const documented=i=>!N[i].pub;
function renderTlRows(){
  const seen=new Set(),dotCls=w=>w==='migrated'||w==='arrived'?'migrated':w;
  const evLbl=w=>lang!=='es'?w:({born:'nació',married:'se casó',migrated:'migró',arrived:'migró',died:'falleció'}[w]||w);
  const snip=notes=>{if(!notes||!notes.length)return '';const raw=notes[0].replace(/\[([^\]]+)\]\((?:https?:\/\/|documents\/|ancestry\/media\/)[^)]+\)/g,'$1').replace(/\s+/g,' ').trim();if(raw.length<=150)return raw;const cut=raw.slice(0,150).replace(/\s+\S*$/,'');return cut+'…'};
  const slice=tlEv.slice(0,tlLim);
  $('tlrows').innerHTML=slice.map(([y,i,what,t,loc,orig,meta],ix)=>{const n=N[i],k=Math.floor(y/100)*100,a=seen.has(k)?'':` id="c${k}"`;seen.add(k);const sn=what==='born'&&!n.pub?snip(n.no):'';
    const ag=what!=='born'?fmtAge(calcAge(n,t,y)):'';
    const migRoute=what==='migrated'?fmtMigration(orig,loc):'';
    const mTag=what==='migrated'?migTag(meta):'';
    const locPart=what==='migrated'?(migRoute?' · '+migRoute:''):(loc?(what==='born'?' · '+flagHtml(n,true)+esc(loc):' · '+esc(loc)):(what==='born'&&birthFlag(n)?flagHtml(n):''));
    return `<div class="ev"${a} data-eix="${ix}" data-yr="${y}"><div class="yr">${y}</div><div class="body">${ppRow(i,{cls:'ev-row',sub:`<i class="ev-dot ${dotCls(what)}"></i>${evLbl(what)}${t!==String(y)?' '+esc(t):''}${ag?' · '+esc(ag):''}${locPart}${mTag?' '+mTag:''}${rel(i)?' · '+esc(rel(i)):''}`})}${sn?`<div class="sm" style="margin-top:4px">${esc(sn)}</div>`:''}${n.pub?`<span class="tag public">${tr('public tree','árbol público')}</span>`:''}</div></div>`}).join('')+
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
  const seg=`<div class="seg"><div class="pill"><button data-tlv="stories" class="on">${tr('Stories','Historias')} (${items.length})</button><button data-tlv="events">${tr('All events','Todos los eventos')}</button></div>${linePill}<div class="pill"><button data-tdir="asc" class="${tdir==='asc'?'on':''}">${tr('Oldest','Antiguos')} &uarr;</button><button data-tdir="desc" class="${tdir==='desc'?'on':''}">${tr('Newest','Recientes')} &darr;</button></div></div>`;
  const cards=sorted.map(st=>{
    const imgHtml=st.image?`<img class="tl-st-img" src="${esc(th(st.image))}" alt="${esc(locTxt(st.title))}" data-lburl="${esc(st.image)}" loading="lazy" decoding="async">`:'';
    const validPpl=(st.people||[]).filter(pid=>N[pid]);
    const pplHtml=validPpl.length?`<div class="tl-st-ppl">${validPpl.map(pid=>ppChip(pid)).join('')}</div>`:'';
    const chObj=st.chapter&&STORY&&STORY.chapters?STORY.chapters.find(c=>c.id===st.chapter):null;
    const chBtn=st.chapter?`<button type="button" class="tl-st-ch" data-stch="${esc(st.chapter)}" title="${chObj?esc(locTxt(chObj.title)):''}">${tr('Read in Family Story','Leer en Historia Familiar')} &rarr;</button>`:'';
    const lineBadge=canFilter&&isMine(st)?`<span class="st-badge" style="margin-bottom:6px;display:inline-block">${esc(tr(`${first(viewer)}'s line`,`Línea de ${first(viewer)}`))}</span>`:'';
    return `<article class="tl-st"><div class="tl-st-yr">${esc(String(st.year))}</div><div class="tl-st-body">${lineBadge}<h3>${esc(locTxt(st.title))}</h3>${imgHtml}<p>${esc(locTxt(st.body))}</p>${pplHtml||chBtn?`<div class="tl-st-foot">${pplHtml}${chBtn}</div>`:''}</div></article>`;
  }).join('');
  $('timeline').innerHTML=seg+`<div class="tl-stories">${cards}</div>`;
  if($('tlscrub'))$('tlscrub').classList.remove('on');
  $('v-timeline').scrollTop=0;
  requestAnimationFrame(()=>$('timeline').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p,true)));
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
  $('timeline').innerHTML=`<div class="seg">${hasTlSt?`<div class="pill"><button data-tlv="stories">${tr('Stories','Historias')} (${STORY.timeline.length})</button><button data-tlv="events" class="on">${tr('All events','Todos los eventos')}</button></div>`:''}<div class="pill"><button data-tm="anc" class="${tmode==='anc'?'on':''}">${tr(`${esc(first(me))}'s ancestors`,`Ancestros de ${esc(first(me))}`)}</button><button data-tm="all" class="${tmode==='all'?'on':''}">${tr('Everyone','Todos')}</button></div><div class="pill"><button data-tdir="asc" class="${tdir==='asc'?'on':''}">${tr('Oldest','Antiguos')} &uarr;</button><button data-tdir="desc" class="${tdir==='desc'?'on':''}">${tr('Newest','Recientes')} &darr;</button></div></div>
  ${fParts.length?`<div class="row" style="justify-content:center;margin:0 0 10px"><button class="act on" id="tl-clr">${esc(fParts.join(' · '))} &times;</button></div>`:''}
  <div class="row" style="justify-content:center;margin:0 0 12px">${fBtn('all',tr('All','Todo'))}${fBtn('born',tr('Births','Nacimientos'))}${fBtn('married',tr('Marriages','Matrimonios'))}${fBtn('migrated',tr('Migrations','Migraciones'))}${fBtn('died',tr('Deaths','Fallecimientos'))}</div>
  <div class="sm mut">${lang==='es'?`${tlEv.length.toLocaleString()} evento${tlEv.length===1?'':'s'} en ${ks.length} siglo${ks.length===1?'':'s'}. Toca una barra o usa la barra lateral para saltar.`:`${tlEv.length.toLocaleString()} event${tlEv.length===1?'':'s'} across ${ks.length} centur${ks.length===1?'y':'ies'}. Tap a bar or drag the side scrubber to jump.`}</div><div class="hist">${ks.map((k,ix)=>`<button data-jump="${k}" aria-label="${k}s: ${c[k]} ${tr('events','eventos')}">${c[k]}<i style="height:${Math.max(3,c[k]/max*80)}px;--d:${Math.min(ix*28,280)}ms"></i>${k}s</button>`).join('')}</div>`+
  (minCent<1550?`<p class="sm mut">${tr('Entries before 1550 are unverified public-tree material.','Los registros anteriores a 1550 provienen de árboles públicos sin verificar.')}</p>`:'')+`<div id="tlrows"></div>`;
  renderTlRows();renderTlScrub();$('v-timeline').scrollTop=0;requestAnimationFrame(()=>$('timeline').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p,true)))}

/* ---------- places ---------- */
const REG=C.regions||{NorthAmerica:[-130,-60,14,62],SouthAmerica:[-82,-34,-56,14],Europe:[-11,35,35,65],MiddleEast:[26,62,12,42],Africa:[-20,52,-36,36],Asia:[60,148,-10,56],Oceania:[110,180,-48,0],World:[-168,180,-58,84]};
const REG_LBL=C.regionLabels||{NorthAmerica:['North America','Norteamérica'],SouthAmerica:['South America','Sudamérica'],Europe:['Europe','Europa'],MiddleEast:['Middle East','Medio Oriente'],Africa:['Africa','África'],Asia:['Asia','Asia'],Oceania:['Oceania','Oceanía'],World:['World','Mundo']};
let M={lon:8,lat:47,k:40},onlyId=null,mapReady=false,mapBranch='all',mapMinYr=null,mapMaxYr=null,mapEndpoints=false,curReg=(C.defaultRegion&&REG[C.defaultRegion])?C.defaultRegion:Object.keys(REG)[0];
let showArcs=true,showHeat=true,showPhotoPins=true;
const TL_SPEEDS=[0.5,1,1.5,2];
let tlActive=false,tlPlaying=false,tlTimer=0,tlSaved=null,tlSpeed=1;
try{const sp=+localStorage.getItem('ft_tlspeed');if(TL_SPEEDS.includes(sp))tlSpeed=sp}catch{}
const KX=Math.cos(44*Math.PI/180); // one projection for every region
function mapMinK(){
  const m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  return Math.max(0.85,Math.min((W-36)/(360*KX),(H-130)/148));
}
function clampMap(t){
  const m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  const k=Math.max(mapMinK(),Math.min(6000,t.k));
  const halfLon=(W/2)/(KX*k),halfLat=(H/2)/k;
  let lon=t.lon,lat=t.lat;
  if(halfLon>=175)lon=Math.max(-18,Math.min(18,lon));
  else{const lim=180-halfLon*0.62;lon=Math.max(-lim,Math.min(lim,lon))}
  if(halfLat>=70)lat=Math.max(-5,Math.min(28,lat));
  else{const maxLat=85-halfLat*0.5,minLat=-62+halfLat*0.5;lat=Math.max(Math.min(minLat,maxLat),Math.min(Math.max(minLat,maxLat),lat))}
  return {lon,lat,k};
}
function renderRegions(){
  const avail=Object.keys(REG).filter(r=>{const [a,b,c,d]=REG[r];return ids.some(i=>{const l=N[i].ll;return l&&l[1]>a&&l[1]<b&&l[0]>c&&l[0]<d})});
  if(avail.length&&!avail.includes(curReg))curReg=avail[0];
  $('regions').innerHTML=avail.map(r=>`<button data-reg="${r}" class="${curReg===r?'on':''}">${esc(tr(...(REG_LBL[r]||[r,r])))}</button>`).join('');
}
function toggleMapOpts(on){
  const el=$('mapopts'),btn=$('moptbtn');
  const next=on===undefined?!el.classList.contains('on'):!!on;
  el.classList.toggle('on',next);
  btn.setAttribute('aria-expanded',String(next));
  btn.classList.toggle('on',next);
}
function mapBranches(){
  const bs=[['all',tr('Everyone','Todos')]];
  if(me!==ROOT&&N[me]&&N[me].pa.length)bs.push([me,first(me)]);
  if(N[ROOT])N[ROOT].pa.forEach(([p])=>N[p].pa.forEach(([g])=>{if(!bs.some(([k])=>k===g))bs.push([g,first(g)])}));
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
function mapYearBounds(){
  const set=mapSet();
  let minB=Infinity,maxB=-Infinity;
  ids.forEach(i=>{
    const n=N[i];
    if(!n.ll||!n.b)return;
    if(set&&!set.has(i))return;
    if(n.b<minB)minB=n.b;
    if(n.b>maxB)maxB=n.b;
  });
  if(!isFinite(minB))return {lo:1500,hi:2000,start:1550,step:10};
  const spanRaw=Math.max(1,maxB-minB);
  const step=spanRaw<=25?1:spanRaw<=80?5:10;
  const lo=Math.floor(minB/step)*step;
  const hi=Math.max(lo+step,Math.ceil(maxB/step)*step);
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
  $('m-branch').innerHTML=bs.map(([k,l])=>`<button data-mb="${esc(k)}" class="${mapBranch===k?'on':''}">${esc(l)}</button>`).join('');
  $('yrmin').min=lo;$('yrmin').max=hi;$('yrmin').step=step;$('yrmin').value=effMin;
  $('yrmax').min=lo;$('yrmax').max=hi;$('yrmax').step=step;$('yrmax').value=effMax;
  const span=Math.max(1,hi-lo);
  const p0=(effMin-lo)/span*100,p1=(effMax-lo)/span*100;
  $('dr-fill').style.left=p0+'%';$('dr-fill').style.width=Math.max(0,p1-p0)+'%';
  if($('m-yrscale'))$('m-yrscale').innerHTML=`<span>${lo}</span><span>${Math.round((lo+hi)/2)}</span><span>${hi}</span>`;
  const set=mapSet(),nb=12,bSpan=Math.max(1,Math.ceil((hi-lo)/nb));
  const buckets=[];for(let k=0;k<nb;k++){const y0=lo+k*bSpan,y1=Math.min(hi,y0+bSpan-1);if(y0<=hi)buckets.push([y0,y1,0])}
  ids.forEach(i=>{const n=N[i];if(!n.ll||(set&&!set.has(i)))return;const y=n.b;if(!y)return;const idx=Math.max(0,Math.min(buckets.length-1,Math.floor((y-lo)/bSpan)));buckets[idx][2]++});
  const peak=Math.max(1,...buckets.map(b=>b[2]));
  const yrFiltered=mapMinYr!==null||mapMaxYr!==null;
  $('m-spark').innerHTML=buckets.map(([y0,y1,c])=>`<i class="${!yrFiltered||(y1>=effMin&&y0<=effMax)?'on':''}" style="height:${c?Math.max(14,Math.round(Math.sqrt(c/peak)*100)):6}%" title="${y0}–${y1}: ${c} ${tr('births','nacimientos')}"></i>`).join('');
  const yrTxt=!yrFiltered?tr('All years','Todos los años'):effMin===effMax?String(effMin):`${effMin} – ${effMax}`;
  $('m-yrval').textContent=yrTxt+(shownCount!==undefined?` · ${shownCount} ${tr('people','personas')}`:'');
  const active=mapBranch!=='all'||yrFiltered||mapEndpoints;
  if($('m-front'))$('m-front').innerHTML=`<button data-mf="0" class="${!mapEndpoints?'on':''}">${tr('All moves','Todos los viajes')}</button><button data-mf="1" class="${mapEndpoints?'on':''}">${tr('Birth & final place','Origen y destino')}</button>`;
  if($('m-layers'))$('m-layers').innerHTML=`<button data-ml="photos" class="${showPhotoPins?'on':''}">${tr('Photo pins','Fotos')}</button><button data-ml="heat" class="${showHeat?'on':''}">${tr('Heatmap','Calor')}</button><button data-ml="arcs" class="${showArcs?'on':''}">${tr('Journeys','Rutas')}</button>`;
  $('m-rst-wrap').hidden=!active;
  $('moptbtn').classList.toggle('active',active);
  syncMapDock();
  const parts=[];
  if(mapBranch!=='all'){const nm=bs.find(([k])=>k===mapBranch)?.[1];if(nm)parts.push(nm)}
  if(yrFiltered)parts.push(`${effMin}–${effMax}`);
  if(mapEndpoints)parts.push(tr('Birth & final','Origen y destino'));
  $('moptlbl').textContent=parts.length?parts.join(' · '):tr('Filters','Filtros');
}
let mapAnimRaf=0;
function stopMapAnim(){if(mapAnimRaf){cancelAnimationFrame(mapAnimRaf);mapAnimRaf=0}}
function animateMapTo(target,dur=420,onDone){
  stopMapAnim();
  const dst=clampMap(target);
  if(REDUCED()||dur<=0){M=dst;drawMap(false,false);schedUrlSync();if(onDone)onDone();return}
  const lon0=M.lon,lat0=M.lat,k0=M.k,lon1=dst.lon,lat1=dst.lat,k1=dst.k,t0=performance.now();
  const step=now=>{
    const p=Math.min(1,(now-t0)/dur),e=easeOut(p);
    M.lon=lon0+(lon1-lon0)*e;M.lat=lat0+(lat1-lat0)*e;M.k=k0*Math.pow(k1/k0,e);
    drawMap(true,false);
    if(p<1)mapAnimRaf=requestAnimationFrame(step);else{mapAnimRaf=0;renderArcFlows(false);schedUrlSync();if(onDone)onDone()}
  };
  mapAnimRaf=requestAnimationFrame(step);
}
function region(name,animate=true){if(!REG[name])name=Object.keys(REG)[0];curReg=name;const m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight,[a,b,c,d]=REG[name];
  const target=clampMap({lon:(a+b)/2,lat:(c+d)/2,k:Math.min(W/((b-a)*KX),(H-200)/(d-c))});
  document.querySelectorAll('#regions button').forEach(x=>x.classList.toggle('on',x.dataset.reg===name));
  requestAnimationFrame(()=>syncSlider($('regions'),!animate));
  if(animate&&mapReady)animateMapTo(target,440);else{stopMapAnim();M=target;drawMap(false,true);schedUrlSync()}}
const sx=o=>($('map').clientWidth||innerWidth)/2+(o-M.lon)*KX*M.k, sy=l=>($('map').clientHeight||innerHeight)/2-(l-M.lat)*M.k;
let pins=[],pinArcs=[],hoverPin=-1,_landPath=null,_admin1Buckets=null,_gratPath=null,_mapCacheKey='',_mapCacheData=null,_arcFlowTimer=0;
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
  const rings=D.R||[];
  for(let ri=0;ri<rings.length;ri++){
    const pts=decodePts(rings[ri]);
    if(pts.length<4)continue;
    _landPath.moveTo(pts[0],pts[1]);
    for(let j=2;j<pts.length;j+=2)_landPath.lineTo(pts[j],pts[j+1]);
    _landPath.closePath();
  }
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
function getMapGroups(){
  const key=`${mapBranch}|${onlyId||''}|${mapMinYr??''}|${mapMaxYr??''}|${mapEndpoints?1:0}`;
  if(_mapCacheKey===key&&_mapCacheData)return _mapCacheData;
  const set=mapSet(),yrFiltered=mapMinYr!==null||mapMaxYr!==null;
  const shown=[];
  const by=Object.create(null);
  const mappedPeople=new Set();
  let placeCount=0;
  const ensureGrp=(ll,name)=>{
    const k=ll[0]+','+ll[1];
    let g=by[k];
    if(!g){g=by[k]={ll,name,ids:[],photos:[],people:new Set()};placeCount++}
    return g;
  };
  const finalStopOf=n=>{
    if(!n.lv&&n.dll&&n.dpl)return [n.dll,n.dpl];
    if(!n.lv&&n.bll&&n.bpl)return [n.bll,n.bpl];
    if(n.ev&&n.ev.length){
      for(let ei=n.ev.length-1;ei>=0;ei--){
        const e=n.ev[ei];
        if(e[5]&&e[6])return [e[5],e[6]];
      }
    }
    return null;
  };
  for(let idx=0;idx<ids.length;idx++){
    const i=ids[idx],n=N[i];
    if(set&&!set.has(i))continue;
    if(yrFiltered){const y=n.b;if(!y||(mapMinYr!==null&&y<mapMinYr)||(mapMaxYr!==null&&y>mapMaxYr))continue}
    shown.push(i);
    if(n.ll){
      const g=ensureGrp(n.ll,n.pl);
      g.ids.push(i);g.people.add(i);mappedPeople.add(i);
      if(n.img&&!n.lv)g.photos.push(i);
    }
    if(mapEndpoints){
      const fin=finalStopOf(n);
      if(fin){const g=ensureGrp(fin[0],fin[1]);g.people.add(i);mappedPeople.add(i)}
    }else{
      if(n.ev){
        for(let ei=0;ei<n.ev.length;ei++){
          const e=n.ev[ei],ell=e[5],epl=e[6],fll=e[7],fpl=e[8];
          if(ell&&epl){const g=ensureGrp(ell,epl);g.people.add(i);mappedPeople.add(i)}
          if(fll&&fpl){const g=ensureGrp(fll,fpl);g.people.add(i);mappedPeople.add(i)}
        }
      }
      if(!n.lv&&n.dll&&n.dpl){
        const g=ensureGrp(n.dll,n.dpl);g.people.add(i);mappedPeople.add(i);
      }else if(!n.lv&&n.bll&&n.bpl){
        const g=ensureGrp(n.bll,n.bpl);g.people.add(i);mappedPeople.add(i);
      }
    }
  }
  const mapped=mappedPeople.size;
  const rawGroups=Object.values(by).sort((a,b)=>(b.ids.length||b.people.size)-(a.ids.length||a.people.size));
  const idToGrp=new Map(),llToGrp=new Map();
  for(let gi=0;gi<rawGroups.length;gi++){
    const g=rawGroups[gi];
    llToGrp.set(g.ll[0]+','+g.ll[1],gi);
    if(g.photos.length>1)g.photos.sort((a,b)=>!!N[a].pub-!!N[b].pub||N[a].g-N[b].g);
    for(let ii=0;ii<g.ids.length;ii++)idToGrp.set(g.ids[ii],gi);
  }
  // Precompute unique place-to-place migration edges once per filter (not per pan/zoom frame!)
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
    // 1. Intergenerational parent -> child birthplace edges
    if(toG!==undefined){
      const cll=cn.ll,pa=cn.pa;
      for(let pi=0;pi<pa.length;pi++){
        const pid=pa[pi][0],pn=N[pid];if(!pn||!pn.ll)continue;
        if(set&&!set.has(pid))continue;
        const fromG=idToGrp.get(pid);
        if(fromG===toG)continue;
        if(haversineKm(pn.ll,cll)<40)continue;
        const ek=fromG!==undefined?(fromG+'>'+toG):('L'+pn.ll[0]+','+pn.ll[1]+'>'+toG);
        let cur=rawEdgeMap.get(ek);
        if(!cur){cur={fg:fromG,fll:fromG===undefined?pn.ll:null,tg:toG,cnt:0};rawEdgeMap.set(ek,cur)}
        cur.cnt++;
      }
    }
    // 2. Person-level life journey edges (all moves vs birth -> final/death place only)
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
      else if(cn.ev&&cn.ev.length&&cn.ev[0][7])pushStop(cn.ev[0][7]);
      const fin=finalStopOf(cn);
      if(fin)pushStop(fin[0]);
    }else{
      if(cn.ll)pushStop(cn.ll);
      if(cn.ev){
        for(let ei=0;ei<cn.ev.length;ei++){
          const e=cn.ev[ei],ell=e[5],fll=e[7];
          if(fll)pushStop(fll);
          if(ell)pushStop(ell);
        }
      }
      if(!cn.lv&&cn.dll)pushStop(cn.dll);
      else if(!cn.lv&&cn.bll)pushStop(cn.bll);
    }
    for(let k=0;k<stops.length-1;k++)addEdge(stops[k].gi,stops[k+1].gi,stops[k].ll,stops[k+1].ll);
  }
  const rawEdges=[...rawEdgeMap.values()];
  _mapCacheKey=key;
  return _mapCacheData={shown,rawGroups,rawEdges,mapped,placeCount};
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
    const dist=Math.hypot(p2.x-p1.x,p2.y-p1.y);
    if(dist<20)continue;
    if((p1.x<-120&&p2.x<-120)||(p1.x>W+120&&p2.x>W+120)||(p1.y<-120&&p2.y<-120)||(p1.y>H+120&&p2.y>H+120))continue;
    const lift=Math.min(130,dist*0.24);
    const cx=(p1.x+p2.x)/2+(p1.y-p2.y)*0.1,cy=(p1.y+p2.y)/2-lift;
    // Trim both ends by pin radius so animated dashes emerge cleanly from pin rims without crossing faces
    const t0=Math.min(0.28,(p1.r+2)/dist),t1=1-Math.min(0.28,(p2.r+2)/dist);
    if(t1<=t0)continue;
    const u0=1-t0,u1=1-t1;
    const x0=u0*u0*p1.x+2*u0*t0*cx+t0*t0*p2.x,y0=u0*u0*p1.y+2*u0*t0*cy+t0*t0*p2.y;
    const x1=u1*u1*p1.x+2*u1*t1*cx+t1*t1*p2.x,y1=u1*u1*p1.y+2*u1*t1*cy+t1*t1*p2.y;
    const ncx=u0*u1*p1.x+(u0*t1+t0*u1)*cx+t0*t1*p2.x,ncy=u0*u1*p1.y+(u0*t1+t0*u1)*cy+t0*t1*p2.y;
    const sw=Math.max(1.2,(Math.min(4,1.25+Math.sqrt(a.cnt)*0.68))*0.72);
    out+=`<path class="arc arc-flow" data-af="${a.f}" data-at="${a.t}" d="M${x0.toFixed(1)} ${y0.toFixed(1)}Q${ncx.toFixed(1)} ${ncy.toFixed(1)} ${x1.toFixed(1)} ${y1.toFixed(1)}" stroke-width="${sw.toFixed(2)}"/>`;
  }
  svg.innerHTML=out;
  syncArcFlowHover();
}
function hideMapHover(){
  const prev=hoverPin;
  hoverPin=-1;
  const mh=$('maphover');if(mh)mh.classList.remove('on');
  if(prev>=0&&showArcs&&view==='places'){renderMapCanvas();syncArcFlowHover()}
}
function showMapHover(k){
  if(k===hoverPin)return;
  hoverPin=k;
  const p=pins[k],mh=$('maphover'),m=$('map-cv')||$('map');
  if(!p||!mh)return;
  if(showArcs&&view==='places'){renderMapCanvas();syncArcFlowHover()}
  const allIds=p.people?[...p.people]:p.ids;
  const cnt=allIds.length;
  const yrs=allIds.map(i=>N[i].b).filter(Boolean);
  const span=yrs.length?(Math.min(...yrs)===Math.max(...yrs)?String(Math.min(...yrs)):`${Math.min(...yrs)}–${Math.max(...yrs)}`):'';
  const co=allIds[0]?originOf(N[allIds[0]]):'';
  const flag=(COUNTRIES[co]&&COUNTRIES[co][0])||'';
  const faces=p.photos.slice(0,4).map(i=>`<img src="${esc(th(N[i].img))}" alt="" decoding="async">`).join('');
  const sample=[...allIds].sort((a,b)=>!!N[a].pub-!!N[b].pub||(N[a].g-N[b].g)).slice(0,2).map(i=>dispName(i)).join(', ');
  const one=cnt===1&&N[allIds[0]]?allIds[0]:null;
  mh.innerHTML=`<div class="mh-t">${flag?`<span>${flag}</span>`:''}<span>${esc(p.places.length>1?p.name+tr(' & nearby',' y alrededores'):p.name)}</span></div>`+
    (one?`<div class="mh-card">${ppCardInner(one)}</div>`:`<div class="mh-m">${cnt} ${lang==='es'?(cnt===1?'persona':'personas'):(cnt===1?'person':'people')}${span?` · ${span}`:''}</div>`+
    (faces?`<div class="mh-faces">${faces}</div>`:'')+
    (sample?`<div class="mh-names">${esc(sample)}${cnt>2?` +${cnt-2}`:''}</div>`:''));
  const rect=m.getBoundingClientRect();
  const px=Math.max(145,Math.min(innerWidth-145,rect.left+p.x));
  const py=Math.max(125,rect.top+p.y-p.r);
  mh.style.left=px+'px';mh.style.top=py+'px';
  mh.classList.add('on');
}
function renderMapCanvas(){
  const cv=$('map-cv');if(!cv)return;
  buildMapPaths();
  const {W,H,dpr}=syncCanvas(cv);
  const ctx=cv.getContext('2d');
  const thm=getTheme();
  const sx0=W/2-M.lon*KX*M.k,sy0=H/2+M.lat*M.k;
  ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.fillStyle=thm.sea;
  ctx.fillRect(0,0,W,H);

  // 1. World graticule & landmass (single Path2D draw!)
  ctx.save();
  ctx.translate(sx0,sy0);
  ctx.scale(M.k,M.k);
  const wx=-180*KX,ww=360*KX;
  ctx.beginPath();ctx.rect(wx,-85,ww,147);ctx.clip();
  ctx.strokeStyle=thm.dark?'rgba(236,235,228,0.08)':'rgba(31,33,29,0.08)';
  ctx.lineWidth=0.7/M.k;
  ctx.stroke(_gratPath);
  ctx.fillStyle=thm.land;
  ctx.fill(_landPath);
  ctx.lineJoin='round';
  ctx.lineCap='round';
  if(_admin1Buckets&&_admin1Buckets.length&&M.k>=10){
    const a1=Math.min(1,(M.k-10)/14);
    const vx0=(-sx0)/M.k,vx1=(W-sx0)/M.k,vy0=(-sy0)/M.k,vy1=(H-sy0)/M.k;
    ctx.save();
    ctx.strokeStyle=thm.dark?`rgba(236,235,228,${(0.18*a1).toFixed(3)})`:`rgba(31,33,29,${(0.16*a1).toFixed(3)})`;
    ctx.lineWidth=0.75/M.k;
    ctx.setLineDash([4/M.k,3/M.k]);
    for(let i=0;i<_admin1Buckets.length;i++){
      const b=_admin1Buckets[i];
      if(b.x1<vx0||b.x0>vx1||b.y1<vy0||b.y0>vy1)continue;
      ctx.stroke(b.path);
    }
    ctx.restore();
  }
  ctx.strokeStyle=thm.dark?'rgba(236,235,228,0.28)':'rgba(31,33,29,0.25)';
  ctx.lineWidth=1.15/M.k;
  ctx.stroke(_landPath);
  ctx.strokeStyle=thm.line;
  ctx.lineWidth=1/M.k;
  ctx.strokeRect(wx,-85,ww,147);
  ctx.restore();

  const {rawGroups}=getMapGroups();
  // 2. Heatmap glow layer
  if(showHeat){
    for(let i=0;i<rawGroups.length;i++){
      const g=rawGroups[i];
      const x=sx0+g.ll[1]*KX*M.k,y=sy0-g.ll[0]*M.k;
      if(x<-160||y<-160||x>W+160||y>H+160)continue;
      const hr=Math.min(130,26+Math.log2(g.ids.length+1)*16+Math.min(28,Math.sqrt(M.k)*1.2));
      const grad=ctx.createRadialGradient(x,y,0,x,y,hr);
      grad.addColorStop(0,thm.dark?'rgba(169,207,198,0.34)':'rgba(46,74,70,0.34)');
      grad.addColorStop(0.48,thm.dark?'rgba(169,207,198,0.12)':'rgba(46,74,70,0.12)');
      grad.addColorStop(1,'rgba(46,74,70,0)');
      ctx.fillStyle=grad;
      ctx.beginPath();ctx.arc(x,y,hr,0,Math.PI*2);ctx.fill();
    }
  }

  // 3. Migration arcs
  if(showArcs&&pinArcs.length){
    let hasFocusArc=false;
    if(hoverPin>=0){
      for(let i=0;i<pinArcs.length;i++){if(pinArcs[i].f===hoverPin||pinArcs[i].t===hoverPin){hasFocusArc=true;break}}
    }
    ctx.save();
    for(let i=0;i<pinArcs.length;i++){
      const a=pinArcs[i],p1=pins[a.f],p2=pins[a.t];
      const dist=Math.hypot(p2.x-p1.x,p2.y-p1.y);
      if(dist<20)continue;
      if((p1.x<-120&&p2.x<-120)||(p1.x>W+120&&p2.x>W+120)||(p1.y<-120&&p2.y<-120)||(p1.y>H+120&&p2.y>H+120))continue;
      const lift=Math.min(130,dist*0.24);
      const cx=(p1.x+p2.x)/2+(p1.y-p2.y)*0.1,cy=(p1.y+p2.y)/2-lift;
      const sw=Math.min(4,1.25+Math.sqrt(a.cnt)*0.68);
      const isHi=hoverPin>=0&&(a.f===hoverPin||a.t===hoverPin);
      ctx.globalAlpha=hasFocusArc?(isHi?0.92:0.12):0.45;
      ctx.strokeStyle=thm.ac;
      ctx.lineWidth=isHi?sw+0.9:sw;
      ctx.beginPath();ctx.moveTo(p1.x,p1.y);ctx.quadraticCurveTo(cx,cy,p2.x,p2.y);ctx.stroke();
      const t=0.82,u=1-t;
      const dx=u*u*p1.x+2*u*t*cx+t*t*p2.x,dy=u*u*p1.y+2*u*t*cy+t*t*p2.y;
      ctx.fillStyle=thm.ac;
      ctx.beginPath();ctx.arc(dx,dy,Math.min(3.5,1.8+Math.sqrt(a.cnt)*0.3),0,Math.PI*2);ctx.fill();
    }
    ctx.restore();
  }

  // 4. Pins + collision-free labels via Spatial Grid
  const LCELL=80,lGrid=new Map();
  const labelFree=(px,ly,half,selfPin)=>{
    const gx0=Math.floor((px-half)/LCELL),gx1=Math.floor((px+half)/LCELL),gy=Math.floor(ly/LCELL);
    for(let gx=gx0;gx<=gx1;gx++)for(let dy=-1;dy<=1;dy++){
      const b=lGrid.get(gx+','+(gy+dy));
      if(b)for(let j=0;j<b.length;j++){const [x,y,h]=b[j];if(Math.abs(x-px)<h+half&&Math.abs(y-ly)<16)return false}
    }
    for(let j=0;j<pins.length;j++){
      const q=pins[j];
      if(q!==selfPin&&Math.abs(q.x-px)<half+q.r&&Math.abs(q.y-ly)<q.r+8)return false;
    }
    const item=[px,ly,half];
    for(let gx=gx0;gx<=gx1;gx++){const k=gx+','+gy;let b=lGrid.get(k);if(!b){b=[];lGrid.set(k,b)}b.push(item)}
    return true;
  };
  ctx.textAlign='center';ctx.textBaseline='middle';
  for(let k=0;k<pins.length;k++){
    const p=pins[k];
    if(p.x<-45||p.y<-45||p.x>W+45||p.y>H+45)continue;
    const r=p.r,hasPic=showPhotoPins&&p.photos.length>0,isHov=k===hoverPin;
    const img=hasPic?getPortrait(N[p.photos[0]].img,()=>renderMapCanvas()):null;
    if(hasPic&&img){
      const ir=r-2.2;
      ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);
      ctx.fillStyle=thm.card;ctx.fill();
      ctx.strokeStyle=isHov?thm.ink:thm.ac;ctx.lineWidth=isHov?2.8:2.2;ctx.stroke();
      ctx.save();ctx.beginPath();ctx.arc(p.x,p.y,ir,0,Math.PI*2);ctx.clip();
      const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max((ir*2)/iw,(ir*2)/ih);
      ctx.drawImage(img,p.x-iw*sc/2,p.y-ir,iw*sc,ih*sc);
      ctx.restore();
      const cntStr=String(p.people?p.people.size:p.ids.length),bw=Math.max(18,cntStr.length*6.8+8);
      const bx=p.x+r*0.72,by=p.y-r*0.72;
      rrect(ctx,bx-bw/2,by-9,bw,18,9);
      ctx.fillStyle=thm.ac;ctx.fill();
      ctx.strokeStyle=thm.card;ctx.lineWidth=1.5;ctx.stroke();
      ctx.font=`700 10.5px ${thm.sans}`;ctx.fillStyle=thm.aci;
      ctx.fillText(cntStr,bx,by+0.5);
    }else{
      ctx.beginPath();ctx.arc(p.x,p.y,r,0,Math.PI*2);
      ctx.fillStyle=thm.ac;ctx.fill();
      ctx.strokeStyle=isHov?thm.ink:thm.card;ctx.lineWidth=isHov?2.5:1.8;ctx.stroke();
      ctx.font=`600 11.5px ${thm.sans}`;ctx.fillStyle=thm.aci;
      ctx.fillText(String(p.people?p.people.size:p.ids.length),p.x,p.y+0.5);
    }
    const text=p.name+(p.places.length>1?' +':''),half=text.length*3.9+5,ly=p.y+r+13;
    if(labelFree(p.x,ly,half,p)){
      ctx.font=`600 11.5px ${thm.sans}`;
      ctx.lineWidth=3;ctx.strokeStyle=thm.sea;ctx.strokeText(text,p.x,ly);
      ctx.fillStyle=thm.ink;ctx.fillText(text,p.x,ly);
    }
  }
}
function hitMapPin(clientX,clientY){
  const cv=$('map-cv');if(!cv)return -1;
  const r=cv.getBoundingClientRect(),x=clientX-r.left,y=clientY-r.top;
  for(let k=pins.length-1;k>=0;k--){
    const p=pins[k],dx=x-p.x,dy=y-p.y,rr=p.r+5;
    if(dx*dx+dy*dy<=rr*rr)return k;
  }
  return -1;
}
function drawMap(moving=false,animPins=false){
  if(!mapReady){buildMapPaths();mapReady=true}
  if(moving)hideMapHover();
  const {rawGroups,rawEdges,mapped,placeCount}=getMapGroups();
  const W=($('map-cv')||$('map')).clientWidth||innerWidth,H=($('map-cv')||$('map')).clientHeight||innerHeight;

  // O(P) Spatial Grid Pin Clustering
  pins=[];
  const grpToPin=new Int32Array(rawGroups.length);
  const PCELL=64,pGrid=new Map();
  const radOf=n=>Math.min(27,12+Math.sqrt(n));
  for(let gi=0;gi<rawGroups.length;gi++){
    const g=rawGroups[gi];
    const x=W/2+(g.ll[1]-M.lon)*KX*M.k,y=H/2-(g.ll[0]-M.lat)*M.k;
    const gr=radOf(g.people?g.people.size:g.ids.length);
    const gx=Math.floor(x/PCELL),gy=Math.floor(y/PCELL);
    let hitIdx=-1;
    outer:for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){
      const b=pGrid.get((gx+dx)+','+(gy+dy));
      if(!b)continue;
      for(let bi=0;bi<b.length;bi++){
        const idx=b[bi],p=pins[idx];
        if(Math.hypot(p.x-x,p.y-y)<radOf(p.people?p.people.size:p.ids.length)+gr+6){hitIdx=idx;break outer}
      }
    }
    if(hitIdx>=0){
      const p=pins[hitIdx];
      p.ids.push(...g.ids);p.places.push(g);
      if(g.people)g.people.forEach(pid=>p.people.add(pid));
      if(g.photos.length)p.photos.push(...g.photos);
    }else{
      hitIdx=pins.length;
      pins.push({x,y,name:g.name,ids:[...g.ids],people:new Set(g.people||g.ids),places:[g],photos:g.photos.length?[...g.photos]:[],r:14});
      const ck=gx+','+gy;let b=pGrid.get(ck);if(!b){b=[];pGrid.set(ck,b)}b.push(hitIdx);
    }
    grpToPin[gi]=hitIdx;
  }
  for(let k=0;k<pins.length;k++){
    const p=pins[k],pcnt=p.people?p.people.size:p.ids.length;
    if(p.places.length>1&&p.photos.length>1)p.photos.sort((a,b)=>!!N[a].pub-!!N[b].pub||N[a].g-N[b].g);
    p.r=(showPhotoPins&&p.photos.length)?Math.min(28,16+Math.sqrt(pcnt)*1.1):Math.min(26,11+Math.sqrt(pcnt));
  }

  // Migration arcs (O(unique place edges) instead of O(N) per pan/zoom frame!)
  pinArcs=[];
  if(showArcs&&rawEdges.length){
    const edgeMap=new Map();
    for(let ei=0;ei<rawEdges.length;ei++){
      const re=rawEdges[ei],toIdx=grpToPin[re.tg];
      let fromIdx=re.fg!==undefined?grpToPin[re.fg]:-1;
      if(fromIdx<0&&re.fll){
        const px=W/2+(re.fll[1]-M.lon)*KX*M.k,py=H/2-(re.fll[0]-M.lat)*M.k;
        const gx=Math.floor(px/PCELL),gy=Math.floor(py/PCELL);
        findNear:for(let dx=-1;dx<=1;dx++)for(let dy=-1;dy<=1;dy++){
          const b=pGrid.get((gx+dx)+','+(gy+dy));
          if(!b)continue;
          for(let bi=0;bi<b.length;bi++){const q=pins[b[bi]];if(Math.hypot(q.x-px,q.y-py)<26){fromIdx=b[bi];break findNear}}
        }
      }
      if(fromIdx<0||fromIdx===toIdx)continue;
      const key=fromIdx+'>'+toIdx;
      let cur=edgeMap.get(key);
      if(!cur){cur={f:fromIdx,t:toIdx,cnt:0};edgeMap.set(key,cur)}
      cur.cnt+=re.cnt;
    }
    pinArcs=[...edgeMap.values()].sort((a,b)=>a.cnt-b.cnt);
  }

  renderMapCanvas();
  renderArcFlows(moving);
  const uiKey=`${_mapCacheKey}|${lang}|${showPhotoPins?1:0}${showHeat?1:0}${showArcs?1:0}${tlActive?1:0}`;
  if(!moving||drawMap._uiKey!==uiKey){
    drawMap._uiKey=uiKey;
    renderMapOpts(mapped);
    if(tlActive){
      const {hi,start,step}=mapYearBounds();
      const cur=mapMaxYr===null?hi:Math.max(start,Math.min(hi,mapMaxYr));
      $('mt-scrub').min=String(start);
      $('mt-scrub').max=String(hi);
      $('mt-scrub').step=String(step);
      $('mt-yr').textContent=String(cur);
      $('mt-scrub').value=String(cur);
      $('mt-cnt').textContent=`${mapped.toLocaleString()} ${tr('people','personas')}`;
    }
    syncPlacePanel();
    $('mapnote').innerHTML=`<div class="leg-h">${mapEndpoints?tr('Birth & final places','Origen y destino'):tr('Places & journeys','Lugares y viajes')}</div><span style="color:var(--ink)">${mapped.toLocaleString()} ${tr('people','personas')} ${tr('in','en')} ${placeCount} ${lang==='es'?(placeCount===1?'lugar':'lugares'):(placeCount===1?'place':'places')}</span>${mapBranch==='one'&&onlyId?`<span>${tr(`Showing ${esc(dispName(onlyId))} and ancestors`,`Mostrando a ${esc(dispName(onlyId))} y antepasados`)}</span>`:''}<div class="leg-tip">${showArcs?tr('Hover pins to trace journeys · Tap to explore','Pasa sobre un punto para ver rutas · Toca para explorar'):tr('Tap any pin to see births & events','Toca cualquier punto para ver nacimientos y eventos')}</div>`;
  }
}
const mappedIds=ids.filter(i=>N[i].ll);
let mapRaf=0;
function schedMap(){if(!mapRaf)mapRaf=requestAnimationFrame(()=>{mapRaf=0;drawMap(true,false);schedUrlSync()})}
function zoomMap(f,cx=innerWidth/2,cy=innerHeight/2,animate=false){
  const m=$('map-cv')||$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  const k=Math.max(mapMinK(),Math.min(6000,M.k*f));
  const lon=M.lon+(cx-W/2)/(KX*M.k),lat=M.lat-(cy-H/2)/M.k;
  const target=clampMap({k,lon:lon-(cx-W/2)/(KX*k),lat:lat+(cy-H/2)/k});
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

function stopTimeLapse(restore=false){
  if(tlTimer){clearInterval(tlTimer);tlTimer=0}
  tlPlaying=false;
  if($('mt-play'))$('mt-play').innerHTML='&#9654;';
  if(restore){
    tlActive=false;
    $('maptime').classList.remove('on');
    if(tlSaved){mapMinYr=tlSaved[0];mapMaxYr=tlSaved[1];tlSaved=null}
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
    tlActive=true;
    $('maptime').classList.add('on');
    mapMinYr=null;
    if(mapMaxYr===null||mapMaxYr>=hi||mapMaxYr<start)mapMaxYr=start;
  }
  if(mapMaxYr===null||mapMaxYr>=hi)mapMaxYr=start;
  tlPlaying=true;
  $('mt-play').innerHTML='&#9646;&#9646;';
  syncTlSpeed();
  syncMapDock();
  drawMap(false,false);
  startTlTimer();
}
function flyToPlace(lat,lon,name){
  $('panel').classList.remove('on');
  animateMapTo({lat,lon,k:Math.max(M.k,35)},460,()=>{
    drawMap(false,false);
    const px=pins.findIndex(p=>p.name===name||p.places.some(g=>g.name===name));
    if(px>=0)pinList(px);
  });
}
let placeTab='people',placeQ='',placeK=-1,placeMed=[],placePin=null,placeFilters='';
// An open place panel follows the map filters: re-read its pin, or close if nothing is left there
function syncPlacePanel(){
  const el=$('panel');
  if(!placePin||placeFilters===_mapCacheKey||!el.classList.contains('on')||!$('pl-body'))return;
  let k=-1;
  for(const g of [placePin,...placePin.places]){k=pins.findIndex(p=>p.places.some(x=>x.name===g.name));if(k>=0)break}
  if(k<0){el.classList.remove('on');placePin=null;syncUrl();return}
  const top=el.scrollTop;
  placeK=k;renderPinList(k);
  el.scrollTop=top;
}
function _placeEvents(p){
  const names=new Set([p.name,...(p.places||[]).map(g=>g.name)]),pSet=new Set(p.ids),evs=[];
  // Match on the pin the map placed it at, not on words: "United States" is in most US addresses
  const here=label=>Boolean(label)&&names.has(label);
  ids.forEach(i=>{
    const n=N[i];if(!n)return;
    if(pSet.has(i)&&(n.b||n.bp))evs.push({y:n.b||9999,dt:n.bd||n.bt||'',kind:tr('Born','Nacimiento'),i,detail:n.bp||p.name});
    if(n.ev)n.ev.forEach(([y,ft,dt,loc,orig,,epl,,fpl,meta])=>{
      if(n.lv&&ft!=='Migration')return;
      if(here(epl)||here(fpl)){
        const lbl=ft==='Marriage'?tr('Married','Matrimonio'):(ft==='Migration'||ft==='Arrival')?tr('Migrated','Migración'):ft==='Naturalization'?tr('Naturalized','Naturalización'):ft==='Residence'?tr('Residence','Residencia'):ft==='Military'?tr('Military','Militar'):ft;
        evs.push({y:y||9999,dt:dt||(y?String(y):''),kind:lbl,i,detail:[orig,loc].filter(Boolean).join(' → '),meta:meta||null});
      }
    });
    if(!n.lv&&n.dp&&here(n.dpl))evs.push({y:n.d||9999,dt:n.dd||n.dt||'',kind:tr('Died','Fallecimiento'),i,detail:n.dp});
    if(!n.lv&&n.bur&&here(n.bpl))evs.push({y:n.d||9999,dt:n.dd||n.dt||'',kind:tr('Buried','Sepultura'),i,detail:n.bur});
  });
  evs.sort((a,b)=>a.y-b.y);
  return evs;
}
function renderPinBody(p,l,evs){
  const q=fold(placeQ).trim();
  const box=$('pl-body');if(!box)return;
  if(placeTab==='events'){
    const f=q?evs.filter(e=>fold(dispName(e.i)+' '+e.kind+' '+e.dt+' '+e.detail).includes(q)):evs;
    box.innerHTML=f.length?f.slice(0,180).map(e=>ppRow(e.i,{cls:'pl-ev',sub:esc(e.detail)+(e.meta?(' '+migTag(e.meta)):''),right:`${esc(e.kind)} <b>${esc(e.dt|| (e.y<9999?String(e.y):'—'))}</b>`})).join('')+(f.length>180?`<p class="mut sm">+${f.length-180} ${tr('more','más')}</p>`:''):`<p class="mut sm">${tr('No matching events.','No hay eventos que coincidan.')}</p>`;
  }else{
    const f=q?l.filter(i=>fold(dispName(i)+' '+(N[i].bt||'')+' '+(N[i].bp||'')).includes(q)):l;
    box.innerHTML=f.length?f.slice(0,150).map(i=>per(i)).join('')+(f.length>150?`<p class="mut">${tr(`${f.length-150} more. Narrow with the filter above.`,`${f.length-150} más. Filtra arriba para reducir.`)}</p>`:''):`<p class="mut sm">${tr('No matching people.','No hay personas que coincidan.')}</p>`;
  }
}
function hideMapToast(){const mt=$('map-toast');if(mt)mt.hidden=true}
function showMapToast(msg){const mt=$('map-toast');if(!mt)return;mt.innerHTML=`<span>${esc(msg)}</span><button type="button" id="map-toast-x" aria-label="${tr('Dismiss','Cerrar')}">&times;</button>`;mt.hidden=false}
function renderPinList(k,p=pins[k]){
  hideMapHover();hideMapToast();
  if(!p)return;
  placePin=p;placeFilters=_mapCacheKey;
  const byBirth=(a,b)=>(N[a].b||9999)-(N[b].b||9999),born=[...p.ids].sort(byBirth),l=[...(p.people||p.ids)].sort(byBirth),el=$('panel');
  // With a map filter on, events come from the same people the pin counts
  const filtered=mapBranch!=='all'||mapMinYr!==null||mapMaxYr!==null||mapEndpoints;
  const evs=filtered?_placeEvents(p).filter(e=>l.includes(e.i)):_placeEvents(p);
  if(k!==placeK){placeK=k;placeQ='';placeTab=(l.length===0&&evs.length>0)?'events':'people'}
  sel=null;
  const wasOpen=el.classList.contains('on');
  const allYrs=[...born.map(i=>N[i].b),...evs.map(e=>e.y<9999?e.y:0)].filter(Boolean);
  const span=allYrs.length?(Math.min(...allYrs)===Math.max(...allYrs)?String(Math.min(...allYrs)):`${Math.min(...allYrs)}–${Math.max(...allYrs)}`):'';
  // The flag is the place's country, never the birth country of whoever passed through
  let co=countryOfPlace(p.name);
  if(co==='unk')co=born[0]?originOf(N[born[0]]):countryOfPlace(evs[0]?evs[0].detail.split(' → ').pop():'');
  const flag=(COUNTRIES[co]&&COUNTRIES[co][0])||'';
  const title=p.places.length>1?p.name+tr(' and nearby',' y alrededores'):p.name;
  const facesHtml=p.photos.length?`<div class="pfaces">${p.photos.slice(0,12).map(i=>`<button class="pface" data-go="${esc(i)}"><img src="${esc(th(N[i].img))}" alt="${esc(dispName(i))}" loading="lazy" decoding="async"><span>${esc(dispName(i))}</span></button>`).join('')}</div>`:'';

  // Local archive scans & documents tied to people at this place
  const seenU=new Set();placeMed=[];
  born.forEach(i=>{(N[i].med||[]).forEach(m=>{if(m.k!=='photo'&&!seenU.has(m.u)&&placeMed.length<12){seenU.add(m.u);placeMed.push({...m,i})}})});
  const docsHtml=placeMed.length?`<h3 style="margin-top:12px">${tr('Archive records from here','Registros de archivo')} (${placeMed.length})</h3><div class="mstrip">`+placeMed.map((m,idx)=>{const mt=medTitle(m.t);const tagA=ANNOT[m.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button class="mcard" data-lb="pl:${idx}">${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`}).join('')+'</div>':'';

  // Build migration connections (arrived from / moved to)
  const pSet=new Set(p.ids),fromMap=new Map(),toMap=new Map();
  const childOf=new Map();
  ids.forEach(i=>N[i].pa.forEach(([pa])=>{if(pSet.has(pa))(childOf.get(pa)||childOf.set(pa,[]).get(pa)).push(i)}));
  p.ids.forEach(i=>{
    const ll=N[i].ll;if(!ll)return;
    N[i].pa.forEach(([pa])=>{
      const pn=N[pa];if(!pn||!pn.ll||pSet.has(pa)||haversineKm(pn.ll,ll)<40)return;
      const c=fromMap.get(pn.pl)||{name:pn.pl,ll:pn.ll,cnt:0};c.cnt++;fromMap.set(pn.pl,c);
    });
    (childOf.get(i)||[]).forEach(ch=>{
      const cn=N[ch];if(!cn||!cn.ll||pSet.has(ch)||haversineKm(ll,cn.ll)<40)return;
      const c=toMap.get(cn.pl)||{name:cn.pl,ll:cn.ll,cnt:0};c.cnt++;toMap.set(cn.pl,c);
    });
  });
  const topFrom=[...fromMap.values()].sort((a,b)=>b.cnt-a.cnt).slice(0,5);
  const topTo=[...toMap.values()].sort((a,b)=>b.cnt-a.cnt).slice(0,5);
  let connHtml='';
  if(topFrom.length||topTo.length){
    connHtml='<div class="pconn">';
    if(topFrom.length)connHtml+=`<div class="pconn-h">${tr('Parents arrived from','Padres llegaron desde')}</div><div>${topFrom.map(c=>`<button class="chip" data-fly="${c.ll[0]},${c.ll[1]}|${esc(c.name)}">&#8592; ${esc(c.name)} (${c.cnt})</button>`).join('')}</div>`;
    if(topTo.length)connHtml+=`<div class="pconn-h" style="${topFrom.length?'margin-top:8px':''}">${tr('Children moved to','Hijos se mudaron a')}</div><div>${topTo.map(c=>`<button class="chip" data-fly="${c.ll[0]},${c.ll[1]}|${esc(c.name)}">&#8594; ${esc(c.name)} (${c.cnt})</button>`).join('')}</div>`;
    connHtml+='</div>';
  }
  const subHtml=p.places.length>1?`<div style="margin:6px 0 4px">${p.places.slice(0,10).map(g=>`<button class="chip" data-fly="${g.ll[0]},${g.ll[1]}|${esc(g.name)}">${esc(g.name)} (${g.people.size})</button>`).join('')}${p.places.length>10?`<span class="sm mut"> +${p.places.length-10}</span>`:''}</div><div class="row"><button class="act" data-zpin="${k}">${tr('Zoom in','Acercar')}</button></div>`:'';
  const pinStories=_pinStoryChapters(p);
  const stHtml=pinStories.length?`<h3 style="margin-top:12px">${tr('Stories set here','Historias de este lugar')} (${pinStories.length})</h3><div class="pstory-list">`+pinStories.map(ch=>`<button type="button" class="pstory-card" data-stch="${esc(ch.id)}"><div><b>${esc(locTxt(ch.title))}</b>${ch.subtitle||ch.years?`<small>${esc(ch.years||locTxt(ch.subtitle))}</small>`:''}</div><span>${tr('Read','Leer')} &rarr;</span></button>`).join('')+'</div>':'';

  el.innerHTML=`<div${wasOpen?' class="panel-inner"':''}><div class="bar"><button type="button" class="bar-t" data-top tabindex="-1" aria-hidden="true"><span class="bar-n">${esc(title)}</span></button><button class="ib" id="x" aria-label="${tr('Close','Cerrar')}">&times;</button></div><h2>${flag?flag+' ':''}${esc(title)}</h2><div class="mut">${born.length} ${tr('born here','nacidos aquí')} · ${evs.length} ${tr('events','eventos')}${span?` · ${span}`:''}</div>`+
  facesHtml+stHtml+docsHtml+connHtml+subHtml+
  `<div class="pl-tabs"><button type="button" data-plt="people" class="${placeTab==='people'?'on':''}">${tr('People','Personas')} (${l.length})</button><button type="button" data-plt="events" class="${placeTab==='events'?'on':''}">${tr('Events','Eventos')} (${evs.length})</button></div>`+
  `<input class="pl-filter" id="pl-q" value="${esc(placeQ)}" placeholder="${tr('Filter by name, year, or event…','Filtrar por nombre, año o evento…')}" autocomplete="off"><div id="pl-body"></div></div>`;
  renderPinBody(p,l,evs);
  const inp=$('pl-q');
  if(inp)inp.addEventListener('input',()=>{placeQ=inp.value;renderPinBody(p,l,evs)});
  el.classList.add('on');el.scrollTop=0;el.setAttribute('aria-label',title);
}
function pinList(k){
  const p=pins[k];if(!p)return;
  go('places',null,{place:p.name});
}

/* ---------- personalized fun facts ---------- */
let ffIdx=0,ffAll=false,ffList=[];
const BROAD_PL=new Set(['Italy','Switzerland','Germany','United States','New York','Venezuela','Netherlands','France','England','United Kingdom','Scotland','Ireland','Spain','Canada','Mexico','Portugal','Poland','Prussia','Bavaria','Hesse','Saxony','California','Texas','Florida','Illinois','New Jersey','Massachusetts',...(C.broadPlaces||[])]);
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
    const flags=sorted.map(([c])=>COUNTRIES[c][0]).filter(Boolean).join(' ');
    const [topC,topN]=sorted[0],topNm=tr(COUNTRIES[topC][1],COUNTRIES[topC][2]);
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
  const nav=total>1?`<div class="ff-nav"><button data-ff="-1" aria-label="${tr('Previous fact','Dato anterior')}">&lsaquo;</button><button data-ff="1" aria-label="${tr('Next fact','Siguiente dato')}">&rsaquo;</button><button data-ff="rand" title="${tr('Surprise me','Sorpréndeme')}">&#8635; ${compact?'':tr('Shuffle','Otro')}</button></div>`:'';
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
  const el=$('ffpop'),btn=$('ffbtn');if(!el||!btn)return;
  const next=on===undefined?!el.classList.contains('on'):!!on;
  if(next){toggleOpts(false);toggleLegMenu(false);toggleMapOpts(false);toggleMePop(false);toggleAsk(false);search(false);if(innerWidth<1160&&$('panel').classList.contains('on'))go(view);renderFfPop(forId)}
  else{ffPickOpen=false;if(forId===null)ffTarget=null}
  el.classList.toggle('on',next);btn.setAttribute('aria-expanded',String(next));btn.classList.toggle('on',next);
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
      <h3><span style="color:var(--ac)">&#10022;</span> ${tr(`Fun facts for ${esc(first(me))}`,`Datos curiosos para ${esc(first(me))}`)}</h3>
      <div class="ff-acts">
        ${ffWhoPill(me,'ff-sw','As','Como',false)}
        <button class="chip" data-ff="all" style="margin:0">${ffAll?tr('Show one','Ver uno'):tr(`See all (${ffList.length})`,`Ver todos (${ffList.length})`)}</button>
      </div>
    </div>${body}</div>`;
}

/* ---------- overview ---------- */
let featGal=[];
let ovMode='dash',storyScrollBound=false,storyFilter='mine',pendingStoryCh=null,activeStoryCh=null,storyMed=[];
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
  const subEn=subPartsEn.length?subPartsEn.join(' — '):'Family roots & stories';
  const subEs=subPartsEs.length?subPartsEs.join(' — '):'Raíces e historia familiar';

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
    const tEn=(ann.title&&(ann.title.en||ann.title.es))||medTitle(m.t);
    const tEs=(ann.title&&(ann.title.es||ann.title.en))||medTitle(m.t);
    const sEn=(ann.summary&&ann.summary.en)||((co.label&&co.label.en)||'');
    const sEs=(ann.summary&&ann.summary.es)||((co.label&&co.label.es)||sEn);
    const capEn=sEn&&sEn.length<190?`${tEn} — ${sEn}`:tEn;
    const capEs=sEs&&sEs.length<190?`${tEs} — ${sEs}`:tEs;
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

  const groups=[
    parents.length?[tr('Parents','Padres'),parents]:null,
    spouses.length?[tr('Partner','Pareja'),spouses]:null,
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
      sEn.push(`Through [[${sp0}|${dispName(sp0)}]], this home reaches further back: switch to All Stories above.`);
      sEs.push(`A través de [[${sp0}|${dispName(sp0)}]], este hogar llega más atrás: cambia a «Todas» arriba.`);
    }
  }

  return {
    ch:{
      id:'close-'+viewerId,years:'',
      title:{en:`${first(viewerId)} & Close Family`,es:`${first(viewerId)} y familia cercana`},
      subtitle:{en:'Your generation, parents, and descendants',es:'Tu generación, padres y descendientes'},
      branch_person:viewerId,
      blocks:[{type:'p',en:_joinSents(...sEn),es:_joinSents(...sEs)},{type:'famgrid',groups}],
      sources:[]
    },
    direct:true,bpRel:tr('Your close family','Tu familia cercana'),isClose:true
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

  // Pass 2a: Match editorial chapters first so we know which shallow roots are already richly told
  const unmatchedRoots=[];
  branchRoots.forEach(brId=>{
    const brAnc=up(brId);
    brAnc.forEach((_,k)=>coveredAnc.add(k));
    const match=allEditorial.find(ch=>!usedEditorial.has(ch.id)&&edMatchesBr(ch,brAnc));
    if(match){
      usedEditorial.add(match.id);
      const bpRel=(match.branch_person&&vAnc.has(match.branch_person)?rel(match.branch_person):'')||rel(brId)||tr(`${first(viewerId)}'s direct line`,`Línea directa de ${first(viewerId)}`);
      mine.push({ch:match,direct:true,bpRel});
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
    const hasRichRoot=bn&&!bn.lv&&((bn.no&&bn.no.length)||(bn.cr&&bn.cr.length)||(bn.med&&bn.med.length));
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

  // A chapter marked "before" reads just ahead of the chapter it names
  for(const x of mine.filter(x=>x.ch.before)){
    const at=mine.findIndex(y=>y.ch.id===x.ch.before);
    if(at<0)continue;
    mine.splice(mine.indexOf(x),1);
    mine.splice(mine.findIndex(y=>y.ch.id===x.ch.before),0,x);
  }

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
// A name pill is only as wide as its face and name, like the site's chips
function pillWidth(name){
  _pillCtx=_pillCtx||document.createElement('canvas').getContext('2d');
  _pillCtx.font=`600 12px ${getTheme().sans}`;
  return Math.ceil(Math.min(180,_pillCtx.measureText(name).width+4+24+8+13));
}
function storyTreeDown(chId,model,wide,room){
  const W=wide?240:128,H=wide?62:132,PW=120,PH=32,XG=wide?16:6,YG=26;
  const cards=[],folds=[],edges=[],roles=model.roles,SG=50;
  const small=n=>(!model.named.has(n.id)||n.id===model.quiet)&&!roles[n.id];
  const passing=n=>n.pa.length===1&&n.g>0&&small(n)&&!n.beside.length;
  const makeCard=(nd,isFold,row,key,run)=>{
      const pill=isFold||small(nd),w=pill?PW:W,h=pill?PH:H+(wide&&roles[nd.id]?ROLE_H:0);
      const it={x:0,w,h,row,st:nd.st,id:nd.id,pill,title:''};
      if(isFold)return Object.assign(it,{fold:true,key,label:'⋯ '+tr(`${run.length} generations`,`${run.length} generaciones`),title:run.map(r=>dispName(r.id)).join(' → ')});
      const n2=N[nd.id],role=roles[nd.id];
      it.name=pill?(nd.id===(model.viewer||storyMe())?tr('You','Tú'):chipName(nd.id)):shortName(nd.id);
      it.years=n2.lv?'':([n2.b,n2.d].some(Boolean)?`${n2.b||'?'} – ${n2.d||'?'}`:'');
      it.role=role?locTxt(role):'';
      it.imgUrl=n2.img||'';
      if(pill)it.w=pillWidth(it.name);
      if(wide&&!pill){
        const col=Math.min(3,nd.slot);
        Object.assign(it,{gap:false,col,fill:cellFill(nd.id,nd.st,col,nd.g<2),...pedCardText(nd.id,undefined,26)});
      }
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
    const cx=items.length?(items[0].cx+items[items.length-1].cx)/2:W/2;
    const card=(nd,isFold)=>makeCard(nd,isFold,row,key,run);
    const item=card(node,fold);
    // Spouses stay next to their partner; brothers and sisters follow, oldest first
    const sorted=nd=>[...nd.beside].sort((a,b)=>(a.kind==='sib')-(b.kind==='sib')||(N[a.node.id].b||9999)-(N[b.node.id].b||9999));
    const flat=nd=>sorted(nd).flatMap(x=>[{...x,of:nd.id},...flat(x.node)]);
        // The bottom row is centred as a whole under the parents, not just its first card
    const across=!fold&&row===0?flat(node).reduce((t,x)=>t+XG+card(x.node,false).w,item.w):item.w;
    const wrap=!wide&&row===0&&!fold&&flat(node).length>2&&across>room;
    item.x=cx-(wrap?3*W+2*XG:across)/2;
    // When the reader's line carries on below a wrapped row, the column under it stays empty for that line
    const clear=wrap&&model.tail.length&&model.tail[0].op==='child'&&model.tail[0].from===node.id;
    if(!fold&&key)item.closeKey=key;
    (fold?folds:cards).push(item);
    edges.push(...items.map(c=>({from:item,to:c.item,unsure:c.item.st!=='confirmed'})));
    // Brothers and sisters go on the outer side of a couple, spouses on the other
    const own=[item],ends={l:item.x,r:item.x+item.w};
    const hang=(nd,anchorItem,side)=>{
      for(const {node:o,kind} of sorted(nd)){
        const it=card(o,false);
        if(side<0){it.x=ends.l-XG-it.w;ends.l=it.x}else{it.x=ends.r+XG;ends.r=it.x+it.w}
        cards.push(it);own.push(it);
        if(kind==='sib')sibs.push({a:anchorItem,b:it,unsure:N[o.id].pa.some(([,x])=>x!=='confirmed')});else mates.push({a:anchorItem,b:it});
        hang(o,it,side);
      }
    };
    if(wrap){
      const left=item.x;
      const placed=new Map([[node.id,item]]);
      flat(node).forEach(({node:o,kind,of},i)=>{
        const it=card(o,false),r=clear?Math.floor(i/2):Math.floor((i+1)/3),col=clear?1+i%2:(i+1)%3;
        it.row=row-r;it.x=left+col*(W+XG);it.w=W;it.h=H;it.pill=false;
        cards.push(it);own.push(it);placed.set(o.id,it);
        if(kind==='sib')sibs.push({a:item,b:it,trunk:r?2*W+XG*1.5:0,unsure:N[o.id].pa.some(([,x])=>x!=='confirmed')});else mates.push({a:placed.get(of),b:it});
        merged.set(it.row,[left,left+3*W+2*XG]);
      });
      ends.r=left+3*W+2*XG;
      if(clear)item.clear=true;
    }else if(!fold)hang(node,item,first_?-1:1);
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
      const near=down?[prev.x+(prev.w-it.w)/2]:[prev.x+prev.w+gap,prev.x-gap-it.w];
      const rowItems=root.all.filter(o=>o.row===row);
      if(rowItems.length&&down)near.push(Math.max(...rowItems.map(o=>o.x+o.w))+XG,Math.min(...rowItems.map(o=>o.x))-XG-it.w);
      const fits=v=>free(row,v,it.w)&&Math.max(hi,v+it.w)-Math.min(lo,v)<=Math.max(room,hi-lo)+1;
      const next=model.tail[i+1];
      // Room has to be left for a brother or sister who comes next, or the line to them reads as a child
      const also=step.op==='spouse'&&next&&next.op==='sib'?SG+pillWidth(chipName(next.id)):0;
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
  for(const {from,to,unsure} of edges){
    const x0=to.x+to.w/2,x1=from.x+from.w/2,ym=from.top-YG/2;
    lines.push({unsure,x0,y0:to.y+to.h,x1:x0,y1:ym},{unsure,x0,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:from.y});
  }
  for(const {a,b,trunk,unsure} of sibs){
    const x0=a.x+a.w/2,x1=b.x+b.w/2,ym=a.top-YG/2;
    // A proven child is joined to the parents by a solid line, even where the one beside them is not
    if(!unsure&&!trunk)for(const {from,to,unsure:u} of edges)if(u&&from===a){
      const px=to.x+to.w/2;
      lines.push({x0:px,y0:to.y+to.h,x1:px,y1:ym},{x0:px,y0:ym,x1,y1:ym});
    }
    if(trunk){
      // A wrapped row hangs from a line run down between the second and third columns
      const tx=a.x+trunk,yb=b.top-YG/2;
      lines.push({unsure,x0,y0:ym,x1:tx,y1:ym},{unsure,x0:tx,y0:ym,x1:tx,y1:yb},{unsure,x0:tx,y0:yb,x1,y1:yb},{unsure,x0:x1,y0:yb,x1,y1:b.y});
      continue;
    }
    lines.push({unsure,x0,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:b.y});
  }
  const wed=(a,b)=>(N[a.id]?.sp||[]).some(x=>x[0]===b.id&&x[2]!=='divorced'&&x[2]!=='partner');
  const people=cards.filter(c=>!c.fold).sort((a,b)=>a.row-b.row||a.x-b.x);
  people.forEach((l,i)=>{
    const r=people[i+1];
    if(!r||r.row!==l.row||r.x-(l.x+l.w)>XG+1||!wed(l,r))return;
    const low=l.h<r.h?l:r,y=low.y+low.h/2;
    lines.push({x0:l.x+l.w,y0:y-2,x1:r.x,y1:y-2},{x0:l.x+l.w,y0:y+2,x1:r.x,y1:y+2});
  });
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
      lines.push({unsure,x0,y0:a.y+a.h,x1:x0,y1:ym},{unsure,x0,y0:ym,x1,y1:ym},{unsure,x0:x1,y0:ym,x1,y1:b.y});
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
    const ax=c.x+16,ay=c.y+c.h/2,r=12,img=c.imgUrl?getPortrait(c.imgUrl,repaint):null;
    if(img){
      ctx.save();ctx.beginPath();ctx.arc(ax,ay,r,0,Math.PI*2);ctx.clip();
      const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max(r*2/iw,r*2/ih);
      ctx.drawImage(img,ax-iw*sc/2,ay-ih*sc/2,iw*sc,ih*sc);ctx.restore();
    }else drawAvPh(ctx,ax,ay,r,thm);
    ctx.font=`600 12px ${thm.sans}`;ctx.fillStyle=thm.ink;
    let t=c.name;while(t.length>1&&ctx.measureText(t).width>c.w-48)t=t.slice(0,-2)+'…';
    ctx.textAlign='left';ctx.fillText(t,ax+r+8,ay+4);return;
  }
  const ay=c.y+28,img=c.imgUrl?getPortrait(c.imgUrl,repaint):null;
  if(img){
    ctx.save();ctx.beginPath();ctx.arc(cx,ay,20,0,Math.PI*2);ctx.clip();
    const iw=img.naturalWidth||1,ih=img.naturalHeight||1,sc=Math.max(40/iw,40/ih);
    ctx.drawImage(img,cx-iw*sc/2,ay-ih*sc/2,iw*sc,ih*sc);ctx.restore();
  }else drawAvPh(ctx,cx,ay,20,thm);
  let y=c.y+63;
  ctx.font=`600 12.5px ${thm.sans}`;ctx.fillStyle=thm.ink;
  for(const l of lines(c.name,2)){ctx.fillText(l,cx,y);y+=14}
  ctx.font=`400 10.8px ${thm.sans}`;ctx.fillStyle=thm.mut;
  if(c.years){ctx.fillText(c.years,cx,y);y+=15}
  ctx.font=`500 11px ${thm.sans}`;ctx.fillStyle=thm.ac;
  if(c.role)for(const l of lines(c.role,2)){ctx.fillText(l,cx,y);y+=13}
}
function storyTreeHtml(ch,viewer=storyMe()){
  if(!ch.tree)return '';
  const model=storyTreeModel(ch,viewer);
  if(!model||model.size<2)return '';
  model.roles=ch.tree_roles||{};
  model.viewer=viewer;
  stTrees.set(ch.id,{model});
  const people=[...model.named].map(id=>`<button type="button" data-go="${esc(id)}">${esc(dispName(id))}</button>`).join('');
  const rest=model.others.length?`<div class="st-tree-also"><span>${tr('Also in this story','También en esta historia')}</span>${model.others.map(id=>ppChip(id)).join('')}</div>`:'';
  return `<figure class="st-tree"><figcaption>${tr('Who’s who in this story','Quién es quién en esta historia')}</figcaption><div class="st-tree-scroll"><canvas data-sttree="${esc(ch.id)}" role="img" aria-label="${esc(tr('Family tree of the people in this story','Árbol de las personas de esta historia'))}"></canvas></div><div class="vh">${people}</div><p class="st-tree-note">${tr('Dashed line: likely, not yet proven','Línea discontinua: probable, sin probar')}</p>${rest}</figure>`;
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
  for(const unsure of [true,false]){
    ctx.setLineDash(unsure?[4,4]:[]);ctx.beginPath();
    for(const e of L.edges)if(!!e.unsure===unsure){ctx.moveTo(e.x0,e.y0);ctx.lineTo(e.x1,e.y1)}
    ctx.stroke();
  }
  ctx.globalAlpha=1;
  cv.closest('figure').classList.toggle('unsure',L.edges.some(e=>e.unsure));
  ctx.setLineDash([]);ctx.fillStyle=thm.mut;ctx.font=`500 10px ${thm.sans}`;ctx.textAlign='center';
  for(const g of L.tags)ctx.fillText(g.text,g.x,g.y);
  const again=cv._again||(cv._again=()=>{if(!cv._due)cv._due=requestAnimationFrame(()=>{cv._due=0;paintStoryTree(cv)})});
  for(const c of L.cards)if(c.pill||!L.wide)paintStoryCard(ctx,c,thm,again,t.hover===c);else paintPedCard(ctx,c,thm,1,false,t.hover===c,again);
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
function _fmtStoryPara(txt,fnMap,fnOrder,chId){
  let h=esc(txt||'');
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
  const v=$('v-overview'),el=cid?$('ch-'+cid):null;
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
function renderStoryReader(scrollCh=null){
  cancelStoryJump();
  const viewer=storyMe();
  const {mine,ext}=buildPersonalChapters(viewer);
  const canFilter=mine.length>0&&ext.length>0;
  if(!canFilter)storyFilter='all';
  if(scrollCh&&storyFilter==='mine'&&!mine.some(x=>x.ch.id===scrollCh)&&ext.some(x=>x.ch.id===scrollCh))storyFilter='all';
  const ordered=storyFilter==='mine'?mine:[...mine,...ext];
  storyMed=[];
  const seg=`<div class="seg" style="margin-bottom:14px"><div class="pill"><button data-ovm="dash">${tr('Overview','Resumen')}</button><button data-ovm="story" class="on">${tr('Family Story','Historia Familiar')}</button></div>${canFilter?`<div class="pill"><button data-stf="mine" class="${storyFilter==='mine'?'on':''}">${tr(`${esc(first(viewer))}'s Story`,`Historia de ${esc(first(viewer))}`)} (${mine.length})</button><button data-stf="all" class="${storyFilter==='all'?'on':''}">${tr('All Stories','Todas')} (${mine.length+ext.length})</button></div>`:''}</div>`;
  const rail=`<nav class="st-rail" aria-label="${tr('Chapters','Capítulos')}"><div class="st-rail-h">${tr('Chapters','Capítulos')}</div>`+
    ordered.map(({ch,isClose},ix)=>`<button type="button" class="st-nav${ix===0?' on':''}" data-stjump="${esc(ch.id)}">${isClose?esc(locTxt(ch.title)):`${tr('Ch.','Cap.')} ${ix} · ${esc(locTxt(ch.title))}`}<small>${esc(ch.years||(isClose?tr('Close family','Familia cercana'):''))}</small></button>`).join('')+
    `<div class="st-prog"><i id="st-prog-bar"></i></div></nav>`;
  stTrees=new Map();
  const arts=ordered.map(({ch,direct,bpRel,isClose},ix)=>{
    const fnMap=new Map(),fnOrder=[];
    const body=(ch.blocks||[]).map(blk=>{
      if(blk.type==='p')return _fmtStoryPara(locTxt(blk),fnMap,fnOrder,ch.id);
      if(blk.type==='quote')return `<blockquote class="st-quote">${esc(locTxt(blk))}${blk.cite?`<cite>— ${esc(blk.cite)}</cite>`:''}</blockquote>`;
      if(blk.type==='map')return _storyMapSvg(blk);
      // A period view of a place or event: sets the scene, never presented as the family's own
      if(blk.type==='scene'&&blk.url){
        const cap=locTxt(blk.caption),src=/^https:\/\//.test(blk.source||'')?blk.source:'';
        const credit=esc(blk.credit||'');
        // Opens in the lightbox like any other picture, keeping its credit and source link there
        const idx=storyMed.length;
        storyMed.push({u:blk.url,k:'photo',t:[cap,blk.credit].filter(Boolean).join(' · '),eu:src});
        return `<figure class="st-scene"><button type="button" data-lb="st:${idx}"><img src="${esc(blk.url)}" alt="${esc(cap)}" loading="lazy" decoding="async"></button><figcaption>${esc(cap)}<small>${src?`<a href="${esc(src)}" target="_blank" rel="noopener noreferrer">${credit}</a>`:credit}</small></figcaption></figure>`;
      }
      if(blk.type==='famgrid'){
        return `<div class="st-fam">`+(blk.groups||[]).map(([lbl,pids])=>`<div class="st-fgrp"><h4>${esc(lbl)}</h4><div class="chips">${pids.map(pid=>ppChip(pid)).join('')}</div></div>`).join('')+`</div>`;
      }
      if(blk.type==='scans'&&blk.items&&blk.items.length){
        const baseIdx=storyMed.length;
        blk.items.forEach(m=>storyMed.push(m));
        const card=(m,j)=>{const mt=medTitle(m.t);const tagA=ANNOT[m.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button type="button" class="mcard" data-lb="st:${baseIdx+j}">${tagA}<img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"><span>${esc(mt)}</span></button>`};
        // Photographs are part of the telling, so they stay on the page; only document scans fold away
        const docs=[],pics=[];
        blk.items.forEach((m,j)=>(!m.k||m.k==='doc'?docs:pics).push([m,j]));
        const n=docs.length;
        return (pics.length?`<div class="st-pics">${pics.map(([m,j])=>{const mt=medTitle(m.t);return `<figure><button type="button" data-lb="st:${baseIdx+j}"><img src="${esc(th(m.u))}" alt="${esc(mt)}" loading="lazy" decoding="async"></button><figcaption>${esc(mt)}</figcaption></figure>`}).join('')}</div>`:'')+(n?`<details class="st-recs"><summary><span class="st-rec">${DOC_SVG}<span>${n===1?tr('1 original record','1 registro original'):tr(`${n} original records`,`${n} registros originales`)} <span class="st-rec-go" aria-hidden="true">&#8250;</span></span></span></summary><div class="mstrip">${docs.map(([m,j])=>card(m,j)).join('')}</div></details>`:'');
      }
      if(blk.type==='crop'&&blk.box&&blk.box.length===4){
        return `<button type="button" class="st-rec" data-lburl="${esc(blk.url)}" data-lbbox="${blk.box.join(',')}">${DOC_SVG}<span>${esc(locTxt(blk.caption))} <span class="st-rec-go" aria-hidden="true">&#8599;</span></span></button>`;
      }
      return '';
    }).join('');
    (ch.sources||[]).forEach(sid=>{if(!fnMap.has(sid)&&S[sid]){fnOrder.push(sid);fnMap.set(sid,fnOrder.length)}});
    const fnHtml=fnOrder.length?`<details class="st-fn"><summary>${tr('Sources','Fuentes')} (${fnOrder.length})</summary><ol>`+fnOrder.map(sid=>{
      const s=S[sid],fnId=`fn-${esc(ch.id)}-${esc(sid)}`;
      if(!s)return `<li id="${fnId}">${esc(sid)}</li>`;
      const {imgs}=srcMedia(s);
      if(imgs.length)return `<li id="${fnId}"><button type="button" data-lbs="${esc(sid)}">${esc(s.t)}</button></li>`;
      if(/^(https?:\/\/|documents\/|ancestry\/media\/)/.test(s.u||''))return `<li id="${fnId}"><a href="${esc(s.u)}" target="_blank" rel="noopener noreferrer">${esc(s.t)} &#8599;</a></li>`;
      return `<li id="${fnId}">${esc(s.t)}</li>`;
    }).join('')+'</ol></details>':'';
    const tree=isClose?'':storyTreeHtml(ch,viewer);
    const bpFacts=(ch.branch_person&&N[ch.branch_person]&&buildFacts(ch.branch_person).length>=2)?ch.branch_person:(buildFacts(viewer).length?viewer:null);
    const ffBtn=bpFacts?`<button type="button" class="act" data-stff="${esc(bpFacts)}">&#10022; ${tr('Fun facts','Datos curiosos')}</button>`:'';
    const acts=`<div class="st-acts">${tree?`<button type="button" class="act" data-stfull="${esc(ch.id)}">${tr('Explore on Tree','Ver en el árbol')}</button>`:''}${ch.branch_person&&N[ch.branch_person]?`${tree?'':`<button type="button" class="act" data-center="${esc(ch.branch_person)}">${tr('Explore on Tree','Ver en el árbol')}</button>`}<button type="button" class="act" data-map="${esc(ch.branch_person)}">${tr('View on Map','Ver en el mapa')}</button>`:''}${ffBtn}<button type="button" class="act" data-stask="${esc(ch.id)}" data-stq="${esc(ch.ask_prompt?locTxt(ch.ask_prompt):'')}">&#10022; ${tr('Ask about this chapter','Preguntar sobre este capítulo')}</button></div>`;
    const prevCh=ix>0?ordered[ix-1].ch:null,nextCh=ix<ordered.length-1?ordered[ix+1].ch:null;
    const stepNav=ordered.length>1?`<div class="st-stepnav">${prevCh?`<button type="button" class="st-step" data-stjump="${esc(prevCh.id)}">&larr; <span>${esc(locTxt(prevCh.title))}</span></button>`:'<span></span>'}${nextCh?`<button type="button" class="st-step next" data-stjump="${esc(nextCh.id)}"><span>${tr('Next','Siguiente')}: ${esc(locTxt(nextCh.title))}</span> &rarr;</button>`:''}</div>`:'';
    const line=isClose?'':_storyLine(ch),bp=ch.branch_person;
    const kin=bp&&N[viewer]&&[viewer,...N[viewer].sp.map(x=>x[0])].some(b=>b===bp||(N[b]&&blood(bp,b)));
    const badge=bpRel&&!line&&!isClose&&(kin||!tree)?`<span class="st-badge"${direct?'':' style="opacity:.78"'}>${esc(bpRel)}</span>`:'';
    const div=(canFilter&&storyFilter==='all'&&ix===mine.length)?`<div class="st-div">${tr('Extended &amp; in-law family branches','Ramas políticas y extendidas')}</div>`:'';
    const kicker=isClose?tr('Your Close Family','Tu Familia Cercana'):`${tr('Chapter','Capítulo')} ${ix}${ch.years?` · ${esc(ch.years)}`:''}`;
    return `${div}<article class="st-ch" id="ch-${esc(ch.id)}"><div class="st-kicker"><span>${kicker}</span>${badge}</div><h2>${esc(locTxt(ch.title))}</h2>${ch.subtitle?`<p class="st-sub">${esc(locTxt(ch.subtitle))}</p>`:''}${tree||line}${body}${fnHtml}${acts}${stepNav}</article>`;
  }).join('');
  const stTitle=storyFilter==='mine'?tr(`${first(viewer)}'s Family Story`,`Historia Familiar de ${first(viewer)}`):tr('The Complete Family Story','La Historia Familiar Completa');
  const stSub=storyFilter==='mine'
    ?tr(`Personalized for ${first(viewer)} — tracing your close family and every direct ancestral branch.`, `Personalizada para ${first(viewer)}: recorriendo tu familia cercana y cada rama ancestral directa.`)
    :tr(`Exploring ${first(viewer)}'s direct lines alongside extended and in-law branches across the tree.`,`Explorando las líneas directas de ${first(viewer)} junto con las ramas políticas y extendidas del árbol.`);
  $('overview').classList.add('story-mode');
  $('overview').innerHTML=seg+`<h2 style="font-size:34px">${esc(stTitle)}</h2><p class="mut">${esc(stSub)}</p><div class="st-wrap">${rail}<div class="st-art">${arts}</div></div>`;
  requestAnimationFrame(()=>$('overview').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p,true)));
  paintStoryTrees();
  if(!storyScrollBound){
    storyScrollBound=true;
    $('v-overview').addEventListener('scroll',()=>{
      if(view!=='overview'||ovMode!=='story')return;
      const v=$('v-overview'),bar=$('st-prog-bar');
      if(bar){const pct=Math.max(0,Math.min(100,(v.scrollTop/Math.max(1,v.scrollHeight-v.clientHeight))*100));bar.style.width=pct.toFixed(1)+'%'}
      if(storyJumpTarget)return;
      const els=[...document.querySelectorAll('.st-ch')];
      let cur=els[0]&&els[0].id.replace(/^ch-/,'');
      if(els.length&&v.scrollTop+v.clientHeight>=v.scrollHeight-24){
        cur=els[els.length-1].id.replace(/^ch-/,'');
      }else{
        for(const el of els){if(el.getBoundingClientRect().top<=150)cur=el.id.replace(/^ch-/,'')}
      }
      if(cur&&cur!==activeStoryCh){activeStoryCh=cur;schedUrlSync()}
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
function overview(){
  const hasStory=Boolean(ids.length);
  if(hasStory&&ovMode==='story')return renderStoryReader(activeStoryCh);
  $('overview').classList.remove('story-mode');
  const walk=(s,ok)=>{const seen=new Set([s]),q=[s];for(let h=0;h<q.length;h++)for(const [p,st] of N[q[h]].pa)if(!seen.has(p)&&(!ok||ok.includes(st))){seen.add(p);q.push(p)}return q};
  const sm=storyMe();
  const card=(i,c,ix)=>{const all=walk(i),conf=walk(i,['confirmed']),pl={};all.forEach(k=>{if(N[k].pl)pl[N[k].pl]=(pl[N[k].pl]||0)+1});
    const early=l=>l.filter(k=>N[k].b&&N[k].b>=1550).sort((a,b)=>N[a].b-N[b].b)[0];const e=early(conf),top=Object.entries(pl).sort((a,b)=>b[1]-a[1]).slice(0,3).map(x=>x[0]);
    const hasM=all.some(k=>N[k].ll),brCh=_storyChapterFor(i,sm);
    return `<div class="rec bcard stagger" style="border-top-color:var(--c${c});--d:${80+ix*45}ms"><div class="per-l">${avaHtml(N[i],'pp-av','',' loading="lazy" decoding="async"')}<div><h3><button data-center="${esc(i)}">${esc(dispName(i))}</button></h3><div class="sm mut">${[esc(rel(i)),lifeHtml(N[i],true)].filter(Boolean).join('<br>')}</div></div></div>
    <div class="sm" style="margin-top:6px">${all.length>1?tr(`${all.length-1} ancestors in the tree (${conf.length-1} verified by records).`,`${all.length-1} antepasados en el árbol (${conf.length-1} confirmados con registros).`):tr('No parents found yet.','Aún no se han encontrado padres.')}</div>${e&&e!==i&&N[e].b?`<div class="sm">${tr('Earliest verified','Más antiguo confirmado')}: ${ppChip(e)}</div>`:''}${top.length?`<div class="sm mut" style="margin-top:4px">${tr('Roots in','Raíces en')}: ${top.map(esc).join(', ')}</div>`:''}<div class="row" style="margin-top:8px"><button class="chip" data-center="${esc(i)}">${tr('View branch','Ver rama')}</button>${hasM?`<button class="chip" data-map="${esc(i)}">${tr('See on map','Ver en mapa')}</button>`:''}${brCh?`<button class="chip" data-stch="${esc(brCh)}">${tr('Read story','Leer historia')} &rarr;</button>`:''}</div></div>`};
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
  const gaps=[],weak=[];for(const r of ovRoots){if(!anc[r])anc[r]=up(r);for(const [i,d] of anc[r]){if(d>0&&d<=5&&N[i].pa.length<2&&!N[i].pub)gaps.push([d,i,r]);if(d<=3)N[i].pa.forEach(([p,s])=>{if(s!=='confirmed')weak.push([i,p,s])})}}
  gaps.sort((a,b)=>a[0]-b[0]);
  featGal=[...GAL.filter(x=>x.k==='photo'),...GAL.filter(x=>x.k==='doc'&&x.i)].slice(0,12);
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
  const stSeg=hasStory?`<div class="seg" style="margin-bottom:14px"><div class="pill"><button data-ovm="dash" class="on">${tr('Overview','Resumen')}</button><button data-ovm="story">${tr(`${esc(first(sm))}'s Story`,`Historia de ${esc(first(sm))}`)}</button></div></div>`:'';
  const stBanner=hasStory?`<div class="st-banner"><div><h3>${tr(`Read ${esc(first(sm))}'s Family Story`,`Lee la Historia Familiar de ${esc(first(sm))}`)}</h3><p>${tr(`A personalized illustrated book tracing ${esc(first(sm))}'s close family and every direct ancestral branch, with maps and original records.`,`Un libro ilustrado personalizado que recorre la familia cercana y cada rama ancestral directa de ${esc(first(sm))}, con mapas y actas originales.`)}</p></div><button type="button" class="act on" data-ovm="story">${tr('Read your story','Leer tu historia')} &rarr;</button></div>`:'';
  $('overview').innerHTML=`${stSeg}<h2 style="font-size:34px">${tr('The family','La familia')}</h2><p class="mut">${tr(ovSubEn,ovSubEs)}</p>
  <div class="stats">
   <button class="stat stagger" style="--d:0ms" data-tab="tree"><b data-cnt="${ids.length}">${ids.length.toLocaleString()}</b><span>${tr('People in the tree','Personas en el árbol')}</span></button>
   <button class="stat stagger" style="--d:55ms" data-rm="gal" data-tab="records"><b data-cnt="${GAL.length}">${GAL.length.toLocaleString()}</b><span>${tr('Photos &amp; document scans','Fotos y documentos')}</span></button>
   <button class="stat stagger" style="--d:110ms" data-rm="src" data-tab="records"><b data-cnt="${srcTot}">${srcTot.toLocaleString()}</b><span>${tr('Cited historical sources','Fuentes históricas citadas')}</span></button>
  </div>
  ${stBanner}
  <div id="ov-ff"></div>
  ${featGal.length?`<h3 style="margin:20px 0 6px;font-size:22px">${tr('Family photos &amp; original certificates','Fotos familiares y actas originales')}</h3><p class="sm mut">${tr(`Tap any photo or scan to view full size, or open the Records tab to browse all ${GAL.length}.`,`Toca cualquier foto o documento para ampliarlo, o abre la pestaña Registros para ver los ${GAL.length}.`)}</p><div class="mstrip">${featGal.map((x,idx)=>{const xt=medTitle(x.t);const tagA=ANNOT[x.u]?`<i class="doc-tag">&#10022; ${tr('Annotated','Anotado')}</i>`:'';return `<button class="mcard" data-lb="f:${idx}">${tagA}<img src="${esc(th(x.u))}" alt="${esc(xt)}" loading="lazy" decoding="async"><span>${esc(xt)}</span></button>`}).join('')}</div>`:''}
  <h3 style="margin:22px 0 6px;font-size:22px">${tr('Explore by family branch','Explorar por rama familiar')}</h3><div class="grid">${sides.join('')}</div>
  <details style="margin-top:24px"><summary>${tr("Mysteries we're still solving",'Misterios que seguimos investigando')} <span class="mut sm">(${gaps.length} ${tr('closest gaps','líneas más cercanas')})</span></summary><p class="sm mut">${tr('Closest ancestors with a parent still missing.','Antepasados más cercanos a los que aún les falta un padre o madre.')}</p><div class="grid">${gaps.slice(0,14).map(([d,i,r])=>`<button class="per" data-go="${esc(i)}"><span class="per-l">${avaHtml(N[i],'ava-sm','',' loading="lazy" decoding="async"')}<span>${esc(dispName(i))}<small>${[esc(rel(i)),lifeFlagHtml(N[i])].filter(Boolean).join(' · ')}</small></span></span><span class="sm mut">${N[i].pa.length?tr('1 parent','1 padre/madre'):tr('no parents','sin padres')}</span></button>`).join('')}</div></details>
  ${weak.length?`<details style="margin-top:14px"><summary>${tr('Recent links still to prove','Vínculos recientes por confirmar')} <span class="mut sm">(${weak.length})</span></summary><div class="grid">${weak.slice(0,14).map(([i,p,s])=>`<button class="per" data-go="${esc(p)}"><span class="per-l">${avaHtml(N[p],'ava-sm','',' loading="lazy" decoding="async"')}<span>${esc(dispName(p))}<small>${[`${tr('parent of','padre/madre de')} ${esc(dispName(i))}`,lifeFlagHtml(N[p])].filter(Boolean).join(' · ')}</small></span></span>${tag(s)}</button>`).join('')}</div></details>`:''}
  <p class="priv-ft"><button class="priv-link" data-privacy="1"><svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 1.75L13 3.8v3.7c0 3.25-2.1 5.75-5 6.75-2.9-1-5-3.5-5-6.75V3.8L8 1.75z"/></svg><span>${tr('Data privacy','Privacidad de datos')}</span></button></p>`;
  $('overview').querySelectorAll('[data-cnt]').forEach(el=>animCount(el,+el.dataset.cnt));
  requestAnimationFrame(()=>$('overview').querySelectorAll('.seg .pill').forEach(p=>syncSlider(p,true)));
  renderOvFacts()}

/* ---------- navigation ---------- */
const TABS=[['tree','Tree','Árbol'],['records','Records','Registros'],['timeline','Timeline','Cronología'],['places','Places','Lugares'],['overview','Overview','Resumen']];
let view='',depth=0,activePlace=null,activeFlist=null,activeGap=null,activePt=null,activePlf=null,activePmf=null,urlSyncTm=0,treeDirty=false;const built={};
function renderTabs(){
  $('tabs').innerHTML=TABS.map(([k,en,es])=>`<button data-tab="${k}" class="${view===k?'on':''}" aria-current="${view===k?'page':'false'}">${esc(tr(en,es))}</button>`).join('');
  requestAnimationFrame(()=>syncSlider($('tabs'),true));
}
function applyLang(){
  document.documentElement.lang=lang;
  document.title=tr('Family Tree','Árbol Familiar');
  $('home').textContent=tr('Family Tree','Árbol Familiar');
  if($('l-lang'))$('l-lang').textContent=tr('Language','Idioma');
  document.querySelectorAll('#opt-lang button').forEach(b=>b.classList.toggle('on',b.dataset.lang===lang));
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
  $('l-gaps').textContent=tr('Research gaps','Líneas por investigar');
  $('l-ext').textContent=tr('Extended family','Familia extendida');
  $('ly-fan').textContent=tr('Fan','Abanico');
  $('ly-tree').textContent=tr('Classic','Clásico');
  $('fit').textContent=tr('Fit','Ajustar');
  $('l-mbr').textContent=tr('Family branch','Rama familiar');
  $('mq').placeholder=tr("Or search any person's line…",'O busca la línea de alguien…');
  $('l-mborn').textContent=tr('Born between','Nacidos entre');
  $('l-msh').textContent=tr('Places shown','Lugares mostrados');
  if($('l-mlay'))$('l-mlay').textContent=tr('Map layers','Capas del mapa');
  if($('mjourlbl'))$('mjourlbl').textContent=tr('Journeys','Rutas');
  if($('mplaylbl'))$('mplaylbl').textContent=tr('Play','Reproducir');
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
  built.r=0;built.t=0;built.o=0;
  if(view==='tree'){drawChart();mark()}
  else if(view==='records'){records();built.r=1}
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
  const v=TABS.some(t=>t[0]===vRaw)?vRaw:'tree';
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
    if(!showGaps)qs.set('gaps','0');
  }else if(v==='places'){
    if(curReg)qs.set('reg',curReg);
    if(mapReady&&!(drawer&&drawer.fly)){qs.set('lat',M.lat.toFixed(2));qs.set('lon',M.lon.toFixed(2));qs.set('k',M.k.toFixed(1))}
    if(mapBranch!=='all'){const br=mapBranch==='one'?onlyId:mapBranch;if(br)qs.set('br',br)}
    if(mapMinYr!==null)qs.set('y0',String(mapMinYr));
    if(mapMaxYr!==null)qs.set('y1',String(mapMaxYr));
    if(mapEndpoints)qs.set('ep','1');
    if(!showArcs)qs.set('arcs','0');
    if(!showHeat)qs.set('heat','0');
    if(!showPhotoPins)qs.set('photos','0');
  }else if(v==='records'){
    if(rmode!=='gal')qs.set('rm',rmode);
    if(gkind!=='all')qs.set('gk',gkind);
    if(galLine)qs.set('line',galLine);
  }else if(v==='timeline'){
    if(tlView==='stories')qs.set('tlv','stories');
    if(tmode!=='anc')qs.set('tm',tmode);
    if(tkind!=='all')qs.set('tk',tkind);
    if(tdir!=='asc')qs.set('dir',tdir);
    if(tlLine)qs.set('line',tlLine);
    if(tlMaxYr)qs.set('max',String(tlMaxYr));
    if(tlConfOnly)qs.set('conf','1');
  }else if(v==='overview'){
    if(ovMode==='story'){qs.set('st','1');if(activeStoryCh)qs.set('ch',activeStoryCh)}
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

  const viewChanged=v!==view;
  if(viewChanged){
    if(view==='places'){hideMapHover();if(tlPlaying)stopTimeLapse(false)}
    view=v;
    document.querySelectorAll('.view').forEach(e=>e.classList.toggle('on',e.id==='v-'+v));
    if($('tlscrub'))$('tlscrub').classList.toggle('on',v==='timeline');
    document.querySelectorAll('[data-tab]').forEach(b=>{b.classList.toggle('on',b.dataset.tab===v);b.setAttribute('aria-current',b.dataset.tab===v?'page':'false')});
    requestAnimationFrame(()=>syncSlider($('tabs')));
  }

  if(v==='tree'){
    const prevFocus=focus,prevLy=layout,prevCb=colorBy,prevLf=legFilter,prevG=gens,prevGaps=showGaps;
    const qF=qs.get('focus');
    if(qF&&N[qF])focus=qF;
    else if(!viewChanged&&!qs.has('focus'))focus=homeFocus();
    const qLy=qs.get('ly');if(qLy==='radial'||qLy==='tree')layout=qLy;
    const qCb=qs.get('cb');if(['branch','confidence','country','media'].includes(qCb)||(qCb==='career'&&HAS_CAREERS))colorBy=qCb;
    const qLf=qs.get('lf')||(colorBy==='career'?qs.get('cf'):null);
    legFilter=qLf||null;
    if(qs.has('g')){const g=+qs.get('g');if(g>=1&&g<=20)gens=g}
    if(qs.has('gaps'))showGaps=qs.get('gaps')!=='0';
    if(viewChanged||treeDirty||focus!==prevFocus||layout!==prevLy||colorBy!==prevCb||legFilter!==prevLf||gens!==prevG||showGaps!==prevGaps){
      const needFit=viewChanged||treeDirty||focus!==prevFocus||layout!==prevLy;
      if(focus!==prevFocus)treeExp=null;
      treeDirty=false;
      drawChart(true);kin();renderOpts();if(needFit)fit(false);
    }
  }else if(v==='records'){
    const nRm=qs.get('rm')==='src'?'src':'gal';
    const nGk=qs.get('gk')||'all';
    const nLine=qs.get('line')&&N[qs.get('line')]?qs.get('line'):null;
    if(nRm!==rmode||nGk!==gkind||nLine!==galLine){rmode=nRm;gkind=nGk;galLine=nLine;built.r=0}
    if(!built.r){records();built.r=1}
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
    const nOv=qs.get('st')==='1'?'story':'dash';
    const qCh=qs.get('ch')||pendingStoryCh;
    if(nOv==='dash'){cancelStoryJump();activeStoryCh=null}
    if(nOv!==ovMode){ovMode=nOv;built.o=0}
    if(!built.o){
      if(qCh)activeStoryCh=qCh;
      if(ovMode==='story'){renderStoryReader(qCh);pendingStoryCh=null}
      else overview();
      built.o=1;
    }else if(ovMode==='story'&&qCh&&(qCh!==activeStoryCh||pendingStoryCh)){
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
    showArcs=qs.get('arcs')!=='0';
    showHeat=qs.get('heat')!=='0';
    showPhotoPins=qs.get('photos')!=='0';
    const hasCam=qs.has('lat')&&qs.has('lon')&&qs.has('k')&&isFinite(+qs.get('lat'))&&isFinite(+qs.get('lon'))&&isFinite(+qs.get('k'));
    if(hasCam){
      built.m=1;
      stopMapAnim();
      M=clampMap({lat:+qs.get('lat'),lon:+qs.get('lon'),k:+qs.get('k')});
      document.querySelectorAll('#regions button').forEach(x=>x.classList.toggle('on',x.dataset.reg===curReg));
      drawMap(false,false);
      requestAnimationFrame(()=>syncSlider($('regions'),true));
    }else if(!built.m){
      built.m=1;drawMap(false,false);region(curReg,false);
    }else if(viewChanged){
      drawMap(false,true);requestAnimationFrame(()=>syncSlider($('regions'),true));
    }else{
      drawMap(false,false);
    }
  }

  if(p){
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
      if(px>=0)renderPinList(px);else{$('panel').classList.remove('on');sel=null}
    }else{$('panel').classList.remove('on');sel=null}
  }else if(qs.get('flist')){
    const fl=qs.get('flist'),[kind,tid]=fl.split(':');
    activeFlist=fl;activePlace=null;activeGap=null;activePt=null;
    renderFactListPanel(kind,tid);
  }else if(v==='tree'&&qs.get('gap')&&N[qs.get('gap')]){
    activeGap=qs.get('gap');activePlace=null;activeFlist=null;activePt=null;
    renderGapPanel(activeGap);
  }else{
    activePlace=null;activeFlist=null;activeGap=null;activePt=null;
    $('panel').classList.remove('on');sel=null;mark();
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
  if($('mepop').classList.contains('on')&&!e.target.closest('#mepop')&&!e.target.closest('#mebtn')&&!e.target.closest('#ff-sw'))toggleMePop(false);
  if(e.target.id==='priv')return togglePrivacy(false);
  if(e.target.id==='welcome')return toggleWelcome(false);
  const t=e.target.closest('button');if(!t)return;const d=t.dataset;
  if(d.privacy){if($('welcome')&&$('welcome').classList.contains('on'))toggleWelcome(false);return togglePrivacy(true)}
  if(t.id==='priv-x')return togglePrivacy(false);
  if(d.welcome)return toggleWelcome(true);
  if(t.id==='welcome-x'||t.id==='welcome-cta')return toggleWelcome(false);
  if(d.lang){lang=d.lang;try{localStorage.setItem('ft_lang',lang)}catch{}applyLang();return}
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
  if(d.galLine){toggleFfPop(false);rmode='gal';gkind='all';galLine=d.galLine;built.r=0;return go('records')}
  if(d.recJump){toggleFfPop(false);const [tid,rf]=d.recJump.split('|');if(rf==='cited'){rmode='src';gkind='all';galLine=null}else{rmode='gal';gkind=rf==='photo'?'photo':rf==='doc'?'doc':rf==='grave'?'headstone':'all';galLine=tid&&N[tid]?tid:null}built.r=0;return go('records')}
  if(d.tlFilter){toggleFfPop(false);const [tid,tk,my,cf]=d.tlFilter.split('|');tlView='events';tlLine=tid&&N[tid]?tid:null;tkind=tk==='arrived'?'migrated':(tk||'all');tlMaxYr=my?+my:null;tlConfOnly=cf==='conf';tmode='all';built.t=0;return go('timeline')}
  if(d.mapPlace){toggleFfPop(false);const [tid,pl]=d.mapPlace.split('|');onlyId=tid;mapBranch='one';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;go('places',null,{place:pl,fly:1});return}
  if(t.id==='leg-cb-btn')return toggleLegMenu();
  if(t.id==='optbtn')return toggleOpts();
  if(t.id==='moptbtn')return toggleMapOpts();
  if(t.id==='mjourbtn'){showArcs=!showArcs;drawMap(false,false);syncUrl();return}
  if(t.id==='mplaybtn'){if(tlActive)stopTimeLapse(true);else playTimeLapse();return}
  if(t.id==='mt-play'){if(tlPlaying)stopTimeLapse(false);else playTimeLapse();return}
  if(t.id==='mt-spd'){tlSpeed=TL_SPEEDS[(TL_SPEEDS.indexOf(tlSpeed)+1)%TL_SPEEDS.length];try{localStorage.setItem('ft_tlspeed',String(tlSpeed))}catch{}syncTlSpeed();if(tlPlaying)startTlTimer();return}
  if(t.id==='mt-x'){stopTimeLapse(true);return}
  if(d.ml){if(d.ml==='photos')showPhotoPins=!showPhotoPins;else if(d.ml==='heat')showHeat=!showHeat;else if(d.ml==='arcs')showArcs=!showArcs;drawMap(false,false);syncUrl();return}
  if(d.fly){const [coords,nm]=d.fly.split('|');const [la,lo]=coords.split(',').map(Number);flyToPlace(la,lo,nm);return}
  if(t.id==='mebtn')return toggleMePop();
  if(t.id==='mfit')return region(curReg,true);
  if(t.id==='m-rst'){stopTimeLapse(false);tlActive=false;$('maptime').classList.remove('on');tlSaved=null;mapBranch='all';mapMinYr=null;mapMaxYr=null;mapEndpoints=false;onlyId=null;drawMap(false,true);syncUrl();return}
  if(d.mf!==undefined){mapEndpoints=d.mf==='1';clampMapYears();drawMap(false,true);syncUrl();return}
  if(d.gp!==undefined){showGaps=d.gp==='1';try{localStorage.setItem('ft_gaps',showGaps?'1':'0')}catch{}drawChart(false);renderOpts();mark();syncUrl();return}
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
  if(d.ovm){ovMode=d.ovm;if(ovMode==='dash'){cancelStoryJump();activeStoryCh=null}overview();syncUrl();return}
  if(d.stf){storyFilter=d.stf;renderStoryReader(activeStoryCh);return}
  if(d.stjump){jumpToStoryCh(d.stjump,true);return}
  if(d.fn){const el=$(d.fn);if(el){const dt=el.closest('details');if(dt)dt.open=true;el.scrollIntoView({behavior:REDUCED()?'auto':'smooth',block:'center'});el.classList.remove('flash');void el.offsetWidth;el.classList.add('flash');setTimeout(()=>el.classList.remove('flash'),1250)}return}
  if(d.stch){toggleFfPop(false);toggleAsk(false);toggleMePop(false);search(false);ovMode='story';pendingStoryCh=d.stch;activeStoryCh=d.stch;built.o=0;go('overview');return}
  if(d.stff){toggleFfPop(true,d.stff);return}
  if(d.stask){askChapter(d.stask,d.stq);return}
  if(d.tlv){tlView=d.tlv;timeline();syncUrl();return}
  if(d.tlf){tlStoryFilter=d.tlf;renderTimelineStories();return}
  if(t.id==='me-story'){toggleMePop(false);ovMode='story';activeStoryCh=null;pendingStoryCh=null;built.o=0;return go('overview')}
  if(d.plt){placeTab=d.plt;if(placePin)renderPinList(placeK,placePin);return}
  if(t.id==='x')return go(view);if(t.id==='bk')return depth>0?(depth--,history.back()):go(view);
  if(d.tab){toggleOpts(false);toggleLegMenu(false);if(d.rm){rmode=d.rm;built.r=0}return go(d.tab)}if(t.id==='home'){toggleOpts(false);toggleLegMenu(false);setFocus(homeFocus());go('tree');return}if(t.id==='open'){toggleOpts(false);toggleLegMenu(false);return search()}if(t.id==='fit')return fit(true);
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
  if(d.map){toggleFfPop(false);onlyId=d.map;mapBranch='one';mapMinYr=null;mapMaxYr=null;built.m=1;go('places');setTimeout(()=>{drawMap(false,true);fitMapPins(true)},30);return}
  if(d.zpin!==undefined){const p=placePin,la=p.places.map(g=>g.ll[0]),lo=p.places.map(g=>g.ll[1]),m=$('map'),cnt=p.places.length,nm=p.name;activePlace=null;$('panel').classList.remove('on');
    const target={lat:(Math.min(...la)+Math.max(...la))/2,lon:(Math.min(...lo)+Math.max(...lo))/2,k:Math.min(6000,Math.max(M.k*1.8,.55*Math.min(m.clientWidth/((Math.max(...lo)-Math.min(...lo))*KX||1),m.clientHeight/(Math.max(...la)-Math.min(...la)||1))))};
    return animateMapTo(target,400,()=>showMapToast(tr(`Showing ${cnt} places near ${nm} — tap any pin to inspect`,`Mostrando ${cnt} lugares cerca de ${nm} — toca cualquier punto para ver`)))}
  if(d.rm){rmode=d.rm;records();syncUrl();return}
  if(d.gk){gkind=d.gk;records();syncUrl();return}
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
  if(e.key==='Escape'){if($('welcome')&&$('welcome').classList.contains('on'))return toggleWelcome(false);if($('priv').classList.contains('on'))return togglePrivacy(false);if($('askpanel').classList.contains('on'))toggleAsk(false);else if($('ffpop').classList.contains('on')){if(ffPickOpen){ffPickOpen=false;const pk=$('ff-pick'),pb=$('ff-pick-btn');if(pk)pk.hidden=true;if(pb)pb.setAttribute('aria-expanded','false')}else toggleFfPop(false)}else if($('mepop').classList.contains('on'))toggleMePop(false);else if($('leg-menu')&&$('leg-menu').classList.contains('on'))toggleLegMenu(false);else if($('opts').classList.contains('on'))toggleOpts(false);else if($('mapopts').classList.contains('on'))toggleMapOpts(false);else if($('find').classList.contains('on'))search(false);else if($('panel').classList.contains('on'))go(view);return}
  if(typing||e.metaKey||e.ctrlKey||e.altKey)return;
  if(e.key>='1'&&e.key<='5'){const tb=TABS[+e.key-1];if(tb)go(tb[0]);return}
  if(view==='tree'){if(e.key==='f'||e.key==='F')fit(true);else if(e.key==='='||e.key==='+')zoomFan(1.25,innerWidth/2,innerHeight/2,true);else if(e.key==='-')zoomFan(0.8,innerWidth/2,innerHeight/2,true)}
  else if(view==='places'){if(e.key==='f'||e.key==='F')region(curReg,true);else if(e.key==='='||e.key==='+')zoomMap(1.4,innerWidth/2,innerHeight/2,true);else if(e.key==='-')zoomMap(0.7,innerWidth/2,innerHeight/2,true)}});
/* controls */
if(me!==ROOT&&N[me].pa.length)focus=me;
renderMeBtn();
renderOpts();
$('meq').oninput=meHits;
$('meqx').onclick=()=>{$('meq').value='';meHits();$('meq').focus()};
$('meq').onkeydown=e=>{if(e.key==='Enter'){const b=$('mehits').querySelector('[data-me]');if(b)b.click()}};
let genTimer=0;
const applyGens=()=>{clearTimeout(genTimer);if(layout==='tree')initTreeExp(Math.min(gens,8));drawChart(false);renderOpts();fit(false);mark();syncUrl()};
$('genslider').oninput=e=>{gens=+e.target.value;renderOpts();clearTimeout(genTimer);genTimer=setTimeout(applyGens,110)};
$('genslider').onchange=applyGens;
function fitMapPins(animate=true){
  // fit every dot the map draws (births, moves, events, resting places), clear of the legend and dock
  const lls=getMapGroups().rawGroups.map(g=>g.ll);
  if(!lls.length)return drawMap(false,true);
  const las=lls.map(x=>x[0]),los=lls.map(x=>x[1]),m=$('map'),W=m.clientWidth||innerWidth,H=m.clientHeight||innerHeight;
  const la0=Math.min(...las),la1=Math.max(...las),lo0=Math.min(...los),lo1=Math.max(...los);
  let top=76,bot=70;
  for(const el of [$('mapnote'),document.querySelector('#v-places .dock')]){
    const r=el&&el.getBoundingClientRect();
    if(!r||!r.height)continue;
    if(r.top<H/2)top=Math.max(top,r.bottom);else bot=Math.max(bot,H-r.top);
  }
  // room for a pin's radius around the outermost places
  top+=30;bot+=30;const side=36;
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
$('yrmin').oninput=e=>{const {lo,hi}=mapYearBounds(),v=+e.target.value;mapMinYr=v<=lo?null:v;if(mapMaxYr!==null&&v>mapMaxYr)mapMaxYr=v>=hi?null:v;schedMap()};
$('yrmax').oninput=e=>{const {lo,hi}=mapYearBounds(),v=+e.target.value;mapMaxYr=v>=hi?null:v;if(mapMinYr!==null&&v<mapMinYr)mapMinYr=v<=lo?null:v;schedMap()};
$('mt-scrub').oninput=e=>{stopTimeLapse(false);mapMaxYr=+e.target.value;schedMap()};
renderRegions();
$('regions').onclick=e=>{if(e.target.dataset&&e.target.dataset.reg)region(e.target.dataset.reg,true)};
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
  $('welcome-box').innerHTML=
    `<div class="w-hd"><h2 id="welcome-t">${esc(w.title||'')}</h2><div class="w-ctl"><div class="w-lang" role="group" aria-label="Language"><button data-lang="en" class="${lang!=='es'?'on':''}">EN</button><button data-lang="es" class="${lang==='es'?'on':''}">ES</button></div><button class="ib" id="welcome-x" aria-label="${tr('Close','Cerrar')}">&times;</button></div></div>`+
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
  const box=el&&el.closest('#v-overview,#v-timeline,#v-records,#panel,#ask-log .ask-msg.m');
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

$('signout').onclick=()=>{try{localStorage.removeItem('ft_me')}catch{}fetch('/api/auth/logout',{method:'POST'}).finally(()=>location.replace('/login.html'))};
applyLang();
render();
</script></body></html>'''
(OUT / 'explorer.html').write_text(
    H.replace('__TITLE__', _html.escape(SITE_JS['title'])).replace('__DATA__', data),
    encoding='utf-8',
)
_login_tmpl = ENGINE_ROOT / 'login.html.tmpl'
if _login_tmpl.exists():
    _lt = _login_tmpl.read_text(encoding='utf-8')
    _lt = (
        _lt.replace('__TITLE_EN__', _html.escape(SITE_JS['title']))
        .replace('__TITLE_EN_JSON__', _js_json(SITE_JS['title']))
        .replace('__TITLE_ES_JSON__', _js_json(SITE_JS['titleEs']))
    )
    (OUT / 'login.html').write_text(_lt, encoding='utf-8')

api_dir = OUT / 'api'
if api_dir.exists():
    def _compact_api_node(v):
        out = {'n': v['n'], 'g': v['g']}
        for k in ('dn', 'ns', 'fn', 'ln', 'ord'):
            if k in v:
                out[k] = v[k]
        for k in ('lv', 'b', 'd', 'bt', 'dt', 'bd', 'dd', 'bp', 'dp', 'pl', 'bur', 'pa', 'sp', 'sb', 'no', 'on', 'cr', 'nw', 's', 'pub', 'ev', 'x'):
            val = v.get(k)
            if val:
                out[k] = val
        if v.get('img'): out['hasImg'] = 1
        mc = len(v.get('med', []))
        if mc: out['medCnt'] = mc
        return out
    api_n = {k: _compact_api_node(v) for k, v in N.items()}
    api_s = {k: _compact_src(v) for k, v in SRC.items()}
    (api_dir / '_tree_data.json').write_text(json.dumps({'N': api_n, 'S': api_s}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    api_cfg = {
        'title': SITE_JS['title'],
        'title_es': SITE_JS['titleEs'],
        'family_name': SITE.get('family_name') or SITE_JS['title'],
        'admin_name': _admin_name,
        'admin_name_es': _admin_name_es,
        'root_ids': SITE_JS['rootIds'],
        'auth_from_email': SITE.get('auth_from_email') or f"{SITE_JS['title']} <onboarding@resend.dev>",
        'country_patterns': RULES.get('country_patterns') or {},
    }
    try:
        _vc = json.loads((OUT / 'vercel.json').read_text(encoding='utf-8'))
        api_cfg['ask_max_seconds'] = int(_vc['functions']['api/ask.js']['maxDuration'])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    (api_dir / '_config.json').write_text(json.dumps(api_cfg, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if (DATA / 'privacy.json').exists() or not (api_dir / '_privacy.json').exists():
        (api_dir / '_privacy.json').write_text(json.dumps(PRIV, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(len(N),'people; with map point',sum(1 for n in N.values() if n['ll']),'; living (reduced)',sum(1 for n in N.values() if n.get('lv')))
