"""The measurable style of an edit: rhythm, pace over time, what the soundtrack is made of, and its look.

Run it on reference films to know what "in the same style" means in numbers, and on your own cut to compare.
Hard cuts only: a dissolve is not counted as a cut.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .core import FFMPEG, cache_dir, probe

SOUND_GROUPS = {
    "music": {"music", "singing", "humming", "whistling"},
    "speech": {"speech", "shout", "yell"},
    "child voice": {"babble", "baby_laughter", "giggling", "baby_crying", "children_shouting", "whimpering"},
    "laughter": {"laughter", "belly_laugh", "chuckle_chortle", "snicker", "giggling", "baby_laughter"},
}


def _shots(path: Path) -> list[float]:
    from . import eyes
    return [x["end"] - x["start"] for x in eyes.shots(path)]


def _sound(path: Path) -> dict:
    """Share of seconds where each group of sounds is heard (Apple's classifier, confidence 0.3 and up)."""
    from .library import macsense
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        if r.returncode or not wav.exists():
            return {}
        out = subprocess.run([macsense(), "sound", str(wav), "1.0"], capture_output=True, text=True).stdout
    per: dict[int, set] = {}
    for line in out.splitlines():
        try:
            j = json.loads(line)
        except json.JSONDecodeError:
            continue
        per.setdefault(int(j["t"]), set()).update(lab for lab, c in j["top"] if c >= 0.3)
    n = max(1, len(per))
    res = {g: round(sum(1 for s in per.values() if s & labs) / n, 2) for g, labs in SOUND_GROUPS.items()}
    res["quiet"] = round(sum(1 for s in per.values() if not s or s <= {"silence"}) / n, 2)
    return res


def _look(path: Path, n: int = 40) -> dict:
    """Average brightness, saturation and warmth over n evenly spaced frames."""
    import numpy as np
    dur = probe(path).get("duration") or 0
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", f"fps={n / max(dur, 1):.4f},scale=160:-2",
                        f"{td}/%04d.png"], check=False)
        from PIL import Image
        ims = [np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) for p in sorted(Path(td).glob("*.png"))]
    if not ims:
        return {}
    x = np.stack(ims)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    mx, mn = x.max(-1), x.min(-1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    return {"brightness": round(float(x.mean() / 255), 2), "saturation": round(float(sat.mean()), 2),
            "warmth_r_minus_b": round(float((r - b).mean() / 255), 3),
            "contrast": round(float(x.mean(-1).std() / 255), 3)}


def profile(path: Path) -> dict:
    import numpy as np
    path = Path(path)
    cf = cache_dir(path, "style") / "profile.json"
    if cf.exists():
        return json.loads(cf.read_text())
    info = probe(path)
    L = np.array(_shots(path))
    starts = np.concatenate([[0], np.cumsum(L)[:-1]]) if len(L) else np.array([])
    dur = float(info.get("duration") or 0)
    pace = []
    for w in range(0, int(dur), 60):
        pace.append(int(((starts >= w) & (starts < w + 60)).sum()))
    rhythm = {}
    if len(L) >= 3:
        rhythm = {"shots": int(len(L)), "mean_s": round(float(L.mean()), 1), "median_s": round(float(np.median(L)), 1),
                  "p10_s": round(float(np.percentile(L, 10)), 1), "p90_s": round(float(np.percentile(L, 90)), 1),
                  "longest_s": round(float(L.max()), 1), "variation_cv": round(float(L.std() / L.mean()), 2),
                  "neighbour_corr": round(float(np.corrcoef(L[:-1], L[1:])[0, 1]), 2),
                  "cuts_per_minute_by_minute": pace}
    res = {"file": str(path), "duration_s": round(dur, 1), "size": f"{info.get('width')}x{info.get('height')}",
           "fps": info.get("fps"), "rhythm": rhythm, "soundtrack_share_of_seconds": _sound(path), "look": _look(path)}
    from .eyes import loudness
    res["loudness"] = loudness(path)
    cf.write_text(json.dumps(res, indent=1))
    return res
