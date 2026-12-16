# Seedance 2.5 (ByteDance), checked 2026-10-05

Endpoints on fal: `bytedance/seedance-2.5/text-to-video`, `/image-to-video`, `/reference-to-video`
(also `/us/...` hosted in the US), `bytedance/seedance-2.5/draft/complete` to finish a draft at 1080p.

## Inputs and limits (fal docs)
- 4-30 s per generation, 480p / 720p / 1080p, 24 fps, aspect 21:9 to 9:16. "720p" 16:9 returns 1284x716,
  and an N-second request returns N x 24 + 1 frames.
- Reference mode: up to 30 images, 10 videos (mp4/mov, 1.8-30.2 s each, 24-60 fps), 10 audio (mp3/wav,
  1.8-30.2 s), 50 files total. Refer to them in the prompt as `@Image1`, `@Video1`, `@Audio1`.
- Generates its own sound by default (`generate_audio`); this does not change the price. Its sound is
  rarely usable as-is: in gen-01 only 8 of 44 clips had clean foley; the rest carried music, cartoon
  effects or stray voices. Plan to replace it, or keep only what you have listened to.
- `draft`: a 480p preview returns a `draft_id` that can be finished at 1080p within 7 days.
- Price is by tokens: (w x h x (input video s + output s) x 24) / 1024 at $0.0214 per 1k tokens, which
  is about $0.22/s at 480p, $0.47/s at 720p, $1.16/s at 1080p. Video inputs count toward the cost.
  Ledger check, gen-02: 47 clips at 720p, 340 s requested, $158 ($0.47/s).

## Behaviour
- Rejects photorealistic human face references (`content_policy_violation`), including the US
  endpoint (a music-video project, 2026-09). Illustrated references of a character, with the prompt asking for the
  live-action look, passed.
- Holds a face and style better within one generation than across several, so a block of several
  shots inside one 8-15 s generation is often more consistent than separate clips. When you ask for
  cuts at given times, they land near but not on them (asked 4 s and 8 s, got 3.875 s and 8.25 s,
  unverified): find the real cuts with `vid shots` before splitting.
- With a plain audio reference it tends to re-perform the words in its own delivery. A practitioner
  trick holds dialogue closer: see `recipes/audio-locked-dialogue.md`. Lip sync to supplied audio
  still drifts, and the model invents or ignores audio in roughly 15-20% of takes (unverified).
- Slows athletic action, and the word "fast" makes it worse; give each action a deadline instead
  (unverified, practitioner series by @CrimsonCompassX).
- A reference image of the end state produces a static result: show the start, describe the change.
- Text in frame renders well compared with other models, but small text does not survive upscaling.
- Dialogue written into the prompt is performed with clean, transcribable word timing: 9 of 9 dialogue shots
  in gen-02 mouthed exactly the scripted words. That makes the most reliable lip sync we have (see
  `recipes/dialogue-sync.md`). Mouths keep moving a little through pauses, and the shapes read as generic
  open-and-shut rather than phonetic.
- Holds a painted picture-book style from approved keyframes: 43 shots in gen-01 and 44 in gen-02 (gouache,
  720p image-to-video) stayed on style. Wan 3.0 was cheaper and Gemini ranked it first in a gen-01 bake-off,
  but by 3 s it rebuilt the scene (new clouds, a new tree) and Gemini missed that.
- gen-05 (52 clips, 720p, image-to-video, painted style): no unwanted cuts or flash frames at all, and every
  clip was usable. Defects seen: a calf's body "pops" for two frames mid-spin (s26 at 3.65 s; trimmed), and
  jump landings snap down in about 3 frames rather than falling (s16), which reads as cartoon timing.
- Start and end frames (`end_image_url`) on an empty landscape with "time-lapse of many days" gave day/night
  cycles and seasons, including a bare winter tree the prompt never asked for (s28b). Say "evergreen, the leaves
  never fall" if a bare tree would read wrongly.
- Sometimes cuts to a new composition in a clip's first or last frames: 3 of 47 gen-02 clips. Ledger
  `s05` and `s43-v1` showed the keyframe for 2-6 frames, then cut. `s21` cut to an unrelated close-up in its
  last 2 frames, and one of them reached the first final render as a flash. `vid shots` reports both as a
  `"flash"` shot at the start or end. Trim past it if the rest is good, or regenerate with "hold the wide view of the first
  frame for the whole shot; the camera never cuts or moves closer".
