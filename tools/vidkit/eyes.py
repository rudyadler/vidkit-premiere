"""Seeing video as still images a vision model can read.

Every image is at most 2000 px wide (wider is downscaled before the model sees it), carries the
source timestamp burned into each cell, and its approximate token cost is reported.
"""
from __future__ import annotations

import json
import math
import re
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .core import (FFMPEG, cache_dir, die, ffmpeg, fmt_t, kind, note, parse_spec, parse_t, pmap, probe, run)

MAX_W = 2000


def look_path(kind_: str, src: Path | None = None) -> Path:
    """Where review images go when no --out is given: the project's .vid/look/, named by what they show."""
    import time as _t
    d = Path.cwd() / ".vid" / "look"
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{kind_}-{Path(src).stem[:40]}" if src else kind_
    return d / f"{stem}-{_t.strftime('%H%M%S')}.jpg"


def tokens(w: int, h: int) -> int:
    if w > MAX_W:
        h, w = int(h * MAX_W / w), MAX_W
    return math.ceil(w / 28) * math.ceil(h / 28)


def font(size: int):
    for f in ("/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc", "/Library/Fonts/Arial.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def label(img: Image.Image, text: str, size: int | None = None, corner: str = "tl") -> None:
    d = ImageDraw.Draw(img)
    size = size or max(13, img.width // 20)
    f = font(size)
    x0, y0, x1, y1 = d.textbbox((0, 0), text, font=f)
    w, h = x1 - x0 + size // 2, y1 - y0 + size // 2
    x = 0 if corner.endswith("l") else img.width - w
    y = 0 if corner.startswith("t") else img.height - h
    d.rectangle([x, y, x + w, y + h], fill=(0, 0, 0))
    d.text((x + size // 4 - x0, y + size // 4 - y0), text, fill=(255, 225, 0), font=f)


def grab(path: Path, t: float | None, width: int, out: Path, crop: str | None = None, keyframes: bool = False) -> Path:
    """One frame at exactly t (seek per frame: one-pass fps/tile filters mislabel cells). keyframes: the first keyframe
    at or after t instead, decoding one frame rather than the whole GOP (several times cheaper on long-GOP 4K)."""
    if kind(path) == "image":
        im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        if crop:
            x, y, w, h = crop_box(crop, im.width, im.height)
            im = im.crop((x, y, x + w, y + h))
        im = im.resize((width, max(2, round(im.height * width / im.width))), Image.LANCZOS)
        im.save(out, quality=90)
        return out
    vf = []
    if crop:
        info = probe(path)
        x, y, w, h = crop_box(crop, info["width"], info["height"])
        vf.append(f"crop={w}:{h}:{x}:{y}")
    vf += [f"scale={width}:-2:flags=lanczos", "format=yuvj420p"]
    kf = ["-skip_frame", "nokey"] if keyframes else []
    ffmpeg(*kf, "-ss", f"{max(0.0, t):.3f}", "-i", path, "-frames:v", "1", "-vf", ",".join(vf), "-q:v", "3", out, check=False)
    if not out.exists():  # past the last decodable frame: step back
        ffmpeg("-sseof", "-0.2", "-i", path, "-frames:v", "1", "-vf", ",".join(vf), "-q:v", "3", out, check=False)
    return out


def crop_box(spec: str, W: int, H: int) -> tuple[int, int, int, int]:
    """'x,y,w,h' in pixels or as fractions of the frame (all values <= 1)."""
    v = [float(x) for x in spec.split(",")]
    if all(x <= 1 for x in v):
        v = [v[0] * W, v[1] * H, v[2] * W, v[3] * H]
    x, y, w, h = (int(round(a)) for a in v)
    w, h = min(w, W - x), min(h, H - y)
    return x, y, w - w % 2, h - h % 2


def tile(cells: list[tuple[Path, str]], cols: int, out: Path, width: int = MAX_W, bg=(24, 24, 24), *, filenames_below=False) -> dict:
    ims = [Image.open(p).convert("RGB") for p, _ in cells]
    if not ims:
        die("nothing to tile")
    cw = width // cols
    # One cell shape for the whole sheet, from the typical frame: a portrait clip among landscape ones is fitted
    # inside its cell instead of stretching every row to its height.
    aspect = sorted(im.height / im.width for im in ims)[len(ims) // 2]
    ch = round(cw * aspect)
    rows = math.ceil(len(ims) / cols)
    if filenames_below:
        ch = round(cw * 0.80)
    footer = 52 if filenames_below else 0
    gutter = 10 if filenames_below else 0
    sheet = Image.new("RGB", (cw * cols, (ch + footer) * rows), bg)
    for i, (im, (_, text)) in enumerate(zip(ims, cells)):
        k = min((cw - 2*gutter) / im.width, (ch - gutter) / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        cell = Image.new("RGB", (cw, ch), bg)
        cell.paste(im, ((cw - im.width) // 2, (ch - im.height) // 2))
        if text and not filenames_below:
            label(cell, text)
        x, y = (i % cols) * cw, (i // cols) * (ch + footer)
        sheet.paste(cell, (x, y))
        if filenames_below:
            draw = ImageDraw.Draw(sheet)
            size = min(22, max(12, cw // 22))
            while size > 6 and draw.textlength(text, font=font(size)) > cw - 16:
                size -= 1
            draw.text((x + cw // 2, y + ch + 17), text, font=font(size),
                      fill=(245, 245, 245), anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return {"image": str(out), "size": f"{sheet.width}x{sheet.height}", "tokens": tokens(sheet.width, sheet.height)}


def short(path: Path, n: int = 18) -> str:
    s = path.stem
    return s if len(s) <= n else s[: n - 7] + "…" + s[-6:]


def plan(files: list[dict], every: float | None, n: int | None, cap: int) -> list[tuple[int, float | None]]:
    """Sample all files as one continuous timeline (footage-style). Images are one cell each.
    Every video gets at least its midpoint so no file is silently skipped."""
    vids = [f for f in files if f["kind"] == "video"]
    total = sum(f["b"] - f["a"] for f in vids)
    if n and total:
        every = total / n
    every = every or (total / 24 if total else 1)
    picks: list[tuple[int, float | None]] = []
    cur = every / 2
    while cur < total and len(picks) < cap:
        el = 0.0
        for i, f in enumerate(files):
            if f["kind"] != "video":
                continue
            span = f["b"] - f["a"]
            if cur < el + span:
                picks.append((i, round(f["a"] + cur - el, 2)))
                break
            el += span
        cur += every
    have = {i for i, _ in picks}
    for i, f in enumerate(files):
        if f["kind"] == "image":
            picks.append((i, None))
        elif f["kind"] == "video" and i not in have:
            picks.append((i, round((f["a"] + f["b"]) / 2, 2)))
    picks.sort(key=lambda p: (p[0], p[1] or 0))
    return picks, every


def expand(specs: list[str]) -> list[dict]:
    """Files, folders (recursive) and file@start-end windows -> [{path, kind, a, b}]."""
    out = []
    for spec in specs:
        p, a, b = parse_spec(spec)
        if p.is_dir():
            for q in sorted(p.rglob("*")):
                if q.is_file() and not q.name.startswith(".") and kind(q) in ("video", "image"):
                    out.append({"path": q})
            continue
        if not p.exists():
            die(f"no such file: {p}")
        out.append({"path": p, "a": a, "b": b})
    infos = pmap(lambda f: probe(f["path"]), out, 12)
    for f, info in zip(out, infos):
        f["kind"] = info["kind"]
        dur = info.get("duration") or 0
        f["a"] = f.get("a") or 0.0
        f["b"] = min(f.get("b") or dur, dur) if dur else 0.0
        f["info"] = info
    return [f for f in out if f["kind"] in ("video", "image")]


def auto_cols(count: int, aspect: float, lo: int = 3, hi: int = 10) -> int:
    """Columns that keep a sheet of `count` cells (cell height/width = aspect) near square, so it is
    not downscaled below the 2000 px the reader sees."""
    return max(lo, min(hi, math.ceil(math.sqrt(count * aspect))))


def sheet(specs: list[str], every: float | None = None, n: int | None = None, cols: int | None = None,
          per_sheet: int = 36, width: int = MAX_W, out: str | None = None, cap: int = 400,
          names: bool | None = None, keyframes: bool = False, filenames_below: bool = False) -> dict:
    files = expand(specs)
    if not files:
        die("no video or image files found")
    picks, every = plan(files, every, n, cap)
    names = len(files) > 1 if names is None else names
    tmp = Path(tempfile.mkdtemp(prefix="vid-sheet-"))
    if not cols:
        asp = [f["info"].get("height", 9) / max(1, f["info"].get("width", 16)) for f in files if f["info"].get("width")]
        cols = auto_cols(min(len(picks), per_sheet), sorted(asp)[len(asp) // 2] if asp else 0.5625)
    cw = width // cols

    def one(k):
        i, t = picks[k]
        f = files[i]
        return grab(f["path"], t, cw, tmp / f"{k:04d}.jpg", keyframes=keyframes)

    frames = pmap(one, range(len(picks)), 8)
    cells = []
    for (i, t), fp in zip(picks, frames):
        f = files[i]
        tag = (short(f["path"], 24) + (" " if t is not None else "") if names or t is None else "") + (fmt_t(t) if t is not None else "")
        if filenames_below:
            tag = f["path"].name + (f"  {fmt_t(t)}" if t is not None else "")
        cells.append({"file": str(f["path"]), "t": t, "frame": str(fp), "label": tag})
    base = Path(out) if out else look_path("sheet", files[0]["path"] if len(files) == 1 else None)
    sheets = []
    for s in range(0, len(cells), per_sheet):
        chunk = cells[s: s + per_sheet]
        dest = base if len(cells) <= per_sheet else base.with_name(f"{base.stem}-{s // per_sheet + 1}{base.suffix}")
        r = tile([(Path(c["frame"]), c["label"]) for c in chunk], cols, dest, width, filenames_below=filenames_below)
        r["cells"] = [{"i": s + j, "file": c["file"], "t": c["t"]} for j, c in enumerate(chunk)]
        sheets.append(r)
    total = sum(f["b"] - f["a"] for f in files if f["kind"] == "video")
    return {"files": len(files), "video_seconds": round(total, 1), "every": round(every, 3),
            "cells": len(cells), "sheets": sheets, "tokens": sum(s["tokens"] for s in sheets)}


def strip(path: Path, at: float, span: float = 1.0, fps: float | None = None, cols: int = 6,
          diff: bool = False, width: int = MAX_W, out: str | None = None) -> dict:
    """Dense frames around one moment, at native fps by default, optionally with a motion-difference row."""
    info = probe(path)
    fps = fps or info.get("fps") or 24
    a = max(0.0, at - span / 2)
    count = max(2, min(48, round(span * fps)))
    times = [a + k / fps for k in range(count)]
    tmp = Path(tempfile.mkdtemp(prefix="vid-strip-"))
    cw = width // cols
    src = tmp / "%04d.jpg"
    ffmpeg("-ss", f"{a:.3f}", "-i", path, "-frames:v", count, "-vf",
           f"fps={fps},scale={cw}:-2:flags=lanczos,format=yuvj420p", "-q:v", "3", src)
    frames = sorted(tmp.glob("*.jpg"))
    if diff and len(frames) > 13:  # keep frames plus their differences legible
        frames, times = frames[::2], times[::2]
    cells = [(f, fmt_t(times[k], 2)) for k, f in enumerate(frames)]
    if diff and len(frames) > 1:
        ims = [Image.open(f).convert("L") for f in frames]
        for k in range(1, len(ims)):
            import numpy as np
            d = np.abs(np.asarray(ims[k], dtype=np.int16) - np.asarray(ims[k - 1], dtype=np.int16))
            d = np.clip(d * 4, 0, 255).astype("uint8")
            dp = tmp / f"d{k:04d}.jpg"
            Image.fromarray(d).convert("RGB").save(dp)
            cells.append((dp, f"Δ {fmt_t(times[k], 2)}"))
    dest = Path(out) if out else look_path(f"strip{at:.1f}", path)
    r = tile(cells, cols, dest, width)
    r.update({"from": round(a, 3), "fps": fps, "frames": len(frames)})
    return r


def crop(path: Path, box: str, at: list[float], width: int = MAX_W, out: str | None = None) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="vid-crop-"))
    cols = min(len(at), 3)
    cw = width // cols
    frames = pmap(lambda k: grab(path, at[k], cw, tmp / f"{k}.jpg", crop=box), range(len(at)))
    dest = Path(out) if out else look_path("crop", path)
    return tile([(f, fmt_t(t, 2)) for f, t in zip(frames, at)], cols, dest, width)


def frame_diffs(path: Path) -> tuple[list[float], float]:
    """Mean colour change between consecutive frames (160x90 HSV), one value per frame; cached."""
    cf = cache_dir(path, "shots") / "diffs-v2.json"
    if cf.exists():
        j = json.loads(cf.read_text())
        return j["d"], j["fps"]
    import subprocess
    import cv2
    import numpy as np
    fps = probe(path).get("fps") or 24
    W, H = 160, 90
    p = subprocess.Popen([FFMPEG, "-hide_banner", "-loglevel", "error", "-hwaccel", "videotoolbox", "-i", str(path),
                          "-an", "-vf", f"scale={W}:{H}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE)
    d, prev, size = [0.0], None, W * H * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        g = cv2.cvtColor(np.frombuffer(buf, np.uint8).reshape(H, W, 3), cv2.COLOR_RGB2HSV).astype("float32")
        if prev is not None:
            # A change into or out of near-black is a fade, not a cut: count only what both frames show.
            dark = min(float(g[..., 2].mean()), float(prev[..., 2].mean())) < 40
            d.append(0.0 if dark else round(float(np.abs(g - prev).mean()), 2))
        prev = g
    p.wait()
    cf.write_text(json.dumps({"d": d, "fps": fps}))
    return d, fps


def shots(path: Path, threshold: float = 25.0, ratio: float = 6.0) -> list[dict]:
    """Shot boundaries from frame-to-frame change against the local typical change. Catches cuts of any
    length, including the one- and two-frame flashes generated clips sometimes open or close with, which
    minimum-shot-length detectors throw away. Shots under 0.25 s are marked as flashes."""
    import numpy as np
    d, fps = frame_diffs(path)
    n = len(d)
    cuts = []
    for i in range(1, n):
        lo, hi = max(1, i - 12), min(n, i + 13)
        around = [d[k] for k in range(lo, hi) if k != i]
        base = float(np.median(around)) if around else 0.0
        if d[i] > threshold and d[i] > ratio * base + 3:
            cuts.append(i)
    bounds = [0] + cuts + [n]
    out = []
    for k in range(len(bounds) - 1):
        a, b = bounds[k], bounds[k + 1]
        sh = {"i": k, "start": round(a / fps, 3), "end": round(b / fps, 3), "frames": b - a}
        if k:
            sh["cut_score"] = d[a]
        if (b - a) / fps < 0.25:
            sh["flash"] = True
        out.append(sh)
    return out


def shots_sheet(path: Path, shot_list: list[dict], out: str | None = None, cols: int = 6) -> dict:
    """First, middle and last frame of every shot: catches identity drift and flash frames."""
    tmp = Path(tempfile.mkdtemp(prefix="vid-shots-"))
    picks = []
    for s in shot_list:
        a, b = s["start"], s["end"]
        e = min(0.08, (b - a) / 4)
        picks += [(s["i"], a + e, "a"), (s["i"], (a + b) / 2, "m"), (s["i"], b - e, "z")]
    cols = 6 if len(picks) > 9 else 3
    cw = MAX_W // cols
    frames = pmap(lambda k: grab(path, picks[k][1], cw, tmp / f"{k:04d}.jpg"), range(len(picks)))
    dest = Path(out) if out else look_path("shots", path)
    r = tile([(f, f"#{i} {tag} {fmt_t(t)}") for f, (i, t, tag) in zip(frames, picks)], cols, dest)
    return r


def loudness(path: Path, a: float | None = None, b: float | None = None) -> dict:
    args = []
    if a:
        args += ["-ss", f"{a}"]
    args += ["-i", path]
    if b:
        args += ["-t", f"{b - (a or 0)}"]
    p = run([FFMPEG, "-hide_banner", "-nostats", *args, "-af", "ebur128=peak=true", "-f", "null", "-"], check=False)
    txt = p.stderr
    def grab_v(pat):
        m = re.findall(pat, txt)
        return float(m[-1]) if m else None
    return {"lufs": grab_v(r"I:\s+(-?[\d.]+) LUFS"), "lra": grab_v(r"LRA:\s+(-?[\d.]+) LU"),
            "true_peak_db": grab_v(r"Peak:\s+(-?[\d.]+) dBFS")}


def silences(path: Path, db: float = -35, min_s: float = 0.3, a: float | None = None, b: float | None = None) -> list:
    args = (["-ss", f"{a}"] if a else []) + ["-i", path] + (["-t", f"{b - (a or 0)}"] if b else [])
    p = run([FFMPEG, "-hide_banner", "-nostats", *args, "-af", f"silencedetect=n={db}dB:d={min_s}", "-f", "null", "-"], check=False)
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", p.stderr)]
    en = [float(x) for x in re.findall(r"silence_end: (-?[\d.]+)", p.stderr)]
    off = a or 0
    return [[round(s + off, 3), round(e + off, 3)] for s, e in zip(st, en + [None] * (len(st) - len(en))) if e is not None]


def audio_view(path: Path, a: float = 0, b: float | None = None, marks: list[float] | None = None,
               out: str | None = None) -> dict:
    """Waveform over a log spectrogram with an absolute time axis and red marker lines (cuts, beats)."""
    dur = probe(path).get("duration") or 0
    b = min(b or a + 30, dur) if dur else (b or a + 30)
    W = MAX_W
    tmp = Path(tempfile.mkdtemp(prefix="vid-audio-"))
    ffmpeg("-ss", f"{a}", "-t", f"{b - a}", "-i", path, "-filter_complex",
           f"aformat=channel_layouts=mono,showwavespic=s={W}x240:colors=0x66ddff:scale=sqrt", "-frames:v", "1", tmp / "w.png")
    ffmpeg("-ss", f"{a}", "-t", f"{b - a}", "-i", path, "-lavfi",
           f"aformat=channel_layouts=mono,showspectrumpic=s={W}x300:legend=0:scale=log:fscale=log:color=magma:stop=12000",
           "-frames:v", "1", tmp / "s.png")
    w = Image.open(tmp / "w.png").convert("RGB").resize((W, 240))
    s = Image.open(tmp / "s.png").convert("RGB").resize((W, 300))
    axis_h = 34
    img = Image.new("RGB", (W, 240 + 300 + axis_h), (12, 12, 12))
    img.paste(w, (0, 0))
    img.paste(s, (0, 240))
    d = ImageDraw.Draw(img)
    f = font(18)
    span = b - a
    step = next(x for x in (0.25, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300) if span / x <= 16)
    t = math.ceil(a / step) * step
    while t <= b:
        x = int((t - a) / span * W)
        d.line([x, 0, x, 540], fill=(70, 70, 70), width=1)
        d.text((x + 3, 545), fmt_t(t, 2 if step < 1 else 1), fill=(220, 220, 220), font=f)
        t += step
    for m in marks or []:
        if a <= m <= b:
            x = int((m - a) / span * W)
            d.line([x, 0, x, 540], fill=(255, 40, 40), width=2)
    dest = Path(out) if out else look_path(f"audio{a:.0f}", path)
    img.save(dest, quality=90)
    return {"image": str(dest), "size": f"{img.width}x{img.height}", "tokens": tokens(img.width, img.height),
            "from": a, "to": b, "loudness": loudness(path, a, b), "silences": silences(path, a=a, b=b)}


def compare(a: Path, b: Path, at: list[float], out: str | None = None) -> dict:
    """Two takes (or before/after) side by side at the same timestamps: A row, B row."""
    tmp = Path(tempfile.mkdtemp(prefix="vid-cmp-"))
    cols = len(at)
    cw = MAX_W // cols
    fa = pmap(lambda k: grab(a, at[k], cw, tmp / f"a{k}.jpg"), range(cols))
    fb = pmap(lambda k: grab(b, at[k], cw, tmp / f"b{k}.jpg"), range(cols))
    cells = [(f, f"A {fmt_t(t)}") for f, t in zip(fa, at)] + [(f, f"B {fmt_t(t)}") for f, t in zip(fb, at)]
    dest = Path(out) if out else look_path("compare", a)
    r = tile(cells, cols, dest)
    r.update({"A": str(a), "B": str(b)})
    return r


def landings(path: Path, box: tuple[float, float, float, float] = (0, 1, 0, 0.9), rise: float = 8.0) -> dict:
    """Times a character lands from a jump, measured from pixels (for placing hoof or footstep effects).
    Pixels of a warm orange/tan body colour inside box (x0, x1, y0, y1 as fractions; the default leaves out the
    bottom tenth, where foreground flowers sit) give a vertical centre of mass per frame. A jump lifts it at
    least `rise` rows (of 180) above its resting line for at least 0.2 s; the landing is the first frame after
    that where the body is back at its resting height (not where it crosses the jump threshold on the way down,
    which is still mid-descent). Keep the sun and orange or pink skies out of the box. Checked against a frame
    strip on gen-06 s21-t2: all five landings match its hand-checked times (2.29, 3.12, 4.00, 4.71, 5.62) within 0.05 s."""
    import subprocess
    import numpy as np
    W, H = 320, 180
    fps = probe(path).get("fps") or 24
    raw = subprocess.run([FFMPEG, "-v", "quiet", "-i", str(path), "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(int)
    r, g, b = fr[..., 0], fr[..., 1], fr[..., 2]
    x0, x1, y0, y1 = box
    inside = np.zeros((H, W), bool)
    inside[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = True
    mask = (r > 140) & (r - b > 70) & (g > 70) & (g < 175) & (r - g > 25) & inside
    counts = mask.sum(axis=(1, 2))
    if (counts > 30).sum() == 0:
        die("no body-coloured pixels in the box: this detector is tuned for orange-brown characters")
    ys = np.arange(H)[:, None]
    cy = np.array([(ys * m).sum() / c if c > 30 else np.nan for m, c in zip(mask, counts)])
    cy = np.where(np.isnan(cy), np.nanmedian(cy), cy)
    k = np.convolve(cy, np.ones(3) / 3, "same")
    rest = float(np.percentile(k, 85))
    out, up, start = [], False, 0
    for i, a in enumerate(k < rest - rise):
        if a and not up:
            up, start = True, i
        elif not a and up:
            up = False
            if i - start >= 5:  # at least ~0.2 s in the air: a jump, not a crouch
                j = i
                while j < min(len(k) - 1, i + int(fps // 2)) and k[j] < rest - 1.5:
                    j += 1  # still descending: walk on to the frame the body is back at rest
                out.append({"t": round(j / fps, 2), "air_s": round((j - start) / fps, 2)})
    return {"file": str(path), "landings": out, "rest_row": round(rest, 1), "highest_row": round(float(k.min()), 1),
            "note": "verify one with vid strip --at <t>"}
