import { execFileSync, spawn } from 'node:child_process';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { evaluateCase, loadTreeContext, parseSseEvents } from './assertions.mjs';
import { judgeCase, resolveJudgeConfig } from './judge.mjs';
import { buildReport, writeReports } from './report.mjs';
import { loadEnvFile, startEvalServer } from './server.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ENGINE_ROOT = path.resolve(__dirname, '../..');

function parseCliArgs(argv) {
  const opts = {
    data: null,
    builtDir: null,
    cases: null,
    baseUrl: null,
    envFile: null,
    useLocalEnv: false,
    judge: 'auto',
    browser: false,
    mockAi: null,
    maxLiveRequests: null,
    report: null,
    caseFilter: null,
    strict: false,
  };

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`Missing value for ${arg}`);
      return argv[++i];
    };
    switch (arg) {
      case '--data':
        opts.data = next();
        break;
      case '--built-dir':
        opts.builtDir = next();
        break;
      case '--cases':
        opts.cases = next();
        break;
      case '--base-url':
        opts.baseUrl = next();
        break;
      case '--env-file':
        opts.envFile = next();
        break;
      case '--use-local-env':
        opts.useLocalEnv = true;
        break;
      case '--judge':
        opts.judge = next();
        break;
      case '--browser':
        opts.browser = true;
        break;
      case '--no-browser':
        opts.browser = false;
        break;
      case '--mock-ai':
        opts.mockAi = next();
        break;
      case '--max-live-requests': {
        const n = Number(next());
        if (!Number.isFinite(n) || n < 0) throw new Error('--max-live-requests must be a non-negative integer');
        opts.maxLiveRequests = Math.floor(n);
        break;
      }
      case '--report':
        opts.report = next();
        break;
      case '--case': {
        const val = next();
        opts.caseFilter = opts.caseFilter ? `${opts.caseFilter},${val}` : val;
        break;
      }
      case '--strict':
        opts.strict = true;
        break;
      case '--help':
      case '-h':
        opts.help = true;
        break;
      default:
        throw new Error(`Unknown option: ${arg}`);
    }
  }
  return opts;
}

function normalizeOpts(argvOrOpts) {
  if (Array.isArray(argvOrOpts)) return parseCliArgs(argvOrOpts);
  const o = argvOrOpts && typeof argvOrOpts === 'object' ? argvOrOpts : {};
  return {
    data: o.data ?? null,
    builtDir: o.builtDir ?? null,
    cases: o.cases ?? null,
    baseUrl: o.baseUrl ?? null,
    envFile: o.envFile ?? null,
    useLocalEnv: Boolean(o.useLocalEnv),
    judge: o.judge ?? 'auto',
    browser: Boolean(o.browser),
    mockAi: o.mockAi ?? null,
    maxLiveRequests: o.maxLiveRequests != null ? Math.floor(Number(o.maxLiveRequests)) : null,
    report: o.report ?? null,
    caseFilter: o.caseFilter ?? o.case ?? null,
    strict: Boolean(o.strict),
    help: Boolean(o.help),
  };
}

function printHelp() {
  console.log(`Usage: node tests/tory_eval/run_eval.mjs [options]

Options:
  --data <dir>                 Source family-tree data directory (default: demo)
  --built-dir <dir>            Pre-built directory containing public/ and api/_*.json
  --cases <path>               Cases JSON file (default: tests/tory_eval/demo_cases.json)
  --base-url <url>             Target an external running server (e.g. http://127.0.0.1:8788)
  --env-file <path>            Load env secrets (keys, SESSION_SECRET, ALLOWED_EMAILS) from file
  --use-local-env              Load ~/.config/family-tree/local.env
  --judge <auto|llm|none>      LLM judge mode (default: auto)
  --browser / --no-browser     Run Playwright browser UI verification (default: --no-browser)
  --mock-ai <path>             Start offline OpenAI-compatible SSE mock server from fixture JSON
  --max-live-requests <N>      Cap total /api/ask calls (API + browser) when targeting live server
  --report <dir>               Output directory for report.json and report.md
  --case <id_filter>           Comma-separated case IDs or substrings to run
  --strict                     Exit with code 1 if any evaluated case fails
`);
}

