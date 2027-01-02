<div align="center">

# Family Tree Engine

**Turn 2–3 grandparent names or a GEDCOM export into an AI-researched, privacy-first family history site, migration map, and illustrated story book.**

A zero-dependency static site generator, SQLite+FTS5 genealogy research CLI, and optional AI Historian (Tory) for Git-backed family history. Compile plain JSON and archived document scans into a single-file interactive explorer (`explorer.html`) with passwordless private Vercel hosting — without locking your family's history into a subscription service.

[![CI](https://github.com/Cahl-Dee/family-tree-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/Cahl-Dee/family-tree-engine/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Explore_Now-1d6f42?style=flat)](https://cahl-dee.github.io/family-tree-engine/)
[![License: MIT](https://img.shields.io/badge/License-MIT-2d6a4f.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab.svg)](https://www.python.org/)
[![Zero Runtime Deps](https://img.shields.io/badge/Dependencies-Zero-4a5568.svg)](#quick-start-try-the-demo)

[**Live Demo**](https://cahl-dee.github.io/family-tree-engine/) · [Launch With an Agent](#launch-your-own-with-an-ai-agent) · [Screenshots](#screenshots) · [Features](#features) · [Quick Start](#quick-start-try-the-demo) · [Use With Your Family Repo](#adopting-with-your-own-private-family-repo) · [Hosting & Security](#hosting-on-vercel)

<br>

![Fan chart of the fictional demo family](docs/screenshots/fan-chart.jpg)

</div>

---

## Credits

- **Inspiration:** this project was kicked off by [this post on X](https://x.com/TylerJBeauchamp/status/2135126507156906114) from [@TylerJBeauchamp](https://x.com/TylerJBeauchamp), showing a 19-generation family tree with documents and a map. Thank you! This is an independent project and is not affiliated with or endorsed by him.
- **Sponsor:** this repo is sponsored by [The Grid AI](https://thegrid.ai). Optional in-app AI Historian (Tory) and API (`/api/ask`) can easily be enabled with your own Grid account, bonus signup credits come with your first deposit. Also works with any OpenAI-compatible endpoint.
- **Map data:** country outlines and state and province borders come from [Natural Earth](https://www.naturalearthdata.com/) (public domain), with countries packaged by [world-atlas](https://github.com/topojson/world-atlas). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- **Ethical archive & georeferencing tools:** `tools/loc_archive_cli.py`, `tools/archive_apis.py`, `tools/refusals.py`, and `tools/georeference.py` are adapted from [starl3xx/ethical-genealogy-agent-kit](https://github.com/starl3xx/ethical-genealogy-agent-kit) (MIT License).

---

## Launch Your Own With an AI Agent

Want to spin up a private family tree site — and have your agent **immediately research your deceased ancestors** instead of making you fill out a database by hand? Copy and paste this prompt into an AI coding agent with **web search and local terminal access enabled** (Antigravity, Codex, Cursor, Claude Code, etc. — for heavy ancestor research, see [docs/ai-research-tips.md](docs/ai-research-tips.md) on choosing a model):

```text
Help me launch my own private family tree site using https://github.com/Cahl-Dee/family-tree-engine.

Your #1 goal on this first run is to surprise me with verified public-record discoveries about my deceased ancestors — NOT to act like a passive data-entry form that only echoes back what I type.

1. Read engine/docs/FIRST_RUN.md (and follow engine/AGENTS.md + engine/SECURITY.md for schema and privacy: living people = birth year + region/country only, never researched; children under 13 = name & relationships only, zero photos). If you don't have web search enabled in this environment, tell me upfront in one sentence.
2. Create a new PRIVATE local Git repository for my family's data (never put real personal info in the public engine repo) and add https://github.com/Cahl-Dee/family-tree-engine.git as a git submodule at engine/.
3. Ask me ONE quick question only: my name (and region/country) plus 1–3 DECEASED grandparents or great-grandparents (names + rough years/places) — OR a .ged GEDCOM file if I have one. Do NOT ask about Vercel, hosting, or optional config yet.
4. Scaffold the repo in one command (`python3 engine/tools/init_tree.py ...` or `python3 engine/tools/gedcom.py import ...`), then IMMEDIATELY run a focused public-records research pass on my deceased ancestors in their local language and region (obituaries/death notices, civil/parish/census archives, digitized newspapers, immigration/memorial records). Add every verified discovery (matched on >=2 signals) with source citations to people.json and sources.json, and log dead ends in research_ledger.json. Then run `python3 engine/story_check.py --data . --readiness`: if a branch is ready, craft 1 standout illustrated sample chapter in stories.json (following engine/docs/STORY_GUIDE.md) and stop at 1 chapter until I enable full stories.
5. Run `python3 engine/sync.py --data . --out . --geocode` (omit `--geocode` if offline) and `python3 engine/check_integrity.py --data .`, open the generated explorer.html right away, and show me what you discovered. Ask me to confirm the match looks right — and once I confirm, offer to kick off a deeper multi-generation research pass (or optional private Vercel hosting + Tory AI Historian via https://thegrid.ai).
```

<details>
<summary><strong>Already have a GEDCOM export (Ancestry / FamilySearch / MyHeritage) or only using a web chat?</strong></summary>

- **From a `.ged` GEDCOM export (no AI agent required — 2 commands):**
  ```bash
  python3 engine/tools/gedcom.py import path/to/tree.ged --out . --redact-living-places
  python3 engine/sync.py --data . --out . --geocode && open explorer.html
  ```
  Exports back out anytime with `python3 engine/tools/gedcom.py export --data . --out tree.ged --format 7.0` (with living-person privacy verified automatically).
- **Web chat only (ChatGPT, Grok, Gemini web without a local terminal):** Ask your chat model (with web search on) to research 2–3 **deceased** grandparents and return a JSON patch (`upsert_sources` + `upsert_people`), or open a free [GitHub Codespace](https://github.com/features/codespaces) on your private repo to run the commands above in the browser.

</details>

---

## Why Family Tree Engine?

- **Own your family history in Git.** Store people, relationships, migrations, citations, stories, and primary record scans in plain JSON + local files. Every edit is diffable, reviewable, and portable — no proprietary database or recurring subscription.
- **Privacy by construction.** Living people are automatically redacted at build time to birth year and state/country only. Children under 13 (flagged explicitly or detected dynamically by birth year) are stripped to name and relationships only, with their photos removed from deploys via `child_photos.txt` and excluded from `thumbs/`, annotations, and AI responses. Hosted sites fail closed (`503`) unless sign-in is configured.
- **Zero-dependency single-file output.** One Python standard-library command compiles your tree into a fast, portable `explorer.html` with pan/zoom Canvas+SVG charts, geographic clustering map, dark mode, opt-in bilingual English/Spanish UI (plus partial Hindi, Tamil, Telugu and Kannada), and responsive mobile layout.
- **Mixed heritage in one tree.** Native-script names, naming conventions, lineage details, South Asian family words and Partition-era places are set per person or chosen by the viewer, so one branch's customs never apply to another's. See [Multi-heritage and South Asian families](#multi-heritage-and-south-asian-families).
- **Stories, not just charts.** Each relative gets an illustrated family story in Scroll or Book mode, built automatically from your records and enriched by any chapters you write yourself.
- **Clean two-repo architecture.** Keep your family's real data in a **private** repository and pull `family-tree-engine` in as a git submodule (`engine/`). Fork, contribute, and upgrade the engine without ever touching private family records.

```text
your-family-tree (private repo)              family-tree-engine (public repo)
├── people.json, sources.json, site.json     ├── explorer.py, build.py, build_thumbs.py
├── stories.json, research_ledger.json       ├── privacy_rules.py, check_integrity.py
├── documents/, thumbs/                      ├── research.py, migrations.py, geocoder.py
├── explorer.html (generated)                ├── web/ (styles.css, body.html, js/*.js)
└── engine/  ──────────────────────────────► └── middleware.js, api/ (auth + Tory)
```

---

## Screenshots

Every person, portrait, document, and illustration below is 100% fictional (`demo/`).

**Family Stories** — an illustrated book of your close family and direct ancestors, with chapter mini-trees, place scenes, record crops, footnoted sources, and migration maps.

![A family story chapter from the fictional demo family](docs/screenshots/story.jpg)

| | |
|---|---|
| **Classic pedigree tree**<br>Progressive descendant expansion, married, divorced & partner (`partner`) links, half-siblings, flags, and portraits.<br>![Classic tree](docs/screenshots/classic-tree.jpg) | **Rich person profiles**<br>Sticky drawer header, adaptive tabs (`Overview` / `Life` / `Media` / `Family` / `Sources`), connection card, vitals, and thumbnails.<br>![Profile](docs/screenshots/profile.jpg) |
| **Birthplace & migration map**<br>Geographic overlap clustering, curved journey arcs, regional presets, heatmap, year filters, and Play (`0.5x–2x` + WebM export).<br>![Map](docs/screenshots/map.jpg) | **Tory (optional AI Historian)**<br>Grounded streaming answers with inline person chips, coastline map cards, annotated doc cards, sources tray, and copy button.<br>![Tory](docs/screenshots/ask.jpg) |
| **Records gallery & cited sources**<br>Unified under Overview with media type filters (`Photo` / `Headstone` / `Scan`), thumbnails, and grouped citations.<br>![Records](docs/screenshots/records.jpg) | **Chronological timeline**<br>Century histogram, year scrubber, sort labels (`Oldest` / `Newest`), migration status badges, and Stories vs. Events views.<br>![Timeline](docs/screenshots/timeline.jpg) |
| **Overview hub**<br>Personalized intro for whoever you view the tree as, live stats, Story shortcut, and branch cards.<br>![Overview](docs/screenshots/overview.jpg) | **First-class dark mode**<br>Automatic dark palette matching `prefers-color-scheme` across charts, maps, drawers, and legends.<br>![Dark mode](docs/screenshots/dark-mode.jpg) |
| **Interactive Document Reader**<br>Callout zoom boxes, top metadata card (`Date` / `Language` / `Location` / `Source`), location mini-map, parsed text, and `Explain with Tory`.<br>![Document reader](docs/screenshots/document-reader.jpg) | **Mobile-responsive exploration**<br>Touch-friendly navigation, adaptive profile sheets, and readable drawers on phones.<br><p align="center"><img src="docs/screenshots/mobile.jpg" alt="Mobile responsive profile view" width="230"></p> |

| | |
|---|---|
| **Multi-heritage profiles**<br>Name in its own script, family word beside the English relation, date in another calendar and naming details; lineage sits closed below.<br>![Profile of a fictional Tamil grandmother](docs/screenshots/multi-heritage.jpg) | **Family words in the `As:` menu**<br>Each viewer picks English only, Hindi, Punjabi, Tamil, Kannada, Malayalam or Telugu.<br>![Kinship word choices in the As: menu](docs/screenshots/kinship-words.jpg) |

<details>
<summary><strong>More screenshots: Tree Color Modes, Careers Drawer, Book Mode, Lightbox, Tory, Map Drawer, Research Clues &amp; Spanish UI (13 shots)</strong></summary>

<br>

| | |
|---|---|
| **Color tree by birth country**<br>Switch the legend **Color** selector to `Birth country` to visualize geographic origins across generations.<br>![Color tree by birth country](docs/screenshots/tree-color-country.jpg) | **Color tree by career**<br>Color wedges by trade/profession (`Artisans`, `Business`, `Education`, `Healthcare`, `STEM`, `Arts`, `Military`, `Farming`) with click-to-filter counts.<br>![Color tree by career](docs/screenshots/tree-color-career.jpg) |
| **Careers drawer**<br>Era/generation stacked breakdown, category filter chips, sort controls, and one-click `Color tree by career` jump.<br>![Careers drawer](docs/screenshots/careers-drawer.jpg) | **Story Book mode**<br>Paginated reading with table-of-contents bar, reading progress, and arrow-key page turns.<br>![Story book mode](docs/screenshots/story-book.jpg) |
| **Headstone lightbox**<br>`Headstone Photo` medium badge with auto-tagged burial location and mini-map.<br>![Headstone lightbox](docs/screenshots/lightbox-headstone.jpg) | **Drawing & sketch lightbox**<br>`Drawing / Illustration` badge, structured metadata, and linked people.<br>![Drawing lightbox](docs/screenshots/lightbox-drawing.jpg) |
| **Profile Life tab**<br>Chronological life rail ending at death/burial, plus Career, Education, and In the News proof cards.<br>![Profile life tab](docs/screenshots/profile-life.jpg) | **Map Pin Drawer**<br>Cluster sub-place chips, `Ask Tory about <place>`, face strip, and `People` / `Events` / `Stories` / `Records` tabs.<br>![Places pin drawer](docs/screenshots/places-pin-drawer.jpg) |
| **Research clues sub-tab**<br>Opt-in global toggle revealing `Exhausted online` vs. `Not yet researched` leads and `Share clue` actions.<br>![Research clues](docs/screenshots/research-clues.jpg) | **Tory Fun Facts & wide mode**<br>Unified Fun Facts inside Tory with widen toggle, portraits, copy button, and `Show me another fun fact`.<br>![Tory fun facts](docs/screenshots/tory-fun-facts.jpg) |
| **Tory document handoff**<br>Launch Tory straight from a document with a return breadcrumb, highlighted callout card, and expanded `Sources checked` tray.<br>![Tory doc handoff](docs/screenshots/ask-doc-handoff.jpg) | **Timeline Stories view**<br>Dated narrative story cards with per-card relationship badges, thumbnails, and chapter links.<br>![Timeline stories](docs/screenshots/timeline-stories.jpg) |

<p align="center">
  <img src="docs/screenshots/spanish-ui.jpg" alt="Opt-in Spanish UI and As: menu" width="680"><br>
  <em>Opt-in Spanish localization (<code>"languages": ["en", "es"]</code>) across navigation, <code>As:</code> menu, drawer notes, careers/news, and media captions.</em>
</p>

</details>

> [!TIP]
> Regenerate all 27 screenshots anytime with `python3 tools/screenshots.py` (requires Playwright + Chromium, and fonts for Devanagari, Gurmukhi, Tamil, Kannada, Malayalam and Telugu). It reads strictly from `demo/` and mocks `/api/auth/me` + `/api/ask` in-memory over Playwright routing — zero network calls and zero private data ever touch screenshots.

---

## Features

### Interactive Single-File Explorer (`explorer.py` + `web/` → `explorer.html`)
- **Overview Hub, Records & Research** — Personalized Summary dashboard, filterable **Records** gallery (`Photos` / `Headstones` / `Scans` + grouped citations), and an optional **Research** sub-tab (visible when Research clues is turned on) separating exhausted online archives (`⊘`) from open leads (`○`).
- **Fan Chart & Classic Pedigree Tree** — Smooth Canvas+SVG pan/zoom, legend-integrated **Color by** selector (`branch`, `confidence`, `country`, `media`, `career`), click-to-filter legend counts, research-gap highlights, progressive descendant expanders, spouse/divorced/non-married (`partner`) display, smart half-sibling grouping, birth flags, and placeholder avatars.
- **Birthplace & Migration Map** — Overlap-based geographic clustering with smart regional labels, curved flowing journey arcs, regional presets (including India & South Asia), region-only and border-moved pins, a move-type filter, dual year-range slider, branch/endpoint/heatmap filters, active filter chips, **high-zoom Esri World Gray Canvas street tiles + georeferenced historical map overlays** (`site_rules.json` `map_overlays` + `tools/georeference.py`) with Blend/Wipe controls and leave-one-out accuracy badges, **time-lapse Play (`0.5x–2x`) with WebM video recording**, and a **Pin Drawer** with `People` / `Events` / `Stories` / `Records` tabs and `Ask Tory about <place>`.
- **Family Stories (Scroll & Book Mode)** — Personalized close-family opening and ancestor chapters built automatically from your data, or authored in [`stories.json`](#data-schema) with chapter mini-trees (`tree: true`), `p`, `quote`, `scene`, `crop`, `wipe` (**Then/Now split-compare sliders**, aligned by default via `tools/align_wipe.py`), `scans`, and `map` blocks. Checked by `story_check.py` ([writing standard](docs/STORY_GUIDE.md)); `find_photos.py` fetches openly licensed place photos.
- **Interactive Lightbox & Document Reader** — Medium badges (`Photograph`, `Drawing / Illustration`, `Painting`, `Postcard`, `Headstone Photo`, `Archival Record`), top structured metadata card (`Date` / `Language` / `Location` / `Source`), ages in photos, Google Photos-style location mini-map, adjacent image preloading with spinner, auto burial tagging for headstones, **Then & Now Split-Wipe** (`ann.wipe` or optional live Google Street View Static API via `street_view_api_key`), one-click **"Open today in Street View ↗"** deep links for geocoded street-address photos (`ann.street_view`), and callout boxes / transcriptions / translations / record comparisons from `documents/annotations.json`.
- **Timeline (Events & Stories)** — Century histogram with right-hand draggable year scrubber, `Oldest first` / `Newest first` sort, ancestor vs. everyone scope, migration confidence badges (`confirmed` / `probable` / `inferred`), and a narrative **Stories** view with per-card relationship badges.
- **Adaptive Person Profile & `As:` Perspective Picker** — Switch `"As: …"` (`/` for Search, keyboard-navigable dropdown) to view relationships from any relative's perspective; profile tabs adapt cleanly (`Overview`, `Life`, `Media`, `Family`, `Sources`) with multi-path kinship mini-trees, localized notes/careers/education/news, and living/unverified notices.
- **Opt-In Bilingual English / Spanish (`en` / `es`)** — English-only by default so sites that don't need Spanish avoid translation overhead. Set `"languages": ["en", "es"]` in `site.json` to enable Spanish UI toggles, translated `notes_es`, `role_es`, `program_es`, `title_es`, `summary_es`, media captions, and bilingual story checks.
- **Multi-Heritage Fields** — Native-script names, single names, initials and patronymics, lineage tags, kinship word packs, original-calendar dates, oral testimony sources and old-to-current place names. [Details below](#multi-heritage-and-south-asian-families).
- **Shareable Deep Links & Automatic Dark Mode** — View, active person, filters, story chapter, open document, and drawer tab persist in the URL hash; dark mode follows `prefers-color-scheme`.

### Grounded AI Historian — **Tory** (`/api/ask`) — Sponsored by [The Grid](https://thegrid.ai)
- Optional streaming assistant with **unified Fun Facts** right inside the drawer, `@` mention autocomplete, wide 2-pane mode, return breadcrumbs from Person / Place / Document handoffs, collapsible `Sources checked (N)` trays, and one-click `Copy`.
- **11 read-only tools** inspecting only privacy-redacted data: `search_people`, `get_person`, `get_relationship`, `get_ancestors`, `get_descendants`, `get_stats` (including generation-weighted heritage breakdown), `search_sources`, `search_documents`, `get_document`, `search_stories`, and `get_research_ledger`.
- **Rich inline cards:** portrait/photo grids, real-coastline multi-stop SVG maps (with matching place scenes), annotated document cards with callout highlights, and people strips.
- **Works out of the box with [The Grid](https://thegrid.ai)** (`THE_GRID_AI_API_KEY`, defaulting to `text-prime` with zero data retention and no prompt training; free starter credits are awarded after a first deposit). Also supports any OpenAI-compatible endpoint via `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.

### Privacy & Security by Construction (`privacy_rules.py`, `middleware.js`, `api/`)
- **Build-Time Redaction & GEDCOM Hardening** — Living people are reduced to names, relationships, birth year only, and state/country only (never exact DOB, town/city, street address, ZIP, phone, email, or health details). GEDCOM import honors `RESN`, Legacy/Ancestris `_PRIV`/`_PRIVATE`, and Family Historian `_FLGS`/`__PRIVATE`/`__LIVING` flags, fails closed on unconvertible non-Gregorian or open-ended `AFT` birth dates, and scrubs living/private names embedded inside deceased relatives' `NAME` fields. Living profile notices link directly to the Data Privacy modal.
- **Dynamic Child Protection** — Children under 13 (`"under13": true` or dynamically detected from birth year) show only name and family relationships; their photos are excluded from `explorer.html`, `thumbs/`, and deleted from `public/` via `child_photos.txt`. Never exposed in `annotations.json` or Tory replies/cards/follow-ups.
- **Fail-Closed Passwordless Auth** — Optional Vercel Edge middleware + Resend 8-digit email OTP + HMAC-SHA256 cookies with immediate revocation via `ALLOWED_EMAILS` and zero external database dependencies. See [SECURITY.md](SECURITY.md).

### Research CLI, Automation & Integrity Guards
- **Zero-Dependency SQLite+FTS5 CLI (`research.py`)** — 18+ subcommands for instant lookups (`search`, `query`, `path`, `batch`, `person`, `sql`), gap planning (`plan`, `queue`, `stats`, `handoff`, `reconcile`), transactional merges (`apply`, `apply-dir`, `fix-links`), and media capture (`archive-media`).
- **Migrations & Geocoding (`migrations.py`, `geocoder.py`)** — Generational and intra-life migration gap detection, bounded-window inference, and a 5-layer offline geocoder (`geocode_cache.json` → `site_rules.json` → `gazetteer.json` → defaults → country fallback) with optional rate-limited Nominatim lookup.
- **Thumbnails, Media Safety & Integrity (`build_thumbs.py`, `media_safety.py`, `check_integrity.py`)** — Parallel macOS `sips` thumbnail generation; magic-byte validation (blocking HTML/error pages saved as images) and binary EXIF/XMP GPS leak detection & stripping across JPEG/PNG/WebP/TIFF; integrity checks covering links, reciprocity, privacy, URL schemes, media manifest deduplication & SHA-256 checks, impossible person-date tags, `refused != not found` ledger validation, annotation completeness, missing-thumbs warnings, and `--base origin/main` monotonic anti-overwrite guards.
- **Official Archive APIs, Georeferencing, Wipe Alignment & OCR Audit (`tools/`)** — `loc_archive_cli.py` (zero-Cloudflare Sanborn S3 maps, LC Labs directories, MARC21 SRU, IIIF, DPLA, Harvard AmericanStories), `archive_apis.py` (quota-tracked NARA Catalog v2, GovInfo, NYPL, Europeana), `georeference.py` (LOOCV historical map overlay fitting & warping), `align_wipe.py` (similarity-transform Then & Now photo alignment, edge-coverage check, metadata stripping & 3-split seam QA), `ocr_audit.py` (`difflib` guard against silent OCR edits to names/dates/uncertainty markers), `fast_check.py`, `codemap.py`, `prune_worktrees.py`, and `screenshots.py`.
- **Markdown Archive (`build.py`)** — Generates `TREE.md` (Mermaid diagram), `PEOPLE.md`, and fallback `index.html`.

---

## Multi-heritage and South Asian families

Everything here is optional. A tree that uses none of these fields shows no new details on its profiles. The demo includes a fictional Punjabi and Tamil branch: open the `As:` menu, choose **Kiran Sandhu**, then pick a set of family words.

For example, in `people.json`:

```json
{
  "id": "example_person",
  "name": "R. Meenakshi",
  "native_name": { "text": "ரா. மீனாட்சி", "lang": "ta" },
  "house_or_patronymic": { "type": "initials", "value": "R. for Raman, her father" },
  "lineage_tags": [{ "label": "Gotram", "value": "Bharadwaja" }],
  "born": "12 August 1944",
  "born_orig_date": "28 Aadi, Tharana year (Tamil calendar)",
  "birthplace": "Tanjore, Madras Presidency, British India",
  "died": "2021",
  "sources": ["src_family_note"]
}
```

All field names are listed under [Data Schema](#data-schema).

- **Privacy:** lineage tags, original-calendar dates and "(now …)" place notes are published for deceased people only. Under-13s get the native name and nothing else new.
- **Caste:** gotra, biraderi and similar details can signal caste. Add them only if the family wants them shown.
- **Lineage details** sit in a closed section of the profile. Labels are free text because terms differ between North and South India.
- **Partners who are not married** read as "partner of" and get no in-law words such as "Mausa". To give them the words, set it on that relationship: `{"id": "…", "status": "confirmed", "partner": true, "family_words": true}`.
- **Family words** need the sex of the relatives involved to be recorded, and birth years or `birth_order` to tell elder from younger. Wider relatives are named like close ones: a parent's cousin like an aunt or uncle, a second cousin like a cousin, a grandparent's brother like a grandfather.
- **How the words were checked.** Family words were compared with dictionaries and reference pages; words no source supported were left out, so some relatives show no word. Families, regions and communities differ (the Malayalam and Tamil lists mostly follow Hindu usage). Interface translations are partial and were checked by back-translation only. Family words are in [`web/js/01b_kinship.js`](web/js/01b_kinship.js), one entry per language; interface text is in [`locales/`](locales/), keyed by the English text.

---

## Quick Start (Try the Demo)

Requires only **Python 3.9+** — no `pip install` or `npm install` needed.

```bash
git clone https://github.com/Cahl-Dee/family-tree-engine.git
cd family-tree-engine

# Run non-browser validation, syntax, and unit checks in parallel (~0.5s)
python3 tools/fast_check.py

# Build Markdown/HTML and open the fictional demo explorer
python3 build.py --data demo --out /tmp/demo-out
python3 explorer.py --data demo --out /tmp/demo-out
cp -r demo/documents /tmp/demo-out/documents
cp -r demo/thumbs /tmp/demo-out/thumbs
open /tmp/demo-out/explorer.html
```

Try the SQLite+FTS5 research CLI and migration gap detector on `demo/`:

```bash
FAMILY_TREE_DATA=demo python3 research.py stats
FAMILY_TREE_DATA=demo python3 research.py search Rossi
FAMILY_TREE_DATA=demo python3 research.py migrations --gaps
```

---

## Adopting With Your Own Private Family Repo

> [!WARNING]
> **Do not put family data in a fork of this repo.** GitHub forks of a public repo are always public. Create a separate private repo for your family and add the engine as a submodule, as below. Fork only to contribute code.

1. **Create a private Git repository** for your family's data (`people.json`, `sources.json`, `site.json`, `documents/`, and optionally `stories.json`, `research_ledger.json`, `site_rules.json`).
2. **Add `family-tree-engine` as a git submodule:**
   ```bash
   git submodule add https://github.com/Cahl-Dee/family-tree-engine.git engine
   ```
   Add a `.gitignore` with `__pycache__/`, `*.pyc`, `research.db`, `.env*`, and `public/`.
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
   - `languages`: Defaults to `["en"]`. Set `"languages": ["en", "es"]` to opt into Spanish UI toggles, browser language detection, and bilingual validation (with optional `title_es`, `admin_name_es`, `overview_subtitle_es`). Add `"hi"`, `"ta"`, `"te"` or `"kn"` for partial interface translations from `locales/`.
   - `annotate_documents`: Opt-in boolean (defaults to `false`) instructing AI research agents whether to transcribe, translate, and annotate archived deceased-only primary document scans into `documents/annotations.json`.
   - `write_stories`: Controls AI-written chapters in `stories.json` (`"sample"` by default — write 1 standout chapter once a branch passes `story_check.py --readiness`, then stop; set `"full"` / `true` for all ready branches, or `"off"` / `false` for auto-generated stories only).
   - `welcome`: First-visit intro modal (enabled by default). Set `false` to disable, or pass `{ "version": "1", "en": { ... }, "es": { ... } }` to customize.
   - `ask_name`: Custom display name for the AI Historian (defaults to `"Tory"`).
   - `admin_email`, `map_regions`, `map_region_labels`, `name_conventions` (`{"default_order": "given-first"|"family-first"}`), `generation_labels`.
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

- `id`, `name`, `gen` (`0` youngest, `1` current, `2+` ancestors), `sources` (required; every person needs at least one source ID from `sources.json`).
- **Identity & naming:** `display_name`, `given_name`, `surname`, `primary_surname`, `name_order` (`"given-first"` | `"family-first"`), `name_note`, `sex` (`"f"` | `"m"`, optional; keeps kinship words neutral when omitted), `other_names` (`[{"name", "where"}]`).
- **Vitals & privacy:** `born`, `birthplace`, `died`, `deathplace`, `buried`, `living`, `under13`, `adult`, `photo` (under `documents/`).
- **Relationships:** `parents` (`[{"id", "status": "confirmed"|"probable"|"unproven"}]`), `spouses` (`[{"id", "status", "divorced"?, "partner"?, "family_words"?}]`), `siblings` (`[person_id, ...]`).
- **Structured life arrays** (all require `confidence` + non-private `source`; forbidden on under-13; PII-validated for living):
  - `careers[]`: `role`, `org`, `years`, `place`, `summary`, `category` (optional override), `confidence`, `source`, optional deceased-only `story` (`{"en", "es"?}`), optional `role_es` / `summary_es`.
  - `education[]`: `school`, `program`, `years`, `place`, `summary`, `confidence`, `source`, optional `program_es` / `summary_es`.
  - `news[]`: `title`, `publication`, `date`, `url`, `summary`, `confidence`, `source`, optional `title_es` / `summary_es`.
  - `migrations[]`: `date`, `from`, `to`, `status` (`confirmed|probable|inferred`), `basis`, `sources`.
  - `ev[]`: curated life events (`type`, `date`, `place`, `from`).
- **Notes:** `notes` (Markdown links supported), optional `notes_es`, `public_notes`.
- **Multi-heritage (all optional, per person):**
  - `native_name`: `"…"` or `{"text", "lang"}`, shown under the name.
  - `birth_order`: position among siblings (`1` is the eldest), for elder and younger words when birth years are unknown. Not published for under-13s.
  - `single_name`: `true` for a person with one name, so it is not split into given name and surname.
  - `house_or_patronymic`: `{"type", "value"}` or a list. Types: `initials`, `patronymic`, `married_name`, `inti_peru`, `tharavad`, `illom`, `clan`, `house`. Not published for under-13s.
  - `lineage_tags`: `[{"label", "value"}]` with whatever labels the family uses, since terms differ between regions. Shown closed until opened. **Deceased only.**
  - `birthplace_precision` / `deathplace_precision`, and `precision` on a migration or `ev`: `city` | `region` (dashed ring) | `border_shift` (dotted ring).
  - `category` on a migration or `ev`: `migration` | `partition_displacement` | `refuge` | `indenture` | `sovereignty_shift`.
  - `born_orig_date` / `died_orig_date`, and `orig_date` on a migration, `ev` or source: the date as written in another calendar. `born` / `date` stay Gregorian and drive sorting.
  - Historical South Asian city names ("Bombay", "Lyallpur") get a "(now …)" note for deceased people. Add your own with `site_rules.json` `historical_places`: `[["old", "new", year, lat, lon]]`.
- **Kinship words:** shown automatically in the `As:` menu (Hindi, Punjabi, Tamil, Kannada, Malayalam, Telugu) when the tree has South Asian languages, scripts, places, or heritage fields. Override with `site.json` `kinship_packs` (e.g. `["hi", "pa"]` to force-show/limit, or `[]` to hide).

</details>

<details>
<summary><strong><code>sources.json</code>, Media Manifests &amp; <code>documents/annotations.json</code></strong></summary>

- **`sources.json`** (`source_id` → object): `title` (required), `title_es` (optional), `type` (`"oral_testimony"`, which needs `informant` and `recorded`), `orig_date`, `url` (`https://…` or local path), `local_file` (local archived scan paired alongside external `url`), `shows_child` (`true` strips image from `explorer.html`, `thumbs/`, and `public/`).
- **Media manifests** (`documents/external_manifest.json`, `documents/findagrave_manifest.json`, `documents/familysearch_manifest.json`): array of `{local_path, kind ("photo"|"doc"|"headstone"), title, title_es?, date?, person_ids?, source_key?, url?, source_label?, place?, place_es?, medium? ("photo"|"drawing"|"engraving"|"painting"|"postcard"|"doc"|"headstone"), allow_living?}`. `check_integrity.py` checks duplicates, Find a Grave SHA-256 uniqueness, impossible person-date tags, and completeness when Spanish is enabled.
- **`documents/annotations.json`** (`local_path` → object, **deceased-only**): `title`, `date`, `archive`, `lang` (full name like `"Italian"` or `"English"`), `summary`, `people`, `callouts[]` (`id`, `label`, `detail`, `person`, normalized `[x, y, w, h]` `box`), `transcription`, `translation`, `notes`, `compare[]`.

</details>

<details>
<summary><strong>Optional <code>stories.json</code>, <code>research_ledger.json</code> &amp; <code>site_rules.json</code></strong></summary>

- **`stories.json`:** See [`demo/stories.json`](demo/stories.json) and [docs/STORY_GUIDE.md](docs/STORY_GUIDE.md). Chapters support `id`, `num`, `years`, `title`, `subtitle`, `branch_person`, `map_region`, `before` (reading-order hint), `tree: true` + `tree_roles`, `ask_prompt`, `sources[]`, and `blocks[]`: `p` (`[[id|Name]]` + `[^source_id]`), `quote`, `scene`, `crop`, `scans` (`photo` inline / `doc` folded), and `map`. Top-level `timeline[]` powers Timeline Stories view.
- **`research_ledger.json`:** Tracks `exhausted_searches[]`, `negative_archives[]`, `ruled_out[]`, `spelling_variants` (map), and `checked_news_careers` (map by person ID) — powers the Research sub-tab, Research clues badges, and Tory's `get_research_ledger` tool.
- **`site_rules.json`:** Private-repo customizations for `living_cutoff_year`, `geocoder`, `place_context` (with optional `about` & `photo`), `crossing_note`, `maternal_snapshot`, `hidden_site_sources`, redaction replacements, `doc_links`, and research CLI hints without touching engine code.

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
| `THE_GRID_AI_API_KEY` | Optional | Enables the read-only `/api/ask` AI Historian (Tory) via [The Grid](https://thegrid.ai) (`text-prime` default, zero data retention; agent OAuth setup in [onboarding docs](https://thegrid.ai/docs/start-here/programmatic-onboarding.md)) |
| `PUBLIC_SITE` | Demo only | Set `true` *only* for a public demo tree with zero real family data; `/api/ask` still requires sign-in |

> [!TIP]
> `/api/ask` supports any OpenAI-compatible provider: override the Grid tier with `THE_GRID_AI_MODEL`, or point at another endpoint by setting `AI_BASE_URL`, `AI_API_KEY`, and `AI_MODEL`.

> [!IMPORTANT]
> The site is **private by default**: without `SESSION_SECRET` and `ALLOWED_EMAILS`, middleware responds `503`. Read [SECURITY.md](SECURITY.md) before deploying a private family tree.

---

## Using With AI Coding Agents

`family-tree-engine` is built for AI coding and research agents. It ships with [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) documenting the architecture, privacy invariants, and validation pipeline (`tools/codemap.py` + `tools/fast_check.py`), plus `research.py` for sub-millisecond FTS5 queries and conflict-free shard merges (`apply-dir`).

**For researching ancestors, we suggest starting with an agent other than Claude, such as Gemini or ChatGPT.** Claude's safety checks can flag ordinary genealogy and switch models partway through. See [Researching ancestors with AI agents](docs/ai-research-tips.md) for how to move between agents, and for workarounds if you must use Claude.

---

## Contributing & License

Contributions, bug reports, and ideas are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines and test commands, and the [Code of Conduct](CODE_OF_CONDUCT.md). Report security or privacy problems privately, as described in [SECURITY.md](SECURITY.md).

Released under the [MIT License](LICENSE).
