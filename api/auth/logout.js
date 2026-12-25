const { SESSION_COOKIE, OTP_COOKIE, cookieStr } = require('../_auth');

module.exports = function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });
  res.setHeader('Set-Cookie', [
    cookieStr(SESSION_COOKIE, '', 0),
    cookieStr(OTP_COOKIE, '', 0, { path: '/api/auth', sameSite: 'Strict' }),
  ]);
  return res.status(200).json({ ok: true });
};
