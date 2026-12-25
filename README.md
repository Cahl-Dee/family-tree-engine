# Family Tree Engine

A privacy-first, single-file static site generator, Markdown builder, SQLite+FTS5 research CLI, integrity guard, and optional Vercel auth + AI Historian runtime for family history repositories.

![Fan chart of the fictional demo family](docs/screenshots/fan-chart.jpg)

**Two-system architecture:** Keep your family's data in a **private** repository and pull `family-tree-engine` in as a git submodule (`engine/`). Others can fork, use, and submit PRs to `family-tree-engine` without ever touching private family data.

## Screenshots

Everyone below is invented. The portraits are drawings and the records are marked as samples.

| | |
|---|---|
| **Classic tree**<br>![Classic tree](docs/screenshots/classic-tree.jpg) | **Profile with career, news and proof status**<br>![Profile](docs/screenshots/profile.jpg) |
| **Birthplace map**<br>![Map](docs/screenshots/map.jpg) | **Timeline**<br>![Timeline](docs/screenshots/timeline.jpg) |
| **Photos and records**<br>![Records](docs/screenshots/records.jpg) | **Overview and fun facts**<br>![Overview](docs/screenshots/overview.jpg) |
| **Ask the Tree (optional AI)**<br>![Ask](docs/screenshots/ask.jpg) | **Dark mode**<br>![Dark mode](docs/screenshots/dark-mode.jpg) |

<img src="docs/screenshots/mobile.jpg" alt="Profile on a phone" width="260">

Rebuild them with `python3 tools/screenshots.py`. It only ever reads `demo/`.

## Features

- **Interactive Single-File Explorer (`explorer.py` → `explorer.html`)**
  - Fan chart & classic pedigree tree with pan/zoom, branch/country/confidence/media coloring, and research-gap highlights
  - Birthplace map with regional presets, year-range slider, and branch filters
  - Timeline, photo & document gallery with lightbox, structured **Career & Work** / **In the News** cards with confidence badges, and personalized fun facts
  - Bilingual English / Spanish UI (`en` / `es`)
  - "View relationships as…" picker so any relative can explore the tree from their own perspective
- **Privacy by Construction (`privacy_rules.py`)**
  - Living people are reduced at build time to names, relationships, birth year only, and state/country only (never exact DOB, town/city, street address, ZIP, phone, email, or health info).
  - Children under 13 (`"under13": true` or born within 13 years) show only name and family relationships; their photos are excluded from HTML and deleted from `public/` via `child_photos.txt`.
- **Markdown & Fallback Views (`build.py`)** — Generates `TREE.md` (Mermaid diagram), `PEOPLE.md`, and a lightweight fallback `index.html`. The two Markdown files are full working notes for your **private** repo and are not redacted.
- **Integrity & Anti-Overwrite Guard (`check_integrity.py`)** — Validates references, reciprocal links, URL schemes, living/child privacy rules, and `--base origin/main` monotonic checks so data is never accidentally dropped.
- **Fast Research CLI (`research.py` + `research_index.py`)** — Zero-dependency SQLite+FTS5 local index for sub-millisecond search, gap planning, and transactional batch capture (`apply` / `apply-dir`).
- **Optional Hosted Auth & AI Historian (`middleware.js`, `api/`)** — Passwordless email OTP sign-in via Resend + HMAC-SHA256 cookies + streaming read-only AI Historian (`/api/ask`). See [SECURITY.md](SECURITY.md) for deployment hardening.

## Quick Start (Try the Demo)

Run the engine on the 100% fictional sample family in `demo/`:

```bash
python3 check_integrity.py --data demo
python3 build.py --data demo --out /tmp/demo-out
python3 explorer.py --data demo --out /tmp/demo-out
open /tmp/demo-out/explorer.html
```

Or run the research CLI on the demo data:

```bash
FAMILY_TREE_DATA=demo python3 research.py stats
FAMILY_TREE_DATA=demo python3 research.py search Rossi
```

## Adopting With Your Own Private Family Repo

1. Create a **private** Git repository for your family's data (`people.json`, `sources.json`, `site.json`, `documents/`).
2. Add `family-tree-engine` as a git submodule:
   ```bash
   git submodule add https://github.com/Cahl-Dee/family-tree-engine.git engine
   ```
3. Create `site.json` in your private repo:
   ```json
   {
     "title": "Your Family Tree",
     "title_es": "Árbol Familiar",
     "family_name": "Your Family Tree",
     "admin_name": "Alex",
     "root_ids": ["root_person_id"],
     "auth_from_email": "Your Family Tree <onboarding@resend.dev>",
     "overview_subtitle_en": "Explore {first}'s family history and records.",
     "overview_subtitle_es": "Explora la historia familiar y los registros de {first}.",
     "default_region": "World"
   }
   ```
4. Sync runtime files and build your site:
   ```bash
   python3 engine/sync.py --data . --out .
   python3 engine/check_integrity.py --data . --base origin/main
   ```
5. Pull engine updates anytime:
   ```bash
   git submodule update --remote engine
   python3 engine/sync.py --data . --out .
   ```

## Data Schema

### `people.json`
Array of person objects:
- `id` (string, required): unique slug
- `name` (string, required): full display name
- `gen` (integer, required): generation number (`0` youngest, `1` current, `2` parents, `3` grandparents…)
- `born`, `birthplace`, `died`, `buried` (strings, optional)
- `living` (boolean, optional), `under13` (boolean, optional), `adult` (boolean, optional)
- `photo` (string, optional): relative path under `documents/`
- `parents`, `spouses`: arrays of `{"id": "...", "status": "confirmed" | "probable" | "unproven", "divorced": false}`
- `siblings`: array of person IDs (optional)
- `other_names`: array of `{"name": "...", "where": "..."}`
- `careers`: array of `{"role": "...", "org": "...", "years": "...", "place": "...", "summary": "...", "confidence": "confirmed|probable|unproven", "source": "source_id"}`
- `news`: array of `{"title": "...", "publication": "...", "date": "...", "url": "...", "summary": "...", "confidence": "confirmed|probable|unproven", "source": "source_id"}`
- `notes`, `public_notes`: arrays of strings (inline Markdown links `[label](url)` supported)
- `sources`: array of source IDs from `sources.json` (every person must have at least one source)

### `sources.json`
Object mapping source ID → `{"title": "...", "url": "...", "shows_child": false}`.

### Optional `site_rules.json`
Private repos can customize geocoding, living-person text redactions, hidden private sources, Ancestry export mappings, extra country/region patterns, and research lineages without modifying engine code.

## Hosting on Vercel

Copy `vercel.json` into your private repo, import it in Vercel, and configure:
- `SESSION_SECRET`: random 32+ byte secret for signing session cookies
- `ALLOWED_EMAILS`: comma-separated `email:person_id` pairs (e.g. `alex@example.com:alex_id`)
- `RESEND_API_KEY` + optional `AUTH_FROM_EMAIL`: sends 8-digit login codes
- `AI_GATEWAY_API_KEY` (optional): enables the `/api/ask` AI Historian

The site is private by default: without `SESSION_SECRET` and `ALLOWED_EMAILS` it answers 503. Set `PUBLIC_SITE=true` only for a tree you want the whole internet to read, such as the demo. Ask the Tree always needs sign-in.

Read [SECURITY.md](SECURITY.md) before deploying a private family tree.

## Using With AI Coding Agents

This repo includes [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) with architecture notes, privacy invariants, and validation commands so AI coding assistants can contribute safely.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