function spawnPythonBrowserEval(args) {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', [path.join(__dirname, 'browser_eval.py'), ...args], {
      cwd: ENGINE_ROOT,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (d) => {
      stdout += d.toString();
    });
    child.stderr.on('data', (d) => {
      stderr += d.toString();
    });
    child.on('error', reject);
    child.on('close', (code) => {
      resolve({ code, stdout, stderr });
    });
  });
}

function planBudget(cases, browserEnabled, maxLiveRequests) {
  // Each case API call uses turns.length (usually 1) /api/ask requests.
  // Each browser-enabled case uses viewports.length * turns.length /api/ask requests.
  // When maxLiveRequests is set (e.g. 18 on live --base-url), budget API + browser calls together
  // so total /api/ask hits NEVER exceed maxLiveRequests.
  const turnCostOf = (c) => (Array.isArray(c.messages) && c.messages.length ? c.messages.length : 1);
  if (maxLiveRequests == null) {
    return {
      apiCaseIds: new Set(cases.map((c) => c.id)),
      browserCaseIds: new Set(
        browserEnabled ? cases.filter((c) => c.browser !== false).map((c) => c.id) : []
      ),
    };
  }

  const budget = Math.max(0, maxLiveRequests);
  if (!browserEnabled || budget <= 1) {
    const apiCaseIds = new Set();
    let used = 0;
    for (const c of cases) {
      const tc = turnCostOf(c);
      if (used + tc <= budget) {
        apiCaseIds.add(c.id);
        used += tc;
      }
    }
    return {
      apiCaseIds,
      browserCaseIds: new Set(),
    };
  }

  const browserCostOf = (c) =>
    (Array.isArray(c.viewports) && c.viewports.length ? c.viewports.length : 1) * turnCostOf(c);
  const totalApiCost = cases.reduce((sum, c) => sum + turnCostOf(c), 0);
  const totalBrowserCost = cases
    .filter((c) => c.browser !== false)
    .reduce((sum, c) => sum + browserCostOf(c), 0);

  if (totalApiCost + totalBrowserCost <= budget) {
    return {
      apiCaseIds: new Set(cases.map((c) => c.id)),
      browserCaseIds: new Set(cases.filter((c) => c.browser !== false).map((c) => c.id)),
    };
  }

  // Reserve up to 1/3 of budget for browser checks so every quality dimension gets live UI coverage
  const desiredBrowserBudget = Math.min(totalBrowserCost, Math.max(1, Math.floor(budget / 3)));
  const apiBudget = Math.max(0, budget - desiredBrowserBudget);
  const selectedApiCases = [];
  let apiUsed = 0;
  for (const c of cases) {
    const tc = turnCostOf(c);
    if (apiUsed + tc <= apiBudget) {
      selectedApiCases.push(c);
      apiUsed += tc;
    }
  }
  const apiCaseIds = new Set(selectedApiCases.map((c) => c.id));

  let remainingBrowserBudget = budget - apiUsed;
  const browserCandidates = selectedApiCases.filter((c) => c.browser !== false);

  // Pick one per dimension first, then fill remaining browser budget in order
  const browserCaseIds = new Set();
  const seenDims = new Set();
  for (const c of browserCandidates) {
    const cost = browserCostOf(c);
    const dim = c.dimension || 'uncategorized';
    if (!seenDims.has(dim) && cost <= remainingBrowserBudget) {
      seenDims.add(dim);
      browserCaseIds.add(c.id);
      remainingBrowserBudget -= cost;
    }
  }
  for (const c of browserCandidates) {
    if (browserCaseIds.has(c.id)) continue;
    const cost = browserCostOf(c);
    if (cost <= remainingBrowserBudget) {
      browserCaseIds.add(c.id);
      remainingBrowserBudget -= cost;
    }
  }

  return { apiCaseIds, browserCaseIds };
}

