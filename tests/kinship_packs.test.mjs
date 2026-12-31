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
  ['dad_sis', 'Bua'], ['dad_sis_husband', 'Phupha'], ['cross', 'Phuphera bhai']]) assert.equal(word(hi, t), w, `hi ${t}`);
assert.equal(word(hi, 'unknown_sex'), '', 'no term without a recorded sex');

const pa = load('pa');
for (const [t, w] of [['dad', 'Papa'], ['groom', 'Dada'], ['elder_son', 'Taya'], ['young_son', 'Chacha'], ['dad_sis', 'Bhua'],
  ['dad_sis_husband', 'Phuphar'], ['cross', 'Phuphera bhra']]) assert.equal(word(pa, t), w, `pa ${t}`);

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
  ['parallel', 'Anna']]) assert.equal(word(kn, t, t === 'gg_dad' ? 'dad' : 'me'), w, `kn ${t}`);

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
// wider relatives and in-laws, on a separate family
{
  const fam = {
    ggf: ['m', 1880, []],
    gf: ['m', 1910, ['ggf']], gf_bro: ['m', 1905, ['ggf'], ['gf_bro_wife']], gf_bro_wife: ['f', 1908, [], ['gf_bro']],
    dad: ['m', 1940, ['gf']], uncle_cousin: ['m', 1935, ['gf_bro']], aunt_cousin: ['f', 1945, ['gf_bro']],
    gf_sis: ['f', 1915, ['ggf']], cross_uncle: ['m', 1938, ['gf_sis']],
    me: ['m', 1970, ['dad']], second: ['m', 1965, ['uncle_cousin'], ['second_wife']], second_wife: ['f', 1968, [], ['second']],
    cousins_son: ['m', 1995, ['second']],
    wife: ['f', 1972, ['wdad'], ['me']], wdad: ['m', 1945, []], wsis: ['f', 1976, ['wdad']],
  };
  const M = Object.fromEntries(Object.entries(fam).map(([id, [x, b, pa, sp = []]]) =>
    [id, { x, b, pa: pa.map(p => [p, 'confirmed']), sp: sp.map(s => [s, 'confirmed']), sb: [] }]));
  M.me.sp = [['wife', 'confirmed']];
  const get = pack => new Function('N', 'C', 'location', 'localStorage', 'parseDate', `${code}; return kinLabel;`)(
    M, {}, { search: `?kin=${pack}` }, { getItem: () => null }, (s, y) => (y ? { y, m: null, d: null } : null));
  const h = get('hi'), t = get('ta');
  for (const [who, w] of [['gf_bro', 'Dada'], ['gf_bro_wife', 'Dadi'], ['gf_sis', 'Dadi'], ['uncle_cousin', 'Tau'],
    ['aunt_cousin', 'Bua'], ['second', 'Chachera bhai'], ['second_wife', 'Bhabhi'], ['cousins_son', 'Bhatija'], ['wsis', 'Saali']])
    assert.equal(word(h, who), w, `hi ${who}`);
  assert.equal(word(t, 'uncle_cousin'), 'Periyappa', 'a parallel cousin of dad is an uncle like his brother');
  assert.equal(word(t, 'cross_uncle'), 'Mama', 'a cross cousin of dad is called like a mother\'s brother');
  assert.equal(word(t, 'second'), 'Anna');
  assert.equal(word(t, 'wsis'), 'Kozhunthiyal');
  // birth order decides elder and younger when there are no years
  Object.assign(M.gf_bro, { b: 0, bo: 2 }); Object.assign(M.gf, { b: 0, bo: 1 });
  assert.equal(word(h, 'gf_bro', 'dad'), 'Chacha');
}
// second cousins: parallel or cross depends on both linking generations (Dravidian)
for (const [p1, p2, q1, q2, want] of [
  ['m', 'm', 'm', 'm', 'Anna'], // fathers are brothers' sons
  ['m', 'm', 'f', 'm', 'Athai paiyan'], // parallel cousins of opposite sex: children are cross
  ['m', 'f', 'm', 'm', 'Mama paiyan'], // cross cousins of the same sex: children are cross
  ['m', 'f', 'f', 'm', 'Anna'], // cross cousins of opposite sex: children are parallel
]) {
  // gg -> (brother g1, sibling g2) -> (parents p, q) -> (me, them)
  const fam = { gg: ['m', 1880], g1: [p1, 1910, 'gg'], g2: [p2, 1912, 'gg'], p: [q2 && 'm', 1940, 'g1'],
    q: [q1, 1938, 'g2'], me: ['m', 1970, 'p'], them: ['m', 1965, 'q'] };
  const M = Object.fromEntries(Object.entries(fam).map(([id, [x, b, pa]]) =>
    [id, { x, b, pa: pa ? [[pa, 'confirmed']] : [], sp: [], sb: [] }]));
  const t = new Function('N', 'C', 'location', 'localStorage', 'parseDate', `${code}; return kinLabel;`)(
    M, {}, { search: '?kin=ta' }, { getItem: () => null }, (s, y) => (y ? { y, m: null, d: null } : null));
  assert.equal(word(t, 'them'), want, `second cousin ${p1}${p2}${q1}`);
}

// age unknown: a word that only fits the elder or the younger is not guessed
{
  const M = { me: { x: 'm', b: 0, pa: [], sp: [['w', 'confirmed']], sb: [] }, w: { x: 'f', b: 0, pa: [['d', 'confirmed']], sp: [['me', 'confirmed']], sb: [] },
    d: { x: 'm', b: 0, pa: [], sp: [], sb: [] }, ws: { x: 'f', b: 0, pa: [['d', 'confirmed']], sp: [], sb: [] },
    wb: { x: 'm', b: 0, pa: [['d', 'confirmed']], sp: [], sb: [] } };
  const get = pack => new Function('N', 'C', 'location', 'localStorage', 'parseDate', `${code}; return kinLabel;`)(
    M, {}, { search: `?kin=${pack}` }, { getItem: () => null }, () => null);
  assert.equal(word(get('ta'), 'ws'), '');
  assert.equal(word(get('kn'), 'wb'), 'Bhava / Bhavamaida');
}
// elder/younger is not read from half-sibling numbering, "bef." dates or close "about" dates
{
  const run = (dadExtra, uncleExtra, sameMother = true) => {
    const p = (x, b, pa = [], e = {}) => ({ x, b, pa: pa.map(i => [i, 'confirmed']), sp: [], sb: [], ...e });
    const M = { gf: p('m', 1900), gm: p('f', 1902), gm2: p('f', 1920),
      dad: p('m', 1948, ['gf', 'gm'], dadExtra), u: p('m', 1950, ['gf', sameMother ? 'gm' : 'gm2'], uncleExtra), me: p('m', 1975, ['dad']) };
    const parse = (s, y) => ({ y, m: null, d: null, q: /^abt/.test(s || '') });
    return word(new Function('N', 'C', 'location', 'localStorage', 'parseDate', `${code}; return kinLabel;`)(
      M, {}, { search: '?kin=hi' }, { getItem: () => null }, parse), 'u');
  };
  assert.equal(run({}, {}), 'Chacha');
  assert.equal(run({}, { bt: 'bef. 1950' }), 'Tau / Chacha');
  assert.equal(run({}, { bt: 'abt 1950' }), 'Tau / Chacha');
  assert.equal(run({ bo: 2 }, { bo: 1 }), 'Tau');
  assert.equal(run({ bo: 2 }, { bo: 1 }, false), 'Chacha');
}
console.log('kinship pack tests passed');
