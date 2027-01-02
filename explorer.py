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
import heritage
from privacy_rules import US_ST, check_living_pii_text, is_living_privacy, is_private_site_source as _is_private_src, living_place, load_site_and_rules, site_languages, spanish_enabled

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
_WAREKI_BASE_EX = {'明治': 1867, '大正': 1911, '昭和': 1925, '平成': 1988, '令和': 2018}
_WAREKI_RE_EX = re.compile(r'(明治|大正|昭和|平成|令和)\s*(元|\d{1,2})\s*年')
_THAI_DIGITS_EX = str.maketrans('๐๑๒๓๔๕๖๗๘๙', '0123456789')
_THAI_BE_RE_EX = re.compile(r'(?:พ\.ศ\.|B\.?E\.?)\s*(2[456]\d{2})|(?:มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม|ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.)\s*(2[456]\d{2})', re.I)
_WHEN_C_RE = re.compile(r'\s*(?:c\d|c\.|about|abt|circa|from)', re.I)
def yr(s):
    if not s: return None
    sn = s.translate(_THAI_DIGITS_EX) if any('\u0e50' <= c <= '\u0e59' for c in s) else s
    mw = _WAREKI_RE_EX.search(sn)
    if mw:
        return _WAREKI_BASE_EX[mw.group(1)] + (1 if mw.group(2) == '元' else int(mw.group(2)))
    mt = _THAI_BE_RE_EX.search(sn)
    if mt:
        return int(mt.group(1) or mt.group(2)) - 543
    m = _YR_RE.findall(sn)
    if not m: return None
    y = int(m[-1])
    return y - 3760 if 5000 <= y <= 5999 else y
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

# Living: delegate to shared privacy_rules.is_living_privacy so cutoffs stay aligned with RULES.
def living(born,died,gen,explicit_lv=False):
    return is_living_privacy({'born': born, 'died': died, 'gen': gen, 'living': explicit_lv}, RULES)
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

_IMG_SRC_RE = re.compile(r'\.(?:jpe?g|png|webp)$', re.I)
def _clean_src_desc(raw):
    s = str(raw or '').strip()
    if not s: return ''
    cleaned = clean_site_notes([s])
    return cleaned[0].strip() if cleaned else ''

SRC = {}
for k, v in S.items():
    if is_private_site_source(k, v.get('title', '')): continue
    entry = {'t': CLEAN_SITE_TITLES.get(k, v['title']), 'u': v.get('url', '')}
    has_img = bool(_IMG_SRC_RE.search(v.get('local_file', '') or '') or _IMG_SRC_RE.search(v.get('url', '') or ''))
    if v.get('description') or has_img:
        desc = _clean_src_desc(v.get('description') or v.get('notes'))
        desc_es = _clean_src_desc(v.get('description_es') or v.get('notes_es'))
        if desc: entry['d'] = desc
        if desc_es: entry['de'] = desc_es
    SRC[k] = entry
pidof = {p['id']: p['id'] for p in P if 'fs_' + p['id'] in p.get('sources', [])}
pidof.update(_msnap.get('links') or {})
back = {v: k for k, v in pidof.items()}
N={}
_EXACT_ALPHA_RE = re.compile(r'[^\W\d_]{3,}|年\s*\d{1,2}\s*月|\b\d{1,2}\.\d{1,2}\.\d{4}\b')
_EXACT_QUAL_RE = re.compile(r'^(?:c\.|about|abt|circa|before|after|between|from)\b', re.I)
def exact_date(s):
    s=(s or '').strip()
    if not s: return ''
    y=when(s)
    if not y: return ''
    # Return full date when it contains more detail than just the year (e.g. day/month)
    return s if s.lower()!=y.lower() and _EXACT_ALPHA_RE.search(s) and not _EXACT_QUAL_RE.match(s) else ''

_ROMAN_NUMS={'I','II','III','IV','V','VI','VII','VIII','IX','X','XI','XII'}
_LOWER_PARTICLES={'von','van','de','del','della','dello','degli','di','da','do','dos','das','la','las','los','y','zu','zum','zur','den','der','ter','ten','le','du','des','dit','dite'}
_SURNAME_PARTICLES={'de','del','della','dello','degli','di','da','do','dos','das','dela','delos','delas','von','van','zu','zum','zur','la','le','lo','du','des','san','santa','st.','al','el','bin','ibn','ben','bint','binti','bat','בן','בת','abu','mac','mc','ap','ab'}
_TWO_WORD_PARTICLES={('van','der'),('van','den'),('van','de'),('van','het'),("van","'t"),('von','der'),('von','dem'),('de','la'),('de','los'),('de','las'),('de','lo'),('del','la'),('de','le')}
_SUFFIX_RE=re.compile(r'^(Jr\.?|Sr\.?|II|III|IV|V|Filho|Neto|Sobrinho|J[uú]nior)$',re.I)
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
    r'\b(italy|italia|two sicilies|due sicilie|piedmont|piemonte|lombardy|lombardia|veneto|liguria|emilia[-\s]romagna|tuscany|toscana|'
    r'umbria|marche|lazio|abruzzo|molise|campania|puglia|apulia|basilicata|calabria|sicily|sicilia|sardinia|sardegna|'
    r'friuli|trentino|valle d[\'’]aosta|salerno|napoli|naples|padula|ottaviano|cosenza|scalea|palermo|agrigento|naro|'
    r'itri|latina|campobasso|gragnano|san giuseppe|san gennarello|collesano|milano|milan|roma|rome|torino|turin|venice|venezia|firenze|florence|bologna|genova|genoa|bari|catania|messina)\b',
    re.I,
)
_SPANISH_LOC_RE=re.compile(
    r'\b(venezuela|caracas|bol[ií]var|aragua|sucre|monagas|margarita|nueva esparta|anzo[aá]tegui|cagua|cumanacoa|caicara|santa ana|tacarigua|zulia|maracaibo|m[eé]rida|'
    r'spain|espa[nñ]a|madrid|barcelona|sevilla|seville|valencia|galicia,?\s+(?:spain|espa[nñ]a)|andaluc[ií]a|catalonia|catalu[nñ]a|asturias|basque|navarra|arag[oó]n|'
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
    r'china|beijing|shanghai|guangdong|canton|fujian|taiwan|hong kong|中国|中國|台湾|台灣|臺灣|香港|澳門|澳门|北京|上海|广东|廣東|福建|台北|臺北|'
    r'korea|joseon|seoul|busan|pusan|pyongyang|한국|대한민국|조선|서울|부산|'
    r'vietnam|vi[eệ]t\s*nam|hanoi|h[aà]\s*n[oộ]i|saigon|s[aà]i\s*g[oò]n|ho chi minh|đ[aà]\s*n[aẵ]ng|hu[eế]|indochina|cochinchina|annam|tonkin|'
    r'lebanon|beirut|syria|damascus|aleppo|egypt|cairo|alexandria|jordan|palestine|iraq|baghdad|iran|tehran|persia|morocco|algeria|tunisia|saudi arabia|yemen|oman|kuwait|'
    r'ethiopia|addis ababa|eritrea|asmara|somalia|mogadishu)\b|(?:中国|中國|台湾|台灣|臺灣|香港|澳門|澳门|北京|上海|广东|廣東|福建|台北|臺北|ኢትዮጵያ|አዲስ አበባ)',
    re.I,
)
_HU_LOC_RE=re.compile(r'\b(hungary|magyarorsz[aá]g|budapest)\b',re.I)
_FAMILY_FIRST_LOC_RE=re.compile(
    r'\b(china|beijing|shanghai|guangdong|canton|fujian|taiwan|hong kong|'
    r'japan|tokyo|osaka|kyoto|yokohama|hiroshima|nagasaki|okinawa|hokkaido|'
    r'korea|joseon|seoul|busan|pusan|pyongyang|한국|대한민국|조선|서울|부산|'
    r'vietnam|vi[eệ]t\s*nam|hanoi|h[aà]\s*n[oộ]i|saigon|s[aà]i\s*g[oò]n|ho chi minh|đ[aà]\s*n[aẵ]ng|hu[eế]|indochina|cochinchina|annam|tonkin|'
    r'hungary|magyarorsz[aá]g|budapest)\b|(?:中国|中國|台湾|台灣|臺灣|香港|澳門|澳门|北京|上海|广东|廣東|福建|台北|臺北|日本|東京|大阪|京都|広島|沖縄|北海道)',
    re.I,
)
_VIETNAMESE_SURNAMES={'nguyen','tran','le','pham','hoang','huynh','phan','vu','vo','dang','bui','do','ho','ngo','duong','ly','truong','dinh','doan','lam','mai','trinh','dao','cao','luong','thai','ha','ta'}
_CJK_RE=re.compile(r'[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]')
_CJK_3CHAR_SURNAMES={'長谷川','小笠原','佐々木','五十嵐','久保田','宇都宮','佐久間','伊集院','大河内'}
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

_FOLD_EXTRA_NAME = str.maketrans({
    'ł': 'l', 'Ł': 'l', 'đ': 'd', 'Đ': 'd', 'ð': 'd', 'Ð': 'd',
    'ø': 'o', 'Ø': 'o', 'æ': 'ae', 'Æ': 'ae', 'þ': 'th', 'Þ': 'th', 'ı': 'i',
    '\u02bb': '', '\u02bc': '',
})

def _fold_name(s):
    s2 = (s or '').casefold().translate(_FOLD_EXTRA_NAME)
    stripped = ''.join(
        c for c in unicodedata.normalize('NFKD', s2)
        if not (
            (0x0300 <= ord(c) <= 0x036F)
            or (0x0591 <= ord(c) <= 0x05C7)
            or (0x064B <= ord(c) <= 0x065F)
            or ord(c) == 0x0670
        )
    )
    return unicodedata.normalize('NFC', stripped)

def _slavic_stem(tok):
    """Normalize Slavic & Greek feminine surname endings (Ivanova->ivanov, Kowalska->kowalski, Ковальська->ковальськии, Papadopoulou->papadopoulos) for graph matching."""
    t=_fold_name(tok)
    for suf,rep in (
        ('skaya','sky'),('ska','ski'),('cka','cki'),
        ('ova','ov'),('eva','ev'),('ina','in'),
        ('ская','скии'),('ська','ськии'),('цька','цькии'),('зька','зькии'),
        ('ая','ыи'),('яя','ии'),
        ('ова','ов'),('ева','ев'),('ина','ин'),
        ('poulou','poulos'),('oulou','oulos'),('πουλου','πουλοσ'),('ουλου','ουλοσ'),
        ('aki','akis'),('ακη','ακησ'),
    ):
        if len(t)>len(suf)+1 and t.endswith(suf):
            return t[:-len(suf)]+rep
    return t

def _surn_stems(toks):
    out=set()
    for t in toks:
        f=_fold_name(t)
        out.add(f)
        out.add(_slavic_stem(t))
        # Czech/Slovak -ová feminine suffix attaches to consonant-ending masculine stems (Nováková -> Novák)
        if len(f)>5 and f.endswith('ova'):
            out.add(f[:-3])
    return out

def _surn_match(toks_a, toks_b):
    if toks_a & toks_b: return True
    return bool(_surn_stems(toks_a) & _surn_stems(toks_b))

