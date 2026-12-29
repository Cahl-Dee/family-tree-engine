const { SESSION_COOKIE, parseAllowed, verifySession, parseCookies } = require('../_auth');

function hasAskProvider() {
  if ((process.env.THE_GRID_AI_API_KEY || '').trim()) return true;
  const base = (process.env.AI_BASE_URL || '').trim();
  const key = (process.env.AI_API_KEY || '').trim();
  const model = (process.env.AI_MODEL || '').trim();
  return Boolean(base && key && model && /^https?:\/\//i.test(base));
}

module.exports = function handler(req, res) {
  const secret = process.env.SESSION_SECRET;
  const allowedRaw = process.env.ALLOWED_EMAILS;
  const hasSecret = Boolean(secret && secret.trim());
  const hasAllowed = Boolean(allowedRaw && allowedRaw.trim());
  if (hasSecret !== hasAllowed) {
    return res.status(503).json({ error: 'Authentication is misconfigured.' });
  }
  if (!hasSecret && !hasAllowed) {
    return res.status(200).json({ authEnabled: false, email: null, pid: null, askEnabled: false });
  }

  const allowed = parseAllowed(allowedRaw);
  const cookies = parseCookies(req.headers.cookie);
  const session = verifySession(cookies[SESSION_COOKIE], secret);
  const email = session && typeof session.email === 'string' ? session.email.trim().toLowerCase() : '';
  if (!session || !email || !allowed.has(email)) {
    return res.status(200).json({ authEnabled: true, email: null, pid: null, askEnabled: false });
  }

  return res.status(200).json({
    authEnabled: true,
    email,
    pid: allowed.get(email) || session.pid || null,
    askEnabled: hasAskProvider(),
  });
};
