// Viewer-side kinship vocabulary packs. All people are fictional.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const read = p => fs.readFileSync(fileURLToPath(new URL(p, import.meta.url)), 'utf8');
const core = read('../web/js/01_core.js');
const grab = re => { const m = core.match(re); assert.ok(m, `${re} not found`); return m[0]; };
const code = [
  grab(/function up\(i\)\{[^\n]*\}/),
  grab(/function path\(i,r\)\{[\s\S]*?return null\}/),
  read('../web/js/01b_kinship.js'),
].join('\n');

// [sex, birth year, parents, spouses]
const people = {
  gg_dad: ['m', 1890, []], gg_mum: ['f', 1892, []],
  sister: ['f', 1915, ['gg_dad', 'gg_mum'], ['sis_husband']], sis_husband: ['m', 1910, [], ['sister']],
  brother: ['m', 1918, ['gg_dad', 'gg_mum'], ['bro_wife']], bro_wife: ['f', 1920, [], ['brother']],
  // cross-cousins who married: the same grandparents appear on both sides
  groom: ['m', 1935, ['sis_husband', 'sister'], ['bride']], bride: ['f', 1940, ['brother', 'bro_wife'], ['groom']],
  elder_son: ['m', 1960, ['groom', 'bride'], []],
  dad: ['m', 1963, ['groom', 'bride'], ['mum']], mum: ['f', 1965, [], ['dad']],
  dad_sis: ['f', 1966, ['groom', 'bride'], ['dad_sis_husband']], dad_sis_husband: ['m', 1964, [], ['dad_sis']],
  young_son: ['m', 1970, ['groom', 'bride'], []],
  me: ['f', 1990, ['dad', 'mum'], []],
  cross: ['m', 1988, ['dad_sis_husband', 'dad_sis'], []],
  parallel: ['m', 1985, ['elder_son'], []],
  unknown_sex: ['', 1961, ['groom', 'bride'], []],
};
const N = Object.fromEntries(Object.entries(people).map(([id, [x, b, pa, sp = []]]) =>
  [id, { x, b, pa: pa.map(p => [p, 'confirmed']), sp: sp.map(s => [s, 'confirmed', '']), sb: [] }]));

const load = pack => new Function('N', 'C', 'location', 'localStorage', 'parseDate', `${code}; return kinLabel;`)(
  N, {}, { search: `?kin=${pack}` }, { getItem: () => null }, (s, y) => (y ? { y, m: null, d: null } : null));
const word = (label, t, e = 'me') => label(t, e).replace(/ \(.*\)$/, '');

const hi = load('hi');
for (const [t, w] of [['dad', 'Papa'], ['groom', 'Dada'], ['bride', 'Dadi'], ['elder_son', 'Tau'], ['young_son', 'Chacha'],
  ['dad_sis', 'Bua'], ['dad_sis_husband', 'Phupha'], ['cross', 'Phupera bhai']]) assert.equal(word(hi, t), w, `hi ${t}`);
assert.equal(word(hi, 'unknown_sex'), '', 'no term without a recorded sex');

const ta = load('ta');
assert.equal(word(ta, 'elder_son'), 'Periyappa');
assert.equal(word(ta, 'young_son'), 'Chithappa');
assert.equal(word(ta, 'dad_sis'), 'Athai');
assert.equal(word(ta, 'cross'), 'Athai paiyan');
assert.equal(word(ta, 'parallel'), 'Anna', 'parallel cousins are addressed like siblings');

assert.equal(word(load('ml'), 'young_son'), 'Cheriyachan');
assert.equal(word(load('te'), 'elder_son'), 'Pedananna');
const kn = load('kn');
for (const [t, w] of [['elder_son', 'Doddappa'], ['young_son', 'Chikkappa'], ['dad_sis', 'Atte'], ['gg_dad', 'Muttajja'],
  ['parallel', 'Anna'], ['cross', 'Bhava']]) assert.equal(word(kn, t, t === 'gg_dad' ? 'dad' : 'me'), w, `kn ${t}`);

// an unmarried partner gets no in-law word
N.dad_sis.sp[0][2] = N.dad_sis_husband.sp[0][2] = 'partner';
assert.equal(word(hi, 'dad_sis_husband'), '');
// ...unless the relationship asks for family words, on either record
N.dad_sis_husband.sp[0][3] = 'family_words';
assert.equal(word(load('hi'), 'dad_sis_husband'), 'Phupha');
assert.equal(word(load('hi'), 'dad_sis', 'dad_sis_husband'), 'Patni');
assert.equal(load('')('dad', 'me'), '', 'English only adds nothing');

// Pedigree collapse: shared ancestors are counted once and the walk ends
assert.equal(word(hi, 'gg_dad', 'groom'), 'Nana');
assert.equal(word(hi, 'gg_dad', 'bride'), 'Dada', 'the same ancestor, reached through the other side');
console.log('kinship pack tests passed');
