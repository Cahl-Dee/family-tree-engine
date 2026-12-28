# Contributing to Family Tree Engine

Thank you for helping! Bug fixes, new features, translations, docs and accessibility improvements are all welcome.

## Ground Rules

1. **Never share real family data.** Not in code, tests, screenshots, issues, pull requests or commit messages. Reproduce problems with the fictional family in `demo/`. This also covers names, dates and places copied from your own tree.
2. **Never weaken privacy.** Living people stay reduced to birth year and state/country. Children under 13 stay at name and relationships only, with no photos.
3. **Keep the engine family-neutral.** Family-specific towns, names and rules belong in a private repo's `site.json` or `site_rules.json`.
4. **No new runtime dependencies.** Python standard library and plain JavaScript only. The built page must not load anything from other sites.
5. **Keep English and Spanish in step.** Add both when you add interface text.

## Before You Start

- **Small fixes:** open a pull request directly.
- **Larger changes:** [open an issue](https://github.com/Cahl-Dee/family-tree-engine/issues/new/choose) first so we can agree on the approach.
- **Security or privacy problems:** report them privately, as described in [SECURITY.md](SECURITY.md).

## Set Up

Fork the repo, then work in a clone of your fork, **not** in the `engine/` folder inside your private family repo. That keeps your family's files away from public commits.

```bash
git clone https://github.com/<you>/family-tree-engine.git
cd family-tree-engine
git checkout -b my-change

# Optional: keep your personal email out of public commits.
# Your noreply address is at https://github.com/settings/emails
git config user.email "<id>+<you>@users.noreply.github.com"
```

You need Python 3.9+. Tests also need Node 20+ and Playwright:

```bash
pip install playwright && playwright install chromium
```

To try a change on your own tree, point the engine at it and build outside both repos:

```bash
mkdir -p /tmp/my-tree
python3 explorer.py --data ~/path/to/private-family-repo --out /tmp/my-tree
```

## Test

CI runs all of this on every pull request.

```bash
# 1. Validate and build the demo
python3 check_integrity.py --data demo
python3 story_check.py --data demo   # read docs/STORY_GUIDE.md before changing story text
rm -rf /tmp/demo-build && mkdir -p /tmp/demo-build
python3 sync.py --data demo --out /tmp/demo-build
cp -r demo/documents /tmp/demo-build/documents
cp vercel.json /tmp/demo-build/vercel.json

# 2. Run the Vercel build and load the server modules
(cd /tmp/demo-build && python3 vercel_build.py)
(cd /tmp/demo-build && for f in middleware.js api/*.js api/auth/*.js; do
  node -e "import(require('path').resolve('$f')).catch(e => { console.error('$f', e); process.exit(1) })"
done)

# 3. Sign-in, AI endpoint and privacy tests
node tests/auth.test.mjs
node tests/ask.test.mjs
python3 tests/privacy_test.py
python3 tests/geocoder_test.py
python3 tests/name_format_test.py
python3 tests/career_classify_test.py

# 4. Browser smoke tests
python3 tests/smoke.py --data demo --public /tmp/demo-build/public --child-photos /tmp/demo-build/child_photos.txt
```

If you change how the site looks, run `python3 tools/screenshots.py` and commit the result. It only reads `demo/`.

## Open a Pull Request

- Keep it to one topic, and say what changed and why.
- Add a test for bug fixes and for anything touching privacy, sign-in or `/api/ask`.
- Read `git diff main` line by line for personal data before you push. Public Git history is hard to erase.
- Changes to sign-in, privacy rules, CI or agent instructions (`AGENTS.md`, `CLAUDE.md`) get extra scrutiny, because engine code runs inside people's private family sites.

**Using AI tools is fine.** You are responsible for what you submit: understand it, test it, and check that your agent did not copy in details from your family repo.

The maintainer reviews in their spare time, so replies can take a while. By contributing, you agree that your work is released under the [MIT License](LICENSE). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).
