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
9. English and Spanish say the same thing, with the same links and footnotes.
10. Living people: birth year and state or country only. No town, no exact date.
    Children under 13 get no story.
11. A quotation is words someone actually set down. A summary of a record is not one.
12. Check the newest `origin/main` before rewriting; research sessions correct facts often.
13. Say how each person is related to someone the reader already knows. A name alone
    means nothing five generations back.
14. A detail belongs to the date of its record. A job on a 1972 certificate is not
    the job at an 1897 wedding. Read the scan before putting a detail in a scene.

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
