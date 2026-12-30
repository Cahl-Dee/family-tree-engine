import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ENGINE_ROOT = path.resolve(__dirname, '../..');

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.gif': 'image/gif',
  '.ico': 'image/x-icon',
  '.txt': 'text/plain; charset=utf-8',
};

export function loadEnvFile(envPath) {
  if (!envPath) return {};
  const resolved = envPath.startsWith('~/')
    ? path.join(os.homedir(), envPath.slice(2))
    : path.resolve(envPath);
  const raw = fs.readFileSync(resolved, 'utf8');
  const out = {};
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const withoutExport = trimmed.startsWith('export ') ? trimmed.slice(7).trim() : trimmed;
    const eq = withoutExport.indexOf('=');
    if (eq < 1) continue;
    const key = withoutExport.slice(0, eq).trim();
    let val = withoutExport.slice(eq + 1).trim();
    if (
      (val.startsWith('"') && val.endsWith('"') && val.length >= 2) ||
      (val.startsWith("'") && val.endsWith("'") && val.length >= 2)
    ) {
      val = val.slice(1, -1);
    }
    if (key) out[key] = val;
  }
  return out;
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      try {
        const text = Buffer.concat(chunks).toString('utf8');
        resolve(text ? JSON.parse(text) : {});
      } catch (err) {
        reject(err);
      }
    });
    req.on('error', reject);
  });
}

function normalizeFixtureDoc(raw) {
  if (Array.isArray(raw)) {
    return { fixtures: raw, defaultFixture: null };
  }
  if (raw && typeof raw === 'object') {
    if (Array.isArray(raw.fixtures) || Array.isArray(raw.cases)) {
      return {
        fixtures: raw.fixtures || raw.cases || [],
        defaultFixture: raw.default || null,
      };
    }
    // Plain object map keyed by prompt or id
    const fixtures = [];
    let defaultFixture = raw.default || null;
    for (const [k, v] of Object.entries(raw)) {
      if (k === 'default' || !v || typeof v !== 'object') continue;
      fixtures.push({ prompt: v.prompt || k, id: v.id || k, ...v });
    }
    return { fixtures, defaultFixture };
  }
  return { fixtures: [], defaultFixture: null };
}

function extractLatestUserPrompt(messages) {
  if (!Array.isArray(messages)) return { prompt: '', userIdx: -1 };
  const isInternalLimit = (txt) =>
    /reached the record-lookup limit|Ya consultaste suficientes registros|Using only these family tree records already retrieved|Con base únicamente en estos registros/i.test(String(txt || ''));

  let userIdx = -1;
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i];
    if (m && m.role === 'user' && !isInternalLimit(m.content)) {
      userIdx = i;
      break;
    }
  }
  if (userIdx < 0) return { prompt: '', userIdx: -1 };
  let raw = String(messages[userIdx].content || '');
  const passageEnd = raw.lastIndexOf('</passage>');
  if (passageEnd >= 0) {
    raw = raw.slice(passageEnd + '</passage>'.length).trim();
  }
  return { prompt: raw.trim(), rawContent: String(messages[userIdx].content || ''), userIdx };
}

function matchesPattern(haystack, pat) {
  if (!pat) return false;
  if (typeof pat === 'string') {
    if (pat.startsWith('/') && pat.lastIndexOf('/') > 0) {
      const lastSlash = pat.lastIndexOf('/');
      const rx = new RegExp(pat.slice(1, lastSlash), pat.slice(lastSlash + 1) || 'i');
      return rx.test(haystack);
    }
    return haystack.toLowerCase().includes(pat.toLowerCase());
  }
  return false;
}

