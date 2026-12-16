"""Where to put a crop window on a clip so its subject stays in frame: landscape footage into a vertical reel, or any
change of aspect. Apple Vision looks at frames across the range for faces; where there are none, for people (whole
bodies, seen from any side); where there are none of those, for the objects that stand out (a bridge, a waterfall, a
plate). The answer is a crop centre (or a slow glide between two) as the clip's `focus` and `focus_to` for vid
timelines, the same as `center` and `center_to` in fractions of the source frame, plus how much of the time the
subject fits in the window. `figures_seen_share` is the share of frames where scene classification is sure people are
there at all, which counts the small or turned-away figures (a walker far down a beach) that no detector boxes.
`sky_seen_share`, `sunset_seen_share` and `night_sky_seen_share` say how much of the range shows sky, a sunset or
sunrise sky, and a night sky: the light a viewer sees, which the clock cannot tell (an underground platform at noon).

When the subject is wider than the window (two people at either side of a landscape frame, a bridge seen whole), no
crop keeps it all: the report says so, and the choice is the editor's (pick part of it, use another moment, or
letterbox).
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .core import FFMPEG, die, kind, probe

SUBJECTS = ("faces", "people", "salient")
FIGURES = 0.2  # scene classification's "people" over this means someone is there: empty landscapes score under 0.1
# Scene classification's sky labels over these mean the frame shows sky, a sunset (or sunrise) sky, a night sky. On the
# test library and a 1282-item personal one, daytime frames score at most 0.014 for a sunset and 0.031 for a night sky;
# a pink keyhole-arch sunset 0.07, a blue-hour street 0.24, night streets 0.09-0.9.
SKY, SUNSET, NIGHT_SKY = 0.1, 0.05, 0.05


def _subjects(path: Path, a: float, b: float, step: float) -> list[tuple[float, dict]]:
    """Per sampled frame, the boxes of each kind of subject as (x, y, w, h) fractions with the origin at the top left."""
    from .library import macsense
    out = []
    with tempfile.TemporaryDirectory() as td:
        grab = (["-i", str(path), "-frames:v", "1", "-vf", "scale=640:-2"] if kind(path) == "image"  # a photo is one sample
                else ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(path), "-vf", f"fps=1/{step},scale=640:-2"])
        subprocess.run([FFMPEG, "-v", "error", *grab, f"{td}/%05d.jpg"], check=True)
        imgs = sorted(Path(td).glob("*.jpg"))
        if not imgs:
            return []
        txt = subprocess.run([macsense(), "frames", "--subjects", *map(str, imgs)], capture_output=True, text=True).stdout
        for line in txt.splitlines():
            try:
                j = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = a + (int(Path(j["path"]).stem) - 1) * step
            # Vision boxes are normalised with the origin at the bottom left
            flip = lambda bx: (bx[0], 1 - bx[1] - bx[3], bx[2], bx[3])
            sky = j.get("sky", {})
            out.append((t, {**{k: [flip(o["box"]) for o in j.get(k, [])] for k in SUBJECTS}, "figures": j.get("figures", 0) >= FIGURES,
                            "sky": sky.get("sky", 0) >= SKY, "sunset": sky.get("sunset", 0) >= SUNSET,
                            "night_sky": sky.get("sky", 0) >= SKY and sky.get("night", 0) >= NIGHT_SKY}))
    return sorted(out)


def sky(paths: list[Path]) -> list[dict]:
    """What each picture shows of the sky, by the same scene labels and lines as a reframed range: sky, a sunset or
    sunrise sky, a night sky. One Vision pass over all of them; a picture that fails to read is left out."""
    from .library import macsense
    txt = subprocess.run([macsense(), "frames", "--subjects", *map(str, paths)], capture_output=True, text=True).stdout
    out = []
    for line in txt.splitlines():
        j = json.loads(line)
        if "sky" not in j:
            continue
        s = j["sky"]
        out.append({"path": j["path"], "sky": s["sky"] >= SKY, "sunset": s["sunset"] >= SUNSET,
                    "night_sky": s["sky"] >= SKY and s["night"] >= NIGHT_SKY})
    return out


def _aim(kind: str, boxes: list, wh: float) -> tuple[float, float, float, float] | None:
    """The span (x0, x1) of the boxes that matter in one frame and the point to centre on."""
    if not boxes:
        return None
    big = max(boxes, key=lambda f: f[2] * f[3])
    keep = [f for f in boxes if f[2] * f[3] >= 0.25 * big[2] * big[3]]  # small ones are background
    x0, x1 = min(f[0] for f in keep), max(f[0] + f[2] for f in keep)
    y0, y1 = min(f[1] for f in keep), max(f[1] + f[3] for f in keep)
    # faces: a little below centre in the window, where eyes sit in a portrait frame; people: their upper body
    y = {"faces": (y0 + y1) / 2 + 0.1 * wh, "people": y0 + 0.35 * (y1 - y0)}.get(kind, (y0 + y1) / 2)
    return x0, x1, (x0 + x1) / 2, y


def reframe(path: Path, a: float, b: float, aspect: float = 9 / 16, step: float = 0.5) -> dict:
    import numpy as np
    from .editcheck import _fast
    path = Path(path)
    info = probe(path)
    if not info.get("width"):
        die(f"{path} has no picture")
    src = _fast(path)  # the library proxy when there is one: same framing and timing, a fraction of the decode
    sw, sh = info["width"], info["height"]
    if info.get("rotation") in (90, -90, 270):
        sw, sh = sh, sw
    # crop window as a fraction of the source frame
    if sw / sh > aspect:
        ww, wh = aspect * sh / sw, 1.0
    else:
        ww, wh = 1.0, sw / aspect / sh
    samples = _subjects(src, a, b, step)
    if not samples:
        die("no frames read in that range")
    # the first kind of subject seen in at least a third of the frames (or at all) is what the crop follows
    seen_in = {k: sum(bool(s[k]) for _, s in samples) / len(samples) for k in SUBJECTS}
    kind = next((k for k in SUBJECTS if seen_in[k] >= 1 / 3), None) or next((k for k in SUBJECTS if seen_in[k]), None)
    pts, fit, spans = [], 0, []
    for t, s in samples:
        aim = _aim(kind, s[kind], wh) if kind else None
        if not aim:
            continue
        x0, x1, x, y = aim
        fit += (x1 - x0) <= ww
        spans.append(x1 - x0)
        pts.append((t, x, y))
    res = {"file": str(path), "in": a, "out": b, "aspect": round(aspect, 4), "window": [round(ww, 3), round(wh, 3)],
           "samples": len(samples), "subject": kind or "none", "subject_seen_share": round(seen_in[kind], 2) if kind else 0,
           "subject_width": round(float(np.median(spans)), 3) if spans else None,
           "subject_fits_share": round(fit / len(pts), 2) if pts else 0,
           **{f"{k}_seen_share": round(sum(s[k] for _, s in samples) / len(samples), 2) for k in ("figures", "sky", "sunset", "night_sky")}}
    clamp = lambda v, w: float(min(max(v, w / 2), 1 - w / 2))
    # vid places a cover crop by its share of the slack: 0 = against the left/top edge, 1 = the right/bottom
    slack = lambda v, w: round((v - w / 2) / (1 - w), 3) if w < 0.999 else 0.5
    centre = lambda x, y: [round(clamp(x, ww), 3), round(clamp(y, wh), 3)]
    if not pts:
        res["focus"], res["center"] = [0.5, 0.5], [0.5, 0.5]
        res["advice"] = "nothing stands out: the crop stays centred; look at the frames before using this framing"
        return res
    X = np.array([p[1] for p in pts]); Y = np.array([p[2] for p in pts])
    n = max(1, len(pts) // 3)
    xa, xb = clamp(np.median(X[:n]), ww), clamp(np.median(X[-n:]), ww)
    ya, yb = clamp(np.median(Y[:n]), wh), clamp(np.median(Y[-n:]), wh)
    spread = float(np.percentile(X, 90) - np.percentile(X, 10))
    if abs(xb - xa) < 0.1 * ww and abs(yb - ya) < 0.1 * wh:
        xm, ym = clamp(np.median(X), ww), clamp(np.median(Y), wh)
        res["focus"], res["center"] = [slack(xm, ww), slack(ym, wh)], centre(xm, ym)
    else:
        res["focus"], res["focus_to"] = [slack(xa, ww), slack(ya, wh)], [slack(xb, ww), slack(yb, wh)]
        res["center"], res["center_to"] = centre(xa, ya), centre(xb, yb)
    adv = []
    if kind != "faces":
        adv.append(f"no faces; following {'the people' if kind == 'people' else 'what stands out'} instead")
    if seen_in[kind] < 0.6:
        adv.append(f"the subject is found in only {seen_in[kind]:.0%} of the range")
    if res["subject_fits_share"] < 0.7:
        adv.append(f"the subject is often wider ({res['subject_width']:.0%} of the frame) than the window "
                   f"({ww:.0%}): no single crop holds it all; frame the part that matters, or choose another shot")
    if spread > ww * 0.8:
        adv.append("the subject crosses more of the frame than one glide follows: split the shot or shorten it")
    res["subject_x_spread"] = round(spread, 3)
    res["advice"] = "; ".join(adv) or "the subject stays inside the window"
    return res


def cmd(spec: str, aspect: str, step: float) -> dict:
    from .core import parse_spec
    p, a, b = parse_spec(spec)
    dur = probe(p).get("duration") or 0
    w, h = (float(x) for x in aspect.split(":"))
    return reframe(p, a or 0.0, b if b is not None else dur, w / h, step)
