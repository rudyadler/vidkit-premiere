# Lip-synced dialogue with your own recorded voice (spoken-in-shot, then synced)

Source: gen-01 (Shorty film, 2026-10-04), built by the agent as sync.py, now `vid sync`. Verified on one
dialogue close-up in gen-01 and on all 9 dialogue shots of gen-02 (Shorty and Mom, 2026-10-04).

When: a character must say a line on camera and you already have the voice you want (ElevenLabs take,
real recording), and the video model would otherwise re-voice or ignore it.

1. Generate the shot with the line written into the prompt as the character's speech, so the model
   animates the mouth to those words. Its own voice will be wrong; that is fine.
2. `vid sync <clip> <your-line.mp3> --at <clip's timeline start> --clip-in <in point>` transcribes both,
   matches the words, splits your line at its pauses and places each phrase where the clip mouths it,
   with at most 6% tempo nudge. It prints timeline audio entries (role voice).
3. Mute the clip's own audio for that shot, paste the entries into the timeline, and check the result
   with `vid strip` on the mouth plus `vid ask` on the window.

Limits seen in gen-02 (nine dialogue shots): sync is approximate, because the model's mouth keeps moving
through the pauses of its own performance; keep dialogue shots short and cut away during long pauses.

4. Look at every talking shot at the times sync chose (`vid sheet clip@a-b --every 0.5`). In gen-03
   `vid plan sync` put Mom's whole line on s21's opening, where she only smiles and bends her head; her
   mouth opens 2 s later. When it misplaces a line, drop the shot from sync (`talk` off) and set
   `line_at` by hand from the sheet.

Phrases the clip never mouths are listed as `unmatched_phrases`: place those as narration or regenerate.

Limits seen in gen-02: the sync is phrase-level, so it is only as good as the model's mouth, which keeps
moving through pauses with generic open-and-shut shapes. A dialogue tag between phrases ("he said") fits
when the model leaves a pause there; in gen-02 one did (1.7 s after "I'm sad").
Compared with `recipes/audio-locked-dialogue.md` (untested), this needs no special carrier file.

gen-04 (12 talking shots, all synced with every phrase matched): the model often starts mouthing the
line 3 to 5 s into the clip. Set the take's `in` just before the speech and rerun `vid plan sync`, which
places the line relative to that in point; a narrator tag after the line ("he said") may need moving
up against it when the clip ends right after the speech. A child speaker voiced by an adult actor was
set apart from Mom by `"pitch": 2` on the speaker (applied in the mix, sync unaffected).

5. A narration tag between two synced lines ("Mom laughed", "Mom smiled") needs a gap in the clip's own
   performance. `vid plan sync` puts it just before the next mouthed phrase even when that overlaps the
   previous phrase or the previous shot (gen-05 s35, s20). Check every placed tag against its neighbours in
   `plan.sync.json`; where there is no gap, cut away for the tag (gen-05 s35x reused the unseen opening of
   the neighbouring two-shot) or hold the talk shot's first frame as its own short shot (s20a).
