const crypto = require('crypto');
const {
  SESSION_COOKIE,
  OTP_COOKIE,
  SESSION_TTL_SEC,
  OTP_DIGITS,
  parseAllowed,
  otpKey,
  signToken,
  verifyToken,
  parseCookies,
  cookieStr,
  hashOtp,
  readJson,
} = require('../_auth');

module.exports = async function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });

  const secret = process.env.SESSION_SECRET;
  const allowed = parseAllowed(process.env.ALLOWED_EMAILS);
  if (!secret || !allowed.size) {
    return res.status(503).json({ error: 'Sign-in is not configured yet.' });
  }

  let body;
  try {
    body = await readJson(req, 8 * 1024);
  } catch (err) {
    return res.status(err.statusCode || 400).json({ error: 'Invalid request body.' });
  }
  const email = String(body.email || '').trim().toLowerCase();
  const code = String(body.code || '').replace(/\D/g, '');
  if (!email || code.length !== OTP_DIGITS) {
    return res.status(400).json({ error: `Please enter the ${OTP_DIGITS}-digit code from your email.` });
  }

  const cookies = parseCookies(req.headers.cookie);
  const otp = verifyToken(cookies[OTP_COOKIE], otpKey(secret));
  if (!otp || otp.email !== email) {
    return res.status(401).json({ error: 'Code expired — please request a new one.' });
  }

  const expected = hashOtp(email, code, otp.exp, secret);
  const a = Buffer.from(String(otp.h || ''));
  const b = Buffer.from(expected);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    return res.status(401).json({ error: 'Incorrect code. Please check your email and try again.' });
  }

  if (!allowed.has(email)) {
    return res.status(403).json({ error: 'This email is not authorized.' });
  }

  const pid = allowed.get(email) || null;
  const exp = Math.floor(Date.now() / 1000) + SESSION_TTL_SEC;
  const sessionToken = signToken({ email, pid, exp }, secret);

  res.setHeader('Set-Cookie', [
    cookieStr(SESSION_COOKIE, sessionToken, SESSION_TTL_SEC),
    cookieStr(OTP_COOKIE, '', 0, { path: '/api/auth', sameSite: 'Strict' }),
  ]);
  return res.status(200).json({ ok: true, email, pid });
};
