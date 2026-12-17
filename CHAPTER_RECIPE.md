# Chapter editing recipe

Build an editable first pass that the editor can shorten by ripple-deleting shots in Premiere. Include a range of favorites and a separate set of complete sound bites to audition. Keep earlier exports intact.

## Assembly targets

| Section | Editorial rule |
| --- | --- |
| Main picture | Aim for 2 minutes 15 seconds, within 2 minutes to 2 minutes 30 seconds. The final chapter target is about 90 seconds. |
| Selection | Aim for the strongest 25–30% of unique sources. Count the assembly separately from the auditions. Favor meaningful coverage and natural timing if the amount of footage varies widely. |
| Order | Keep capture order across videos and photos. Use family members’ expressions, gestures and reactions to carry the story between locations. |
| Verses and quiet passages | Start on the bar. Give a video roughly 2–3 seconds, typically 4 beats. Let an exceptional action resolve over 6–8 beats. |
| Chorus and drops | Start each new group on the downbeat. Cut within it on one or two beats, roughly 0.5–1 second. Return to longer holds when the music relaxes. |
| Stills | Use a single sharp photo for a repeated pose. Keep 3–5 distinct frames of a jump, laugh, turn or other unfolding action. Play them in order at roughly 0.25–0.5 seconds each on beat subdivisions. |
| Separator | Leave 15 seconds empty on every track. The MP4 may end before this gap. |
| Natural Audio Candidates | Append 6–10 named, linked video and original audio excerpts, each 5–20 seconds long. No score under the auditions. |

## Prepare the material

1. Save each chapter under its own project directory. For a recut, reuse the inventory, library database, proxies, signals and song grid. Preserve the original cut and source files.
2. For new footage use `bin/vid ingest`, then `bin/vid lib add` and `bin/vid lib scan --lib NAME --steps proxy,signals`. Use local signals and direct viewing and listening. Leave cloud logging off.
3. Merge by capture instant using timezone offsets. Check clock differences, export dates, filenames and inferred Live Photo pairs. Keep one representation per moment. Record warnings and leave uncertain placements out.
4. Review each scene in context. Look for anticipation, payoff, interactions between family members and details unique to each chapter. Compare similar frames at the final crop for focus, open eyes and expression. Reject accidental shots, private material, and repeats. Use the inventory ID plus source in and out times to make each choice traceable.

## Cut the score and picture together

Run `bin/vid beats` once per song. Listen through verse entrances, chorus drops and possible endings. Check the estimated downbeat phase against the actual accents. Mark the correct first beat and count bars from there. Save the phase for that song only. Choose a musical resolution inside the assembly window, then trim and fade the score before the next pickup. Keep the song at its recorded speed.

Plan one row per bar, with a single hero shot or a group of shorter cuts. Vary the grouping so each chorus has a recognizable start and release. Compute each boundary from the absolute beat time, round it once at 24000/1001 fps and subtract adjacent frame positions to obtain shot lengths. A burst can share half a bar with a longer reaction. Do not snap the finished bar plan a second time.

## Premiere audio for Essential Sound

Trim the song to the assembly end. Set a short fade-in and a phrase-length fade-out in seconds on the music cue. Export with `--chapter-audio` to keep linked production sound and set static clip levels on both stereo channels. This mode supersedes timeline gain and ducking settings.

| Premiere track | Contents | Level |
| --- | --- | --- |
| A1 | Ambience, wind, background chatter and other non-dialogue audio | −18 dB |
| A2 | Clear speech, laughter and all auditions | 0 dB |
| A3 | Song up to the gap | Unity with opening and closing fades only |

Use cached sound labels and loudness within each trim. Listen to the edits, especially quiet voices, crowd noise and voices over music. Set `"audio_role": "dialogue"` or `"audio_role": "ambient"` on individual video entries to correct misclassifications. Keep the source audio enabled. The first 15-second gap marks the start of the audition section and forces all following clips onto A2. Verify no music or ducking keyframes extend into the gap or tail.

In Premiere, assign the A2 clips to Dialogue and A3 to Music in Essential Sound. Generate ducking against Dialogue after picture edits, leaving A1 out of the trigger selection. The XML leaves ducking unapplied.

## Runner-up photos

Subtract every selected source from the deduplicated still inventory. Review the remaining photos for expression, focus, variety and meaningful moments missed by the assembly. Exclude near-identical poses, including duplicates of selected frames. Choose one strong alternate per moment and order by capture time. Save the chosen original paths in a shell array named `photos`, then run

```sh
bin/vid sheet --filenames-below --cols 4 --per-sheet "${#photos[@]}" --out "$OUT/runner_up_photos.jpg" "${photos[@]}"
```

Check the single sheet for upright images, readable full filenames with extensions under each thumbnail and zero overlap with the edit. Save it alongside each chapter’s XML and preview.

## Auditions and handoff

Listen to complete exchanges around the local speech and laughter hits. Rank by clarity, personality and payoff. Include the question when needed, start before the first syllable and hold through the last laugh. Keep the original synchronized picture and sound together. Use only static level adjustments. A moment already used briefly in the montage can reappear here in full.

1. Compile the main selects with `bin/vid selects`. Run `bin/vid editcheck` on the **assembly alone**. Review every flagged cut, near-duplicate, dark shot and abrupt music ending. Check quick photo bursts and the quietest dialogue by eye and ear.
2. Append the ranked auditions to a copy of the timeline JSON. Set `"gap_before": 15` on the first audition and a descriptive `"marker"` on each audition. These are XML export fields. If the preview includes auditions, insert the same gap explicitly. At 23.976 fps it is 360 frames.
3. Export with `bin/vid export-xml edit.json --chapter-audio --reference "$REF" --out "$XML"` using a full Premiere reference export. Keep the tested 1920×1080 progressive square-pixel sequence, original media paths, stereo links, separate score, encoded dimensions and orientation correction. Center and scale every source to fill after rotation. Keep Basic Motion scale and position static. Replace bad crops rather than adding movement.
4. Render a 1080p MP4 of the assembly, optionally including the separator and auditions. Check every cut, title-free static framing, the score fade, audio peaks, speech boundaries and final frames. Run `bin/vid verify` and inspect any intentional black interval separately. Verify all source URLs, linked trims, marker positions, assembly order, music end and matching frame counts.
5. Save runner_up_photos.jpg and versioned XML and MP4 files in the chapter output folder. Report the assembly duration and source count separately from the gap and audition tail. Identify any uncertain dates and the first audition time.

Save the bar plan, selected time windows, downbeat offset and song endpoint in each chapter’s local project directory.
