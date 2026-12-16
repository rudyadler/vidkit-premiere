# Editing craft

How good editors choose material, place cuts, build structure and rhythm, and handle music and sound,
written for an agent about to cut a library of real footage into a finished piece. Read it before the
first assembly and again before calling a cut finished. The principles come from editors' own writing
and interviews; numbers are cited where a source gives them, and marked as house starting points
where they are our own.

Two facts shape everything below. You cannot watch the cut play, so every judgment about motion,
timing and sound has to be turned into something you can see or measure (`vid strip`, `vid shots`,
`vid beats`, `vid words`, `vid audio`) or asked of Gemini (`vid ask`) and then checked. And the
viewer experiences the piece in time, once, at full speed, so a cut that looks right as a list of
clips can still feel wrong.

## What the cut is for

Walter Murch ranks what a cut should serve, with weights he admits are only half serious (In the
Blink of an Eye, 1995): emotion 51%, story 23%, rhythm 10%, eye-trace 7%, two-dimensional screen
plane 5%, three-dimensional space 4%. The ranking is the lesson. When a cut cannot satisfy
everything, give up the items at the bottom first. A cut that is true to the emotion of the moment
and moves the story forward survives a continuity mismatch; a cut that is perfectly matched and
emotionally dead does not. For home footage this matters more than in drama, because there is
no script: the emotion in the material is the story.

Edward Dmytryk's rules (On Film Editing, 1984) say the same from the other end. Never make a cut
without a positive reason: the next shot must improve on the one you are in (better information,
better emotion, better size). A shot does not need cutting just because it feels long, and arbitrary
limits like "no shot over four seconds" are a bad reason to cut. Substance comes first, form second.

Murch also describes the cut as a blink: a shot presents an idea and the cut punctuates it, so a
good cut falls where the viewer's attention has finished with one thought and is ready for the next.
He notes that a dialogue scene in an American film runs about 6 cuts a minute (about 10 s average)
and an action sequence about 25 (about 2.4 s). The rate follows how fast the ideas arrive.

## 1. Select

**Selection is most of the job.** Features shoot around 20 minutes for every minute used; Apocalypse
Now was 95:1, 236 hours down to 2 h 27 min (LRB on Murch). Reality TV culls 190 hours for a one-hour
episode (Post Magazine, 2002), and a 2.5-minute backstory on The Voice comes from 7 to 10 hours of
footage. A family library is closer to reality TV than to a feature: most of it is ambient, repeated
or empty, and the edit keeps a few percent. Expect to discard almost everything, and say so in the
plan rather than trying to "use the footage".

**Watch everything once, log it, then choose.** Reality and documentary teams log every clip
(what happens, who, what is said, the best moments) before anyone builds a story, and build from
selects reels, not from the raw library. Do the same: `vid scan --describe` and `vid describe` per
clip, then a selects list with in and out times and a one-line reason for each. Choose from the log;
go back to the frames for the finalists.

**What makes a moment.** A moment is something that changes: a face before and after, an attempt
and its result, a question and its answer, a reveal, a laugh that builds. Reality editors say the
show hinges on moments and the right one carries more than any amount of coverage. Rank candidates
by:
- a visible change of emotion (the peak of a laugh, the instant a child gets it, a reaction to a
  surprise), which beats a pretty but static shot;
- a payoff that has a setup available (the first wobbly step, then the run across the room);
- a reaction you can pair with its cause (the gift, then the face);
- specificity: something that could only have happened to these people at this age or place;
- technical usability as a filter, not a ranking: focus on the face at the peak, no thumb over the
  lens at the moment that matters. Families forgive shaky footage of a real moment far more than
  a sharp shot of nothing.

**Kill near-duplicates.** Home libraries are full of the same scene shot five times (bursts, retakes,
two phones). Keep the strongest one and use a second only when it adds a new angle or a new beat.
Wedding editors give a usable test: if you can remove a clip and the story still works, remove it
(roughcut.com guide, which suggests 8 to 15 soundbites for a 7-minute film, not 30).

