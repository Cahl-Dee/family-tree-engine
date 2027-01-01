# Family story writing standard

For written chapters in `stories.json` and for the generator in `explorer.py`. The goal is a
story a relative enjoys, learns from and feels. The tree already lists everyone; the story
does not have to.

## The rules

1. **One thread per chapter.** Choose one to three people to follow. Everyone else is
   "her brother", "eight children", or stays on the tree.
2. **Open on a person doing something**, not on geography, an archive or a date range.
3. **No roll calls.** Never list siblings, children or a chain of who begat whom.
   - **Crowded branches (leave on the tree vs. split):** Leave on the tree anyone who only contributes dates, a census line, or a one-word trade (summarize as "six children", "two brothers"). Split a deep branch into **two 3–5-person chapters** (linked with `"before": "<id>"`) when it spans 2+ distinct eras or migrations that *each* have rich sourced details. **Don't default purely to the surname line** — compare spouses' and siblings' concrete details (letters, trades, objects, losses) against direct-line stubs, and spotlight the stronger human story.
4. **Records stay behind the footnote.** Say what happened, not which register says so.
   State doubt in one plain clause ("the family says"). When citing an `"oral_testimony"` source, weave in **1–2 light attribution cues** per chapter ("his son recalls", "the family remembers") — not in every paragraph — rather than stating family memory as documentary fact. Open research questions belong in `OPEN_QUESTIONS.md`.
5. **Feeling comes from true details** (a bracelet, a burned book, a signature).
   Never invent thoughts, dialogue, weather, scenes, unsupported superlatives, or unrecorded adjectives/intensifiers. Don't fuse two separate facts into a longer duration or extra circumstance (a shop's 40-year run doesn't prove a neighborhood custom lasted all 40 years; a single-year directory proves that year, not a whole decade; an interview about letters doesn't prove who physically holds them today). **Reshape `people.json` notes into fresh narrative prose** rather than copying sentences verbatim, and don't drop vivid grounded lines already captured in `careers[].story`. Keep English spelling and date format consistent with the story's setting (e.g. UK/Commonwealth vs. US conventions).
