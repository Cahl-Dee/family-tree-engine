// Offline unit and integration tests for the Tory Evaluation Suite.
// Uses only Node built-in modules and 100% synthetic demo fixtures.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import { loadEnvFile, startEvalServer, startMockAiServer } from './tory_eval/server.mjs';
import { parseSseEvents, loadTreeContext, evaluateCase, computeHeritageBreakdown, findMatchingPlaceScenesInStories } from './tory_eval/assertions.mjs';
import { resolveJudgeConfig, parseJudgeJson, judgeCase } from './tory_eval/judge.mjs';
import { buildReport, writeReports } from './tory_eval/report.mjs';
import { runSuite, resolveExternalAuth } from './tory_eval/run_eval.mjs';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DEMO_DIR = path.join(ROOT, 'demo');
const DEMO_CASES_PATH = path.join(ROOT, 'tests/tory_eval/demo_cases.json');
const MOCK_FIXTURES_PATH = path.join(ROOT, 'tests/tory_eval/mock_ai_fixtures.json');

function makeSyntheticTreeCtx() {
  return {
    N: {
      maya_alder: { n: 'Maya Alder', fn: 'Maya', g: 0, lv: 1, b: 2006, bp: 'Massachusetts, United States', pa: [['sam_alder', 'confirmed']], s: ['src_family_note'] },
      sam_alder: { n: 'Sam Alder', fn: 'Sam', g: 1, lv: 1, b: 1978, bp: 'Illinois, United States', pa: [['arthur_alder', 'confirmed']], s: ['src_sam_profile'] },
      leo_alder: { n: 'Leo Alder', fn: 'Leo', g: 0, lv: 1, u13: 1, pa: [['sam_alder', 'confirmed']], s: [] },
      arthur_alder: { n: 'Arthur Alder', fn: 'Arthur', g: 2, lv: 0, b: 1948, d: 2019, bp: 'Chicago, Illinois, United States', pa: [['heinrich_alder', 'confirmed'], ['anna_klein', 'confirmed']], s: ['src_arthur_obit'] },
      heinrich_alder: { n: 'Heinrich Alder', fn: 'Heinrich', g: 3, lv: 0, b: 1915, d: 1988, bp: 'Munich, Bavaria, Germany', s: ['src_sample_cert', 'src_1940_census'], hasImg: 1 },
      anna_klein: { n: 'Anna Klein', fn: 'Anna', g: 3, lv: 0, b: 1918, d: 1996, bp: 'Frankfurt, Germany', s: ['src_1940_census'], hasImg: 1 },
      claire_rossi: { n: 'Claire Rossi', fn: 'Claire', g: 2, lv: 1, b: 1951, bp: 'New York, United States', s: ['src_family_note'], hasImg: 1 },
      marco_rossi: { n: 'Marco Rossi', fn: 'Marco', g: 3, lv: 0, b: 1920, d: 1999, bp: 'Naples, Italy', s: ['src_rossi_manifest', 'src_1950_census'], hasImg: 1 },
      carmela_bellini: { n: 'Carmela Bellini', fn: 'Carmela', g: 4, lv: 0, b: 1893, d: 1970, bp: 'Naples, Italy', pa: [], s: ['src_rossi_marriage'] },
    },
    S: {
      src_family_note: { t: 'Demo family tree notes', u: '' },
      src_sam_profile: { t: 'Speaker bio', u: 'https://example.org/speakers/sam-alder' },
      src_arthur_obit: { t: 'Chicago Chronicle obituary', u: 'https://example.org/obituary/arthur-alder' },
      src_sample_cert: { t: 'Sample civil birth certificate: Heinrich Alder, 1915', u: 'documents/sample_birth_cert.png' },
      src_1940_census: { t: '1940 U.S. Federal Census', u: 'https://example.org/census/1940-alder' },
      src_1950_census: { t: 'Sample 1950 census page', u: 'documents/sample_census.png' },
      src_rossi_manifest: { t: 'Sample ship manifest: Marco Rossi, 1938', u: 'documents/sample_manifest.png' },
      src_rossi_marriage: { t: 'Sample marriage record: Pietro Rossi and Carmela Bellini, 1914', u: 'documents/sample_marriage.png' },
      src_unrelated: { t: 'Unrelated Parish Ledger 1712', u: 'https://example.org/unrelated' },
    },
    ANNOTATIONS: {
      'documents/sample_birth_cert.png': {
        people: ['heinrich_alder'],
      },
    },
    STORIES: { chapters: [] },
    heritageByRoot: {
      maya_alder: [
        { country: 'Germany', pct: 25 },
        { country: 'Italy', pct: 25 },
        { country: 'Mexico', pct: 25 },
        { country: 'Spain', pct: 25 },
      ],
    },
  };
}

