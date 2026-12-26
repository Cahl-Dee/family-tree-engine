// Ask the Tree & query engine regression tests. 100% synthetic data, no network.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ft-ask-'));
fs.cpSync(path.join(root, 'api'), path.join(tmp, 'api'), { recursive: true });
fs.copyFileSync(path.join(root, 'api/_privacy.default.json'), path.join(tmp, 'api/_privacy.json'));

const SYNTHETIC = {
  N: {
    alex: { n: 'Alex Rivera', g: 0, lv: 1, b: 1995, bp: 'New York, United States', pl: 'New York', pa: [['sam', 'confirmed'], ['clara', 'confirmed']], sp: [], sb: [], no: [], on: [], s: [], pub: 0, ev: [] },
    sam: { n: 'Samuel Edward Rivera', g: 1, lv: 0, b: 1960, d: 2020, bp: 'Edwards, Illinois, United States', pl: 'Illinois', pa: [['henrik', 'confirmed']], sp: [], sb: [], no: ['Worked as a civil engineer.'], on: [{ name: 'Sam Rivera' }], s: ['s1'], pub: 0, ev: [] },
    clara: { n: 'Clara Mendez', g: 1, lv: 0, b: 1924, bd: '15 October 1924', d: 2019, dd: '10 February 2019', bp: 'New York, United States', pl: 'New York', pa: [['bound_anc', 'confirmed'], ['missing_d', 'confirmed']], sp: [], sb: [], no: [], on: [], s: ['s1'], pub: 0, ev: [] },
    bound_anc: { n: 'Giovanni Bound', g: 2, lv: 0, b: 1717, bt: 'c. 1717', d: 1817, dt: 'before 1817', bp: 'Italy', pl: 'Italy', pa: [], sp: [], sb: [], no: [], on: [], s: [], pub: 0, ev: [] },
    missing_d: { n: 'Elena MissingDeath', g: 2, lv: 0, b: 1880, bt: '1880', bp: 'Italy', pl: 'Italy', pa: [], sp: [], sb: [], no: [], on: [], s: [], pub: 0, ev: [] },
    henrik: { n: 'Henrik Bauer', g: 2, lv: 0, b: 1845, d: 1930, bp: 'Prussia, Germany', pl: 'Prussia', bur: 'Oak Hill Cemetery', pa: [], sp: [], sb: [], no: ['Served in the 1866 Austro-Prussian War as a royal guard.'], on: [{ name: 'Heinrich Bauer' }], s: ['s1'], pub: 0, ev: [[1870, 'Arrival', '1870', 'New York']] },
    otto: { n: 'Otto Weber', g: 2, lv: 0, b: 1844, d: 1915, bp: 'Bavaria, Germany', pl: 'Bavaria', pa: [], sp: [], sb: [], no: ['1866 Austro-Prussian War veteran who fought on the opposing side from Henrik Bauer.'], on: [], s: [], pub: 0, ev: [] },
  },
  S: {
    s1: { t: '1870 Passenger Arrival Manifest', u: 'https://example.org/manifest' },
  },
};
fs.writeFileSync(path.join(tmp, 'api/_tree_data.json'), JSON.stringify(SYNTHETIC));
fs.writeFileSync(path.join(tmp, 'api/_config.json'), JSON.stringify({ root_ids: ['alex'], family_name: 'Rivera Family Tree', admin_name: 'Admin' }));

const require = createRequire(path.join(tmp, 'x.js'));
const tree = require('./api/_tree.js');
const auth = require('./api/_auth.js');
const ask = require('./api/ask.js');

// 1. Query engine checks
const opp = tree.searchPeople({ query: 'opposing sides' }, 'alex');
assert.equal(opp.total_matches, 1);
assert.equal(opp.people[0].id, 'otto');
assert(opp.people[0].match_snippets?.length === 1);

