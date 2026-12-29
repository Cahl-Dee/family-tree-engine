# Security Policy & Deployment Hardening

## Built-in Protections

- **Build-time living & child redaction (`explorer.py`, `privacy_rules.py`):** Living people are stripped to birth year and state/country only before HTML generation; children under 13 are stripped to name and relationships only, and their photos are deleted from `public/` during deploy via `child_photos.txt`.
- **Fail-closed auth & immediate revocation (`middleware.js`, `api/auth/*`, `api/ask.js`):**
  - The site is private by default. Unless both `SESSION_SECRET` and `ALLOWED_EMAILS` are set, requests fail closed with `503`. `PUBLIC_SITE=true` is the only way to publish without sign-in, and `/api/ask` still refuses anonymous visitors.
  - Sign-in code tokens and session tokens use different signing keys, so the code cookie can never be used as a session (`tests/auth.test.mjs`).
  - Every authenticated request verifies the HMAC-SHA256 signature, requires a valid numeric `exp`, and checks the email against the live `ALLOWED_EMAILS` allowlist — removing an email from `ALLOWED_EMAILS` revokes access immediately without waiting for the 60-day cookie to expire.
  - `ft_otp` is scoped to `Path=/api/auth; HttpOnly; SameSite=Strict; Secure` (in production) and `/api/auth/logout` requires `POST`.
- **XSS & path-traversal defenses (`explorer.py`, `build.py`, `check_integrity.py`, `vercel.json`):**
  - All external and local links are allowlisted to `http://`, `https://`, `documents/`, or `ancestry/media/` with `..` rejected.
  - JSON embedded in `<script>` blocks escapes `</`, `\u2028`, and `\u2029`.
  - Request bodies in `api/_auth.js` enforce strict byte limits (8 KB on auth routes, 64 KB on `/api/ask`).
  - `vercel.json` sets `X-Robots-Tag: noindex, nofollow`, `Referrer-Policy: no-referrer`, `Cache-Control: private, no-store`, `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY`.

## Important Production Recommendations (Vercel)

1. **Always set a strong `SESSION_SECRET`** (at least 32 random bytes, e.g. `openssl rand -hex 32`) and `ALLOWED_EMAILS` on any site containing living family members.
2. **Enable Vercel Firewall rate limiting on `/api/auth/*` and `/api/ask`:**
   Because the built-in 8-digit email code flow is stateless (zero external database dependencies) and cannot count failed attempts, configure a Vercel Firewall rate-limit rule on `/api/auth/request` (e.g. 5 requests / 10 min per IP) and `/api/auth/verify` (e.g. 10 requests / 10 min per IP) to prevent OTP brute-force or email-quota abuse. If `/api/ask` is enabled, also add a rate-limit rule on `/api/ask` (e.g. 20 requests / 10 min per IP) to cap inference spend.
3. **Never put raw living-PII scans in `documents/`:** Keep raw vital sheets or unredacted living-person documents in a separate git-only `private_archive/` directory that is never referenced in `sources.json` or copied to `public/`.
4. **Everything in `documents/` and `ancestry/media/` is deployed,** including files whose source is hidden from the site. Sign-in protects them, but any signed-in relative can open one by its address. Never set `PUBLIC_SITE=true` on a repo with real documents.
5. **The sign-in page tells visitors whether an email is on the family list.** That is deliberate, so relatives get a clear message. Do not treat the list as secret.
6. **Review engine updates before you take them.** Engine code runs inside your family site. The submodule pins one commit, so nothing changes until you run `git submodule update --remote`; read the diff first.
7. **Redaction is a safety net, not a guarantee.** Free-text notes can still name a town outside the US. Read the built page as a stranger would before inviting people.
8. **Protect your AI key and zero-data-retention settings** if you enable `/api/ask`: mint a dedicated consumption API key per family site, keep it strictly in server-side environment variables (never in Git or client code), discard any temporary OAuth setup token once the key is created, and ensure zero data retention is enabled (enforced by default on The Grid; verify your provider's policy if using a custom `AI_BASE_URL`).

## Reporting a Vulnerability

Report security and privacy problems privately through [a GitHub security advisory](https://github.com/Cahl-Dee/family-tree-engine/security/advisories/new), not a public issue. Useful things to include:

- What an attacker or a signed-in relative could see or do
- Steps to reproduce using the `demo/` data (never real family data)
- The commit you tested

Please test only on your own copy, never on someone else's family site.

If you find real personal data in this repository, report it the same way and do not quote it publicly.

Only the latest `main` is supported. Fixes land there, so family repos should review and pull updates regularly.
