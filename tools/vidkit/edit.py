"""Timeline JSON -> finished video, in three stages that make the classic ffmpeg failures impossible:

1. every clip becomes a normalized segment (same size, fps, pixel format, BT.709 tags, 48 kHz PCM
   audio, exact duration, 10 ms fades at its edges), cached by content;
2. segments are joined (stream copy, or xfade/acrossfade with offsets computed here);
3. audio is mixed and loudness-normalized in two passes, then overlays and captions (last, so
   nothing covers them) are burned in and the result is encoded once.

Timeline schema (edit.json); every time is in seconds:
{
  "fps": 24, "size": [1920, 1080], "loudness": -14,
  "video": [                                    # played in order
    {"src": "a.mp4", "in": 2.0, "out": 6.5,     # video: a source range
     "speed": 1.0, "fit": "cover",              # cover (crop to fill) | contain (letterbox) | blur (blurred fill)
     "focus": [0.5, 0.4],                       # cover: where the crop sits, 0 = left/top edge, 1 = right/bottom
     "focus_to": [0.8, 0.4],                    # cover: the crop glides from focus to here over the clip (`vid reframe`)
     "zoom": 1.5,                               # cover or blur: punch in around focus (a small subject in a wide shot)
     "beside": [{"src": "b.mp4", "in": 4.0, "focus": [0.5, 0.4]}],   # one or two more clips side by side with
                                                # this one, each cropped to fill its panel (vertical phone clips in a
                                                # landscape film); sound is this clip's; they run as long as it does
     "hflip": false,                            # mirror it, to keep screen direction across a cut
     "vf": "crop=iw*0.85:ih*0.85:0:0",          # optional ffmpeg filters on this clip's source (crop a stray limb, warm it)
     "audio": true,                             # keep clip sound; false mutes; a number is gain in dB
     "level": -24,                              # this clip's sound to this loudness (overrides clip_level; false = raw)
     "duck": -12,                               # music dips by this many dB while this clip plays (0.6 s ramps)
     "xfade": {"type": "fade", "dur": 0.5},     # transition INTO this clip (any ffmpeg xfade type)
     "note": "why this clip is here"},
    {"src": "page3.png", "dur": 5,              # still: shown for dur seconds
     "motion": {"from": [1.0, 0.5, 0.5], "to": [1.15, 0.6, 0.45]}}   # [zoom, centre x, centre y]
  ],
  "audio": [                                    # placed on the timeline
    {"src": "narration_p1.mp3", "at": 1.2, "in": 0, "out": null, "gain_db": 0,
     "fade_in": 0, "fade_out": 0, "role": "voice",         # role: voice | music | sfx
     "pitch": 0,                                             # semitones, length kept
     "levels": [[12.0, 17.5, -14, 0.5]]},                    # [from, to, dB, ramp s] in timeline seconds: dip or lift
    {"src": "score.mp3", "at": 0, "gain_db": -6, "role": "music", "fade_out": 2}
  ],
  # Each track is first brought to its role's standard level, then gain_db is applied on top:
  # voice -18 LUFS, music -24 LUFS, ambience -32 LUFS, sfx peak -6 dBFS. "normalize": false keeps
  # the file's own level. So gain_db 0 always means "sits right in the mix for its role".
  "duck": {"music_db": -10},                    # lower music while any voice plays
  "duck_footage": {"music_db": -10, "threshold_db": -34},   # lower music while the clips' own sound is loud
                                                # (lines, laughs); a clip's "duck" only sets a flat level per shot
  "clip_level": -23,                            # bring every clip's own sound to this loudness (LUFS), so raw
                                                # camera sound from many takes sits evenly; gain clamped to -15..+10
  "level_strength": 1.0,                        # share of that correction applied: 0.5 moves each clip halfway, so a
                                                # quiet look stays quieter than a squeal (home films keep their range)
  "fade_out": 2.5,                              # picture to black and sound to silence over the last seconds
  "overlays": [{"src": "title.png", "at": 0.5, "dur": 3, "x": 0, "y": 0, "fade": 0.3}],
  "grade": "eq=saturation=0.95",               # optional ffmpeg filters over the whole picture, applied before overlays
  "captions": [{"text": "Shorty was a happy little giraffe.", "start": 1.2, "end": 4.0}],
  "caption_style": {"font": "Georgia", "size": 54, "color": "FFFFFF", "outline": 3, "margin_v": 70}
}
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import tempfile
from pathlib import Path

from .core import FFMPEG, atomic, ffmpeg, file_key, kind, note, pmap, probe, run, die
from . import eyes

# Intermediates use the hardware encoder at a high bitrate: it does not compete with other sessions
# for the CPU (this machine often runs at load 200+), and the final pass re-encodes once anyway.
INTER = ["-c:v", "h264_videotoolbox", "-b:v", "40M", "-allow_sw", "1"]
V_PARAMS = "setsar=1,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
EDGE_FADE = 0.01


def _hash(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def clip_duration(c: dict) -> float:
    if kind(Path(c["src"])) == "image":
        return float(c["dur"])
    info = probe(Path(c["src"]))
    a = float(c.get("in") or 0)
    b = float(c.get("out") or info.get("duration") or 0)
    return (b - a) / float(c.get("speed") or 1)


def _fit(c: dict, W: int, H: int, dur: float | None = None) -> str:
    """cover crops to fill (around "focus": [x, y] as fractions of the frame, default centre); contain
    letterboxes; blur puts the whole picture over a blurred, darkened fill of itself (a vertical phone clip
    in a horizontal film, or the reverse)."""
    fit = c.get("fit", "cover")
    if fit == "contain":
        return f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black"
    if fit == "blur":
        # "zoom" > 1 punches in on the foreground (cropped around "focus") so a small subject in a narrow clip
        # fills more of the frame; the fill behind stays the whole picture
        z = float(c.get("zoom") or 1)
        fx, fy = c.get("focus") or (0.5, 0.5)
        fg = (f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos" if z == 1 else
              f"scale=-2:{int(H * z) // 2 * 2}:flags=lanczos,crop='min(iw,{W})':{H}:(iw-ow)*{fx}:(ih-oh)*{fy}")
        return (f"split[bg0][fg0];[bg0]scale={W // 8}:{H // 8}:force_original_aspect_ratio=increase,crop={W // 8}:{H // 8},"
                f"gblur=sigma=6,eq=brightness=-0.06:saturation=0.85,scale={W}:{H}[bg];"
                f"[fg0]{fg}[fg];"
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2")
    fx, fy = c.get("focus") or (0.5, 0.5)
    if c.get("focus_to") and dur:
        tx, ty = c["focus_to"]
        k = f"min(t/{dur:.4f}\\,1)"
        fx, fy = f"({fx}+({tx}-{fx})*{k})", f"({fy}+({ty}-{fy})*{k})"
    z = float(c.get("zoom") or 1)  # > 1 punches in around focus: a small subject in a wide shot
    return (f"scale={int(W * z) // 2 * 2}:{int(H * z) // 2 * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:(iw-{W})*{fx}:(ih-{H})*{fy}")


def _atempo(speed: float) -> str:
    out, s = [], speed
    while s > 2.0:
        out.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        out.append("atempo=0.5")
        s /= 0.5
    out.append(f"atempo={s:.5f}")
    return ",".join(out)


def _still_motion(src: Path, m: dict, fit: str, nfr: int, fps: float, W: int, H: int, dur: float, out: Path) -> None:
    """Slow push/pan on a still with sub-pixel smoothness: an eased affine transform per frame,
    piped to the encoder. motion = {"from": [zoom, cx, cy], "to": [...]}, centres as fractions."""
    import subprocess
    import cv2
    import numpy as np
    im = cv2.cvtColor(cv2.imread(str(src), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)
    ih, iw = im.shape[:2]
    base = max(W / iw, H / ih) if fit != "contain" else min(W / iw, H / ih)
    (z0, x0, y0), (z1, x1, y1) = m.get("from", [1, .5, .5]), m.get("to", [1, .5, .5])
    p = subprocess.Popen([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-f", "lavfi", "-t", f"{dur:.4f}",
                          "-i", "anullsrc=r=48000:cl=stereo", "-vf", V_PARAMS, "-map", "0:v", "-map", "1:a",
                          *INTER, "-c:a", "pcm_s16le", "-t", f"{dur:.4f}", str(out)], stdin=subprocess.PIPE)
    for k in range(nfr):
        u = k / max(1, nfr - 1)
        e = 0.5 - 0.5 * math.cos(math.pi * u)
        z = (z0 + (z1 - z0) * e) * base
        cx = (x0 + (x1 - x0) * e) * iw
        cy = (y0 + (y1 - y0) * e) * ih
        vw, vh = W / z, H / z  # visible source window
        cx = min(max(cx, vw / 2), iw - vw / 2) if vw <= iw else iw / 2
        cy = min(max(cy, vh / 2), ih - vh / 2) if vh <= ih else ih / 2
        M = np.float32([[z, 0, W / 2 - z * cx], [0, z, H / 2 - z * cy]])  # source -> output, sub-pixel
        fr = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        die(f"still motion encode failed for {src}")


def segment(c: dict, fps: float, W: int, H: int, work: Path) -> Path:
    src = Path(c["src"]).expanduser()
    if not src.exists():
        die(f"clip source missing: {src}")
    dur = clip_duration(c)
    h = _hash(file_key(src), {k: c.get(k) for k in ("in", "out", "dur", "speed", "fit", "motion", "audio", "hflip", "vf", "focus", "focus_to", "compress", "zoom", "beside") if k not in ("hflip", "vf", "focus", "focus_to", "compress", "zoom", "beside") or c.get(k)}, fps, W, H, 3)
    out = work / f"seg-{h}.mov"
    if out.exists():
        return out
    with atomic(out) as part:
        _render_segment(c, src, dur, fps, W, H, part)
    return out


def _render_segment(c: dict, src: Path, dur: float, fps: float, W: int, H: int, out: Path) -> None:
    nfr = max(1, round(dur * fps))
    fade = f"afade=t=in:d={EDGE_FADE},afade=t=out:st={max(0, dur - EDGE_FADE):.4f}:d={EDGE_FADE}"
    gain = c.get("audio", True)
    if kind(src) == "image":
        m = c.get("motion")
        if m:
            _still_motion(src, m, c.get("fit", "cover"), nfr, fps, W, H, dur, out)
            return
        vf = f"{_fit(c, W, H)},{'hflip,' if c.get('hflip') else ''}fps={fps},{V_PARAMS}"
        ffmpeg("-loop", "1", "-framerate", str(fps), "-t", f"{dur:.4f}", "-i", src,
               "-f", "lavfi", "-t", f"{dur:.4f}", "-i", "anullsrc=r=48000:cl=stereo",
               "-vf", vf, "-frames:v", nfr, "-map", "0:v", "-map", "1:a",
               *INTER, "-c:a", "pcm_s16le", "-t", f"{dur:.4f}", out)
        return
    info = probe(src)
    a = float(c.get("in") or 0)
    speed = float(c.get("speed") or 1)
    raw = (float(c.get("out") or info["duration"]) - a)
    vf = f"{'setpts=PTS/' + str(speed) + ',' if speed != 1 else ''}{c['vf'] + ',' if c.get('vf') else ''}{_fit(c, W, H, dur)},{'hflip,' if c.get('hflip') else ''}fps={fps},{V_PARAMS}"
    has_a = bool(info.get("audio")) and gain is not False
    if c.get("beside"):
        _render_panels(c, src, a, raw, speed, dur, nfr, fps, W, H, has_a, gain, fade, out)
        return
    args = ["-ss", f"{a:.4f}", "-t", f"{raw:.4f}", "-i", src]
    if has_a:
        g = f",volume={gain}dB" if isinstance(gain, (int, float)) and not isinstance(gain, bool) else ""
        if c.get("compress"):
            g += ",acompressor=threshold=-20dB:ratio=2:attack=10:release=300:makeup=1,alimiter=limit=0.7:level=false"
        af = f"aresample=48000,aformat=channel_layouts=stereo{(',' + _atempo(speed)) if speed != 1 else ''}{g},apad,atrim=0:{dur:.4f},{fade}"
        args += ["-vf", vf, "-af", af, "-map", "0:v", "-map", "0:a"]
    else:
        args += ["-f", "lavfi", "-t", f"{dur:.4f}", "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf, "-map", "0:v", "-map", "1:a"]
    ffmpeg(*args, "-frames:v", nfr, *INTER, "-c:a", "pcm_s16le", "-t", f"{dur:.4f}", out)
    return


def _render_panels(c: dict, src: Path, a: float, raw: float, speed: float, dur: float, nfr: int, fps: float, W: int,
                   H: int, has_a: bool, gain, fade: str, out: Path) -> None:
    """This clip and its "beside" clips side by side, 8 px black gutters between; sound from this clip only."""
    from .core import parse_spec
    panels = [c] + list(c["beside"])
    gap, n = 8, len(panels)
    pw = (W - gap * (n - 1)) // n // 2 * 2
    args, fv = [], []
    for k, p in enumerate(panels):
        ps = src if k == 0 else parse_spec(p["src"])[0]
        pin = a if k == 0 else float(p.get("in") or 0)
        sp = speed if k == 0 else float(p.get("speed") or 1)
        args += ["-ss", f"{pin:.4f}", "-t", f"{(raw if k == 0 else dur * sp) + 0.5:.4f}", "-i", ps]
        w = pw if k < n - 1 else W - (pw + gap) * (n - 1)
        pad = f",pad={w + gap}:{H}:0:0:black" if k < n - 1 else ""
        fv.append(f"[{k}:v]{'setpts=PTS/' + str(sp) + ',' if sp != 1 else ''}{p['vf'] + ',' if p.get('vf') else ''}"
                  f"{_fit({**p, 'fit': 'cover'}, w, H, dur)},fps={fps},setsar=1,trim=0:{dur:.4f},setpts=PTS-STARTPTS{pad}[p{k}]")
    fv.append(f"{''.join(f'[p{k}]' for k in range(n))}hstack=inputs={n},{V_PARAMS}[v]")
    if has_a:
        g = f",volume={gain}dB" if isinstance(gain, (int, float)) and not isinstance(gain, bool) else ""
        fv.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo{(',' + _atempo(speed)) if speed != 1 else ''}{g},"
                  f"apad,atrim=0:{dur:.4f},{fade}[a]")
        amap = ["-map", "[a]"]
    else:
        args += ["-f", "lavfi", "-t", f"{dur:.4f}", "-i", "anullsrc=r=48000:cl=stereo"]
        amap = ["-map", f"{n}:a"]
    ffmpeg(*args, "-filter_complex", ";".join(fv), "-map", "[v]", *amap, "-frames:v", nfr, *INTER,
           "-c:a", "pcm_s16le", "-t", f"{dur:.4f}", out)


def _duck_ratio(music_db, over_db: float = 18.0) -> float:
    """Compressor ratio that dips the music by about music_db while its key (speech, a laugh) runs about over_db above
    the threshold: gain reduction = over * (1 - 1/ratio). The old ratio of 1.2 x depth (9.6:1 for -8 dB) cut the music
    12-17 dB under speech and let it spring back in every pause (critic, lib-12 Nov-Dec v2)."""
    depth = min(abs(float(music_db)), over_db * 0.9)
    return round(1 / (1 - depth / over_db), 2)


def join(segs: list[Path], clips: list[dict], fps: float, work: Path) -> tuple[Path, list[float]]:
    """Returns the joined file and the timeline time at which each clip starts."""
    durs = [probe(s)["duration"] for s in segs]
    xf = [(c.get("xfade") or {}) if i else {} for i, c in enumerate(clips)]
    starts, t = [], 0.0
    for i, d in enumerate(durs):
        if i:
            t -= float(xf[i].get("dur") or 0)
        starts.append(round(t, 4))
        t += d
    h = _hash([str(s) for s in segs], xf)
    out = work / f"joined-{h}.mov"
    if out.exists():
        return out, starts
    with atomic(out) as part:
        _render_join(segs, xf, durs, fps, work, h, part)
    return out, starts


def _render_join(segs: list[Path], xf: list[dict], durs: list[float], fps: float, work: Path, h: str, out: Path) -> None:
    if not any(x.get("dur") for x in xf):
        lst = work / f"concat-{h}.txt"
        lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
        ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out)
        return
    ins, fv, fa = [], [], []
    for s in segs:
        ins += ["-i", s]
    # concat outputs a 1/1000000 timebase and xfade requires both inputs to match: put every input on it first
    fv += [f"[{i}:v]settb=AVTB,setpts=PTS-STARTPTS[s{i}]" for i in range(len(segs))]
    vlast, alast, acc = "s0", "0:a", durs[0]
    for i in range(1, len(segs)):
        d = float(xf[i].get("dur") or 0)
        typ = xf[i].get("type", "fade")
        off = acc - d
        vo, ao = f"v{i}", f"a{i}"
        if d > 0:
            fv.append(f"[{vlast}][s{i}]xfade=transition={typ}:duration={d}:offset={off:.4f}[{vo}]")
            fa.append(f"[{alast}][{i}:a]acrossfade=d={d}:c1=tri:c2=tri[{ao}]")
        else:
            fv.append(f"[{vlast}][s{i}]concat=n=2:v=1:a=0[{vo}]")
            fa.append(f"[{alast}][{i}:a]concat=n=2:v=0:a=1[{ao}]")
        vlast, alast = vo, ao
        acc += durs[i] - d
    ffmpeg(*ins, "-filter_complex", ";".join(fv + fa), "-map", f"[{vlast}]", "-map", f"[{alast}]",
           *INTER, "-c:a", "pcm_s16le", "-r", fps, out)
    return


ROLE_LUFS = {"voice": -18.0, "music": -24.0, "ambience": -32.0}
SFX_PEAK = -6.0


def _measure(src: Path, a: float, b) -> dict:
    """Integrated loudness and sample peak of a stretch of a file. Cached."""
    from .core import cache_dir
    cf = cache_dir(src, "level") / f"{a}-{b}.json"
    if cf.exists():
        m = json.loads(cf.read_text())
    else:
        lo = eyes.loudness(src, a or None, float(b) if b is not None else None)
        args = (["-ss", f"{a}"] if a else []) + (["-t", f"{float(b) - a}"] if b is not None else []) + ["-i", src]
        p = run([FFMPEG, "-hide_banner", "-nostats", *args, "-af", "volumedetect", "-f", "null", "-"], check=False)
        pk = re.findall(r"max_volume: (-?[\d.]+) dB", p.stderr)
        m = {"lufs": lo.get("lufs"), "peak": float(pk[-1]) if pk else None}
        cf.write_text(json.dumps(m))
    return m


def role_gain(src: Path, a: float, b, role: str | None) -> float:
    """Gain in dB that brings this stretch of the file to its role's standard level. Cached."""
    role = role or "sfx"
    m = _measure(src, a, b)
    if role in ROLE_LUFS and m.get("lufs") is not None and m["lufs"] > -70:
        return max(-30.0, min(30.0, ROLE_LUFS[role] - m["lufs"]))
    if m.get("peak") is not None:
        return max(-30.0, min(30.0, SFX_PEAK - m["peak"]))
    return 0.0


