# Models

One note per model family. Prices are fal list prices as of 2026-10-03; `vid gen info <endpoint>`
always has the live schema and price. "Unverified" means it came from third parties, not the vendor
or our own ledger. Replace it with evidence when you have some.

Sora's API shut down on 2026-09-24. Veo 3.1 has fallen behind the leaders below.

| Job | First choice | Price (fal) | Note |
|---|---|---|---|
| Hero shot, references, in-frame text | `bytedance/seedance-2.5/{text,image,reference}-to-video` | $0.22/s 480p, $0.47/s 720p, $1.16/s 1080p | [seedance-2.5](seedance-2.5.md) |
| Value hero, long multi-shot | `alibaba/wan-3.0/{...}` | $0.05-0.20/s | [others](video-others.md) |
| Human identity, motion, lip sync from a still + audio | `minimax/h3-max/...` | $0.03-0.16/s | [others](video-others.md) |
| Stylized / anime | `fal-ai/kling-video/o3/pro/...` | $0.112/s silent | [others](video-others.md) |
| Cheap draft / previs | `xai/grok-imagine-video/v1.5/lite/...` | $0.02/s 480p | [others](video-others.md) |
| Character sheets, edits, storyboards | `fal-ai/nano-banana-pro/edit`, `fal-ai/nano-banana-2/edit` | $0.15, $0.08 | [images](images.md) |
| Songs with vocals (lyrics that must be sung well) | Suno v6 on suno.com | Pro plan credits | [suno](suno.md) |
| Voice, music, sound effects, transcripts | ElevenLabs through fal | see note | [elevenlabs](elevenlabs.md) |
| Watching and listening to a clip | Gemini 3.8 Flash (`vid ask`) | ~$0.01/min | [gemini](gemini.md) |
| Upscale | `topaz/upscale/video/precision` | $0.02/s 1080p | [finishing](finishing.md) |
