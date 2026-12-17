# Setting up vid

`vid` is the CLI in `bin/vid`. It runs `tools/vidkit` through `uv`, so the only Python you install is uv itself. Footage, caches, proxies, the library index and renders never live in git; each Mac builds its own.

## Install

```bash
brew install uv ffmpeg-full          # ffmpeg-full is preferred; any ffmpeg/ffprobe on PATH also works
xcode-select --install               # swiftc, for the Apple Vision/sound helper (tools/macsense), built on first use
git clone https://github.com/ashot/vidkit.git && cd vidkit
bin/vid --help     # first run makes tools/.venv from tools/uv.lock (Python 3.11 to 3.13)
```

Optional, only for `vid words --local` (transcribe on this Mac, free, nothing uploaded):

```bash
brew install whisper-cpp
mkdir -p ~/.cache/whisper-models
curl -L -o ~/.cache/whisper-models/ggml-large-v3-turbo.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin   # 1.6 GB
```

## Keys

`tools/vidkit/core.py` loads `$VID_HOME/.env` (the repo root) at import, and a variable already set in the shell wins over the file. Copy `.env.example` to `.env` and fill it in:

| Variable | Used by |
|---|---|
| `FAL_KEY` | `vid gen`, and every Gemini call (`ask`, `describe`, `scan --describe`, `lib scan` log step, `privacy`), which goes through fal's OpenRouter router |
| `ELEVENLABS_API_KEY` | optional: `vid voices` |

`vid words` without `--local` uses ElevenLabs Scribe through fal, so it needs `FAL_KEY`. Every paid call through `vid gen` is priced first and recorded in `ledger/generations.jsonl`.

## Where caches go

Everything derived from footage (probe results, proxies, transcripts, Gemini answers, the library index at `library/library.sqlite`, the compiled Swift helper) goes under `$VID_CACHE`, default `.cache` in the repo root. With footage on an external drive, put the cache next to it so the internal disk does not fill:

```bash
export VID_CACHE="/Volumes/Media A/vid-cache"
```

The cache is keyed by file content, so moving or renaming clips does not invalidate it.

## Running the checks

What leaves the Mac: `vid privacy`, `ask`, `describe`, `scan --describe`, the `lib scan` log step, and `words` without `--local` upload media to fal (and on to Gemini or ElevenLabs). `lib add`, `lib scan --steps proxy,signals`, `words --local`, `editcheck`, `style`, `shots`, `looks`, `sheet` and `beats` stay on the machine.

### A folder of clips

```bash
F="/Volumes/Media A/some folder"

bin/vid lib add family "$F"                          # register (also reads iMovie and Final Cut bundles)
bin/vid lib scan --lib family --steps proxy,signals  # local only: proxies, sharpness, motion, faces, sounds
bin/vid lib scan --lib family --quote                # what the Gemini log step would cost (flash is about $0.008 per footage-minute)
bin/vid bg libscan -- bin/vid lib scan --lib family  # the full scan, including the paid log step, in the background
bin/vid lib status --lib family
bin/vid lib find "she laughs at the dog" --lib family
bin/vid lib best --lib family

bin/vid words "$F/clip.mov" --local --phrases        # one clip, on this Mac
bin/vid words "$F/clip.mov" --lang auto              # Scribe via fal; auto handles mixed languages

for f in "$F"/*.{mp4,mov,MOV,MP4}; do [ -e "$f" ] && bin/vid privacy "$f"; done   # privacy runs on one video at a time
```

`vid editcheck` needs a timeline, so give a folder one by listing its clips in order:

```bash
python3 - "$F" > /tmp/tl.json <<'EOF'
import json, sys, pathlib
clips = sorted(p for p in pathlib.Path(sys.argv[1]).iterdir() if p.suffix.lower() in {".mp4", ".mov", ".m4v"})
print(json.dumps({"video": [{"src": str(p)} for p in clips]}))
EOF
bin/vid editcheck /tmp/tl.json
```

### A finished mp4 with no selects file

