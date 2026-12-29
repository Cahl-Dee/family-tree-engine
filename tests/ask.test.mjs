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
    sam: { n: 'Samuel Edward Rivera', g: 1, lv: 0, b: 1960, d: 2020, bp: 'Edwards, Illinois, United States', pl: 'Edwards', pa: [['henrik', 'confirmed']], sp: [], sb: [], no: ['Worked as a civil engineer.'], on: [{ name: 'Sam Rivera' }], cr: [{ role: 'Civil Engineer', org: 'Metro Transit', years: '1985-2015', summary: 'Designed bridges.' }], s: ['s1'], pub: 0, ev: [] },
    clara: { n: 'Clara Mendez', g: 1, lv: 0, b: 1924, bd: '15 October 1924', d: 2019, dd: '10 February 2019', bp: 'Brooklyn, New York, United States', pl: 'Brooklyn', pa: [['bound_anc', 'confirmed'], ['missing_d', 'confirmed']], sp: [], sb: [], no: [], on: [], nw: [{ title: 'Community Baker Honored', publication: 'Brooklyn Eagle', date: '1988', summary: 'Ran a bakery for 40 years.' }], s: ['s1'], pub: 0, ev: [], hasImg: 1, medCnt: 3 },
    bound_anc: { n: 'Giovanni Bound', g: 2, lv: 0, b: 1717, bt: 'c. 1717', d: 1817, dt: 'before 1817', bp: 'Padula, Italy', pl: 'Padula', pa: [], sp: [], sb: [], no: [], on: [], s: [], pub: 0, ev: [] },
    missing_d: { n: 'Alex MissingDeath', g: 2, lv: 0, b: 1880, bt: '1880', bp: 'Italy', pl: 'Italy', pa: [], sp: [], sb: [], no: [], on: [], s: [], pub: 0, ev: [] },
    henrik: { n: 'Henrik Bauer', g: 2, lv: 0, b: 1845, d: 1930, bp: 'Letzlingen, Prussia, Germany', pl: 'Letzlingen', bur: 'Oak Hill Cemetery', pa: [], sp: [], sb: [], no: ['Served in the 1866 Austro-Prussian War as a royal guard.'], on: [{ name: 'Heinrich Bauer' }], cr: [{ role: 'Prussian Army Royal Guard', years: '1866', summary: 'Fought in 1866.' }], s: ['s1'], pub: 0, ev: [[1870, 'Migration', '1870', 'New York, USA', 'Prussia, Germany']], hasImg: 1, medCnt: 2 },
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

// Careers, news, migrations, photos, namesakes, pre-1776, brick walls, living filter
assert.equal(stats.verified_before_1776, 1);
assert.equal(stats.photographed_ancestors_count, 2);
assert.equal(stats.total_media_items_in_line, 5);
assert.equal(stats.total_documented_migrations, 1);
assert.equal(stats.documented_migrations[0].from, 'Prussia, Germany');
assert.equal(stats.namesakes.count, 1);
assert.deepEqual(stats.name_variations.map((p) => p.id).sort(), ['henrik', 'sam']);
assert.equal(stats.namesakes.earliest.id, 'missing_d');
assert.equal(stats.careers_summary.ancestors_with_careers, 2);
assert.equal(stats.careers_summary.military_veterans_count, 1);
assert.equal(stats.careers_summary.earliest_documented_career.id, 'henrik');
assert.equal(stats.news_summary.ancestors_in_news, 1);
assert.equal(stats.news_summary.total_articles, 1);
assert(!stats.top_towns.some(([t]) => t === 'Italy'), 'top_towns must skip broad country placeholders');

const newsSearch = tree.searchPeople({ query: 'bakery' }, 'alex');
assert.equal(newsSearch.total_matches, 1);
assert.equal(newsSearch.people[0].id, 'clara');
assert(newsSearch.people[0].match_snippets.some((s) => s.startsWith('News:')));

const careerSearch = tree.searchPeople({ query: 'Metro Transit' }, 'alex');
assert.equal(careerSearch.total_matches, 1);
assert.equal(careerSearch.people[0].id, 'sam');
assert(careerSearch.people[0].match_snippets.some((s) => s.startsWith('Career:')));

const livingOnly = tree.searchPeople({ living_only: true }, 'alex');
assert.deepEqual(livingOnly.people.map((p) => p.id), ['alex']);

const claraFull = tree.getPerson({ id: 'clara' }, 'alex');
assert.equal(claraFull.news.length, 1);
const henrikFull = tree.getPerson({ id: 'henrik' }, 'alex');
assert.equal(henrikFull.careers.length, 1);
assert.equal(henrikFull.life_events[0].origin, 'Prussia, Germany');

assert.equal(tree.getAncestors({ id: 'alex', has_photo: true }, 'alex').total_matching_ancestors, 2);
assert.equal(tree.getAncestors({ id: 'alex', has_career: true }, 'alex').total_matching_ancestors, 2);
assert.equal(tree.getAncestors({ id: 'alex', has_news: true }, 'alex').total_matching_ancestors, 1);
assert.equal(tree.getAncestors({ id: 'alex', has_migration: true }, 'alex').total_matching_ancestors, 1);
assert.equal(tree.getAncestors({ id: 'alex', missing_parents: true }, 'alex').total_matching_ancestors, 3);
assert.equal(tree.getAncestors({ id: 'alex', born_to: 1775, confirmed_only: true }, 'alex').total_matching_ancestors, 1);
const byKids = tree.getAncestors({ id: 'alex', sort_by: 'children' }, 'alex');
assert(byKids.ancestors.length > 0 && byKids.ancestors[0].children_count >= 1);

