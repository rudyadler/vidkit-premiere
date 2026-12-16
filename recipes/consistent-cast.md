# Keeping a cast and a look consistent across many shots

Sources: gen-01 to gen-04 Shorty films (2026-10), a music-video project (2026-09, our ledger), @CrimsonCompassX's Seedance
series (x.com, Sept 2026), Burak Tuyan (Oct 2026). Partly verified by us.

- The character sheet is the most leveraged image in the project: every keyframe inherits its errors.
  Approve it only after looking at it beside the source art at the same scale, face to face (`vid crop`
  the source character, `vid sheet` both side by side). Image models drift toward a generic cartoon
  (bigger glossy eyes, pink inner ears, blush cheeks); in gen-01 an off-model sheet plus close-ups made
  with no faithful face to follow put Shorty in three different styles across one film.
- Check the sheet against the words the story says about the character, not only the art: in gen-04
  the sheet gave a "short-necked" calf a medium neck, so the narrator's "his neck was short" played over
  a picture that disagreed for the whole film. Also check every recurring prop that must change size
  on schedule (a growing tree) as a lineup in story order before animating.
- Close-ups need a face reference from the source itself, not just the full-body sheet: crop the
  character's face from the best source image and pass it alongside, saying it governs the face.
- Review all keyframes of a character together as one lineup with the source beside them before any
  animation is bought; regenerate the ones that drift. A keyframe costs cents, a shot costs dollars.
- Decide the references before generating any shot: per character a full-body sheet on plain grey
  with even light (busts lock the face but leave body and walk to chance), sets as empty plates with
  no people in them, props flat and square to camera. Approve them by looking at them side by side.
- Locations recur too, and drift the same way: in gen-02 the family house was a hut in one shot, a round
  tower in the next and a dark tower at the end, and a judge comparing films noticed it first. Give each
  recurring place (the house, the bedroom, the water hole) one approved reference image, pass it to every
  keyframe set there, and include it in the keyframe lineup review.
- Reuse one fixed description of each character verbatim in every prompt (a music-video project). Keep it to
  identity (build, markings, colours) and leave expression out: gen-03's Shorty description said "a
  wide happy smile", and the keyframe for "he frowned" (s20) came out grinning until the prompt said his
  usual smile was gone.
- Give each reference one job, named in the prompt, and exclude what it must not control.
- A single grade over the whole timeline holds the look better than wording; generated clips drift
  toward photographic contrast when the source is drawn.
- Several shots inside one generation stay more consistent than separate generations.
- After generating, compare shots side by side (`vid compare`, `vid shots --sheet`) for face,
  wardrobe, markings, proportions and palette before keeping them.
- Anything that changes over the story (a character growing, a tree, seasons, injuries, time of day) needs
  its state planned per shot as data, and its keyframes checked as one sheet in story order before video is
  bought. In gen-02 the hero is tiny at 3:01 and a long-necked near-adult two seconds later, before the
  transformation the whole story builds to; and the tree, big and leafy at 3:08, is a bare sapling again at
  3:11. Each keyframe looked right alone.
- Shots in one place in a row (the morning-tree shots, a montage): make the first keyframe, approve it, then
  make each neighbour as an edit of it ("Edit image 1, keeping its exact painting, set, prop and character size:
  ..."). In gen-05 this held the calf's size and the tree in 10 of 10 shots after plate-plus-sheet keyframes
  had drifted (see `models/images.md`). Big jumps in growth (the tree in a time-lapse) can then be one start
  frame and one end frame on the same edit chain.
- States inside one scene need the same care: in gen-07 the wake-up ran head on the pillow (s41), neck already up out of the
  quilt (s42), legs over the footboard (s43), then a head hidden under the quilt that "popped out" (s44). Each key was fine
  alone; in order the pop was spoiled. Write the state per shot (head under or over the quilt, quilt up to the chin) in
  the plan's docstring and check the keys of each scene in order.