def _span(t: dict) -> tuple:
    """(source, in, out, timeline start, track) for one audio track. A sound that starts before the film
    loses the part before 0 and keeps the rest in place; start is None when nothing is left."""
    src = Path(t["src"]).expanduser()
    if not src.exists():
        die(f"audio source missing: {src}")
    a, b, at = float(t.get("in") or 0), t.get("out"), float(t.get("at", 0))
    if at < 0:
        a, at = a - at, 0.0
        if b is not None and float(b) <= a:
            at = None
    return src, a, b, at, t


def mix(joined: Path, tl: dict, total: float, work: Path) -> Path:
    """All sound into one 48 kHz stereo WAV, then two-pass loudness normalization."""
    tracks = tl.get("audio") or []
    ins = ["-i", joined]
    chains, voice, music, rest = [], [], [], ["[0:a]"]
    spans = [_span(t) for t in tracks]
    # Loudness of every track is measured up front, in parallel (cached per file and range).
    pmap(lambda sp: role_gain(sp[0], sp[1], sp[2], sp[4].get("role")) if sp[4].get("normalize", True) and sp[3] is not None else 0,
         spans, 8)
    for k, (t, (src, a, b, at, _)) in enumerate(zip(tracks, spans), start=1):
        ins += ["-i", src]
        if at is None:
            continue
        trim = f"atrim={a}:{b}" if b is not None else f"atrim=start={a}"
        dur = (float(b) - a) if b is not None else (probe(src).get("duration", 0) - a)
        g = float(t.get("gain_db", 0)) + (role_gain(src, a, b, t.get("role")) if t.get("normalize", True) else 0)
        f = [f"[{k}:a]aresample=48000", "aformat=channel_layouts=stereo", trim, "asetpts=PTS-STARTPTS",
             f"volume={g:.2f}dB"]
        if t.get("pitch"):  # semitones, length kept (formants move with it: +2 reads younger, +3 starts to pinch)
            r = 2 ** (float(t["pitch"]) / 12)
            f[3:3] = [f"asetrate={48000 * r:.2f}", "aresample=48000", f"atempo={1 / r:.6f}"]
        if t.get("fade_in"):
            f.append(f"afade=t=in:d={t['fade_in']}")
        if t.get("fade_out"):
            f.append(f"afade=t=out:st={max(0, dur - float(t['fade_out'])):.3f}:d={t['fade_out']}")
        if t.get("levels"):  # timeline seconds, so shifted to the track's own clock before it is delayed into place
            windows = [(float(lv[0]) - at, float(lv[1]) - at, float(lv[2]), float(lv[3]) if len(lv) > 3 else 0.5)
                       for lv in t["levels"]]
            f.append(f"volume='{_gain_expr(windows)}':eval=frame")
        ms = int(round(at * 1000))
        f.append(f"adelay={ms}|{ms}")
        lab = f"t{k}"
        chains.append(",".join(f) + f"[{lab}]")
        {"voice": voice, "music": music}.get(t.get("role"), rest).append(f"[{lab}]")
    graph = list(chains)
    if music and tl.get("_dips"):
        graph.append(f"{''.join(music)}amix=inputs={len(music)}:normalize=0,volume='{_dip_expr(tl['_dips'])}':eval=frame[dipped]")
        music = ["[dipped]"]
    if music and tl.get("duck_footage"):
        # the footage's own sound (a line, a laugh) keys the music down while it plays; a clip's "duck" is only a
        # flat level for the whole shot, so without this the score sits on top of every whisper inside a shot
        df = tl["duck_footage"]
        graph.append(f"{''.join(music)}amix=inputs={len(music)}:normalize=0[fmus]")
        graph.append(f"[0:a]asplit=2[foot][fkey0]")
        graph.append(f"[fkey0]apad=whole_dur={total:.4f}[fkey]")
        thr = 10 ** (float(df.get("threshold_db", -34)) / 20)
        ratio = _duck_ratio(df.get("music_db", -10))
        graph.append(f"[fmus][fkey]sidechaincompress=threshold={thr:.4f}:ratio={ratio:.2f}:attack=60:release=1200[fduck]")
        rest = [r for r in rest if r != "[0:a]"] + ["[foot]"]
        music = ["[fduck]"]
    duck = tl.get("duck")
    if music and voice and duck:
        graph.append(f"{''.join(music)}amix=inputs={len(music)}:normalize=0[mus]")
        # the key is padded to the film's length: sidechaincompress stops at the end of its shorter input, which
        # cut every film's music off the moment the last line ended
        graph.append(f"{''.join(voice)}amix=inputs={len(voice)}:normalize=0,asplit=2[vox][key0]")
        graph.append(f"[key0]apad=whole_dur={total:.4f}[key]")
        thr = 10 ** (float(duck.get("threshold_db", -30)) / 20)
        ratio = _duck_ratio(duck.get("music_db", -10))
        graph.append(f"[mus][key]sidechaincompress=threshold={thr:.4f}:ratio={ratio:.1f}:attack=40:release=450[mduck]")
        parts = rest + ["[vox]", "[mduck]"]
    else:
        parts = rest + voice + music
    graph.append(f"{''.join(parts)}amix=inputs={len(parts)}:normalize=0:duration=longest,atrim=0:{total:.4f},apad=whole_dur={total:.4f}[mix]")
    raw = work / "mix-raw.wav"
    ffmpeg(*ins, "-filter_complex", ";".join(graph), "-map", "[mix]", "-ar", "48000", "-c:a", "pcm_s24le", raw)
    target = float(tl.get("loudness", -14))
    p = run([FFMPEG, "-hide_banner", "-nostats", "-i", raw, "-af",
             f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], check=False)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p.stderr, re.S)
    final = work / "mix.wav"
    if m:
        j = json.loads(m.group(0))
        # ask for the mix's own loudness range: when the measured range exceeds the target, loudnorm drops linear mode
        # and compresses the whole film (a home film's quiet stares and loud squeals came out at LRA 8 against the parents' 16-19)
        lra = min(20.0, max(11.0, float(j["input_lra"]) + 1))
        ln = (f"loudnorm=I={target}:TP=-1.5:LRA={lra:.1f}:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
              f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    else:
        ln = f"loudnorm=I={target}:TP=-1.5:LRA=11"
    # loudnorm in linear mode raises the level without limiting, and the AAC encode overshoots a little more:
    # a 4x-oversampled limiter at -3 dBFS keeps the delivered true peak under -1 dBTP
    ln += ",aresample=192000,alimiter=limit=0.70:attack=3:release=60:level=false,aresample=48000"
    fo = float(tl.get("fade_out") or 0)
    if fo:
        ln += f",afade=t=out:st={max(0, total - fo):.4f}:d={fo}"
    ffmpeg("-i", raw, "-af", ln, "-ar", "48000", "-c:a", "pcm_s24le", final)
    return final


def ass(captions: list[dict], style: dict, W: int, H: int, path: Path) -> Path:
    def ts(t):
        t = max(0, t)
        h, r = divmod(t, 3600)
        m, s = divmod(r, 60)
        return f"{int(h)}:{int(m):02d}:{s:05.2f}"
    col = style.get("color", "FFFFFF")
    bgr = col[4:6] + col[2:4] + col[0:2]
    oc = style.get("outline_color", "000000")
    obgr = oc[4:6] + oc[2:4] + oc[0:2]
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n"
            "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding\n"
            f"Style: Default,{style.get('font', 'Georgia')},{style.get('size', 52)},&H00{bgr},&H00{bgr},&H00{obgr},&H80000000,"
            f"{1 if style.get('bold') else 0},0,0,0,100,100,0,0,{3 if style.get('box') else 1},{style.get('outline', 3)},"
            f"{style.get('shadow', 1)},{style.get('align', 2)},{style.get('margin_h', 160)},{style.get('margin_h', 160)},"
            f"{style.get('margin_v', 70)},1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    lines = [f"Dialogue: 0,{ts(c['start'])},{ts(c['end'])},Default,,0,0,0,,{c['text'].replace(chr(10), chr(92) + 'N')}" for c in captions]
    path.write_text(head + "\n".join(lines) + "\n")
    return path


def resolve_sources(tl: dict) -> dict:
    """Library asset ids (any unique prefix) work as sources: replace each with the file's current path."""
    from .core import parse_spec
    for k in ("video", "audio", "overlays"):
        for c in tl.get(k, []) or []:
            if c.get("src") and not Path(c["src"]).expanduser().exists():
                p = parse_spec(c["src"])[0]
                if p.exists():
                    c["src"] = str(p)
    return tl


def _level_clips(clips: list[dict], target, strength: float = 1.0) -> None:
    """Turn each clip's "level" (or the timeline's clip_level) into a fixed gain on its sound, measured on
    the source range it plays."""
    todo = [c for c in clips if c.get("audio", True) is not False and kind(Path(c["src"])) != "image"
            and c.get("level", target) not in (None, False)]
    def gain(c):
        a = float(c.get("in") or 0)
        m = _measure(Path(c["src"]), a, c.get("out"))
        if m.get("lufs") is None or m["lufs"] <= -70:
            return None
        return max(-15.0, min(10.0, strength * (float(c.get("level", target)) - m["lufs"])))
    for c, g in zip(todo, pmap(gain, todo, 6)):
        if g is not None:
            extra = c["audio"] if isinstance(c.get("audio"), (int, float)) and not isinstance(c.get("audio"), bool) else 0
            c["audio"] = round(g + extra, 2)
            c["compress"] = c.get("compress", True)  # leveled sound is also evened out inside the clip (false keeps a whisper quiet)


def _gain_expr(windows: list) -> str:
    """A volume expression that moves the sound by each window's dB from s to e, ramping linearly in gain over the
    window's ramp before s and after e: windows of (s, e, db, ramp), in the stream's own seconds."""
    terms = []
    for s, e, db, ramp in windows:
        g, ramp = 10 ** (db / 20), max(ramp, 0.01)  # a ramp of 0 is an instant step
        w = f"clip(min((t-{s - ramp:.3f})/{ramp},({e + ramp:.3f}-t)/{ramp}),0,1)"
        terms.append(f"(1+{g - 1:.4f}*{w})")
    return "*".join(terms)


def _dip_expr(dips: list, ramp: float = 0.6) -> str:
    """A volume expression that dips the music by each window's dB, ramping in and out; adjacent windows with
    the same depth merge so the music does not bob between them."""
    merged = []
    for s, e, db in sorted(dips):
        if merged and merged[-1][2] == db and s - merged[-1][1] < 2 * ramp:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e, db])
    return _gain_expr([(s, e, db, ramp) for s, e, db in merged])