def norm_allcaps_name(name):
    tokens=(name or '').split()
    out=[]
    for idx,tok in enumerate(tokens):
        bare=tok.rstrip('.,')
        punct=tok[len(bare):]
        if '-' in bare and all(p.isalpha() and p==p.upper() and len(p)>=2 for p in bare.split('-') if p):
            parts=[p[0]+p[1:].lower() if p else '' for p in bare.split('-')]
            out.append('-'.join(parts)+punct)
        elif len(bare)>=2 and bare.isalpha() and bare==bare.upper() and bare not in _ROMAN_NUMS:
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

    _loc_text_cache = {}
    _notes_cache = {}
    for pid, n in N_map.items():
        rp = raw_by_id.get(pid) or {}
        _loc_text_cache[pid] = f"{rp.get('birthplace') or n.get('bp','')} {rp.get('deathplace','')} {rp.get('buried') or n.get('bur','')}"
        _notes_cache[pid] = ' '.join(list(rp.get('notes') or n.get('no') or []) + list(rp.get('public_notes') or []))
    _loc_culture_cache = {}

    def _loc_culture(pid, rx):
        key = (pid, id(rx))
        hit = _loc_culture_cache.get(key)
        if hit is not None:
            return hit
        n = N_map[pid]
        res = bool(rx.search(_loc_text_cache[pid]) or rx.search(_notes_cache[pid]))
        if not res:
            for par_id, _ in n.get('pa', []):
                if par_id in _loc_text_cache and (rx.search(_loc_text_cache[par_id]) or rx.search(_notes_cache[par_id])):
                    res = True
                    break
        if not res:
            for par_id, _ in n.get('pa', []):
                par_n = N_map.get(par_id)
                if not par_n:
                    continue
                for gp_id, _ in par_n.get('pa', []):
                    if gp_id in _loc_text_cache and rx.search(_loc_text_cache[gp_id]):
                        res = True
                        break
                if res:
                    break
        if not res:
            for sp_e in n.get('sp', []):
                sid = sp_e[0]
                if sid in _loc_text_cache and rx.search(_loc_text_cache[sid]):
                    res = True
                    break
        if not res:
            for cid in children.get(pid, []):
                if cid in _loc_text_cache and rx.search(_loc_text_cache[cid]):
                    res = True
                    break
        _loc_culture_cache[key] = res
        return res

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
            elif re.match(r'^(?:n[eé]e|geb\.?|geborene|урожд\.?|уродж\.?|ур\.?)\s+',inner,re.I):
                dn=f'{before} {after}'.strip()
                ns=ns or ['born',re.sub(r'^(?:n[eé]e|geb\.?|geborene|урожд\.?|уродж\.?|ур\.?)\s+','',inner,flags=re.I).strip()]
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

        noq=re.sub(r'\s*"[^"]*"\s*',' ',dn.replace('\u3000',' ')).strip()
        ws=noq.split()
        order=rp.get('name_order') or default_order
        is_cjk=bool(_CJK_RE.search(noq))
        is_viet=bool(ws and len(ws)>=2 and _fold_name(ws[0]) in _VIETNAMESE_SURNAMES and _loc_culture(pid,_FAMILY_FIRST_LOC_RE))
        is_hu=bool(ws and len(ws)>=2 and _loc_culture(pid,_HU_LOC_RE))
        if not rp.get('name_order') and (is_cjk or is_viet or is_hu):
            order='family-first'
        ord_flag='f' if order=='family-first' else ''

        fn,ln,ps='','',''
        if not ws:
            pass
        elif ord_flag=='f' and len(ws)==1 and is_cjk and len(noq)>=2:
            # Spaceless CJK / Hangul: Family name (1, 2, or 3 chars) + Given name
            if len(noq)>=4 and noq[:3] in _CJK_3CHAR_SURNAMES:
                ln,fn=noq[:3],noq[3:]
            elif len(noq)>=3 and noq[:2] in _CJK_2CHAR_SURNAMES:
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
        elif len(ws)==3 and re.search(r'(?:ович|евич|ич|овна|евна|ична|івна|ївна|авіч|аўна|ұлы|қызы)$', ws[2], re.I) and not re.search(r'(?:ович|евич|ич|овна|евна|ична|івна|ївна|авіч|аўна|ұлы|қызы)$', ws[1], re.I):
            # East Slavic / Kazakh ФИО order (e.g. "Ёжиков Фёдор Семёнович", "Назарбаев Нұрсұлтан Әбішұлы")
            ln=ws[0]; ps=ln; fn=f'{ws[1]} {ws[2]}'; ord_flag='f'
        elif len(ws)==4 and ws[3].lower() in ('oğlu','oglu','qızı','qizi','kızı','kizi'):
            # Azerbaijani patronymic ФИО (e.g. "Əhmədov Rəşid Məmməd oğlu")
            ln=ws[0]; ps=ln; fn=' '.join(ws[1:]); ord_flag='f'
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
            _y_idx = next((i for i in range(2, len(ws) - 1) if ws[i].lower() == 'y'), -1)
            if len(ws)>=4 and ws[-2].lower() in ('dit','dite'):
                fn=ws[0]; base_ln=' '.join(ws[-3:]); ln=base_ln+(f' {suffix}' if suffix else ''); ps=ws[-3]
            elif _y_idx >= 2 and not (_y_idx == 2 and _fold_name(ws[1]) in _COMMON_GIVEN_FOLDED and ws[0].lower() not in _SURNAME_PARTICLES):
                fn=ws[0]
                s_start=_y_idx-1
                if s_start>=2 and (ws[s_start-2].lower(),ws[s_start-1].lower()) in _TWO_WORD_PARTICLES:
                    s_start-=2
                elif s_start>=1 and ws[s_start-1].lower() in _SURNAME_PARTICLES:
                    s_start-=1
                base_ln=' '.join(ws[s_start:])
                ln=base_ln+(f' {suffix}' if suffix else '')
                ps=' '.join(ws[s_start:_y_idx])
            elif len(ws)>=4 and (is_span or is_port) and ws[-2]=='de' and _fold_name(ws[-3]) not in _COMMON_GIVEN_FOLDED:
                fn=ws[0]; ln=' '.join(ws[-3:])+(f' {suffix}' if suffix else ''); ps=(f'{ws[-2]} {ws[-1]}' if is_port else ws[-3])
            elif len(ws)>=4 and (ws[-3].lower(),ws[-2].lower()) in _TWO_WORD_PARTICLES:
                fn=ws[0]; base_ln=' '.join(ws[-3:]); ln=base_ln+(f' {suffix}' if suffix else ''); ps=base_ln
            elif len(ws)>=3 and ws[-2].lower() in _SURNAME_PARTICLES:
                fn=ws[0]; base_ln=f'{ws[-2]} {ws[-1]}'; ln=base_ln+(f' {suffix}' if suffix else ''); ps=base_ln
            elif (len(ws)>=3 and not suffix and (is_span or is_port)
                  and _fold_name(ws[-2]) not in _COMMON_GIVEN_FOLDED
                  and ws[-2].lower() not in _SURNAME_PARTICLES and not ws[-2].endswith('.')
                  and not (ns and ns[0] in ('born','formerly'))):
                w2f, w1f = _fold_name(ws[-2]), _fold_name(ws[-1])
                pa_surn_sets = [_surname_tokens(N_map[p]['n']) for p, _ in n.get('pa', []) if p in N_map]
                matches_both_parents = False
                if len(pa_surn_sets) >= 2 and w2f != w1f:
                    for ia in range(len(pa_surn_sets)):
                        for ib in range(len(pa_surn_sets)):
                            if ia != ib and _surn_match({w2f}, pa_surn_sets[ia]) and _surn_match({w1f}, pa_surn_sets[ib]):
                                matches_both_parents = True
                                break
                        if matches_both_parents:
                            break
                in_married_dest = bool(_MARRIED_DEST_RE.search(f"{rp.get('birthplace') or n.get('bp','')} {rp.get('deathplace','')}"))
                matches_par_paternal = any(_surn_match({w2f}, ps_set) for ps_set in pa_surn_sets) and w2f != w1f
                if in_married_dest and not (matches_both_parents or (len(ws) >= 4 and matches_par_paternal)):
                    is_two = False
                else:
                    is_two = True
                    if len(ws) == 3 and not matches_both_parents:
                        rel_ids = [p for p, _ in n.get('pa', [])] + children.get(pid, [])
                        for p, _ in n.get('pa', []): rel_ids += children.get(p, [])
                        rel_surns = set()
                        for rid in rel_ids:
                            if rid != pid and rid in N_map: rel_surns |= _surname_tokens(N_map[rid]['n'])
                        if not _surn_match({w2f}, rel_surns) and not re.search(r'[aeio]z$', w2f):
                            is_two = False
                if is_two:
                    fn=ws[0]; ln=f'{ws[-2]} {ws[-1]}'
                    # Spanish: paternal (first) surname is primary; Portuguese/Brazilian: paternal (last) surname is primary
                    ps=ws[-1] if is_port else ws[-2]
                else:
                    fn=ws[0]; ln=ws[-1]; ps=ws[-1]
            else:
                fn=ws[0]; ln=ws[-1]+(f' {suffix}' if suffix else ''); ps=ws[-1]

        if rp.get('single_name'):
            fn,ln,ps=noq,'',''
        elif any(kind=='initials' for kind,_ in heritage.house_names(rp)):
            # "R. Meenakshi": the initials stand for a father or village name, not a given name
            rest=re.sub(r'^(?:[^\W\d_]{1,3}\.\s*)+','',noq).strip()
            if rest and rest!=noq: fn,ln,ps=rest,'',''
        elif len(ws)>=2 and re.match(r'^[A-Za-z]\.$', ws[0]) and not ord_flag:
            # Leading initial(s) without explicit metadata (e.g. "S. Ramanujan", "A. P. J. Abdul Kalam")
            non_init=[w for w in ws if not re.match(r'^[A-Za-z]\.$', w)]
            if len(non_init)==1:
                fn,ln,ps=non_init[0],'',''
            elif len(non_init)>=2 and len(ws)-len(non_init)>=2:
                fn,ln,ps=non_init[0],non_init[-1],non_init[-1]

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
        'pa':[[r['id'],r['status']] for r in p.get('parents',[])],'sp':[[r['id'],r['status']]+(['divorced'] if r.get('divorced') else ((['partner','family_words'] if r.get('family_words') else ['partner']) if r.get('partner') else [])) for r in p.get('spouses',[])],
        'no':list(p.get('notes',[])),'no_es':list(p.get('notes_es',[])),'pno':list(p.get('public_notes',[])),'on':p.get('other_names',[]),'cr':list(p.get('careers',[])),'ed':list(p.get('education',[])),'nw':list(p.get('news',[])),'s':list(p.get('sources',[])),'sb':list(p.get('siblings',[])),'_lv':bool(p.get('living')),'_mig':list(p.get('migrations',[])),'_ev':list(p.get('ev',[]))}
    if p.get('sex') in ('f','m'): N[p['id']]['x']=p['sex']
_RAW_BY_ID={p['id']:p for p in P}
_HIST=RULES.get('historical_places')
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
                meta.update(heritage.event_meta(m,living=True))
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
                meta.update(heritage.event_meta(m,living=False,extra=_HIST))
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
                meta=heritage.event_meta(e,living=False,extra=_HIST)
                if ell or fll or meta: row+=[ell,epl,fll,fpl]
                if meta: row.append(meta)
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

def _add_gal(u, t, k, pid='', eu='', te='', src='', yr='', d='', de=''):
    if not _safe_local(u): return
    eu = _ext_http(eu) or _local_ext_url.get(u, '')
    prev = _gal_seen.get(u)
    if prev is not None:
        if eu and not prev.get('eu'): prev['eu'] = eu
        if te and not prev.get('te'): prev['te'] = te
        if src and not prev.get('src'): prev['src'] = src
        if yr and not prev.get('yr'): prev['yr'] = yr
        if d and not prev.get('d'): prev['d'] = d
        if de and not prev.get('de'): prev['de'] = de
        return
    item = {'u': u, 't': t, 'k': k, 'i': pid}
    if eu: item['eu'] = eu
    if te: item['te'] = te
    if src: item['src'] = src
    if yr: item['yr'] = yr
    if d: item['d'] = d
    if de: item['de'] = de
    _gal_seen[u] = item
    GALLERY.append(item)

def _add_med(n, u, t, k, eu='', te='', src='', yr='', d='', de=''):
    eu = _ext_http(eu) or _local_ext_url.get(u, '')
    for m in n.get('med', []):
        if m['u'] == u:
            if eu and not m.get('eu'): m['eu'] = eu
            if te and not m.get('te'): m['te'] = te
            if src and not m.get('src'): m['src'] = src
            if yr and not m.get('yr'): m['yr'] = yr
            if d and not m.get('d'): m['d'] = d
            if de and not m.get('de'): m['de'] = de
            return
    item = {'u': u, 't': t, 'k': k}
    if eu: item['eu'] = eu
    if te: item['te'] = te
    if src: item['src'] = src
    if yr: item['yr'] = yr
    if d: item['d'] = d
    if de: item['de'] = de
    n.setdefault('med', []).append(item)