- An odd pose in the keyframe gets worse in motion: Mom's neck folded around her child (book page 4)
  became a full snake-like loop (`s12-v1`). Repaint the keyframe in a natural pose first.
- A body partly hidden, or too big for its surroundings, reads as detached parts. Every film of the Shorty
  book (gen-01 to gen-06) rendered its "legs past the end of the bed, neck out from under the blanket" reveal
  with legs or a neck that seem attached to nothing, and the judge flagged it 10 times across 6 films: the model
  draws what shows without the hidden body joining it. Stage such a moment so the connection is visible (a wide
  where the whole body shows, the blanket thin or pulled back), or in short cutaways that each keep one joint in
  frame (hooves poking past the footboard with the knees in view), and buy takes for it.
- Anatomy is its weakest point with long-limbed animal characters. In gen-01 and gen-02 the defects a
  viewer notices clustered in shots where necks or legs bend, touch or cross (a mother bending down to a
  calf, a hug, a nuzzle, a jump with landing), and where several look-alike characters act together; a
  single character standing, walking or making a face rarely broke. Plan those risky shots deliberately:
  frame them tighter (faces, not tangled bodies), keep them short, and buy two or three takes to pick
  from (`"takes": 3` in `vid plan`). A whole film at one take per shot cost about $135 at 720p, so extra
  takes on the ten riskiest shots fit the budget.

- Screen direction is not reliable: it sometimes swaps which side of frame each character is on
  relative to the keyframe (gen-03 s34, s36). Check left/right across every cut of a conversation and
  mirror a shot with `"hflip": true` on its take (timeline field `hflip`) rather than regenerating.
- A character description that names a default expression overrides an emotional beat in the motion
  prompt (see recipes/consistent-cast.md).
- What is wrong in the keyframe stays wrong in the clip (gen-04, Shorty): a key with a moon beside
  the sun gave two moons (s27), a key with a big old tree gave the wrong tree (s42), an off-style key
  gave an off-style shot (s49), a key frozen mid-jump gave a calf hanging in the air for 6 s (s22). Judge
  keys at film scale beside their neighbours before buying clips. Rebuilding a rejected shot's key as an
  edit of an approved neighbouring key ("keep everything, change only the pose") fixed continuity every
  time (s42 from s43, s49 from s48, s29 from s28, s22 from s20).
- Words are taken literally on bodies: "stretches up, stretches higher" grew a calf's short neck to
  adult length and kept it there (s29 v2, rejected). Without the word, and with "his neck and legs stay
  exactly as short as in the first frame", both retakes held (s29-t1, s29-t2).
- Jumps float about 1 s at the top and come in more repeats than asked (s21: five for three). "Lands
  lightly within one second" gave a clean hop (s49).
- Spoken lines often start 3 to 5 s into a clip (s11, s24, s37), after a reaction; set the take's in
  point just before the speech rather than lengthening the shot.