**Long moment or fragment.** Hold a moment as a long take when its value is in the unfolding: a
conversation, a child's full attempt and the reaction after, an exchange where timing is the joke.
Cutting it into pieces destroys the thing that makes it good. Use fragments when the value is in
the image or the action itself and many such images together make a point (a day at the beach,
a season of growth). Most good compilations alternate between the two: a run of fragments, then a
held moment with its sound up, then fragments again.

**Kill darlings.** Documentary editors describe the hardest part as dropping material you love that
does not serve the piece (Susan Korda: the ability to surrender preconceived preferences). For the
agent the trap is different but related: a clip that described well or cost money to find is not
therefore worth keeping.

## 2. Cut points

**Cut into motion, out of motion that has done its work.** Dmytryk: cut on action whenever possible,
because the movement carries the eye across the cut and hides it. Eye-tracking research confirms
it: viewers miss about a quarter of continuity cuts, rising to a third when the cut coincides with
a sudden onset of motion (Smith & Henderson, Journal of Eye Movement Research, 2008). For exits,
Dmytryk cuts when the subject's eyes leave the frame and starts the next shot 3 to 5 frames before
they re-enter. Do not linger on an empty frame after an exit unless the emptiness is the point.

**Do not cut mid-gesture unless the next shot completes it.** A cut in the middle of a reach, a
turn of the head or a sentence feels like a mistake when the next shot is unrelated. Either let the
gesture finish, or cut to a shot that continues it (a match on action, or the thing being reached
for). Check with `vid strip` around the out point: the last frames should show the gesture resolved
or clearly continuing into the next shot.

**Reactions: cut after the peak, before it goes dead.** The value of a reaction is the change in
the face. Enter just before it starts so the viewer sees it arrive; leave after it peaks and begins
to settle, before the person notices the camera or looks away. A laugh is worth holding through its
first fall, since the second rise is often the best part. As a house starting point, a strong
reaction usually wants 1.5 to 4 s, a held emotional beat 4 to 8 s; let the face decide.

**Cut on the look.** When someone looks at something off screen, the cut to what they see is the
most natural cut there is (eye-trace, and the logic of the Kuleshov effect). Cut a few frames after
the eyes settle on it, not at the start of the head turn.

**Speech.** Never cut through a word; cut in the gaps `vid words` gives you. Leave the breath before
a line and a beat after it when the line matters. A sentence that ends on an upward pitch feels
unfinished; one that falls feels like an ending.

**When unsure, cut long.** Dmytryk's advice from the film days still holds as a habit: a cut that is
a little long can be trimmed once you see the sequence, while a cut too short loses its moment.
Keep handles (house default 0.5 to 1 s either side in the plan) so transitions, J and L cuts and
retiming do not need a trip back to the library.

**Every shot should begin and end on continuing life.** Dmytryk: scenes should begin and end with
continuing action. Avoid starting on the frame where the camera is still settling, or ending on the
frame where the phone is lowered. Trim those off every clip by default; `vid strip --diff` shows
camera settle and lower as a burst of whole-frame motion.

## 3. Structure

**Chronology is raw material, not structure.** Strict chronological order is the default of a
slideshow. Wedding editors warn against it and weave instead (dvinfo, PremiumBeat); the leaked
MrBeast production memo calls its alternative "crazy progression", covering days of story in the
first minutes instead of following a linear timeline. For a period of a child's life, time is the
spine (they grow, the seasons turn), but within each chapter group by idea, place, person or
feeling, and order for contrast and build rather than by timestamp.