def _infer_media_source(u, eu='', sk='', explicit=''):
    if explicit: return explicit
    ul = (u or '').lower(); eul = (eu or '').lower(); skl = (sk or '').lower()
    if 'commons.wikimedia.org' in eul or 'wikimedia.org' in eul: return 'Wikimedia Commons'
    if '1940s.nyc' in eul: return 'NYC Municipal Archives (1940s.nyc)'
    if 'loc.gov' in eul: return 'Library of Congress'
    if 'findagrave.com' in eul or skl.startswith('fg_'): return 'Find a Grave'
    if 'familysearch.org' in eul or skl.startswith('fs_'): return 'FamilySearch'
    if 'antenati.cultura.gov.it' in eul or skl.startswith('ant_'): return 'Portale Antenati'
    if 'historicalvitalrecords.nyc.gov' in eul: return 'NYC Historical Vital Records'
    if 'erhsalumni.net' in eul or skl.startswith('erhs_'): return 'East Richland High School Yearbook'
    if 'blue_binder' in skl or 'blue_binder' in ul: return "Karen's Blue Binder"
    if 'gphoto' in skl: return 'Google Photos family album'
    if ul.startswith('ancestry/media/termotto/'): return 'Ancestry (Robert Termotto tree)'
    if ul.startswith('ancestry/media/diclementi_dambrosio/'): return "Ancestry (DiClementi–D'Ambrosio tree)"
    if ul.startswith('ancestry/media/records/'): return 'Ancestry historical records'
    if ul.startswith('ancestry/media/'): return 'Ancestry family tree'
    if ul.startswith('documents/portraits/'): return 'Family photo collection'
    if ul.startswith('documents/family_photos/'): return 'Family photo collection'
    if ul.startswith('documents/places/'): return 'Historical & public archive'
    if skl.startswith('obit_'): return 'Memorial / Obituary archive'
    return ''

# Attach local family portraits from people.json (living and deceased)
for p in P:
    pid = p['id']; u = p.get('photo', '')
    if u and pid in N and _safe_local(u):
        n = N[pid]
        if not n.get('img'):
            n['img'] = u
        title = f"{n.get('dn', n['n'])} — Family portrait"
        psrc = 'Google Photos family album' if any('gphoto' in s.lower() for s in n.get('s', [])) else 'Family photo collection'
        _add_med(n, u, title, 'photo', '', '', psrc)
        _add_gal(u, title, 'photo', pid, '', '', psrc)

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

_FG_URL_DATE_RE = re.compile(r'images\.findagrave\.com/photos/(\d{4})/(\d{1,3})/')
def _fg_url_date(url):
    m = _FG_URL_DATE_RE.search(url or '')
    if not m: return ''
    try:
        dt = datetime.date(int(m.group(1)), 1, 1) + datetime.timedelta(days=int(m.group(2)) - 1)
        return f"{dt.day} {dt.strftime('%b')} {dt.year}"
    except Exception:
        return m.group(1)

# Wire external portraits/scans, FamilySearch primary scans, and Find a Grave headstone/memorial photos
_manifest_photo_urls = set()
for mf_rel in ('documents/external_manifest.json','documents/familysearch_manifest.json','documents/findagrave_manifest.json'):
    mf_p=DATA/mf_rel
    if not mf_p.exists(): continue
    for it in json.loads(mf_p.read_text(encoding='utf-8')):
        u=it.get('local_path','')
        if not u or not (DATA/u).exists(): continue
        k=it.get('kind','doc')
        if k not in ('photo','doc','headstone'): k='doc'
        t=it.get('title','') or pathlib.Path(u).stem
        te=it.get('title_es','')
        yr_lbl=str(it.get('date') or it.get('year') or '').strip() or _fg_url_date(it.get('url', ''))
        allow_lv=bool(it.get('allow_living')) and k in ('photo','doc')
        raw_pids=it.get('person_ids') or []
        if k=='photo' and raw_pids:
            _manifest_photo_urls.add(u)
        pids=[pid for pid in raw_pids if pid in N and (allow_lv or not N[pid].get('lv'))]
        if raw_pids and not pids: continue
        if allow_lv and k=='doc':
            t=state_only_text(_year_only(t))
            if te: te=state_only_text(_year_only(te))
        sk=it.get('source_key','')
        if sk in S and (S[sk].get('shows_child') or is_private_site_source(sk, S[sk].get('title', ''))):
            eu=''
        else:
            eu=_ext_http(SRC.get(sk,{}).get('u')) or _ext_http(it.get('url')) or _local_ext_url.get(u,'')
        src_lbl=_infer_media_source(u, eu, sk, str(it.get('source_label') or '').strip())
        desc=_clean_src_desc(it.get('description') or it.get('notes')) or (SRC.get(sk,{}).get('d','') if sk else '')
        desc_es=_clean_src_desc(it.get('description_es') or it.get('notes_es')) or (SRC.get(sk,{}).get('de','') if sk else '')
        if allow_lv:
            desc=state_only_text(_year_only(desc)) if desc else ''
            desc_es=state_only_text(_year_only(desc_es)) if desc_es else ''
        for pid in pids:
            if k=='photo' and not N[pid].get('img'):
                N[pid]['img']=u
            _add_med(N[pid],u,t,k,eu,te,src_lbl,yr_lbl,desc,desc_es)
        _add_gal(u,t,k,pids[0] if pids else '',eu,te,src_lbl,yr_lbl,desc,desc_es)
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
            if img_u in _manifest_photo_urls: continue
            if _safe_local(img_u):
                t=src_obj.get('t','') or pathlib.Path(img_u).stem
                te=S.get(sid,{}).get('title_es','')
                eu=_ext_http(src_obj.get('u')) or _local_ext_url.get(img_u,'')
                src_lbl=_infer_media_source(img_u, eu, sid)
                stype=(S.get(sid,{}).get('type') or '').lower()
                mk='photo' if (img_u.startswith('documents/places/') or stype in ('photo','place_photo')) else ('headstone' if stype=='headstone' else 'doc')
                desc=src_obj.get('d','')
                desc_es=src_obj.get('de','')
                _add_med(n,img_u,t,mk,eu,te,src_lbl,'',desc,desc_es)
                _add_gal(img_u,t,mk,pid,eu,te,src_lbl,'',desc,desc_es)

for n in N.values():
    n['s']=[k for k in n['s'] if k in SRC]
    n['no']=clean_site_notes(n['no'])
    if n.get('no_es'): n['no_es']=clean_site_notes(n['no_es'])
    else: n.pop('no_es',None)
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
    if i in N: N[i].update({'u13':1,'x':None,'no':[],'no_es':[],'on':[],'cr':[],'ed':[],'nw':[],'s':[],'ev':[],'med':[],'b':None,'bt':'','bp':'','dp':'','pl':None,'ll':None,'dll':None,'dpl':None,'bll':None,'bpl':None,'bur':''})
# Optional pets.json (companion animals linked to owners; strictly separate from human genealogy)
_pets_file = DATA / 'pets.json'
PETS_RAW = []
if _pets_file.exists():
    try:
        _pr = json.loads(_pets_file.read_text(encoding='utf-8'))
        if isinstance(_pr, list):
            PETS_RAW = _pr
    except Exception as _e:
        print(f'warning: skipping pets.json: {_e}', file=sys.stderr)
for _pet in PETS_RAW:
    if not isinstance(_pet, dict):
        continue
    for _ph in (_pet.get('photos') or []):
        if isinstance(_ph, dict) and _ph.get('shows_child') and _ph.get('file'):
            CHILD_PHOTOS.add(_ph['file'])
    if _pet.get('shows_child') and _pet.get('photo'):
        CHILD_PHOTOS.add(_pet['photo'])
# the deploy step deletes these files so they are not reachable by address either
(OUT / 'child_photos.txt').write_text(''.join(u + '\n' for u in sorted(u for u in CHILD_PHOTOS if _safe_local(u))), encoding='utf-8')
used={k for n in N.values() for k in n['s']}|{c['source'] for n in N.values() for c in n.get('cr',[]) if c.get('source') in SRC}|{e['source'] for n in N.values() for e in n.get('ed',[]) if e.get('source') in SRC}|{w['source'] for n in N.values() for w in n.get('nw',[]) if w.get('source') in SRC}
_MON_ES_RE=r'(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|ene|feb|mar|abr|may|jun|jul|ago|sep|oct|nov|dic)'
_YEAR_ONLY_ES_RE=re.compile(r'\b\d{1,2}\s+de\s+'+_MON_ES_RE+r'\s+de\s+((?:19|20)\d\d)\b',re.I)
_BIRTHY=re.compile(r'\b(born|birth|bapti[sz]|b\. |naci[oó]|nacimiento|bautizad[oa])',re.I)
_TRIM_SPLIT_RE=re.compile(r'((?<!\bb)\. |; )')
def _trim(s): return ''.join(_YEAR_ONLY_ES_RE.sub(r'\1',_year_only(x)) if _BIRTHY.search(x) else x for x in _TRIM_SPLIT_RE.split(s))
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
    for field in ('no','no_es'):
        no=n.get(field)
        if not no: continue
        if n.get('lv'): no=[_trim(x) for x in no]
        if _lvd_re: no=[_lvd_re.sub(_last_year,x) for x in no]
        n[field]=no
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
        # free text in languages the privacy checks cannot read is never published for living people
        for kind in ('cr','ed','nw'):
            if n.get(kind): n[kind]=[{k:v for k,v in c.items() if not heritage.LOCALIZED_KEY_RE.match(k)} for c in n[kind]]
        n['no']=[state_only_text(x) for x in n.get('no',[])]
        if n.get('no_es'): n['no_es']=[state_only_text(x) for x in n.get('no_es',[])]
        if n.get('cr'):
            n['cr']=[{**c,
                **({'role': state_only_text(_trim(c['role']))} if c.get('role') else {}),
                **({'role_es': state_only_text(_trim(c['role_es']))} if c.get('role_es') else {}),
                **({'org': state_only_text(_trim(c['org']))} if c.get('org') else {}),
                **({'place': state_only_place(safe_city(state_only_text(c['place'])))} if c.get('place') else {}),
                **({'summary': state_only_text(_trim(c['summary']))} if c.get('summary') else {}),
                **({'summary_es': state_only_text(_trim(c['summary_es']))} if c.get('summary_es') else {}),
                'story': None} for c in n['cr']]
        if n.get('ed'):
            n['ed']=[{**e,
                **({'school': state_only_text(_trim(e['school']))} if e.get('school') else {}),
                **({'program': state_only_text(_trim(e['program']))} if e.get('program') else {}),
                **({'program_es': state_only_text(_trim(e['program_es']))} if e.get('program_es') else {}),
                **({'place': state_only_place(safe_city(state_only_text(e['place'])))} if e.get('place') else {}),
                **({'summary': state_only_text(_trim(e['summary']))} if e.get('summary') else {}),
                **({'summary_es': state_only_text(_trim(e['summary_es']))} if e.get('summary_es') else {})} for e in n['ed']]
        if n.get('nw'):
            n['nw']=[{**w,
                **({'title': state_only_text(_trim(w['title']))} if w.get('title') else {}),
                **({'title_es': state_only_text(_trim(w['title_es']))} if w.get('title_es') else {}),
                **({'publication': state_only_text(_trim(w['publication']))} if w.get('publication') else {}),
                **({'summary': state_only_text(_trim(w['summary']))} if w.get('summary') else {}),
                **({'summary_es': state_only_text(_trim(w['summary_es']))} if w.get('summary_es') else {})} for w in n['nw']]
    if not n.get('no_es'): n.pop('no_es',None)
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

_langs = site_languages(SITE)
_es_on = spanish_enabled(SITE)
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
        if k == 'en' or _es_on
    }