- A pose described only by what to do drifts to a bigger one: "lifts one hoof and balances" from a correct
  three-legged key gave a calf rearing on both hind legs (gen-08 `s31` v2). Adding what must not happen ("keeps three
  hooves planted the whole time ... never rears up and never lifts both front legs") gave the right pose in 2 of 2
  (`s31-t1`, `s31-t2`).
- A call can hang without ever answering: gen-08 retake1's `s19` sat 94 min while its eight batch-mates took 3.5-6.5 min.
  `vid gen` now gives up after 30 min and records a failure; rerun the batch to resume.
- First-pass rate: gen-04 rejected 6 of 56 clips (11%); gen-06 rejected 11 of 63 (17%), all fixed by one retake each
  (s01 s03 s04 s06 s12 s20 s23 s25 s43 s50 s54), about 12 more kept with trims or crops.
- Necks grow whenever a short-necked character reaches, stretches or jumps (gen-06 s17, s20, s25, and s04, s06 from a
  key that was already slightly long). Ending the motion prompt with "His neck stays exactly as short as in the first
  frame and never stretches or grows" plus a locked camera ("the camera holds the same framing; no push-in") held on
  every retake (s01, s03, s04, s06, s20). A push-in toward a short-necked calf makes his neck read long by the end.
- Stray body parts enter close-ups: a disembodied tail tuft drifting into frame in 6 of 60 gen-06 clips (s12, s15, s27,
  s39, s46, s47), plus one "tiger" tail (s50). "Only Mom's head and neck are in frame; no tail or other body parts
  enter the frame" fixed s12; otherwise set the in point past it or crop it off with the take's `vf`.
- Other gen-06 one-offs: a body turned see-through as a quilt dissolved onto it (s23, fixed by "tugs the quilt up with
  his mouth; it slides up from the foot of the bed; his body stays solid"); a pale bulge swelling out of a chest under
  a quilt (s43); three small calves fused into one body (s54, fixed by "stand calmly ... each calf separate").
- Talking characters speak slower than the TTS line: 8 of 12 gen-06 talk shots needed 1-2 s more than the animatic
  gave the line (s11 10.2 s for an 8.8 s slot, s27 10.4 for 8.4). `vid plan` now lengthens a talking shot to its synced
  speech, so build the score after syncing, not from the animatic.

## Prompting (fal's guide, plus practitioner notes)
Order that works: format and duration, the role of each reference, starting state, a timecoded
beat list, camera (one move with a reason per beat, lens in mm), continuity facts that must survive
cuts, audio, ending state, constraints (no extra cuts, no slow motion, no on-screen text unless
wanted). Give each reference exactly one job ("@Image2 controls only her face, build and wardrobe").
Background plates should show the set empty of people. Eight references at most is a sane ceiling.
- gen-07 (73 clips, 720p, painted style): 13 of 59 shots needed a retake, all fixed by one each. A motion line about
  arrival with the character already in the key ("Shorty walks up and stands among his friends") added a fifth giraffe who
  walked in and tangled with him (s50); "exactly four giraffes, already standing in place as in the first frame; nobody
  enters or leaves" held. A prop with no instruction grew during the shot (the sapling in s53 doubled while the sun rose);
  "the little tree stays exactly the same size and shape the whole time" held. Neck and leg growth on a short calf
  reaching for a leaf came back once more (s24) despite HOLD; starting the key already at the leaf ("his lips just closing
  on the lowest leaf") removed the reach and held. Stray tail tips in a close-up (s29) were cropped with the take's `vf`.
- A clip was refused once as `content_policy_violation` with cause "copyright" on a plain Mom-and-calf hug prompt (s14-t2);
  the same job passed on rerun.
- Continuity across a sequence of shots is not the model's job: the wake-up wide (s42) showed grown Shorty's neck already
  up out of the quilt, two shots before the narration's "his neck popped out". Plan each state (head under or over the
  quilt) per shot and check the keys in order (recipes/consistent-cast.md).
- Abstract brand backgrounds (an ad project, 2026-10-30, text-to-video 9:16): "warm cream paper" came back tan and
  saturated at 480p (test-paper); "bright, high-key, near-white warm off-white (like #FAF8F3), very low saturation, soft
  pale warm-grey shadows" held the site's cream in 4 of 4 clips at 720p 14 s ($6.49 each). Naming one accent line in
  a hex colour ("one thin deep cobalt blue line (#2F4FB8)") put exactly one such line in every clip. "No people, no
  text, no letters, no numbers, no logos" plus "a single continuous shot with no cuts": no text, faces or cuts in 5 of 5.
- Ads round 1 (2026-11-04, Brief A provocation-3): a 480p 9:16 image-to-video plate from a nano-banana-2 keyframe followed a three-part timed motion prompt (0 to 3.5 s hold, 3.5 to 5.5 s tilt down, 5.5 to 8 s a second hand seats a new filter) in one shot with no cuts, $1.65 for 8 s. Defects: the glove briefly loses its grip on the frame near 3.0 s, and a glove cuff grew text-like marks at 7 s (below OCR size; seen only by eye). Gemini judged the footage as real with no AI tells.
- Talking-shot bake-off (ads, 2026-11-06): a photoreal face keyframe passed image-to-video this time (480p, no policy refusal). Line written in plus `vid sync` onto an ElevenLabs voice ranked last of five routes against Veo 3.1's native voice; see `models/video-others.md`.
- Drawn people are refused too (ads carbon-anim, 2026-11-13): every pencil-and-watercolour keyframe with a person or even a hand in it
  failed `content_policy_violation` "likenesses of real people" (`partner_validation_failed`), 5 of 5. Object and landscape keys in the same
  style all passed and animated well (a kiln pouring char into a drawn bar, rock dust filling a column, a page riffle, a toy tractor
  driving off a page). A hand-free key with "the pencil lifts itself" got a self-drawing pencil. Put people through Veo 3.1.