// 2. Ask handler loop, budget, recovery pass, provider routing, and SSE error handling
process.env.SESSION_SECRET = 'x'.repeat(40);
process.env.ALLOWED_EMAILS = 'alex@example.com:alex';
delete process.env.AI_GATEWAY_API_KEY;
delete process.env.AI_BASE_URL;
delete process.env.AI_API_KEY;
delete process.env.AI_MODEL;
delete process.env.THE_GRID_AI_MODEL;
process.env.THE_GRID_AI_API_KEY = 'test-grid-key';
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

async function runAsk(mockFetch, messages = [{ role: 'user', text: 'Did any relatives fight on opposing sides?' }]) {
  const orig = globalThis.fetch;
  globalThis.fetch = mockFetch;
  const events = [];
  const req = {
    method: 'POST',
    headers: { cookie: `${auth.SESSION_COOKIE}=${encodeURIComponent(sessionToken)}` },
    body: { me: 'alex', lang: 'en', messages },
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
const evA = await runAsk(async (url, opts) => {
  assert.equal(url, 'https://api.thegrid.ai/v1/chat/completions');
  assert.equal(opts.headers.Authorization, 'Bearer test-grid-key');
  const body = JSON.parse(opts.body);
  assert.equal(body.model, 'text-prime');
  assert(!('providerOptions' in body));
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

// Scenario E: final synthesis times out after the tool budget -> recovery pass still answers
const toolCall = (n) => makeSSE([{ choices: [{ delta: { tool_calls: Array.from({ length: n }, (_, i) => ({ index: i, id: `e_${i}`, type: 'function', function: { name: 'get_person', arguments: '{"id":"henrik"}' } })) } }] }]);
const abortError = () => Object.assign(new Error('The operation was aborted'), { name: 'AbortError' });
const textOf = (events) => events.filter((e) => e.type === 'delta').map((e) => e.text).join('');
let eStep = 0;
const evE = await runAsk(async (_url, opts) => {
  eStep++;
  assert.equal(JSON.parse(opts.body).reasoning_effort, 'low');
  if (eStep === 1) return toolCall(20);
  if (eStep === 2) throw abortError();
  return makeSSE([{ choices: [{ delta: { content: 'Answered on the second try.' } }] }]);
});
assert.equal(textOf(evE), 'Answered on the second try.');
assert(!evE.some((e) => e.type === 'error'));

// Scenario F: an answer that stops mid-way is kept and marked as cut off
const evF = await runAsk(async () => makeSSE([{ choices: [{ delta: { content: 'Half an ans' }, finish_reason: 'length' }] }]));
assert(textOf(evF).startsWith('Half an ans') && textOf(evF).includes('cut off'));

// Scenario G: a highlighted passage reaches the model along with the question
let sent;
await runAsk(async (_url, opts) => {
  sent = JSON.parse(opts.body).messages.at(-1).content;
  return makeSSE([{ choices: [{ delta: { content: 'ok' } }] }]);
}, [{ role: 'user', text: 'Were these clerk errors?', quote: { label: 'Chapter "1"', text: 'Eleven spellings.' } }]);
assert(sent.includes('<passage>\nEleven spellings.\n</passage>') && sent.endsWith('Were these clerk errors?') && sent.includes('from "Chapter  1 "'));

// Scenario H: an answer still being written outlives the wait-to-start limit (timers run 100x faster here)
const realSetTimeout = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms, ...rest) => realSetTimeout(fn, ms / 100, ...rest);
const evH = await runAsk(async (_url, opts) => {
  const enc = new TextEncoder();
  const part = (content) => enc.encode(`data: ${JSON.stringify({ choices: [{ delta: { content } }] })}\n\n`);
  return new Response(new ReadableStream({
    start(c) {
      opts.signal.addEventListener('abort', () => c.error(abortError()));
      c.enqueue(part('Long '));
      realSetTimeout(() => { try { c.enqueue(part('answer.')); c.close(); } catch {} }, 440);
    },
  }), { headers: { 'content-type': 'text/event-stream' } });
});
globalThis.setTimeout = realSetTimeout;
assert.equal(textOf(evH), 'Long answer.');

// Scenario I: Custom OpenAI-compatible provider fallback requires all three vars
delete process.env.THE_GRID_AI_API_KEY;
process.env.AI_BASE_URL = 'https://custom.example.com/v1/';
process.env.AI_API_KEY = 'custom-key';
// Missing AI_MODEL -> fails closed with 503
{
  const res = {
    setHeader() {},
    status(c) { this.statusCode = c; return { json: (j) => { this.jsonBody = j; } }; },
  };
  await ask(
    {
      method: 'POST',
      headers: { cookie: `${auth.SESSION_COOKIE}=${encodeURIComponent(sessionToken)}` },
      body: { me: 'alex', lang: 'en', messages: [{ role: 'user', text: 'Hello' }] },
    },
    res
  );
  assert.equal(res.statusCode, 503);
}
process.env.AI_MODEL = 'custom-model';
const evI = await runAsk(async (url, opts) => {
  assert.equal(url, 'https://custom.example.com/v1/chat/completions');
  assert.equal(opts.headers.Authorization, 'Bearer custom-key');
  const body = JSON.parse(opts.body);
  assert.equal(body.model, 'custom-model');
  return makeSSE([{ choices: [{ delta: { content: 'Answered via custom endpoint.' } }] }]);
});
assert(textOf(evI).includes('Answered via custom endpoint.'));

fs.rmSync(tmp, { recursive: true, force: true });
console.log('ask.test.mjs passed');
