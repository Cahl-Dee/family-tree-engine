const crypto = require('crypto');
const {
  OTP_COOKIE,
  OTP_TTL_SEC,
  OTP_DIGITS,
  parseAllowed,
  otpKey,
  signToken,
  cookieStr,
  hashOtp,
  escapeHtml,
  readJson,
} = require('../_auth');

let SITE = {};
try {
  SITE = require('../_config.json');
} catch {}

module.exports = async function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });

  const secret = process.env.SESSION_SECRET;
  const resendKey = process.env.RESEND_API_KEY;
  const allowed = parseAllowed(process.env.ALLOWED_EMAILS);
  if (!secret || !resendKey || !allowed.size) {
    return res.status(503).json({ error: 'Sign-in is not configured yet.' });
  }

  let body;
  try {
    body = await readJson(req, 8 * 1024);
  } catch (err) {
    return res.status(err.statusCode || 400).json({ error: 'Invalid request body.' });
  }
  const email = String(body.email || '').trim().toLowerCase();
  if (!email || !email.includes('@') || email.length > 254) {
    return res.status(400).json({ error: 'Please enter a valid email address.' });
  }
  const adminName = SITE.admin_name || 'the site administrator';
  if (!allowed.has(email)) {
    return res.status(403).json({
      error: `That email isn't on the family list yet — ask ${adminName} to add it!`,
    });
  }

  const code = String(crypto.randomInt(10 ** (OTP_DIGITS - 1), 10 ** OTP_DIGITS));
  const exp = Math.floor(Date.now() / 1000) + OTP_TTL_SEC;
  const otpToken = signToken(
    { email, h: hashOtp(email, code, exp, secret), exp },
    otpKey(secret)
  );

  const siteTitle = String(SITE.title || 'Family Tree');
  const safeTitleHtml = escapeHtml(siteTitle);
  const from =
    process.env.AUTH_FROM_EMAIL ||
    SITE.auth_from_email ||
    `${siteTitle.replace(/[<>"]/g, '')} <onboarding@resend.dev>`;
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${resendKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      from,
      to: [email],
      subject: `Your ${siteTitle} sign-in code: ${code}`,
      html: `<div style="font-family:Georgia,serif;max-width:460px;margin:24px auto;color:#1f211d;line-height:1.5">
        <h2 style="font-weight:500;margin:0 0 12px">${safeTitleHtml}</h2>
        <p style="font-family:system-ui,sans-serif;font-size:15px">Enter this ${OTP_DIGITS}-digit code to sign in:</p>
        <div style="font-family:system-ui,monospace;font-size:32px;letter-spacing:6px;font-weight:600;padding:16px 20px;background:#f4f2ec;border-radius:12px;text-align:center;margin:16px 0">${code}</div>
        <p style="font-family:system-ui,sans-serif;font-size:13px;color:#6b6d65">This code expires in 10 minutes. If you didn't request it, you can ignore this email.</p>
      </div>`,
    }),
  });

  if (!r.ok) {
    const detail = await r.text().catch(() => '');
    console.error('Resend error:', r.status, detail);
    return res.status(502).json({ error: 'Could not send email right now. Please try again.' });
  }

  res.setHeader('Set-Cookie', cookieStr(OTP_COOKIE, otpToken, OTP_TTL_SEC, { path: '/api/auth', sameSite: 'Strict' }));
  return res.status(200).json({ ok: true });
};