_site_title = SITE.get('title') or 'Family Tree'
_site_title_es = SITE.get('title_es') or 'Árbol Familiar'
_WELCOME_DEFAULT = {
    'v': '1',
    'en': {
        'title': 'Welcome to {title}',
        'intro': "A private, growing archive of our family's photos, records, and stories across generations.",
        'items': [
            {
                'label': 'Make it personal',
                'text': (
                    'Open the As: menu to pick yourself and see how everyone connects—or switch languages.'
                    if _es_on
                    else 'Open the As: menu to pick yourself and see how everyone connects.'
                ),
            },
            {'label': 'Tree, Story, Map & Timeline', 'text': 'Tap anyone in Fan or Classic view, read the Family Story, explore the Map, or browse the Timeline.'},
            {'label': '✦ {ask_name}', 'text': 'Tap {ask_name} for fun facts and (when hosted) live AI historian Q&A about relatives, places, or records.'},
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
            {'label': 'Árbol, Historia, Mapa y Cronología', 'text': 'Toca a alguien en Abanico o Clásico, lee la Historia familiar, explora el Mapa o recorre la Cronología.'},
            {'label': '✦ {ask_name}', 'text': 'Toca {ask_name} para ver datos curiosos y (al alojarlo) chatear con el historiador con IA sobre familiares o registros.'},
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
        '{ask_name}': SITE.get('ask_name') or 'Tory',
    }
    _w_langs = ('en', 'es') if _es_on else ('en',)
    _w = {
        'v': str((_welcome_cfg.get('version') if isinstance(_welcome_cfg, dict) else None) or _WELCOME_DEFAULT['v']),
        **{_lk: dict(_WELCOME_DEFAULT[_lk]) for _lk in _w_langs},
    }
    if isinstance(_welcome_cfg, dict):
        for _lk in _w_langs:
            if isinstance(_welcome_cfg.get(_lk), dict):
                _w[_lk].update(_welcome_cfg[_lk])
    WELCOME = _subst_vars(_w, _w_vars)

_launch_cfg = SITE.get('launch')
LAUNCH = None
if isinstance(_launch_cfg, dict) and isinstance(_launch_cfg.get('prompt'), str) and _launch_cfg.get('prompt').strip():
    _l_langs = ('en', 'es') if _es_on else ('en',)
    _l_obj = {'prompt': _launch_cfg['prompt'].strip()}
    _l_repo = _ext_http(_launch_cfg.get('repo_url'))
    if _l_repo:
        _l_obj['repoUrl'] = _l_repo
    for _lk in _l_langs:
        if isinstance(_launch_cfg.get(_lk), dict):
            _l_obj[_lk] = {k: str(v) for k, v in _launch_cfg[_lk].items() if isinstance(v, str)}
    LAUNCH = _l_obj

_ask_name = str(SITE.get('ask_name') or 'Tory').strip() or 'Tory'
_ws_raw = SITE.get('write_stories', 'sample')
if _ws_raw is True or str(_ws_raw).strip().lower() in ('full', 'all', 'true'):
    _write_stories = 'full'
elif _ws_raw is False or str(_ws_raw).strip().lower() in ('off', 'none', 'false'):
    _write_stories = 'off'
else:
    _write_stories = 'sample'
SITE_JS = {
    'es': _es_on,
    'askName': _ask_name,
    'writeStories': _write_stories,
    'title': _site_title,
    'titleEs': _site_title_es,
    'admin': _admin_name,
    'adminEs': _admin_name_es,
    'adminEmail': SITE.get('admin_email') or '',
    'streetViewApiKey': str(SITE.get('street_view_api_key') or RULES.get('street_view_api_key') or '').strip(),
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
        'SouthAsia': [60, 98, 5, 37],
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
        'SouthAsia': ['India & South Asia', 'India y Asia del Sur'],
        'Oceania': ['Oceania', 'Oceanía'],
        'World': ['World', 'Mundo'],
    },
    'extraCountries': RULES.get('country_patterns_by_code') or {},
    'broadPlaces': RULES.get('broad_places') or [],
    'placeContext': {},
    'extraRecordDomains': RULES.get('extra_record_domains') or [],
    'medTransEs': RULES.get('media_title_translations_es') or [],
    'langs': _langs,
    'locales': {c: json.loads((ENGINE_ROOT / 'locales' / f'{c}.json').read_text(encoding='utf-8')) for c in _langs if c not in ('en', 'es')},
    'kinPacks': heritage.resolve_kinship_packs(SITE, P, _langs),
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
_HERITAGE_KEYS = ('bo', 'nn', 'hp', 'lt', 'bpx', 'dpx', 'bod', 'dod', 'bpn', 'dpn', 'burn', 'l10n')
for _pid, _n in N.items():
    _raw = _RAW_BY_ID.get(_pid)
    if not _raw:
        continue
    _child = _pid in _kid_ids
    _n.update(heritage.person_fields(_raw, living=bool(_n.get('lv')), child=_child))
    if _n.get('lv') or _child:
        continue
    for _src, _key, _date in (('bp', 'bpn', _n.get('bt')), ('dp', 'dpn', _n.get('dt')), ('bur', 'burn', _n.get('dt'))):
        _now = heritage.current_name(_n.get(_src) or '', _date, _HIST)
        if _now:
            _n[_key] = _now

def _compact_node(v):
    out = {'n': v['n'], 'g': v['g']}
    for k in ('dn', 'ns', 'fn', 'ln', 'ps', 'ord'):
        if k in v:
            out[k] = v[k]
    for k in ('lv', 'u13', 'b', 'd', 'bt', 'dt', 'bd', 'dd', 'bp', 'dp', 'pl', 'll', 'dll', 'dpl', 'bll', 'bpl', 'bur', 'pa', 'sp', 'sb', 'no', 'no_es', 'on', 'cr', 'ed', 'nw', 's', 'pub', 'ev', 'img', 'med', 'x') + _HERITAGE_KEYS:
        val = v.get(k)
        if val:
            out[k] = val
    return out

def _compact_src(v):
    out = {'t': v['t']}
    if v.get('u'): out['u'] = v['u']
    if v.get('l'): out['l'] = v['l']
    for k in ('ty', 'inf', 'rec', 'od'):
        if v.get(k): out[k] = v[k]
    return out

for _sid, _sv in S.items():
    if _sid not in SRC:
        continue
    if _sv.get('type') == 'oral_testimony':
        _inf = str(_sv.get('informant') or '').strip()
        if _inf and not check_living_pii_text(_inf, f'{_sid}.informant', RULES):
            SRC[_sid].update({'ty': 'oral', 'inf': _inf, 'rec': str(_sv.get('recorded') or '').strip()})
    if _sv.get('orig_date'):
        SRC[_sid]['od'] = str(_sv['orig_date']).strip()

_compact_N = {k: _compact_node(v) for k, v in N.items()}
_compact_S = {k: _compact_src(v) for k, v in SRC.items() if k in used}

_DATA_RESOLVED_STR = str(DATA.resolve())
_SAFE_LOCAL_ASSET_CACHE = {}

def _safe_local_asset(u):
    if not isinstance(u, str): return ''
    u = u.strip()
    if u in _SAFE_LOCAL_ASSET_CACHE:
        return _SAFE_LOCAL_ASSET_CACHE[u]
    if not u or '..' in u or not (u.startswith('documents/') or u.startswith('ancestry/media/')):
        _SAFE_LOCAL_ASSET_CACHE[u] = ''
        return ''
    if u in CHILD_PHOTOS:
        _SAFE_LOCAL_ASSET_CACHE[u] = ''
        return ''
    try:
        p = (DATA / u).resolve()
        res = u if (str(p).startswith(_DATA_RESOLVED_STR) and p.exists()) else ''
    except Exception:
        res = ''
    _SAFE_LOCAL_ASSET_CACHE[u] = res
    return res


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
_ANN_EXCLUDED_FOR_API = set()
_ann_file = DATA / 'documents' / 'annotations.json'
if _ann_file.exists():
    try:
        _raw_ann = json.loads(_ann_file.read_text(encoding='utf-8'))
        if isinstance(_raw_ann, dict):
            def _is_ann_blocked(pid):
                return (pid in _kid_ids) or (pid in N and bool(N[pid].get('lv') or N[pid].get('u13')))
            for _u, _a in _raw_ann.items():
                _su = _safe_local_asset(_u)
                if not _su or not isinstance(_a, dict): continue
                _raw_pids = list(_a.get('people') or []) if isinstance(_a.get('people'), list) else []
                if isinstance(_a.get('callouts'), list):
                    for _c in _a['callouts']:
                        if not isinstance(_c, dict): continue
                        if _c.get('person'):
                            _raw_pids.append(_c['person'])
                        if isinstance(_c.get('people'), list):
                            _raw_pids.extend(_c['people'])
                if any(_is_ann_blocked(pid) for pid in _raw_pids):
                    _ANN_EXCLUDED_FOR_API.add(_su)
                    continue
                _clean = {}
                for _k in ('title', 'date', 'archive', 'lang', 'summary', 'transcription', 'translation', 'notes'):
                    if _a.get(_k): _clean[_k] = _a[_k]
                if isinstance(_a.get('people'), list):
                    _ppl = [pid for pid in _a['people'] if pid in N and not _is_ann_blocked(pid)]
                    if _ppl: _clean['people'] = _ppl
                if isinstance(_a.get('callouts'), list):
                    _cs = []
                    for _c in _a['callouts']:
                        if not isinstance(_c, dict): continue
                        _cc = {k: v for k, v in _c.items() if k in ('id', 'label', 'detail', 'box') and v is not None}
                        _cp = _c.get('person')
                        if _cp and _cp in N and not _is_ann_blocked(_cp):
                            _cc['person'] = _cp
                        if isinstance(_c.get('people'), list):
                            _c_ppl = [pid for pid in _c['people'] if pid in N and not _is_ann_blocked(pid)]
                            if _c_ppl:
                                _cc['people'] = _c_ppl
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
                _w = _a.get('wipe')
                if isinstance(_w, dict):
                    _wu = _safe_local_asset(_w.get('url', ''))
                    if _wu:
                        _clean['wipe'] = {
                            'url': _wu,
                            'before_label': _w.get('before_label') or {},
                            'after_label': _w.get('after_label') or {},
                        }
                _sv = _a.get('street_view')
                if _sv is False:
                    _clean['street_view'] = False
                elif isinstance(_sv, dict):
                    _sv_lat = _sv.get('lat')
                    _sv_lon = _sv.get('lon')
                    if (
                        isinstance(_sv_lat, (int, float)) and not isinstance(_sv_lat, bool)
                        and isinstance(_sv_lon, (int, float)) and not isinstance(_sv_lon, bool)
                        and -90 <= _sv_lat <= 90 and -180 <= _sv_lon <= 180
                    ):
                        _sv_clean = {'lat': round(float(_sv_lat), 6), 'lon': round(float(_sv_lon), 6)}
                        for _k in ('heading', 'pitch', 'fov'):
                            _val = _sv.get(_k)
                            if isinstance(_val, (int, float)) and not isinstance(_val, bool):
                                _sv_clean[_k] = round(float(_val), 1)
                        _clean['street_view'] = _sv_clean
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
                            _sb = {'type': 'scene', 'url': _su, 'caption': _b.get('caption') or {}, 'credit': _b.get('credit', ''), 'source': _b.get('source', '')}
                            if _b.get('date'): _sb['date'] = str(_b['date']).strip()
                            if _b.get('medium'): _sb['medium'] = str(_b['medium']).strip()
                            _blks.append(_sb)
                    elif _bt == 'wipe':
                        _bu = _safe_local_asset(_b.get('before', ''))
                        _au = _safe_local_asset(_b.get('after', ''))
                        if _bu and _au:
                            _st_pct = _b.get('start', 50)
                            try:
                                _st_pct = max(5, min(95, int(_st_pct)))
                            except (TypeError, ValueError):
                                _st_pct = 50
                            _blks.append({
                                'type': 'wipe',
                                'before': _bu,
                                'after': _au,
                                'before_label': _b.get('before_label') or {},
                                'after_label': _b.get('after_label') or {},
                                'caption': _b.get('caption') or {},
                                'credit': _b.get('credit', ''),
                                'source': _b.get('source', ''),
                                'start': _st_pct,
                            })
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
                    'part': str(_ch.get('part') or ''),
                    'branch_person': _bp if (_bp in N and _bp not in _kid_ids) else None,
                    'map_region': _ch.get('map_region', ''), 'before': str(_ch.get('before') or ''),
                    'ask_prompt': _ch.get('ask_prompt') or {}, 'tree': bool(_ch.get('tree')),
                    'tree_roles': {pid: {'en': str(r.get('en') or ''), 'es': str(r.get('es') or '')}
                                   for pid, r in (_ch.get('tree_roles') or {}).items()
                                   if pid in N and pid not in _kid_ids and isinstance(r, dict)},
                    'blocks': _blks, 'sources': _srcs,
                })
            _parts = []
            for _pt in _raw_st.get('parts') or []:
                if not isinstance(_pt, dict) or not _pt.get('id'): continue
                _parts.append({
                    'id': str(_pt['id']),
                    'title': _pt.get('title') or {},
                    'subtitle': _pt.get('subtitle') or {},
                })
            _raw_fw = _raw_st.get('foreword')
            _fw = None
            if isinstance(_raw_fw, dict) and (_raw_fw.get('en') or _raw_fw.get('es')):
                _fw = {'en': _scrub_kid_links(str(_raw_fw.get('en') or '')), 'es': _scrub_kid_links(str(_raw_fw.get('es') or ''))}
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
                if _parts: STORIES['parts'] = _parts
                if _fw: STORIES['foreword'] = _fw
                _compact_S = {k: _compact_src(v) for k, v in SRC.items() if k in used}
    except Exception as _e:
        print(f'warning: skipping stories.json: {_e}', file=sys.stderr)