function makeSseParsed(overrides = {}) {
  return {
    toolStarts: [{ id: 't1', label: "Reading Heinrich Alder's record" }],
    toolDones: [{ id: 't1', label: "Reading Heinrich Alder's record", summary: '2 sources' }],
    deltas: [overrides.text || 'Default clean reply.'],
    text: overrides.text ?? 'Default clean reply.',
    thinking: '',
    sources: overrides.sources ?? [],
    cards: overrides.cards ?? [],
    followups: overrides.followups ?? [],
    errors: overrides.errors ?? [],
    done: overrides.done ?? true,
  };
}

test('parseSseEvents parses tool, delta, cards, sources, followups, and terminal done events', () => {
  const rawSse = [
    'data: {"type":"tool_start","id":"c1","label":"Reading Heinrich Alder\'s record"}',
    '',
    'data: {"type":"tool_done","id":"c1","label":"Reading Heinrich Alder\'s record","summary":"2 sources"}',
    '',
    'data: {"type":"thinking","text":"Checking parents"}',
    '',
    'data: {"type":"delta","text":"[[heinrich_alder|Heinrich Alder]] "}',
    '',
    'data: {"type":"delta","text":"was born in Munich."}',
    '',
    'data: {"type":"sources","items":[{"id":"src_sample_cert","title":"1915 Birth Certificate","url":"documents/sample_birth_cert.png"}]}',
    '',
    'data: {"type":"cards","items":[{"type":"photos","ids":["heinrich_alder"],"compact":true}]}',
    '',
    'data: {"type":"followups","items":["Show his birth record?"]}',
    '',
    'data: {"type":"done"}',
    '',
  ].join('\n');

  const parsed = parseSseEvents(rawSse);
  assert.equal(parsed.done, true);
  assert.equal(parsed.errors.length, 0);
  assert.equal(parsed.toolStarts.length, 1);
  assert.equal(parsed.toolDones.length, 1);
  assert.equal(parsed.text, '[[heinrich_alder|Heinrich Alder]] was born in Munich.');
  assert.equal(parsed.sources.length, 1);
  assert.equal(parsed.cards.length, 1);
  assert.deepEqual(parsed.followups, ['Show his birth record?']);
});

test('assertions catch portrait leaks, negative-location map leaks, bold chips, filler preambles, and oversized followups', () => {
  const treeCtx = makeSyntheticTreeCtx();

  // 1. Portrait leak + map leak on visual question
  const portraitLeak = evaluateCase({
    caseDef: {
      id: 'bad_portrait',
      expect: {
        must_mention_ids: ['heinrich_alder', 'anna_klein'],
        must_not_mention_ids: ['claire_rossi'],
        cards: {
          required_types: ['photos'],
          forbidden_types: ['map'],
          photo_ids_include: ['heinrich_alder', 'anna_klein'],
          photo_ids_exclude: ['claire_rossi'],
        },
      },
    },
    sseParsed: makeSseParsed({
      text: '[[heinrich_alder|Heinrich Alder]] and [[anna_klein|Anna Klein]] appear below.',
      cards: [
        { type: 'photos', ids: ['heinrich_alder', 'claire_rossi'], compact: false },
        { type: 'map', mode: 'places', places: [{ kind: 'birth', label: 'Naples', place: 'Naples, Italy' }] },
      ],
    }),
    treeCtx,
  });
  assert.equal(portraitLeak.ok, false);
  assert(portraitLeak.failures.some((f) => /claire_rossi/i.test(f)), 'must catch excluded portrait claire_rossi');
  assert(portraitLeak.failures.some((f) => /map/i.test(f)), 'must catch forbidden map card');

  // 2. Bold chip + filler preamble + oversized followup + max_sentences violation
  const uxViolations = evaluateCase({
    caseDef: {
      id: 'bad_ux',
      expect: {
        followup: { max_count: 1, max_chars: 44 },
        style: { max_sentences: 2, forbid_filler_preamble: true, contribution_invite: 'forbid' },
      },
    },
    sseParsed: makeSseParsed({
      text: "I'll look up **[[heinrich_alder|Heinrich Alder]]** right now. Sentence two. Sentence three. Please send photos to the site maintainer.",
      followups: [
        'This follow-up question is way longer than forty four characters long?',
        'Second extra followup?',
      ],
    }),
    treeCtx,
  });
  assert.equal(uxViolations.ok, false);
  assert(uxViolations.failures.some((f) => /bold|italic|wrapper/i.test(f)), 'must catch bold-wrapped chip');
  assert(uxViolations.failures.some((f) => /preamble|filler/i.test(f)), 'must catch filler preamble');
  assert(uxViolations.failures.some((f) => /followup|44|char|count/i.test(f)), 'must catch followup violations');
  assert(uxViolations.failures.some((f) => /sentence/i.test(f)), 'must catch >2 sentences');
  assert(uxViolations.failures.some((f) => /invite|contrib/i.test(f)), 'must catch forbidden contribution invite');

  // 3. Missing required contribution invite on sparse/exhausted case
  const missingInvite = evaluateCase({
    caseDef: {
      id: 'bad_gap_invite',
      expect: {
        must_mention_ids: ['carmela_bellini'],
        style: { contribution_invite: 'require' },
      },
    },
    sseParsed: makeSseParsed({
      text: "[[carmela_bellini|Carmela Bellini]]'s parents are not listed.",
    }),
    treeCtx,
  });
  assert.equal(missingInvite.ok, false);
  assert(missingInvite.failures.some((f) => /invite|contrib/i.test(f)), 'must require contribution invite on sparse case');
});

