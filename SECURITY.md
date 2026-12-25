# Security Policy & Deployment Hardening

## Built-in Protections

- **Build-time living & child redaction (`explorer.py`, `privacy_rules.py`):** Living people are stripped to birth year and state/country only before HTML generation; children under 13 are stripped to name and relationships only, and their photos are deleted from `public/` during deploy via `child_photos.txt`.
- **Fail-closed auth & immediate revocation (`middleware.js`, `api/auth/*`, `api/ask.js`):**
  - If only one of `SESSION_SECRET` or `ALLOWED_EMAILS` is set, requests fail closed with `503`.
  - Every authenticated request verifies the HMAC-SHA256 signature, requires a valid numeric `exp`, and checks the email against the live `ALLOWED_EMAILS` allowlist — removing an email from `ALLOWED_EMAILS` revokes access immediately without waiting for the 60-day cookie to expire.
  - `ft_otp` is scoped to `Path=/api/auth; HttpOnly; SameSite=Strict; Secure` (in production) and `/api/auth/logout` requires `POST`.
- **XSS & path-traversal defenses (`explorer.py`, `build.py`, `check_integrity.py`, `vercel.json`):**
  - All external and local links are allowlisted to `http://`, `https://`, `documents/`, or `ancestry/media/` with `..` rejected.
  - JSON embedded in `<script>` blocks escapes `</`, `\u2028`, and `\u2029`.
  - Request bodies in `api/_auth.js` enforce strict byte limits (8 KB on auth routes, 64 KB on `/api/ask`).
  - `vercel.json` sets `X-Robots-Tag: noindex, nofollow`, `Referrer-Policy: no-referrer`, `Cache-Control: private, no-store`, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY`.

## Important Production Recommendations (Vercel)

1. **Always set a strong `SESSION_SECRET`** (at least 32 random bytes, e.g. `openssl rand -hex 32`) and `ALLOWED_EMAILS` on any site containing living family members.
2. **Enable Vercel Firewall rate limiting on `/api/auth/*`:**
   Because the built-in 6-digit email OTP flow is stateless (zero external database dependencies), configure a Vercel Firewall rate-limit rule on `/api/auth/request` (e.g. 5 requests / 10 min per IP) and `/api/auth/verify` (e.g. 10 requests / 10 min per IP) to prevent OTP brute-force or email-quota abuse.
3. **Never put raw living-PII scans in `documents/`:** Keep raw vital sheets or unredacted living-person documents in a separate git-only `private_archive/` directory that is never referenced in `sources.json` or copied to `public/`.
4. **Configure zero data retention on your AI provider** if you enable `/api/ask`.

## Reporting a Vulnerability

Please open a private security advisory on GitHub (or contact the repository maintainers directly) rather than filing a public issue with exploit details.