def _compile_research_status():
    """Compile privacy-sanitized per-person research status (RQ) from research_ledger.json."""
    rl_file = DATA / 'research_ledger.json'
    if not rl_file.exists():
        return {}
    try:
        rl = json.loads(rl_file.read_text(encoding='utf-8'))
    except Exception as _e:
        print(f'warning: skipping research_ledger.json: {_e}', file=sys.stderr)
        return {}
    if not isinstance(rl, dict):
        return {}

    def _fold(s):
        return re.sub(r'\s+', ' ', _fold_name(str(s or ''))).strip()

    # Collect living people's full names so we never leak living PII in any research summary
    living_names = set()
    for _pid, _nv in N.items():
        if _nv.get('lv') or _pid in _kid_ids:
            _rn = _fold(re.sub(r'\s*\([^)]*\)', '', _nv.get('dn') or _nv.get('n') or ''))
            if len(_rn) >= 7 and ' ' in _rn:
                living_names.add(_rn)

    def _clean_prose(txt, pid, max_len=1200):
        s = re.sub(r'\s+', ' ', str(txt or '')).strip()
        if not s or 'private_archive' in s.lower():
            return ''
        # Strip internal archive volume IDs, file paths, and raw scraper/network jargon for readable family-facing text
        s = re.sub(r'\(\s*(?:an_ua\d+[^)]*|DGS\s*\d+[^)]*|i=\d+[^)]*|Anubis\s+v[\d.]+[^)]*|not bypassed[^)]*)\s*\)', '', s, flags=re.I)
        s = re.sub(r'\b(?:an_ua\d+(?:–\d+)?|DGS\s*\d+|tools/\S+)\b', '', s)
        s = re.sub(r'\bnet::ERR_[A-Z0-9_]+\b', 'connection error', s)
        s = re.sub(r'\bHTTP\s+40[35]\s+bot\s+verification\b', 'automated-access block', s, flags=re.I)
        s = re.sub(r'\bPoW[- ]gated\b', 'gated by anti-bot check', s, flags=re.I)
        # Replace raw snake_case person IDs (e.g. maria_dolores_orta_rojas) with readable names
        def _rep_pid(m):
            tok = m.group(0)
            nv = N.get(tok)
            if nv and not nv.get('lv') and tok not in _kid_ids:
                return nv.get('dn') or nv.get('n') or tok
            return tok
        s = re.sub(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b', _rep_pid, s)
        s = re.sub(r'\(\s*\)', '', s)
        s = re.sub(r'\s+([,.;:])', r'\1', s)
        s = re.sub(r'([,;])\s*\1+', r'\1', s)
        s = re.sub(r'\s{2,}', ' ', s).strip(' ;,-')
        if len(s) > max_len:
            cut = s[:max_len].rsplit(' ', 1)[0].rstrip(' ,;:')
            s = cut + '…'
        # Unconditionally check all prose for living PII (emails, phones, ZIPs, streets, health, living dates/towns, private_archive)
        if '@' in s:
            return ''
        if check_living_pii_text(s, f'{pid}.research', RULES):
            return ''
        return s

    # Build lookup of ALL names (longest first) so living relatives like "Teófila María Orta" claim their span
    # and shorter deceased names like "María Orta" never false-match inside them.
    eligible = set()
    full_names = []
    short_counts = {}
    short_candidates = []
    for pid, nv in N.items():
        is_elig = pid not in _kid_ids and not nv.get('lv') and not nv.get('pub')
        if is_elig:
            eligible.add(pid)
        target_pid = pid if is_elig else None
        raw_src = nv.get('dn') or nv.get('n') or ''
        raw_n = re.sub(r'\s*\([^)]*\)', '', raw_src).strip()
        raw_maiden = re.sub(r'[()]', '', raw_src).strip()
        fn = _fold(raw_n)
        toks = fn.split()
        if len(fn) >= 7 and len(toks) >= 2:
            full_names.append((fn, target_pid))
        fm = _fold(raw_maiden)
        if fm and fm != fn and len(fm) >= 7 and ' ' in fm:
            full_names.append((fm, target_pid))
            mtoks = fm.split()
            if len(mtoks) >= 3:
                full_names.append((' '.join(mtoks[:-1]), target_pid))
        if is_elig and len(toks) >= 3:
            for alt in (f'{toks[0]} {toks[-1]}', f'{toks[1]} {toks[-1]}'):
                if len(alt) >= 9:
                    short_counts[alt] = short_counts.get(alt, 0) + 1
                    short_candidates.append((alt, pid))
    full_names.sort(key=lambda x: -len(x[0]))
    unique_shorts = [(a, pid) for a, pid in short_candidates if short_counts.get(a) == 1]
    unique_shorts.sort(key=lambda x: -len(x[0]))
    match_patterns = [(nm, pid, re.compile(r'(?<![a-z0-9])' + re.escape(nm) + r'(?![a-z0-9])')) for nm, pid in full_names + unique_shorts]

    _BLOCKED_STATUS_RE = re.compile(r'^(?:catalog_gap|blocked|offline|locked|paywall|unfilmed|refused|http_403|waf|fhc_restricted|partial_offline|absent_in_archive)(?:\b|_)', re.I)
    _PROG_STATUS_RE = re.compile(r'^(?:in_progress|partial(?!_offline)|open|candidate|lead|unfinished|not_found_first_pages|not searched|weak negative)(?:\b|_)', re.I)
    _EXH_STATUS_RE = re.compile(r'^(?:exhausted|closed|marriage_exhausted)(?:\b|_)', re.I)
    _BLOCKED_TEXT_RE = re.compile(
        r'\b(?:catalog[_ ]gap|unfilmed|not filmed|not digitized|non[- ]digitized|undigitized|filming gap|offline[- ]only|offline\b|in[- ]person|diocesan archive|archivo diocesano|comune\b|pec\b|courthouse|parish office|paywall|locked\b|archion\.de|turnstile|anubis|captcha|pow[- ]gated|fhc restricted|registro civil[^.;]{0,40}offline)\b',
        re.I,
    )
    _ACTIONABLE_NEXT_RE = re.compile(
        r'\b(?:check\s+(?:1[6-9]\d{2}|20\d{2}|fs\b|familysearch|processetti|morti|nati|matrimoni|letter|neighboring|parish|census|film|dgs)|try\s+neighboring|verify\s+\w|next:\s*(?:browse|check|search|verify|scan)|remaining\s+to\s+(?:zoom|read|check|scan)|open\s+window|follow[- ]up|remaining\s+open|next\s+lever|next\s+step|unproven\s+lead|queued|still\s+open|not\s+fully\s+read)\b',
        re.I,
    )
    _HARD_EXH_TEXT_RE = re.compile(
        r'\b(?:do not re-search|100%\s+online\s+exhaustion|proietta|foundling|unrecorded\s*\(n\.\s*n\.\)|exhausted\s+all\s+\d+|all\s+extant\s+online|online\s+(?:civil|bavarian|parish)[^.;]{0,30}exhausted|zero\s+parent\s+matches)\b',
        re.I,
    )
    _LIFE_ONLY_RE = re.compile(
        r'\b(?:burials?/deathplaces?|missing deathplace|find a grave|newspapers?|dailies|obituar(?:y|ies)|cronista|memory blogs?|house[- ]organs?|ministerial memorias?|local media exports?|placeholder icons?|street director(?:y|ies)|city director(?:y|ies)|gaceta oficial)\b',
        re.I,
    )
    _LINEAGE_SIGNAL_RE = re.compile(
        r'\b(?:parents?|padres|lineage|stato civile|civil registration|parish|parroquia|bautismos?|baptism|nati\b|morti\b|matrimoni|processetti|kirchenbuch|totenrodel|eherodel|taufrodel|vital|census)\b',
        re.I,
    )

    _PERMANENT_EXH_RE = re.compile(
        r'\b(?:do not re-search|proietta|foundling|unrecorded\s*\(n\.\s*n\.\)|exhausted_primary_brick_wall)\b',
        re.I,
    )

    def _classify_entry(st_low, archive, result, gap_next, has_unexp):
        blob = f"{archive} {result} {gap_next}"
        if _PERMANENT_EXH_RE.search(f"{st_low} {blob}"):
            return 'exh', True
        if _PROG_STATUS_RE.search(st_low) or has_unexp:
            return 'prog', False
        if _ACTIONABLE_NEXT_RE.search(gap_next) and not _BLOCKED_STATUS_RE.search(st_low):
            return 'prog', False
        if _BLOCKED_STATUS_RE.search(st_low) or _BLOCKED_TEXT_RE.search(blob):
            return 'blk', False
        if _EXH_STATUS_RE.search(st_low) or _HARD_EXH_TEXT_RE.search(blob):
            return 'exh', False
        return 'prog', False

    entries = []
    for e in (rl.get('exhausted_searches') or []):
        if isinstance(e, dict):
            st_low = str(e.get('status') or '').lower()
            arc = str(e.get('archive') or '')
            res = str(e.get('result') or '')
            gap = str(e.get('gap_or_next') or '')
            st_code, is_perm_exh = _classify_entry(st_low, arc, res, gap, bool(e.get('unexplored_channels')))
            entries.append((str(e.get('target') or ''), arc, res, gap, st_code, is_perm_exh))
    for e in (rl.get('negative_archives') or []):
        if isinstance(e, dict):
            st_low = str(e.get('status') or '').lower()
            if st_low.startswith('exhausted') or _EXH_STATUS_RE.search(st_low) or _BLOCKED_STATUS_RE.search(st_low) or _PROG_STATUS_RE.search(st_low):
                arc = str(e.get('archive') or '')
                gap = str(e.get('gap_or_next') or '')
                st_code, is_perm_exh = _classify_entry(st_low, arc, '', gap, bool(e.get('unexplored_channels')))
                entries.append((str(e.get('target') or ''), arc, '', gap, st_code, is_perm_exh))

    per_pid = {}
    for target, archive, result, gap_next, st_code, is_perm_exh in entries:
        ft = _fold(target)
        if not ft:
            continue
        scope_blob = f"{target} {archive}"
        is_life_only = bool(_LIFE_ONLY_RE.search(scope_blob) and not _LINEAGE_SIGNAL_RE.search(scope_blob))
        matched = set()
        for tok in re.findall(r'[A-Za-z0-9_-]{4,}', target):
            if tok in eligible:
                matched.add(tok)
        claimed_spans = []
        for nm, pid, pat in match_patterns:
            m = pat.search(ft)
            if not m:
                continue
            s0, s1 = m.span()
            if any(s0 >= c0 and s1 <= c1 for c0, c1 in claimed_spans):
                continue
            claimed_spans.append((s0, s1))
            if pid:
                matched.add(pid)
        for pid in matched:
            sum_txt = _clean_prose(archive + (f' — {result}' if result else ''), pid)
            nxt_txt = _clean_prose(gap_next, pid)
            if not sum_txt and not nxt_txt:
                continue
            per_pid.setdefault(pid, []).append({
                'sum': sum_txt,
                'next': nxt_txt,
                'life_only': is_life_only,
                'st': st_code,
                'perm_exh': is_perm_exh,
            })

    _ST_OVERRIDE = {
        'open': 'open', 'not_researched': 'open',
        'prog': 'prog', 'in_progress': 'prog',
        'blk': 'blk', 'blocked': 'blk',
        'exh': 'exh', 'exhausted': 'exh',
    }
    rq = {}
    for pid, items in per_pid.items():
        # Separate parent/lineage sweeps from burial/news/career/life-only sweeps
        lineage_items = [x for x in items if not x['life_only']]
        use = lineage_items if lineage_items else items
        has_missing_pa = len(N[pid].get('pa') or []) < 2
        # Only mark Axis A (missing-parent frontier) if there's an actual lineage/parent sweep
        ax = 'a' if (has_missing_pa and bool(lineage_items)) else 'b'
        latest = use[-1]
        cnt = len(use)
        best_sum = latest['sum'] or next((x['sum'] for x in reversed(use) if x['sum']), '')
        best_next = latest['next'] or next((x['next'] for x in reversed(use) if x['next']), '')
        if cnt > 1 and best_sum:
            best_sum = _clean_prose(f'{cnt} archive sweeps logged — latest: {best_sum}', pid, 1200)
        if any(x.get('perm_exh') for x in use):
            st_code = 'exh'
        elif latest.get('st') != 'blk' and _ACTIONABLE_NEXT_RE.search(best_next):
            st_code = 'prog'
        else:
            st_code = latest.get('st') or 'prog'
        rq_entry = {'st': st_code, 'ax': ax, 'sum': best_sum, 'next': best_next, 'cnt': cnt}
        if st_code == 'blk':
            rq_entry['blk'] = 1
        rq[pid] = rq_entry

    # Honor explicit optional people.json research_status overrides for eligible deceased profiles
    p_by_id = {p['id']: p for p in P if isinstance(p, dict) and p.get('id')}
    for pid in eligible:
        raw_ov = str(p_by_id.get(pid, {}).get('research_status') or '').strip().lower()
        ov = _ST_OVERRIDE.get(raw_ov)
        if not ov:
            continue
        if ov == 'open':
            if pid in rq and rq[pid].get('ax') == 'a':
                del rq[pid]
            continue
        has_missing_pa = len(N[pid].get('pa') or []) < 2
        cur = rq.get(pid) or {'ax': 'a' if has_missing_pa else 'b', 'sum': '', 'next': '', 'cnt': 0}
        cur['st'] = ov
        if ov == 'blk':
            cur['blk'] = 1
        else:
            cur.pop('blk', None)
        rq[pid] = cur
    return rq

RESEARCH_STATUS = _compile_research_status()

def _detect_media_kind(text, explicit=''):
    if explicit in ('photo', 'drawing', 'engraving', 'painting', 'postcard', 'doc', 'headstone'):
        return explicit
    s = (text or '').lower()
    if re.search(r'\b(engraving|grabado|etching|woodcut|lithograph|litograf[ií]a)\b', s):
        return 'engraving'
    if re.search(r'\b(pastel|painting|oil on|watercolor|pintura|acuarela)\b', s):
        return 'painting'
    if re.search(r'\b(drawing|sketch|illustration|dibujo|ilustraci[oó]n)\b', s):
        return 'drawing'
    if re.search(r'\b(postcard|photochrom|postal)\b', s):
        return 'postcard'
    return 'photo'

_COUNTRY_ES = {
    'Italy': 'Italia', 'United States': 'Estados Unidos', 'USA': 'Estados Unidos',
    'Switzerland': 'Suiza', 'Germany': 'Alemania', 'France': 'Francia',
    'Spain': 'España', 'Portugal': 'Portugal', 'Poland': 'Polonia',
    'United Kingdom': 'Reino Unido', 'England': 'Inglaterra', 'Scotland': 'Escocia', 'Wales': 'Gales', 'Ireland': 'Irlanda',
    'Netherlands': 'Países Bajos', 'Belgium': 'Bélgica', 'Austria': 'Austria',
    'Lebanon': 'Líbano', 'Syria': 'Siria', 'Venezuela': 'Venezuela', 'Canada': 'Canadá',
}
def _loc_place_es(pl):
    if not pl: return ''
    parts = [x.strip() for x in pl.split(',')]
    if parts and parts[-1] in _COUNTRY_ES:
        parts[-1] = _COUNTRY_ES[parts[-1]]
    return ', '.join(parts)

def _compile_place_media():
    pm = {}
    _pc_keys = sorted((RULES.get('place_context') or {}).keys(), key=len, reverse=True)
    # Build town -> full "Town, Region, Country" lookup from people's birthplaces/deathplaces
    _full_place_by_town = {}
    for _n in N.values():
        for _pf in (_n.get('bp') or '', _n.get('dp') or ''):
            if ',' not in _pf: continue
            _t0 = _pf.split(',')[0].strip().lower()
            if _t0 and (len(_pf) > len(_full_place_by_town.get(_t0, ''))):
                _full_place_by_town[_t0] = _pf
    def _ensure_country(pl):
        if not pl: return ''
        if ',' in pl:
            parts = [x.strip() for x in pl.split(',') if x.strip()]
            # If last part is a US state, append United States
            if parts and parts[-1] in US_ST:
                return pl + ', United States'
            return pl
        hit = _full_place_by_town.get(pl.strip().lower())
        if hit: return hit
        # Check place_context hint
        pc_en = ((RULES.get('place_context') or {}).get(pl) or {}).get('en', '')
        for co in _COUNTRY_ES:
            if co.lower() in pc_en.lower():
                return f'{pl}, {co}'
        return pl
    def _infer_place(text, hint=''):
        if hint:
            full_h = _ensure_country(hint)
            ll, pl = geo(full_h)
            if not ll: ll, pl = geo(hint)
            if ll: return ll, _ensure_country(full_h if ',' in full_h else (pl or hint))
        raw = (text or '').strip()
        low = raw.lower()
        for k in _pc_keys:
            if k.lower() in low:
                full_k = _ensure_country(k)
                ll, pl = geo(full_k)
                if not ll: ll, pl = geo(k)
                if ll: return ll, _ensure_country(full_k if ',' in full_k else (pl or k))
        cleaned = re.sub(r'\s*\([^)]*\)\s*$', '', raw)
        cleaned = re.sub(r',\s*(?:today|hoy|c\.\s*\d{4}.*|\d{4}.*|19th c\..*|18\d\ds|19\d\ds|in the \d{4}s.*)$', '', cleaned, flags=re.I).strip()
        segs = [s.strip() for s in cleaned.split(',') if s.strip()]
        for n_seg in (3, 2, 1):
            if len(segs) >= n_seg:
                cand = ', '.join(segs[-n_seg:])
                full_c = _ensure_country(cand)
                ll, pl = geo(full_c)
                if not ll: ll, pl = geo(cand)
                if ll: return ll, _ensure_country(full_c if ',' in full_c else (pl or cand))
        return None, ''

    def _reg(url, text, place_hint='', explicit_med='', place_es='', date_lbl=''):
        if not url or not _safe_local(url): return
        md = _detect_media_kind(text, explicit_med)
        ll, pl = _infer_place(text, place_hint)
        date_s = str(date_lbl or '').strip()
        if not ll and not explicit_med and not date_s and md == 'photo':
            return
        cur = pm.get(url, {})
        if ll and not cur.get('ll'):
            cur['ll'] = [round(ll[0], 4), round(ll[1], 4)]
            cur['p'] = _ensure_country(pl or place_hint)
            cur['pe'] = place_es or _loc_place_es(cur['p'])
        if md and (not cur.get('md') or explicit_med):
            cur['md'] = md
        if date_s and not cur.get('yr'):
            cur['yr'] = date_s
        if cur:
            pm[url] = cur

    # 1. place_context photos in site_rules.json
    for town, cfg in (RULES.get('place_context') or {}).items():
        ph = cfg.get('photo') if isinstance(cfg, dict) else None
        if isinstance(ph, dict) and ph.get('url'):
            cap_en = ph.get('caption', {}).get('en', '') if isinstance(ph.get('caption'), dict) else str(ph.get('caption') or '')
            _reg(ph['url'], cap_en, ph.get('place') or town, ph.get('medium', ''), ph.get('place_es', ''), ph.get('date', ''))

    # 2. stories.json scene blocks
    if STORIES and isinstance(STORIES, dict):
        for ch in STORIES.get('chapters') or []:
            for blk in ch.get('blocks') or []:
                if isinstance(blk, dict) and blk.get('type') == 'scene' and blk.get('url'):
                    cap_en = blk.get('caption', {}).get('en', '') if isinstance(blk.get('caption'), dict) else str(blk.get('caption') or '')
                    _reg(blk['url'], cap_en, blk.get('place', ''), blk.get('medium', ''), blk.get('place_es', ''), blk.get('date', ''))

    # 3. documents/external_manifest.json place photos / illustrations
    em_p = DATA / 'documents' / 'external_manifest.json'
    if em_p.exists():
        for it in json.loads(em_p.read_text(encoding='utf-8')):
            u = it.get('local_path', '')
            if not u: continue
            if u.startswith('documents/places/') or it.get('place') or it.get('medium'):
                _reg(u, it.get('title', ''), it.get('place', ''), it.get('medium', ''), it.get('place_es', ''), it.get('date') or it.get('year') or '')

    # 4. Headstone photos: automatically tag burial location from person's buried/deathplace
    _hs_re = re.compile(r'\b(headstone|gravestone)\b', re.I)
    for g in GALLERY:
        u = g.get('u', '')
        if not u or u in pm: continue
        is_hs = g.get('k') == 'headstone' or _hs_re.search(g.get('t', '') + ' ' + u)
        if not is_hs: continue
        # Collect candidate people (primary + any person holding this media)
        cands = []
        if g.get('i') and g['i'] in N: cands.append(g['i'])
        for pid, n in N.items():
            if pid not in cands and any(m.get('u') == u for m in n.get('med', [])):
                cands.append(pid)
        bur_pl, bur_ll = '', None
        for pid in cands:
            n = N[pid]
            if n.get('lv'): continue
            if n.get('bur'):
                bur_pl = n['bur']
                bur_ll = n.get('bll')
                if not bur_ll:
                    bur_ll, _ = geo(bur_pl)
                if not bur_ll:
                    # Strip cemetery/section/plot prefixes and retry geocoding the town/state
                    _bc = re.sub(r'\b(?:Sec\.|Section|Plot|Grave|Lot|Row|Site)\b.*$', '', bur_pl, flags=re.I).strip(' ,;—–-')
                    _segs = [s.strip() for s in _bc.split(',') if s.strip()]
                    for _k in (3, 2, 1):
                        if len(_segs) >= _k:
                            bur_ll, _ = geo(', '.join(_segs[-_k:]))
                            if bur_ll: break
                if bur_ll: break
            if not bur_pl and n.get('dp'):
                bur_pl = n['dp']
                bur_ll = n.get('dll')
                if not bur_ll:
                    bur_ll, _ = geo(bur_pl)
        if not bur_ll and 'calverton' in (bur_pl + ' ' + g.get('t', '') + ' ' + u).lower():
            bur_ll, _ = geo('Calverton, New York, United States')
            if not bur_pl or ',' not in bur_pl or 'new york' not in bur_pl.lower():
                bur_pl = 'Calverton National Cemetery, Calverton, New York, United States'
        if bur_ll and bur_pl:
            full_p = _ensure_country(bur_pl)
            pm[u] = {
                'll': [round(bur_ll[0], 4), round(bur_ll[1], 4)],
                'p': full_p,
                'pe': _loc_place_es(full_p),
                'md': 'headstone',
            }
    return pm

PLACE_MEDIA = _compile_place_media()

def _compile_place_ll():
    place_ll = {}
    def _reg_place(raw_pl, pre_ll=None, is_living=False):
        p_str = str(raw_pl or '').strip()
        if not p_str:
            return
        if is_living:
            p_str = state_only_place(safe_city(p_str))
            if not p_str:
                return
        if p_str in place_ll:
            return
        ll = pre_ll if (isinstance(pre_ll, (list, tuple)) and len(pre_ll) == 2) else None
        if not ll:
            ll, _ = geo(p_str)
            if not ll and ',' in p_str:
                segs = [s.strip() for s in p_str.split(',') if s.strip()]
                for start in range(1, len(segs)):
                    ll, _ = geo(', '.join(segs[start:]))
                    if ll:
                        break
        if ll:
            place_ll[p_str] = [round(float(ll[0]), 4), round(float(ll[1]), 4)]

    for pid, n in N.items():
        if n.get('u13') or pid in _kid_ids:
            continue
        is_lv = bool(n.get('lv'))
        _reg_place(n.get('bp'), n.get('ll'), is_living=is_lv)
        if n.get('pl') and n.get('ll'):
            _reg_place(n.get('pl'), n.get('ll'), is_living=is_lv)
        if not is_lv:
            _reg_place(n.get('dp'), n.get('dll'), is_living=False)
            _reg_place(n.get('bur'), n.get('bll'), is_living=False)
            for ev in (n.get('ev') or []):
                if isinstance(ev, (list, tuple)):
                    if len(ev) > 3 and ev[3]:
                        _reg_place(ev[3], ev[5] if len(ev) > 5 else None, is_living=False)
                    if len(ev) > 4 and ev[4]:
                        _reg_place(ev[4], ev[7] if len(ev) > 7 else None, is_living=False)
        for c in (n.get('cr') or []):
            if isinstance(c, dict) and c.get('place'):
                _reg_place(c['place'], None, is_living=is_lv)
        for e in (n.get('ed') or []):
            if isinstance(e, dict) and e.get('place'):
                _reg_place(e['place'], None, is_living=is_lv)
    for pm_v in PLACE_MEDIA.values():
        if isinstance(pm_v, dict) and pm_v.get('p') and pm_v.get('ll'):
            place_ll.setdefault(pm_v['p'], pm_v['ll'])
    return place_ll

PLACE_LL = _compile_place_ll()

MAP_OVERLAYS = []
for _ov in (RULES.get('map_overlays') or ()):
    if not isinstance(_ov, dict):
        continue
    _ovu = _safe_local_asset(_ov.get('url', ''))
    _ovb = _ov.get('bounds')
    if (
        _ovu
        and isinstance(_ovb, list)
        and len(_ovb) == 4
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in _ovb)
    ):
        _w, _s, _e, _n = [float(v) for v in _ovb]
        if -180 <= _w < _e <= 180 and -85 <= _s < _n <= 85:
            _ov_entry = {
                'id': str(_ov.get('id') or f'ov_{len(MAP_OVERLAYS) + 1}'),
                'title': _ov.get('title') if isinstance(_ov.get('title'), dict) else {'en': str(_ov.get('title') or 'Historical map')},
                'url': _ovu,
                'bounds': [_w, _s, _e, _n],
            }
            if _ov.get('year') is not None:
                _ov_entry['year'] = _ov['year']
            if isinstance(_ov.get('error_m'), (int, float)) and not isinstance(_ov.get('error_m'), bool):
                _ov_entry['error_m'] = int(round(_ov['error_m']))
            if _ov.get('credit'):
                _ov_entry['credit'] = str(_ov['credit'])
            if _ov.get('source') and str(_ov['source']).startswith(('http://', 'https://')):
                _ov_entry['source'] = str(_ov['source'])
            MAP_OVERLAYS.append(_ov_entry)