```bash
bin/vid privacy film.mp4      # every moment not to show outside the family, plus an every-second sheet
bin/vid words film.mp4 --local --phrases
bin/vid style film.mp4        # shot rhythm, pace by minute, soundtrack, look, loudness
bin/vid shots film.mp4        # hard cuts
bin/vid looks film.mp4        # light and colour jumps between shots, repeated shots
bin/vid conform film.mp4 "/Volumes/Media A/raw" --out conform.json   # which raw clip and second each shot came from
```

`vid editcheck` does not accept a finished mp4. See below.

## Input formats

### `vid editcheck <timeline.json>`

It takes a timeline JSON (the edit), never a video. Nothing else is required: `{"video": [{"src": "/path/a.mov"}, ...]}` works. It reads:

- `video[]`, in play order. Each clip has `src` (a file path, or a library ref such as `abcd1234` or `abcd1234@10-18`), and optionally `in` and `out` (seconds in the source, default the whole file), `speed` (default 1), `dur` (required for a still image), `xfade: {"dur": s}` (overlap with the previous clip), and `accept: "why"` (marks a flagged shot as kept on purpose, so it moves to `accepted`).
- `audio[]`: entries with `role: "music"` are the music beds, each with `src`, `at` (where it starts in the film), and optional `in` and `out`. With no bed, the music section says "no music bed" for films over 30 s.

It always reports rhythm and near-duplicate neighbours. Cut points on camera moves, soft or shaky picks, order against capture time, and coverage by month fill in only for clips that are in a library that has finished `lib scan --steps proxy,signals`. Otherwise those sections come back empty.

A selects file is not editcheck's input. `vid selects selects.json [--music cues.json]` compiles one into `edit.json`, and editcheck runs on that. A finished mp4 has no shot list, so the nearest you can get is `vid conform film.mp4 <raw folder> --out conform.json`, which matches each shot to its source clip and in/out. Turning that into a timeline is a manual step today. For the film itself, `vid style`, `vid shots` and `vid looks` measure what editcheck would.

### `vid privacy <film> [--timeline edit.json] [--window 45] [--model ...]`

It takes any single video file (a rendered film, a preview, or one raw clip). No selects file or timeline is needed. It cuts the video into 45 s windows, sends each to Gemini (default `google/gemini-3.1-pro-preview` via fal) with one question about undressed adults, naked or diaper-off children, and readable private documents, and returns `moments` with `start`, `end`, `who`, `what`, `where`, and `severity` (`remove`, `ask the family`, `fine`, or `unchecked` when a window could not be read; rerun to retry those). It also writes `every-second.jpg` under the cache for a person to read. With `--timeline`, each moment is mapped to its shot and source second. Results are cached per file, window and model.

## Mixed-media Premiere workflow

On macOS, run these from the repository root. ImageIO uses Swift for photo metadata and ffprobe reads movies.

```sh
bin/vid ingest "$MEDIA" --out inventory.json
bin/vid selects selects.json --music music.json --out edit.json
bin/vid export-xml edit.json --reference "$FULL_PREMIERE_XML" --out chapter.xml
```

Review inventory flags before choosing shots. Capture times are UTC. Missing offsets assume the Mac's local zone.
Live Photo identifiers take priority. Short matching-stem MOVs within three seconds of a photo are inferred pairs
when an identifier is missing. Review flagged pairs. The still retains the companion path and all originals stay intact.
Use inventory `src` paths as select `id` values. For photos use `in: 0` and set `out` to the hold in seconds.

Selects defaults to 24000/1001. Use `--fps 29.97` for older projects.
The XML exporter targets a full 1080p23.976 Premiere xmeml v4 export with static Basic Motion photos and
start/end 3 dB music fades on the second stereo pair. It reuses track layout, without previous footage or markers.
Use hard cuts, normal speed, the primary mono/stereo camera sound and non-overlapping music cues.
XML export centers every video and photo and scales it to fill 1920×1080 after rotation, overriding preview fit settings.
Basic Motion scale and position stay static. Adjust Position in Premiere to change which part of a portrait shot remains visible.
Check scaling in Premiere. Render-only effects such as blurred backgrounds, grading, ducking, loudness normalization
and the global fade are omitted. Use cue fade_in, fade_out and gain_db for music.
