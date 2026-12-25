// Vercel Routing Middleware (Web Crypto, zero dependencies)
// Private by default: needs SESSION_SECRET and ALLOWED_EMAILS, or an explicit PUBLIC_SITE=true (e.g. a demo).
// Fails closed if auth is half-configured (only one of SESSION_SECRET / ALLOWED_EMAILS is set).

const SESSION_COOKIE = 'ft_session';

function parseCookies(header) {
  const out = {};
  if (!header) return out;
  for (const part of header.split(';')) {
    const eq = part.indexOf('=');
    if (eq < 1) continue;
    const k = part.slice(0, eq).trim();
    const raw = part.slice(eq + 1).trim();
    try {
      out[k] = decodeURIComponent(raw);
    } catch {
      // Ignore malformed percent-encoding
    }
  }
  return out;
}

function parseAllowedEmails(raw) {
  const set = new Set();
  if (!raw) return set;
  for (const part of String(raw).split(/[\n,]+/)) {
    const item = part.trim();
    if (!item) continue;
    const idx = item.indexOf(':');
    const email = (idx > 0 ? item.slice(0, idx) : item).trim().toLowerCase();
    if (email) set.add(email);
  }
  return set;
}

function b64uToBytes(str) {
  const pad = '='.repeat((4 - (str.length % 4)) % 4);
  const bin = atob(str.replace(/-/g, '+').replace(/_/g, '/') + pad);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

async function verifySession(token, secret, allowedSet) {
  if (!token || !secret) return false;
  const dot = token.indexOf('.');
  if (dot < 1) return false;
  const body = token.slice(0, dot);
  const sig = token.slice(dot + 1);
  try {
    const enc = new TextEncoder();
    const key = await crypto.subtle.importKey(
      'raw',
      enc.encode(secret),
      { name: 'HMAC', hash: 'SHA-256' },
      false,
      ['verify']
    );
    const ok = await crypto.subtle.verify('HMAC', key, b64uToBytes(sig), enc.encode(body));
    if (!ok) return false;
    const data = JSON.parse(new TextDecoder().decode(b64uToBytes(body)));
    if (data.h !== undefined) return false; // a sign-in code token is not a session
    if (typeof data.exp !== 'number' || Date.now() / 1000 > data.exp) return false;
    const email = typeof data.email === 'string' ? data.email.trim().toLowerCase() : '';
    if (!email) return false;
    return allowedSet.has(email);
  } catch {
    return false;
  }
}

export default async function middleware(request) {
  const secret = process.env.SESSION_SECRET;
  const allowedRaw = process.env.ALLOWED_EMAILS;
  const hasSecret = Boolean(secret && secret.trim());
  const hasAllowed = Boolean(allowedRaw && allowedRaw.trim());

  // Fail closed if auth is half-configured
  if (hasSecret !== hasAllowed) {
    return new Response('Authentication is misconfigured.', { status: 503 });
  }
  if (!hasSecret && !hasAllowed) {
    if (process.env.PUBLIC_SITE !== 'true') {
      return new Response(
        'This site is private and sign-in is not set up yet. Set SESSION_SECRET and ALLOWED_EMAILS, or PUBLIC_SITE=true to publish it to everyone.',
        { status: 503 }
      );
    }
    return new Response(null, { headers: { 'x-middleware-next': '1' } });
  }

  const url = new URL(request.url);
  if (url.pathname === '/login.html' || url.pathname.startsWith('/api/auth/')) {
    return new Response(null, { headers: { 'x-middleware-next': '1' } });
  }

  const allowedSet = parseAllowedEmails(allowedRaw);
  const cookies = parseCookies(request.headers.get('cookie'));
  const valid = await verifySession(cookies[SESSION_COOKIE], secret, allowedSet);
  if (valid) {
    return new Response(null, { headers: { 'x-middleware-next': '1' } });
  }

  if (url.pathname.startsWith('/api/')) {
    return new Response(JSON.stringify({ error: 'Authentication required.' }), {
      status: 401,
      headers: { 'content-type': 'application/json; charset=utf-8' },
    });
  }

  const loginUrl = new URL('/login.html', request.url);
  return Response.redirect(loginUrl, 302);
}

export const config = {
  matcher: ['/(.*)'],
};
