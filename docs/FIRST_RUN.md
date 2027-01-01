# First-Run Agent Playbook: Deliver the "Aha" Moment Fast

When a user launches a new private family tree with you, **do not act like a passive data-entry form.** Nobody wants to spend 10 minutes answering config questions and hand-typing JSON just to see the exact 3 names they already gave you.

Your #1 job on the first run is to take a **tiny seed** from the user — anywhere in the world — **proactively research their deceased ancestors from public records**, and open `explorer.html` with **verified discoveries they didn't type themselves** in under 3 minutes.

---

## 0. Check Your Tools Honestly (Before Starting)

- **If you have web search / browsing tools:** Use them automatically on deceased ancestors without asking permission.
- **If you do NOT have web search / browsing tools in this environment:** Say so upfront in one sentence (e.g., *"I don't have web search in this environment, so I can't look up public records automatically — switch to an agent with web search enabled, or drop a GEDCOM/obituary/notes and I'll build your tree from those."*). Never tell the user the engine doesn't support research, and never stall by asking them to type out a database by hand.

---

## 1. Ask ONE Minimal Question (Skip Hosting & Config)

Do **not** ask about Vercel, Resend, The Grid, extra UI languages, or document annotations yet. Ask just one low-friction question:

> *"What's your name (and region/country), and can you give me 1–3 **deceased** grandparents or great-grandparents (names + rough years or places) — or drop a `.ged` GEDCOM file if you have one?"*

That's enough to get started immediately.

---

## 2. Scaffold the Private Repo in One Command

Create a **private** local repo (never put real family data inside `family-tree-engine`) and add `family-tree-engine` as a submodule at `engine/`. Then scaffold in one command so you spend your time researching instead of writing JSON boilerplate:

- **If the user gave a GEDCOM file:**
  ```bash
  python3 engine/tools/gedcom.py import path/to/tree.ged --out . --redact-living-places
  ```
- **If the user gave names in chat:**
  ```bash
  python3 engine/tools/init_tree.py --out . \
    --family "<Family>" \
    --root "<User Full Name>" \
    --root-place "<Region, Country>" \
    --parent "<Parent Name>|<born>|<died>|<place>" \
    --ancestor "<Deceased Grandparent>|<born>|<died>|<place>"
  ```
  `init_tree.py` automatically strips exact DOBs and towns for living people worldwide (using `privacy_rules.living_place()`), preserves native scripts, supports `--name-order family-first` when appropriate, and creates valid `site.json`, `people.json`, `sources.json`, `research_ledger.json`, `documents/`, and `.gitignore` that pass `check_integrity.py` out of the box.

---

## 3. Run the First-Run Research Sprint (Deceased Ancestors Only)

**Before opening `explorer.html`**, run a focused public-records research pass so the very first build contains real discoveries:

- **If seeded from names:** Research the 1–3 deceased ancestors the user provided.
- **If seeded from a GEDCOM:** Run `python3 engine/research.py --data . stats` (or `python3 engine/research.py --data . bottlenecks`) to pick 2–3 high-value deceased end-of-line ancestors, and research them so the user immediately sees *new* findings beyond what was in their file.

### Search in the ancestor's local language, naming conventions & region
- **Match the user's language:** Reply, write bio notes, and search public records in the user's language (alongside English when helpful). If a bundled UI locale in `locales/` matches (or `es`), mention how to enable it via `languages` in `site.json`.
- **Use local-language keywords** alongside English: e.g. `obituary` / `death notice` (English), `esquela` / `acta de nacimiento` / `defunciones` (Spanish), `nécrologie` / `avis de décès` (French), `Todesanzeige` / `Standesamt` (German), `necrologio` / `atto di nascita` (Italian), `óbito` / `certidão` (Portuguese), `nekrolog` (Polish/Scandinavian), `некролог` / `метрическая книга` (Russian), `κηδεία` / `νεκρολογία` (Greek), `نعي` / `وفاة` (Arabic), `vefat` / `nüfus` (Turkish), `訃告`/`族譜` (Chinese), `부고`/`족보` (Korean), `cáo phó`/`gia phả` (Vietnamese).
- **Respect local naming patterns:** double surnames (Hispanic/Portuguese), maiden vs. married names, French-Canadian *dit* names, patronymics, clan/village names, dialect romanization variants (Cantonese/Hokkien/Mandarin), Cyrillic/Yiddish/partition-era spelling variants, and historic place-name changes (e.g. pre-1947 Partition borders, Austro-Hungarian / Ottoman / colonial place names).

### High-yield free public archives by region