def render(tl_path: Path, out: Path, preview: bool = False, work: Path | None = None) -> dict:
    tl = resolve_sources(json.loads(Path(tl_path).read_text()))
    base = Path(tl_path).resolve().parent
    def absrc(x):
        p = Path(x["src"]).expanduser()
        x["src"] = str(p if p.is_absolute() else base / p)
        return x
    clips = [absrc(dict(c)) for c in tl["video"]]
    tl["audio"] = [absrc(dict(a)) for a in tl.get("audio") or []]
    tl["overlays"] = [absrc(dict(o)) for o in tl.get("overlays") or []]
    missing = [x["src"] for x in clips + tl["audio"] + tl["overlays"] if not Path(x["src"]).exists()]
    if missing:
        die(f"{len(missing)} timeline source(s) missing, nothing rendered:\n  " + "\n  ".join(dict.fromkeys(missing)))
    fps = float(tl.get("fps", 24))
    empty = [i for i, c in enumerate(clips) if "dur" not in c and float(c.get("out", 1)) - float(c.get("in", 0)) < 1.5 / fps]
    if empty:  # a zero-length shot used to render an empty segment and crash at the very end, in join
        die(f"video clip(s) {empty} are shorter than two frames; remove them or lengthen them, nothing rendered")
    _level_clips(clips, tl.get("clip_level"), float(tl.get("level_strength", 1.0)))
    W, H = tl.get("size", [1920, 1080])
    if preview:
        W, H = (W // 2) - (W // 2) % 2, (H // 2) - (H // 2) % 2
    work = Path(work) if work else base / ".vid" / "render"
    work.mkdir(parents=True, exist_ok=True)
    note(f"stage 1: {len(clips)} segments")
    import threading
    lock, done = threading.Lock(), [0]

    def seg_one(c):
        r = segment(c, fps, W, H, work)
        with lock:
            done[0] += 1
            note(f"  segment {done[0]}/{len(clips)}  {Path(c['src']).name}")
        return r
    segs = pmap(seg_one, clips, 6)
    note("stage 2: join")
    joined, starts = join(segs, clips, fps, work)
    total = probe(joined)["duration"]
    tl["_dips"] = [(st, st + clip_duration(c), float(c["duck"])) for st, c in zip(starts, clips)
                   if isinstance(c.get("duck"), (int, float)) and c["duck"]]
    note(f"stage 3: mix {len(tl['audio'])} audio tracks, loudness {tl.get('loudness', -14)} LUFS")
    wav = mix(joined, tl, total, work)
    vf, ins = [], ["-i", joined, "-i", wav]
    last = "0:v"
    if tl.get("grade"):  # one look over every picture, before titles so type keeps its own colour
        vf.append(f"[0:v]{tl['grade']}[graded]")
        last = "graded"
    for k, o in enumerate(tl["overlays"], start=2):
        a, d, fd = float(o["at"]), float(o["dur"]), float(o.get("fade", 0.3))
        if fd < 1 / fps:  # a sub-frame fade only blanks the layer's first frame (a label missing from frame 0)
            fd = 0
        d = min(d, total - a)  # an overlay outlasting the film would be cut mid-way; end it (and its fade) with the film
        if a + d >= total - 2 / fps:  # segments round up to whole frames, so the film can run a frame or two past the
            d = total - a             # timeline's end: a layer timed to that end left the last frame bare (W49 end card)
        # a looped still is read only for its own span: unbounded, a layer that starts late queues every frame until the
        # picture reaches it, and two full-frame layers at 25 s held several GB until the OS killed ffmpeg (W49 india-scale)
        ins += (["-loop", "1", "-framerate", str(fps), "-t", f"{d + 2 / fps:.4f}", "-i", o["src"]]
                if kind(Path(o["src"])) == "image" else ["-i", o["src"]])
        scale = f",scale={W}*{o['scale']}:-1" if o.get("scale") else (",scale=iw/2:ih/2" if preview else "")
        # ffmpeg reads fade d=0 as "use the default 25 frames", which dims a layer's first second: no fade, no filter
        fades = f",fade=t=in:st=0:d={fd}:alpha=1,fade=t=out:st={max(0, d - fd)}:d={fd}:alpha=1" if fd > 0 else ""
        vf.append(f"[{k}:v]format=rgba{scale}{fades},setpts=PTS-STARTPTS+{a}/TB[o{k}]")
        nxt = f"ov{k}"
        x, y = o.get("x", 0), o.get("y", 0)
        if preview and isinstance(x, (int, float)):
            x, y = x // 2, y // 2
        # repeat, not pass: the picture can run a frame past a layer that lasts the whole film, and pass left that last
        # frame bare (an AI label missing from the final frame); the enable window still ends a shorter layer on time
        vf.append(f"[{last}][o{k}]overlay=x={x}:y={y}:enable='between(t,{a},{a + d})':eof_action=repeat[{nxt}]")
        last = nxt
    caps = tl.get("captions")
    if caps:
        if isinstance(caps, str):
            sub = Path(caps) if Path(caps).is_absolute() else base / caps
        else:
            st = dict(tl.get("caption_style") or {})
            if preview:
                st["size"] = int(st.get("size", 52)) // 2
                st["margin_v"] = int(st.get("margin_v", 70)) // 2
                st["margin_h"] = int(st.get("margin_h", 160)) // 2  # else a half-size preview wraps captions into a narrow column
            sub = ass(caps, st, W, H, work / "captions.ass")
        fontsdir = (tl.get("caption_style") or {}).get("fontsdir")
        esc = str(sub).replace(":", r"\:").replace("'", r"\'")
        f = f"subtitles='{esc}'" + (f":fontsdir='{fontsdir}'" if fontsdir else "")
        vf.append(f"[{last}]{f}[cap]")
        last = "cap"
    fo = float(tl.get("fade_out") or 0)
    if fo:
        vf.append(f"[{last}]fade=t=out:st={max(0, total - fo):.4f}:d={fo}[fadeout]")
        last = "fadeout"
    vmap = ["-map", f"[{last}]"] if vf else ["-map", "0:v"]
    graph = ["-filter_complex", ";".join(vf)] if vf else []
    enc = (["-c:v", "h264_videotoolbox", "-b:v", "6M"] if preview else
           ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high"])
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    note("final encode")
    with atomic(out) as part:  # only a finished encode ever sits at the output path
        ffmpeg(*ins, *graph, *vmap, "-map", "1:a", *enc, "-pix_fmt", "yuv420p",
               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
               "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{total:.4f}", "-movflags", "+faststart", part)
    cuts = [s for s in starts[1:]]
    (out.with_suffix(".cuts.json")).write_text(json.dumps({"timeline": str(tl_path), "starts": starts,
                                                           "clips": [c["src"] for c in clips]}, indent=1))
    return {"out": str(out), "duration": round(total, 3), "clips": len(clips), "cuts": cuts, "size": f"{W}x{H}"}


def verify(path: Path, expect: float | None = None, cuts: list[float] | None = None) -> dict:
    """Deterministic checks a finished file must pass before anyone watches it."""
    path = Path(path)
    p = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,color_primaries,color_transfer,color_space,width,height,r_frame_rate",
             "-of", "json", path])
    st = json.loads(p.stdout)["streams"]
    v = next((s for s in st if s["codec_type"] == "video"), {})
    a = next((s for s in st if s["codec_type"] == "audio"), {})
    vd, ad = float(v.get("duration") or 0), float(a.get("duration") or 0)
    checks = []
    def chk(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
    if not cuts:
        cj = path.with_suffix(".cuts.json")
        if cj.exists():
            cuts = json.loads(cj.read_text())["starts"][1:]
    chk("has audio", bool(a), a.get("codec_type", "none"))
    chk("a/v length match", abs(vd - ad) < 0.1, f"video {vd:.3f}s audio {ad:.3f}s")
    if expect:
        chk("duration", abs(vd - expect) < 0.5, f"{vd:.2f}s vs expected {expect:.2f}s")
    tags = [v.get("color_primaries"), v.get("color_transfer"), v.get("color_space")]
    chk("bt709 tags", all(t == "bt709" for t in tags), tags)
    ld = eyes.loudness(path)
    chk("loudness", ld["lufs"] is not None and -16.5 <= ld["lufs"] <= -12.5, ld)
    chk("true peak", ld["true_peak_db"] is not None and ld["true_peak_db"] <= -0.5, ld["true_peak_db"])
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-vf", "scale=320:-2,blackdetect=d=0.5:pix_th=0.08,freezedetect=n=0.002:d=2.5",
             "-an", "-f", "null", "-"], check=False)
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", r.stderr)
    freezes = re.findall(r"freeze_start: ([\d.]+)", r.stderr)
    # Fades from or to black at the very start or end are deliberate; anything in the middle is not.
    mid = [[float(x), float(y)] for x, y in blacks if float(x) > 0.05 and float(y) < vd - 0.1]
    chk("black stretches mid-film", len(mid) == 0, mid[:10])
    chk("frozen picture (>2.5s, informational for stills)", True, [float(x) for x in freezes][:20])
    tail, before = _tail_db(path, vd)
    chk("ending (last 100 ms as loud as the 3 s before it: the film is cut off, not ended; add fade_out)",
        tail is None or before < -60 or tail < before - 12, {"last_100ms_db": tail, "3s_before_db": before})
    if cuts:
        pops = _pops(path, cuts)
        chk("clicks at cuts (a speech onset or hit can trigger this: look with vid audio before fixing)", not pops, pops[:10])
    return {"file": str(path), "ok": all(c["ok"] for c in checks), "checks": checks}


