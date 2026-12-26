# Researching ancestors with AI agents

Any capable agent can do the research. The tree, sources and search history live in plain files, so you can stop with one tool and carry on with another. If you use the engine as a submodule, the scripts below are under `engine/`.

## Claude keeps switching models

Some people researching ancestors with Claude see repeated notices that it switched to a different model ("fallback"). It can happen on ordinary genealogy work.

**What is documented.** Claude's newer models run automated safety checks on every request. A flagged request is usually answered by another Claude model instead. The checks target areas such as offensive cybersecurity and dual-use biology (virology, toxicology, molecular design). They also read everything the model reads, including files, web results and memory, so something you never typed can set one off. Anthropic says harmless requests are sometimes flagged. See its help pages for [Opus](https://support.claude.com/en/articles/16049681-why-claude-switched-models-in-your-conversation-with-opus-models) and [Fable](https://support.claude.com/en/articles/15363606-why-claude-switched-models-in-your-conversation-with-fable-models) models (checked December 2026; details change).

**What is a guess.** Those pages do not mention genealogy, and we have not confirmed what triggers it here. Plausible causes are causes of death, epidemics or medical detail in old records, and technical work on archive websites.

**What to try, in order:**

1. **Check whether it matters.** The replacement is still a Claude model and often finishes the task. Check its findings against the source, as you would for any model.
2. **Start a new chat after a switch.** Flagged material stays in the old conversation and can trigger the check again. Save findings to the repo first.
3. **Keep each session small.** Give it one person, family or register at a time. Use `research.py person`, `search` and `check-log` instead of loading whole files or long web pages.
4. **State the task plainly.** For example: "Find the 1912 Brooklyn marriage record for these two people." Leave out medical detail the search does not need.
5. **Pick the model yourself.** At the time of writing, Anthropic lists no biology fallback for Opus 5, unlike Opus 5.5 and 5.6.
6. **Choose what happens when a message is flagged.** Turn off "Switch models when a message is flagged" in Settings > Capabilities, or in Config > Model & Output in Claude Code. Claude then pauses so you can edit the message or choose a model. This does not turn off the checks.
7. **Report it.** Use "Send feedback" in Claude when ordinary genealogy is flagged.

If it keeps happening, use another agent such as Gemini or ChatGPT for that part of the research.

## Switching to another agent

1. Have the current agent save its findings, including searches that found nothing, with `research.py apply` (add `--dry-run` to preview). Put unproven leads in your own notes, outside `people.json`.
2. Commit the work on a branch, so nothing exists only in a chat.
3. Tell the new agent to read `AGENTS.md`, then run `research.py check-log <name>` before searching, so it does not repeat work.
4. Run `check_integrity.py --base origin/main` before merging, whichever agent did the work.

Each AI provider you use receives the family data you give it. Check its data settings first, and leave out private details about living people.
