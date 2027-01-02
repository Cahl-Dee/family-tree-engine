# Agent & Contributor Guide (`family-tree-engine`)

This repository is the **open-source engine** for building, validating, and hosting privacy-first family history sites.

## Core Principles

1. **Zero real personal data in this repository:**
   - All fixtures, examples, and tests (`demo/`) must remain 100% synthetic/fictional.
   - Never commit real family records, living-person details, private archive scans, local machine paths, or API secrets.
2. **Keep the engine data-agnostic:**
   - Family-specific metadata (site title, admin name, default root IDs, map regions) belongs in a consumer repo's `site.json`.
   - Family-specific geocoding, redaction strings, hidden private sources, and Ancestry export mappings belong in a consumer repo's optional `site_rules.json`.
   - Shared privacy logic lives in `privacy_rules.py` — do not duplicate regexes or allowlists across `build.py`, `explorer.py`, `check_integrity.py`, and `research.py`.
3. **Never weaken privacy or security guarantees:**
   - Living people: state/country only, birth year only (never exact month/day DOB, town/city, street address, ZIP, phone, email, or health info).
   - Children under 13 (`"under13": true` or born within 13 years): name and family relationships only; photos omitted from `explorer.html` and deleted from `public/` via `child_photos.txt`.
   - Fail closed unless `SESSION_SECRET` and `ALLOWED_EMAILS` are both set (or `PUBLIC_SITE=true` is set on purpose); always verify session email against `ALLOWED_EMAILS` on every request.
   - Validate all URLs (`http://`, `https://`, `documents/`, `ancestry/media/`) and local paths (no `..`, strictly contained inside `--data`).
4. **Always animate segmented `.pill` tab sliders:**
   - Every segmented `.pill` control must glide its `.pill-bg` slider smoothly between tabs on click (`syncSlider(pill)` — never pass `instant=true` on user-triggered tab/mode/filter switches; reserve `instant=true` strictly for initial off-screen layout or window resize).
   - `syncSlider()` caches the previous `{x, w}` rect in `_pillPos` keyed by `data-pk` / `id` / button `data-*` names so even views re-rendered via `innerHTML` animate seamlessly from the previous active tab.

## Fast Validation Workflow

After modifying engine scripts or server code, run the parallel fast-check suite (~0.5s) and demo pipeline:

```bash
# 0. Instant symbol & module map before reading/editing engine or web/ UI files (<800 tokens)
python3 tools/codemap.py [keyword]

# 1. Run all non-browser checks in parallel (integrity, story_check, web/js syntax, all Python+Node unit tests)
python3 tools/fast_check.py

# 2. Sync runtime JS and build all demo views into a temp directory
rm -rf /tmp/demo-build && mkdir -p /tmp/demo-build
python3 sync.py --data demo --out /tmp/demo-build
cp -r demo/documents /tmp/demo-build/documents
cp vercel.json /tmp/demo-build/vercel.json

# 3. Run Vercel buildCommand (verifies child_photos.txt removal)
(cd /tmp/demo-build && sh -c "$(python3 -c "import json;print(json.load(open('vercel.json'))['buildCommand'])")")

# 4. Security, privacy, and Playwright smoke tests
python3 tests/privacy_test.py
python3 tests/smoke.py --data demo --public /tmp/demo-build/public --child-photos /tmp/demo-build/child_photos.txt
```

- **Milestone Global Audit Reminder:** Routine PRs are protected by `tests/global_ancestries_test.py` and `tests/init_tree_test.py` inside `fast_check.py`. Whenever a PR makes **substantial changes** to onboarding (`docs/FIRST_RUN.md`, `tools/init_tree.py`, `tools/gedcom.py`), `research.py`, `research_index.py`, `geocoder.py`, `privacy_rules.py`, or name/locale parsing, proactively ask the user if they want to run a fresh-context multi-ancestry subagent audit before release.

## First-Run Onboarding & Ancestor Research Sessions

