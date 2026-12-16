# Continuous takes longer than one generation

Source: Burak Tuyan's 102 s one-take (x.com/buraktuyan/status/2089332965851406638). Untested by us.

- End each part on an occlusion that fills the lens (a coat, a door, darkness). Start the next with
  "Seamlessly continue @Video1. Begin in the exact complete darkness..." and a timecoded beat list,
  with "no cuts, dissolves, time jumps, hidden edits".
- Or continue from the last good frame: use it as the first frame of the next generation.
- When a long clip goes out of sync or drifts partway, cut just before the break and continue from
  the last good frame rather than regenerating the whole thing.
- Budget: many cheap 480p runs to settle the prompt, few final runs.

## Proven: joins on shared keyframes with Veo 3.1 first-last-frame (ads lender-oner, 2026-11-13)
Five 4 to 8 s Veo 3.1 clips (1080p 9:16, silent) made one 31 s take: each clip's last frame is the next clip's first keyframe, so the joins
cut on identical frames with one frame skipped. A big change of state (empty room to party, flannel to bowling shirt) hidden in the middle
of a clip came back as a morph or a hard cut (3 of 3 takes); splitting it at an occlusion keyframe (balloons filling the lens, made as an
image edit of the neighbouring key) gave a clean wipe in 2 of 2 takes, the clip into it ending and the clip out of it starting on that key.
Seedance 2.5 refused every keyframe with a person in it, so this was Veo throughout.
