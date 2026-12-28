# CLAUDE.md

Instructions for Claude Code and other AI coding assistants working in `family-tree-engine`.

See [AGENTS.md](AGENTS.md) for the full architecture, privacy/security invariants, and validation commands.

## Quick Rules

1. **Never add real personal or family data** to this repository. Keep `demo/` 100% fictional.
2. **Never hardcode family names, person IDs, local paths, or emails** in engine code — expose them via `site.json` or `site_rules.json`.
3. **Never commit `__pycache__/`, `*.pyc`, `research.db`, or build outputs** (`explorer.html`, `public/`, `api/_tree_data.json`, `api/_config.json`).
4. **Always run validation before opening a PR:**
   - `python3 check_integrity.py --data demo`
   - `python3 story_check.py --data demo` (read `docs/STORY_GUIDE.md` before changing story text)
   - `python3 sync.py --data demo --out /tmp/demo-build`
   - Node import checks on `middleware.js`, `api/*.js`, `api/auth/*.js`
   - `python3 tests/smoke.py --data demo --public /tmp/demo-build/public --child-photos /tmp/demo-build/child_photos.txt` (when Playwright is installed)
5. **Adopting this engine in a private family repo:**
   - Add this repo as a git submodule at `engine/` in your **private** family data repo.
   - Create `site.json` (and optional `site_rules.json` / `privacy.json`) in your private repo.
   - Run `python3 engine/sync.py --data . --out .` whenever you update data or pull engine updates (`git submodule update --remote engine`).