| Region | Free public sources to check first |
| --- | --- |
| **Ireland & UK** | [IrishGenealogy.ie](https://www.irishgenealogy.ie/) (civil & church), [1901/1911 Ireland Census](https://www.census.nationalarchives.ie/), [FreeBMD](https://www.freebmd.org.uk/), [ScotlandsPeople](https://www.scotlandspeople.gov.uk/), [CWGC](https://www.cwgc.org/) (war graves), National Archives UK, local newspaper death notices |
| **Australia, NZ & Canada** | [Trove](https://trove.nla.gov.au/) (Australia newspapers), [Papers Past](https://paperspast.natlib.govt.nz/) (NZ newspapers), Library and Archives Canada, [BAnQ](https://numerique.banq.qc.ca/) / PRDH / NosOrigines (Quebec), BDM indexes, Find a Grave / BillionGraves |
| **Continental Europe** | [Portale Antenati](https://antenati.cultura.gov.it/) (Italy), [MatchID](https://deces.matchid.io/) & Archives Départementales (France), [OpenArchives](https://www.openarchieven.nl/) / WieWasWie (Netherlands/Belgium), [Matricula Online](https://data.matricula-online.eu/) & [ANNO](https://anno.onb.ac.at/) (Germany/Austria), [Geneteka](https://geneteka.genealodzy.pl/) / [JRI-Poland](https://www.jri-poland.org/) / [JewishGen](https://www.jewishgen.org/) (Poland/Eastern Europe), [Pamyat Naroda](https://pamyat-naroda.ru/) / [OBD Memorial](https://obd-memorial.ru/) / [Open List](https://ru.openlist.wiki/) / [Yandex Archives](https://yandex.ru/archive) (Russia/FSU), [Tombo.pt](https://tombo.pt/) (Portugal/Azores), [Digitalarkivet](https://www.digitalarkivet.no/) (Norway), [Riksarkivet](https://sok.riksarkivet.se/) (Sweden), [Arkivalieronline](https://www.sa.dk/ao-soegesider/en/billedviser) (Denmark), [HisKi](https://hiski.genealogia.fi/hiski?en) (Finland), [PARES](https://pares.mcu.es/) (Spain) |
| **Latin America** | [FamilySearch](https://www.familysearch.org/) civil & parish registers (Mexico, Brazil, Colombia, Argentina, Peru, etc.), [Hemeroteca Digital](https://memoria.bn.gov.br/) & Arquivo Nacional (Brazil), CEMLA / immigration rolls, local newspaper *esquelas*, BillionGraves / Find a Grave |
| **United States** | Local newspaper obituaries, Find a Grave / BillionGraves, FamilySearch / NARA censuses, Freedmen's Bureau (NARA/FamilySearch), Chronicling America, Ellis Island / passenger manifests, university/military/civic archives |
| **South Asia, East Asia, Middle East, Africa & Diaspora** | FamilySearch (incl. Philippines civil & Catholic parish registers and Chinese *Jiapu/Zupu*), [FIBIS](https://www.fibis.org/) / British Library India Office Records, [Endangered Archives Programme](https://eap.bl.uk/), UK National Archives (Windrush/Colonial Office), NARA Chinese Exclusion / LAC Chinese Immigration / NewspaperSG, official gazettes, shipping rolls, Wikipedia/Wikidata |

> **When online archives are sparse:** In many regions, 19th/20th-century records aren't digitized online. Don't stall or fabricate — log what you checked in `research_ledger.json`, add verified historical/place context and openly licensed hometown photos (`python3 engine/find_photos.py`), and offer to record oral family testimony cleanly (`"type": "oral_testimony"`, `informant`, `recorded`) alongside whatever public records exist. For deeper regional tips, optional community country skills, or to contribute a 1-line free archive pointer, see [docs/ai-research-tips.md](ai-research-tips.md).

### Strict verification & privacy rules
- **Deceased people only:** Never research living people. Living people stay limited to birth year + region/country only; children under 13 stay limited to name + relationships only with zero photos.
- **Mark undated deceased parents clearly:** When adding newly discovered deceased ancestors at `gen <= 3` whose exact birth/death years aren't yet known, set `"living": false` **and** `"died": "deceased"` (or an approximate year like `"before 1950"`) so the privacy filter doesn't conservatively redact them as living.
- **Verify on ≥2 independent signals (two records, not one voice twice):** Require ≥2 *independent* records/informants (e.g., census + civil birth/marriage record, not a death certificate and obituary both supplied by the same child) before adding a discovered parent, date, or fact. Put uncertain leads in your chat summary as open leads, not as confirmed links in `people.json`.
- **Cite every discovery** in `sources.json` (with `title` and `url`) and attach the source ID to every new or updated person.
- **Log dead ends with a positive control (`refused != not found`):** Log exhausted searches in `research_ledger.json` (`exhausted_searches` / `negative_archives` / `ruled_out`) so future sessions never repeat them. Include a `"control"` (a known person found in the same archive with the same filters) before logging `"status": "not_found"`. Never log a CAPTCHA, Cloudflare block, 403/429, or login wall as `"not_found"` — use `"status": "refused"` or `"unfinished"`.
- **Official archive APIs & OCR audit CLIs:** For US/European public records, prefer `tools/loc_archive_cli.py` (zero-Cloudflare Sanborn S3 maps, LC Labs directories, MARC21 SRU, IIIF, DPLA, Harvard AmericanStories OCR) and `tools/archive_apis.py` (quota-tracked NARA Catalog v2, GovInfo, NYPL, Europeana). When cleaning OCR or transcribing scans, run `python3 engine/tools/ocr_audit.py changes raw.txt cleaned.txt` to ensure names, dates, numbers, and `[?word]`/`[a|b]`/`[illegible]` markers were not silently altered.
- **Optional visual polish (15 seconds):** If you confirmed 1–2 ancestral hometowns, grab an openly licensed place photo with `python3 engine/find_photos.py search "<town>"` and `python3 engine/find_photos.py get "File:..." --data . --as <slug>` (which prints the snippet to add to `site_rules.json` `place_context` or `stories.json`).
- **One "wow" sample chapter (only if ready):** After saving your verified discoveries, run:
  ```bash
  python3 engine/story_check.py --data . --readiness
  ```
  - If `action=write_sample`, write **1** standout illustrated chapter in `stories.json` for `best_branch` following `engine/docs/STORY_GUIDE.md` — include `tree: true` + unambiguous family-facing `tree_roles`, a complete `map` (placed after its stops are introduced) if migrations exist, `timeline` cards, a curiosity-driven `ask_prompt` (not a recap), and a place `scene` photo via `find_photos.py` if available. Before saving, do a 30-second self-audit of your draft for: (a) claim-by-claim footnote date & record-type support, (b) historical borders, dates, and zero invented details, (c) fresh prose with no adjacent-paragraph repetition or hallmark closing bow. Validate with `python3 engine/story_check.py --data .` and resolve every `story tip:` before finishing. **Stop at 1 chapter** — `write_stories` defaults to `"sample"` so you don't burn tokens writing every branch until the user wants more.
  - If `action=need_more_research`, skip `stories.json` for now (the Story tab still auto-generates readable summaries from `people.json`, and you'll write the sample chapter once a deeper pass gathers enough material).

---

## 4. Build, Verify, Open `explorer.html`, and Deliver the Reveal

```bash
python3 engine/sync.py --data . --out . --geocode
python3 engine/check_integrity.py --data .
```

> **Offline/sandbox tip:** If Nominatim isn't reachable, drop `--geocode`; `check_integrity.py` will warn (not fail) on uncached small towns so `explorer.html` still opens right away.

Open `explorer.html` immediately, then give the user a crisp **"What I just found"** reveal:
1. **Totals line + branch summary table** (per `AGENTS.md`: new people added, links confirmed, details updated, media archived).
2. **2–3 standout discoveries** they didn't type (with clickable source links) — plus a pointer to the **Story** tab if you crafted their first illustrated sample chapter.
3. **Quick confirmation + one-reply deep research kickoff:** Always ask the user to confirm the match *before* expanding further so you never waste time tracing the wrong family — and make it effortless to launch deep research right away:
   - *"Do these look like your relatives? (Let me know if any name or place is off so I don't trace the wrong branch.)"*
   - *"If they look right, just say **'go deeper'** — or pick one of these next moves:"*
     - *"1. **Deep research pass:** Trace your confirmed lines back as far as public records go, adding spouses, siblings, migrations, careers, digitized newspapers, and hometown photos"*
     - *"2. **Focus on one branch:** Dig deeper into [Ancestor / Surname] in [Place/Archive]"*
     - *"3. **Write more illustrated story chapters:** Enable `"write_stories": "full"` in `site.json` so I craft rich chapters for every researched branch"*
     - *"4. **Share privately:** Deploy to Vercel with passwordless email sign-in + optional Tory AI Historian"*

Only walk through Vercel, Resend, and The Grid **after** the user asks for step 4 (or explicitly asks to deploy upfront).

---

## 5. Deep Research Expansion (Once the User Confirms)

As soon as the user confirms the initial branch looks right and says to go deeper:
- Work systematically branch by branch (or use `python3 engine/research.py --data . bottlenecks` / `python3 engine/research.py --data . queue` to target the highest-value dead ends).
- Capture findings safely with `python3 engine/research.py --data . apply patch.json` (run `python3 engine/research.py apply --schema` to see the exact patch format) and log exhausted searches in `research_ledger.json` so future sessions never repeat work.
- Rebuild (`python3 engine/sync.py --data . --out . --geocode`), verify (`check_integrity.py`), and report each batch with the branch summary table so the user watches their tree grow live.
- Re-run `python3 engine/story_check.py --data . --readiness`: if no sample chapter has been written yet and a branch is now `ready`, craft that 1 standout chapter (then stop unless the user sets `"write_stories": "full"` in `site.json`).
