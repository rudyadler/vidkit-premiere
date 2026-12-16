# Finishing models, checked 2026-10-05

- Upscale: `topaz/upscale/video/precision` $0.02/s at 1080p ($0.06 at 4K); `topaz/upscale/video/generative`
  (Starlight) $0.12/s; `fal-ai/seedvr/upscale/video` about $0.05/s at 1080p24. Topaz destroys small text:
  regenerate text-heavy shots natively at the target resolution instead.
- Topaz on fal: Proteus at 1.5x takes Seedance's 1284x716 to 1926x1074 (cover fit crops it to 1080p),
  about $6.80 for 342 s of output (gen-02), $7.23 for 44 clips (gen-03), and was clearly cleaner than plain
  lanczos scaling on painted animation (less blocking, crisper line work). Output is about one frame shorter
  than the source, so clamp take out-points; upscale whole clips before choosing in and out points. Gaia CG
  looked the same as Proteus on painted animation. Gaia 2 is 2x only and returned
  downstream_service_unavailable in both gen-01 and gen-02. fal's pricing API gives Topaz in opaque `units`;
  `vid gen` prices it per second of output by resolution instead.
- Frame interpolation: `topaz/interpolate/video` $0.03/s.
- Matting: `bria/video/background-removal/v3` $0.05/s (stable on people); `fal-ai/sam-3-1/video` for
  text-prompted masks, which went empty for long stretches on long clips in a music-video project.
- Foley from picture: `sonilo/v1.1/video-to-sound-effects` $0.009/s, `mirelo-ai/sfx1.6/video-to-video` $0.01/s.
  Neither is usable for a storybook film (gen-02, 47 Sonilo and 6 Mirelo clips). Sonilo put wrong-meaning sound
  under the picture (a roaring fire under a hug, a blizzard under a gallop, a stone hallway in a bedroom), and on
  talking shots it invented vocals (gibberish speech, Russian singing) despite "no voices" in the prompt. Mirelo
  gave female panting under a talking shot, birdsong for a gallop, an eerie drone. Both did fine on one simple jump
  clip, which hid the problem until the whole batch was paid for. Use designed sound: `recipes/designed-sound.md`.
- `vid plan` handles upscales (gen-07): add `"upscale": {"dir": "clips-up"}` to the plan, run `vid plan jobs plan.json upscale`,
  and takes play from their upscale only while it is newer than the take. A retake keeps its clip's name, so a filename
  check alone played the replaced take's upscale (gen-07 s12, s42, s44, caught when sync matched the old words).

## True peak after re-encoding (ads serenata, 2026-11-16)
`vid render` output already sat at -14.1 LUFS, -2.5 dBTP. Re-encoding its AAC through `alimiter=limit=0.74` measured -1.5 dBTP, `limit=0.66` -1.2, and two-pass `loudnorm TP=-2.2` -0.2: each pass raised the true peak. When the render is in spec, finish with a stream copy plus `-movflags +faststart` and only measure.

## `vid render` roles: a bed tagged sfx is lifted to a -6 dB peak (ads family-office "Voicemail", 2026-11-17)
A -50 LUFS room tone and a phone-buzz bed were placed with `"role": "sfx"`. `role_gain` scales every sfx track so its peak hits -6 dBFS,
which lifted the room tone about +29 dB: the "silence" after the phone went face down measured only 4 dB below the voicemails and the end
card hissed (found by a measuring critic; Gemini called those spots silent). Tag beds `"role": "ambience"` (-32 LUFS) and set their level
with `gain_db`; keep `sfx` for spot effects. Measure the quiet beats per section (`ffmpeg -ss a -to b ... ebur128`) after the first render.

## `vid render` overlays at the film's edges (ads india-scale "Team photo", 2026-11-24)
Two renderer faults, both fixed in `tools/vidkit/edit.py`: (1) full-frame still layers that start late (a flash at 23 s, an end-card scrim at
25 s) queued every decoded frame from 0 s until the picture reached them, and the OS killed ffmpeg with signal 9 and no error text; each
looped still is now read only for its own span. (2) An end card timed to end exactly at the timeline's end dropped off the last frame, because
segments round up to whole frames and the film runs a frame or two longer; layers ending within two frames of the end now run to the real end.
Check the last frame of every final (`select=eq(n\,N-1)`), not a frame 0.05 s from the end.
A music bed built bar by bar (ffmpeg `atrim` per segment, a high-pass and -6 dB on the early bars, `acrossfade` 30 ms on downbeats from
`vid beats`) gave a real build where the generated cue was flat, and moved its one break to land under a chosen beat by repeating two bars.
