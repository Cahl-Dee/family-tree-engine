<div align="center">

# Family Tree Engine

**A privacy-first, zero-dependency static site generator, research CLI, and optional AI Historian for Git-backed family history.**

Compile plain JSON and archived document scans into a single-file interactive explorer (`explorer.html`) with illustrated family stories, Markdown archive, SQLite+FTS5 research database, and passwordless private Vercel site — without locking your family's history into a subscription service.

[![CI](https://github.com/Cahl-Dee/family-tree-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/Cahl-Dee/family-tree-engine/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2d6a4f.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)
[![Zero Runtime Deps](https://img.shields.io/badge/Dependencies-Zero-4a5568.svg)](#quick-start-try-the-demo)

[Launch With an Agent](#launch-your-own-with-an-ai-agent) · [Screenshots](#screenshots) · [Features](#features) · [Quick Start](#quick-start-try-the-demo) · [Use With Your Family Repo](#adopting-with-your-own-private-family-repo) · [Hosting & Security](#hosting-on-vercel)

<br>

![Fan chart of the fictional demo family](docs/screenshots/fan-chart.jpg)

</div>

---

## Credits

- **Inspiration:** this project was kicked off by [this post on X](https://x.com/TylerJBeauchamp/status/2135126507156906114) from [@TylerJBeauchamp](https://x.com/TylerJBeauchamp), showing a 19-generation family tree with documents and a map. Thank you! This is an independent project and is not affiliated with or endorsed by him.
- **Sponsor:** this Repo is sponsored by [The Grid AI](https://thegrid.ai). Optional in-app AI Historian and API (`/api/ask`) can easily be enabled with your own Grid account, bonus signup credits come with your first deposit. Also works with any OpenAI-compatible endpoint.
- **Map data:** country outlines and state and province borders come from [Natural Earth](https://www.naturalearthdata.com/) (public domain), with countries packaged by [world-atlas](https://github.com/topojson/world-atlas). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## Launch Your Own With an AI Agent

Want to spin up a private family tree site right away? Copy and paste this prompt into your AI coding agent (Antigravity, Claude Code, Codex, Cursor, etc.):

```text
Help me launch my own private family tree site using https://github.com/Cahl-Dee/family-tree-engine.

1. Create a new PRIVATE local Git repository for my family's data (never put real personal info in the public engine repo) and add https://github.com/Cahl-Dee/family-tree-engine.git as a git submodule at engine/.
2. Read engine/README.md, engine/AGENTS.md, and engine/SECURITY.md so you follow the exact schema, build workflow, and privacy rules (living people: birth year + state/country only; children under 13: name & relationships only, zero photos).
3. Ask me a few quick setup questions: our family name, who the starting root person(s) should be, whether I have any existing notes/GEDCOM/Ancestry/FamilySearch exports to seed the tree, and whether I want private Vercel hosting with passwordless email sign-in and the optional AI Historian.
4. Initialize site.json, people.json, sources.json, and documents/ with our initial family members, run `python3 engine/sync.py --data . --out .` and `python3 engine/check_integrity.py --data .`, and open the generated explorer.html so I can preview my tree right away.
5. If I want to deploy to Vercel, guide me through setting SESSION_SECRET, ALLOWED_EMAILS, and RESEND_API_KEY while keeping the repo and site private. For the optional AI Historian (/api/ask), help me connect The Grid (https://thegrid.ai): once I sign up, follow https://thegrid.ai/docs/start-here/programmatic-onboarding.md to use The Grid's OAuth 2.0 device flow to mint a dedicated consumption key named after the project (e.g. `family-tree`, adding a suffix if that name already exists) and set THE_GRID_AI_API_KEY directly in Vercel (never writing the key or OAuth token to any tracked file).
```

---

## Why Family Tree Engine?

- **Own your family history in Git.** Store people, relationships, citations, and primary record scans in plain JSON + local files. Every edit is diffable, reviewable, and portable — no proprietary database or recurring subscription.
- **Privacy by construction.** Living people are automatically redacted at build time to birth year and state/country only. Children under 13 (flagged explicitly or detected dynamically by birth year) are stripped to name and relationships only, with their photos removed from deploys via `child_photos.txt`. Hosted sites fail closed (`503`) unless sign-in is configured.
- **Zero-dependency single-file output.** One Python standard-library command compiles your tree into a fast, portable `explorer.html` with pan/zoom SVG charts, an interactive world map, dark mode, bilingual English/Spanish UI, and responsive mobile layout.
- **Stories, not just charts.** Each relative gets an illustrated family story told from their own place in the tree, built from your records and improved by any chapters you write yourself.
- **Clean two-repo architecture.** Keep your family's real data in a **private** repository and pull `family-tree-engine` in as a git submodule (`engine/`). Fork, contribute, and upgrade the engine without ever touching private family records.

```text
your-family-tree (private repo)              family-tree-engine (public repo)
├── people.json, sources.json, site.json     ├── explorer.py, build.py, build_thumbs.py
├── documents/, thumbs/                      ├── privacy_rules.py, check_integrity.py
├── explorer.html (generated)                ├── research.py, research_index.py
└── engine/  ──────────────────────────────► └── middleware.js, api/ (auth + AI Historian)
```

---

## Screenshots

Every person, portrait, and document below is 100% fictional (`demo/`). Portraits are illustrations and records are marked as samples.

**Family Stories** — an illustrated book of your close family and direct ancestors, with footnoted sources, migration maps, and original records one click away.

![A family story chapter from the fictional demo family](docs/screenshots/story.jpg)

| | |
|---|---|
| **Classic pedigree tree**<br>Progressive descendant expansion, active spouse & partner support, birth country flags, and placeholder avatars.<br>![Classic tree](docs/screenshots/classic-tree.jpg) | **Rich person profiles**<br>Sticky drawer header, structured Career & Work / In the News cards with proof badges, and linked local scans.<br>![Profile](docs/screenshots/profile.jpg) |
| **Birthplace & migration map**<br>Curved journey arcs, regional presets, dynamic year-range filter, and variable-speed time-lapse playback (`0.5x–2x`).<br>![Map](docs/screenshots/map.jpg) | **Chronological timeline**<br>Century histogram, interactive year scrubber, event filters, and birth country flags.<br>![Timeline](docs/screenshots/timeline.jpg) |
| **Photos & historical scans**<br>Filterable media gallery with pre-generated thumbnails, zoomable lightbox, and direct external archive links.<br>![Records](docs/screenshots/records.jpg) | **Overview & personalized fun facts**<br>Live tree stats, branch cards, and personalized trivia tailored to whichever relative you view the tree as.<br>![Overview](docs/screenshots/overview.jpg) |
| **Ask the Tree (optional AI Historian)**<br>Unified right-hand drawer (`Search` / `Ask` / `Facts`) backed by streaming, read-only tool calls grounded in your records.<br>![Ask](docs/screenshots/ask.jpg) | **First-class dark mode**<br>Automatic and cohesive dark palette across charts, maps, drawers, and legends.<br>![Dark mode](docs/screenshots/dark-mode.jpg) |

<p align="center">
  <img src="docs/screenshots/mobile.jpg" alt="Mobile responsive profile view" width="280"><br>
  <em>Mobile-responsive navigation, profile drawers, and touch-friendly exploration.</em>
</p>

> [!TIP]
> Regenerate all screenshots anytime with `python3 tools/screenshots.py` (requires Playwright + Chromium). It reads strictly from `demo/` so private data can never leak into screenshots.

---

## Features

### Interactive Single-File Explorer (`explorer.py` → `explorer.html`)
- **Fan Chart & Classic Pedigree Tree** — Smooth pan/zoom, legend-integrated **Color by** selector (branch, country, confidence, media), research-gap highlights, progressive descendant expanders, active spouse & partner (`partner`) display, smart half-sibling grouping, birth country flags, and on-brand placeholder avatars.
- **Birthplace & Migration Map** — Interactive world and regional views with curved migration journeys, dynamic year-range slider, branch/ancestor filters, and time-lapse playback with `0.5x`, `1x`, `1.5x`, and `2x` speed controls.
- **Family Stories** — A personalized, readable story for whoever you view the tree as: a close-family opening, then a chapter for each branch of direct ancestors. Chapters are generated from your data, and you can write richer ones in an optional [`stories.json`](#data-schema) with footnotes, record excerpts, photos, quotations, and migration maps. `story_check.py` keeps written chapters from drifting into lists of names ([writing standard](docs/STORY_GUIDE.md)). Chapters can show small photos of places and events; `find_photos.py` finds openly licensed ones.
- **Timeline & Media Gallery** — Century histogram with right-hand year scrubber, filterable Photos / Certificates / Headstones gallery, zoomable lightbox with first-class `local_file` and external archive links, and fast pre-generated thumbnails (`build_thumbs.py`).
- **Unified Drawers & Perspective Picker** — Switch `"As: …"` in the top-left pill so any relative sees how everyone connects to them; open **Search** (`/`), **Ask**, or **Facts** in a unified right-hand drawer.
- **Bilingual English / Spanish (`en` / `es`)** — Full UI localization including translated image, portrait, and document captions.
- **Shareable Deep Links** — View, active person, and drawer state persist in the URL hash for clean browser back/forward navigation and link sharing.

### Privacy & Security by Construction (`privacy_rules.py`, `middleware.js`, `api/`)
- **Build-Time Redaction** — Living people are reduced to names, relationships, birth year only, and state/country only (never exact DOB, town/city, street address, ZIP, phone, email, or health details). Living-person profile notices link directly to the built-in Data Privacy modal.
- **Dynamic Child Protection** — Children under 13 (`"under13": true` or dynamically detected from birth year) show only name and family relationships; their photos are excluded from `explorer.html` and deleted from `public/` via `child_photos.txt`.
- **Fail-Closed Passwordless Auth** — Optional Vercel Edge middleware + Resend 8-digit email OTP + HMAC-SHA256 cookies with immediate revocation via `ALLOWED_EMAILS` and zero external database dependencies. See [SECURITY.md](SECURITY.md).

### Grounded AI Family Historian (`/api/ask`) — Sponsored by [The Grid](https://thegrid.ai)
- Optional streaming assistant with read-only tools (`search_people`, `get_person`, `get_relationship`, `get_ancestors`, `get_descendants`, `get_stats`, `search_sources`) that only ever inspect the privacy-redacted tree and answer from the active viewer's perspective.
- **Works out of the box with [The Grid](https://thegrid.ai)** (`THE_GRID_AI_API_KEY`, defaulting to the `text-prime` tier with zero data retention and no prompt training; free starter credits are awarded after a first deposit). Agents can mint a dedicated key via The Grid's OAuth 2.0 device flow ([programmatic onboarding](https://thegrid.ai/docs/start-here/programmatic-onboarding.md)). Also supports any OpenAI-compatible endpoint via `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.

### Fast Research CLI & Integrity Guard (`research.py`, `check_integrity.py`, `build.py`)
- **Zero-Dependency SQLite+FTS5 CLI (`research.py`)** — Sub-millisecond search (`search`, `check-log`, `person`, `sql`), gap planning (`plan`, `queue`, `stats`, `reconcile`), and transactional batch capture (`apply`, `apply-dir`) designed for both humans and parallel AI research agents.
- **Anti-Overwrite Integrity Guard (`check_integrity.py`)** — Validates references, reciprocal links, URL schemes, local assets, living/child privacy rules, and `--base origin/main` monotonic checks so records are never silently dropped.
- **Markdown Archive (`build.py`)** — Generates `TREE.md` (Mermaid diagram), `PEOPLE.md`, and a lightweight fallback `index.html` for private working notes.

---

## Quick Start (Try the Demo)

Requires only **Python 3.9+** — no `pip install` or `npm install` needed.

```bash
git clone https://github.com/Cahl-Dee/family-tree-engine.git
cd family-tree-engine

# Validate, build Markdown/HTML, and open the fictional demo explorer
python3 check_integrity.py --data demo
python3 story_check.py --data demo
python3 build.py --data demo --out /tmp/demo-out
python3 explorer.py --data demo --out /tmp/demo-out
open /tmp/demo-out/explorer.html
```

Try the SQLite+FTS5 research CLI on the demo dataset:

```bash
FAMILY_TREE_DATA=demo python3 research.py stats
FAMILY_TREE_DATA=demo python3 research.py search Rossi
```

---

## Adopting With Your Own Private Family Repo

> [!WARNING]
> **Do not put family data in a fork of this repo.** GitHub forks of a public repo are always public. Create a separate private repo for your family and add the engine as a submodule, as below. Fork only to contribute code.

1. **Create a private Git repository** for your family's data (`people.json`, `sources.json`, `site.json`, `documents/`, and optionally `stories.json`).
2. **Add `family-tree-engine` as a git submodule:**
   ```bash
   git submodule add https://github.com/Cahl-Dee/family-tree-engine.git engine
   ```
   Add a `.gitignore` with `__pycache__/`, `*.pyc`, `research.db`, `.env*` and `public/`.
3. **Configure `site.json`** in your private repo root:
   ```json
   {
     "title": "Your Family Tree",
     "family_name": "Your Family Tree",
     "admin_name": "Alex",
     "root_ids": ["root_person_id"],
     "auth_from_email": "Your Family Tree <onboarding@resend.dev>",
     "overview_subtitle_en": "Explore {first}'s family history and records.",
     "default_region": "World"
   }
   ```
   Optional `site.json` fields:
   - `languages`: Array of enabled UI languages (defaults to `["en"]`). Spanish translation is **opt-in**: set `"languages": ["en", "es"]` to enable the Spanish UI, language toggles (in the `As:` menu, welcome modal, and sign-in page), browser language detection, and bilingual `story_check.py` checks. Left English-only by default so sites that don't need Spanish don't spend AI tokens translating stories or annotations. When `"es"` is enabled, you can also set `title_es`, `admin_name_es` (defaults to `admin_name` or `"el administrador del sitio"`), and `overview_subtitle_es`.
   - `welcome`: First-visit intro modal shown once per device (enabled by default). Set `"welcome": false` to disable, or pass an object `{ "version": "1", "en": { "title", "intro", "items", "privacyNote", "cta", "menuLabel" }, "es": { ... } }` to customize any field (supports `{title}`, `{title_es}`, `{admin_name}`, `{admin_name_es}`).
   - `annotate_documents`: Opt-in boolean (defaults to `false`) controlling whether AI research agents should automatically transcribe, translate, and annotate archived primary document scans into `documents/annotations.json`. Left `false` by default so users only spend vision tokens on document annotations if they explicitly opt in.
4. **Sync runtime files, build views (and optional thumbnails), and validate:**
   ```bash
   python3 engine/sync.py --data . --out .
   python3 engine/build_thumbs.py --data . --out .   # optional (macOS sips)
   python3 engine/check_integrity.py --data . --base origin/main
   python3 engine/story_check.py --data .           # if you write stories.json
   ```
5. **Pull engine updates anytime** (review the diff before updating):
   ```bash
   git submodule update --remote engine
   python3 engine/sync.py --data . --out .
   ```

---

## Data Schema

<details>
<summary><strong><code>people.json</code></strong> — Array of person records</summary>

- `id` (string, required): unique slug
- `name` (string, required): full display name
- `gen` (integer, required): generation number (`0` youngest, `1` current, `2` parents, `3` grandparents…)
- `born`, `birthplace`, `died`, `buried` (strings, optional)
- `living` (boolean, optional), `under13` (boolean, optional), `adult` (boolean, optional)
- `sex` (string, optional): `"f"` or `"m"`, only when a record states it. Relationship words stay neutral without it
- `photo` (string, optional): relative path under `documents/`
- `parents`, `spouses`: arrays of `{"id": "...", "status": "confirmed" | "probable" | "unproven", "divorced": false, "partner": false}`
- `siblings`: array of person IDs (optional)
- `other_names`: array of `{"name": "...", "where": "..."}`
- `careers`: array of `{"role": "...", "org": "...", "years": "...", "place": "...", "summary": "...", "confidence": "confirmed|probable|unproven", "source": "source_id"}`. A military entry may add `"story": {"en": "…"}` (add `"es"` only if `"es"` is enabled in `site.json` `languages`), which generated Family Stories quote as written ([writing standard](docs/STORY_GUIDE.md))
- `news`: array of `{"title": "...", "publication": "...", "date": "...", "url": "...", "summary": "...", "confidence": "confirmed|probable|unproven", "source": "source_id"}`
- `notes`, `public_notes`: arrays of strings (inline Markdown links `[label](url)` supported)
- `sources`: array of source IDs from `sources.json` (every person must have at least one source)

</details>

<details>
<summary><strong><code>sources.json</code></strong> — Source &amp; media citations</summary>

Object mapping `source_id` → object:
- `title` (string, required): citation or caption text
- `url` (string, optional): external archive URL (`https://…`) or local asset path
- `local_file` (string, optional): first-class local archived scan under `documents/` or `ancestry/media/` (displayed in the lightbox alongside the external archive link in `url`)
- `shows_child` (boolean, optional): set `true` for any image showing a child under 13 so it is excluded from `explorer.html` and deleted from `public/` at deploy time

</details>

<details>
<summary><strong>Optional <code>stories.json</code></strong> — Written Family Story chapters</summary>

Family Stories work without this file. Add it to replace generated chapters with ones you have written; see [`demo/stories.json`](demo/stories.json) for an example and [the writing standard](docs/STORY_GUIDE.md) before drafting.

A chapter with `"tree": true` opens with a small family tree of the people it names, oldest first. `"tree_roles"` gives each person a few words about their part in the story, keyed by person ID: `{"some_id": {"en": "Sailed in 1868"}}` (include `"es"` when `"es"` is enabled in `site.json` `languages`). Keep them under about 32 characters.

- `title`, `subtitle`: `{"en": "…"}` (plus `"es"` when `"es"` is enabled in `site.json` `languages`)
- `chapters`: array of chapters
  - `id` (string, required), `num`, `years`, `title`, `subtitle`
  - `branch_person`: the ancestor the chapter follows; it is shown as their own story to that person's descendants
  - `sources`: source IDs from `sources.json`
  - `ask_prompt` (optional): `{"en": "…"}` (plus `"es"` if enabled) question offered to the AI Historian
  - `blocks`, in reading order:
    - `p`: `en` (and `es` when enabled) text, with `[[person_id|Name]]` links and `[^source_id]` footnotes
    - `quote`: `en` (and `es` when enabled), `cite` — words someone actually set down
    - `crop`: an excerpt of a record, as `url`, `box` (`[x, y, width, height]`, each 0–1) and a short `caption`
    - `scans`: `items` of `{"u": path, "t": caption, "k": "photo" | "doc"}`; photos are shown in the story, documents fold away
    - `map`: `title` and at least two `points` of `{"label", "lat", "lon"}`
- `timeline` (optional): dated events (`year`, `title`, `body`, `people`, `image`, `chapter`) shown on the Timeline view

A military entry in a person's `careers` can also carry a `story`, which generated chapters quote as written.

</details>

<details>
<summary><strong>Optional <code>site_rules.json</code></strong> — Private repo customizations</summary>

Customize geocoding coordinates, living-person text redactions, hidden private sources, Ancestry export mappings, extra country/region patterns, and research lineages without modifying engine code.

</details>

---

## Hosting on Vercel

Copy `vercel.json` and `vercel_build.py` into your private repo, import it in Vercel, and configure your environment variables:

| Variable | Required | Purpose |
| --- | :---: | --- |
| `SESSION_SECRET` | Yes (private) | Random 32+ byte secret (`openssl rand -hex 32`) for HMAC-SHA256 session cookies |
| `ALLOWED_EMAILS` | Yes (private) | Comma- or newline-separated `email:person_id` allowlist (e.g. `alex@example.com:alex_id`) |
| `RESEND_API_KEY` | Yes (private) | Sends 8-digit passwordless login codes via [Resend](https://resend.com/) |
| `AUTH_FROM_EMAIL` | Optional | Custom sender header for login code emails |
| `THE_GRID_AI_API_KEY` | Optional | Enables the read-only `/api/ask` AI Family Historian via [The Grid](https://thegrid.ai) (`text-prime` default, zero data retention; agent OAuth setup in [onboarding docs](https://thegrid.ai/docs/start-here/programmatic-onboarding.md)) |
| `PUBLIC_SITE` | Demo only | Set `true` *only* for a public demo tree with zero real family data; `/api/ask` still requires sign-in |

> [!TIP]
> `/api/ask` supports any OpenAI-compatible provider: override the Grid tier with `THE_GRID_AI_MODEL`, or point at another endpoint by setting `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.

> [!IMPORTANT]
> The site is **private by default**: without `SESSION_SECRET` and `ALLOWED_EMAILS`, middleware responds `503`. Read [SECURITY.md](SECURITY.md) before deploying a private family tree.

---

## Using With AI Coding Agents

`family-tree-engine` is designed to work seamlessly with AI coding and research agents. It ships with [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) documenting the architecture, privacy invariants, and full validation pipeline, plus `research.py` for sub-millisecond FTS5 queries and conflict-free shard merges (`apply-dir`).

**For researching ancestors, we suggest starting with an agent other than Claude, such as Gemini or ChatGPT.** Claude's safety checks can flag ordinary genealogy and switch models partway through. See [Researching ancestors with AI agents](docs/ai-research-tips.md) for how to move between agents, and for workarounds if you must use Claude.

---

## Contributing & License

Contributions, bug reports, and ideas are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines and test commands, and the [Code of Conduct](CODE_OF_CONDUCT.md). Report security or privacy problems privately, as described in [SECURITY.md](SECURITY.md).

Released under the [MIT License](LICENSE).