**Shape.** Every form below has the same underlying shape: an opening that makes a promise, a
middle that varies and builds, a peak, and a release. Trailers make it explicit: cold open, act one
(world and people), act two (escalation), act three (climax montage), then a short button after the
title (Derek Lieu; Film Editing Pro). Wedding films often use five acts and two songs, a gentler
first half and a livelier second. A family half-year recap can borrow the same arc: an opener, a
few chapters that each have a small peak, a biggest moment late, a quiet close.

**Openers.** The first 5 to 15 seconds decide whether the piece is watched. Open on something
specific and alive: a laugh, a line of speech, a striking image with its own sound. Wedding editors
often open on a line from the vows or a toast; trailers open cold on a scene. The MrBeast memo
measured that a third of its viewers (21 of 60 million in one video) left in the first minute and
treats that minute as the most important of the video. A title card over black as the first thing
seen is almost always the weakest opening.

**Closers.** End on a resolved image and resolved music. The strongest family endings tend to be
small and specific (a child falling asleep, a look to camera, a line said to the parent filming)
rather than another montage peak. Let the final shot hold longer than any other; let the music
finish, not fade, if the track has an ending. Social pieces are the exception: the MrBeast memo
says endings should be abrupt and unsignalled, to protect retention.

**Chapters.** Longer pieces need units the viewer can feel: a change of song, a change of place or
season, a title, a held quiet moment between sections. Give each chapter its own small arc and a
different texture from its neighbours. In a 10-minute family film, three to six chapters is a
reasonable house range; one per month of a half-year recap is the obvious, and sometimes right,
division.

**Callbacks and payoffs.** Plant early, pay off late: the first attempt at something early, the
success late; the same place visited at the start and end of the period; a sound or line heard
early and returned to. These are what make a compilation feel authored. Look for them in the log
deliberately, because they are spread across months of footage and never sit next to each other.

**Variety and contrast.** Monotony is the main enemy of compilations. Alternate size (wide, close),
energy (busy, still), sound (music up, natural sound up), light (outdoor, indoor, night), subject
(each child, each parent, groups), and length (fragments, held moments). Two adjacent shots should
almost always differ in at least two of these. Pearlman (Cutting Rhythms) describes this in terms of
cycles of tension and release; a piece that only builds, or only coasts, flattens out.

**Length follows material.** Make the piece as long as its strong moments justify and no longer.
Murch's rule of thumb that a feature's natural limit is about 145 minutes is the film version; for
our forms, a 10-minute family film needs perhaps 40 to 80 real moments plus connective fragments. If
the strong material runs out at 7 minutes, the film is 7 minutes. Padding a target length with weak
clips is the most common way a good compilation becomes a long one.

**Build a whole rough cut early.** Assemble the full structure fast and rough first (Art of the Cut
editors: "fast and rough to start"), then refine. Pacing and structure problems only show at full
length.

## 4. Rhythm

Karen Pearlman (Cutting Rhythms, 2009/2016) breaks editing rhythm into three tools: timing (which
frame to cut on), pacing (the rate of cuts and of movement over a stretch), and trajectory phrasing
(shaping the flow of energy and movement across shots, so a movement in one shot carries into the
next). She also distinguishes physical rhythm (movement), emotional rhythm (feeling) and event
rhythm (what happens). A cut sequence works when all three are shaped, not only the cut rate.

**Vary shot length.** Equal-length shots are the signature of a slideshow. Cutting, DeLong and
Nothelfer (Psychological Science, 2010) found that shot lengths in modern films vary in long
correlated swells, runs of shorter shots then runs of longer ones (a 1/f pattern), and that this
comes from variation, not from faster average pacing. Build in runs: accelerate into a peak, then
release into a long held shot. A useful house check: shot-length coefficient of variation well above
0.5, and no stretch of five or more consecutive shots within 20% of the same length unless they are
deliberately locked to a musical pattern.