PETS = []
for _pet in PETS_RAW:
    if not isinstance(_pet, dict):
        continue
    _pid = str(_pet.get('id') or '').strip()
    _pname = str(_pet.get('name') or '').strip()
    if not _pid or not _pname:
        continue
    _owners = [str(oid) for oid in (_pet.get('owners') or []) if oid in N and not N[oid].get('u13')]
    _any_lv = any(N[oid].get('lv') for oid in _owners)
    _pl = str(_pet.get('place') or '').strip()
    if _pl and _any_lv:
        _pl = state_only_place(_pl)
    _sum = str(_pet.get('summary') or '').strip()
    _sum_es = str(_pet.get('summary_es') or '').strip()
    if _any_lv:
        if _sum: _sum = state_only_text(_sum)
        if _sum_es: _sum_es = state_only_text(_sum_es)
    _pnotes = [str(x).strip() for x in (_pet.get('notes') or []) if str(x).strip()]
    _pnotes_es = [str(x).strip() for x in (_pet.get('notes_es') or []) if str(x).strip()]
    if _any_lv:
        _pnotes = [state_only_text(x) for x in clean_site_notes(_pnotes)]
        _pnotes_es = [state_only_text(x) for x in clean_site_notes(_pnotes_es)]
    _img = str(_pet.get('photo') or '').strip()
    if _pet.get('shows_child') or not _safe_local(_img) or _img in CHILD_PHOTOS or not (DATA / _img).exists():
        _img = ''
    _med = []
    _seen_pm = set()
    for _ph in (_pet.get('photos') or []):
        if not isinstance(_ph, dict) or _ph.get('shows_child'):
            continue
        _fu = str(_ph.get('file') or '').strip()
        if not _safe_local(_fu) or _fu in CHILD_PHOTOS or _fu in _seen_pm or not (DATA / _fu).exists():
            continue
        _seen_pm.add(_fu)
        _item = {'u': _fu, 't': str(_ph.get('caption') or _pname).strip(), 'k': 'photo'}
        if _ph.get('caption_es'):
            _item['te'] = str(_ph['caption_es']).strip()
        if _ph.get('date'):
            _item['dt'] = str(_ph['date']).strip()
        _med.append(_item)
    if _img and not _med:
        _med.append({'u': _img, 't': _pname, 'k': 'photo'})
    _psrcs = [str(sk) for sk in (_pet.get('sources') or []) if sk in SRC]
    for _sk in _psrcs:
        used.add(_sk)
    _entry = {
        'id': _pid,
        'n': _pname,
        'sp': str(_pet.get('species') or 'other').strip().lower(),
        'ow': _owners,
    }
    if _pet.get('other_names'):
        _on = [str(x).strip() for x in _pet['other_names'] if str(x).strip()]
        if _on: _entry['on'] = _on
    if _pet.get('breed'): _entry['br'] = str(_pet['breed']).strip()
    if _pet.get('breed_es'): _entry['br_es'] = str(_pet['breed_es']).strip()
    if _pet.get('sex') in ('m', 'f'): _entry['x'] = _pet['sex']
    if _pet.get('color'): _entry['co'] = str(_pet['color']).strip()
    if _pet.get('color_es'): _entry['co_es'] = str(_pet['color_es']).strip()
    if _pet.get('born'): _entry['b'] = str(_pet['born']).strip()
    if _pet.get('adopted'): _entry['ad'] = str(_pet['adopted']).strip()
    if _pet.get('died'): _entry['d'] = str(_pet['died']).strip()
    if _pl: _entry['pl'] = _pl
    if isinstance(_pet.get('pedigree'), dict):
        _ped = {k: str(v).strip() for k, v in _pet['pedigree'].items() if k in ('sire', 'dam', 'registry', 'kennel') and str(v or '').strip()}
        if _ped: _entry['ped'] = _ped
    if _sum: _entry['sum'] = _sum
    if _sum_es: _entry['sum_es'] = _sum_es
    if _pet.get('traits'):
        _tr = [str(x).strip() for x in _pet['traits'] if str(x).strip()]
        if _tr: _entry['tr'] = _tr
    if _pet.get('traits_es'):
        _tre = [str(x).strip() for x in _pet['traits_es'] if str(x).strip()]
        if _tre: _entry['tr_es'] = _tre
    if _pnotes: _entry['no'] = _pnotes
    if _pnotes_es: _entry['no_es'] = _pnotes_es
    if _img: _entry['img'] = _img
    if _med: _entry['med'] = _med
    if _psrcs: _entry['s'] = _psrcs
    PETS.append(_entry)
