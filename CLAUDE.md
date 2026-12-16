# Video harness

This repo is a workshop for making and editing video with an agent. It holds the tools, what we have
learned about each model, proven recipes, and a ledger of every paid generation across projects.
Each project leaves the workshop a little better than it found it.

## Layout

- `bin/vid`: the CLI for everything deterministic. `vid -h`, then `vid <command> -h`. Call it by its path
  (`$VID`, which is `<this repo>/bin/vid`) or put `bin/` on PATH.
-: one folder per piece of work: `BRIEF.md`, working files, renders, `RETRO.md`.
- `models/<model>.md`: what we know about a model: inputs, limits, price, quirks, how it responds to prompts.
  Read the note before you use a model; add what you learn after.
- `recipes/`: techniques that worked, each with its source and when it applies.
- `ledger/generations.jsonl`: every paid call (written by `vid gen`), every rating (`vid ledger rate`).
- `.claude/skills/video/`: the working method. `.claude/skills/video-retro/`: closing a project.

## Which tool

- Generated footage, images, voice, music, sound: `vid gen <fal endpoint>`. fal is the gateway for
  everything, including ElevenLabs (`vid voices` lists voices).
  `vid gen search <words>` finds endpoints, `vid gen info <endpoint>` shows the schema and price.
- A library of footage (hours of raw clips): `vid lib` indexes it once into a shared, content-keyed index
  (proxy, per-second picture and sound signals, a Gemini log of every clip), then `overview`, `find`,
  `best`, `heard` (where a child laughs or babbles), `clip` and `sheet` search it. Refs like `abcd1234@12.5` work anywhere a file and time do.
  `vid style` measures an edit's rhythm, soundtrack and look; `vid conform` traces an edit back to its raw
  clips; `vid editcheck` checks a timeline for monotony, near-duplicates, bad cut points, dark shots, focus
  hunting or a camera swing mid-shot, and music sync (a shot kept on purpose carries `"accept": "why"`).
  `vid privacy` finds what must not be shown outside the family in a rendered cut (undressed adults, naked children).
  `vid reframe` finds the crop that keeps the subject in frame for another aspect (faces, else people, else what stands out; a clip's `focus`), and says when no crop can hold it.
  `vid sky` says what pictures show of the sky (a sunset, a night sky, none at all), the light a viewer sees.
- When a brief says the footage must not be uploaded: `vid ask`, `describe`, `scan --describe`, `lib scan` (its log
  step) and `words` without `--local` send media to fal. Use contact sheets read by Claude, `vid words --local`
  and `vid beats` instead.
- Seeing video: `vid sheet` (`--keyframes` for long 4K libraries), `strip`, `crop`, `shots`, `audio`, `compare`, `scan`, `describe`, `ask`;
  `vid landings` times a jumping character's landings from pixels, for placing effects.
- Hearing as data: `vid words` (`--local` on this machine), `align`, `beats`, `musicfit`, `voicecheck`, `sounds` (what is heard second by second: laughter, cheering, surf), and the loudness and silences in `vid audio`.
  `vid ask` with several audio files builds one labelled reel so takes are compared in one listening.
- Dialogue lip sync: let the video model speak the line in the shot, then `vid sync` lays your recorded
  voice on its mouth timing.
- Shot-based films (adaptations, narrated shorts, ads): `vid plan` keeps the film as one plan file (shots,
  lines, keyframe and motion prompts, beds, takes) that compiles to every generation batch with its price,
  to the animatic and to the final edit (`vid plan schema`). Two earlier projects each hand-wrote this.
- Cutting and finishing: a timeline JSON (`vid schema`) rendered by `vid render`, checked by `vid verify`.
- Title and end cards in real type: `vid card` (open fonts in `assets/fonts`). Richer designed motion
  graphics, kinetic type, animated captions: the `/hyperframes` skills, rendered to files and placed in
  the timeline as clips or overlays.
- Anything long (renders, batches): `vid bg <name> -- <command>`, then `vid wait <name>` or `vid jobs`; end one with
  `vid stop <name>`, never pkill (another project's render has the same command line).
  Jobs keep running and stay visible if your session ends. A finished job does not wake you: before ending a turn to
  wait on one, run `vid wait <name>` as a background task of your own (it exits when the job does), or keep working.
  Lib-09 slept 16 hours on renders that had finished.

## Things that are always true

- You cannot watch or listen. You see stills and read numbers. Say so when it matters, and use the eyes
  commands and `vid ask` (Gemini, via fal, watches motion and hears sound) to close the gap. Treat its
  answers as leads to verify, not verdicts: it has scored a correct lip sync and one shifted 400 ms the
  same, and has described motion in a still image.
- Look at the actual output, not your intention. After every render, look at it the way a viewer will.
- Every paid call goes through `vid gen`, so it is priced, recorded and resumable. Keys live in `.env`.
- Generated media has defects you will only find by looking: extra people or limbs, burned-in fake text
  and captions, morphing faces, garbled lettering. Check every clip you keep.
- A first rough cut of the whole piece should exist early, from placeholders if needed, so pacing and
  story problems surface before money is spent on polish.
- The machine is shared with other sessions and is often heavily loaded (load 200+), so a full render
  can take most of an hour. Iterate with `vid render --preview`, run renders with `vid bg`, and do
  other work while they run.
- Sessions can die (dropped connections, usage limits). Keep the project's state in its files, current
  enough that a fresh session could finish the job from them: the brief, the plan as data, the edit,
  the take ratings. Keep your own context lean: hand bulk review of many clips to subagents and keep
  their conclusions, not their images. Reviewer subagents die too (gen-07: five dropped connections across
  three reviewers, each after many images): have each append its verdict per shot to a file as it goes,
  keep ranges to about ten shots, and give an unfinished range to a fresh agent rather than resuming one.
