# Researching ancestors with AI agents

The tree, sources and search history live in plain files, so you can stop with one tool and carry on with another. If you use the engine as a submodule, the scripts below are under `engine/`.

## Which agent to use

**Make sure your agent has both local file/terminal access and web search (or browsing) enabled.** The engine stores your tree in plain files — it does not scrape records by itself; your AI agent does the research using its web tools and writes verified citations into `people.json` and `sources.json`. If an agent only asks you to enter details manually, check that web search is enabled and point it to [docs/FIRST_RUN.md](FIRST_RUN.md).

**For researching a whole tree, start with something other than Claude, such as Gemini or ChatGPT.** Claude's safety checks can flag ordinary ancestor research and switch you to a different model partway through. The workarounds mean small sessions and frequent restarts, which is slow across a whole tree. This recommendation comes from the maintainer's own experience, not a formal comparison.

This is about researching ancestors, not about working on the site or the engine code.

Each AI provider you use receives the family data you give it. Check its data settings first, and leave out private details about living people.

## Switching to another agent

1. Have the current agent save its findings, including searches that found nothing, with `research.py apply` (add `--dry-run` to preview). Put unproven leads in your own notes, outside `people.json`.
2. Commit the work on a branch, so nothing exists only in a chat.
3. Tell the new agent to read `AGENTS.md`, then run `research.py check-log <name>` before searching, so it does not repeat work.
4. Run `check_integrity.py --base origin/main` before merging, whichever agent did the work.

## If you must use Claude for research

**What is documented.** Claude's newer models run automated safety checks on every request. A flagged request is usually answered by another Claude model instead. The checks target areas such as offensive cybersecurity and dual-use biology (virology, toxicology, molecular design). They also read everything the model reads, including files, web results and memory, so something you never typed can set one off. Anthropic says harmless requests are sometimes flagged. See its help pages for [Opus](https://support.claude.com/en/articles/16049681-why-claude-switched-models-in-your-conversation-with-opus-models) and [Fable](https://support.claude.com/en/articles/15363606-why-claude-switched-models-in-your-conversation-with-fable-models) models (checked December 2026; details change).

**What is a guess.** Those pages do not mention genealogy, and we have not confirmed what triggers it here. Plausible causes are causes of death, epidemics or medical detail in old records, and technical work on archive websites.

**Workarounds.** None of these is guaranteed to stop it.

1. **Check whether it matters.** The replacement is still a Claude model and often finishes the task. Check its findings against the source, as you would for any model.
2. **Pick the model yourself.** At the time of writing, Anthropic lists no biology fallback for Opus 5, unlike Opus 5.5 and 5.6. This is the least disruptive thing to try.
3. **Start a new chat after a switch.** Flagged material stays in the old conversation and can trigger the check again. Save findings to the repo first.
4. **Keep each session small.** Give it one person, family or register at a time. Use `research.py person`, `search` and `check-log` instead of loading whole files or long web pages.
5. **State the task plainly.** For example: "Find the 1912 Brooklyn marriage record for these two people." Leave out medical detail the search does not need.
6. **Choose what happens when a message is flagged.** Turn off "Switch models when a message is flagged" in Settings > Capabilities, or in Config > Model & Output in Claude Code. Claude then pauses so you can edit the message or choose a model. This does not turn off the checks.
7. **Report it.** Use "Send feedback" in Claude when ordinary genealogy is flagged.

## Indian and South Asian records

Starting points to give an agent, or to search yourself:

- **Panda and Bahi registers:** genealogies that pilgrimage priests keep at places such as Haridwar. They are usually organised by family name and ancestral village, so record both.
- **[FIBIS](https://www.fibis.org)** (Families in British India Society): records of people who lived in British India.
- **Family testimony:** often the only source for a village or a Partition journey. Record it early, with `"type": "oral_testimony"`, `informant` and `recorded`.

## Archive Discovery & Scoped Exhaustion

Never assume the big global portals (FamilySearch, Ancestry, Find a Grave, Newspapers.com) are the whole universe of records. Before declaring any ancestor a brick wall:

1. **Use the baseline floor as a starting point, never a ceiling:** Run `python3 engine/research.py discover <person-id-or-place>` to see matching baseline portals from `archive_catalog.json` alongside any regional archives previously saved in `research_ledger.json["discovered_archives"]`.
2. **Run archive-discovery meta-searches (not just person-name searches):** Search for regional, denominational, municipal, open-data, and volunteer indexes in the locality's language across all 8 archive channels (`civil_vital`, `religious_parish`, `property_probate_court`, `newspapers_directories`, `military_immigration`, `cemetery_memorial`, `local_volunteer_academic`, `diaspora_community`). Save newly found portals via `add_ledger.discovered_archives` so future passes reuse them automatically.
3. **Scope every negative result to a specific collection:** Log the exact collection, volume, and year range checked (plus `unexplored_channels`) in `research_ledger.json`. `check_integrity.py` flags blanket claims like `"all online options exhausted"`.

## Country & Regional Research Guides (Optional)

We intentionally keep `family-tree-engine`'s built-in research guidance lean — frontier models already know how to search most public archives, and heavy per-country playbooks can bloat context or go stale.

- **Optional deeper country skills:** If you hit a wall on a specific country's civil or parish records, see [ItIsCuthNotCup/genealogy-agent-skills](https://github.com/ItIsCuthNotCup/genealogy-agent-skills) — a separate community project with country-specific genealogy research skills (not bundled here).
- **Contribute a tip (keep it lean):** If a free public archive or local-language search term unlocked a branch for you (or you spot a broken link), a 1-line PR to the regional table in [docs/FIRST_RUN.md](FIRST_RUN.md) or this page is always welcome. To avoid maintenance drag, keep additions here to **short, high-signal starting pointers for free public archives** — put full per-country playbooks or skill files upstream in [genealogy-agent-skills](https://github.com/ItIsCuthNotCup/genealogy-agent-skills) instead.