if PETS:
    _compact_S = {k: _compact_src(v) for k, v in SRC.items() if k in used}

_payload = {'C': SITE_JS, 'P': PRIV, 'W': WELCOME, 'N': _compact_N, 'S': _compact_S, 'R': rings, 'B': admin1, 'G': GALLERY, 'TH': TH}
if LAUNCH: _payload['L'] = LAUNCH
if ANNOTATIONS: _payload['A'] = ANNOTATIONS
if STORIES: _payload['ST'] = STORIES
if RESEARCH_STATUS: _payload['RQ'] = RESEARCH_STATUS
if PLACE_MEDIA: _payload['PL'] = PLACE_MEDIA
if PLACE_LL: _payload['place_ll'] = PLACE_LL
if MAP_OVERLAYS: _payload['OV'] = MAP_OVERLAYS
if PETS: _payload['PE'] = PETS
data = _js_json(_payload)

def _load_web_template():
    web_dir = ENGINE_ROOT / 'web'
    css = (web_dir / 'styles.css').read_text(encoding='utf-8')
    body = (web_dir / 'body.html').read_text(encoding='utf-8')
    js_parts = [p.read_text(encoding='utf-8') for p in sorted((web_dir / 'js').glob('*.js'))]
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex,nofollow">\n'
        '<title>__TITLE__</title><style>\n'
        + css
        + '</style></head><body>\n'
        + body
        + '<script>\n'
        + ''.join(js_parts)
        + '</script></body></html>'
    )

H = _load_web_template()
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
        .replace('__HAS_ES__', 'true' if _es_on else 'false')
    )
    (OUT / 'login.html').write_text(_lt, encoding='utf-8')

