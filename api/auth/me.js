const { SESSION_COOKIE, parseAllowed, verifySession, parseCookies } = require('../_auth');

module.exports = function handler(req, res) {
  const secret = process.env.SESSION_SECRET;
  const allowedRaw = process.env.ALLOWED_EMAILS;
  const hasSecret = Boolean(secret && secret.trim());
  const hasAllowed = Boolean(allowedRaw && allowedRaw.trim());
  if (hasSecret !== hasAllowed) {
    return res.status(503).json({ error: 'Authentication is misconfigured.' });
  }
  if (!hasSecret && !hasAllowed) {
    return res.status(200).json({ authEnabled: false, email: null, pid: null });
  }

  const allowed = parseAllowed(allowedRaw);
  const cookies = parseCookies(req.headers.cookie);
  const session = verifySession(cookies[SESSION_COOKIE], secret);
  const email = session && typeof session.email === 'string' ? session.email.trim().toLowerCase() : '';
  if (!session || !email || !allowed.has(email)) {
    return res.status(200).json({ authEnabled: true, email: null, pid: null });
  }

  return res.status(200).json({
    authEnabled: true,
    email,
    pid: allowed.get(email) || session.pid || null,
  });
};
