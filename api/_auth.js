const crypto = require('crypto');

const SESSION_COOKIE = 'ft_session';
const OTP_COOKIE = 'ft_otp';
const SESSION_TTL_SEC = 60 * 60 * 24 * 60; // 60 days
const OTP_TTL_SEC = 60 * 10; // 10 minutes
const OTP_DIGITS = 8; // long enough that guessing within the 10 minute window is impractical
const DEFAULT_MAX_BODY_BYTES = 16 * 1024; // 16 KB

const ALLOWED_SPLIT_RE = /[\n,]+/;
const HTML_ESC_RE = /[&<>"']/g;
const HTML_ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

let _cachedAllowedRaw;
let _cachedAllowedMap;

function parseAllowed(raw) {
  if (!raw) return new Map();
  const str = typeof raw === 'string' ? raw : String(raw);
  if (str === _cachedAllowedRaw && _cachedAllowedMap) return _cachedAllowedMap;
  const map = new Map();
  for (const part of str.split(ALLOWED_SPLIT_RE)) {
    const item = part.trim();
    if (!item) continue;
    const idx = item.indexOf(':');
    if (idx > 0) {
      const email = item.slice(0, idx).trim().toLowerCase();
      const pid = item.slice(idx + 1).trim();
      if (email) map.set(email, pid || null);
    } else {
      map.set(item.toLowerCase(), null);
    }
  }
  _cachedAllowedRaw = str;
  _cachedAllowedMap = map;
  return map;
}

function b64u(buf) {
  return (Buffer.isBuffer(buf) ? buf : Buffer.from(buf)).toString('base64url');
}

function unb64u(str) {
  return Buffer.from(str, 'base64url');
}

let _cachedOtpSecret;
let _cachedOtpKey;

// Sign-in code tokens use their own derived key, so one can never pass as a session (and vice versa).
function otpKey(secret) {
  if (typeof secret === 'string' && secret === _cachedOtpSecret && _cachedOtpKey) {
    return _cachedOtpKey;
  }
  const key = crypto.createHmac('sha256', secret).update('family-tree/otp/v1').digest();
  if (typeof secret === 'string') {
    _cachedOtpSecret = secret;
    _cachedOtpKey = key;
  }
  return key;
}

function signToken(payload, secret) {
  const body = b64u(JSON.stringify(payload));
  const sig = b64u(crypto.createHmac('sha256', secret).update(body).digest());
  return `${body}.${sig}`;
}

function verifyToken(token, secret) {
  if (!token || !secret || typeof token !== 'string') return null;
  const dot = token.indexOf('.');
  if (dot < 1) return null;
  const body = token.slice(0, dot);
  const sig = token.slice(dot + 1);
  const expected = b64u(crypto.createHmac('sha256', secret).update(body).digest());
  const a = Buffer.from(sig);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return null;
  try {
    const data = JSON.parse(unb64u(body).toString('utf8'));
    if (typeof data.exp !== 'number' || Date.now() / 1000 > data.exp) return null;
    return data;
  } catch {
    return null;
  }
}

// A session is only valid if it is not carrying a sign-in code hash.
function verifySession(token, secret) {
  const data = verifyToken(token, secret);
  return data && data.h === undefined ? data : null;
}

function parseCookies(header) {
  const out = {};
  if (!header) return out;
  const str = typeof header === 'string' ? header : String(header);
  let start = 0;
  while (start <= str.length) {
    let semi = str.indexOf(';', start);
    if (semi === -1) semi = str.length;
    const eq = str.indexOf('=', start);
    if (eq > start && eq < semi) {
      const k = str.slice(start, eq).trim();
      const raw = str.slice(eq + 1, semi).trim();
      if (raw.indexOf('%') === -1) {
        out[k] = raw;
      } else {
        try {
          out[k] = decodeURIComponent(raw);
        } catch {
          // Ignore malformed percent-encoding
        }
      }
    }
    start = semi + 1;
  }
  return out;
}

function cookieStr(name, value, maxAge, opts = {}) {
  const path = opts.path || '/';
  const sameSite = opts.sameSite || 'Lax';
  const parts = [`${name}=${encodeURIComponent(value)}`, `Path=${path}`, 'HttpOnly', `SameSite=${sameSite}`];
  if (process.env.VERCEL || process.env.NODE_ENV === 'production') parts.push('Secure');
  if (typeof maxAge === 'number') parts.push(`Max-Age=${maxAge}`);
  return parts.join('; ');
}

function hashOtp(email, code, exp, secret) {
  return b64u(crypto.createHmac('sha256', secret).update(`${email}|${code}|${exp}`).digest());
}

function escapeHtml(s) {
  return String(s ?? '').replace(HTML_ESC_RE, (c) => HTML_ESC_MAP[c]);
}

async function readJson(req, maxBytes = DEFAULT_MAX_BODY_BYTES) {
  if (req.body && typeof req.body === 'object') return req.body;
  const chunks = [];
  let total = 0;
  for await (const ch of req) {
    const buf = Buffer.isBuffer(ch) ? ch : Buffer.from(ch);
    total += buf.length;
    if (total > maxBytes) {
      const err = new Error('Payload too large');
      err.statusCode = 413;
      throw err;
    }
    chunks.push(buf);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}');
  } catch {
    return {};
  }
}

module.exports = {
  SESSION_COOKIE,
  OTP_COOKIE,
  SESSION_TTL_SEC,
  OTP_TTL_SEC,
  OTP_DIGITS,
  parseAllowed,
  otpKey,
  signToken,
  verifyToken,
  verifySession,
  parseCookies,
  cookieStr,
  hashOtp,
  escapeHtml,
  readJson,
};