- **First-time user setup (`docs/FIRST_RUN.md`):** Never act like a passive data-entry form that only echoes back what the user typed. Ask for a minimal seed (user's name + 1–3 **deceased** ancestors, or a `.ged` file), scaffold in one command (`tools/init_tree.py` or `tools/gedcom.py import`), and **immediately run a proactive public-records research pass on deceased ancestors** before opening `explorer.html`. Defer Vercel/Resend/Grid deployment until after the user sees their researched tree. If your environment lacks web search tools, say so upfront in one sentence instead of claiming the engine doesn't support research.
- **Ongoing research:** Work on one person, family or register at a time, query with `research.py` instead of loading whole files, and save findings as you go so another agent can take over. If the model is switched by a safety check, tell the user and point them to [docs/ai-research-tips.md](docs/ai-research-tips.md). Do not reword requests to get around a check.

### Using `research.py` as Your Tree Grows

Once a tree grows beyond a handful of people, **use `engine/research.py` (SQLite+FTS5)** instead of loading `people.json` / `sources.json` / `research_ledger.json` into context:

- **Before searching:** `research.py check-log <name>` (skips ruled-out lookalikes and already-exhausted archives) and `research.py person <id>` / `search <query>` / `path <id1> <id2>` (sub-millisecond lookups).
- **Pick highest-value targets:** `research.py queue` (open leads & brick walls), `research.py bottlenecks` (ranks load-bearing unproven/probable links by upstream blast radius), `research.py migrations --gaps`, and `research.py stats`.
- **Discover regional archives before calling a brick wall exhausted (Floor → Discovery → Scoped Exhaustion):** Run `research.py discover <person-id-or-place>` to get (1) the curated baseline floor (`archive_catalog.json` + repo-local `research_ledger.json["discovered_archives"]` — explicitly a **starting floor, never a ceiling**), and (2) 8-channel archive-discovery meta-queries (civil/vital, religious/parish, property/probate, newspapers/directories, military/migration, cemetery/memorial, local/volunteer, diaspora) tailored to locality, era, and local language. Persist newly found regional portals via `add_ledger.discovered_archives`, and scope every negative ledger entry to a **specific collection/volume/year range** + `unexplored_channels` (never claim `"all online options exhausted"`).
- **Capture safely (single or parallel agents):** `research.py --data . apply patch.json` (transactional, privacy-checked writes; run `research.py apply --schema` to print the JSON patch template) or `research.py --data . apply-dir shards/` (zero-conflict merge of parallel subagent patches), plus `research.py --data . archive-media` for archiving public records/photos and `research.py --data . fix-links` for reciprocal links.
- **Verify & hand off:** `research.py verify` (runs `build.py`, `explorer.py`, and `check_integrity.py`) and `research.py handoff` (`<500`-token snapshot when switching sessions or models).

### Spanish Translation (`languages`)

Spanish site translation is **opt-in** and defaults to English-only (`"languages": ["en"]`) when unset in `site.json`.
- **When `"es"` is not in `site.json` `languages` (default):** Do **not** spend tokens translating `stories.json`, `documents/annotations.json`, `site.json`, `site_rules.json`, or `careers[].story` into Spanish. Write English-only fields (`en`); the engine automatically hides all Spanish UI toggles (`As:` menu, welcome modal, and sign-in page) and `story_check.py` only requires `en`.
- **When `"languages": ["en", "es"]` in `site.json`:** Keep English and Spanish in step across `stories.json`, `documents/annotations.json`, `site.json`, and `site_rules.json`.

### Document Scan Annotations (`annotate_documents`)

Interactive document annotations (`documents/annotations.json` — callout boxes, full transcriptions, and translations) are **opt-in** and default to `"annotate_documents": false` in `site.json`.
- **When `"annotate_documents"` is `false` or unset:** Do **not** spend vision tokens annotating primary document scans automatically unless the user explicitly asks.
- **When `"annotate_documents": true` in `site.json`:** Whenever you capture or archive any new **deceased-only** primary document scan (`documents/` or `ancestry/media/`), send it through the annotation pipeline **in the same PR** (delegate high-resolution visual inspection to a short-lived vision subagent so main context stays lean): add its entry to `documents/annotations.json` with `title`, `date`, `archive`, `lang`, `summary`, verified deceased `people` IDs, 2–4 normalized `[x, y, w, h]` `callouts`, complete verbatim `transcription` (using inline uncertainty tags `[?word]`, `[a|b]`, and `[illegible]` for faint or ambiguous handwriting), full `translation`, and optional `notes`/`compare` links (include both `en` and `es` only when `"es"` is enabled in `site.json` `languages`; otherwise `en` only), then rebuild `explorer.py`.
- **Privacy:** Never annotate scans involving living people or children under 13, pure portraits, blank covers, or viewer screenshots.

### Illustrated Family Stories (`write_stories`)

Hand-crafted chapters in `stories.json` default to `"write_stories": "sample"` in `site.json` so agents wow the user with **1** standout chapter without burning tokens writing every branch upfront.
- Always run `python3 engine/story_check.py --data . --readiness` before writing `stories.json` to verify a branch has enough verified sources and narrative hooks (bio notes, migrations, careers/news, media, or multi-generation depth).
- **`"sample"` (default):** If `stories.json` has 0 chapters and `action=write_sample`, write **1** illustrated chapter for `best_branch` following [docs/STORY_GUIDE.md](docs/STORY_GUIDE.md) (`tree: true` + unambiguous `tree_roles`, complete `map`, `timeline`, curiosity-driven `ask_prompt`, claim-level footnote date & record-type audit, fresh prose with zero invented details or closing-paragraph repetition) and resolve any `story tip:` from `story_check.py`. Stop after 1 chapter — other branches stay auto-generated until the user opts into `"full"`.
- **`"full"` (`true`):** Write and maintain illustrated chapters for all `ready` branches.
- **`"off"` (`false`):** Do not write `stories.json` chapters automatically (the UI still auto-generates chapters from `people.json`).

### Reporting Findings & Relationship Clarity (Mandatory)

Whenever you report new people, upgraded records, or research updates to the user:
1. **Lead with a 1-line totals rollup + a separated-column summary table up front** before any detailed notes.
   - Totals line: `**Totals:** +N new people (old -> new) · N links confirmed · N files archived`.
   - Separate what was added vs. confirmed vs. updated vs. archived into dedicated columns: `Whose Line` | `New People Added` | `Links Confirmed` | `Details Updated` | `Media Archived` (write `0` or `—` explicitly when nothing was added/confirmed in a column).
2. **Always state whose line each person belongs to and their exact role** — never list historical names or towns without anchoring them to a living/primary family member (e.g., `"<Root>'s maternal 4x great-grandparents"`, `"<Spouse>'s paternal line"`, `"<In-law>'s maternal grandparents"`, `"collateral sibling (aunt/uncle line)"`, or `"married-in line"`). Verify the path in `people.json` rather than guessing.
3. **Group details by family branch** (matching the table) so the user can tell at a glance whose ancestry changed and what was added vs. upgraded vs. still open.

## Architecture Overview

- `privacy_rules.py` — Shared `site.json` / `site_rules.json` loader, 50-state allowlist, living-person PII/city detectors, under-13 classifier.
- `build.py` — Validates `people.json` + `sources.json` and generates `TREE.md`, `PEOPLE.md`, and fallback `index.html`.
- `explorer.py` + `web/` (`web/styles.css`, `web/body.html`, `web/js/01_core.js`..`07_app_ask.js`) — Compiles the single-file interactive SPA (`explorer.html`), renders `login.html`, writes `child_photos.txt`, and exports privacy-safe `api/_tree_data.json` + `api/_config.json`. Edit the focused `web/` module directly instead of searching a monolith; run `python3 tools/codemap.py` to locate symbols.
- `find_photos.py` — Finds openly licensed photos on Wikimedia Commons and saves them to `documents/places/`. When writing or refreshing stories, add them (see "Photos of places and events" in the writing standard): in `stories.json` for written chapters, in `site_rules.json` `place_context` for generated ones.
- `story_check.py` — Readability limits for written Family Story chapters (rules in [docs/STORY_GUIDE.md](docs/STORY_GUIDE.md)).
- `check_integrity.py` — Reference, reciprocity, privacy, URL-scheme, and monotonic `--base` anti-overwrite guard.
- `research_index.py` + `research.py` — Zero-dependency SQLite+FTS5 index and CLI (`check-log`, `search`, `query`, `path`, `batch`, `archive-media`, `person`, `sql`, `stats`, `handoff`, `reconcile`, `plan`, `apply`, `apply-dir`, `queue`, `audit`, `fix-links`, `verify`).
- `tools/codemap.py`, `tools/fast_check.py`, `tools/init_tree.py`, `tools/gedcom.py` & `tools/prune_worktrees.py` — Compact symbol map (<800 tokens), parallel unit/syntax/integrity runner (~0.5s), one-command private-repo scaffolder (`init_tree.py`), privacy-safe GEDCOM import/export, and safe merged/clean worktree pruner + `git gc`. Always remove temporary worktrees after PR merge.
- `sync.py` — Syncs `middleware.js` and `api/*.js` from the engine into a consumer data repo and rebuilds views.
- `middleware.js` + `api/` — Optional Vercel Edge auth middleware (HMAC-SHA256 cookies, Resend 8-digit OTP) and streaming read-only AI Historian (`/api/ask`, defaulting to [The Grid](https://thegrid.ai) via `THE_GRID_AI_API_KEY` with `text-prime`, or any OpenAI-compatible provider via `AI_BASE_URL` + `AI_API_KEY` + `AI_MODEL`). When onboarding a user to The Grid, follow `https://thegrid.ai/docs/start-here/programmatic-onboarding.md` to mint a dedicated consumption key named after the project (e.g. `family-tree`, with a suffix if a key with that name already exists) via OAuth 2.0 device flow and store it directly in Vercel env vars — never write keys or OAuth tokens to tracked files.
