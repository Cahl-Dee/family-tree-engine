// Synthetic adversarial regression tests for bugs discovered during independent audit.
// 100% synthetic data, no network calls.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ft-ask-reg-'));
fs.cpSync(path.join(root, 'api'), path.join(tmp, 'api'), { recursive: true });
fs.copyFileSync(path.join(root, 'api/_privacy.default.json'), path.join(tmp, 'api/_privacy.json'));

const SYNTHETIC = {
  N: {
    alex: {
      n: 'Alex Rivera',
      g: 0,
      lv: 1,
      b: 1995,
      bp: 'New York, United States',
      pl: 'New York',
      pa: [['sam', 'confirmed'], ['clara', 'confirmed']],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: [],
      pub: 0,
      ev: [],
      hasImg: 1,
      medCnt: 1,
    },
    kid_leo: {
      n: 'Leo Rivera',
      fn: 'Leo',
      g: -1,
      lv: 1,
      u13: 1,
      pa: [['alex', 'confirmed']],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: [],
      pub: 0,
      ev: [],
    },
    sam: {
      n: 'Samuel Rivera',
      g: 1,
      lv: 0,
      x: 'm',
      b: 1960,
      d: 2020,
      bp: 'Naples, Italy',
      pl: 'Naples',
      pa: [['henrik', 'confirmed']],
      sp: [],
      sb: [],
      no: [],
      on: [],
      cr: [{ role: 'Baker', org: 'Rivera Bakery', place: 'Brooklyn, New York, United States', years: '1985-2015' }],
      s: ['s1'],
      pub: 0,
      ev: [],
      hasImg: 1,
      medCnt: 1,
    },
    clara: {
      n: 'Clara Mendez',
      g: 1,
      lv: 0,
      x: 'f',
      b: 1962,
      d: 2019,
      bp: 'Chicago, Illinois, United States',
      pl: 'Chicago',
      pa: [],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: ['s1'],
      pub: 0,
      ev: [],
    },
    henrik: {
      n: 'Henrik Bauer',
      g: 2,
      lv: 0,
      b: 1845,
      d: 1930,
      bp: 'Munich, Bavaria, Germany',
      pl: 'Munich',
      pa: [['friedrich', 'confirmed'], ['wilhelmina', 'confirmed']],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: ['s1'],
      pub: 0,
      ev: [],
      hasImg: 1,
      medCnt: 1,
    },
    friedrich: {
      n: 'Friedrich Bauer',
      g: 3,
      lv: 0,
      b: 1815,
      d: 1885,
      bp: 'Munich, Bavaria, Germany',
      pl: 'Munich',
      pa: [],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: [],
      pub: 0,
      ev: [],
    },
    wilhelmina: {
      n: 'Wilhelmina Brandt',
      g: 3,
      lv: 0,
      b: 1818,
      d: 1890,
      bp: 'Nuremberg, Bavaria, Germany',
      pl: 'Nuremberg',
      pa: [],
      sp: [],
      sb: [],
      no: [],
      on: [],
      s: [],
      pub: 0,
      ev: [],
    },
  },
  S: {
    s1: { t: '1900 Synthetic Census', u: 'https://example.org/census' },
  },
};

fs.writeFileSync(path.join(tmp, 'api/_tree_data.json'), JSON.stringify(SYNTHETIC));
fs.writeFileSync(path.join(tmp, 'api/_annotations.json'), JSON.stringify({}));
fs.writeFileSync(path.join(tmp, 'api/_stories.json'), JSON.stringify({}));
fs.writeFileSync(path.join(tmp, 'api/_research.json'), JSON.stringify({}));
fs.writeFileSync(
  path.join(tmp, 'api/_config.json'),
  JSON.stringify({ root_ids: ['alex'], family_name: 'Rivera Family Tree', admin_name: 'Admin', ask_name: 'Tory' })
);

const require = createRequire(path.join(tmp, 'x.js'));
const tree = require('./api/_tree.js');
const auth = require('./api/_auth.js');
const ask = require('./api/ask.js');

process.env.SESSION_SECRET = 'reg-secret-0123456789abcdef';
process.env.ALLOWED_EMAILS = 'reg@example.com';
process.env.AI_BASE_URL = 'https://mock.invalid/v1';
process.env.AI_API_KEY = 'sk-mock';
process.env.AI_MODEL = 'mock-model';
delete process.env.THE_GRID_AI_API_KEY;

const token = auth.signToken(
  { email: 'reg@example.com', exp: Math.floor(Date.now() / 1000) + 3600 },
  process.env.SESSION_SECRET
);

function makeSSE(chunks) {
  const lines = chunks.map((c) => `data: ${JSON.stringify(c)}\n\n`).join('') + 'data: [DONE]\n\n';
  return new Response(
    new ReadableStream({
      start(ctrl) {
        ctrl.enqueue(new TextEncoder().encode(lines));
        ctrl.close();
      },
    }),
    { status: 200, headers: { 'content-type': 'text/event-stream' } }
  );
}

async function runAsk(fetchImpl, body) {
  ask._resetRateLimit();
  const orig = globalThis.fetch;
  globalThis.fetch = fetchImpl;
  const events = [];
  const req = {
    method: 'POST',
    headers: { cookie: `${auth.SESSION_COOKIE}=${encodeURIComponent(token)}` },
    body,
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
    status(c) {
      this.statusCode = c;
      return { json: (j) => { this.jsonBody = j; } };
    },
  };
  try {
    await ask(req, res);
  } finally {
    globalThis.fetch = orig;
  }
  return events;
}