function selectMockFixture(doc, prompt, rawContent) {
  const { fixtures, defaultFixture } = doc;
  const normPrompt = prompt.trim().toLowerCase();
  const fullHay = `${prompt}\n${rawContent || ''}`;

  // 1. Exact prompt match
  for (const fx of fixtures) {
    if (fx.prompt && fx.prompt.trim().toLowerCase() === normPrompt) return fx;
  }
  // 2. Explicit match rule (string or array of strings/regexes)
  for (const fx of fixtures) {
    if (!fx.match) continue;
    const patterns = Array.isArray(fx.match) ? fx.match : [fx.match];
    if (patterns.some((p) => matchesPattern(fullHay, p))) return fx;
  }
  // 3. Substring prompt match
  for (const fx of fixtures) {
    if (fx.prompt && normPrompt.includes(fx.prompt.trim().toLowerCase())) return fx;
  }
  // 4. ID fallback
  for (const fx of fixtures) {
    if (fx.id && normPrompt.includes(String(fx.id).toLowerCase())) return fx;
  }
  return (
    defaultFixture || {
      tool_calls: [],
      content: 'Mock Tory response.',
      followups: [],
    }
  );
}

function normalizeToolCall(tc, idx) {
  const fnName = tc?.function?.name || tc?.name || '';
  const rawArgs = tc?.function?.arguments !== undefined ? tc.function.arguments : tc?.arguments;
  const argsStr = typeof rawArgs === 'string' ? rawArgs : JSON.stringify(rawArgs || {});
  return {
    index: tc?.index ?? idx,
    id: tc?.id || `mock_call_${idx}_${Date.now()}`,
    type: 'function',
    function: {
      name: fnName,
      arguments: argsStr,
    },
  };
}

export async function startMockAiServer(fixturePath) {
  const rawDoc =
    typeof fixturePath === 'string'
      ? JSON.parse(fs.readFileSync(path.resolve(fixturePath), 'utf8'))
      : fixturePath;
  const doc = normalizeFixtureDoc(rawDoc);

  const server = http.createServer(async (req, res) => {
    const reqPath = (req.url || '').split('?')[0];
    if (req.method !== 'POST' || !reqPath.endsWith('/chat/completions')) {
      res.writeHead(404, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: { message: 'Not found' } }));
      return;
    }

    let body;
    try {
      body = await readJsonBody(req);
    } catch {
      res.writeHead(400, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: { message: 'Invalid JSON' } }));
      return;
    }

    const messages = Array.isArray(body.messages) ? body.messages : [];
    const { prompt, rawContent, userIdx } = extractLatestUserPrompt(messages);
    const fx = selectMockFixture(doc, prompt, rawContent);

    let roundIdx = 0;
    for (let i = Math.max(0, userIdx + 1); i < messages.length; i++) {
      if (messages[i]?.role === 'assistant' && Array.isArray(messages[i].tool_calls) && messages[i].tool_calls.length) {
        roundIdx++;
      }
    }

    const forceFinal = body.tool_choice === 'none' || !Array.isArray(body.tools) || body.tools.length === 0;

    let turnToolCalls = null;
    let turnContent = null;
    let turnFollowups = Array.isArray(fx.followups) ? fx.followups : [];

    if (!forceFinal) {
      if (Array.isArray(fx.turns) && fx.turns.length) {
        const t = fx.turns[Math.min(roundIdx, fx.turns.length - 1)];
        if (Array.isArray(t.tool_calls) && t.tool_calls.length) {
          turnToolCalls = t.tool_calls;
        } else {
          turnContent = t.content ?? t.text ?? '';
          if (Array.isArray(t.followups)) turnFollowups = t.followups;
        }
      } else if (Array.isArray(fx.tool_rounds) && roundIdx < fx.tool_rounds.length) {
        turnToolCalls = fx.tool_rounds[roundIdx];
      } else if (Array.isArray(fx.tool_calls) && fx.tool_calls.length && roundIdx === 0) {
        turnToolCalls = fx.tool_calls;
      }
    }

    // Support simulating empty initial synthesis (e.g. finish_reason: 'stop' with content: '')
    // followed by normal recovery synthesis when api/ask.js retries without tools schema.
    const isRecoveryCall = !Array.isArray(body.tools) || body.tools.length === 0;
    if (fx.empty_initial_stop && !turnToolCalls && !isRecoveryCall) {
      res.writeHead(200, {
        'Content-Type': 'text/event-stream; charset=utf-8',
        'Cache-Control': 'no-cache',
        Connection: 'keep-alive',
      });
      res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: '' }, finish_reason: 'stop' }] })}\n\n`);
      res.write('data: [DONE]\n\n');
      res.end();
      return;
    }

    if (turnContent === null && !turnToolCalls) {
      turnContent = fx.content ?? fx.text ?? '';
    }

    res.writeHead(200, {
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache',
      Connection: 'keep-alive',
    });

    if (turnToolCalls && turnToolCalls.length) {
      const normalized = turnToolCalls.map(normalizeToolCall);
      for (const tc of normalized) {
        res.write(`data: ${JSON.stringify({ choices: [{ delta: { tool_calls: [tc] }, finish_reason: null }] })}\n\n`);
      }
      res.write(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: 'tool_calls' }] })}\n\n`);
      res.write('data: [DONE]\n\n');
      res.end();
      return;
    }

    let finalStr = String(turnContent || '');
    if (turnFollowups.length && !finalStr.includes('<!--FOLLOWUPS:')) {
      finalStr += `\n<!--FOLLOWUPS:${JSON.stringify(turnFollowups)}-->`;
    }

    const chunks = Array.isArray(fx.chunks) && fx.chunks.length
      ? fx.chunks
      : (() => {
          const arr = [];
          const step = 48;
          for (let i = 0; i < finalStr.length; i += step) {
            arr.push(finalStr.slice(i, i + step));
          }
          return arr.length ? arr : [''];
        })();

    for (const chunk of chunks) {
      if (chunk) {
        res.write(`data: ${JSON.stringify({ choices: [{ delta: { content: chunk } }] })}\n\n`);
      }
    }
    res.write(`data: ${JSON.stringify({ choices: [{ delta: {}, finish_reason: 'stop' }] })}\n\n`);
    res.write('data: [DONE]\n\n');
    res.end();
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const addr = server.address();
  const url = `http://127.0.0.1:${addr.port}/v1`;
  return {
    url,
    close: () =>
      new Promise((resolve) => {
        server.close(() => resolve());
        server.closeAllConnections?.();
      }),
  };
}