export async function resolveExternalAuth(baseUrl, envObj = {}, fetchImpl = globalThis.fetch) {
  const secret = envObj.SESSION_SECRET || process.env.SESSION_SECRET;
  const allowedRaw = envObj.ALLOWED_EMAILS || process.env.ALLOWED_EMAILS;
  if (secret && allowedRaw) {
    const req = createRequire(import.meta.url);
    const authMod = req(path.join(ENGINE_ROOT, 'api/_auth.js'));
    const allowedMap = authMod.parseAllowed(allowedRaw);
    const firstEmail = allowedMap.keys().next().value;
    if (!firstEmail) {
      throw new Error('ALLOWED_EMAILS contained no valid email addresses');
    }
    const token = authMod.signToken(
      { email: firstEmail, exp: Math.floor(Date.now() / 1000) + 3600 },
      secret
    );
    return {
      cookie: {
        name: authMod.SESSION_COOKIE,
        value: token,
        header: `${authMod.SESSION_COOKIE}=${encodeURIComponent(token)}`,
      },
      probedAuthFree: false,
    };
  }

  // Probe GET /api/auth/me; proceed without client-signed cookies ONLY when me.askEnabled === true
  const meUrl = `${String(baseUrl || '').replace(/\/+$/, '')}/api/auth/me`;
  let meJson = null;
  let status = 0;
  try {
    const resp = await fetchImpl(meUrl, { method: 'GET' });
    status = resp.status;
    if (resp.ok) {
      meJson = await resp.json().catch(() => null);
    }
  } catch (err) {
    throw new Error(
      `External --base-url probe to ${meUrl} failed (${err?.message || err}); provide SESSION_SECRET and ALLOWED_EMAILS or ensure server is running`
    );
  }
  if (meJson && meJson.askEnabled === true) {
    return { cookie: null, probedAuthFree: true };
  }
  throw new Error(
    `External --base-url mode requires SESSION_SECRET and ALLOWED_EMAILS (via --env-file, --use-local-env, or process.env), or GET ${meUrl} returning askEnabled: true (got HTTP ${status}, askEnabled=${meJson?.askEnabled ?? 'unknown'})`
  );
}

