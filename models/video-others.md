# Other video models, checked 2026-10-03

Prices are fal's per second; most behaviour notes here are unverified until a project confirms them.

## Wan 3.0 / Prime (Alibaba) `alibaba/wan-3.0[-prime]/{text,image,reference}-to-video`
$0.05 / $0.10 / $0.20 per s at 480p / 720p / 1080p. References: 10 images, 5 videos, 5 audio. Native
audio. Tops the Artificial Analysis text-to-video board (1157). Said to be good at long multi-shot
briefs, weaker on in-frame text and audio.

## MiniMax H3 / H3 Max `minimax/h3/...`, `minimax/h3-max/...`, `minimax/h3-max-turbo/...`
4-15 s, up to 1080p (4K on fal for H3). H3 Max adds first/middle/last frame, `/lip-sync/image-to-video`
(a still plus audio drives the performance), `/extend-video`, `/insert-video`, `/camera-controls`.
Cheap: about $0.03-0.10/s at promo prices until Oct 15. Said to be strongest for human identity and
motion, and the easier route to dialogue driven by supplied audio.
`minimax/h3-max/recast` is the tool for putting real people into an existing clip ($0.30/s at 768P, 5-30 s, one
photo per person, left to right, keeps motion, cuts and audio). a face-swap project (2026-11-07): it swapped famous faces
Kling O3 edit silently refused (Ramsay, Fieri, Attenborough, Bob Ross), held identity through cuts and close-ups, and
left unnamed bystanders alone when the prompt said so. Misses and fixes: with `enhance_realism` on it rebuilt the
background mid-clip (orange set became a warehouse at 4 s) and kept the source's dreadlocks; with it off and a prompt
that names what stays (the wall, the shirts) and the new hair, the retry held. The likeness follows the photo you give
it: a beaming gala photo of Herzog came out as a generic old man, while a frontal, neutral, well-known look of him
read as Herzog. For a real person, ask it to replace the whole person (face, hair, glasses, build, clothes from the photo)
and pin only the set: a face-only prompt ("keep their shirts") kept the source rapper's head shape, skin and build and the
person said it did not look like him. The best reference was a nano-banana-pro portrait built from 2-3 real daylight photos
(waist-up, front-on, plain background, his own clothes), which beat the same real photos used directly; a soft webcam frame
came out darker and generic. `fal-ai/wan/v2.2-14b/animate/replace` copies the reference photo's clothes onto the person and smears
props, so it is no substitute.

## Kling 4.0 edit `kling/v4/video-to-video/edit` (a face-swap project v7, 2026-11-08)
- An element takes at most 3 `reference_image_urls` besides the frontal image (fal rejects 4 before charging).
- A video element (`video_url`, 3-8 s) of a real person was rejected every time with "An element with image components does not contain a recognizable face" (a face-swap project: bed selfie head-turn, cropped, trimmed, padded, with and without a frontal image). Stills from that video as frontal plus reference images worked and lifted likeness from 0.48 to 0.55.
$0.141/s at 1080p, billed on input plus output. Best whole-person swap of a real person we have: with `elements`
(frontal photo + references per person) it kept slim builds and true skin tones that Recast lost, kept clothes across
the clip, and followed the source motion within ~60 ms. Faces land at about half the likeness of a real photo
(antelopev2 0.42/0.51), so finish with a local face pass. Returns its own audio, not the source's.

## Kling 3.0 / O3 `fal-ai/kling-video/v3/{standard,pro,4k}/...`, `fal-ai/kling-video/o3/...`
3-15 s, multi-shot prompts, elements for consistency, video edit, motion control. Pro $0.112/s silent.
`fal-ai/kling-video/ai-avatar/v2/pro` animates a still from audio (singing worked in a music-video project, but
it burned fake captions into some clips: check every take for text).
`o3/pro/video-to-video/edit` ($0.168/s) as a person swap (a face-swap project, 2026-11-07, 4 clips): with famous people in
the source or the refs (Gordon Ramsay, Guy Fieri, Attenborough) it returned the source unchanged and still billed.
Where it did swap (non-famous rappers, Khil) motion and outfits held but faces came out generic, weak to the refs,
and it recoloured a suit the prompt said to keep. Not the tool for putting a specific face on someone.