6. **Explain what a detail meant** in its time, briefly — in the middle of the story, never as a dictionary-gloss dash tucked inside the final sentence.
7. **End on a line that lands**, ideally one that reaches someone the family remembers (a living grandchild's memory, a kept object, or an enduring habit). Never repeat exact phrases from the previous paragraph in the closing line. Avoid hallmark clichés ("testament to", "tapestry", "legacy of"), essay-recap bows ("From X to Y ... still reaches [Z]'s generation", abstract "that voice" with no quote), and flat obituary wrap-ups ("X lived until 2011 and Y until 2019").
8. **Swap, don't stack.** A new finding goes to the person's profile. It enters a story
   only if it beats something already there, and that older detail comes out. Don't cram a dangling administrative sentence into the narrative just to cite every source — if a routine record adds no story arc, leave it on the person's profile.
9. When Spanish is enabled (`"languages": ["en", "es"]` in `site.json`), English and Spanish say the same thing, with the same links and footnotes. Otherwise write English (`en`) only.
10. Living people: birth year and state or country only. No town, no exact date.
    Living relatives may appear in historical context or childhood memories only when
    no current town/residence or exact birth date is exposed. Children under 13 get no story.
11. A quotation is words someone actually set down. A summary of a record is not one.
    Keep uncertainty markers (`[?word]`, `[a|b]`, `[illegible]`) in transcripts; never
    silently smooth an uncertain reading into settled prose.
12. Check the newest `origin/main` before rewriting; research sessions correct facts often.
    Count independent voices, not copies: a death certificate and an obituary informed
    by the same relative are one voice, not two independent proofs.
13. Say how each person is related to someone the reader already knows **in the prose itself** on first mention, not only inside `tree_roles` — including living informants/relatives ("his son Thomas, Maya's father") — and keep paternal/maternal modifiers consistent across a couple ("paternal great-grandfather" / "paternal great-grandmother"). Avoid ambiguous pronoun openings (cataphora) and stiff full-name possessives ("Maya's", not "Maya Alder's"). A name alone means nothing five generations back.
14. **Audit every footnote at the claim level — both date AND record type.** A detail belongs strictly to what its record can prove: censuses don't record heirloom luggage or business openings (and the 1940 US Census dropped year of immigration); passenger manifests don't record family lore; a single-year directory proves that year (not later years hidden behind relative phrases like "until the year before"); and a mid-career staff list proves rank achieved *by that year* (not a later retirement unless co-cited). Never blindly copy a person's `sources[]` onto every sentence (even `people.json` `careers[].source` can be attached loosely), and never cite a bare "Family knowledge" seed source when a real record or named `oral_testimony` exists. Don't assume hometown = departure port, birthplace = where someone "grew up", or an overseas posting = place of discharge. Read the scan before putting a detail in a scene.
15. **Write like a lively, digestible novel, not an AI summary.** Never use em dashes
    (`—`) or essay-style filler cadence; prefer crisp sentences, commas, and plain
    storytelling. Inline `*italics*` and `**bold**` are supported and rendered cleanly.

## A sense of the time

A reader should always know roughly when something happened, the way a historical novel
tells it: by what the world was doing ("as the Great Depression set in", "back when news
reached an island by wire"), not by stacking years. Keep an exact date where the day itself
matters (D-Day, a birth at twenty past two). The context must be true and well known; it sets the scene and never claims what a person saw, thought or did. Double-check historical boundaries, relative-time arithmetic, transport logistics, and institutional renames (e.g., WWI began July 1914; transatlantic liners docked at city piers while steerage passengers were ferried to processing stations; check when an institution or neighborhood acquired its modern name; don't inflate a brief newspaper mention into a formal military commendation). One touch per paragraph is plenty.

The generator does this with `_era(year)` and `_serviceWhen(years, org)`.

## A sense of the place

A town name means nothing to most readers. The **first** time a chapter goes somewhere, say
where it is in your own words: the country, or the part of it (e.g. northern Quebec, southern Italy, or off Venezuela's north coast). Double-check historic subnational, partition, and colonial borders — never back-project a post-partition or post-independence country name onto an earlier birth without framing ("in what is now …"). For historic or renamed places, give the modern name on first mention *and* on the map label (e.g. `Königsberg (now Kaliningrad, Russia)`). When a linked person has a `native_name` in `people.json`, surface their script cleanly at least once in the chapter. Once is enough.

Generated chapters add this themselves, using the country in the records. For better
wording, put towns in `site_rules.json`:

```json
"place_context": {"Exampleton": {
  "en": "in northern Italy", "es": "en el norte de Italia",
  "about": {"en": "Exampleton is known for its old bridge.", "es": "Exampleton es conocido por su viejo puente."},
  "cue": "bridge", "source": "https://example.org/exampleton"
}}
```

`about` is one short, sourced sentence that sets the scene, not a guidebook entry. A chapter
shows at most two, and skips one whose `cue` word it already uses.

A family photo from `documents/family_photos/` can also illustrate a chapter. It
needs a credit but no source link. Never use one that shows a child who is under
13 today. An old childhood picture of someone now 13 or older is fine.

## Reading order & chapter blocks

A branch with a long past can take more than one written chapter. Chapters follow the reader's family branches; to make one read just ahead of another, give it `"before": "<chapter id>"` (checked for missing targets and cycles).

- **Chapter mini-trees (`tree: true` + `tree_roles`):** When a chapter sets `"tree": true`, include a warm, unambiguous, family-facing `tree_roles` entry (`{"en": "...", "es": "..."}`) anchored to the reader or focal ancestor (e.g. `"Arthur's son; Maya's father"`, not bare `"Grandson"` or archival jargon like `"informant"` / `"subject"`) for every non-under-13 person linked with `[[id|Label]]` in the chapter. For a 1-deceased-ancestor branch, link the living child/grandchild (following living-person privacy) so the mini-tree has at least 2 nodes and renders.
- **Document crops (`crop`):** `{"type": "crop", "url": "documents/...", "box": [x, y, w, h], "caption": {"en": "...", "es": "..."}}` (captions 1–80 chars).
- **Attached scans (`scans`):** `{"type": "scans", "items": [{"u": "documents/...", "t": "...", "k": "doc"}]}`.
- **Route maps (`map`):** `{"type": "map", "title": {"en": "...", "es": "..."}, "points": [{"label": "...", "lat": ..., "lon": ...}, ...]}` (at least 2 points; include every major place traveled in the chapter, and place the map after its stops have been introduced).
- **Follow-up prompt (`ask_prompt`):** Write a curiosity-sparking open question the chapter leaves unanswered (e.g. *"Why do Heinrich's records list two different birth years?"*), **not** a recap of what the reader just read — and never invent unverified durations or facts inside `ask_prompt` or `timeline` cards.

## Story timeline (`timeline`)

Top-level `timeline` cards highlight pivotal dates across written chapters:

```json
{"year": 1897, "title": {"en": "...", "es": "..."}, "body": {"en": "...", "es": "..."},
 "people": ["id1"], "image": "documents/...", "chapter": "chapter-id"}
```

Every `people` ID must exist in `people.json` and never be under 13; `chapter` (when set) must match a chapter ID, and `image` (when set) must exist on disk.

## Photos of places and events

At most two a chapter, small, and only where a picture adds what words cannot. Use public
domain or openly licensed images, keep the file with your data, and give the credit and source.
The caption says what the picture shows and when; it never suggests a relative is in it.

```json
{"type": "scene", "url": "documents/places/example.jpg",
 "caption": {"en": "Exampleton, on a 1940s postcard", "es": "Exampleton, en una postal de los años 40"},
 "credit": "Unknown photographer · public domain", "source": "https://example.org/photo"}
```

Every written chapter should have at least one picture of where it happens, when a good one exists. Find one with:

```bash
python3 engine/find_photos.py search "Town name" "Event and year"
python3 engine/find_photos.py get "File:Chosen picture.jpg" --data . --as town_1900
```

Look at the picture before using it. Prefer a view from the time of the story; a modern view must say "today" in its caption. Leave a chapter bare rather than use a weak or unrelated picture.

A town can also carry a photo into generated chapters. Add `photo` to its `place_context` entry in `site_rules.json`:

```json
"Exampleton": {"en": "...", "es": "...", "photo": {
  "url": "documents/places/exampleton_1900.jpg",
  "caption": {"en": "Exampleton around 1900", "es": "Exampleton hacia 1900"},
  "credit": "Jane Doe · CC BY-SA 4.0",
  "source": "https://commons.wikimedia.org/wiki/File:Example.jpg"}}
```

A generated chapter shows at most one, and never repeats a photo already in the reader's story.

`crossing_note` in `site_rules.json` adds a short note about the voyage, and optionally a photo, to the first steamship crossing a reader meets in generated chapters. Use checked facts that fit every crossing in your tree:

```json
"crossing_note": {"en": "...", "es": "...", "photo": {"url": "documents/places/...", "caption": {"en": "...", "es": "..."}, "credit": "...", "source": "https://..."}}
```

## Limits (enforced by `python3 story_check.py`)

| Per | Target (soft tip) | Hard limit (fails check) |
| --- | --- | --- |
| chapter | 250–400 words, 3–5 named people (1–3 focal deceased), ≥55 words/person | 450 words, 10 named people |
| paragraph | — | 95 words, 4 named people |
| sentence | — | 3 named people, 2 years |
| document caption | — | 80 characters: say what it is, leave the contents to the document |
| book (4+ chapters) | ≤4.5 avg people/ch, ≤25% crowded chapters, ≤3.5 unique people/ch (6+ ch), `parts[]` at 10+ ch | — |

Do not raise a limit to make a draft pass. Cut the draft — or split a rich multi-era branch into two chapters so readers aren't overwhelmed by cast fatigue across a full book.

## Military service

Service is often the most gripping part of a life. Keep it, and tell it as moments: where the
person was, what happened to them, what they brought home or said about it. Cut unit numbers,
serial numbers and lists of relatives who also served, not the events.

A generated chapter tells up to two service moments per line. To make one vivid, add
`story: {"en": ..., "es": ...}` to that person's military entry in `careers[]`: one to three
sentences from the records, naming them with `[[personId|Name]]`. Without it the generator
writes a plain sentence from `org` and `years`.

## Keeping the standard

Run `python3 engine/story_check.py --data .` after every story edit, and in CI. Keep your own
log of what readers said next to your data, so a later pass does not undo it.

## Readiness & opt-in modes (`write_stories`)

Before writing a chapter for a branch, check whether it has enough researched material to be worth reading:

```bash
python3 engine/story_check.py --data . --readiness
```

A branch is marked `ready` when it has at least 2 deceased ancestors with at least 2 narrative hooks — or 1 richly documented deceased ancestor with at least 3 narrative hooks — plus at least 2 verified non-seed sources (bio notes, a migration/move, career/education/news/events, photos/scans, or multi-generation depth).

Control how much AI effort goes into `stories.json` via `write_stories` in `site.json`:
- `"sample"` *(default)* — write **1** standout chapter as soon as a branch is `ready`, then stop. Other branches stay auto-generated from records, and the Story page shows a subtle note explaining how to enable more.
- `"full"` *(or `true`)* — write illustrated chapters for all `ready` branches.
- `"off"` *(or `false`)* — rely only on auto-generated chapters.