test('u13 redaction in getAncestors, getDescendants, and getStats root/person objects', () => {
  const anc = tree.getAncestors({ id: 'kid_leo' }, 'alex');
  assert.equal(anc.root.id, null, 'getAncestors.root.id must be null for u13');
  assert.equal(anc.root.name, 'Leo', 'getAncestors.root.name must expose first name only for u13');

  const desc = tree.getDescendants({ id: 'kid_leo' }, 'alex');
  assert.equal(desc.root.id, null, 'getDescendants.root.id must be null for u13');
  assert.equal(desc.root.name, 'Leo', 'getDescendants.root.name must expose first name only for u13');

  const st = tree.getStats({ id: 'kid_leo' }, 'alex');
  assert.equal(st.person.id, null, 'getStats.person.id must be null for u13');
  assert.equal(st.person.name, 'Leo', 'getStats.person.name must expose first name only for u13');
});

test('collectRichCards suppresses adult-relative photo card on u13 "look like" queries', () => {
  const th = [{ name: 'get_person', args: { id: 'alex' }, result: tree.getPerson({ id: 'alex' }, 'alex', 'en') }];
  const rc = tree.collectRichCards(th, 'en', {
    question: 'What does Leo look like?',
    replyText: 'Leo is a child under 13, so photos are kept private.',
  });
  assert.deepEqual(rc.cards, [], `Expected no rich cards for u13 query, got: ${JSON.stringify(rc.cards)}`);
});

test('ask handler does not mislabel fallback viewerId with u13 first name when body.me is u13', async () => {
  let capturedSystem = '';
  await runAsk(
    async (_url, opts) => {
      capturedSystem = JSON.parse(opts.body).messages[0].content;
      return makeSSE([{ choices: [{ delta: { content: 'Viewing as [[alex|Alex Rivera]].' }, finish_reason: 'stop' }] }]);
    },
    { me: 'kid_leo', lang: 'en', messages: [{ role: 'user', text: 'Who am I?' }] }
  );
  assert(
    !/viewing the tree as:\s*Leo\s*\(id:\s*"alex"\)/i.test(capturedSystem),
    `systemText mislabeled alex as Leo: ${capturedSystem.slice(0, 400)}`
  );
});

test('getStats walkHeritage preserves homeland country for homeland-born individuals instead of 100% Unknown', () => {
  const st = tree.getStats({ id: 'henrik' }, 'alex');
  const germany = st.heritage_breakdown.find((x) => x.country === 'Germany');
  assert(germany && germany.pct === 100, `Expected 100% Germany for Henrik Bauer, got: ${JSON.stringify(st.heritage_breakdown)}`);
});

test('collectRichCards does not emit a map card on non-spatial lifespan duration questions ("How long did X live?")', () => {
  const th = [{ name: 'get_person', args: { id: 'henrik' }, result: tree.getPerson({ id: 'henrik' }, 'alex', 'en') }];
  const rc = tree.collectRichCards(th, 'en', {
    question: 'How long did Henrik Bauer live?',
    replyText: '[[henrik|Henrik Bauer]] lived 85 years (1845–1930).',
  });
  assert(!rc.cards.some((c) => c.type === 'map'), `Unexpected map card on lifespan query: ${JSON.stringify(rc.cards)}`);
});

test('collectRichCards includes mentioned settlement/career pin alongside origin birthplace on emigration/settlement query', () => {
  const th = [{ name: 'get_person', args: { id: 'sam' }, result: tree.getPerson({ id: 'sam' }, 'alex', 'en') }];
  const rc = tree.collectRichCards(th, 'en', {
    question: 'Where did Samuel Rivera emigrate from and settle?',
    replyText: '[[sam|Samuel Rivera]] was born in Naples, Italy, and settled in Brooklyn, New York where he ran Rivera Bakery.',
  });
  const mapC = rc.cards.find((c) => c.type === 'map');
  const blob = JSON.stringify(mapC || {});
  assert(mapC && /Naples/i.test(blob) && /Brooklyn/i.test(blob), `Expected both Naples and Brooklyn on map card, got: ${blob}`);
});

test('stripUnsolicitedInvites does not wipe out factual prose in single-sentence or single-newline non-gap replies', async () => {
  let step = 0;
  const events = await runAsk(
    async () => {
      step++;
      if (step === 1) {
        return makeSSE([{
          choices: [{
            delta: {
              tool_calls: [{ index: 0, id: 'c1', type: 'function', function: { name: 'get_person', arguments: '{"id":"henrik"}' } }],
            },
            finish_reason: 'tool_calls',
          }],
        }]);
      }
      if (step === 2) {
        return makeSSE([{
          choices: [{
            delta: {
              content: '[[henrik|Henrik Bauer]] was born in Munich in 1845, and if you have family photos please share them with Admin.',
            },
            finish_reason: 'stop',
          }],
        }]);
      }
      return makeSSE([{ choices: [{ delta: { content: '' }, finish_reason: 'stop' }] }]);
    },
    { me: 'alex', lang: 'en', researchOn: false, messages: [{ role: 'user', text: 'When was Henrik Bauer born?' }] }
  );
  const txt = events.filter((e) => e.type === 'delta').map((e) => e.text).join('');
  assert(txt.includes('Munich') && txt.includes('1845'), `Factual clause was wiped out: ${txt}`);
  assert(!/share them with Admin/i.test(txt), `Invite was not stripped: ${txt}`);
});

test.after(() => {
  fs.rmSync(tmp, { recursive: true, force: true });
});