function loadChildPhotosSet(dirs) {
  const blocked = new Set();
  for (const dir of dirs) {
    if (!dir) continue;
    const p = path.join(dir, 'child_photos.txt');
    if (!fs.existsSync(p)) continue;
    const lines = fs.readFileSync(p, 'utf8').split(/\r?\n/);
    for (const raw of lines) {
      const rel = raw.trim().replace(/^\/+/, '').replace(/\\/g, '/');
      if (!rel) continue;
      blocked.add(rel.toLowerCase());
      const thumbRel = ('thumbs/' + rel.replace(/\.[^.]+$/, '.jpg')).toLowerCase();
      blocked.add(thumbRel);
    }
  }
  return blocked;
}

function isDeniedStaticPath(rawPath, decodedRel, childPhotosSet) {
  if (!decodedRel) return false;
  if (rawPath.includes('\0') || decodedRel.includes('\0') || rawPath.includes('\\') || decodedRel.includes('\\')) {
    return true;
  }
  // Check raw segments before URL normalization too
  const rawSegs = rawPath.split('/');
  const decSegs = decodedRel.split('/');
  if (rawSegs.includes('..') || decSegs.includes('..')) return true;

  for (const seg of decSegs) {
    if (!seg) continue;
    if (seg.startsWith('.') || seg.startsWith('_')) return true;
  }
  const lower = decodedRel.toLowerCase();
  if (lower.includes('private_archive')) return true;
  if (lower === 'api' || lower.startsWith('api/')) return true;
  if (lower.endsWith('child_photos.txt') || lower === 'people.json' || lower === 'sources.json' || lower === 'site_rules.json') {
    return true;
  }
  if (childPhotosSet.has(lower)) return true;
  return false;
}

