# ElevenLabs, checked 2026-10-05

The direct account (Creator tier) has used its monthly characters until 2026-10-10 and cannot go
over, so call ElevenLabs through fal, which bills to fal credit. `vid voices --search <words>` (free,
direct API) lists voices and their preview URLs.

| Job | fal endpoint | Price |
|---|---|---|
| Speech, Eleven v4 | `elevenlabs/tts/eleven-v4` (`-turbo` for speed) | $0.08 per 1k characters |
| Dialogue, several voices | `fal-ai/elevenlabs/text-to-dialogue/eleven-v3` | see `vid gen info` |
| Music | `elevenlabs/music/v2.5` | $0.60 per minute, rounded up per call |
| Sound effects | `fal-ai/elevenlabs/sound-effects/v2` | $0.002 per s |
| Transcript with word times | `fal-ai/elevenlabs/speech-to-text/scribe-v2` (`vid words`) | $0.008 per min |
| Word times for known text | `fal-ai/elevenlabs/forced-alignment` (`vid align`) | $0.22 per hour, rounded up |

## Eleven v4 (released 2026-09-28)
- Inline audio tags shape delivery: `[whispering]`, `[excited]`, `[laughs]`, and so on. No SSML, no speed slider.
- fal arguments: `text`, `voice` (a name such as "Rachel"; voice ids may also work), `stability`
  (lower is more expressive), `similarity_boost`, `seed`, `timestamps` (character timings), `output_format`.
- Audio tags can change who the speaker sounds like, not only how they deliver: in gen-01 a
  `[playfully]` tag moved the narrator George from 126 Hz to 260 Hz, a different person. Check every
  take against a reference line of the same character with `vid voicecheck` (more than about 3
  semitones off sounds like someone else) and confirm by ear-proxy with `vid ask ref.mp3 take.mp3`.
- The same holds within one character across emotions (gen-03, Shorty film): Jessica measured
  214 Hz neutral, about 160 Hz on `[sadly]` and 360-430 Hz on `[excited]` (s08b-1, s09a-1); Sarah as Mom
  sat near 195 Hz on `[softly]` and 245-263 Hz on `[warmly]` (m04c-2, m06a-2). A fresh critic heard
  both as two different actors. Give each character one base tag and keep emotional variety inside it
  (`[softly]` retakes m04c-3, m04d-5, m06a-5 landed within 1 semitone); judge the CHOSEN takes, not
  just the batch.
- Breathy or sad delivery fools the pitch tracker into an octave error: 75-80 Hz readings for a woman's
  voice (s03c-1, s06a-2) are about 155-160 Hz. Treat any reading below about 110 Hz for a female voice
  as halved.
- A +3 semitone `asetrate` shift (formants move too) makes a woman's voice read as a child on quiet
  lines, but goes chipmunk on excited lines; Gemini preferred the unshifted takes in an A/B (gen-03).
  If a child voice needs the shift, keep its excited lines calm, or leave the shift off where the
  character is meant to sound older.
- Quote marks in narration change the reading: George read `saying "please" and "thank you."` as "Please,
  please and thank you" in 7 of 7 takes (gen-05 p07g-1..7), dropping "saying"; without the quote marks it read
  correctly first time (p07g-8). Leave quote marks out of narrator text and check every take with `vid words`.
- Short tags ("he said.", "The end.") read 80-115 Hz on George against his 140 Hz norm; that is falling
  end-of-sentence pitch, not a different voice (Gemini heard all as the same narrator, gen-05).
- No premade child voice; designed voices (MiniMax voice design) sounded synthetic in gen-01. A young
  woman's voice acting young (Lily) read as a child well enough.
- George (British) says "Mum" for "Mom" in some lines and not others (gen-06 p08g both takes "Mum", p04a "Mom");
  spelling it "Mahm" gave an American "Mom" (p08g-r4). Check every line with the word by ear-proxy (`vid ask`).
- Matilda as Mom with `[softly]` on every line stays one actress, but it whispers: a "laughing with delight" line
  came out tearful (p09b-1/2). `[softly] [laughs]` kept her voice and added a real chuckle (p09b-r3); `[happily]`
  and an untagged "!" read as a different speaker. A child voice (Jessica) on excited lines rose 7-15 semitones
  over its sad lines (p08f, p09a); higher stability did not hold it down; a `vid ask` reel with two reference lines
  first judged the excited takes still the same child.
- In an earlier project, an expressive voice reading stage cues sounded acted; a conversational voice
  reading plainly sounded better. Audition two or three voices on the same line before committing.

