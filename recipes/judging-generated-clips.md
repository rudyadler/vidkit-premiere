# Judging a generated clip before keeping it

Sources: a music-video project defects found late (2026-09), gen-02 Shorty (2026-10), open source harness survey
(SeeCut, video-use).

1. `vid shots <clip> --sheet`: did the model add cuts you did not ask for, or flash frames? A cut in a
   clip's first or last frames shows as a shot marked `"flash": true` at the start or end. Set in and out points
   outside it: in gen-02 a 2-frame cut at the end of s21 put a one-frame flash into the final render.
2. `vid sheet <clip> --n 20`: count the characters, check anatomy and proportions, look for burned-in
   text or fake captions, garbled lettering, watermarks, duplicated subjects.
3. `vid crop` on faces, hands, eyes and any text, from source pixels.
4. `vid strip --at <t> --diff` where motion looks wrong: morphing, popping, jitter, frozen sections.
5. `vid ask <clip> -q "..."`: motion quality, whether sound matches action, whether it follows the
   prompt. Then verify what it flags with strips before acting.
6. Check it against its neighbours in story order, not only alone: the size of a character who changes
   over the story, the state of props, time of day (see `consistent-cast.md`).
7. Compare against the alternative take (`vid compare`); pick between them rather than scoring alone.
8. Rate it: `vid ledger rate <name> keep|reject --why "..."`.

Generated sound gets the same treatment: transcribe every effects or music track (`vid words`); any
words mean invented vocals (gen-02, video-to-sound-effects).

## Rescue a take by moving its sound (ads deal-sourcer, 2026-11-16)
A take whose voice is right but whose first seconds are broken (a stranger walks through, a reframe) can still be used: play
its audio from the start over the shot before it, which the line then reads as coming from off screen, and start its picture
after the defect, keeping one continuous audio track across the cut. An off-camera line can also come from another take of
the same shot when its picture fails and its voice wins the human-reference test (glass picture t2, voice t4). A small
defect at the frame edge (a pair of glasses at x 0-90 of 1080) goes with a `zoom` of about 1.15 and a `focus` pushed away.