def _tail_db(path: Path, dur: float) -> tuple:
    """RMS level (dB) of the last 100 ms and of the 3 s before it."""
    import numpy as np
    tmp = Path(tempfile.mkdtemp()) / "t.raw"
    ffmpeg("-ss", f"{max(0, dur - 3.1):.3f}", "-i", path, "-ac", "1", "-ar", "48000", "-f", "f32le", tmp)
    x = np.fromfile(tmp, dtype="<f4")
    if len(x) < 9600:
        return None, None
    db = lambda w: round(float(20 * np.log10(np.sqrt(np.mean(w ** 2)) + 1e-9)), 1)
    return db(x[-4800:]), db(x[:-4800])


def _pops(path: Path, cuts: list[float]) -> list:
    import numpy as np
    tmp = Path(tempfile.mkdtemp()) / "a.raw"
    ffmpeg("-i", path, "-ac", "1", "-ar", "48000", "-f", "f32le", tmp)
    x = np.fromfile(tmp, dtype="<f4")
    out = []
    for c in cuts:
        i = int(c * 48000)
        w = x[max(0, i - 480): i + 480]
        if len(w) < 100:
            continue
        d = np.abs(np.diff(w))
        base = np.median(np.abs(np.diff(x[max(0, i - 24000): i - 960]))) + 1e-4
        if d.max() > 0.25 and d.max() > 40 * base:
            out.append({"t": round(c, 3), "jump": round(float(d.max()), 3)})
    return out