const kw = tree.searchPeople({ keywords: ['war', 'veteran', 'opposing'] }, 'alex');
assert.equal(kw.total_matches, 2);
assert(!kw.people.some((p) => p.id === 'sam'), '"war" must not false-match "Edward"/"Edwards"');
assert(kw.people.every((p) => p.match_snippets?.length > 0));

const partial = tree.searchPeople({ query: 'military conflicts war' }, 'alex');
assert.equal(partial.match_mode, 'partial');
assert.equal(partial.total_matches, 2);

const bur = tree.searchPeople({ query: 'Oak Hill' }, 'alex');
assert.equal(bur.total_matches, 1);
assert.equal(bur.people[0].id, 'henrik');

assert.equal(tree.resolveId('Samuel Rivera'), 'sam', 'Token fallback should resolve omitted middle name');
assert.equal(tree.resolveId('Heinrich Bauer'), 'henrik', 'Alias fallback should resolve other_names');

const disconnected = tree.getRelationship({ person_a: 'alex', person_b: 'otto' });
assert.equal(disconnected.path_a_to_b, null);
assert(disconnected.b_relative_to_a.includes('no recorded family link'));

// Longevity & date_coverage checks (must match explorer.py calcAge and reject "before" bounds)
const stats = tree.getStats({ id: 'alex' }, 'alex');
assert.equal(stats.longest_lived_ancestor.id, 'clara', 'Must exclude "before 1817" bound and pick exact 94-year lifespan');
assert.equal(stats.longest_lived_ancestor.age, 94);
assert.equal(stats.longest_lived_ancestor.exact_age, true);
assert.deepEqual(stats.top_longest_lived.map((p) => p.id), ['clara', 'henrik']);
assert.equal(stats.date_coverage.total_ancestors, 5);
assert.equal(stats.date_coverage.documented_with_both_years, 4);
assert.equal(stats.date_coverage.documented_with_usable_lifespan, 3);
assert.equal(stats.date_coverage.documented_missing_death_year, 1);

const byLife = tree.getAncestors({ id: 'alex', sort_by: 'lifespan' }, 'alex');
assert.deepEqual(byLife.ancestors.map((a) => a.id), ['clara', 'henrik', 'sam']);
assert.equal(byLife.ancestors[0].age, 94);
const byBirth = tree.getAncestors({ id: 'alex', sort_by: 'birth_year' }, 'alex');
assert.equal(byBirth.ancestors[0].id, 'bound_anc');

// 2. Ask handler loop, budget, recovery pass, and SSE error handling
process.env.SESSION_SECRET = 'x'.repeat(40);
process.env.ALLOWED_EMAILS = 'alex@example.com:alex';
process.env.AI_GATEWAY_API_KEY = 'test-key';
const sessionToken = auth.signToken({ email: 'alex@example.com', exp: Math.floor(Date.now() / 1000) + 3600 }, process.env.SESSION_SECRET);

function makeSSE(chunks) {
  const enc = new TextEncoder();
  const stream = new ReadableStream({
    start(ctrl) {
      for (const c of chunks) ctrl.enqueue(enc.encode(`data: ${JSON.stringify(c)}\n\n`));
      ctrl.enqueue(enc.encode('data: [DONE]\n\n'));
      ctrl.close();
    },
  });
  return new Response(stream, { status: 200, headers: { 'content-type': 'text/event-stream' } });
}

async function runAsk(mockFetch) {
  const orig = globalThis.fetch;
  globalThis.fetch = mockFetch;
  const events = [];
  const req = {
    method: 'POST',
    headers: { cookie: `${auth.SESSION_COOKIE}=${encodeURIComponent(sessionToken)}` },
    body: { me: 'alex', lang: 'en', messages: [{ role: 'user', text: 'Did any relatives fight on opposing sides?' }] },
  };
  const res = {
    setHeader() {},
    writeHead() {},
    write(chunk) {
      for (const line of String(chunk).split('\n')) {
        if (line.startsWith('data: ')) events.push(JSON.parse(line.slice(6)));
      }
    },
    end() {},
    status(c) { this.statusCode = c; return { json: (j) => { this.jsonBody = j; } }; },
  };
  try {
    await ask(req, res);
  } finally {
    globalThis.fetch = orig;
  }
  return events;
}