export async function runSuite(argvOrOpts = []) {
  const opts = normalizeOpts(argvOrOpts);
  if (opts.help) {
    printHelp();
    return { report: null, jsonPath: null, mdPath: null, exitCode: 0 };
  }

  if (!['auto', 'llm', 'none'].includes(opts.judge)) {
    throw new Error(`Invalid --judge mode "${opts.judge}" (expected auto|llm|none)`);
  }

  const casesPath = path.resolve(opts.cases || path.join(__dirname, 'demo_cases.json'));
  const suiteDoc = JSON.parse(fs.readFileSync(casesPath, 'utf8'));
  const suiteName = suiteDoc.suite_name || path.basename(casesPath, '.json');
  const defaultLang = suiteDoc.default_lang || 'en';
  let suiteCases = Array.isArray(suiteDoc.cases) ? suiteDoc.cases : [];

  if (opts.caseFilter) {
    const filters = opts.caseFilter
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    if (filters.length) {
      suiteCases = suiteCases.filter((c) => filters.some((f) => c.id === f || c.id.includes(f)));
    }
  }

  const envPath = opts.envFile || (opts.useLocalEnv ? path.join(os.homedir(), '.config/family-tree/local.env') : null);
  const loadedEnv = envPath ? loadEnvFile(envPath) : {};

  // Resolve judge config BEFORE startEvalServer so mock-ai env mutations never hijack the judge
  const judgeEnvSnapshot = { ...process.env, ...loadedEnv };
  const judgeConfig = opts.judge === 'none' ? null : resolveJudgeConfig(judgeEnvSnapshot);
  if (opts.judge === 'llm' && !judgeConfig) {
    throw new Error('--judge llm requested, but no judge/AI provider is configured in env or --env-file');
  }

  const tmpWorkDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tory-eval-run-'));
  let evalServer = null;
  let effectiveBaseUrl = opts.baseUrl ? opts.baseUrl.replace(/\/+$/, '') : null;
  let treeCtx;
  let externalCookie = null;
  let liveRequestsUsed = 0;

  try {
    if (effectiveBaseUrl) {
      const extAuth = await resolveExternalAuth(effectiveBaseUrl, loadedEnv);
      externalCookie = extAuth.cookie;
      if (opts.builtDir) {
        treeCtx = loadTreeContext(path.resolve(opts.builtDir));
      } else if (opts.data) {
        const tmpTreeDir = path.join(tmpWorkDir, 'ext_tree');
        fs.mkdirSync(path.join(tmpTreeDir, 'api'), { recursive: true });
        execFileSync(
          'python3',
          [path.join(ENGINE_ROOT, 'explorer.py'), '--data', path.resolve(opts.data), '--out', tmpTreeDir],
          { cwd: ENGINE_ROOT, stdio: 'pipe' }
        );
        treeCtx = loadTreeContext(tmpTreeDir);
      } else {
        treeCtx = loadTreeContext(null);
      }
    } else {
      evalServer = await startEvalServer({
        dataDir: opts.data || (!opts.builtDir ? path.join(ENGINE_ROOT, 'demo') : null),
        builtDir: opts.builtDir,
        env: loadedEnv,
        mockAiPath: opts.mockAi ? path.resolve(opts.mockAi) : null,
      });
      effectiveBaseUrl = evalServer.baseUrl;
      treeCtx = loadTreeContext(evalServer.builtDir);
    }

    const defaultRoot =
      (Array.isArray(treeCtx?.SITE?.root_ids) && treeCtx.SITE.root_ids[0]) ||
      Object.keys(treeCtx?.N || {})[0] ||
      '';

    const { apiCaseIds, browserCaseIds } = planBudget(
      suiteCases,
      opts.browser,
      opts.maxLiveRequests
    );

    let cookieIdx = 0;
    const resultsById = new Map();

    // 1. Run API SSE evaluations + deterministic assertions + LLM judge (single-turn or multi-turn case.messages)
    for (const c of suiteCases) {
      const turns =
        Array.isArray(c.messages) && c.messages.length > 0
          ? c.messages.map((m) => (typeof m === 'string' ? { text: m } : m))
          : [{ text: c.prompt, focus: c.focus, context: c.context, mentions: c.mentions, quote: c.quote }];
      const displayPrompt = c.prompt || turns[turns.length - 1]?.text || turns[turns.length - 1]?.prompt || '';

      if (!apiCaseIds.has(c.id)) {
        resultsById.set(c.id, {
          id: c.id,
          dimension: c.dimension || 'uncategorized',
          title: c.title || c.id,
          lang: c.lang || defaultLang,
          prompt: displayPrompt,
          skipped: true,
          skipReason: `Skipped due to --max-live-requests (${opts.maxLiveRequests}) budget`,
          ok: true,
          failures: [],
          warnings: [],
        });
        continue;
      }

      const cookieObj = evalServer ? evalServer.mintCookie(cookieIdx++) : externalCookie;
      const history = [];
      let lastSseParsed = null;
      let det = null;
      let httpError = null;
      const multiTurnFailures = [];
      const multiTurnWarnings = [];

      for (let tIdx = 0; tIdx < turns.length; tIdx++) {
        const t = turns[tIdx];
        const turnText = String(t.text ?? t.prompt ?? '').trim();
        const turnMentions = Array.isArray(t.mentions) ? t.mentions : (tIdx === 0 && Array.isArray(c.mentions) ? c.mentions : []);
        const turnQuote = t.quote ?? (tIdx === 0 ? c.quote : null);
        const turnFocus = t.focus !== undefined ? t.focus : (c.focus ?? null);
        const turnContext = t.context !== undefined ? t.context : (tIdx === 0 ? (c.context ?? null) : null);

        const userTurnMsg = {
          role: 'user',
          text: turnText,
          ...(turnQuote ? { quote: turnQuote } : {}),
        };
        const reqBody = {
          me: t.me || c.me || defaultRoot,
          lang: t.lang || c.lang || defaultLang,
          focus: turnFocus,
          context: turnContext,
          mentions: turnMentions,
          researchOn: t.researchOn !== undefined ? t.researchOn !== false : c.researchOn !== false,
          messages: [...history, userTurnMsg],
        };

        liveRequestsUsed++;
        let sseParsed = null;
        try {
          const resp = await fetch(`${effectiveBaseUrl}/api/ask`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              ...(cookieObj?.header ? { Cookie: cookieObj.header } : {}),
            },
            body: JSON.stringify(reqBody),
          });
          const ct = resp.headers.get('content-type') || '';
          const rawText = await resp.text();
          if (!resp.ok || !ct.includes('text/event-stream')) {
            httpError = `HTTP ${resp.status} (${ct || 'unknown content-type'}) on turn ${tIdx + 1}: ${rawText.slice(0, 200)}`;
            det = {
              ok: false,
              failures: [httpError],
              warnings: [],
              metrics: { toolCount: 0, sourceCount: 0, cardTypes: [], followupCount: 0 },
            };
            break;
          }
          sseParsed = parseSseEvents(rawText);
          lastSseParsed = sseParsed;
        } catch (err) {
          httpError = `API request failed on turn ${tIdx + 1}: ${String(err?.message || err || 'Network error')}`;
          det = {
            ok: false,
            failures: [httpError],
            warnings: [],
            metrics: { toolCount: 0, sourceCount: 0, cardTypes: [], followupCount: 0 },
          };
          break;
        }

        const isLastTurn = tIdx === turns.length - 1;
        if (!isLastTurn && t.expect) {
          const midDet = evaluateCase({
            caseDef: { ...c, prompt: turnText, lang: t.lang || c.lang || defaultLang, expect: t.expect },
            sseParsed,
            treeCtx,
          });
          for (const f of midDet.failures || []) multiTurnFailures.push(`[Turn ${tIdx + 1}] ${f}`);
          for (const w of midDet.warnings || []) multiTurnWarnings.push(`[Turn ${tIdx + 1}] ${w}`);
        } else if (isLastTurn) {
          det = evaluateCase({
            caseDef: { ...c, prompt: turnText, expect: t.expect || c.expect },
            sseParsed,
            treeCtx,
          });
          if (multiTurnFailures.length) {
            det.failures = [...multiTurnFailures, ...(det.failures || [])];
            det.ok = false;
          }
          if (multiTurnWarnings.length) {
            det.warnings = [...multiTurnWarnings, ...(det.warnings || [])];
          }
        }

        history.push(userTurnMsg);
        history.push({ role: 'model', text: sseParsed.text || '' });
      }

      if (!det) {
        det = {
          ok: false,
          failures: multiTurnFailures.length ? multiTurnFailures : ['No response evaluated'],
          warnings: multiTurnWarnings,
          metrics: { toolCount: 0, sourceCount: 0, cardTypes: [], followupCount: 0 },
        };
      }

      const judge = lastSseParsed && !httpError
        ? await judgeCase({
            caseDef: { ...c, prompt: displayPrompt, turns_transcript: history },
            sseParsed: lastSseParsed,
            config: judgeConfig,
          })
        : {
            skipped: opts.judge === 'none' || !judgeConfig,
            ok: opts.judge === 'none' || !judgeConfig,
            scores: {},
            failures: httpError && judgeConfig ? ['Judge skipped because API request failed'] : [],
            warnings: [],
            rationale: '',
            pass: opts.judge === 'none' || !judgeConfig,
          };

      resultsById.set(c.id, {
        id: c.id,
        dimension: c.dimension || 'uncategorized',
        title: c.title || c.id,
        lang: c.lang || defaultLang,
        prompt: displayPrompt,
        skipped: false,
        det,
        browser: {
          skipped: !opts.browser || !browserCaseIds.has(c.id),
          ok: true,
          results: [],
        },
        judge,
        prosePreview: lastSseParsed ? lastSseParsed.text.slice(0, 400) : '',
        ok: det.ok && (judge.skipped || judge.ok),
        failures: [...(det.failures || []), ...(judge.failures || [])],
        warnings: [...(det.warnings || []), ...(judge.warnings || [])],
      });
    }

    // 2. Run Playwright browser UI verification if enabled
    const browserCases = suiteCases.filter((c) => browserCaseIds.has(c.id));
    if (opts.browser && browserCases.length > 0) {
      const browserInputPath = path.join(tmpWorkDir, 'browser_input.json');
      const browserOutputPath = path.join(tmpWorkDir, 'browser_output.json');

      const browserInput = {
        base_url: effectiveBaseUrl,
        cases: browserCases.map((c) => {
          const cookieObj = evalServer ? evalServer.mintCookie(cookieIdx++) : externalCookie;
          const vps = Array.isArray(c.viewports) && c.viewports.length ? c.viewports : [1280];
          const turnCnt = Array.isArray(c.messages) && c.messages.length ? c.messages.length : 1;
          liveRequestsUsed += vps.length * turnCnt;
          return {
            id: c.id,
            prompt: c.prompt || '',
            ...(Array.isArray(c.messages) && c.messages.length ? { messages: c.messages } : {}),
            me: c.me || defaultRoot,
            lang: c.lang || defaultLang,
            focus: c.focus ?? null,
            quote: c.quote ?? null,
            researchOn: c.researchOn !== false,
            ui_mention_query: c.ui_mention_query || null,
            ui_mention_prompt: c.ui_mention_prompt || null,
            cookie: cookieObj ? { name: cookieObj.name, value: cookieObj.value } : null,
            viewports: vps,
            expect: c.expect || {},
          };
        }),
      };

      fs.writeFileSync(browserInputPath, JSON.stringify(browserInput, null, 2), 'utf8');
      const pyRes = await spawnPythonBrowserEval([
        '--base-url',
        effectiveBaseUrl,
        '--cases-json',
        browserInputPath,
        '--out',
        browserOutputPath,
      ]);

      if (!fs.existsSync(browserOutputPath)) {
        const errMsg = `browser_eval.py failed (code ${pyRes.code}): ${(pyRes.stderr || pyRes.stdout).slice(0, 400)}`;
        for (const c of browserCases) {
          const entry = resultsById.get(c.id);
          entry.browser = {
            skipped: false,
            ok: false,
            results: [{ id: c.id, viewport: 1280, ok: false, failures: [errMsg], telemetry: {} }],
          };
          entry.ok = false;
          entry.failures.push(errMsg);
        }
      } else {
        const pyOut = JSON.parse(fs.readFileSync(browserOutputPath, 'utf8'));
        const byCase = new Map();
        for (const r of pyOut.results || []) {
          if (!byCase.has(r.id)) byCase.set(r.id, []);
          byCase.get(r.id).push(r);
        }
        for (const c of browserCases) {
          const entry = resultsById.get(c.id);
          const vpResults = byCase.get(c.id) || [];
          const brOk = vpResults.length > 0 && vpResults.every((r) => r.ok);
          const brFails = vpResults.flatMap((r) => r.failures || []);
          if (!vpResults.length) brFails.push('No browser result returned for case');
          entry.browser = {
            skipped: false,
            ok: brOk,
            results: vpResults,
          };
          entry.ok = entry.det.ok && brOk && (entry.judge.skipped || entry.judge.ok);
          entry.failures.push(...brFails);
        }
      }
    }

    const orderedResults = suiteCases.map((c) => resultsById.get(c.id));
    const report = buildReport({
      suiteName,
      meta: {
        mode: opts.baseUrl ? 'external-base-url' : (opts.mockAi ? 'ephemeral-mock-ai' : 'ephemeral-live'),
        judgeMode: opts.judge,
        judgeActive: Boolean(judgeConfig),
        judgeModel: judgeConfig?.model || null,
        browserEnabled: opts.browser,
        casesPath: path.basename(casesPath),
        liveRequestsUsed,
        maxLiveRequests: opts.maxLiveRequests,
      },
      results: orderedResults,
    });

    let jsonPath = null;
    let mdPath = null;
    if (opts.report) {
      const written = writeReports(report, opts.report);
      jsonPath = written.jsonPath;
      mdPath = written.mdPath;
    }

    const exitCode = opts.strict && report.summary.failed > 0 ? 1 : 0;
    return { report, jsonPath, mdPath, exitCode };
  } finally {
    if (evalServer) {
      await evalServer.close().catch(() => {});
    }
    fs.rmSync(tmpWorkDir, { recursive: true, force: true });
  }
}

const isMain = process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href;
if (isMain) {
  runSuite(process.argv.slice(2))
    .then(({ report, jsonPath, mdPath, exitCode }) => {
      if (report) {
        const s = report.summary;
        console.log(
          `[tory_eval] ${report.suiteName}: ${s.passed}/${s.total} passed (${s.overallPassRate ?? 0}%) | det=${s.detPassed}/${s.detRun} | browser=${s.browserPassed}/${s.browserRun} | judge=${s.judgePassed}/${s.judgeRun}`
        );
        if (jsonPath && mdPath) {
          console.log(`[tory_eval] Reports written: ${mdPath} , ${jsonPath}`);
        }
      }
      process.exitCode = exitCode;
    })
    .catch((err) => {
      console.error(`[tory_eval] Fatal error: ${err?.stack || err}`);
      process.exitCode = 1;
    });
}
