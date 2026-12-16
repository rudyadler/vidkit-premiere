# Gemini as eyes and ears, checked 2026-10-05

Used by `vid ask`, `vid describe`, `vid scan --describe`, `vid find`. Reached through fal's OpenRouter
router (`openrouter/router/{video,vision,audio}`), billed to fal at token prices. The direct Gemini
key is free tier (20 requests a day per model) and useless for this.

- Models: `google/gemini-3.8-flash` (default, fast, cheap), `google/gemini-3.1-pro-preview` (deeper).
  Reasoning is mandatory on the router for these.
- One kind of media per question (videos, or images, or one audio file). Several videos in one call
  are fine for comparisons. Several separate audio files in one ask were sometimes heard as one continuous
  piece (gen-02); ask about each separately, or use the labelled reel `vid ask` builds.
- It samples video at about 1 fps. To judge fine motion, `vid ask --fps 4` sends a slowed copy of a
  short window so it sees four frames per source second (the copy has no sound). Ask about sound with
  a normal-speed window. Its timestamps on a slowed copy come back sometimes in copy seconds and
  sometimes in source seconds (gen-02), so never time sound from them; measure motion from pixels instead
  (`recipes/designed-sound.md`).
- Strong at: describing what happens, spotting visible defects, reading on-screen text (it caught a
  typo baked into an illustration), judging whether sound matches picture, comparing two takes.
- Weak at: precise sync (it scored a correct lip sync and one shifted 400 ms the same, a music-video project), and
  it can invent detail: it described "animated ripples" on a still image during a crossfade test.
  Treat every claim as a lead and confirm it with `vid strip` / `vid crop` before acting.
- Blind spots found in gen-01: it ranked a clip first that rebuilt its whole scene by 3 s; it said
  "no glitches" on dialogue takes whose speaker had changed identity, and only heard the change once a
  reference line sat in the same reel (`vid ask ref.mp3 take1.mp3 take2.mp3` builds one); it reported
  "no foley" when effects were merely 30 dB too quiet. About half its per-clip defect flags were false
  (a correct one-hoof balance read as "three legs"). `vid scan --describe` now attaches a proof strip
  to every flag: open it before acting.
- In gen-02 its whole-film critique of a preview was useful: its "doubled audio under the dialogue" was a true
  lead with the wrong cause (the effects track held invented vocals), and its "static tableau with look-alike
  giraffes" led to a good retake. Its "legs warp" on a one-hoof balance was false again.
- It names the musical key of a cue reliably enough to pick a bridging cue between two others (gen-03:
  asking for the key of the neighbours and of each candidate gave clean transitions).
- Comparing two whole films, its verdicts are noisy: it said "both films use the same audio track" about
  films with different voices and music, and its margin flipped with the order. Line the films up page by
  page and judge with your own eyes too.
- Ask it to compare versions rather than to score one on an absolute scale.
- gen-04: it called talking mouths "closed" or "not moving" on three shots whose stills show clear
  speech (s17, s25, s44); it found two of three jump landings and put one a second late; `vid ask` with
  two takes in one call mixed up which take was which. It was useful as a judge of isolated sound
  effects: a labelled reel of eight effects got sensible, specific verdicts (wet chewing, a purring
  "gallop") that picked every take kept.
- gen-06: as a whole-film critic on a half-size preview it was useful (it found the ghosting of long cross-dissolves
  and a growth sequence that ran backwards), but it said "the score stays one mood" about a score whose measured
  energy built and fell on cue. As a judge of music takes it says every cue lands on time, for every take. gen-08 again: it
  called two score takes "functionally identical" and perfect in every section, while their loudness curves
  differed by up to 12 LU at the hushes. One `vid ask` with two full-length 7 MB mp3s returned a 400 from the
  router; the same question on 48 kbps mono copies went through.
- gen-07 whole-film critique (Gemini 3.1 Pro, half-size preview): of 10 flags, 3 were real and worth a retake (a hug
  whose neck looped, a close-up with an off-model calf, and a continuity break it described wrongly as a "snake-like"
  neck); 5 were false on full-size frames (calves "melting", legs "severed", a jump "sliding", a mouth "shut" while it
  spoke, a gallop "glitching"). Its sound-only questions on two windows were all useful: missing water sounds where
  giraffes stand in a pond, landings too heavy for a small calf. Ask about sound separately from picture.
- Times: asked for plain seconds, Flash writes times past one minute as joined-up digits (1:24.5 comes back
  as 124.5), which pushed moments past the end of clips and once broke the JSON (2026-10-17 research,
 . Ask for "M:SS.s" strings and convert them (`vid describe` does), or burn a
  clock into the video and have it read times off the clock (`vid lib` does): 8 of 8 moments checked
  against frames landed within about 1 s, with no drift over 12.5 minutes.
- Cost through the fal router depends only on duration (about 91 input tokens per second with audio);
  resolution and frame rate make no difference. Flash logs footage for $0.006-0.009 per minute, Flash-Lite
  for about half that and is usable; Pro was not better at logging at 3x the price.
- In logs it overstates emotion (a small smile becomes "enormous"), person ids are not stable between runs,
  and a clip's highlight score moves by up to 2 points between runs: use scores to shortlist, then compare.
- family film (2026-10-17): in five two-take music A/Bs it picked take 1 four times; the `vid beats` energy curves agreed
  each time, but swap the order on a rerun before trusting a close call.
- Pairwise video judging is position-biased past usefulness (family-film run lib-02 vs lib-01, 3.1 Pro, two 7-minute
  films and two 60 s reels): with the order swapped it picked the same slot both times in 2 of 2 pieces, each time
  with a confident "clear" margin and reasons that contradict the other order (it praised the reel with blurred
  bars for "properly" cropping). Never act on one order; treat a slot-consistent pair as no verdict, and prefer
  separate rubric scores plus measurements.

## Position bias on audio (ads events-perfume, 2026-11-13)
Asked which of two voice takes sounds more human, Gemini 3.1 Pro picked whichever played last in 4 of 4 reads on two of four lines, and in a 10-clip blind reel it called a real human recording synthetic in one run and human in the reversed run. Only a result that holds in both orders means anything; a same-speaker question across a whisper and plain speech also flipped with order.

Music beds too (ads deal-sourcer, 2026-11-16): asked which of two cues fits a brief, it chose whichever played first in both orders with confident, contradictory reasons. Compare cues by measured energy per section (`vid beats`) instead.

## Anchoring and position bias on sound (ads cto-thriller, 2026-11-13)
- Describing the intended sound design in the question makes it report the intention, not the file: told "the score must stop at 5.4 s", it said the ticking played on under the next lines twice, while a 7 s excerpt and each stem asked alone had no ticking at all. Ask what is heard, never what should be heard; confirm a claim on the excerpt or stem alone.
- Pairwise voice tests (, both orders, two repeats) were pure position bias on 3 of 5 pairs: the second clip won every ask. Only a 4-0 or 3-1 result across orders is a verdict.
- On a 1 s clip it called a 143 Hz man "a woman"; on the 2 s clip and in a same-speaker pair it heard a man. Judge gender and identity on clips of 2 s or more, with a pitch measurement (`vid voicecheck`).