function resolveSafeStaticFile(decodedRel, searchRoots) {
  const relClean = decodedRel.replace(/^\/+/, '');
  for (const { root, allowedPrefixes } of searchRoots) {
    if (!root || !fs.existsSync(root)) continue;
    if (allowedPrefixes) {
      const lower = relClean.toLowerCase();
      const okPrefix = allowedPrefixes.some((p) => lower === p || lower.startsWith(p));
      if (!okPrefix) continue;
    }
    const candidate = path.resolve(root, relClean);
    const rootResolved = path.resolve(root);
    if (candidate !== rootResolved && !candidate.startsWith(rootResolved + path.sep)) {
      continue;
    }
    try {
      const st = fs.statSync(candidate);
      if (st.isFile()) {
        const real = fs.realpathSync(candidate);
        const realRoot = fs.realpathSync(rootResolved);
        if (real === realRoot || real.startsWith(realRoot + path.sep)) {
          return real;
        }
      }
    } catch {
      // continue searching
    }
  }
  return null;
}

function wrapVercelRes(nodeRes) {
  nodeRes.status = function status(code) {
    nodeRes.statusCode = code;
    return nodeRes;
  };
  nodeRes.json = function json(obj) {
    if (!nodeRes.headersSent) {
      nodeRes.setHeader('Content-Type', 'application/json; charset=utf-8');
    }
    nodeRes.end(JSON.stringify(obj));
    return nodeRes;
  };
  return nodeRes;
}

