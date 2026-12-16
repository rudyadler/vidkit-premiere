---
name: video-retro
description: Close a video project by recording what happened and folding the lessons back into the harness (tools, model notes, recipes, skills). Use at the end of every video project, or when asked what was learned.
---

# Closing a video project

The next project should start where this one ended. Write down what actually happened, then move
each lesson to the place where the next agent will meet it at the moment it matters.

## 1. Write

- What was made, final file path, length, total spend (`vid ledger spend`), wall time.
- Where time and money went, and what was wasted.
- Every correction or redirection from the human, quoted.
- What failed and why, with ledger names as evidence; what worked better than expected.
- An honest judgement of the final piece: its three biggest weaknesses.

## 2. Route each lesson to its home

Take the first home that fits:
1. **A tool** (`tools/vidkit`): a missing command, a better default, a clearer error. A lesson a tool
   absorbs never has to be read again. Test the change on a real file.
2. **A model note** (`models/<model>.md`): limits, quirks, prompt behaviour, price, failure rate. Write
   it as how the model behaves, cite ledger names, and date it.
3. **A recipe** (`recipes/<slug>.md`): a technique that worked, with when it applies and its evidence.
4. **The method** (`.claude/skills/video/SKILL.md`) or `CLAUDE.md`: only for lessons that change how
   every project should be run.

Edit in place: merge with what is there, correct what was wrong, delete what is now false. Keep each
file short enough to be read in full. Do not record project-specific facts as general lessons.