**Pace by how much the shot has to say.** A shot is ready to cut when the viewer has taken it in.
Wide, busy or new shots need longer; a close shot of a known face or a repeated action can be very
short. Average shot length in features fell from 8 to 11 s in the 1930s to around 4 to 5 s by the
2000s (Cutting et al.; Bordwell's "intensified continuity"), with action far shorter. Home footage
usually wants longer shots than film for its held moments, because it is less composed and the
viewer has to find the face.

**Breathing room.** After a peak, give the viewer time to feel it: a held shot, a moment of natural
sound, sometimes silence. Documentary editors talk about leaving breaths so the audience can absorb
(Art of the Cut on Cover-Up). A piece with no low points also has no high points.

## 5. Music

**Choose music for the arc, then edit picture to it.** Trailer and music-video editors often start
from the music because it sets mood, pace and structure (Derek Lieu). For a family film, choose
tracks per chapter for feeling and tempo first. Lyrics compete with speech and with the viewer's
own thoughts; instrumental or sparse-vocal tracks leave more room for natural sound. Avoid a single
track looped for a long piece, and avoid songs whose lyrics mean something else.

**Cut to the music's structure, not every beat.** In 548 official music videos (arXiv 2108.00970),
mean shot length was 4.76 s; the dominant shot duration matched the beat level in about two thirds
of videos and the bar level in about a fifth, while matching four-bar patterns almost never
happened. The editors interviewed there say cuts must follow the music's rhythm without always
landing on beats, that off-beat cuts create surprise and mark emotional climaxes, and that editors
often cut slightly ahead of a downbeat (anticipation). In practice:
- align big changes (new chapter, new place, energy shift) to phrase and section boundaries, which
  `vid beats` downbeats and energy give you;
- within a phrase, cut on beats or half-bars where the action allows, and let some cuts fall on
  movement instead;
- cut on every beat only for short bursts at the energy peak;
- let a held moment run across beats; the music keeps time while the picture rests.
Cutting a few frames before the beat often feels more on the beat than cutting exactly on it,
because the eye registers the new shot slightly late (an editor's rule of thumb; test it with
`vid strip` on both sides).

**Edit the music to length on its own structure.** Shorten or extend a track by removing or
repeating whole phrases (usually 4 or 8 bars), cutting from one downbeat to the matching downbeat of
another phrase, with a short crossfade (about 0.2 to 0.5 s; BMI, Film Editing Pro). Keep the track's
real ending and back-time it so the ending lands on the final shot; a fade-out of a song that has
an ending sounds like you ran out of time. Change songs at chapter boundaries, on a held shot or a
beat of natural sound, rather than crossfading two tracks under busy picture.

## 6. Sound

**Sound is half the picture.** The commonest home-video failure is a music bed laid over everything,
which erases the laughs, words and noise that make the footage specific. Let natural sound rise
through the music at moments: a laugh, a line, a splash, a child calling a name. Dip the music
(house default 12 to 20 dB under speech, with a slow release so it does not pump between words),
let the moment play, then bring the music back. Two or three such moments per chapter is a house
starting point; a story edit around speech inverts this, with music as the bed under continuous
speech.

**J and L cuts.** Let sound lead picture (J: hear the next scene before seeing it) to pull the viewer
forward, and let it trail (L: keep hearing a moment over the next shot) to carry feeling across a
cut. Both make cuts feel smooth and intentional; hard sound cuts on hard picture cuts make every
cut feel like a jump. This is where handles pay for themselves.

**Not too many streams at once.** Murch's "law of two and a half": a listener can follow about two
distinct sound streams clearly, plus a partial third. Speech plus music plus loud ambience is
already at the limit; adding effects on top turns into mush.

**Silence.** A moment of near silence before a peak, or after one, is one of the strongest tools
available, and the least used by amateurs. Use room tone or soft ambience rather than digital
silence, which sounds like a fault.

**Loudness.** Deliver online pieces around -14 LUFS integrated (YouTube's playback normalization;
check current platform targets), dialogue clear above the music, true peaks below -1 dBTP. Check
with `vid audio`, and check that natural-sound moments are not much louder or quieter than the
music around them.

## 7. Finish: transitions, speed, titles

**Cuts by default.** A straight cut is invisible; every other transition is a statement. Dissolves
say time has passed or tie two things together, and earn their place at chapter changes, time jumps
and endings. Dip to black separates sections. Wipes, spins, zooms and glitch transitions mostly
cheapen footage that is good on its own, and a piece where every cut is a transition reads as a
template. If a cut feels like it needs a transition to work, the cut point is usually wrong.

**Slow motion and speed ramps.** Slow motion intensifies a moment and stops working when it is used
everywhere (PremiumBeat and others). Use it on a segment of a clip at a real peak (the jump, the
splash, the spin into a parent's arms), rarely on more than a few shots per piece, and only on
footage shot at high frame rate; interpolated slow motion of 30 fps phone footage smears. Speed
ramps suit highlight reels and action; in a warm family film they feel like a sports promo.
Speeding up dull process (a long walk, building something) is often better than slowing anything
down; vloggers use sped-up footage and time-lapse to skip dead time (Casey Neistat analyses).

**Titles.** Few and clean, in real type (`vid card`). A name and date at the start, chapter titles
when the chapters are real divisions, and an end card. Titles should never cover a face or the
moment of a shot; place them over a held wide shot or a quiet beat. Captions for speech help social
pieces watched silently.

**Color and exposure.** Footage from many phones and years jumps in color and brightness from cut to
cut. Match neighbours enough that the jumps stop being noticed; do not apply a heavy look that makes
everything the same.

## 8. Styles

| | Family recap (5 to 15 min) | Highlight / social reel (60 to 90 s) | Trip recap (2 to 8 min) | Trailer style (60 to 150 s) | Speech-led story |
|---|---|---|---|---|---|
| Spine | time (months, seasons), chapters by theme within | energy curve, hook first | the journey (arrival, days, departure) or by place | promise, escalation, climax, button | what is said |
| Shot length (house) | wide range: 1 to 2 s fragments, 4 to 10 s held moments | 0.5 to 2 s, bursts shorter, one or two held beats | 1.5 to 4 s, longer for places | slow act one, accelerating to under 1 s at the climax | set by speech, b-roll 2 to 5 s |
| Music | several tracks, one per chapter, real endings | one track edited to length, cut tightly to it | one or two tracks, natural sound of places | music drives everything, hits and stops | bed under speech or none |
| Natural sound | rises through music often | a few punch-ins | ambience of each place | lines as beats, silence before hits | foreground |
| Ending | quiet, specific, music resolves | abrupt or on the last hit | departure or a look back | title then button | a line that lands |

Sources for the table where they exist: wedding highlight films run 4 to 6 minutes, some 7 (studio
pages, roughcut.com); trailers run up to 2:30 (Film Editing Pro), game trailers about 90 s (PC
Gamer on Derek Lieu); the trailer's third act should leave a question rather than an answer
(trailer editor in No Film School). The rest is house practice, to be revised as projects teach us.

**Family recap.** Warmth and specificity. Faces, voices, firsts, the people around the child. Hold
moments longer than any other form, let natural sound in often, and make sure every important
person appears. Chronology at the chapter level, contrast within chapters.

**Highlight reel.** Hook in the first 1 to 3 s, the best moment inside the first 10, one idea per shot,
cut to the music's accents, end before attention runs out. Vertical framing needs crop checks on
every shot (`vid crop`).

**Trip recap.** Sense of place: wides that establish, details that make it specific (food, signs,
textures, sounds), the people reacting to it. A thread of travel (transport, maps, arrivals) gives
it a spine; avoid a place-by-place catalogue of equal weight.

**Trailer style.** Sell a feeling and a question. Lines of dialogue become structure, music hits and
silences are the punctuation, the pace escalates through act three, and a short funny or surprising
button follows the title. Withhold the best payoff.

**Story edit around speech.** Build the speech first as a radio cut (the story told by sound alone,
checked with `vid words`), then cover it with picture: the speaker for the moments that need a
face, b-roll that shows what is being said. Cut speech for meaning and rhythm of the voice; music
supports and stops when the words need full weight.

## 9. Failure checklist

Run this before calling a cut finished. Most of these can be measured; measure them.

- **Chronological dump.** Edit order matches capture order almost exactly within chapters, with no
  grouping or build. Check the correlation of shot order with capture timestamp per chapter.
- **Every clip the same length.** Low shot-length variation, or a mechanical pattern. Check the
  distribution, not the average.
- **Near-duplicate montage.** Adjacent shots of the same scene, angle and action. Compare neighbours
  on a contact sheet (`vid shots --sheet`); one of each pair usually goes.
- **Cuts mid-gesture or mid-word.** Strip every cut point; check `vid words` gaps against audio cut
  times.
- **Camera settle and lower left in.** First and last half second of phone clips.
- **No breathing room.** No shot over about 5 s in a long piece, no quiet moments, music never dips.
- **Music on everything.** Natural sound never rises; laughs and speech are under the bed.
- **Music edited badly.** Cuts in the track off the downbeat, a track faded out mid-phrase, song
  changes on busy picture, the ending not landing on the last shot.
- **Cut-on-every-beat throughout.** Metronomic, and tiring after 20 seconds.
- **Weak opening.** Title over black, a slow wide, or a technical shot first.
- **Captions off the speech.** Whisper word stamps stretch a word across the pause after it, so word-by-word captions
  ran 1.0 to 1.6 s late or early (ads deal-sourcer). Time captions from `vid align <voice> "<line>"`, which gives onsets.
- **Ending that fades out.** The last shot is not chosen; the music stops instead of finishing.
- **Overused effects.** Many transitions, slow motion on several shots, zooms added for energy.
- **Unbalanced coverage.** One person dominates, another is missing; one month has 40 shots, the
  next 3.
- **Length set by the target, not the material.** Weak clips in the second half to reach a duration.
- **Defects kept.** Fingers over the lens, blown exposure at the peak, vertical-in-horizontal
  pillarbox, duplicate frames, burned-in timestamps. Look at frames of every kept shot.
- **Judged as a list, not as a film.** Ask Gemini (`vid ask`) about pacing, energy and where
  attention drops on the full render, and treat its answers as leads to check.

## Sources

- Walter Murch, In the Blink of an Eye (1995); Rule of Six weights and cuts per minute as quoted in
  No Film School and Musicbed summaries; shooting ratios from John Lahr, London Review of Books.
- Edward Dmytryk, On Film Editing (1984); rules as summarized by Peter Thompson and ProVideo
  Coalition; exit and entrance timing from course notes reproducing the book.
- Karen Pearlman, Cutting Rhythms (Focal/Routledge, 2009, 2nd ed. 2016).
- Tim J. Smith and John Henderson, "Edit Blindness", Journal of Eye Movement Research (2008); Smith,
  "The Attentional Theory of Cinematic Continuity", Projections (2012).
- James Cutting, Jordan DeLong, Christine Nothelfer, "Attention and the Evolution of Hollywood Film",
  Psychological Science (2010); Cutting et al. 2011; David Bordwell, The Way Hollywood Tells It.
- "Is there a language of music-video clips?", arXiv 2108.00970 (548 official videos, editor
  interviews).
- Steve Hullfish, Art of the Cut (editor interviews, including documentary volume).
- Post Magazine on reality TV editing (2002, 2005).
- MrBeast production memo (2024 leak, as published by Alexander Jarvis and covered by Passionfruit).
- Derek Lieu on trailers (PC Gamer, Xsolla interview); Film Editing Pro and No Film School on trailer
  structure.
- Wedding film practice: roughcut.com structure guide, studio pages, dvinfo editor threads.
