---
name: video
description: The working method for making or editing any video in this repo, from brief to finished file. Use for generated films, animated adaptations, ads, music videos, edits of existing footage, and reviewing or fixing a video. Pairs with /hyperframes for designed motion graphics.
---

# Making a video here

The aim is a piece a demanding viewer would watch to the end and share, made with care at every
second, at a sensible cost. Work like a small studio: a director who knows what the piece is for, a
producer who watches the money and the clock, an editor who looks at every frame, and a critic who
was not in the room.

## 1. Understand the piece before spending

Write: who it is for, what they should feel, length, format, the source
material, what must be true (brand, characters, text), budget. Read the source material fully. Then
check what earlier projects learned: skim `recipes/`, the `models/` notes for models you might use,
and `vid ledger search <subject>` for prior prompts with their ratings.

## 2. When the material is footage

Read `recipes/editing-craft.md` before cutting. Then work from zoomed out to zoomed in, and keep each
step's results in files:

- Index the library once (`vid lib add`, then `vid lib scan` under `vid bg`). The index is shared and
  incremental, so check `vid lib status` first: it may already be done. Treat the originals as
  irreplaceable; refer to them, never change them.
- Learn what "good" means for this piece before choosing. Measure reference edits with `vid style`. If
  the person has cut this kind of footage before, `vid conform` their edit against its raw clips: what
  they kept, where they cut and how long they held a shot is the most direct evidence of their taste.
- Survey the whole period (`vid lib overview`), then gather many more candidates than you will use
  (`vid lib best`, `vid lib find`) and look at them (`vid lib sheet`, then `vid strip` on finalists).
  The log's scores and emotions are leads that overstate; confirm by eye, and ask about sound with
  `vid ask`, since a laugh or a word can be the whole moment.
- In home footage the strongest moments are often things said: read what is spoken in your candidates
  (`vid words`, `--local` when the footage must not leave the machine) and cut in the gaps between words.
- When the piece's shape differs from the footage's (a vertical reel from landscape clips), frame each shot
  on its people (`vid reframe`) rather than shrinking it into a padded box, and drop shots no crop can hold.
  Fit music to a section by removing whole phrases (`vid musicfit`), so it starts and ends as written.
- Keep the selects as data (ref, in, out, why) and compile them with `vid selects`, which also lists every
  cut that lands inside a word; run it and `vid editcheck` before every render. Settle every editcheck flag
  before the final render: fix the shot, or keep it on purpose with `"accept": "why"` on the select.
- Home footage: look at every second of every kept shot, not a mid-frame, for anything the family would not
  want shown (nudity at the edge of a shot, an adult half-dressed in the background). The family-film eval's first cuts had
  such shots in every generation. Before the first render, hand the selects to checker subagents (about ten each,
  every-second sheets, a verdict line per select written as they go): in lib-07 they caught four undressed adults or
  naked shots the text logs never mention. `vid privacy` on each rendered cut then lists what is left; read its
  every-second sheets too, and wait for it to finish before anyone reviews the cut.

## 3. Plan the film, then make a rough cut first

Decide the structure and shots as data you keep current, so the animatic and the final come from the
same source (`vid plan` does this for shot-based films; extend it rather than writing your own). Make a
complete rough cut early, using keyframes or the source stills, with the real voice and music if they
drive timing. Watch that animatic as a whole (sheet of the whole cut, `vid audio` with cut marks, `vid
ask` on the render) and fix story and pacing before you buy the expensive batch: changing a keyframe
costs cents, changing a shot costs dollars. The main batch waits for that review; only a few test clips
run alongside it. Judge every keyframe at film size beside its neighbours and against the line read over
it: nearly every rejected clip in gen-04 carried a defect already visible in its keyframe. Read the
keyframes in story order for anything that changes over the story (a character's size, a growing prop,
time of day): each keyframe can look right alone while the sequence contradicts itself. Wordless beats
the brief asks for (time passing, waking, a reunion) must be in the animatic as shots with no lines and a
`min`; they cannot be added later without moving the score.

## 4. Generate deliberately

- Read the model's note in `models/` and its live schema (`vid gen info`) before the first call.
- Spend cheap where you are exploring (low resolution, drafts, few seconds) and expensive only on
  takes you have already validated.
- Consistency of characters and look comes from references you control: a small set of approved
  reference images, each with one job, reused verbatim. Decide them before generating shots, and judge
  them against the source material side by side at the scale the film will show them (a face that
  looks right in a full-body sheet can be wrong in a close-up). See `recipes/consistent-cast.md`.
- Pass `--note` with each call saying what you are testing. Rate takes as you judge them:
  `vid ledger rate <name> keep|reject --why "..."`. Rejections with reasons are the most valuable
  thing the next project inherits.
- Batch independent jobs (`vid gen batch`) and keep working while they run.

## 5. Look properly

Go from coarse to fine, and spend image tokens only where a decision is made:
- whole piece or folder: `vid sheet` / `vid scan` (add `--describe` to log many clips in parallel);
- a window: `vid sheet file@a-b --every <s>`; a moment: `vid strip --at t --diff`; a region: `vid crop`;
- shot boundaries and drift inside generated clips: `vid shots --sheet`;
- sound, timing and cut rhythm: `vid audio file@a-b --marks <cuts>`, `vid words`, `vid beats`;
- motion, lip sync and audio quality: `vid ask` / `vid describe` (Gemini watches and listens).

Check every kept clip for the defects generators produce. Check the finished render at every cut.
Gemini's flags are leads: open the proof strip that comes with each one before acting, and remember
what it misses (a scene rebuilt mid-clip, a voice turned into someone else, effects too quiet to hear).

For voices: audition on the same line, then check every take against a reference line of that
character (`vid voicecheck`, and `vid ask ref.mp3 take.mp3`), and check every take against its script
(`vid words <take> --expect "<line>"`) so no word is wrong or missing.

## 6. Assemble, finish, verify

Edit in a timeline JSON (`vid schema`) so every cut is data you can reason about and change. Use
`vid render --preview` while iterating. Before calling anything done, `vid verify` must pass, and you
must have looked at the final file itself: the whole piece at a glance, every transition up close,
the sound against the picture.

## 7. Critique before you finish

Get a review from fresh eyes that did not make it: spawn a subagent with only the brief and the
cut, asked to find what a demanding viewer would dislike, and to measure, not only ask Gemini: per-second
loudness, shot-length statistics against reference films, frames at every flagged second. In the family-film eval the
measuring critics found the music pumping 20 dB at every cut and the score under 100% of a film, both of which
Gemini had called fine. Do it on the first full preview, while there
is still budget and time to act on it: the problems that matter most (a voice that changes actor, music
that vanishes under a key speech, a line over the wrong picture) only exist across the whole film, and
no per-clip review can see them. Compare versions side by side (`vid compare`) rather than scoring one
alone. Fix what matters, then stop: each revision round should make a visible improvement.

## 8. Leave the workshop better

Finish with `/video-retro`: write `RETRO.md` and fold what you learned into the harness.
