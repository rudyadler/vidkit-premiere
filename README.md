# vidkit

A command-line toolkit and working method that lets an AI coding agent edit and generate video. Claude Code was the
agent it was built with. The agent cannot watch or listen, so every `vid` command turns video and sound into things it
can read: JSON on stdout, and contact sheets, frame strips and waveforms written as images.

The toolkit covers the whole job:

- **Understanding a large library of footage once.** `vid lib` indexes hours of raw clips into a content-keyed index:
  small proxies, per-second picture and sound signals (sharpness, motion, faces, laughter), and a Gemini log of every
  clip. `find`, `best`, `heard`, `clip` and `sheet` search it, so the agent can start editing within minutes instead
  of reviewing every clip.
- **Seeing and hearing.** `sheet`, `strip`, `crop`, `shots`, `audio`, `compare` and `looks` show the picture. `ask`
  sends files or time windows to Gemini, which sees motion and hears sound. `words` gives word-level transcripts,
  locally with whisper.cpp or through ElevenLabs Scribe. `sounds` lists what is heard second by second, and `beats` and
  `musicfit` handle music.
- **Learning from an existing edit.** `vid style` measures a film's shot rhythm, soundtrack and look. `vid conform`
  traces a finished edit back to the raw clips and seconds it came from.
- **Choosing and cutting.** `vid selects` compiles a list of chosen moments into a timeline, with music cues pinned to
  the cut and cuts moved onto the beat without landing inside a word. `vid editcheck` flags what an editor would catch
  before rendering: monotony, near-duplicate neighbours, cuts during camera moves, soft or shaky shots, focus lost
  mid-shot, and music cut off while still playing.
- **Generating.** `vid gen` runs any fal model (video, image, voice, music, sound) with the price quoted first and every
  call recorded in a ledger. `vid plan` keeps a shot-based film as one plan file that compiles to every generation
  batch, the animatic and the edit. `vid sync` lays a recorded line onto a generated shot's mouth timing.
- **Finishing.** `vid render` renders a JSON timeline with ffmpeg (clips, transitions, ducked music, titles, captions,
  grade, loudness). `vid verify` checks the file. `vid card` sets title cards in real type, and `vid reframe` crops
  for another aspect ratio while keeping the subject in frame.
- **Privacy.** `vid privacy` lists every moment of a cut that should not be shown outside a family (undressed adults,
  naked children, private documents), with a sheet of every second for a person to read.
- **Long jobs.** `vid bg`, `jobs`, `wait` and `stop` run renders in the background with logs and a reliable done
  signal.

`vid -h` lists every command, and `vid <command> -h` explains each one.

## What else is here

- `CLAUDE.md` and `.claude/skills/video/` hold the working method the agent follows, from brief to finished file.
  `.claude/skills/video-retro/` closes a project and folds its lessons back into the tools and notes.
- `models/` records what we learned about each model: inputs, limits, prices and how it responds to prompts.
- `recipes/` holds techniques that worked, each with where it came from. `editing-craft.md` is a long guide to cutting
  real footage.

## How it was developed

The toolkit was improved over a dozen generations. Each generation, a fresh agent session got the same brief and the
toolkit as it stood. The brief was to turn a real family library of several hundred clips into a series of films. A
judge then scored the results: Gemini, run three times per film, plus how many of the moments a human editor had chosen
for the same months the agent also found. The judge's verdicts and each session's own retrospective became the next
generation's changes.

The library index, `editcheck`, `privacy`, `selects`, `conform` and the background jobs all came out of that loop.
Most notes in `models/` and `recipes/` cite the run they came from.

## Requirements

- macOS. `tools/macsense` is a small Swift helper that uses Apple Vision and SoundAnalysis for faces, saliency,
  feature prints and sound classification. It is built on first use and needs the Xcode command line tools.
- [uv](https://docs.astral.sh/uv/) and ffmpeg (`brew install uv ffmpeg-full`).
- A [fal](https://fal.ai) key for generation and every Gemini call. ElevenLabs is optional.
- Optional: whisper.cpp for local transcription, so no audio is uploaded.

```bash
git clone https://github.com/ashot/vidkit.git && cd vidkit
cp .env.example .env     # add FAL_KEY
bin/vid --help           # the first run builds tools/.venv from tools/uv.lock
```

`docs/SETUP.md` covers installation, caches, which commands upload media, and the input formats in detail.

## What leaves your machine

`ask`, `describe`, `scan --describe`, the log step of `lib scan`, `privacy`, and `words` without `--local` send media
to fal and on to Gemini or ElevenLabs. `lib add`, `lib scan --steps proxy,signals`, `words --local`, `editcheck`,
`style`, `shots`, `looks`, `sheet`, `beats` and `render` stay on the machine. Footage, proxies and renders are never
written into the repo.

## License

MIT. The bundled fonts are under the SIL Open Font License.
