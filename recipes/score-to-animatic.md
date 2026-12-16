# One through-composed score, cut to the animatic's clock

Source: gen-04 (Shorty, 2026-10-05); gen-06 (score2-1, cut to the synced layout); gen-08 (score-1). A 292 s ElevenLabs score in one call, with the cue list written
from the animatic's scene times; the finished cut kept every scene within about a second of its cue
without any music editing.

When: a narrated film whose length is fixed by the voice, where the music should change with the
story (sad at the water hole, a lullaby at bedtime, joy at the reunion).

1. Lay out the cut with the real voice and read the scene start times from `Plan.layout()`. If the
   film has talking shots, choose their takes and run `vid plan sync` first: on-screen speech runs
   slower than the TTS line, and in gen-06 that moved later cues 4.4 s from the animatic, forcing a
   re-score. Write the cue list from those times BY CODE (format each start as m:ss in the script);
   gen-06's first score had hand-converted times (100 s written as 1:40 and so on through the middle)
   and missed the night, dawn and montage cues by 7-12 s.
2. Write the score prompt as a cue list on those times (0-29 s playful, 29-53 s wistful, ...) and
   generate two takes of the whole length. Judge them by their short-term loudness every few seconds
   against the cue list (`vid beats`, or ffmpeg `ebur128`): the hushes should dip, a montage should
   build, the ending should settle. Gemini says every take hits every cue (gen-06, gen-08), so do not
   choose with `vid ask`. In gen-08 the curve decided at once: take 1 fell to -23 LUFS at the lullaby and
   decayed to -32 at the end, take 2 sat at -15 through both and ended flat at -20.
3. When takes replace keyframes, give them an in point and no out: `vid plan` keeps every shot at its
   animatic length, slows a too-short clip (not below 0.75), lengthens a talking shot to its synced
   speech and never slows one. For talking shots, move the in point to just before the speech, and
   move a narrator tag that no longer fits ("he said") to the start of the next shot.

Why it matters: in the same project, the unadjusted takes made the cut 12 s longer and the score ended
before the last shot.

4. When retakes after scoring change shot lengths, give the time back where it was lost instead of re-scoring: lengthen a
   neighbouring wordless shot (it plays slower, not below 0.75) or move a take's in point, then print every cue's start from
   `Plan.layout()` beside the cue list in the score job (gen-07: two retakes shortened the cut by 3.4 s; holding Mom's
   wordless close-up 2.6 s longer and moving one in point put all 21 cues back on their second, at no cost).