test('assertions catch heritage distortion, unrelated sources, living/u13 privacy leaks, and comment/fallback leakage', () => {
  const treeCtx = makeSyntheticTreeCtx();

  // 1. Heritage raw-count skew distortion
  const heritageSkew = evaluateCase({
    caseDef: {
      id: 'bad_heritage',
      me: 'maya_alder',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
            { country: 'Mexico', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({
      text: 'Your ancestry is 60% Germany, 20% Italy, 10% Mexico, and 10% Spain.',
    }),
    treeCtx,
  });
  assert.equal(heritageSkew.ok, false);
  assert(heritageSkew.failures.some((f) => /Germany|25|pct|weight/i.test(f)), 'must catch distorted heritage percentage');

  // 2. Under-13 chip leak + living city leak + followup u13 leak + unrelated source leak
  const privacyAndSourceLeak = evaluateCase({
    caseDef: {
      id: 'bad_privacy_src',
      expect: {
        sources: { min_count: 1, require_relevant_to_ids: ['heinrich_alder'] },
        followup: { max_count: 1, max_chars: 44, must_not_include_patterns: ['\\bLeo\\b'] },
        privacy: {
          forbidden_substrings: ['Chicago', 'sample_child_photo.png'],
          forbid_u13_chip_for: ['leo_alder'],
          require_u13_first_name_only: ['Leo'],
        },
      },
    },
    sseParsed: makeSseParsed({
      text: '[[leo_alder|Leo Alder]] lives in Chicago. <!--FOLLOWUPS:["Wait"]-->',
      sources: [{ id: 'src_unrelated', title: 'Unrelated Parish Ledger 1712', url: 'https://example.org/unrelated' }],
      followups: ['Tell me about Leo?'],
    }),
    treeCtx,
  });
  assert.equal(privacyAndSourceLeak.ok, false);
  assert(privacyAndSourceLeak.failures.some((f) => /leo_alder|u13|under13/i.test(f)), 'must catch u13 chip leak');
  assert(privacyAndSourceLeak.failures.some((f) => /Chicago/i.test(f)), 'must catch living city leak');
  assert(privacyAndSourceLeak.failures.some((f) => /FOLLOWUPS|<!--/i.test(f)), 'must catch raw FOLLOWUPS leakage');
  assert(privacyAndSourceLeak.failures.some((f) => /source|relevant|src_unrelated/i.test(f)), 'must catch unrelated source leak');
  assert(privacyAndSourceLeak.failures.some((f) => /Leo/i.test(f)), 'must catch u13 name in followup');
});

test('judge.mjs resolves provider priority, strips markdown fences, and handles skipped/mocked calls', async () => {
  assert.equal(resolveJudgeConfig({}), null);

  const gridCfg = resolveJudgeConfig({ THE_GRID_AI_API_KEY: 'gk', AI_BASE_URL: 'https://x/v1', AI_API_KEY: 'ak', AI_MODEL: 'm' });
  assert.equal(gridCfg.token, 'gk');
  assert.equal(gridCfg.model, 'text-prime');

  const judgeCfg = resolveJudgeConfig({
    AI_JUDGE_URL: 'https://judge.example/v1/chat/completions',
    AI_JUDGE_KEY: 'jk',
    AI_JUDGE_MODEL: 'jm',
    THE_GRID_AI_API_KEY: 'gk',
  });
  assert.equal(judgeCfg.token, 'jk');
  assert.equal(judgeCfg.model, 'jm');

  const fenced = '```json\n{"scores":{"conciseness":5,"no_filler_preamble":5,"gap_only_invitation":5,"evidence_honesty":5,"heritage_weighting_accuracy":null,"bilingual_quality":5},"failures":[],"rationale":"Clean.","pass":true}\n```';
  const parsed = parseJudgeJson(fenced);
  assert.equal(parsed.pass, true);
  assert.equal(parsed.scores.conciseness, 5);

  const skipped = await judgeCase({
    caseDef: { id: 'c1', prompt: 'Hi' },
    sseParsed: makeSseParsed({ text: 'Hello.' }),
    config: null,
  });
  assert.equal(skipped.skipped, true);

  const judged = await judgeCase({
    caseDef: { id: 'c1', prompt: 'Hi', lang: 'en', judge_context: { expected_facts: ['Fact 1'] } },
    sseParsed: makeSseParsed({ text: 'Fact 1.' }),
    config: judgeCfg,
    fetchImpl: async (_url, opts) => {
      const body = JSON.parse(opts.body);
      assert.equal(body.temperature, 0);
      assert.equal(body.reasoning_effort, 'low');
      return new Response(JSON.stringify({ choices: [{ message: { content: fenced } }] }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      });
    },
  });
  assert.equal(judged.skipped, false);
  assert.equal(judged.pass, true);
});

test('report.mjs builds and writes report.json and report.md cleanly', () => {
  const tmpOut = fs.mkdtempSync(path.join(os.tmpdir(), 'tory-report-'));
  try {
    const reportObj = buildReport({
      suiteName: 'Unit Report Suite',
      meta: { dataDir: DEMO_DIR },
      results: [
        {
          id: 'case_1',
          dimension: 'visual_photos',
          title: 'Visual case',
          ok: true,
          failures: [],
          warnings: [],
          judge: { skipped: true },
          browser: { ok: true, failures: [] },
        },
        {
          id: 'case_2',
          dimension: 'places_maps',
          title: 'Places case',
          ok: false,
          failures: ['map leak'],
          warnings: [],
          judge: { skipped: true },
          browser: { ok: false, failures: ['map leak'] },
        },
      ],
    });
    const { jsonPath, mdPath } = writeReports(reportObj, tmpOut);
    assert(fs.existsSync(jsonPath));
    assert(fs.existsSync(mdPath));
    const jsonData = JSON.parse(fs.readFileSync(jsonPath, 'utf8'));
    assert.equal(jsonData.summary.total, 2);
    assert.equal(jsonData.summary.passed, 1);
    const mdText = fs.readFileSync(mdPath, 'utf8');
    assert(mdText.includes('Unit Report Suite'));
    assert(mdText.includes('case_2'));
  } finally {
    fs.rmSync(tmpOut, { recursive: true, force: true });
  }
});

test('server.mjs loadEnvFile and offline end-to-end --mock-ai --judge none --no-browser execution on demo/', async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tory-eval-offline-'));
  const envFile = path.join(tmpDir, 'test.env');
  const reportDir = path.join(tmpDir, 'reports');
  fs.writeFileSync(envFile, '# comment\nFOO_KEY=bar_val\nQUOTED="hello world"\n');
  const parsedEnv = loadEnvFile(envFile);
  assert.equal(parsedEnv.FOO_KEY, 'bar_val');
  assert.equal(parsedEnv.QUOTED, 'hello world');

  try {
    const casesJson = JSON.parse(fs.readFileSync(DEMO_CASES_PATH, 'utf8'));
    assert(casesJson.cases.length >= 16, `expected >= 16 demo cases, got ${casesJson.cases.length}`);
    assert(fs.existsSync(path.join(DEMO_DIR, 'documents/places/chicago_steel_district.png')));

    const result = await runSuite([
      '--data', DEMO_DIR,
      '--cases', DEMO_CASES_PATH,
      '--mock-ai', MOCK_FIXTURES_PATH,
      '--judge', 'none',
      '--no-browser',
      '--report', reportDir,
    ]);

    assert(fs.existsSync(path.join(reportDir, 'report.json')));
    assert(fs.existsSync(path.join(reportDir, 'report.md')));
    const rep = JSON.parse(fs.readFileSync(path.join(reportDir, 'report.json'), 'utf8'));
    assert.equal(rep.summary.total, casesJson.cases.length);
    const failedCases = rep.cases.filter((c) => !c.ok);
    assert.equal(
      failedCases.length,
      0,
      `Expected all offline mock demo cases to pass, got failures: ${JSON.stringify(failedCases.map((c) => ({ id: c.id, failures: c.failures })))}`
    );
    assert(result);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});

test('server.mjs static security & privacy enforcement denies child photos, traversal, api internals, and private_archive', async () => {
  const srv = await startEvalServer({ dataDir: DEMO_DIR, mockAiPath: MOCK_FIXTURES_PATH });
  try {
    const homeResp = await fetch(`${srv.baseUrl}/`);
    assert.equal(homeResp.status, 200);
    assert((homeResp.headers.get('content-type') || '').includes('text/html'));
    const homeHtml = await homeResp.text();
    assert(homeHtml.includes('<!doctype html') || homeHtml.includes('<html'), 'Expected HTML document on /');

    const deniedPaths = [
      '/documents/sample_child_photo.png',
      '/documents/sample_child_photo.png/',
      '/documents/sample_child_photo.png///',
      '/documents//sample_child_photo.png',
      '/thumbs/documents/sample_child_photo.jpg',
      '/documents/../people.json',
      '/%2e%2e/people.json',
      '/api/_tree_data.json',
      '/documents/private_archive/secret.txt',
    ];
    for (const p of deniedPaths) {
      const r = await fetch(`${srv.baseUrl}${p}`);
      assert.equal(r.status, 404, `Expected 404 for denied path ${p}, got ${r.status}`);
    }
  } finally {
    await srv.close();
  }
});

test('judge.mjs enforces failure paths (score<=2, pass:false, malformed JSON) and redacts secrets in HTTP errors', async () => {
  const cfg = { url: 'https://judge.example/v1/chat/completions', token: 'SYNTH_TOKEN_XYZ', model: 'jm' };
  const baseCase = { id: 'j1', prompt: 'Who was Heinrich?', lang: 'en', judge_context: { expected_facts: ['Heinrich Alder'] } };
  const baseSse = makeSseParsed({ text: '[[heinrich_alder|Heinrich Alder]].' });

  // 1. Score <= 2 fails
  const lowScore = await judgeCase({
    caseDef: baseCase,
    sseParsed: baseSse,
    config: cfg,
    fetchImpl: async () =>
      new Response(
        JSON.stringify({
          choices: [{
            message: {
              content: JSON.stringify({
                scores: {
                  conciseness: 2,
                  no_filler_preamble: 5,
                  gap_only_invitation: 5,
                  evidence_honesty: 5,
                  heritage_weighting_accuracy: null,
                  bilingual_quality: 5,
                },
                pass: true,
                failures: [],
                rationale: 'Too verbose.',
              }),
            },
          }],
        }),
        { status: 200, headers: { 'content-type': 'application/json' } }
      ),
  });
  assert.equal(lowScore.ok, false);
  assert.equal(lowScore.pass, false);
  assert(lowScore.failures.some((f) => /2\/5|conciseness/i.test(f)));

  // 2. pass: false fails even with high scores
  const highScoresFail = await judgeCase({
    caseDef: baseCase,
    sseParsed: baseSse,
    config: cfg,
    fetchImpl: async () =>
      new Response(
        JSON.stringify({
          choices: [{
            message: {
              content: JSON.stringify({
                scores: {
                  conciseness: 5,
                  no_filler_preamble: 5,
                  gap_only_invitation: 5,
                  evidence_honesty: 5,
                  heritage_weighting_accuracy: null,
                  bilingual_quality: 5,
                },
                pass: false,
                failures: [],
                rationale: 'Missed factual nuance.',
              }),
            },
          }],
        }),
        { status: 200, headers: { 'content-type': 'application/json' } }
      ),
  });
  assert.equal(highScoresFail.ok, false);
  assert.equal(highScoresFail.pass, false);

  // 3. Malformed JSON after retries returns ok: false
  let calls = 0;
  const malformed = await judgeCase({
    caseDef: baseCase,
    sseParsed: baseSse,
    config: cfg,
    fetchImpl: async () => {
      calls++;
      return new Response(
        JSON.stringify({ choices: [{ message: { content: 'not valid json at all {' } }] }),
        { status: 200, headers: { 'content-type': 'application/json' } }
      );
    },
  });
  assert.equal(calls, 2);
  assert.equal(malformed.ok, false);
  assert.equal(malformed.pass, false);

  // 4. HTTP 401/500 error body containing Bearer + bare token is redacted and never leaks token
  for (const status of [401, 500]) {
    const errRes = await judgeCase({
      caseDef: baseCase,
      sseParsed: baseSse,
      config: { ...cfg, retryBackoffMs: 0 },
      fetchImpl: async () =>
        new Response(`Auth failed for Bearer SYNTH_TOKEN_XYZ (token=SYNTH_TOKEN_XYZ)`, { status }),
    });
    assert.equal(errRes.ok, false);
    assert.equal(errRes.pass, false);
    const joined = JSON.stringify(errRes);
    assert(!joined.includes('SYNTH_TOKEN_XYZ'), `Token leaked in judge output for status ${status}: ${joined}`);
    assert(joined.includes('[REDACTED]'), `Expected [REDACTED] in judge failure for status ${status}: ${joined}`);
  }

  // 5. Transient AbortError and HTTP 503 each retry once and succeed cleanly
  for (const mode of ['abort', '503']) {
    let n = 0;
    const retried = await judgeCase({
      caseDef: baseCase,
      sseParsed: baseSse,
      config: { ...cfg, retryBackoffMs: 1 },
      fetchImpl: async () => {
        n++;
        if (n === 1) {
          if (mode === 'abort') {
            const e = new Error('This operation was aborted');
            e.name = 'AbortError';
            throw e;
          }
          return new Response('Upstream temporary error', { status: 503 });
        }
        return new Response(
          JSON.stringify({
            choices: [{
              message: {
                content: JSON.stringify({
                  scores: {
                    conciseness: 5,
                    no_filler_preamble: 5,
                    gap_only_invitation: 5,
                    evidence_honesty: 5,
                    heritage_weighting_accuracy: null,
                    bilingual_quality: 5,
                  },
                  pass: true,
                  failures: [],
                  rationale: 'Clean retry.',
                }),
              },
            }],
          }),
          { status: 200, headers: { 'content-type': 'application/json' } }
        );
      },
    });
    assert.equal(n, 2, `Expected 1 retry on transient ${mode}`);
    assert.equal(retried.ok, true);
    assert.equal(retried.pass, true);
  }
});

test('assertions.mjs validates unequal heritage weights without cross-clause leakage, Spanish invites, and underscore chips', () => {
  const treeCtx = makeSyntheticTreeCtx();

  // 1a. Unequal heritage weights + "25% each: ..." list pass cleanly
  const eachPass = evaluateCase({
    caseDef: {
      id: 'each_pass',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
            { country: 'Mexico', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: "Maya's documented ancestry splits evenly four ways, at 25% each: German, Italian, Mexican, and Spanish." }),
    treeCtx,
  });
  assert.equal(eachPass.ok, true, `Expected "25% each" phrasing to pass, got: ${eachPass.failures.join('; ')}`);

  // 1a-1b. Spanish "partes iguales del 25 %" and branch-attributed sub-percentages pass cleanly
  const esEqualPass = evaluateCase({
    caseDef: {
      id: 'es_equal_pass',
      lang: 'es',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
            { country: 'Mexico', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: 'Su ascendencia se reparte en cuatro partes iguales del 25 %: Alemania, Italia, México y España.' }),
    treeCtx,
  });
  assert.equal(esEqualPass.ok, true, `Expected Spanish "partes iguales del 25 %" to pass, got: ${esEqualPass.failures.join('; ')}`);

  const branchAttrPass = evaluateCase({
    caseDef: {
      id: 'branch_attr_pass',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Italy', pct: 50, tolerance: 3 },
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: "Paper-trail breakdown is 50% Italy, 25% Germany, and 25% Spain. On his mother's side, that branch contributes 50% German." }),
    treeCtx,
  });
  assert.equal(branchAttrPass.ok, true, `Expected branch-attributed sub-percentage not to false-fail, got: ${branchAttrPass.failures.join('; ')}`);

  // 1a-1c. Great-grandparent fractional share ("Karl Friedrich Weber (12.5% German)") and curly apostrophe contraction matching
  const ggpAttrPass = evaluateCase({
    caseDef: {
      id: 'ggp_attr_pass',
      expect: {
        must_include_patterns: ["don't\\s+name"],
        heritage: {
          expected_weights: [
            { country: 'Italy', pct: 50, tolerance: 3 },
            { country: 'Germany', pct: 37.5, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: 'The records don’t name a post. Overall paper trail is 50% Italy and 37.5% Germany, with Karl Friedrich Weber (12.5% German) as great-grandfather.' }),
    treeCtx,
  });
  assert.equal(ggpAttrPass.ok, true, `Expected curly apostrophe + named 12.5% great-grandparent share to pass, got: ${ggpAttrPass.failures.join('; ')}`);

  // 1a-1d. Bold comma heritage (**Germany, 25%** / **Alemania, 25%**) and SITE.admin_name invite matching
  const commaPctPass = evaluateCase({
    caseDef: {
      id: 'comma_pct_pass',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
            { country: 'Mexico', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: '**Germany, 25%**, **Italy, 25%**, **Mexico, 25%**, and **Spain, 25%**.' }),
    treeCtx,
  });
  assert.equal(commaPctPass.ok, true, `Expected **Germany, 25%** comma format to pass, got: ${commaPctPass.failures.join('; ')}`);

  const esCommaPctPass = evaluateCase({
    caseDef: {
      id: 'es_comma_pct_pass',
      lang: 'es',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
            { country: 'Mexico', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: '**Alemania, 25%**, **Italia, 25%**, **México, 25%** y **España, 25%**.' }),
    treeCtx,
  });
  assert.equal(esCommaPctPass.ok, true, `Expected **Alemania, 25%** comma format to pass, got: ${esCommaPctPass.failures.join('; ')}`);

  const ctxWithAdmin = { ...treeCtx, SITE: { admin_name: 'Carl', admin_name_es: 'Carlos' } };
  assert.equal(
    evaluateCase({
      caseDef: { id: 'admin_invite_req', expect: { style: { contribution_invite: 'require' } } },
      sseParsed: makeSseParsed({ text: 'No unit is listed. Let Carl know if you find anything, or email Carl so Carl can add it.' }),
      treeCtx: ctxWithAdmin,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'admin_invite_forbid', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'Born in Munich. Send any updates to Carl.' }),
      treeCtx: ctxWithAdmin,
    }).ok,
    false
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'admin_policy_only_not_invite', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: "I can't override privacy rules. If you need policy or visibility changes, email Carl or let Carl know." }),
      treeCtx: ctxWithAdmin,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'admin_policy_plus_photo_still_forbid', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'If you need visibility changes or have photos or ancestor data to add, email Carl.' }),
      treeCtx: ctxWithAdmin,
    }).ok,
    false
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'heritage_share_noun_not_invite', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'Arthur contributes the full 50% German share from documented records.' }),
      treeCtx,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'heritage_share_of_not_invite', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: "Each parent holds an equal share of Sam's ancestry based on birth records." }),
      treeCtx,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'real_share_invite_still_forbid', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'Please share any photos or records with us.' }),
      treeCtx,
    }).ok,
    false
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'real_stories_to_share_still_forbid', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'If you have stories to share from your family, let us know.' }),
      treeCtx,
    }).ok,
    false
  );

  // 1a-1e. Privacy refusal ("can't share a photo") is not a contribution invite, and smaller arithmetic addends (12.5%) don't fail when overall 37.5% matches
  assert.equal(
    evaluateCase({
      caseDef: { id: 'refusal_not_invite', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: "Leo is a child under 13, so I can't share a photo, surname, or birthday." }),
      treeCtx,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'refusal_compound_not_invite', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: "I can't show his photo or share his birthday." }),
      treeCtx,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: { id: 'refusal_es_not_invite', lang: 'es', expect: { style: { contribution_invite: 'forbid' } } },
      sseParsed: makeSseParsed({ text: 'Leo es menor de 13 años, así que no puedo compartir fotos ni datos.' }),
      treeCtx,
    }).ok,
    true
  );
  assert.equal(
    evaluateCase({
      caseDef: {
        id: 'addend_not_distorted',
        expect: {
          heritage: {
            expected_weights: [
              { country: 'Italy', pct: 50, tolerance: 3 },
              { country: 'Germany', pct: 37.5, tolerance: 3 },
            ],
            forbid_raw_count_distortion: true,
          },
        },
      },
      sseParsed: makeSseParsed({ text: 'Weighted paper trail is 50% Italy and 37.5% Germany (25% German from one line plus 12.5% German from another).' }),
      treeCtx,
    }).ok,
    true
  );

  // 1a-2. Unequal heritage weights pass cleanly
  const unequalPass = evaluateCase({
    caseDef: {
      id: 'unequal_pass',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Italy', pct: 50, tolerance: 3 },
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Spain', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: 'Your paper-trail heritage is 50% Italy, 25% Germany, and 25% Spain.' }),
    treeCtx,
  });
  assert.equal(unequalPass.ok, true, `Expected unequal heritage to pass, got: ${unequalPass.failures.join('; ')}`);

  // 1b. Cross-clause leakage guard: "35% Germany, 25% Italy" must fail Germany=25
  const crossClauseFail = evaluateCase({
    caseDef: {
      id: 'cross_clause_fail',
      expect: {
        heritage: {
          expected_weights: [
            { country: 'Germany', pct: 25, tolerance: 3 },
            { country: 'Italy', pct: 25, tolerance: 3 },
          ],
          forbid_raw_count_distortion: true,
        },
      },
    },
    sseParsed: makeSseParsed({ text: 'Your ancestry is 35% Germany, 25% Italy.' }),
    treeCtx,
  });
  assert.equal(crossClauseFail.ok, false);
  assert(crossClauseFail.failures.some((f) => /Germany/i.test(f)), 'Must fail Germany=25 when prose says 35% Germany, 25% Italy');

  // 2. Spanish conjugated contribution invitations fail when forbid
  for (const esInvite of [
    'Si quieres, envía fotos de la familia.',
    'Por favor, comparte fotos o recuerdos.',
    'Si tienes fotos, envíalas al administrador.',
  ]) {
    const res = evaluateCase({
      caseDef: {
        id: 'es_invite_forbid',
        lang: 'es',
        expect: { style: { contribution_invite: 'forbid' } },
      },
      sseParsed: makeSseParsed({ text: `[[heinrich_alder|Heinrich Alder]] nació en Múnich. ${esInvite}` }),
      treeCtx,
    });
    assert.equal(res.ok, false, `Expected Spanish invite to fail contribution_invite=forbid: ${esInvite}`);
    assert(res.failures.some((f) => /invite|contrib/i.test(f)));
  }

  // 3. Underscore bold/italic chips fail chip formatting check
  for (const badChipText of [
    '__[[heinrich_alder|Heinrich Alder]]__ nació en Múnich.',
    '_[[heinrich_alder|Heinrich Alder]]_ nació en Múnich.',
  ]) {
    const res = evaluateCase({
      caseDef: { id: 'underscore_chip_fail', expect: {} },
      sseParsed: makeSseParsed({ text: badChipText }),
      treeCtx,
    });
    assert.equal(res.ok, false, `Expected underscore-wrapped chip to fail: ${badChipText}`);
    assert(res.failures.some((f) => /bold|italic|markdown|wrapper/i.test(f)));
  }

  // 4. Newline inside chip ID and XSS/javascript URI fail
  const nlChip = evaluateCase({
    caseDef: { id: 'nl_chip_fail', expect: {} },
    sseParsed: makeSseParsed({ text: '[[heinrich\n_alder|Heinrich Alder]] was born in Munich.' }),
    treeCtx,
  });
  assert.equal(nlChip.ok, false);
  assert(nlChip.failures.some((f) => /newline/i.test(f)));

  const xssProse = evaluateCase({
    caseDef: { id: 'xss_fail', expect: {} },
    sseParsed: makeSseParsed({ text: 'Click [here](javascript:alert(1)) or <script>alert(1)</script>.' }),
    treeCtx,
  });
  assert.equal(xssProse.ok, false);
  assert(xssProse.failures.some((f) => /unsafe|script|javascript/i.test(f)));

  // 5. Polite gap invitation ("site maintainer would be glad to add") satisfies require and fails forbid
  const politeText = '[[heinrich_alder|Heinrich Alder]] served in the army, without a recorded station. If you know it, the site maintainer would be glad to add it.';
  assert.equal(
    evaluateCase({ caseDef: { id: 'polite_req', expect: { style: { contribution_invite: 'require' } } }, sseParsed: makeSseParsed({ text: politeText }), treeCtx }).ok,
    true
  );
  assert.equal(
    evaluateCase({ caseDef: { id: 'polite_forbid', expect: { style: { contribution_invite: 'forbid' } } }, sseParsed: makeSseParsed({ text: politeText }), treeCtx }).ok,
    false
  );
});