// Scenario A: Exhaust MAX_STEPS (6), isFinal returns empty reasoning -> recovery pass produces answer
let step = 0;
const evA = await runAsk(async (_url, opts) => {
  const body = JSON.parse(opts.body);
  for (const m of body.messages) assert(!('_internal' in m));
  step++;
  if (step <= 5) {
    return makeSSE([{ choices: [{ delta: { tool_calls: [{ index: 0, id: `tc_${step}`, type: 'function', function: { name: 'search_people', arguments: JSON.stringify({ keywords: ['war', 'opposing'] }) } }] } }] }]);
  }
  if (step === 6) {
    assert.equal(body.tool_choice, 'none');
    assert(Array.isArray(body.tools));
    return makeSSE([{ choices: [{ delta: { reasoning_content: 'thinking...' }, finish_reason: 'length' }] }]);
  }
  assert.equal(body.tools, undefined);
  assert(body.messages.at(-1).content.includes('otto'));
  return makeSSE([{ choices: [{ delta: { content: 'Yes: [[henrik|Henrik Bauer]] and [[otto|Otto Weber]] fought on opposing sides.' } }] }]);
});
const textA = evA.filter((e) => e.type === 'delta').map((e) => e.text).join('');
assert(textA.includes('Henrik Bauer') && textA.includes('Otto Weber'));
assert(!textA.includes("couldn't complete"));
assert(evA.some((e) => e.type === 'done'));

// Scenario B: In-band SSE error surfaces an error event
const evB = await runAsk(async () => makeSSE([{ error: { message: 'Upstream gateway error' } }]));
assert(evB.some((e) => e.type === 'error'));

// Scenario C: Tool budget cap (20) forces early synthesis
let cStep = 0;
const evC = await runAsk(async (_url, opts) => {
  cStep++;
  const body = JSON.parse(opts.body);
  if (cStep === 1) {
    const tcs = Array.from({ length: 21 }, (_, i) => ({
      index: i, id: `b_${i}`, type: 'function', function: { name: 'get_person', arguments: JSON.stringify({ id: 'henrik' }) },
    }));
    return makeSSE([{ choices: [{ delta: { tool_calls: tcs } }] }]);
  }
  assert.equal(body.tool_choice, 'none');
  return makeSSE([{ choices: [{ delta: { content: 'Synthesized cleanly after tool budget cap.' } }] }]);
});
assert(evC.filter((e) => e.type === 'delta').map((e) => e.text).join('').includes('Synthesized cleanly'));

// Scenario D: Tool-calling step AbortError falls through to recovery synthesis cleanly
let dStep = 0;
const evD = await runAsk(async (_url, opts) => {
  dStep++;
  const body = JSON.parse(opts.body);
  if (dStep === 1) {
    return makeSSE([{ choices: [{ delta: { tool_calls: [{ index: 0, id: 'd_1', type: 'function', function: { name: 'get_stats', arguments: '{}' } }] } }] }]);
  }
  if (dStep === 2) {
    const err = new Error('The operation was aborted');
    err.name = 'AbortError';
    throw err;
  }
  assert.equal(body.tools, undefined);
  return makeSSE([{ choices: [{ delta: { content: 'Recovered cleanly after tool-step timeout.' } }] }]);
});
assert(evD.filter((e) => e.type === 'delta').map((e) => e.text).join('').includes('Recovered cleanly'));
assert(evD.some((e) => e.type === 'done'));

fs.rmSync(tmp, { recursive: true, force: true });
console.log('ask.test.mjs passed');