api_dir = OUT / 'api'
if api_dir.exists():
    def _compact_api_node(v):
        out = {'n': v['n'], 'g': v['g']}
        for k in ('dn', 'ns', 'fn', 'ln', 'ps', 'ord'):
            if k in v:
                out[k] = v[k]
        is_u13 = bool(v.get('u13'))
        is_lv = bool(v.get('lv'))
        for k in ('lv', 'u13', 'b', 'd', 'bt', 'dt', 'bd', 'dd', 'bp', 'dp', 'pl', 'bur', 'pa', 'sp', 'sb', 'no', 'no_es', 'on', 'cr', 'ed', 'nw', 's', 'pub', 'ev', 'x', 'nn', 'hp', 'lt', 'bpn', 'dpn', 'burn'):
            val = v.get(k)
            if val:
                out[k] = val
        if not is_u13 and v.get('ll'):
            out['ll'] = [round(float(v['ll'][0]), 4), round(float(v['ll'][1]), 4)]
        if not is_u13 and not is_lv:
            for k in ('dll', 'bll'):
                val = v.get(k)
                if val:
                    out[k] = [round(float(val[0]), 4), round(float(val[1]), 4)]
        if v.get('img'): out['hasImg'] = 1
        mc = len(v.get('med', []))
        if mc: out['medCnt'] = mc
        return out
    api_n = {k: _compact_api_node(v) for k, v in N.items()}
    api_s = {k: _compact_src(v) for k, v in SRC.items() if k in used}
    api_tree_payload = {'N': api_n, 'S': api_s}
    if RESEARCH_STATUS:
        api_tree_payload['RQ'] = RESEARCH_STATUS
    if PLACE_LL:
        api_tree_payload['place_ll'] = PLACE_LL
    if PETS:
        api_tree_payload['PE'] = PETS
    (api_dir / '_tree_data.json').write_text(json.dumps(api_tree_payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # Emit 3 lean, privacy-scrubbed lazy corpora alongside _tree_data.json (gracefully {} if absent)
    _living_cutoff = int(RULES.get('living_cutoff_year', 1917))
    _hist_date_re = re.compile(
        r'\b(?:\d{1,2}\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)|'
        r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?)'
        r'(?:,?\s+(\d{4}))?\b',
        re.I,
    )
    _living_folded_names = set()
    for _pid, _nv in N.items():
        if _nv.get('lv') or _nv.get('u13') or _pid in _kid_ids:
            _rn = _fold_name(re.sub(r'\s*\([^)]*\)', '', _nv.get('dn') or _nv.get('n') or '')).strip()
            if len(_rn) >= 5 and ' ' in _rn:
                _living_folded_names.add(_rn)

    def _is_pii_unsafe(txt, label, allow_historical_dates=False):
        if not txt or not isinstance(txt, str):
            return False
        errs = check_living_pii_text(txt, label, RULES)
        if not errs:
            return False
        if not allow_historical_dates:
            return True
        ft = _fold_name(txt)
        if any(ln in ft for ln in _living_folded_names):
            return True
        for e in errs:
            if 'exact month/day date' in e:
                matches = list(_hist_date_re.finditer(txt))
                if not matches:
                    return True
                for m in matches:
                    y_str = m.group(1)
                    if not y_str or int(y_str) >= _living_cutoff:
                        return True
            else:
                return True
        return False

    def _clean_loc_val(val, label, allow_historical_dates=False):
        if isinstance(val, str):
            return '' if _is_pii_unsafe(val, label, allow_historical_dates) else val
        if isinstance(val, dict):
            out = {}
            for lk, lv in val.items():
                if isinstance(lv, str) and lv.strip() and not _is_pii_unsafe(lv, f'{label}.{lk}', allow_historical_dates):
                    out[lk] = lv
            return out or None
        if isinstance(val, list):
            out = [x for x in val if isinstance(x, str) and x.strip() and not _is_pii_unsafe(x, label, allow_historical_dates)]
            return out or None
        return None

    # 1. api/_annotations.json
    api_ann = {}
    for _u, _a in ANNOTATIONS.items():
        if _u in _ANN_EXCLUDED_FOR_API:
            continue
        _ppl = [pid for pid in (_a.get('people') or []) if pid in N and not N[pid].get('lv') and not N[pid].get('u13') and pid not in _kid_ids]
        _entry = {}
        for _k in ('title', 'date', 'archive', 'lang', 'summary', 'notes', 'transcription', 'translation'):
            if _a.get(_k):
                _cv = _clean_loc_val(_a[_k], f'ann.{_u}.{_k}', allow_historical_dates=True)
                if _cv:
                    _entry[_k] = _cv
        if _ppl:
            _entry['people'] = _ppl
        if isinstance(_a.get('callouts'), list):
            _cs = []
            for _c in _a['callouts']:
                if not isinstance(_c, dict):
                    continue
                _cp = _c.get('person')
                _c_raw_ppl = _c.get('people') if isinstance(_c.get('people'), list) else []
                if (_cp and (_cp in _kid_ids or (_cp in N and (N[_cp].get('lv') or N[_cp].get('u13'))))) or any(
                    pid in _kid_ids or (pid in N and (N[pid].get('lv') or N[pid].get('u13'))) for pid in _c_raw_ppl
                ):
                    continue
                _cc = {}
                _lbl = _clean_loc_val(_c.get('label'), f'ann.{_u}.callout.label', allow_historical_dates=True)
                if not _lbl:
                    continue
                _cc['label'] = _lbl
                _det = _clean_loc_val(_c.get('detail'), f'ann.{_u}.callout.detail', allow_historical_dates=True)
                if _det:
                    _cc['detail'] = _det
                if _cp and _cp in N:
                    _cc['person'] = _cp
                _c_ppl = [pid for pid in _c_raw_ppl if pid in N and not N[pid].get('lv') and not N[pid].get('u13') and pid not in _kid_ids]
                if _c_ppl:
                    _cc['people'] = _c_ppl
                if isinstance(_c.get('box'), list) and len(_c['box']) == 4:
                    _cc['box'] = _c['box']
                _cs.append(_cc)
            if _cs:
                _entry['callouts'] = _cs
        if _entry:
            api_ann[_u] = _entry
    (api_dir / '_annotations.json').write_text(json.dumps(api_ann, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # 2. api/_stories.json
    api_stories = {}
    if STORIES:
        _tl_clean = []
        for _ti in STORIES.get('timeline') or []:
            _tppl = [pid for pid in (_ti.get('people') or []) if pid in N and pid not in _kid_ids and not N[pid].get('u13')]
            _tt = _clean_loc_val(_ti.get('title'), 'stories.timeline.title', allow_historical_dates=True)
            _tb = _clean_loc_val(_ti.get('body'), 'stories.timeline.body', allow_historical_dates=True)
            if _tt or _tb:
                _titem = {'year': _ti.get('year'), 'chapter': _ti.get('chapter', '')}
                if _tt: _titem['title'] = _tt
                if _tb: _titem['body'] = _tb
                if _tppl: _titem['people'] = _tppl
                _tl_clean.append(_titem)
        _chs_clean = []
        for _ch in STORIES.get('chapters') or []:
            _en_parts, _es_parts = [], []
            for _b in _ch.get('blocks') or []:
                if _b.get('type') in ('p', 'quote'):
                    _en_t = _b.get('en') or ''
                    _es_t = _b.get('es') or ''
                    if _en_t and not _is_pii_unsafe(_en_t, f"stories.{_ch['id']}.en", allow_historical_dates=True):
                        _en_parts.append(_en_t)
                    if _es_t and not _is_pii_unsafe(_es_t, f"stories.{_ch['id']}.es", allow_historical_dates=True):
                        _es_parts.append(_es_t)
            _bp = _ch.get('branch_person')
            if _bp and (_bp in _kid_ids or (_bp in N and N[_bp].get('u13'))):
                _bp = None
            _ch_tl = [x for x in _tl_clean if x.get('chapter') == _ch['id']]
            _text_obj = {}
            if _en_parts: _text_obj['en'] = '\n\n'.join(_en_parts)
            if _es_parts: _text_obj['es'] = '\n\n'.join(_es_parts)
            _cobj = {
                'id': _ch['id'],
                'num': _ch.get('num'),
                'years': _ch.get('years', ''),
                'title': _clean_loc_val(_ch.get('title'), f"stories.{_ch['id']}.title", allow_historical_dates=True) or {},
                'subtitle': _clean_loc_val(_ch.get('subtitle'), f"stories.{_ch['id']}.subtitle", allow_historical_dates=True) or {},
                'branch_person': _bp,
                'tree_roles': {pid: r for pid, r in (_ch.get('tree_roles') or {}).items() if pid in N and pid not in _kid_ids and not N[pid].get('u13')},
                'text': _text_obj,
                'sources': [sid for sid in (_ch.get('sources') or []) if sid in api_s],
                'timeline': _ch_tl,
            }
            _chs_clean.append(_cobj)
        api_stories = {
            'title': _clean_loc_val(STORIES.get('title'), 'stories.title', allow_historical_dates=True) or {},
            'subtitle': _clean_loc_val(STORIES.get('subtitle'), 'stories.subtitle', allow_historical_dates=True) or {},
            'chapters': _chs_clean,
            'timeline': _tl_clean,
        }
    (api_dir / '_stories.json').write_text(json.dumps(api_stories, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    # 3. api/_research.json
    api_research = {}
    _rl_file = DATA / 'research_ledger.json'
    if _rl_file.exists():
        try:
            _rl_raw = json.loads(_rl_file.read_text(encoding='utf-8'))
        except Exception:
            _rl_raw = {}
        if isinstance(_rl_raw, dict):
            def _scrub_rl_str(txt, label, max_len=1200):
                s = re.sub(r'\s+', ' ', str(txt or '')).strip()
                if not s or 'private_archive' in s.lower() or '@' in s:
                    return ''
                s = re.sub(r'\(\s*(?:an_ua\d+[^)]*|DGS\s*\d+[^)]*|i=\d+[^)]*)\s*\)', '', s)
                s = re.sub(r'\b(?:an_ua\d+(?:–\d+)?|DGS\s*\d+|tools/\S+)\b', '', s)
                s = re.sub(r'\(\s*\)', '', s)
                s = re.sub(r'\s+([,.;:])', r'\1', s)
                s = re.sub(r'([,;])\s*\1+', r'\1', s)
                s = re.sub(r'\s{2,}', ' ', s).strip(' ;,-')
                if not s:
                    return ''
                if len(s) > max_len:
                    s = s[:max_len].rsplit(' ', 1)[0].rstrip(' ,;:') + '…'
                if check_living_pii_text(s, label, RULES):
                    return ''
                ft = _fold_name(s)
                if any(ln in ft for ln in _living_folded_names):
                    return ''
                return s

            _neg_list = []
            _api_blk_st_re = re.compile(r'^(?:catalog_gap|blocked|offline|locked|paywall|unfilmed|refused|http_403|waf|fhc_restricted|partial_offline|absent_in_archive)(?:\b|_)', re.I)
            _api_prog_st_re = re.compile(r'^(?:in_progress|partial(?!_offline)|open|candidate|lead|unfinished|not_found_first_pages|not searched|weak negative)(?:\b|_)', re.I)
            _api_blk_txt_re = re.compile(
                r'\b(?:catalog[_ ]gap|unfilmed|not filmed|not digitized|non[- ]digitized|undigitized|filming gap|offline[- ]only|offline\b|in[- ]person|diocesan archive|archivo diocesano|comune\b|pec\b|courthouse|parish office|paywall|locked\b|archion\.de|turnstile|anubis|captcha|pow[- ]gated|fhc restricted)\b',
                re.I,
            )
            _api_prog_txt_re = re.compile(
                r'\b(?:check\s+(?:1[6-9]\d{2}|20\d{2}|fs\b|familysearch|processetti|morti|nati|matrimoni|letter|neighboring|parish|census|film|dgs)|try\s+neighboring|verify\s+\w|remaining\s+to\s+(?:zoom|read|check|scan)|open\s+window|follow[- ]up|remaining\s+open|next\s+lever|next\s+step|unproven\s+lead|queued|still\s+open|not\s+fully\s+read)\b',
                re.I,
            )
            for _src_key in ('negative_archives', 'exhausted_searches'):
                for _item in (_rl_raw.get(_src_key) or []):
                    if not isinstance(_item, dict):
                        continue
                    _t = _scrub_rl_str(_item.get('target'), f'research.{_src_key}.target')
                    _a = _scrub_rl_str(_item.get('archive'), f'research.{_src_key}.archive')
                    _r = _scrub_rl_str(_item.get('result'), f'research.{_src_key}.result')
                    _g = _scrub_rl_str(_item.get('gap_or_next'), f'research.{_src_key}.gap')
                    _br = _scrub_rl_str(_item.get('branch'), f'research.{_src_key}.branch', 120)
                    _st = _scrub_rl_str(_item.get('status') or ('exhausted_negative' if _src_key == 'exhausted_searches' else ''), f'research.{_src_key}.status', 80).lower()
                    if not (_t or _a or _r or _g):
                        continue
                    if _api_prog_st_re.search(_st) or bool(_item.get('unexplored_channels')) or (_api_prog_txt_re.search(_g) and not _api_blk_st_re.search(_st)):
                        _bkt = 'in_progress'
                    elif _api_blk_st_re.search(_st) or _api_blk_txt_re.search(f'{_a} {_r} {_g}'):
                        _bkt = 'blocked'
                    else:
                        _bkt = 'exhausted'
                    _row = {'category': _src_key, 'bucket': _bkt}
                    if _br: _row['branch'] = _br
                    if _st: _row['status'] = _st
                    if _t: _row['target'] = _t
                    if _a: _row['archive'] = _a
                    if _r: _row['result'] = _r
                    if _g: _row['gap_or_next'] = _g
                    _neg_list.append(_row)

            _ruled_out = []
            for _item in (_rl_raw.get('ruled_out') or []):
                if isinstance(_item, str):
                    _cs = _scrub_rl_str(_item, 'research.ruled_out')
                    if _cs: _ruled_out.append({'summary': _cs})
                elif isinstance(_item, dict):
                    _clean_ro = {}
                    for _k, _v in _item.items():
                        if isinstance(_v, str):
                            _cv = _scrub_rl_str(_v, f'research.ruled_out.{_k}')
                            if _cv: _clean_ro[_k] = _cv
                        elif isinstance(_v, list):
                            _cl = [_scrub_rl_str(x, f'research.ruled_out.{_k}') for x in _v if isinstance(x, str)]
                            _cl = [x for x in _cl if x]
                            if _cl: _clean_ro[_k] = _cl
                    if _clean_ro:
                        _ruled_out.append(_clean_ro)

            _spell_vars = []
            _raw_sv = _rl_raw.get('spelling_variants')
            if isinstance(_raw_sv, dict):
                for _k, _v in _raw_sv.items():
                    _ck = _scrub_rl_str(_k, 'research.spelling.key', 120)
                    if not _ck:
                        continue
                    if isinstance(_v, list):
                        _vals = [_scrub_rl_str(x, 'research.spelling.val', 120) for x in _v if isinstance(x, str)]
                        _vals = [x for x in _vals if x]
                        if _vals: _spell_vars.append({'canonical': _ck, 'variants': _vals})
                    elif isinstance(_v, str):
                        _cv = _scrub_rl_str(_v, 'research.spelling.val')
                        if _cv: _spell_vars.append({'canonical': _ck, 'notes': _cv})
            elif isinstance(_raw_sv, list):
                for _item in _raw_sv:
                    if isinstance(_item, dict):
                        _clean_sv = {}
                        for _k, _v in _item.items():
                            if isinstance(_v, str):
                                _cv = _scrub_rl_str(_v, f'research.spelling.{_k}')
                                if _cv: _clean_sv[_k] = _cv
                            elif isinstance(_v, list):
                                _cl = [_scrub_rl_str(x, f'research.spelling.{_k}', 120) for x in _v if isinstance(x, str)]
                                _cl = [x for x in _cl if x]
                                if _cl: _clean_sv[_k] = _cl
                        if _clean_sv: _spell_vars.append(_clean_sv)

            api_research = {
                'rq': RESEARCH_STATUS,
                'negative_archives': _neg_list,
                'ruled_out': _ruled_out,
                'spelling_variants': _spell_vars,
            }
    (api_dir / '_research.json').write_text(json.dumps(api_research, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    api_cfg = {
        'languages': _langs,
        'ask_name': _ask_name,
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
