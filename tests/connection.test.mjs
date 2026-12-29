// "How they connect to" card: sibling steps, folding, and the one-line summary. All people are fictional.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const corePath = fileURLToPath(new URL('../web/js/01_core.js', import.meta.url));
const src = fs.readFileSync(fs.existsSync(corePath) ? corePath : fileURLToPath(new URL('../explorer.py', import.meta.url)), 'utf8');
const grab = re => { const m = src.match(re); assert.ok(m, `${re} not found in explorer.py`); return m[0]; };
const code = [
  grab(/const great=\(n,w\)=>\{[\s\S]*?\n\};/),
  grab(/function gendered\(w,x\)\{[\s\S]*?\n\}/),
  grab(/function kinWord\(a,b\)\{[\s\S]*?cousin'\+[^\n]*\}/),
  grab(/function isHalf\(x,y\)\{[\s\S]*?(?=\/\* How spouse\/partner)/),
].join('\n');

const make = (parents, lang = 'en', sex = {}) => {
  const N = new Proxy(parents, { get: (t, k) => ({ pa: (t[k] || []).map(p => [p, 'confirmed']), x: sex[k] }) });
  return new Function('N', 'lang', `const tr=(en,es)=>lang==='es'?es:en, first=i=>i.split('_')[0], shortName=i=>i.replace('_',' ');
    ${code}; return {foldSiblings, trailShown, connectSummary};`)(N, lang);
};
const steps = s => s.split(' ').map(x => { const [dir, id] = x.split(':'); return [id, 'confirmed', dir]; });

// Me -> Dad -> Gran -> Nonno, down to Aunt, married to Sal, up to Frank, down to Enis, down to Jan
const family = { Me: ['Dad'], Dad: ['Gran'], Gran: ['Nonno', 'Nonna'], Margie: ['Nonno', 'Nonna'],
  Sal: ['Frank', 'Mary'], Enis: ['Frank', 'Mary'], Jan: ['Enis'] };
const path = steps('up:Dad up:Gran up:Nonno down:Margie spouse:Sal up:Frank down:Enis down:Jan');
const en = make(family);

const folded = en.foldSiblings('Me', path);
assert.deepEqual(folded.map(s => [s[0], s[2]]), [['Me', null], ['Dad', 'up'], ['Gran', 'up'], ['Margie', 'sib'],
  ['Sal', 'spouse'], ['Enis', 'sib'], ['Jan', 'down']]);
assert.equal(en.trailShown(folded).length, 7, 'a short trail names everyone');
assert.equal(en.connectSummary('Me', path),
  "Jan is Sal's niece or nephew. Sal is married to Margie, Me's great-aunt or uncle.");
assert.equal(make(family, 'es').connectSummary('Me', path),
  'Jan es sobrino/a de Sal. Sal está casado/a con Margie, tío/a abuelo/a de Me.');

// half-siblings need two recorded parents with exactly one shared
const half = make({ Me: ['Dad', 'Mom'], Bo: ['Dad', 'Other'], Cy: ['Dad'] });
assert.equal(half.foldSiblings('Me', steps('up:Dad down:Bo'))[1][2], 'half');
assert.equal(half.connectSummary('Me', steps('up:Dad down:Bo')), "Bo is Me's half-sibling.");
assert.equal(half.foldSiblings('Me', steps('up:Dad down:Cy'))[1][2], 'sib', 'one unknown parent is not "half"');

// a long trail folds only straight runs; turns and marriages stay
const long = en.foldSiblings('a', steps('up:b up:c up:d up:e up:f spouse:g down:h down:i down:j down:k down:l'));
const shown = en.trailShown(long);
assert.deepEqual(shown.map(t => t.s ? t.s[0] : `+${t.n}${t.dir}`), ['a', 'b', '+3up', 'f', 'g', '+3down', 'k', 'l']);

// stated sex picks the word; anyone without one stays neutral
const sex = { Jan: 'f', Sal: 'm', Margie: 'f' };
assert.equal(make(family, 'en', sex).connectSummary('Me', path),
  "Jan is Sal's niece. Sal is married to Margie, Me's great-aunt.");
assert.equal(make(family, 'es', sex).connectSummary('Me', path),
  'Jan es sobrina de Sal. Sal está casado/a con Margie, tía abuela de Me.');
assert.equal(make({ Me: ['Dad', 'Mom'], Bo: ['Dad', 'Other'] }, 'es', { Bo: 'f' }).connectSummary('Me', steps('up:Dad down:Bo')),
  'Bo es media hermana de Me.');
assert.equal(make({ Me: ['Dad', 'Mom'], Bo: ['Dad', 'Other'] }, 'en', { Bo: 'm' }).connectSummary('Me', steps('up:Dad down:Bo')),
  "Bo is Me's half-brother.");

console.log('connection card tests passed');

// namesakes are told apart, by birth year when the full name repeats too
const twins = make({ Me: ['Sal_Rossi'], 'Sal_Rossi': ['Sal_Rossi2'] });
assert.equal(twins.connectSummary('Me', steps('up:Sal_Rossi spouse:Ada,Jr. up:Bea,Jr.')),
  "Bea,Jr. is Ada,Jr.'s parent. Ada,Jr. is married to Sal, Me's parent.");
