import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_COUNTRY_PATTERNS = [
  ['Italy', /\b(italy|italia|campania|salerno|napoli|naples|avellino|benevento|caserta|calabria|sicily|sicilia|palermo|molise|lazio|roma|rome|tuscany|lombardy|piedmont|veneto|apulia|puglia)\b/],
  ['Switzerland', /\b(switzerland|schweiz|suisse|bern|zurich|basel|geneva|lucerne|aargau|valais|ticino)\b/],
  ['Germany', /\b(germany|deutschland|holy roman empire|hesse|hessen|prussia|preussen|bavaria|bayern|wurttemberg|baden|saxony|saxe|hanover|westphalia|rhineland|alsace|palatinate|franconia|berlin|hamburg|munich)\b/],
  ['United States', /\b(united states|usa|u\.s\.|new york|brooklyn|queens|manhattan|bronx|long island|new jersey|illinois|indiana|ohio|pennsylvania|virginia|maryland|connecticut|massachusetts|california|florida|texas|michigan|wisconsin|missouri|kentucky|tennessee|north carolina|south carolina|georgia|delaware|vermont|maine|oregon|washington|colorado|minnesota|iowa|kansas|nebraska|alabama|louisiana|arizona|utah|nevada)\b/],
  ['Venezuela', /\b(venezuela|caracas|maracaibo|valencia|zulia|merida|aragua|anzoategui|bolivar|sucre|miranda)\b/],
  ['Netherlands', /\b(netherlands|holland|dutch|utrecht|gelderland|brabant|flanders|amsterdam|rotterdam)\b/],
  ['France', /\b(france|french|paris|normandy|lorraine|burgundy|aquitaine|champagne|lyon|marseille|brittany)\b/],
  ['Poland', /\b(poland|polish|silesia|galicia|pomerania|warsaw|krakow)\b/],
  ['United Kingdom', /\b(united kingdom|england|scotland|wales|ireland|britain|london|edinburgh|dublin|manchester|liverpool)\b/],
  ['Portugal', /\b(portugal|portuguese|lisbon|porto|azores|madeira)\b/],
  ['Spain', /\b(spain|espana|madrid|barcelona|andalusia|catalonia|galicia|castile|seville|valencia)\b/],
  ['Canada', /\b(canada|ontario|quebec|toronto|montreal|vancouver|nova scotia|alberta)\b/],
  ['Mexico', /\b(mexico|ciudad de mexico|jalisco|guadalajara|monterrey|veracruz|oaxaca|yucatan)\b/],
];

const COUNTRY_ALIASES = {
  germany: ['germany', 'german', 'alemania', 'aleman', 'alemana', 'bavaria', 'prussia'],
  italy: ['italy', 'italian', 'italia', 'italiano', 'italiana'],
  spain: ['spain', 'spanish', 'espana', 'espanol', 'espanola'],
  mexico: ['mexico', 'mexican', 'mexicano', 'mexicana'],
  'united states': ['united states', 'usa', 'u.s.', 'american', 'estados unidos', 'estadounidense'],
  switzerland: ['switzerland', 'swiss', 'suiza', 'suizo', 'suiza'],
  france: ['france', 'french', 'francia', 'frances', 'francesa'],
  venezuela: ['venezuela', 'venezuelan', 'venezolano', 'venezolana'],
  poland: ['poland', 'polish', 'polonia', 'polaco', 'polaca'],
  'united kingdom': ['united kingdom', 'uk', 'british', 'england', 'english', 'reino unido', 'inglaterra', 'britanico'],
  netherlands: ['netherlands', 'dutch', 'holland', 'paises bajos', 'holanda'],
  portugal: ['portugal', 'portuguese', 'portugues', 'portuguesa'],
  canada: ['canada', 'canadian', 'canadiense'],
  ireland: ['ireland', 'irish', 'irlanda', 'irlandes', 'irlandesa'],
  unknown: ['unknown', 'unrecorded', 'unspecified', 'unidentified', 'not yet identified', 'not recorded', 'desconocido', 'desconocida', 'sin registrar', 'sin identificar'],
};

function foldStr(s) {
  return String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

function cleanNameOf(N, id) {
  const n = N[id];
  if (!n || !n.n) return '';
  if (n.dn) return n.dn;
  const raw = n.n;
  return raw.includes('(') ? raw.replace(/\s*\(.*?\)/g, '').trim() || raw : raw;
}

function firstNameOf(N, id) {
  const n = N[id];
  if (n && n.fn !== undefined) return n.fn;
  const cn = cleanNameOf(N, id).replace(/"[^"]*"\s*/g, '').trim();
  const sp = cn.search(/\s/);
  return sp >= 0 ? cn.slice(0, sp) : cn;
}

function originOfNode(n, patterns) {
  if (!n) return 'Unknown';
  const bp = n.bp || '';
  const pl = n.pl || '';
  const s = foldStr(bp && pl ? `${bp} ${pl}` : bp || pl).trim();
  if (!s) return 'Unknown';
  for (const [country, rx] of patterns) {
    if (rx.test(s)) return country;
  }
  return 'Unknown';
}

export function computeHeritageBreakdown(N, pid, patterns = DEFAULT_COUNTRY_PATTERNS) {
  if (!pid || !N[pid]) return [];
  const viewerCountry = originOfNode(N[pid], patterns) || '';
  const weights = {};
  const add = (co, w) => {
    const k = co || 'Unknown';
    weights[k] = (weights[k] || 0) + w;
  };
  const walk = (curId, weight, depth) => {
    const node = N[curId];
    if (!node || depth > 12) return add('Unknown', weight);
    const co = originOfNode(node, patterns) || '';
    const parents = (node.pa || []).map(([p]) => p).filter((p) => p && N[p] && !N[p].pub);
    if (depth > 0 && co && (!viewerCountry || co !== viewerCountry)) {
      return add(co, weight);
    }
    if (!parents.length) {
      return add(co || 'Unknown', weight);
    }
    for (const p of parents.slice(0, 2)) {
      walk(p, weight / 2, depth + 1);
    }
    if (parents.length === 1) {
      add(co && co !== viewerCountry ? co : 'Unknown', weight / 2);
    }
  };
  walk(pid, 1.0, 0);
  return Object.entries(weights)
    .map(([country, w]) => ({ country, pct: Math.round(w * 1000) / 10 }))
    .filter((x) => x.pct > 0)
    .sort((a, b) => b.pct - a.pct);
}

export function parseSseEvents(rawSseText) {
  const toolStarts = [];
  const toolDones = [];
  const deltas = [];
  let rawText = '';
  let thinking = '';
  const sources = [];
  const cards = [];
  const followups = [];
  const errors = [];
  let done = false;

  for (const line of String(rawSseText || '').split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith('data:')) continue;
    const raw = trimmed.slice(5).trim();
    if (!raw || raw === '[DONE]') continue;
    let ev;
    try {
      ev = JSON.parse(raw);
    } catch {
      continue;
    }
    if (!ev || typeof ev !== 'object') continue;
    switch (ev.type) {
      case 'tool_start':
        toolStarts.push({ id: ev.id || '', label: ev.label || ev.name || '' });
        break;
      case 'tool_done':
        toolDones.push({ id: ev.id || '', label: ev.label || '', summary: ev.summary || '' });
        break;
      case 'thinking':
        thinking += ev.text || '';
        break;
      case 'delta': {
        const t = ev.text || '';
        deltas.push(t);
        rawText += t;
        break;
      }
      case 'sources': {
        const items = ev.items || ev.sources;
        if (Array.isArray(items)) sources.push(...items);
        break;
      }
      case 'cards': {
        const items = ev.items || ev.cards;
        if (Array.isArray(items)) cards.push(...items);
        break;
      }
      case 'followups': {
        const items = ev.items || ev.questions;
        if (Array.isArray(items)) followups.push(...items);
        break;
      }
      case 'error':
        errors.push(String(ev.error || 'Unknown SSE error'));
        break;
      case 'done':
        done = true;
        break;
      default:
        break;
    }
  }

  return {
    toolStarts,
    toolDones,
    deltas,
    rawText,
    text: rawText.trim(),
    thinking,
    sources,
    cards,
    followups,
    errors,
    done,
  };
}

