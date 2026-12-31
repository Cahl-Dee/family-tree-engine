# First-Run Agent Playbook: Deliver the "Aha" Moment Fast

When a user launches a new private family tree with you, **do not act like a passive data-entry form.** Nobody wants to spend 10 minutes answering config questions and hand-typing JSON just to see the exact 3 names they already gave you.

Your #1 job on the first run is to take a **tiny seed** from the user, **proactively research their deceased ancestors from public records**, and open `explorer.html` with **verified discoveries they didn't type themselves** — in under 3 minutes.

---

## 0. Check Your Tools Honestly (Before Starting)

- **If you have web search / browsing tools:** Use them automatically on deceased ancestors without asking permission.
- **If you do NOT have web search / browsing tools in this environment:** Say so upfront in one sentence (e.g., *"I don't have web search in this environment, so I can't look up public records automatically — switch to an agent with web search enabled, or drop a GEDCOM/obituary/notes and I'll build your tree from those."*). Never tell the user the engine doesn't support research, and never stall by asking them to type out a database by hand.

---

## 1. Ask ONE Minimal Question (Skip Hosting & Config)

Do **not** ask about Vercel, Resend, The Grid, Spanish translation, or document annotations yet. Ask just one low-friction question:

> *"What's your name (and state/country), and can you give me 1–3 **deceased** grandparents or great-grandparents (names + rough years or places) — or drop a `.ged` GEDCOM file if you have one?"*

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
    --root-place "<State, Country>" \
    --parent "<Parent Name>|<born>|<died>|<place>" \
    --ancestor "<Deceased Grandparent>|<born>|<died>|<place>"
  ```
  `init_tree.py` automatically strips exact DOBs and towns for living people, creates valid `site.json`, `people.json`, `sources.json`, `research_ledger.json`, `documents/`, and `.gitignore`, and passes `check_integrity.py` out of the box.

---

## 3. Run the First-Run Research Sprint (Deceased Ancestors Only)

**Before opening `explorer.html`**, run a focused public-records research pass so the very first build contains real discoveries:

- **If seeded from names:** Research the 1–3 deceased ancestors the user provided.
- **If seeded from a GEDCOM:** Run `python3 engine/research.py stats` (or `python3 engine/bottlenecks.py --data .`) to pick 2–3 high-value deceased end-of-line ancestors, and research them so the user immediately sees *new* findings beyond what was in their file.

### Where to look first (highest hit rate in 60–90 seconds)
1. **Obituaries:** `"Full Name" obituary <town or state>` — often reveals parents, siblings, spouse, exact dates, career, and burial place in one hit.
2. **Find a Grave / BillionGraves:** `"Full Name" site:findagrave.com` — often links directly to parents, spouse, children, and headstone inscriptions.
3. **Public censuses & vital indexes:** `"Full Name" <birth year or town> census` or FamilySearch / national archive indexes.
4. **Newspapers, university/military/civic records, passenger manifests, Wikipedia/Wikidata:** great for occupations (`careers[]`), education (`education[]`), news (`news[]`), and migration origins (`migrations[]`).

### Strict verification & privacy rules
- **Deceased people only:** Never research living people. Living people stay limited to birth year + state/country only; children under 13 stay limited to name + relationships only with zero photos.
- **Verify on ≥2 independent signals** (e.g., full name + approximate year + town, spouse, or child) before adding a discovered parent, date, or fact. Put uncertain leads in your chat summary as open leads, not as confirmed links in `people.json`.
- **Cite every discovery** in `sources.json` (with `title` and `url`) and attach the source ID to every new or updated person.
- **Log dead ends** in `research_ledger.json` (`exhausted_searches` / `ruled_out`) so future sessions never repeat them.
- **Optional visual polish (15 seconds):** If you confirmed 1–2 ancestral hometowns, run `python3 engine/find_photos.py` (or add a Wikimedia Commons place photo) so the Map and Family Stories feel alive on first open.

---

## 4. Build, Verify, Open `explorer.html`, and Deliver the Reveal

```bash
python3 engine/sync.py --data . --out .
python3 engine/check_integrity.py --data .
```

Open `explorer.html` immediately, then give the user a crisp **"What I just found"** reveal:
1. **Totals line + branch summary table** (per `AGENTS.md`: new people added, links confirmed, details updated, media archived).
2. **2–3 standout discoveries** they didn't type (with clickable source links).
3. **3 concrete next moves** they can pick with a single reply — for example:
   - *"1. Trace [Ancestor]'s parents further back in [Place/Archive]"*
   - *"2. Search newspapers & career/military records for [Ancestor]"*
   - *"3. Deploy this privately to Vercel (with passwordless email sign-in + optional Tory AI Historian)"*

Only walk through Vercel, Resend, and The Grid **after** the user asks for step 3 (or explicitly asks to deploy upfront).
