# Dialogue that keeps your recorded voice (Seedance reference mode)

Source: Burak Tuyan's Eleven v4 spec ad, Oct 2026 (x.com/buraktuyan/status/2106018840383717513 and his
replies), with Ori Silver's endorsed breakdown (x.com/OriSilver/status/2106380515276165463). Not yet
tested by us; record results in `models/seedance-2.5.md`.

When: you have finished speech (ElevenLabs or a real recording) and want a character to perform it
without the video model re-voicing the words.

1. Cut the line to exactly the length of the shot you will request.
2. Put it on a black video of exactly that length, for example
   `ffmpeg -f lavfi -i color=black:s=1280x720:r=24 -i line.wav -shortest -c:v libx264 -c:a aac carrier.mp4`.
   A plain audio reference gives the model "too much creative liberty": it clones the voice and invents
   its own delivery. The black video makes it follow the source audio more closely.
3. Pass it as a reference video together with an image reference of the shot, and say in the prompt
   that @Video1 supplies only the dialogue audio.
4. Generate several takes: expect roughly one in five to invent or ignore the audio.
5. In the edit, lay the original voice track back over the chosen take. Expect slight lip drift.

Easier alternatives at lower visual quality: `minimax/h3-max/lip-sync/image-to-video`, or an avatar
model driven by the audio (see `models/video-others.md`).