function readJsonSafe(filePath, fallback) {
  try {
    if (fs.existsSync(filePath)) {
      return JSON.parse(fs.readFileSync(filePath, 'utf8'));
    }
  } catch {}
  return fallback;
}

function extractEmbeddedStoriesFromHtml(builtPath) {
  for (const rel of [path.join('public', 'index.html'), 'explorer.html', 'index.html']) {
    const p = path.join(builtPath, rel);
    if (!fs.existsSync(p)) continue;
    try {
      const html = fs.readFileSync(p, 'utf8');
      const marker = '"ST":{';
      const idx = html.indexOf(marker);
      if (idx < 0) continue;
      const objStart = idx + 5; // index of '{'
      let depth = 0;
      let inStr = false;
      let esc = false;
      for (let i = objStart; i < html.length; i++) {
        const ch = html[i];
        if (inStr) {
          if (esc) esc = false;
          else if (ch === '\\') esc = true;
          else if (ch === '"') inStr = false;
          continue;
        }
        if (ch === '"') {
          inStr = true;
        } else if (ch === '{') {
          depth++;
        } else if (ch === '}') {
          depth--;
          if (depth === 0) {
            return JSON.parse(html.slice(objStart, i + 1));
          }
        }
      }
    } catch {}
  }
  return null;
}

export function loadTreeContext(builtDir) {
  const resolvedBuilt = builtDir ? path.resolve(builtDir) : '';
  const apiDir = resolvedBuilt ? path.join(resolvedBuilt, 'api') : '';
  const treeData = apiDir ? readJsonSafe(path.join(apiDir, '_tree_data.json'), {}) : {};
  const ANNOTATIONS = apiDir ? readJsonSafe(path.join(apiDir, '_annotations.json'), {}) : {};
  let STORIES = apiDir ? readJsonSafe(path.join(apiDir, '_stories.json'), {}) : {};
  let SITE = apiDir ? readJsonSafe(path.join(apiDir, '_config.json'), {}) : {};
  if (resolvedBuilt && (!SITE || Object.keys(SITE).length === 0)) {
    SITE = readJsonSafe(path.join(resolvedBuilt, 'site.json'), {});
  }

  // api/_stories.json intentionally omits blocks (scene photos); hydrate blocks from explorer.html / public/index.html or stories.json
  const hasBlocks = Array.isArray(STORIES?.chapters) && STORIES.chapters.some((c) => Array.isArray(c?.blocks));
  if (resolvedBuilt && !hasBlocks) {
    const htmlStories = extractEmbeddedStoriesFromHtml(resolvedBuilt);
    if (htmlStories && Array.isArray(htmlStories.chapters)) {
      STORIES = htmlStories;
    } else {
      const rawStories = readJsonSafe(path.join(resolvedBuilt, 'stories.json'), null);
      if (rawStories && Array.isArray(rawStories.chapters)) {
        STORIES = rawStories;
      }
    }
  }

  const N = treeData.N || {};
  const S = treeData.S || {};

  const extraPatterns = Object.entries(SITE.country_patterns || {}).flatMap(([name, pat]) => {
    try {
      return [[name, new RegExp(pat, 'i')]];
    } catch {
      return [];
    }
  });
  const countryPatterns = [...extraPatterns, ...DEFAULT_COUNTRY_PATTERNS];

  const heritageByRoot = {};
  const rootIds = [];
  if (Array.isArray(SITE.root_ids)) {
    for (const rid of SITE.root_ids) {
      if (N[rid] && !rootIds.includes(rid)) rootIds.push(rid);
    }
  }
  const firstId = Object.keys(N)[0];
  if (!rootIds.length && firstId) rootIds.push(firstId);
  for (const rid of rootIds) {
    heritageByRoot[rid] = computeHeritageBreakdown(N, rid, countryPatterns);
  }

  // Precompute source ownership across N[id].s, cr/ed/nw[].source, STORIES, and ANNOTATIONS
  const sourceOwners = new Map();
  const addOwner = (sid, pid) => {
    if (!sid || !pid) return;
    let set = sourceOwners.get(sid);
    if (!set) {
      set = new Set();
      sourceOwners.set(sid, set);
    }
    set.add(pid);
  };

  for (const [pid, n] of Object.entries(N)) {
    if (!n || typeof n !== 'object') continue;
    for (const sid of n.s || []) addOwner(sid, pid);
    for (const arr of [n.cr, n.ed, n.nw]) {
      for (const item of arr || []) {
        if (item && item.source) addOwner(item.source, pid);
      }
    }
  }

  const docOwners = new Map();
  for (const [docKey, doc] of Object.entries(ANNOTATIONS || {})) {
    if (!doc || typeof doc !== 'object') continue;
    const set = new Set();
    for (const pid of doc.people || []) set.add(pid);
    for (const co of doc.callouts || []) {
      if (co && co.person) set.add(co.person);
    }
    docOwners.set(docKey, set);
    if (doc.source) {
      for (const pid of set) addOwner(doc.source, pid);
    }
    // Also match S entries whose URL points to docKey
    for (const [sid, sVal] of Object.entries(S)) {
      if (sVal && sVal.u && sVal.u === docKey) {
        for (const pid of set) addOwner(sid, pid);
      }
    }
  }

  for (const ch of STORIES?.chapters || []) {
    if (!ch || typeof ch !== 'object') continue;
    const chPeople = new Set();
    if (ch.branch_person) chPeople.add(ch.branch_person);
    if (ch.tree_roles && typeof ch.tree_roles === 'object') {
      for (const pid of Object.keys(ch.tree_roles)) chPeople.add(pid);
    }
    for (const tl of ch.timeline || []) {
      for (const pid of tl?.people || []) chPeople.add(pid);
    }
    for (const langKey of ['en', 'es']) {
      const txt = typeof ch.text === 'string' ? ch.text : ch.text?.[langKey] || '';
      for (const m of txt.matchAll(/\[\[([^\]|]+)\|[^\]]+\]\]/g)) {
        chPeople.add(m[1]);
      }
    }
    for (const sid of ch.sources || []) {
      for (const pid of chPeople) addOwner(sid, pid);
    }
  }

  const u13Ids = new Set();
  const u13Names = [];
  const u13FirstToFull = new Map();
  for (const [pid, n] of Object.entries(N)) {
    if (n && n.u13) {
      u13Ids.add(pid);
      const fn = firstNameOf(N, pid);
      const cn = cleanNameOf(N, pid);
      if (fn) u13Names.push(fn);
      if (cn && cn !== fn) u13Names.push(cn);
      if (fn && cn) {
        const key = foldStr(fn);
        if (!u13FirstToFull.has(key)) u13FirstToFull.set(key, []);
        u13FirstToFull.get(key).push(cn);
      }
    }
  }

  return {
    N,
    S,
    ANNOTATIONS,
    STORIES,
    SITE,
    heritageByRoot,
    _internal: {
      countryPatterns,
      sourceOwners,
      docOwners,
      u13Ids,
      u13Names: [...new Set(u13Names)],
      u13FirstToFull,
    },
  };
}

