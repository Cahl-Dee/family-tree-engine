# Contributing to Family Tree Engine

Thank you for helping improve `family-tree-engine`!

## Ground Rules

1. **No real personal or living-person data:** Keep all examples, tests, and fixtures 100% fictional (`demo/`). Never commit real family records, living-person details, or private keys.
2. **Preserve privacy guarantees:** Never weaken living-person redaction, under-13 stripping, or `child_photos.txt` deploy removal.
3. **Keep the engine data-agnostic:** Family-specific town lists, redaction strings, and source overrides belong in a consumer repo's `site.json` or `site_rules.json`, never hardcoded in `explorer.py`, `build.py`, or `api/`.

## Local Development & Testing

```bash
# 1. Validate the demo dataset
python3 check_integrity.py --data demo

# 2. Build the demo site and sync serverless runtime files
mkdir -p /tmp/demo-build
python3 sync.py --data demo --out /tmp/demo-build
cp -r demo/documents /tmp/demo-build/documents
cp vercel.json /tmp/demo-build/vercel.json

# 3. Run the Vercel build command
(cd /tmp/demo-build && sh -c "$(python3 -c "import json;print(json.load(open('vercel.json'))['buildCommand'])")")

# 4. Verify Node serverless modules load cleanly
(cd /tmp/demo-build && for f in middleware.js api/*.js api/auth/*.js; do
  node -e "import(require('path').resolve('$f')).catch(e => { console.error('$f', e); process.exit(1) })"
done)

# 5. Security and privacy regression tests
node tests/auth.test.mjs
python3 tests/privacy_test.py

# 6. Run Playwright smoke tests (requires playwright + chromium)
python3 tests/smoke.py --data demo --public /tmp/demo-build/public --child-photos /tmp/demo-build/child_photos.txt
```

## Screenshots

If you change how the site looks, run `python3 tools/screenshots.py` and commit the result. Never add a screenshot of a real family's tree, in the repo or in an issue or pull request.

## Submitting a Pull Request

1. Fork the repository and create a feature branch from `main`.
2. Make your changes and verify all checks above pass.
3. Open a Pull Request describing what changed and why.
