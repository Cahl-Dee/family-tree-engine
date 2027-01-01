# Family story writing standard

For written chapters in `stories.json` and for the generator in `explorer.py`. The goal is a
story a relative enjoys, learns from and feels. The tree already lists everyone; the story
does not have to.

## The rules

1. **One thread per chapter.** Choose one to three people to follow. Everyone else is
   "her brother", "eight children", or stays on the tree.
2. **Open on a person doing something**, not on geography, an archive or a date range.
3. **No roll calls.** Never list siblings, children or a chain of who begat whom.
4. **Records stay behind the footnote.** Say what happened, not which register says so.
   State doubt in one plain clause ("the family says"). Open research questions belong
   in `OPEN_QUESTIONS.md`.
5. **Feeling comes from true details** (a bracelet, a burned book, a signature).
   Never invent thoughts, dialogue, weather or scenes.
6. **Explain what a detail meant** in its time, briefly.
7. **End on a line that lands**, ideally one that reaches someone the family remembers.
8. **Swap, don't stack.** A new finding goes to the person's profile. It enters a story
   only if it beats something already there, and that older detail comes out.
9. When Spanish is enabled (`"languages": ["en", "es"]` in `site.json`), English and Spanish say the same thing, with the same links and footnotes. Otherwise write English (`en`) only.
10. Living people: birth year and state or country only. No town, no exact date.
    Living relatives may appear in historical context or childhood memories only when
    no current town/residence or exact birth date is exposed. Children under 13 get no story.
11. A quotation is words someone actually set down. A summary of a record is not one.
12. Check the newest `origin/main` before rewriting; research sessions correct facts often.
13. Say how each person is related to someone the reader already knows. A name alone
    means nothing five generations back.
14. A detail belongs to the date of its record. A job on a 1972 certificate is not
    the job at an 1897 wedding. Read the scan before putting a detail in a scene.

## A sense of the time

A reader should always know roughly when something happened, the way a historical novel
tells it: by what the world was doing ("as the Great Depression set in", "back when news
reached an island by wire"), not by stacking years. Keep an exact date where the day itself
matters (D-Day, a birth at twenty past two). The context must be true and well known; it
sets the scene and never claims what a person saw, thought or did. One touch per paragraph
is plenty.

The generator does this with `_era(year)` and `_serviceWhen(years, org)`.

## A sense of the place

A town name means nothing to most readers. The first time a chapter goes somewhere, say
where it is: the country, or the part of it ("in southern Italy", "off Venezuela's north
coast"). Once is enough.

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

- **Chapter mini-trees (`tree: true` + `tree_roles`):** When a chapter sets `"tree": true`, include a `tree_roles` entry (`{"en": "...", "es": "..."}`) for every non-under-13 person linked with `[[id|Label]]` in the chapter so the mini-tree can caption each person's role.
- **Document crops (`crop`):** `{"type": "crop", "url": "documents/...", "box": [x, y, w, h], "caption": {"en": "...", "es": "..."}}` (captions 1–80 chars).
- **Attached scans (`scans`):** `{"type": "scans", "items": [{"u": "documents/...", "t": "...", "k": "doc"}]}`.
- **Route maps (`map`):** `{"type": "map", "title": {"en": "...", "es": "..."}, "points": [{"label": "...", "lat": ..., "lon": ...}, ...]}` (at least 2 points).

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

| Per | Limit |
| --- | --- |
| chapter | 450 words, 10 named people |
| paragraph | 95 words, 4 named people |
| sentence | 3 named people, 2 years |
| document caption | 80 characters: say what it is, leave the contents to the document |

Do not raise a limit to make a draft pass. Cut the draft.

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

A branch is marked `ready` when it has at least 2 deceased ancestors (or 1 richly documented ancestor), at least 2 verified non-seed sources, and at least 2 narrative hooks (bio notes, a migration/move, career/education/news/events, photos/scans, or multi-generation depth).

Control how much AI effort goes into `stories.json` via `write_stories` in `site.json`:
- `"sample"` *(default)* — write **1** standout chapter as soon as a branch is `ready`, then stop. Other branches stay auto-generated from records, and the Story page shows a subtle note explaining how to enable more.
- `"full"` *(or `true`)* — write illustrated chapters for all `ready` branches.
- `"off"` *(or `false`)* — rely only on auto-generated chapters.
