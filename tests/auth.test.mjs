// Auth regression tests. No network: the email provider is stubbed.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ft-auth-'));
fs.cpSync(path.join(root, 'api'), path.join(tmp, 'api'), { recursive: true });
fs.copyFileSync(path.join(root, 'middleware.js'), path.join(tmp, 'middleware.mjs'));
fs.writeFileSync(path.join(tmp, 'api/_tree_data.json'), '{"N":{},"S":{}}');
fs.copyFileSync(path.join(root, 'api/_privacy.default.json'), path.join(tmp, 'api/_privacy.json'));

const require = createRequire(path.join(tmp, 'x.js'));
const middleware = (await import(pathToFileURL(path.join(tmp, 'middleware.mjs')))).default;
const request = require('./api/auth/request.js');
const verify = require('./api/auth/verify.js');
const me = require('./api/auth/me.js');
const ask = require('./api/ask.js');

let sentCode = '';
globalThis.fetch = async (_url, opts) => {
  sentCode = JSON.parse(opts.body).subject.match(/(\d+)$/)[1];
  return { ok: true };
};
const call = async (handler, { method = 'POST', body = {}, cookie = '' } = {}) => {
  const out = { status: 200, cookies: [], json: null };
  const res = {
    setHeader: (k, v) => { if (k === 'Set-Cookie') out.cookies = [].concat(v); },
    status(c) { out.status = c; return this; },
    json(j) { out.json = j; return this; },
  };
  await handler({ method, body, headers: { cookie } }, res);
  return out;
};
const gate = async (cookie = '') =>
  (await middleware(new Request('https://tree.example/', { headers: cookie ? { cookie } : {} }))).status;
const cookieOf = (r, name) => r.cookies.map((c) => c.match(new RegExp(`^${name}=([^;]+)`))?.[1]).find(Boolean);

const email = 'alex@example.com';
// Private by default
assert.equal(await gate(), 503);
process.env.PUBLIC_SITE = 'true';
assert.equal(await gate(), 200);
assert.equal((await call(ask, { body: { messages: [{ text: 'hi' }] } })).status, 403, 'Ask must never serve anonymous visitors');
delete process.env.PUBLIC_SITE;
process.env.SESSION_SECRET = 'x'.repeat(40);
assert.equal(await gate(), 503, 'half-configured auth must fail closed');
process.env.ALLOWED_EMAILS = `${email}:alex`;
process.env.RESEND_API_KEY = 'test';
assert.equal(await gate(), 302);

assert.equal((await call(request, { body: { email: 'stranger@example.com' } })).status, 403);
const otp = cookieOf(await call(request, { body: { email } }), 'ft_otp');
assert.equal(sentCode.length, 8);

// The code cookie is handed out before the code is checked, so it must never work as a session
assert.equal(await gate(`ft_session=${otp}`), 302, 'code token accepted as a session');
assert.equal((await call(me, { method: 'GET', cookie: `ft_session=${otp}` })).json.email, null);
assert.equal((await call(ask, { cookie: `ft_session=${otp}` })).status, 401);
// ...including tokens minted by the older single-key version
const { signToken } = require('./api/_auth.js');
const old = signToken({ email, h: 'x', exp: Date.now() / 1000 + 60 }, process.env.SESSION_SECRET);
assert.equal(await gate(`ft_session=${old}`), 302);
assert.equal((await call(me, { method: 'GET', cookie: `ft_session=${old}` })).json.email, null);

const wrong = sentCode === '11111111' ? '22222222' : '11111111';
assert.equal((await call(verify, { body: { email, code: wrong }, cookie: `ft_otp=${otp}` })).status, 401);
const ok = await call(verify, { body: { email, code: sentCode }, cookie: `ft_otp=${otp}` });
assert.equal(ok.status, 200);
const session = cookieOf(ok, 'ft_session');
assert.equal(await gate(`ft_session=${session}`), 200);
assert.equal((await call(me, { method: 'GET', cookie: `ft_session=${session}` })).json.pid, 'alex');
assert.equal((await call(verify, { body: { email, code: sentCode }, cookie: `ft_otp=${session}` })).status, 401);
// Removing an email revokes access at once
process.env.ALLOWED_EMAILS = 'someone-else@example.com';
assert.equal(await gate(`ft_session=${session}`), 302);

fs.rmSync(tmp, { recursive: true, force: true });
console.log('auth tests passed');