- family-film run lib-10 (2026-10-19): 19 takes from prompts that start "Solo fingerpicked nylon-string acoustic guitar, ...
  One instrument only." and end "comes to rest on a final held chord that rings out" were all solo guitar with a
  resolved ending (nd-*, y-*, reel-*); Gemini ranked twins 7.5-9.5. A 4-chunk composition plan with empty text and
  negative_styles (vocals, drums, piano, strings, pads) again placed its sections where asked (reel-1).

## Sound effects
- Soft foley prompts come back too quiet or wrong in kind (gen-04): "one soft light hop landing" peaked
  at -15 dBFS and was inaudible under narration and score; "galloping hooves" came back as a purring
  rumble; "nibbling a leaf" came back wet. Name the texture and rhythm you need ("clear rhythmic
  four-beat clip-clop", "dry, crunchy, not wet"), make two takes, and audition them as one labelled
  reel with `vid ask` before placing them (fx-gallop2-1, fx-munch-2, fx-land-1 kept).

## Music (music_v2 / v2.5)
- Billed per started minute: a 190 s cue costs 4 minutes ($2.40), a 60 s cue 2 ($1.20; 60.0 s rounds up). Ask for
  just under a minute boundary (family film, 2026-10-17: 16 cues, $30).
- Asked-for lengths are honoured to the second. Most cues end with a resolved chord 0.5-3 s before the file end, but
  not all: in lib-05 three of eleven (naA-1 and naA-2 at 40 s, naB-2 at 50 s, prompts with no ending wording) were
  still at full level in their last second and stopped dead in the film. Prompts that asked for it ("comes to rest
  on a final held chord", naC-1/2, ndC-1/2) always decayed. Ask for the ending, then check the last seconds of
  `vid beats` energy; if it is still loud, end the cue with `out` and `fade_out` at its last phrase. Fit cues to
  sections by removing whole phrases from the middle rather than starting late.
- A cue fades out on its own about 2-4 s before its file ends (gen-05: m4, m8). `vid plan check` now measures
  where the music falls silent, not the file length, and flags a bed that will go quiet before its span ends.
- Keeps tempo but ignores requested section lengths (a product teaser, 2026-09): plan cuts on the beat
  grid you measure (`vid beats`), not on the durations you asked for.
- `force_instrumental: true` for beds under narration.
- Negative instructions in the prompt are not reliable: "no whistling, no claps" still produced whistling and claps
  (family film nf-open-1); "no drums" still produced shaker and brush kit after 40 s. Name the instruments you want and
  audition takes in one `vid ask` reel; a playful prompt drifts to stock cafe/ukulele sounds more than a lullaby prompt.
- A 4:49 cue-list score (gen-06 score2-1) landed its 17 cues where asked. Gemini reports every cue "within a second"
  for any take, including one written with wrong times (score-1), so it cannot pick between takes: compare the mean
  energy of each cue window from `vid beats` (hush quieter, montage building, ending settling) instead.
- `seed` is rejected unless you pass a `composition_plan` (all 18 first calls failed on it in gen-02). With a
  plain prompt two calls already differ, so take two and compare.

- `composition_plan` on fal is `{"chunks": [{"text", "duration_ms", "positive_styles", "negative_styles"}]}` (not ElevenLabs'
  `sections`). Each chunk's `text` is sung as lyrics: chunks named "Lift" and "Tender ending" came back with a voice singing
  those words in both takes (family-film reel, reel-1/2, found by `vid ask` and confirmed by `vid words`). Leave `text` empty for
  instrumentals (reelB-1/2 clean). Section lengths were roughly kept (tender coda at 46 s of 60, final chord 54 s).
- Generate each cue at the length of its span (`music_length_ms`). Lengthening a slow, through-composed cue by
  repeating a phrase downbeat to downbeat failed (family-film novdec nd-A1, 170 s -> 196 s): the beat tracker reported double
  tempo, the splice landed mid-bar, and Gemini heard the hitch in the guitar pattern. The rhythm envelopes 26.7 s apart
  correlated at only 0.21, so no splice point would have been clean.

- family-film run lib-06 (2026-10-17): "fingerpicked nylon-string guitar" prompts came back organic in 5 of 6 takes (ndA-1/2,
  naA-2, naB-1; naA-1 drifted to pizzicato bounce); every take that added "felt piano", "music box" or "strings" grew
  cinematic pads or wordless vocals (ndB-1/2, naB-2). A 4-chunk `composition_plan` with empty `text` and a `seed`
  (reel-1) placed its sections where asked (tender 0-14, playful 14-38, swell 38-44, final chord 52.5 of 59 s); its
  twin (reel-2) went stomp-and-clap. naA-2's first 12 s sit 7 dB under its body: measure the opening with `vid beats`.

## Sound effects (sound-effects/v2)
- `loop: true` makes seamless ambience beds up to 22 s; one per location worked well (gen-02). Spot effects
  (hoof thump, munch, bed creak, leaves) are good at 0.7-2 s. Short "foley for an action" prompts without a
  duration came back nearly silent.

## Scribe (speech-to-text)
- Tags any sound it cannot name "[outro jingle]", so that tag alone is not evidence of music. Words in an
  effects or music track are, so transcribing every effects track is the fastest check for invented vocals.
- gen-07 cast: Bill (old, warm, American) ranked first of four narrators by Gemini for bedtime; Sarah as Mom with
  `[softly]`; Laura as young Shorty with `"pitch": 2.5` in the mix (judged closest to a child among Jessica, Laura, Lily);
  grown Shorty is the same Laura unshifted and untagged (300-330 Hz). `[excited]` put Laura at 350-415 Hz, 9-10 semitones
  over the young line, and stability 0.85 brought one take down to 301 Hz; pitch-shifting her down 3-4 semitones sounded
  processed. A labelled reel judged the unshifted take "the same character a few years older".
- Sound effects, gen-07: 12 of 48 first takes came back near silent (mean -45 to -58 dB: trot, landing, quilt, hoofsteps,
  bed creak, room tone). Opening the prompt with "Close-up, clearly audible:" fixed 5 of 6 on the retake (quilt failed
  twice and was dropped). Measure every take with volumedetect before listening.

- family-film run lib-07 (2026-10-17), 23 takes: "fingerpicked nylon-string guitar" stayed organic in 19; the failures were a
  "solo, hushed" prompt that still grew drums, shaker and claps (naMar-1), a take whose body sat at a third of its
  sibling's energy (naApr-2, mean 0.03 against 0.10: measure every take with `vid beats` before auditioning) and one
  final chord cut off (ndB-1). The same 4-chunk `composition_plan` gave three different results by seed: seed 11 hit
  every section time (reel-1), seed 23 grew synth pads (reel-2), seed 47 entered its second section 13 s late
  (reel-3). Generate three seeds of a plan and keep the one Gemini times correctly.

## Sung lyrics (ads cso-mv, 2026-11-12)
- `music/v2.5` with lyrics in `composition_plan` chunks sings every word in the section it is given (6 of 6 takes, perfect lyric fidelity) and lands sections on time, which makes it easy to cut picture to. But as a song it is weak: a Nashville-A&R ear judge (Gemini 3.1 Pro) scored 6 country takes 1 to 4 of 10 on hook and production. The faults were the same every take: pedal steel named in every chunk never appeared, the chorus stayed talk-sung with no melodic lift, and the vocal had a metallic sheen. Use it for instrumental beds and timed placeholders, not for a song that has to carry an ad. Chunks must be at least 3000 ms.

## Eleven v4 repeats its text (ads mna-musical, 2026-11-13)
- 9 of 10 narrator takes on fal read the whole line and then started it again ("...people who fit. Integrating an acquisition? We're Acme. Tell us"); Scribe shows it, local whisper hides it as a hallucination. Always transcribe with `vid words` (Scribe) and cut each take at its last word.
- Passing the human-read check: a non-speech tag first (`[exhales]` or `[sighs]`, `[clears throat]`) then `[plainly, warmly, close to the mic]` at stability 0.45 to 0.6 (Chris, Bill) was judged human 4/4 against a real read recording; plain directed reads without it lost 0/4.
- The reference decides the verdict. Against a spontaneous interview every scripted line loses (Gemini picks the fillers and hesitations), v4 and Veo alike; against a real person reading a script (film-trailer/vcheck/ref-narr.wav) good takes pass. Judge scripted lines against a scripted human read.

## Whispered narration (ads events-perfume, 2026-11-13)
- `[whispering]` holds only for the first phrase of a multi-sentence take, then drifts into normal speech (6 of 6 auditions, four voices). Generate each whispered line as its own short take.
- For a perfume-ad hush, Lily with `[breathy] [slowly] [seductive]` beat `[whispering]` on Charlotte, Lily and Aria (Gemini reels). Gemini still called every v4 take synthetic beside a human whisper, but it also called a real human recording synthetic in one of two blind runs: it cannot classify one clip. Judge pairwise in both orders (lines A and C: the last-played take won every read).
- A Veo 3.1 Fast i2v take with audio over a product keyframe ($1.20 for 8 s) gives an off-camera narrator line with clean word timing; prompt "the room is completely silent apart from her voice" or it adds crowd noise or music. Gemini judged it the same British woman as Lily's plain read in both orders.

## cto-thriller (2026-11-13)
- On fal, `voice: "Bella"` fails with "Voice not found"; her voice id (hpp4J3VqNfWAUOO0d1Us) works.
- A leading performance tag on a short line ("[exhales, relieved, half to himself] They asked it word for word.") made Chris and Will say the line twice in 2 of 3 voices. Check every take's transcript.

## Realism against a real recording (ads sponsor-doc, 2026-11-13)
Pairwise blind test: each line beside 5 s of a real unscripted interview, both orders, twice, asking Gemini which is more likely AI.
A real-vs-real control split 2:2 (chance), so the test discriminates. Every calm, scripted interview line was picked as the AI one
4 of 4: Eleven v4 (Charlotte, Sarah, Lily, Matilda, Alice), Eleven v3, VibeVoice 7B (in a two-speaker interview context), xAI TTS,
and Veo 3.1 native on-camera voices, including takes with written-in disfluencies. A band-limited PA call and lapel "come on / go"
lines also failed. A lone shouted "That's us!" passed 2 of 4 as a bare stem but failed 3 of 4 once mixed. What shipped: her lines as
on-screen pull-quotes over silent Veo reaction takes ("her lips stay closed", Veo Fast without audio; the first ~0.8 s still mouthed
words, so trim it), and sound carried by effects, crowd and score. The lead judged the voiceless cut better.

## Eleven v4 repeats phrases on short or tagged lines (ads lender-oner, 2026-11-13)
- A short line split by a mid-line tag (`Bank loved it. [beat] Credit committee said no.`) came back with "Bank loved it" said two to four
  times in 3 of 4 takes; an ellipsis plus mid-line tags at stability 0.3 repeated a clause in 7 of 8 narrator takes. The same words with
  one leading tag and no `[beat]`/`...` were clean in 4 of 4 (ray1-wyman-3..6). Check every take with `vid words` before judging it.
- Judged pairwise in both orders against a real recording with the same processing on both (room reverb or phone band plus room noise),
  the calm narrator lost in every voice tried (v4 Evan, Holden, Manny; Veo native): 0 of 2 to 0 of 6. A tired, rueful character line held
  up better (1 of 3). Judge stems, not the full mix: Gemini heard a phone-filtered voice as "studio clean" inside the mix while the same
  stem alone read as a phone.

## Mariachi beds and isolated voices (ads serenata, 2026-11-16)
- Mariachi instrumentals: 4 ElevenLabs v2.5 takes, 2 MiniMax Music 2.6, 2 Cassette all read synthetic to Gemini 3.1 Pro (Cassette's sounded reversed). ElevenLabs band-1 still beat Veo 3.1's own diegetic band in a pairwise realism test, both orders. Takes start after about 1 s of silence: measure the first downbeat with `vid beats` before placing.
- `audio-isolation` on a Veo voice leaves it dry; adding a short synthetic room (0.45 s RT, 8 ms predelay, 22% wet via afir, w47-lender-oner/tools/fx.py ir) beat the dry isolated line 4-0 pairwise.
- A sound-effects prompt for a band stopping dead ("a live trumpet note that suddenly stops with a sputtering squawk") gave a real-sounding choke; Gemini then heard a hard music cut as a deliberate gag instead of an editing glitch.

## fal quirks (ads W48 desk, 2026-11-16)
- `elevenlabs/music/v2.5` refuses `force_instrumental` together with `composition_plan` (value_error); empty chunk `text` and a
  "vocals" negative style gave clean instrumentals (3 of 3).
- fal's v4 voices do not include every name `vid voices` lists ("Voice not found: Bella").
- A composition-plan bed for an ad that cuts on its downbeats fell to -50 to -60 dB between its 2-bar phrases, so the middle of the ad
  sounded empty (a critic measured -25 dBFS body vs -16 end card). `acompressor=threshold=-40dB:ratio=6:attack=10:release=250:makeup=14dB`
  held it within about 5 dB; Gemini heard no pumping.
