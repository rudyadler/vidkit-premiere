# Designed sound: ambience beds per location plus spot effects at measured times

Source: gen-02 Shorty (2026-10-04), after both video-to-sound models failed (`models/finishing.md`).
Used for a whole 4:49 film: 6 location beds, 59 spot effects, about $0.70 of generation. Takes were judged by
transcript and Gemini; the finished mix has been checked as data, not yet by a person listening.

When: generated picture needs a believable world of sound and the video model's own audio is unusable.
For a film with any talking shots, start here rather than with sound-from-picture models.

1. List the locations and give each one a looping bed: ElevenLabs sound effects with `loop: true`, up to
   22 s, two takes each (dawn meadow, water hole, cosy room, night crickets). Lay one bed per run of shots
   in the same location, overlapping repeats by 0.4 s with short fades, and fade between locations.
2. Build a small library of spot effects at 0.7-2 s (hoof thump, nibble, munch, leaves, bed creak, quilt
   rustle), two takes each. Give each prompt a duration; untimed "foley for an action" came back silent.
3. Audit every take before choosing: transcribe it (`vid words`) for invented voices, then compare the
   two takes of each sound with `vid ask` against its intent.
4. Place spot effects at times measured from the picture. For jumps, `vid landings clip --box x0,x1,y0,y1`
   finds landings from the body colour's centre of mass inside a box around the character; keep an orange sun
   and orange or pink sky out of the box (both fooled earlier versions). It matched frame strips to about 0.1 s
   on gen-05 s16, s39 and gen-06 s21; check one landing per clip with `vid strip --at <t>`. Gemini's
   timestamps on slowed copies are not reliable enough for this. Most ambience and effects prompts transcribe
   as "[silence]": measure their level too (`ffmpeg -af volumedetect`); in gen-05 two room-tone beds sat at -60
   to -73 dB and had to be regenerated with "clearly audible" sources (birdsong outside, crickets) named in
   the prompt.
5. Keep the levels gentle and per-role: ambience at the -32 LUFS role standard plus a few dB, spot effects
   well under the voice, and check the mix as data with `vid audio <film> --marks <cuts>`.

Keep the plan as data so the sound follows any re-timing of the edit: in `vid plan`, ambience beds are
`beds` with `"role": "ambience", "loop": true` over a run of shots, and spot effects are a shot's `sfx`
at clip times (gen-06 `make_plan.py`: AMB_RUNS and SFX tables, 19 beds and 30 effects).
Gemini as a judge of effect takes picks take 1 of nearly every pair; it still caught both wet "munch"
takes, and a third prompt ("cartoon-style gentle chomp chomp chomp: three soft crisp crunchy bites") fixed it.