## Veo 3.1 / Gemini Omni Flash 1.1 (Google)
Veo: 4, 6 or 8 s, $0.40/s with audio on fal (Lite $0.05). Omni Flash `google/gemini-omni-flash/v1.1/...`:
3-10 s, up to 4K, references, multi-turn edit, $0.03-0.30/s. Both also on the direct Gemini API key.

## Cheap drafts
`xai/grok-imagine-video/v1.5/lite/text-to-video` and `/image-to-video` at $0.02/s 480p.
`bytedance/seedance-2.0/mini` at $0.07/s 480p. LTX 2.5 fast from $0.09/s.

## Lip sync and talking heads
On existing video: `fal-ai/sync-lipsync/v3` ($0.13/s), `veed/lipsync/v2` ($0.07/s). From a still and
audio: `minimax/h3-max/lip-sync/image-to-video`, `fal-ai/bytedance/omnihuman/v1.5`,
`fal-ai/kling-video/ai-avatar/v2/pro`. In a music-video project, sync-lipsync, LTX audio-to-video, VEED Fabric and
InfiniTalk were rejected; Kling avatar and OmniHuman were kept.

## Talking-shot bake-off (ads, 2026-11-06)
One nano-banana-2 keyframe of a 58-year-old owner on a stool, one 6 s line written into the prompt ("I get three letters a
week from buyers. I honestly can't tell which one is real."), 9:16, one take each:

| Route | Cost | Words (whisper vs script) | Read |
|---|---|---|---|
| Veo 3.1 i2v, native audio, 720p | $2.41 | exact, speech fills 0 to 6 s | best: gestures, brow and head moves, gruff voice that fits the face |
| Veo 3.1 Fast i2v, native audio | $0.90 | exact | close second, a little stiller |
| Gemini Omni Flash 1.2 i2v, native audio, 720p | $0.16 | exact, 0.9 to 4.9 s | face holds, body near still |
| OmniHuman v2, keyframe + ElevenLabs Bill | $0.63 | exact (it is the TTS) | mouth generic, voice too smooth for the face |
| Seedance 2.5 480p + `vid sync` onto Bill | $1.24 + TTS | matched both phrases, 6% tempo | softest picture (480p), voice mismatch, mouth keeps moving after "real" |

Gemini 3.1 Pro asked for absolute 1-10 scores gave every take 2-3 and called Veo's body frozen while the frames show it
gesturing: absolute "does this look AI" scores do not discriminate. Asked to rank all five in one question it ranked
Veo > Veo Fast > Omni Flash > OmniHuman > Seedance on lip sync, voice and liveliness alike, which matches the frames.
Conclusions: for a dramatised person speaking on camera, use Veo 3.1 with the line in the prompt and keep its own voice.
Its voice is invented per generation, so a person who speaks in two shots gets two voices: give each person one speaking
shot, or run both through one voice (speech-to-speech) keeping the timing. ElevenLabs stock voices read as too clean
beside a weathered face.
In production (ads v2, 2026-11-06, ledger project `v2`): `resemble-ai/chatterboxhd/speech-to-speech` converting the
second Veo talking take into the first take's voice kept timing and sync and cost $0.06. Gemini preferred it to plain
Chatterbox. Expect about one face defect in two Veo takes (s4-talk1-t1, an eye bulge mid-line) and gestures that
contradict the words (two fingers on "one Saturday"). Generate two takes of every talking shot and cut between them
on the words. Veo 3.1 Fast inserts miss physical actions with a prop (s3-scraper waved the letter and no frost
cleared); full Veo from a tight key did it. No model could stage a small prop under furniture (a letter as a bench
shim, three takes), so swap the gag for one whose action fills the frame. `vid gen` crashed pricing Veo's `"6s"` duration after download (fixed in `gen.py`).

## Veo 3.1: people asked to look into the lens (cto-skit, 2026-11-12)
A seated group asked in an image-to-video prompt ("handheld documentary shot filmed on a phone ... turn their heads to look
straight into the camera") broke in 4 of 4 takes: a cut to a selfie of the speaker (s1-t2), a stranger walking up to the lens
(s1-t1), a seated woman standing and walking into a close-up (s4-t2), and a hard cut to a new framing in a solo shot (s2-t2).
`fal-ai/veo3.1/first-last-frame-to-video` with the group's key as first frame and an edit of it with everyone already looking
into the lens as last frame, "a locked-off camera on a tripod ... the camera never moves and the shot never cuts ... exactly
three people stay seated" and a negative prompt (cut, selfie, person walking toward camera, extra person) held one shot in 2 of 2
takes ($3.20 each, 8 s 1080p with audio). The turn itself came out fidgety in one and a clean 1 s turn in the other, after a beat
where they glance at each other. Avoid "phone" and "look into the camera" in plain i2v prompts for groups; pin the end state.

## LTX-2.3 identity LoRA `fal-ai/ltx23-trainer-v2/t2v` (a face-swap project, 2026-11-12)
$0.006/step. 39 square 1024 px head-and-shoulders photos of one real person (single face, checked by eye), each with a
.txt caption that names only changeable things (glasses or not), `trigger_phrase` "<name>", rank 32, 2000 steps, resolution
medium: about 40 min on fal, $12, a 428 MB safetensors. The validation video holds one 89-frame preview per 500 steps
(labelled in the frame). InsightFace similarity of the preview face to his real photos: 0.10 at step 0, 0.62 at 500,
0.64 at 1000, 0.69 at 1500, 0.68 at 2000, against 0.48-0.55 for every zero-shot reference model (Kling 4.0 elements,
Recast, Wan). Most gain comes by step 500-1500, so 1500 steps is enough for a face. The likeness comes from the person's
own photos, so the set decides everything: phone libraries are full of ID cards, other people and children, and a
face-match filter keeps all of them; look at every crop.
ads cso-owner (2026-11-12, ledger project `w46-cso-owner`): Veo 3.1 i2v kept a 17-word line and a 19-word line inside 8 s takes
word for word (4 of 4). A notebook taken from a shirt pocket vanished mid-take in both list takes (s2-list-t1 by 7.5 s,
s2-list-t2 between 6.6 and 6.9 s): cut to an insert before the prop goes. Whisper (`vid words --local`) put the words of a
Chatterbox HD conversion up to 1.2 s early, while envelope cross-correlation showed the conversion kept the source timing
within 10 ms: time captions from the source take's words, never from the converted file's transcript.

Veo 3.1 i2v in a stand-up ad (lender-standup, 2026-11-12, 16 takes at 1080p 9:16 with native audio, $48): a prompt that says the
character "has just been heckled by a man's voice from the back" made Veo invent that man's voice as gibberish in both takes, and in
one take moved her lips to it; mute the take after her own word and lay the real line over a take whose mouth stays shut ("mouth
pressed firmly shut the whole time ... her lips never part" held in 1 of 2 silent takes). An audience asked to "turn round to look
at the back" stayed facing the camera in 2 of 2 takes; "by two seconds the backs of their heads face the camera" turned them in 1 of 2.
The same woman's voice held across six separate generations from one keyframe family (medians 169 to 217 Hz, Gemini heard one
speaker), so no speech-to-speech pass was needed. Veo added small natural audience laughs after punchlines even when told not to;
they sounded more real to Gemini than ElevenLabs laugh effects, which it called canned.

## Veo 3.1 voices across takes (ads carbon-doc, 2026-11-12)
Three talking takes of one woman from one keyframe came back as two voices: Gemini heard take 3 as a different person with a North
American accent while pitch matched within 1.2 semitones (`vid voicecheck` alone misses accent). `resemble-ai/chatterboxhd/speech-to-speech`
onto take 1 kept word timing to the hundredth of a second, so lip sync held; it added a murmur over a non-speech sip at the end, so cut the
converted audio at the last word and keep the take's own sound after it. Veo also burned in nothing and mouthed every scripted word in 6 of 6 takes.

## Veo 3.1 Fast on drawn characters (ads carbon-anim, 2026-11-13)
i2v on pencil-and-watercolour keys extended to 9:16 held the drawn style, animated faces well (head turns, blinks, push-in) and mouthed every
scripted word in 7 of 8 takes (one refused by a content checker; one added an unscripted "How?"). $1.20 per 8 s take at 720p with audio.
Its native voices lost blind pairwise tests beside a human read to Eleven v4 on these calm lines (chair 2/2, narrator 2/2, buyer 3 of 4),
so the v4 lines were laid onto Veo's mouth timing with `vid sync` (within about 0.2 s by frames). Gemini group reels of three or more
takes are position-biased (the last file won each buyer reel); only pairwise in both orders separated takes. Equalise pauses before
comparing a stitched line reel with a one-pass dialogue take: with 0.7 s gaps a v3 dialogue take won 2/2, with 0.3 s gaps v4 won 3/3.

## Veo 3.1 native voice for short on-camera lines (ads mna-musical, 2026-11-13)
Four short lines (2 to 4 s) spoken on camera by Veo i2v at 1080p with audio were judged human 4/4 against a real read (Dana's door line also 4/4 against a real interview, where v4 Matilda scored 0/4 and Sarah 2/4). Veo ad-libs: one take added "Let's go with that" after the scripted line, another said "Never heard that one before": transcribe and trim. In a wide walking shot the mouth held one smile through the line; `fal-ai/sync-lipsync/v3` on the clip with its own audio fixed it (`vid gen` priced the 2.6 s call at $8, a full minute; fal bills $0.133/s). sync-lipsync also synced sung lines from a demucs vocal stem onto mid shots, one face per shot. A keyframe composed with "acquirer's people in navy" put one of them among the crew on the mezzanine; check every key for who stands where in the story.

## Veo 3.1 refusals and audio (ads cto-thriller, 2026-11-13)
- An elevator two-shot failed 6 times on long cinematic prompts ("did not generate the expected output", once "content checker"), on three different keys and with audio off; the same key with a three-sentence prompt (setting, the two quoted lines, "No music") passed first time, twice. When a key keeps failing, cut the prompt down before changing the image.
- Takes invent sound the prompt did not ask for: one boardroom take carried a ticking clock and a synth drone, another a loud downpour. `fal-ai/elevenlabs/audio-isolation` ($0.10 to $0.20 a clip, minimum 4.6 s, so pad 4 s takes with `apad=whole_dur=5`) gave clean voices; isolated voices sound dry, so blend the take's own sound back about 8 dB under where it is clean.
- Chatterbox HD speech-to-speech onto another take of the same actor kept word timing within about 20 ms; it carries the source line's intonation, so a smiling line stayed 3 semitones above a calm reference on every retry (deterministic). Gemini still heard the same woman.

## Veo 3.1 i2v keys made by editing an edit drift the face (ads cso-plain, 2026-11-16)
An outcome key made with nano-banana-pro/edit from an earlier key and a new wardrobe ("a green sweater, no glasses") came back as a
different-looking man (full beard, rounder face); two critics and the floor reader all read him as another person. Remaking it with
two references (the clean office key for the person, the first outcome key for the scene) and keeping the jacket, glasses on the head
and the same mug fixed it for the critics. Keep wardrobe and props constant across shots of one dramatised person; the face alone does
not carry identity at feed size. Both sunrise takes showed real Mercedes badges once the far vans turned toward camera (after 2.6 s):
cut before that.

## Veo 3.1 i2v: an off-camera listener walks into the shot (ads deal-sourcer, 2026-11-16)
A seated woman told to "look up at someone across the desk, just off camera to the left" brought that person or another into
5 of 6 takes, Fast and full alike, even with "nobody else ever enters the frame" and a negative prompt: an over-the-shoulder
stranger (s5-buyer-t1), a hard cut with a stranger's hands (t2), a walk-through (t3), a camera tripod and crew (t4), a head at
the edge and a reframe at 3.05 s (t5). Give the eyeline without a person ("looks up, just past the lens") or plan to cover the
first seconds. Full Veo t6 was clean but ad-libbed "have it for quarries". Overhead hands on a table (Fast, 4 s): one key
edited into three more tables with nano-banana-pro held a match cut across all four; 5 of 8 takes did the scripted slide-back,
failures were no slide (s2-marble-t1), a third hand (s4-steel-t1), a glowing fruit logo appearing on a laptop late in the take
(s3-walnut-t2) and the hand keeping the folder (s1-glass-t4). Off-camera voices from these takes beat a human reference 4-0
twice and lost 0-3 once, so take two and test each.

## Kling 4.0 start/end frames for "objects arrive" sequences (ads W48 desk, 2026-11-16)
`kling/v4/image-to-video` with `start_image_url` + `end_image_url`, 3 s, 1080p, 4:5 start image (output 1292x1604, aspect follows the
start image). A chain of desk states (each nano-banana-pro key an edit of the one before) gave one seamless locked overhead "take":
every segment ends on the next one's start key, so joins are invisible. 9 of 11 segments were kept first time: hands (no faces) had five
fingers and natural wrists, each entered, set its object exactly where the end key had it, and left. Defects: a coffee cup slid in from
the frame edge with no hand for ~0.25 s (t1, t3); "the hand is visible before the cup is ... the cup never moves on its own" fixed it (t2).
A sweep "from the bottom edge" by the seated person brought the top of her head into frame for ~1 s in one of two takes. Frames 0-1 of a
start=end "alive" clip flashed a lit phone screen before settling. One 15 s take through the same 7 keys (5 `middle_image_urls`) was
worse: the sweep took about one frame, 2 s of idle desk, the cup came from the wrong edge. Measure enter/land/exit per segment by frame
difference to the end key and retime in the edit; never play below 1.0x (vid render repeats frames, a visible hitch in fast motion).

## Veo 3.1 on a non-human "performance" and split off-screen voices (ads carbon-credit "The Witness", 2026-11-17)
A tree in a witness box asked to shake its crown "no" like a head: Veo 3.1 Fast i2v (4 s, 1080p) gave a still tree with a rustle, while full Veo 3.1 from the same key gave one clear left-right swing with the roots and box held still (v4-shake-b). Seedance 2.5 720p did swing it but smeared the leaves into green blur mid-swing. For a deliberate physical gag by a non-human, pay for full Veo. An off-screen two-sentence line in one Veo take ("Exhibit A. Your vintage.") came out in two voices, the woman for the first sentence and a man for the second; a 4 s full Veo take of the speaker from her own key ("Your vintage." only) matched her earlier take 5/5 in Gemini's comparison and was laid in as audio. Veo also stuttered a two-second off-screen bailiff line ("The court ca- calls"), too tight to splice; an Eleven v4 read with a short echo for the room replaced it. In `vid render`, an overlay with any `fade` fades out over the film's last frames even when its `dur` runs past the end, and so did `fade_out` on the timeline: an end card carrying the AI label must use `"fade": 0` and no closing fade, or the floor fails the label on the last frames.

## Veo 3.1 native audio carries off-camera voices; one character's voice drifts across shots (ads family-office "Voicemail", 2026-11-17)
- Off-camera speech in 4 of 7 talking takes, though every prompt said "no other voices": a listener's "Mm-hmm" twice inside a 6 s monologue
  (s2-1 at 1.64 and 4.20 s), the person across the table answering right after her line ("Well, we def-", s3-1 at 2.18 s; "Long week...", s3-5),
  another "Mm-hmm" after it (s3-3 at 2.56 s). Local whisper.cpp heard none of them and stretched the last word to the clip end; Scribe
  (`vid words` without `--local`) listed each with its time. Run Scribe on every Veo talking take, then mute the gaps or cut before them.
- The same woman from the same face across two scenes came back 3.2 semitones higher in the second (s3-1 vs s2-1; `vid voicecheck`
  flags it, and Gemini heard "a different, younger actor" in the full cut though it had matched the takes heard alone). Three retakes with
  the voice written into the prompt ("a low, warm, slightly husky alto voice, a woman in her late fifties, unhurried and dry") gave one Gemini
  rated the same speaker (4/5). An asetrate shift of 2-2.6 semitones closed the pitch gap but Gemini heard the processing.

## Veo 3.1 Fast night skylines, a match-cut payoff, and frame-edge labels (ads mnc-expand "Voice memo, Budapest", 2026-11-17)
- A night office key with the Chain Bridge and Buda Castle in the windows grew modern towers on the skyline from 2 s in one of two i2v takes (v1-a). Adding "the view through the windows stays exactly as it is ... no tall buildings" and a negative prompt naming "skyscrapers, tall towers, modern high-rise buildings" held the skyline in 2 of 2 (v1-c/d), but "holding her phone flat below her chin, recording a voice note" still went to the ear in 2 of 4 takes even with "phone held to ear" in the negative. Shoot a voice memo from the side (k4) where the phone reads as held out.
- A wide "office full on Monday" edit of an approved key drifted her face into a younger woman and the room into stock cheering (v5-a/b, both rejected by the critic). Editing the close window key into the same framing in daylight with a coffee (k5-match-1) kept her face and gave a match cut that carries the result better than the crowd did (v5-d). For an outcome shot of a character, edit the closest approved key of that character, not a wide.
- Chatterbox HD speech-to-speech pulls a short line toward the reference's register: a 225 Hz read converted against a reference that opens on a falling line came out at 180 Hz (-4.6 st) twice; the same read against a higher take of the same voice landed at 200 Hz (-2.8 st), and `"pitch": 1.5` on the track closed the rest. Measure every converted line with `vid voicecheck` against the reference, not the first conversion you made.
- Gemini cannot judge voice naturalness here: pairwise "which sounds more human" split 2-2 on every pair (position bias), and an absolute 1-10 rating gave every synthetic take 6 and a real human recording 5.
- Two ways the AI label went missing from a frame the floor checks: an overlay `fade` of 0.001 s still starts at alpha 0, so frame 0 had no type at all (now treated as no fade in `vidkit/edit.py`); and a 15 s cut rendered to 361 frames while the type layer was rendered to exactly 15.0 s, so the last frame was bare footage. Render the type layer a little past the cut's length and grab frame 0 and the last frame of every file before the floor.

## Crowds of photoreal people: Veo refuses, Kling fills (ads india-scale "Team photo", 2026-11-24)
- Veo 3.1 (Fast and full, with and without audio, short and long prompts) refused one shot nine times with `model_moderated` and no reason: four different keys of 30 to 60 engineers on amphitheatre steps, including the June key it had animated an hour earlier. Plates of the same set with 3, 14 and 60 people passed at other times. Treat crowded photoreal keys as flaky on Veo and have a second route ready.
- `kling/v4/image-to-video` with `start_image_url` and `end_image_url` (two nano-banana edits of one locked plate, fewer and more people) passed every time ($0.79 per 5 s at 1080p) and made the best shot of the film: a time-lapse rush of new people streaming down the steps into the rows, with motion blur. Use it whenever a frame has to fill up or empty out. Expect ghosted, smeared figures mid-rush; Gemini calls them defects, and they read as a time-lapse.
- Veo invents a voice per take: four takes of one photographer came back as four men (Gemini heard one as American, one as much younger). Chatterbox HD onto the best take matched the voice but added a stutter, an onset click and a metallic ring. One 8 s Veo take with all four short lines in the prompt, with a pause after each, gave one consistent, natural voice for $1.20; cut it per line and lay it over shots where the speaker's mouth is not seen.
- A Veo freeze frame of 100 cheering people had waxy faces and fused fingers; the nano-banana still that take was animated from reads as a real team photo. For a held photo, freeze on the key, not on the video.

## Veo 3.1 Fast: a voiced line on a closed mouth; per-line checks after conversion (ads mnc-expand-2 "The robots will", 2026-11-24)
- One of two i2v takes of a short dry line ("The robots will.", v2-side-a) carried the line cleanly in its audio while her lips stayed sealed in a smile; the other take (v2-side-b) moved her lips. Scribe cannot tell them apart. Check every on-camera line with mouth crops at about 8 fps before choosing the take.
- Chatterbox HD conversions onto one reference take landed within 0.6 st of each other, but one converted list line that transcribed right as a whole file read "40 engineers long link week" once cut on its own, and was garbled again under the mix. Transcribe each line as cut, and the finished mix, not the conversion file.
- A light hall reverb on the converted lines (aecho 43/71/109 ms at 0.10/0.07/0.045) kept every word for Scribe and answered Gemini's "dry studio voice in a factory".
- `elevenlabs/music/v2.5` asked for "tense", "ticking clock", "pulsing synth" came back as trailer cues with risers and an impact hit (2 of 2). "A single fingerpicked nylon-string guitar ... soft low cello" came back as what Gemini called real players (score-3a); piano prompts read as stock VSTs.

## Veo 3.1 Fast: refusals on a group key, gestures, and take audio as voice (ads film-fin-2 "Two halves", 2026-11-24)
- A 9:16 meeting key with three people (two in the foreground from behind, one across the table) was refused three times with `no_media_generated`, long and short prompts, two seeds. A closer over-the-shoulder key with one face and one shoulder passed first time (m2-january).
- A talking take prompted "counts on her fingers" raised one finger with the back of the hand to camera, which reads as a middle finger. "Her hands stay resting in her lap; no hand gestures" plus "hand gestures, raised finger" in the negative prompt gave a clean take.
- Chatterbox HD converting five Veo takes to one reference take kept word timing within 20 ms, and Gemini heard one speaker. `vid voicecheck` reported +9.8 and -13 semitones on two clean takes (octave errors); listen before rejecting.
- A take's own audio laid as `role: voice` gets normalised as speech, so a silent stretch before the line (footsteps, street) comes up to voice loudness and can bury another speaker. Start the track at the first word.

## Veo 3.1 talking takes in a parked car (ads W50 one-yes, 2026-12-01)
- A key with the driver's hand on the wheel made Veo drive off in 2 of 2 takes, and close-ups with a soft background drifted as if
  driving in 4 of 4. "The car is parked at the kerb with the engine off and never moves; the building ... behind her stays exactly where
  it is, nothing passes" plus "driving, moving car, moving background, passing cars" in the negative held still in 8 of 8 later takes.
- Full Veo 3.1 gave far livelier reads than Fast from the same key (gestures, real laughs) and won pairwise against a scripted human
  read (3-0, 2-0); against an unscripted podcast clip every take lost. Its voice still varies per generation: a Gemini reel grouped
  3 of 4 takes as one speaker and heard 2 D takes as another woman; one more take matched. Chatterbox HD self-conversion and the
  ElevenLabs voice changer both made it worse.
- An over-the-shoulder insert turned the woman's face into someone else when she turned toward camera at 4.3 s: cut before a turn.
