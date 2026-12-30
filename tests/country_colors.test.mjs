// Country detection & color palette regression tests (light, dark, canvas cache, custom codes).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const css = fs.readFileSync(path.join(ROOT, 'web/styles.css'), 'utf8');
const coreJs = fs.readFileSync(path.join(ROOT, 'web/js/01_core.js'), 'utf8');
const treeJs = fs.readFileSync(path.join(ROOT, 'web/js/02_tree.js'), 'utf8');

// Extract light and dark :root blocks from web/styles.css
const darkIdx = css.indexOf('@media(prefers-color-scheme:dark)');
assert(darkIdx > 0, 'web/styles.css missing dark color-scheme block');
const lightCss = css.slice(0, darkIdx);
const darkCss = css.slice(darkIdx);
const cssVars = (txt) => new Set([...txt.matchAll(/--(co-[a-z0-9-]+):/g)].map((m) => m[1]));
const lightCo = cssVars(lightCss);
const darkCo = cssVars(darkCss);

// Extract readTheme() CSS var cache keys from web/js/02_tree.js
const thmMatch = treeJs.match(/for\(const k of \[([\s\S]*?)\]\)/);
assert(thmMatch, 'web/js/02_tree.js missing readTheme() var cache array');
const cachedCo = new Set([...thmMatch[1].matchAll(/'(co-[a-z0-9-]+)'/g)].map((m) => m[1]));

// Evaluate COUNTRIES, CO_EXPLICIT, countryColor, countryMeta, countryOfPlace in an isolated VM
const start = coreJs.indexOf('const COUNTRIES={');
const end = coreJs.indexOf('function originOf(');
assert(start > 0 && end > start, 'Could not locate country helpers in web/js/01_core.js');
const snippet = `
const C = { extraCountries: { custom1: '\\\\batlantis\\\\b' } };
const fold = (s) => String(s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
${coreJs.slice(start, end)}
globalThis._out = { COUNTRIES, CO_EXPLICIT, CO_PALETTE, countryColor, countryMeta, countryOfPlace };
`;
const ctx = vm.createContext({});
vm.runInContext(snippet, ctx);
const { COUNTRIES, CO_EXPLICIT, countryColor, countryMeta, countryOfPlace } = ctx._out;

// 1. Every explicit CSS country token + unk exists in light CSS, dark CSS, and Canvas2D cache
for (const k of [...CO_EXPLICIT, 'unk']) {
  const token = `co-${k}`;
  assert(lightCo.has(token), `Missing --${token} in light web/styles.css`);
  assert(darkCo.has(token), `Missing --${token} in dark web/styles.css`);
  assert(cachedCo.has(token), `Missing '${token}' in readTheme() cache in web/js/02_tree.js`);
}

// 2. Every country in COUNTRIES + arbitrary custom codes resolve to a valid cached CSS variable
for (const k of [...Object.keys(COUNTRIES), 'zz', 'custom1', '']) {
  const v = countryColor(k);
  const m = v.match(/^var\(--(co-[a-z0-9-]+)\)$/);
  assert(m, `countryColor(${JSON.stringify(k)}) returned invalid value: ${v}`);
  assert(lightCo.has(m[1]), `countryColor(${JSON.stringify(k)}) -> --${m[1]} missing in light CSS`);
  assert(darkCo.has(m[1]), `countryColor(${JSON.stringify(k)}) -> --${m[1]} missing in dark CSS`);
  assert(cachedCo.has(m[1]), `countryColor(${JSON.stringify(k)}) -> '${m[1]}' missing in Canvas2D cache`);
}

// 3. countryMeta never returns null/undefined and derives flag for unknown 2-letter ISO codes
assert.deepEqual([...countryMeta('es')], ['🇪🇸', 'Spain', 'España']);
assert.equal(countryMeta('zz')[1], 'ZZ');
assert(countryMeta('zz')[0].length > 0, '2-letter ISO code should derive regional indicator flag');
assert.equal(countryMeta('custom1')[1], 'Unknown');

// 4. Disambiguation & worldwide place detection
const CASES = [
  ['Atlanta, Georgia, United States', 'us'],
  ['Tbilisi, Georgia', 'ge'],
  ['Santa Fe, New Mexico, United States', 'us'],
  ['Oaxaca, Mexico', 'mx'],
  ['Dublin, Ireland', 'ie'],
  ['Belfast, Northern Ireland, United Kingdom', 'gb'],
  ['Edinburgh, Scotland', 'gb'],
  ['Valencia, Carabobo, Venezuela', 've'],
  ['Valencia, Spain', 'es'],
  ['Triana, Seville, Andalusia, Spain', 'es'],
  ['Munich, Bavaria, Germany', 'de'],
  ['Toronto, Ontario, Canada', 'ca'],
  ['Sydney, New South Wales, Australia', 'au'],
  ['Tokyo, Japan', 'jp'],
  ['Seoul, South Korea', 'kr'],
  ['Guangdong, China', 'cn'],
  ['Taipei, Taiwan', 'tw'],
  ['Manila, Philippines', 'ph'],
  ['Ho Chi Minh City, Vietnam', 'vn'],
  ['Mumbai, India', 'in'],
  ['Prague, Bohemia', 'cz'],
  ['Warsaw, Poland', 'pl'],
  ['Stockholm, Sweden', 'se'],
  ['Oslo, Norway', 'no'],
  ['Beirut, Lebanon', 'lb'],
  ['Lagos, Nigeria', 'ng'],
  ['Cape Town, South Africa', 'za'],
  ['San Juan, Puerto Rico', 'pr'],
  ['Sao Paulo, Brazil', 'br'],
  ['Buenos Aires, Argentina', 'ar'],
  ['Bogota, Colombia', 'co'],
  ['Atlantis', 'custom1'],
  ['', 'unk'],
];
for (const [place, want] of CASES) {
  assert.equal(countryOfPlace(place), want, `countryOfPlace(${JSON.stringify(place)})`);
}

console.log(`country_colors tests passed (${Object.keys(COUNTRIES).length} countries, ${CASES.length} place cases)`);
