# A track made of a child's sounds (a family-film run, lib-12)

A 100-second film where her own recorded sounds (words, laughs, a smashed glass) are placed on a beat and every sound cuts
the picture to the moment it came from. Built by a project script (lib-12): a sample bank (clip, window,
picture pre-roll, picture safe-from), an arrangement of events (bar, beat, sample, gain, picture or sound-only, stutter),
writing a raw timeline (bed as music, samples as voice, one video shot per picture event).

- Bed: an instrumental with no vocal chops (2 of 3 ElevenLabs beds had baked-in vocals), shortened with `vid musicfit`,
  grid from `vid beats`. Shape it with `levels` on the bed: duck under the breakdown, cut it a beat before the drop,
  take it out under the last word. A flat bed makes the "drop" nothing (critic).
- Put a sample's accent on the beat, not its onset: align the point where the envelope reaches half its peak (minus
  20 ms). Aligning the 12% rise landed the glass smash 530 ms late.
- Verify every sample is HER voice: the first chorus hook "More. More." was Dad. Adults' lines work as one-off hooks
  (a parent's "Where's the DJ?") but the repeated hook must be hers.
- Fade sample tails 0.1-0.15 s; normalising short samples lifts room noise by 20-30 dB, so trim breaths off.
- Two events on the same beat produced a zero-length shot and the render died in `join` with KeyError 'duration'; drop
  picture events shorter than 0.15 s.
- Picture per sample: choose windows where her face makes the sound; give sound-only events (pic False) for samples
  whose picture is unusable, and alternative pictures (another clip of the same subject) where the sound's own picture
  shows the back of her head.
