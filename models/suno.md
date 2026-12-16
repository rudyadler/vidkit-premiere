# Suno (v6 on suno.com, v5.5 through the `suno` CLI), checked 2026-11-13

Not a fal endpoint, so `vid gen` cannot record it. Note takes and credits in the project's own files. On the Pro plan: 2,500 credits a month and 20 downloads a month (refreshes on the 24th).

## Getting a song out (ads cso-mv)
- The CLI's `generate` cannot pass Suno's hCaptcha on the v6 create page ("hcaptcha never finished loading"), even with fresh Chrome cookies. `suno list` and `suno info` still work. `audio_url` comes back as `/api/forbidden`, and `suno download` and the cdn1 URL both fail.
- What works: suno.com/create in a `cast browser` tab while Chrome is signed in. Advanced mode, v6. Fill Styles and Title with `fill`. The lyrics box is a rich editor: click it, Meta+a, Backspace, then `type` the text (`fill` looks right but submits the old lyrics). Each Create gives 2 takes.
- Downloading: hover the row's "More options" before clicking it (a plain click does not open the menu), then Download, then "Unlock & Download". Each one uses one of the 20 monthly downloads. It saves an m4a (sometimes an mp3 too) to ~/Downloads under the song title. Scripted loops over several rows failed; do one row per command and check ~/Downloads. The player streams through a blob URL, so there is no way around the download.
- v6 sings slowly: a 25-line lyric came back at 90 to 150 s, with a long intro, added vamps, and pauses inside lines. Plan to splice it on bar lines (`vid beats` downbeats come every half bar at this tempo, so splice every other one) with 40 ms `acrossfade`. Then re-transcribe the spliced file and time the picture to that.

## Quality (Nashville-A&R ear judge, Gemini 3.1 Pro, each take alone)
- 6 v6 country takes scored hook 5 to 6.5 and production 4 to 5.5, against 1 to 4 for ElevenLabs Music on the same lyrics. The same judge scores the shipped Warm Intro song (a music-video project) hook 6, production 5, overall 5.5, so around 6 is this judge's ceiling for AI songs. A 7/10 bar on it is above the model ad.

## Downloads and auditions from a background tab (ads mna-musical, 2026-11-13)
- A `cast browser` tab is hidden, so Chrome pauses requestAnimationFrame and Suno's menus (More options, the model picker) never open. Patch it in the page first: `cast browser eval "window.requestAnimationFrame=cb=>setTimeout(()=>cb(performance.now()),16)"`; then hover and click the row's "More options", click Download, pick M4A or WAV, then "Unlock & Download". Re-patch after every page load.
- The Lexical lyrics box drops newlines from `type` and from synthetic paste. Set its state directly: `e.__lexicalEditor.setEditorState(e.__lexicalEditor.parseEditorState(json))` with one paragraph per line.
- The 20 downloads a month are shared by the whole fleet: on W47's first day the counter went 13, 11, 3 within 15 minutes. A clip's `media_urls` m4a on cloudfront is encrypted, and the hidden tab's player never loads audio, so an undownloaded take cannot be auditioned. Spend a download only on a take you mean to use.
- An instrumental for spoken lines over the song: `fal-ai/demucs` vocals stem ($0.0007/s), then mix minus vocals (`volume=-1` on the stem, `amix normalize=0`) leaves a clean bed with no words; mute the stem only in the windows you need.
- v6 sung vocals on a Broadway ensemble prompt scored 3/10 for vocal realism (Gemini 3.1 Pro): fine under a full chorus, synthetic on solo lines. Carry solo lines with on-camera spoken lines (Veo native voice) and keep Suno for the chorus.