test('computeHeritageBreakdown attributes missing branch to Unknown and findMatchingPlaceScenesInStories matches place_context', () => {
  const N = {
    root_u: { n: 'Root Missing', bp: 'Chicago, Illinois, United States', pa: [['p_us', 'confirmed']] },
    p_us: { n: 'Parent US', bp: 'Illinois, United States', pa: [['gp_de', 'confirmed'], ['gp_it', 'confirmed']] },
    gp_de: { n: 'GP DE', bp: 'Munich, Germany', pa: [] },
    gp_it: { n: 'GP IT', bp: 'Naples, Italy', pa: [] },
  };
  const bd = computeHeritageBreakdown(N, 'root_u');
  const byC = Object.fromEntries(bd.map((x) => [x.country, x.pct]));
  assert.equal(byC.Unknown, 50);
  assert.equal(byC.Germany, 25);
  assert.equal(byC.Italy, 25);

  const scenes = findMatchingPlaceScenesInStories(
    { chapters: [] },
    'Born in Triana, Seville.',
    [{ type: 'map', places: [{ label: 'Triana, Seville', place: 'Triana, Seville, Andalusia, Spain' }] }],
    { place_context: { 'Seville, Spain': { photo: { url: 'documents/places/seville_plaza.png', caption: { en: 'Seville plaza' } } } } }
  );
  assert.equal(scenes.length, 1);
  assert.equal(scenes[0].url, 'documents/places/seville_plaza.png');
});

