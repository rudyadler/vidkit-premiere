# Image models, checked 2026-10-05

| Model | fal endpoint | Price | Good for |
|---|---|---|---|
| Nano Banana Pro (Gemini 3 Pro Image) | `fal-ai/nano-banana-pro`, `/edit` | $0.15 (4K x2) | Character sheets, multi-image edits that keep identity, sets |
| Nano Banana 2 (Gemini 3.1 Flash Image) | `fal-ai/nano-banana-2`, `/edit` | $0.08 | Fast edits, storyboards; takes many reference images |
| GPT Image 2.5 | `openai/gpt-image-2.5/{sunburst,flare}/{text-to-image,edit}` | token priced | Precise edits, masks, transparent backgrounds |
| Seedream 5 | `bytedance/seedream/v5/{pro,lite,flash}/{text-to-image,edit,layerize}` | $0.0675 | Layer separation, high resolution |
| FLUX 3 | `blackforestlabs/flux-3/{text-to-image,edit-image}` | ~$0.024/MP | Cheap high quality stills |
| Recraft 4.1 | `recraft/v4.1/...` | from $0.007 | Vector output, reusable style ids |

Nano Banana models are also on the direct Gemini API key (`gemini-3-pro-image`, `gemini-3.1-flash-image`).

## Behaviour
- Image models render small lettering badly: they garble words in paragraphs of text. Anything a
  viewer must read is better set as real type (HyperFrames, captions, overlays) than generated.
- Cleaning burned-in text off a page, or widening it to 16:9, can invent objects: in gen-01 a cleaned
  plate gained a second moon. Compare every cleaned plate with its source side by side.
- Keyframes made with `nano-banana-pro/edit` from the book pages plus approved character sheets held
  the book's look through 43 shots (gen-01) and 44 (gen-02).
- `nano-banana-pro/edit` misses to expect (gen-02, 66 calls): one returned an unrelated photoreal desert
  campsite; one painted a human boy when the prompt said "little Shorty (image 1)" without the word giraffe
  (always name the species); a sunset water-hole drifted to a generic acacia savanna in clean digital lines
  (fixed by putting the book page first as image 1 and naming its trees); a character sheet came out half
  blended into the background (`ref-friends`); a repainted hug gained a torn-paper border (ask for edge-to-edge).
- Proportions that contradict "giraffe" are resisted: asked for a calf with a short neck, the first sheet came back
  with an adult-length neck (gen-06 ref-shorty). "Chubby toddler proportions like a plush toy; the neck is no longer
  than his head; each leg about as long as his body is deep" got it (ref-shorty-v2_1), then held in most keys built from it.
- Keys composed from a plate plus character sheets drifted off-style (flat digital, beige sky, a different tree) in
  about a third of gen-06's first pass. Rebuilding each as an edit of an approved neighbouring key, prompt opening
  "Keep the painting of image 1 exactly: ... change only ...", fixed 15 of 16. To move characters into the right set,
  pass the set first and the off-set key last as "copy the pose in image N, but not its room" (s13, s36); asking to
  swap the background of the off-set key lost the pose instead.
- Passing a rejected take as an extra "composition" reference while the book page supplies the style worked.
- Character sheets: pass only design references on plain backgrounds. With a full book page among the inputs,
  4 of 4 friends/calves sheets came out half blended into that page's scene, one calf with two heads (gen-05
  ref-friends-1..4, ref-calves-1..4); with an approved grey sheet as the only input both came out clean
  (ref-friends-5, ref-calves-5).
- Continuity across shots (gen-05, nano-banana-pro/edit): a keyframe made from the set plate plus character
  sheet drifts in character size and prop size from shot to shot (Shorty grew a long neck in s15-s19, the tree
  tripled between s22 and s24). Writing the prompt as "Edit image 1, keeping its exact painting, set, tree and
  calf size: ..." with an approved neighbouring keyframe as image 1 held size, set and props exactly in 10 of 10
  shots (s16-s25, s02, s28b). Chain shots in the same place off one approved frame.
- To extend an illustrated set consistently, pass several of the existing images as references and
  say what each one is for (character, palette, setting), rather than describing the style in words.
- For identity across shots in video, stills taken from the video model's own drafts can work better
  as references than image-model renders (practitioner report, unverified).
- A close-up composed from a wide key plus the sheet drifted off model twice in gen-07 (s12: a longer neck and big ears on
  the line "my neck is short"). Cropping the character out of the approved wide key (ffmpeg crop) and asking nano-banana-pro
  to repaint the crop at full detail, "keeping his face, ears, neck and proportions exactly, change only his expression",
  held him on model first time. Prefer crop-and-repaint for close-ups of a character whose proportions matter.
- `fal-ai/nano-banana-2` with `aspect_ratio=9:16` and a documentary prompt (phone texture, available light, no text, person from behind) gave two clean ad keyframes first time ($0.08 each, 2026-11-04 ads round 1); one carried a tiny warning sticker on equipment at the frame edge.
- Real brand marks appear unasked (ads carbon-doc, 2026-11-12): nano-banana-pro put a laptop with a well-known fruit logo on a kitchen
  table in every buyer keyframe, despite "no logos" in the prompt, and Veo carried it into all six talking takes. An edit asking to
  "remove the laptop from the table completely" cleaned the establishing key (kf7b); for takes already bought, framing the crop so the
  lid stays out of picture beat per-frame inpainting, which smeared whenever the page slid over the lid. Check every key for brand
  marks on laptops, phones and mugs before buying video.
- Chained "tear a hole in the stack" edits (hungary-anim, 2026-11-12, nano-banana-pro/edit): passing the provider figure as image 2 to set the hole's outline made the model paste the figure into the stack instead (2 of 2); describing the outline in words got one clean hole (k2-holes1), then later holes regrew dark figures, left a blank paper figure on the map, or made the stack taller (6 more calls). Placing a character "inside a hole" failed twice (he stood in front). Generate the clean plate and one effect, then do further holes, inserts and placement as layers in HyperFrames where you control position.
