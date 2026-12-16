"""How the shots of a rendered edit look next to each other: each shot's brightness and colour, the neighbours where
the light or colour jumps, and the shots anywhere in the film that show the same thing.

Shot boundaries come from the render's `.cuts.json` (written by `vid render`), else from hard-cut detection. Each shot
is sampled at three frames. Likeness is Apple Vision's feature-print distance between the closest pair of frames of two
shots: under about 0.5 is the same view, under about 0.75 the same kind of scene (the same stall, the same waterfall);
unrelated shots mostly sit above 0.8. It is a lead to check on the frames, not a verdict: footage of one place (a coastline) runs close throughout, and two framings of one event can measure far apart.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

from .core import FFMPEG, die, probe

ALIKE = 0.75      # feature-print distance under which two shots read as the same scene
SAME_VIEW = 0.5   # and under which they are nearly the same picture
LIGHT_JUMP = 60   # mean luma (0-255) difference between neighbours that reads as a lurch from dark to bright
COLOUR_JUMP = 45  # red-minus-blue difference between neighbours that reads as warm against cool
SAMPLES = (0.2, 0.5, 0.8)


def _starts(path: Path) -> list[float]:
    side = path.with_suffix(".cuts.json")
    if side.exists():
        return [float(t) for t in json.loads(side.read_text())["starts"]]
    from .eyes import shots
    return [s["start"] for s in shots(path)]


def looks(path: Path) -> dict:
    import cv2
    import numpy as np
    from .library import macsense
    path = Path(path)
    total = probe(path).get("duration") or 0
    if not total:
        die(f"{path} has no duration")
    starts = _starts(path)
    spans = [(a, b) for a, b in zip(starts, starts[1:] + [total]) if b > a]
    with tempfile.TemporaryDirectory() as td:
        frames = []
        for k, (a, b) in enumerate(spans):
            for j, f in enumerate(SAMPLES):
                out = f"{td}/{k:03d}_{j}.jpg"
                subprocess.run([FFMPEG, "-v", "error", "-ss", f"{a + (b - a) * f:.3f}", "-i", str(path), "-frames:v", "1",
                                "-vf", "scale=270:-2", out], check=True)
                frames.append(out)
        rgb = [cv2.imread(f)[..., ::-1].reshape(-1, 3).mean(0) for f in frames]
        printed = json.loads(subprocess.run([macsense(), "prints", *frames], capture_output=True, text=True).stdout)
    n = len(SAMPLES)
    D = np.array([[np.inf if d is None else d for d in row] for row in printed["distances"]])
    shots = []
    for k, (a, b) in enumerate(spans):
        r, g, bl = np.mean(rgb[k * n:(k + 1) * n], axis=0)
        shots.append({"shot": k + 1, "start": round(a, 2), "end": round(b, 2),
                      "brightness": round(float(0.2126 * r + 0.7152 * g + 0.0722 * bl)), "warmth": round(float(r - bl))})
    alike = []
    for i in range(len(spans)):
        for j in range(i + 1, len(spans)):
            d = float(D[i * n:(i + 1) * n, j * n:(j + 1) * n].min())
            if d < ALIKE:
                alike.append({"shots": [i + 1, j + 1], "distance": round(d, 2)})
    alike.sort(key=lambda x: x["distance"])
    jumps = []
    for x, y in zip(shots, shots[1:]):
        light, colour = y["brightness"] - x["brightness"], y["warmth"] - x["warmth"]
        if abs(light) >= LIGHT_JUMP or abs(colour) >= COLOUR_JUMP:
            jumps.append({"shots": [x["shot"], y["shot"]], "brightness": [x["brightness"], y["brightness"]],
                          "warmth": [x["warmth"], y["warmth"]]})
    find = [f"shots {a['shots'][0]} and {a['shots'][1]} look alike (distance {a['distance']}"
            f"{', nearly the same view' if a['distance'] < SAME_VIEW else ''})" for a in alike]
    find += [f"shot {j['shots'][0]} to {j['shots'][1]}: brightness {j['brightness'][0]} to {j['brightness'][1]}, "
             f"warmth {j['warmth'][0]:+d} to {j['warmth'][1]:+d}" for j in jumps]
    return {"file": str(path), "shots": shots, "alike": alike, "jumps": jumps, "findings": find}