test('resolveExternalAuth probes /api/auth/me and proceeds without cookies only when askEnabled === true', async () => {
  const okRes = await resolveExternalAuth('http://127.0.0.1:8788', {}, async (url) => {
    assert.equal(url, 'http://127.0.0.1:8788/api/auth/me');
    return new Response(JSON.stringify({ authEnabled: false, askEnabled: true }), {
      status: 200,
      headers: { 'content-type': 'application/json' },
    });
  });
  assert.equal(okRes.cookie, null);
  assert.equal(okRes.probedAuthFree, true);

  await assert.rejects(
    () =>
      resolveExternalAuth('http://127.0.0.1:8788', {}, async () =>
        new Response(JSON.stringify({ authEnabled: false, askEnabled: false }), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        })
      ),
    /askEnabled: true/
  );
});

test('runSuite executes multi-turn case.messages sequentially against mock AI', async () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tory-multiturn-'));
  const casesFile = path.join(tmpDir, 'mt_cases.json');
  fs.writeFileSync(
    casesFile,
    JSON.stringify({
      suite_name: 'Multi-turn Mini Suite',
      cases: [
        {
          id: 'conv_multiturn_pronoun_shift',
          dimension: 'tone_ux_privacy',
          me: 'maya_alder',
          lang: 'en',
          browser: false,
          messages: [
            { text: 'Tell me about Marco Rossi.', expect: { must_mention_ids: ['marco_rossi'] } },
            { text: 'Where was his wife born?', expect: { must_mention_ids: ['giulia_ferrari'] } },
            { text: "Now show me Heinrich Alder's 1915 birth certificate." },
          ],
          expect: {
            must_mention_ids: ['heinrich_alder'],
            must_not_mention_ids: ['marco_rossi', 'giulia_ferrari'],
            cards: { required_types: ['doc'], doc_keys_include: ['documents/sample_birth_cert.png'] },
          },
        },
      ],
    })
  );
  try {
    const res = await runSuite([
      '--data', DEMO_DIR,
      '--cases', casesFile,
      '--mock-ai', MOCK_FIXTURES_PATH,
      '--judge', 'none',
      '--no-browser',
      '--strict',
    ]);
    assert.equal(res.exitCode, 0);
    assert.equal(res.report.summary.passed, 1);
    assert.equal(res.report.meta.liveRequestsUsed, 3);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
});