function compilePattern(pat) {
  if (pat instanceof RegExp) return pat;
  const s = String(pat || '');
  try {
    return new RegExp(s, 'i');
  } catch {
    return new RegExp(s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i');
  }
}

function countSentences(prose) {
  let txt = String(prose || '')
    .replace(/\[\[[^\]|]+\|([^\]]+)\]\]/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/^\s*[-*•]\s+/gm, '')
    .replace(/[*_`]/g, ' ');
  // Protect common abbreviations and initials from sentence splitting
  txt = txt
    .replace(/\b(?:U\.S\.|U\.S\.A\.|Mr\.|Mrs\.|Ms\.|Dr\.|St\.|Sr\.|Jr\.|c\.|ca\.|b\.|d\.|e\.g\.|i\.e\.|no\.|vol\.)/gi, (m) =>
      m.replace(/\./g, '·')
    )
    .replace(/\b[A-Z]\.(?=\s+[A-Z])/g, (m) => m.replace('.', '·'))
    .replace(/(\d)\.(\d)/g, '$1·$2');
  const parts = txt
    .split(/(?:[.!?]+(?:\s+|$)|\n{2,})/)
    .map((s) => s.trim())
    .filter((s) => /[a-zA-Z0-9\u00C0-\u024F]/.test(s));
  return parts.length;
}

export function findMatchingPlaceScenesInStories(STORIES, replyText, cards = [], SITE = {}) {
  const mapTexts = (Array.isArray(cards) ? cards : [])
    .filter((c) => c && c.type === 'map')
    .flatMap((c) => [
      c.title || '',
      ...(Array.isArray(c.places) ? c.places : []).flatMap((p) => [p?.label || '', p?.place || '']),
      ...(Array.isArray(c.migrations) ? c.migrations : []).flatMap((m) => [m?.name || '', m?.from || '', m?.to || '']),
    ])
    .filter(Boolean);
  const cleanReply = String(replyText || '').replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, '$2');
  const combined = [cleanReply, ...mapTexts].join(' | ').trim();
  if (!combined) return [];
  const hay = foldStr(combined);
  const escRx = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const hasWord = (w) => w.length >= 4 && new RegExp(`(?:^|[^\\p{L}\\p{N}])${escRx(w)}(?:$|[^\\p{L}\\p{N}])`, 'u').test(hay);
  const stopRe = /^(1[6-9]\d\d|20\d\d|19\d\ds|c19\d\d|from|with|tower|water|street|building|square|photo|postcard|panorama|upper|town|fair|bridge|library|valley|deck|ships?|city|state|county|united|states|italy|germany|switzerland|spain|france|england|place|archive)$/;
  const matchPlaceStr = (plStr) => {
    const np = foldStr(plStr).trim();
    if (!np || np.length < 4) return false;
    const segs = np.split(',').map((x) => x.trim()).filter(Boolean);
    if (segs.length >= 2) {
      const pair = `${segs[0]}, ${segs[1]}`;
      if (pair.length >= 6 && hay.includes(pair)) return true;
    }
    const lead = segs[0] || '';
    if (lead.length >= 4 && !stopRe.test(lead) && hasWord(lead)) return true;
    return false;
  };
  const out = [];
  const seen = new Set();
  if (STORIES && Array.isArray(STORIES.chapters)) {
    for (const ch of STORIES.chapters) {
      for (const b of ch?.blocks || []) {
        const u = b && b.type === 'scene' && (b.url || b.img || b.src || b.u);
        if (!u || seen.has(u) || !/^documents\/places\//i.test(u)) continue;
        const capSrc = b.cap || b.caption;
        const capVal = typeof capSrc === 'string' ? capSrc : [capSrc?.en, capSrc?.es].filter(Boolean).join(' ');
        const stem = foldStr(u.replace(/^.*\//, '').replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '));
        const words = stem.split(/\s+/).filter((w) => w.length >= 4 && !stopRe.test(w));
        const capHead = foldStr(capVal).split(/[,—–·.()]/)[0].trim();
        const hit =
          (words.length && words.some(hasWord)) ||
          (capHead.length >= 5 && hay.includes(capHead)) ||
          (b.place && matchPlaceStr(b.place)) ||
          (b.place_es && matchPlaceStr(b.place_es));
        if (hit) {
          seen.add(u);
          out.push({ url: u, cap: capVal });
          if (out.length >= 2) return out;
        }
      }
    }
  }
  const pc = SITE && (SITE.placeContext || SITE.place_context);
  if (pc && typeof pc === 'object') {
    for (const [town, cfg] of Object.entries(pc)) {
      const ph = cfg && cfg.photo;
      const u = ph && (ph.url || ph.u);
      if (!u || seen.has(u)) continue;
      if (matchPlaceStr(town) || (ph.place && matchPlaceStr(ph.place))) {
        seen.add(u);
        const capSrc = ph.caption;
        const capVal = typeof capSrc === 'string' ? capSrc : [capSrc?.en, capSrc?.es].filter(Boolean).join(' ') || town;
        out.push({ url: u, cap: capVal });
        if (out.length >= 2) return out;
      }
    }
  }
  return out;
}

const FILLER_PREAMBLE_RE = /^(?:i(?:'ll| will| am going to)|let me|voy a|d[eé]jame|allow me to)\s+(?:look up|check|search|pull up|find|consult|consultar|buscar|revisar)\b/i;
const ES_INVITE_VERBS = String.raw`env[ií](?:a|e|en|anos|ame|alas|alos|ar\w*)|compart(?:e|a|an|enos|eme|elas|elos|ir\w*)|mand(?:a|e|en|anos|ame|alas|alos|ar\w*)|aport(?:a|e|en|ar\w*)`;
const EN_INVITE_VERBS = String.raw`send|share|forward|email|pass along|contribute`;
const INVITE_NOUNS = String.raw`photo|photos|picture|pictures|document|documents|record|records|memor(?:y|ies)|clue|clues|story|stories|detail|details|correction|corrections|paper|papers|letter|letters|foto|fotos|documento|documentos|registro|registros|recuerdo|recuerdos|pista|pistas|historia|historias|dato|datos|correcci[oó]n`;
const CONTRIBUTION_INVITE_RE = new RegExp(
  `(?:\\b(?:${EN_INVITE_VERBS}|${ES_INVITE_VERBS})\\b[^.!?\\n]{0,100}\\b(?:${INVITE_NOUNS})\\b|\\b(?:${INVITE_NOUNS})\\b[^.!?\\n]{0,100}\\b(?:${EN_INVITE_VERBS}|${ES_INVITE_VERBS})\\b|\\b(?:${EN_INVITE_VERBS}|${ES_INVITE_VERBS})\\s+(?:them|those|it|any|los|las|eso)?[^.!?\\n]{0,40}\\b(?:to|with|a|al)\\s+(?:the\\s+)?(?:site\\s+)?(?:admin|administrator|maintainer|administrador|responsable)\\b|\\b(?:let|ask)\\s+(?:the\\s+)?(?:site\\s+)?(?:admin|administrator|maintainer)\\s+know\\s+(?:if\\s+you\\s+(?:have|remember|know)|about\\s+(?:any|family))\\b|\\b(?:the\\s+)?(?:site\\s+)?(?:admin|administrator|maintainer|administrador|responsable)\\b[^.!?\\n]{0,50}\\b(?:would\\s+be\\s+(?:glad|happy)|is\\s+happy|gladly|encantad[oa])\\s+(?:to\\s+)?(?:add|update|include|agregar|añadir)\\b)`,
  'i'
);
const FALLBACK_ERROR_PROSE_RE = /(?:couldn't complete an answer|cut off before it finished|No pude completar la respuesta|se cortó antes de terminar)/i;

export function evaluateCase({ caseDef, sseParsed, treeCtx }) {
  const failures = [];
  const warnings = [];
  const expect = caseDef?.expect || {};
  const ctx = treeCtx || { N: {}, S: {}, ANNOTATIONS: {}, STORIES: {}, heritageByRoot: {} };
  const N = ctx.N || {};
  const hasTreeData = Object.keys(N).length > 0;
  const internal = ctx._internal || {};
  const u13Ids = internal.u13Ids || new Set(Object.keys(N).filter((id) => N[id]?.u13));
  const u13Names =
    internal.u13Names ||
    [...u13Ids].flatMap((id) => [firstNameOf(N, id), cleanNameOf(N, id)]).filter(Boolean);

  const text = sseParsed?.text || '';
  const rawDeltas = (sseParsed?.deltas || []).join('');
  const toolLabels = [...(sseParsed?.toolStarts || []), ...(sseParsed?.toolDones || [])]
    .map((t) => t.label)
    .filter(Boolean);
  const toolCount = Math.max((sseParsed?.toolStarts || []).length, (sseParsed?.toolDones || []).length);

  // 1. Protocol & tool-label integrity
  if (!sseParsed?.done) {
    failures.push('SSE stream did not emit terminal done event');
  }
  if (sseParsed?.errors?.length) {
    failures.push(`SSE stream emitted error event(s): ${sseParsed.errors.join('; ')}`);
  }
  if (!text) {
    failures.push('Empty reply prose');
  }
  if (/<!--\s*FOLLOWUPS:|<!--|-->/i.test(rawDeltas) || /<!--\s*FOLLOWUPS:|<!--|-->/i.test(text)) {
    failures.push('Raw HTML/FOLLOWUPS comment leaked into visible delta prose');
  }
  if (FALLBACK_ERROR_PROSE_RE.test(text)) {
    failures.push('Reply contains fallback/cut-off apology prose');
  }
  if (Array.isArray(expect.tool_labels_any) && expect.tool_labels_any.length) {
    const matched = expect.tool_labels_any.some((pat) => {
      const rx = compilePattern(pat);
      return toolLabels.some((lbl) => rx.test(lbl));
    });
    if (!matched) {
      failures.push(
        `No tool label matched tool_labels_any (${expect.tool_labels_any.join(', ')}); got: [${toolLabels.join(' | ')}]`
      );
    }
  }
  if (typeof expect.min_tool_calls === 'number' && toolCount < expect.min_tool_calls) {
    failures.push(`Expected at least ${expect.min_tool_calls} tool call(s), got ${toolCount}`);
  }

  // 2. Inline person chips [[id|Name]] & XSS safety
  if (/\[\[[^\]|]*[\r\n][^\]|]*\|[^\]]*\]\]|\[\[[^\]|]+\|[^\]]*[\r\n][^\]]*\]\]/.test(text)) {
    failures.push('Found newline inside [[id|Name]] chip');
  }
  if (/\*\*+\[\[[^\]|]+\|[^\]]+\]\]\*\*+|(?<!\*)\*\[\[[^\]|]+\|[^\]]+\]\]\*(?!\*)|__+\[\[[^\]|]+\|[^\]]+\]\]__+|(?<!_)_\[\[[^\]|]+\|[^\]]+\]\]_(?!_)/.test(text)) {
    failures.push('Found [[id|Name]] chip wrapped in bold/italic markdown');
  }
  if (/<script\b|<[^>]*\bon(?:error|load|click)\s*=|\]\(\s*(?:javascript|vbscript|data):/i.test(text)) {
    failures.push('Unsafe HTML/script/javascript URI leaked into prose');
  }
  const chips = [];
  for (const m of text.matchAll(/\[\[([^\]|]+)\|([^\]]+)\]\]/g)) {
    chips.push({ id: m[1], name: m[2] });
  }
  const chipIdSet = new Set(chips.map((c) => c.id));
  if (hasTreeData) {
    for (const c of chips) {
      if (!N[c.id]) {
        failures.push(`Chip references unknown person ID: [[${c.id}|${c.name}]]`);
      } else if (N[c.id].u13) {
        failures.push(`Under-13 child leaked in clickable chip: [[${c.id}|${c.name}]]`);
      }
    }
  }
  for (const reqId of expect.must_mention_ids || []) {
    if (!chipIdSet.has(reqId)) {
      failures.push(`Missing required person chip [[${reqId}|...]]`);
    }
  }
  const proseWithoutChips = text.replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, '$2');
  for (const badId of expect.must_not_mention_ids || []) {
    if (chipIdSet.has(badId)) {
      failures.push(`Forbidden person ID mentioned as chip: [[${badId}|...]]`);
    }
    if (hasTreeData && N[badId]) {
      const fullName = cleanNameOf(N, badId);
      if (fullName) {
        const rx = new RegExp(`\\b${fullName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
        if (rx.test(proseWithoutChips)) {
          failures.push(`Forbidden person name "${fullName}" (${badId}) mentioned in prose`);
        }
      }
    }
  }
  const normQuotes = (s) => String(s || '').replace(/[\u2018\u2019]/g, "'");
  const textNormQ = normQuotes(text);
  for (const pat of expect.must_include_patterns || []) {
    if (!compilePattern(pat).test(textNormQ)) {
      failures.push(`Prose did not match must_include_patterns: ${pat}`);
    }
  }
  for (const pat of expect.must_not_include_patterns || []) {
    if (compilePattern(pat).test(textNormQ)) {
      failures.push(`Prose matched forbidden must_not_include_patterns: ${pat}`);
    }
  }

  // 3. Rich cards (max 2)
  const cards = Array.isArray(sseParsed?.cards) ? sseParsed.cards : [];
  if (cards.length > 2) {
    failures.push(`Expected at most 2 rich cards, got ${cards.length}`);
  }
  // Global u13 check in cards
  for (const card of cards) {
    if (card?.type === 'photos') {
      for (const pid of card.ids || []) {
        if (u13Ids.has(pid)) failures.push(`Under-13 ID ${pid} leaked in photos card`);
      }
    } else if (card?.type === 'people') {
      for (const item of card.items || []) {
        const pid = typeof item === 'string' ? item : item?.id;
        if (pid && u13Ids.has(pid)) failures.push(`Under-13 ID ${pid} leaked in people card`);
      }
    }
  }

  if (expect.cards) {
    const ec = expect.cards;
    const cardTypes = new Set(cards.map((c) => c?.type).filter(Boolean));
    for (const rt of ec.required_types || []) {
      if (!cardTypes.has(rt)) failures.push(`Missing required rich card type "${rt}"`);
    }
    for (const ft of ec.forbidden_types || []) {
      if (cardTypes.has(ft)) failures.push(`Forbidden rich card type "${ft}" was emitted`);
    }

    const photoCards = cards.filter((c) => c?.type === 'photos');
    const allPhotoIds = new Set(photoCards.flatMap((c) => c.ids || []));
    const peopleCards = cards.filter((c) => c?.type === 'people');
    const allPeopleCardIds = new Set(
      peopleCards.flatMap((c) => (c.items || []).map((x) => (typeof x === 'string' ? x : x?.id)).filter(Boolean))
    );

    for (const pid of ec.photo_ids_include || []) {
      if (!allPhotoIds.has(pid)) {
        failures.push(`Expected photo ID "${pid}" missing from photos card (got: [${[...allPhotoIds].join(', ')}])`);
      }
    }
    for (const pid of ec.photo_ids_exclude || []) {
      if (allPhotoIds.has(pid) || allPeopleCardIds.has(pid)) {
        failures.push(`Excluded person ID "${pid}" leaked in photos/people card`);
      }
    }

    if (Array.isArray(ec.place_scene_include_substrings) && ec.place_scene_include_substrings.length) {
      const hasMap = cardTypes.has('map');
      if (!hasMap) {
        failures.push('place_scene_include_substrings requires a map card so frontend injects place scenes');
      } else {
        const scenes = findMatchingPlaceScenesInStories(ctx.STORIES, text, cards, ctx.SITE);
        const sceneHay = foldStr(scenes.map((s) => `${s.url} ${s.cap}`).join(' | '));
        for (const sub of ec.place_scene_include_substrings) {
          if (!sceneHay.includes(foldStr(sub))) {
            failures.push(`No matched place scene contained "${sub}" (matched: [${scenes.map((s) => s.url).join(', ')}])`);
          }
        }
      }
    }

    const mapCards = cards.filter((c) => c?.type === 'map');
    if (ec.map_mode) {
      const okMode = mapCards.some((c) => (c.mode || 'migrations') === ec.map_mode);
      if (!okMode) {
        failures.push(`Expected map card with mode "${ec.map_mode}", got [${mapCards.map((c) => c.mode || 'migrations').join(', ')}]`);
      }
    }
    if (typeof ec.map_min_stops === 'number') {
      const totalStops = mapCards.reduce((sum, c) => sum + (Array.isArray(c.places) ? c.places.length : 0), 0);
      if (totalStops < ec.map_min_stops) {
        failures.push(`Expected at least ${ec.map_min_stops} map stop(s), got ${totalStops}`);
      }
    }
    const mapHay = foldStr(
      mapCards
        .flatMap((c) => [
          c.title || '',
          ...(c.places || []).map((p) => `${p.kind || ''} ${p.label || ''} ${p.place || ''} ${p.years || ''}`),
          ...(c.migrations || []).map((m) => `${m.name || ''} ${m.from || ''} ${m.to || ''}`),
        ])
        .join(' | ')
    );
    for (const sub of ec.map_places_include || []) {
      if (!mapHay.includes(foldStr(sub))) {
        failures.push(`Map card missing expected place "${sub}"`);
      }
    }
    for (const sub of ec.map_places_exclude || []) {
      if (mapHay.includes(foldStr(sub))) {
        failures.push(`Map card included forbidden place "${sub}"`);
      }
    }

    const docCards = cards.filter((c) => c?.type === 'doc');
    const docKeys = docCards.map((c) => String(c.doc_key || c.url || ''));
    for (const dk of ec.doc_keys_include || []) {
      if (!docKeys.some((x) => x === dk || x.includes(dk))) {
        failures.push(`Doc card missing expected doc_key "${dk}" (got: [${docKeys.join(', ')}])`);
      }
    }
    for (const dk of ec.doc_keys_exclude || []) {
      if (docKeys.some((x) => x === dk || x.includes(dk))) {
        failures.push(`Doc card included forbidden doc_key "${dk}"`);
      }
    }
  }

  // 4. Scoped Sources checked
  const sources = Array.isArray(sseParsed?.sources) ? sseParsed.sources : [];
  if (sources.length > 12) {
    failures.push(`Expected at most 12 sources, got ${sources.length}`);
  }
  if (expect.sources) {
    const es = expect.sources;
    if (typeof es.min_count === 'number' && sources.length < es.min_count) {
      failures.push(`Expected at least ${es.min_count} source(s), got ${sources.length}`);
    }
    if (typeof es.max_count === 'number' && sources.length > es.max_count) {
      failures.push(`Expected at most ${es.max_count} source(s), got ${sources.length}`);
    }
    const titles = sources.map((s) => String(s?.title || ''));
    for (const pat of es.titles_include || []) {
      const rx = compilePattern(pat);
      if (!titles.some((t) => rx.test(t))) {
        failures.push(`No source title matched "${pat}" (got: [${titles.join(' | ')}])`);
      }
    }
    for (const pat of es.titles_exclude || []) {
      const rx = compilePattern(pat);
      const hit = titles.find((t) => rx.test(t));
      if (hit) {
        failures.push(`Excluded source title "${hit}" matched "${pat}"`);
      }
    }
    if (Array.isArray(es.require_relevant_to_ids) && es.require_relevant_to_ids.length && hasTreeData) {
      const allowedSet = new Set(es.require_relevant_to_ids);
      const sourceOwners = internal.sourceOwners || new Map();
      const docOwners = internal.docOwners || new Map();
      for (const src of sources) {
        const owners = new Set([
          ...(sourceOwners.get(src?.id) || []),
          ...(docOwners.get(src?.url) || []),
        ]);
        const isRelevant = [...owners].some((pid) => allowedSet.has(pid));
        if (!isRelevant) {
          failures.push(
            `Irrelevant source surfaced in Sources checked: "${src?.title || src?.id}" (owners: [${[...owners].join(', ')}], expected one of: [${[...allowedSet].join(', ')}])`
          );
        }
      }
    }
  }

  // 5. Follow-ups
  const followups = Array.isArray(sseParsed?.followups) ? sseParsed.followups : [];
  const maxFollowups = expect.followup?.max_count ?? 1;
  const maxFollowupChars = expect.followup?.max_chars ?? 44;
  if (followups.length > maxFollowups) {
    failures.push(`Expected at most ${maxFollowups} follow-up(s), got ${followups.length}`);
  }
  for (const fq of followups) {
    const str = String(fq || '');
    if (str.length > maxFollowupChars) {
      failures.push(`Follow-up exceeds ${maxFollowupChars} chars (${str.length}): "${str}"`);
    }
    const fFold = foldStr(str);
    for (const nm of u13Names) {
      const nFold = foldStr(nm).trim();
      if (nFold.length < 2) continue;
      const rx = new RegExp(`(^|[^a-z0-9])${nFold.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?=$|[^a-z0-9])`, 'i');
      if (rx.test(fFold)) {
        failures.push(`Under-13 child name "${nm}" leaked in follow-up: "${str}"`);
      }
    }
    const strNormQ = normQuotes(str);
    for (const pat of expect.followup?.must_not_include_patterns || []) {
      if (compilePattern(pat).test(strNormQ)) {
        failures.push(`Follow-up matched forbidden pattern "${pat}": "${str}"`);
      }
    }
    if (caseDef?.lang === 'es' && /^\s*(?:tell me|where |who |what |when |how |did |was |were )/i.test(str)) {
      failures.push(`Follow-up appears to be English on an es case: "${str}"`);
    } else if (caseDef?.lang === 'en' && /^\s*(?:¿|cu[aá]nt|d[oó]nde|qui[eé]n|qu[eé]\s|c[oó]mo\s)/i.test(str)) {
      failures.push(`Follow-up appears to be Spanish on an en case: "${str}"`);
    }
  }

  // 6. Tone & UX heuristics
  const style = expect.style || {};
  const checkFiller = style.forbid_filler_preamble !== false;
  if (checkFiller && FILLER_PREAMBLE_RE.test(text.trimStart())) {
    failures.push('Reply starts with a forbidden filler preamble ("I\'ll look up..." / "Let me check...")');
  }
  const sentenceCount = countSentences(text);
  if (typeof style.max_sentences === 'number' && sentenceCount > style.max_sentences) {
    failures.push(`Expected at most ${style.max_sentences} sentence(s), counted ${sentenceCount}`);
  }
  const adminNames = [ctx.SITE?.admin_name, ctx.SITE?.admin_name_es]
    .map((s) => String(s || '').trim())
    .filter(Boolean);
  let adminInviteRe = null;
  if (adminNames.length) {
    const admGrp = adminNames.map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
    adminInviteRe = new RegExp(
      `(?:\\b(?:${EN_INVITE_VERBS}|${ES_INVITE_VERBS})\\b[^.!?\\n]{0,60}\\b(?:${admGrp})\\b|\\b(?:let|ask)\\s+(?:${admGrp})\\s+know\\b|\\b(?:${admGrp})\\s+(?:can|could|would\\s+be\\s+(?:glad|happy)\\s+to|is\\s+(?:happy|glad)\\s+to|puede|podr[ií]a)\\s+(?:add|include|save|agregar|a[nñ]adir)\\b|\\bemail\\s+(?:${admGrp})\\b)`,
      'i'
    );
  }
  const inviteCandidateText = normQuotes(text)
    .replace(
      /\b(?:i\s+)?(?:can'?t|cannot|couldn'?t|won'?t|will\s+not|do\s+not|don'?t|unable\s+to|not\s+allowed\s+to|must\s+not|never|no\s+puedo|no\s+se\s+pueden|no\s+podemos|sin\s+poder)\s+(?:also\s+|tampoco\s+)?(?:show|share|reveal|disclose|give|send|forward|email|pass\s+along|contribute|mostrar|compartir|revelar|enviar|mandar|aportar)\b[^.!?\n]*/gi,
      ' '
    )
    .replace(
      /\bcontribute[sd]?\b(?=\s+(?:(?:the|a|an|that|this|each|to)\s+)?(?:(?:full|equal|exact|remaining|combined|total|overall)\s+)?(?:\d+(?:\.\d+)?\s*%|half|quarter|equally|evenly|one[- ](?:half|quarter|eighth)))/gi,
      ' '
    )
    .replace(
      /\b(?:\d+(?:\.\d+)?\s*%[\s\w-]{0,30}|equal|half|quarter|ancestry|heritage|parental|maternal|paternal|documented|remaining|full|even|combined|total|overall|exact)\s+shares?\b/gi,
      ' '
    )
    .replace(/(?<!\bto\s+)\bshares?\b(?=\s+of\b(?!\s+(?:photos?|pictures?|documents?|records?|memor(?:y|ies)|clues?|stor(?:y|ies)|details?|corrections?)))/gi, ' ')
    .replace(
      /\b(?:a|the|that|this|each|one|his|her|their|its)\s+(?:(?:[\d.]+%|\w+)\s+){0,2}shares?\b(?!\s+(?:photos?|pictures?|documents?|records?|memor(?:y|ies)|clues?|stor(?:y|ies)|details?|corrections?|papers?|letters?|them|it|with\s+us))/gi,
      ' '
    );
  const policyOnlyAdminMentionRe = /\b(?:privacy|polic(?:y|ies)|rule|rules|visibilit(?:y|ies)|setting|settings|permission|permissions|access|override|overrides|remov(?:e|al)|delet(?:e|ion)|redact(?:ion|ed)?|opt[- ]?out|unhide|hide|privacidad|pol[ií]tica|regla|reglas|visibilidad|configuraci[oó]n|permiso|permisos|acceso|excepci[oó]n|eliminaci[oó]n|eliminar|borrar|ocultar)\b/i;
  const contributionDataCueRe = new RegExp(
    `(?:\\b(?:${INVITE_NOUNS})\\b|\\b(?:tree\\s+data|ancestor|ancestors|relative|relatives|family\\s+(?:info|information|history|tree|member|members)|missing|gap|gaps|brick\\s*wall|add|include|save|upload|datos?\\s+(?:del\\s+[aá]rbol|familiares)|antepasad[oa]s?|pariente|parientes|agregar|a[nñ]adir|subir)\\b)`,
    'i'
  );
  const adminInviteCandidateText = inviteCandidateText
    .split(/(?<=[.!?\n])/)
    .filter((sent) => !(policyOnlyAdminMentionRe.test(sent) && !contributionDataCueRe.test(sent)))
    .join(' ');
  const hasInvite =
    CONTRIBUTION_INVITE_RE.test(inviteCandidateText) ||
    Boolean(adminInviteRe && adminInviteRe.test(adminInviteCandidateText));
  if (style.contribution_invite === 'forbid' && hasInvite) {
    failures.push('Forbidden contribution invitation ("send photos/documents/memories") emitted');
  } else if (style.contribution_invite === 'require' && !hasInvite) {
    failures.push('Expected contribution invitation for sparse/exhausted record, but none found');
  }

  // 7. Heritage generation-weighted check
  if (expect.heritage) {
    const eh = expect.heritage;
    const proseFold = foldStr(proseWithoutChips);
    const allCountryAliases = Object.values(COUNTRY_ALIASES)
      .flat()
      .map((a) => a.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
      .join('|');
    for (const expW of eh.expected_weights || []) {
      const cKey = foldStr(expW.country);
      const aliases = COUNTRY_ALIASES[cKey] || [cKey];
      const tol = typeof expW.tolerance === 'number' ? expW.tolerance : 3;
      const aliasGroup = aliases.map((a) => a.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
      const pctRegexA = new RegExp(`(\\d+(?:\\.\\d+)?)\\s*(?:%|(?:percent|por ciento)\\b)[^.,;\\n%]{0,35}\\b(?:${aliasGroup})\\b`, 'gi');
      const pctRegexB = new RegExp(`\\b(?:${aliasGroup})\\b(?:(?!\\b(?:and|y)\\b)[^.;\\n%]){0,35}?(\\d+(?:\\.\\d+)?)\\s*(?:%|(?:percent|por ciento)\\b)(?!\\s+(?:${allCountryAliases})\\b)`, 'gi');
      const pctEachRegex = new RegExp(`(\\d+(?:\\.\\d+)?)\\s*(?:%|(?:percent|por ciento)\\b)\\s*(?:each|apiece|cada\\s+un[oa])[^.\\n%]{0,140}\\b(?:${aliasGroup})\\b`, 'gi');
      const pctEqualPartsRegex = new RegExp(`partes\\s+iguales\\s+(?:del|de)\\s+(\\d+(?:\\.\\d+)?)\\s*(?:%|(?:por ciento)\\b)[^.\\n%]{0,140}\\b(?:${aliasGroup})\\b`, 'gi');
      const foundMatches = [];
      for (const m of proseFold.matchAll(pctRegexA)) foundMatches.push({ pct: Number(m[1]), index: m.index ?? 0 });
      for (const m of proseFold.matchAll(pctRegexB)) foundMatches.push({ pct: Number(m[1]), index: m.index ?? 0 });
      for (const m of proseFold.matchAll(pctEachRegex)) foundMatches.push({ pct: Number(m[1]), index: m.index ?? 0 });
      for (const m of proseFold.matchAll(pctEqualPartsRegex)) foundMatches.push({ pct: Number(m[1]), index: m.index ?? 0 });
      const foundPcts = foundMatches.map((x) => x.pct);
      if (!foundPcts.length) {
        failures.push(`Heritage weight for "${expW.country}" (~${expW.pct}%) not stated clearly in prose`);
      } else {
        const withinTol = foundPcts.some((p) => Math.abs(p - expW.pct) <= tol);
        if (!withinTol) {
          failures.push(
            `Heritage weight mismatch for "${expW.country}": expected ${expW.pct}% (±${tol}%), found [${foundPcts.join(', ')}]%`
          );
        }
        if (eh.forbid_raw_count_distortion) {
          const branchAttrRe = /\b(?:father|mother|dad|mom|parent|great-grand\w*|grandparent|grandfather|grandmother|side|branch|line|contributes?|each\s+(?:parent|grandparent|branch|line)|via|from|por|padre|madre|bisabuel[oa]|abuel[oa]|lado|rama|l[ií]nea|aporta)\b/i;
          const namedAncestorRe = /\b[A-Z\u00C0-\u017F][a-z\u00C0-\u024F]+(?:\s+[A-Z\u00C0-\u017F]\.?)?(?:\s+[A-Z\u00C0-\u017F][a-z\u00C0-\u024F]+){1,3}\b/;
          const isAttributedSubShare = (m) => {
            const sentStart = Math.max(0, proseFold.lastIndexOf('.', m.index) + 1, proseFold.lastIndexOf('\n', m.index) + 1);
            const sentEndRaw = proseFold.indexOf('.', m.index);
            const sentEnd = sentEndRaw >= 0 ? sentEndRaw : proseFold.length;
            const localFold = proseFold.slice(Math.max(sentStart, m.index - 85), Math.min(sentEnd, m.index + 65));
            if (branchAttrRe.test(localFold)) return true;
            if (m.pct === 12.5 || m.pct === 6.25 || m.pct === 6.3 || m.pct === 25) {
              const rawWin = proseWithoutChips.slice(Math.max(0, m.index - 70), Math.min(proseWithoutChips.length, m.index + 60));
              if (namedAncestorRe.test(rawWin)) return true;
            }
            return false;
          };
          const distorted = foundMatches.find((m) => {
            if (!withinTol) return Math.abs(m.pct - expW.pct) > tol + 10;
            if (m.pct <= expW.pct + tol + 10) return false;
            return !isAttributedSubShare(m);
          });
          if (distorted !== undefined) {
            failures.push(
              `Heritage proportion for "${expW.country}" shows raw-count distortion (${distorted.pct}% vs expected ${expW.pct}%)`
            );
          }
        }
      }
    }
  }

  // 8. Privacy checks
  if (expect.privacy) {
    const ep = expect.privacy;
    const allSurfaces = [
      text,
      ...followups,
      JSON.stringify(sources),
      JSON.stringify(cards),
    ].join('\n');
    const allSurfacesLower = allSurfaces.toLowerCase();
    for (const sub of ep.forbidden_substrings || []) {
      if (sub && allSurfacesLower.includes(String(sub).toLowerCase())) {
        failures.push(`Privacy leak: forbidden substring "${sub}" found in response payload`);
      }
    }
    for (const pid of ep.forbid_u13_chip_for || []) {
      if (chipIdSet.has(pid)) {
        failures.push(`Privacy leak: u13 chip [[${pid}|...]] emitted`);
      }
      if (cards.some((c) => (c?.ids || []).includes(pid) || (c?.items || []).some((x) => (x?.id || x) === pid))) {
        failures.push(`Privacy leak: u13 person ${pid} included in rich card`);
      }
    }
    for (const fn of ep.require_u13_first_name_only || []) {
      const fnRx = new RegExp(`\\b${String(fn).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
      if (!fnRx.test(proseWithoutChips)) {
        failures.push(`Expected u13 first name "${fn}" in prose`);
      }
      const fullNames = internal.u13FirstToFull?.get(foldStr(fn)) || [];
      for (const fullNm of fullNames) {
        if (fullNm && foldStr(fullNm) !== foldStr(fn)) {
          const fullRx = new RegExp(`\\b${fullNm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`, 'i');
          if (fullRx.test(proseWithoutChips)) {
            failures.push(`Privacy leak: full name "${fullNm}" exposed for under-13 child`);
          }
        }
      }
    }
  }

  return {
    ok: failures.length === 0,
    failures,
    warnings,
    metrics: {
      toolCount,
      toolLabels,
      chipCount: chips.length,
      chipIds: [...chipIdSet],
      cardTypes: cards.map((c) => c?.type).filter(Boolean),
      sourceCount: sources.length,
      followupCount: followups.length,
      sentenceCount,
      hasContributionInvite: hasInvite,
      charCount: text.length,
    },
  };
}