export async function startEvalServer({ dataDir, builtDir, env = {}, mockAiPath } = {}) {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'tory-eval-srv-'));
  const resolvedDataDir = dataDir
    ? path.resolve(dataDir)
    : (!builtDir ? path.join(ENGINE_ROOT, 'demo') : null);

  let effectiveBuiltDir;
  let mockAi = null;
  let server = null;

  const envKeysToRestore = [
    'SESSION_SECRET',
    'ALLOWED_EMAILS',
    'THE_GRID_AI_API_KEY',
    'THE_GRID_AI_MODEL',
    'AI_BASE_URL',
    'AI_API_KEY',
    'AI_MODEL',
    'AI_REASONING_EFFORT',
  ];
  const prevEnv = {};
  for (const k of envKeysToRestore) {
    prevEnv[k] = Object.prototype.hasOwnProperty.call(process.env, k) ? process.env[k] : undefined;
  }

  const restoreEnv = () => {
    for (const k of envKeysToRestore) {
      if (prevEnv[k] === undefined) delete process.env[k];
      else process.env[k] = prevEnv[k];
    }
  };

  try {
    if (!builtDir) {
      const stageDir = path.join(tmpDir, 'stage');
      fs.mkdirSync(stageDir, { recursive: true });
      execFileSync(
        'python3',
        [path.join(ENGINE_ROOT, 'sync.py'), '--data', resolvedDataDir, '--out', stageDir],
        { cwd: ENGINE_ROOT, stdio: 'pipe' }
      );
      for (const sub of ['documents', 'thumbs', path.join('ancestry', 'media')]) {
        const srcSub = path.join(resolvedDataDir, sub);
        const dstSub = path.join(stageDir, sub);
        if (fs.existsSync(srcSub) && !fs.existsSync(dstSub)) {
          fs.mkdirSync(path.dirname(dstSub), { recursive: true });
          fs.cpSync(srcSub, dstSub, { recursive: true });
        }
      }
      execFileSync('python3', ['vercel_build.py'], { cwd: stageDir, stdio: 'pipe' });
      const stagePriv = path.join(stageDir, 'api', '_privacy.json');
      if (!fs.existsSync(stagePriv)) {
        fs.copyFileSync(path.join(ENGINE_ROOT, 'api', '_privacy.default.json'), stagePriv);
      }
      effectiveBuiltDir = stageDir;
    } else {
      effectiveBuiltDir = path.resolve(builtDir);
    }

    // Build lightweight temp runtime api/ directory combining worktree JS + builtDir _*.json
    const runtimeDir = path.join(tmpDir, 'runtime');
    const runtimeApiDir = path.join(runtimeDir, 'api');
    const runtimeAuthDir = path.join(runtimeApiDir, 'auth');
    fs.mkdirSync(runtimeAuthDir, { recursive: true });

    const builtApiDir = path.join(effectiveBuiltDir, 'api');
    if (fs.existsSync(builtApiDir)) {
      for (const entry of fs.readdirSync(builtApiDir)) {
        if (entry.startsWith('_') && entry.endsWith('.json')) {
          fs.copyFileSync(path.join(builtApiDir, entry), path.join(runtimeApiDir, entry));
        }
      }
    }
    if (!fs.existsSync(path.join(runtimeApiDir, '_privacy.json'))) {
      fs.copyFileSync(
        path.join(ENGINE_ROOT, 'api', '_privacy.default.json'),
        path.join(runtimeApiDir, '_privacy.json')
      );
    }

    // Copy current worktree's api/*.js and api/auth/*.js so worktree code is always tested
    for (const entry of fs.readdirSync(path.join(ENGINE_ROOT, 'api'))) {
      if (entry.endsWith('.js')) {
        fs.copyFileSync(path.join(ENGINE_ROOT, 'api', entry), path.join(runtimeApiDir, entry));
      }
    }
    for (const entry of fs.readdirSync(path.join(ENGINE_ROOT, 'api', 'auth'))) {
      if (entry.endsWith('.js')) {
        fs.copyFileSync(
          path.join(ENGINE_ROOT, 'api', 'auth', entry),
          path.join(runtimeAuthDir, entry)
        );
      }
    }

    // Determine default root for synthetic evaluator emails
    let defaultRoot = '';
    try {
      const cfg = JSON.parse(fs.readFileSync(path.join(runtimeApiDir, '_config.json'), 'utf8'));
      if (Array.isArray(cfg.root_ids) && cfg.root_ids.length) defaultRoot = String(cfg.root_ids[0]);
    } catch {}
    if (!defaultRoot) {
      try {
        const td = JSON.parse(fs.readFileSync(path.join(runtimeApiDir, '_tree_data.json'), 'utf8'));
        const keys = Object.keys(td.N || {});
        if (keys.length) defaultRoot = keys[0];
      } catch {}
    }

    const syntheticEmails = Array.from({ length: 12 }, (_, i) => `eval${i}@eval.local`);
    const allowedLine = syntheticEmails
      .map((em) => (defaultRoot ? `${em}:${defaultRoot}` : em))
      .join(',');
    const sessionSecret =
      (env && env.SESSION_SECRET) ||
      process.env.SESSION_SECRET ||
      crypto.randomBytes(32).toString('hex');

    process.env.SESSION_SECRET = sessionSecret;
    process.env.ALLOWED_EMAILS = allowedLine;

    if (mockAiPath) {
      mockAi = await startMockAiServer(mockAiPath);
      delete process.env.THE_GRID_AI_API_KEY;
      delete process.env.THE_GRID_AI_MODEL;
      process.env.AI_BASE_URL = mockAi.url;
      process.env.AI_API_KEY = 'mock-eval-key';
      process.env.AI_MODEL = 'mock-tory-model';
    } else if (env && typeof env === 'object') {
      for (const k of ['THE_GRID_AI_API_KEY', 'THE_GRID_AI_MODEL', 'AI_BASE_URL', 'AI_API_KEY', 'AI_MODEL', 'AI_REASONING_EFFORT']) {
        if (env[k]) process.env[k] = env[k];
      }
    }

    const reqFromRuntime = createRequire(path.join(runtimeApiDir, 'index.js'));
    const authMod = reqFromRuntime('./_auth.js');
    const meHandler = reqFromRuntime('./auth/me.js');
    const askHandler = reqFromRuntime('./ask.js');

    const childPhotosSet = loadChildPhotosSet([effectiveBuiltDir, resolvedDataDir]);
    const publicDir = path.join(effectiveBuiltDir, 'public');
    const searchRoots = [
      { root: publicDir, allowedPrefixes: null },
      { root: effectiveBuiltDir, allowedPrefixes: ['documents/', 'thumbs/', 'ancestry/media/', 'login.html', 'explorer.html'] },
      { root: resolvedDataDir, allowedPrefixes: ['documents/', 'thumbs/', 'ancestry/media/'] },
    ];

    server = http.createServer(async (req, nodeRes) => {
      const res = wrapVercelRes(nodeRes);
      const rawUrl = req.url || '/';
      const qIdx = rawUrl.indexOf('?');
      const rawPathname = qIdx >= 0 ? rawUrl.slice(0, qIdx) : rawUrl;

      let decodedPathname;
      try {
        decodedPathname = decodeURIComponent(rawPathname);
      } catch {
        res.statusCode = 400;
        res.end('Bad Request');
        return;
      }

      if (rawPathname.includes('..') || decodedPathname.includes('..')) {
        res.statusCode = 404;
        res.end('Not found');
        return;
      }

      if (decodedPathname === '/api/ask') {
        try {
          await askHandler(req, res);
        } catch (err) {
          if (!res.headersSent) {
            res.status(500).json({ error: err?.message || 'Internal error' });
          } else {
            res.end();
          }
        }
        return;
      }

      if (decodedPathname === '/api/auth/me') {
        try {
          meHandler(req, res);
        } catch (err) {
          if (!res.headersSent) res.status(500).json({ error: err?.message || 'Internal error' });
        }
        return;
      }

      if (decodedPathname === '/api/auth/logout') {
        res.status(200).json({ ok: true });
        return;
      }

      if (req.method !== 'GET' && req.method !== 'HEAD') {
        res.statusCode = 405;
        res.end('Method not allowed');
        return;
      }

      let relPath = decodedPathname.replace(/\/+/g, '/').replace(/^\/+/, '').replace(/\/+$/, '');
      if (relPath === '' || relPath === 'index.html') {
        const pubIndex = path.join(publicDir, 'index.html');
        const rootExp = path.join(effectiveBuiltDir, 'explorer.html');
        const target = fs.existsSync(pubIndex) ? pubIndex : (fs.existsSync(rootExp) ? rootExp : null);
        if (!target) {
          res.statusCode = 404;
          res.end('Not found');
          return;
        }
        res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
        if (req.method === 'HEAD') res.end();
        else fs.createReadStream(target).pipe(res);
        return;
      }

      if (isDeniedStaticPath(rawPathname, relPath, childPhotosSet)) {
        res.statusCode = 404;
        res.end('Not found');
        return;
      }

      const filePath = resolveSafeStaticFile(relPath, searchRoots);
      if (!filePath) {
        res.statusCode = 404;
        res.end('Not found');
        return;
      }

      const ext = path.extname(filePath).toLowerCase();
      const ct = MIME_TYPES[ext] || 'application/octet-stream';
      res.writeHead(200, { 'Content-Type': ct, 'Cache-Control': 'no-store' });
      if (req.method === 'HEAD') res.end();
      else fs.createReadStream(filePath).pipe(res);
    });

    await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
    const addr = server.address();
    const baseUrl = `http://127.0.0.1:${addr.port}`;

    const mintCookie = (emailIndex = 0) => {
      const idx = Math.abs(Math.trunc(Number(emailIndex) || 0)) % syntheticEmails.length;
      const email = syntheticEmails[idx];
      const token = authMod.signToken(
        { email, exp: Math.floor(Date.now() / 1000) + 3600 },
        sessionSecret
      );
      return {
        name: authMod.SESSION_COOKIE,
        value: token,
        header: `${authMod.SESSION_COOKIE}=${encodeURIComponent(token)}`,
      };
    };

    const close = async () => {
      if (server) {
        await new Promise((resolve) => {
          server.close(() => resolve());
          server.closeAllConnections?.();
        });
        server = null;
      }
      if (mockAi) {
        await mockAi.close();
        mockAi = null;
      }
      restoreEnv();
      fs.rmSync(tmpDir, { recursive: true, force: true });
    };

    return { baseUrl, builtDir: effectiveBuiltDir, mintCookie, close };
  } catch (err) {
    if (server) {
      await new Promise((resolve) => {
        server.close(() => resolve());
        server.closeAllConnections?.();
      }).catch(() => {});
    }
    if (mockAi) {
      await mockAi.close().catch(() => {});
    }
    restoreEnv();
    fs.rmSync(tmpDir, { recursive: true, force: true });
    throw err;
  }
}
