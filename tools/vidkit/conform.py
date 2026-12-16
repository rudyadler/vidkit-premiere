"""Conform: find where each shot of a finished edit came from in a library of raw clips.

For every shot of the edit (hard cuts from eyes.shots), its middle frame is matched against keyframes of every
library file by a tiny grayscale thumbnail (normalised correlation, so exposure and grade changes matter little),
then refined at full frame rate around the best hit. The result is the edit as a list of (source file, in, out),
which is what an editor chose from what they had: the most direct evidence of their taste.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .core import FFMPEG, cache_dir, die, note, pmap, probe

TW, TH = 48, 27  # thumbnail size; small enough to be exposure- and crop-tolerant, large enough to tell shots apart


def _thumbs(path: Path, keyframes_only: bool, start: float | None = None, dur: float | None = None):
    """(times, features) for frames of a file: keyframes only (fast) or every frame in a window."""
    import numpy as np
    args = [FFMPEG, "-v", "info", "-nostats"]  # showinfo prints each frame's time at info level
    if keyframes_only:
        args += ["-skip_frame", "nokey"]
    if start is not None:
        args += ["-ss", f"{max(0.0, start):.3f}"]
    args += ["-i", str(path)]
    if dur is not None:
        args += ["-t", f"{dur:.3f}"]
    args += ["-an", "-vf", f"scale={TW}:{TH}:flags=area,format=gray,showinfo", "-fps_mode", "passthrough",
             "-f", "rawvideo", "-"]
    p = subprocess.run(args, capture_output=True)
    raw = np.frombuffer(p.stdout, np.uint8)
    n = len(raw) // (TW * TH)
    times = []
    for line in p.stderr.decode(errors="ignore").splitlines():
        if "pts_time:" in line:
            times.append(float(line.split("pts_time:")[1].split()[0]))
    n = min(n, len(times))
    x = raw[: n * TW * TH].reshape(n, TW * TH).astype("float32")
    x -= x.mean(axis=1, keepdims=True)
    x /= np.linalg.norm(x, axis=1, keepdims=True) + 1e-6
    off = start or 0.0
    return [t + off for t in times[:n]], x


def index(path: Path):
    """Keyframe thumbnails of one library file, cached."""
    import numpy as np
    cf = cache_dir(path, "conform") / "keys-v2.npz"
    if cf.exists():
        z = np.load(cf)
        return list(z["t"]), z["x"]
    info = probe(path)
    if not info.get("width"):  # audio only, such as a song iMovie keeps as .mov
        return [], np.zeros((0, TW * TH), np.float32)
    t, x = _thumbs(path, True)
    if not len(t) and info.get("duration", 0) > 1:
        die(f"no frames read from {path}")
    np.savez(cf, t=np.array(t), x=x)
    return t, x


def conform(edit: Path, library: list[Path], min_score: float = 0.80) -> dict:
    import numpy as np
    from . import eyes
    if not library:
        die("no library files given")
    shots = eyes.shots(edit)
    note(f"{len(shots)} shots in the edit; indexing {len(library)} library files")
    idx = pmap(lambda f: (f, *index(f)), library, 6)
    lib = [(f, t, x) for f, t, x in idx if len(t)]
    allx = np.concatenate([x for _, _, x in lib]) if lib else None
    owner = [(i, k) for i, (_, t, _) in enumerate(lib) for k in range(len(t))]

    def one(sh):
        mid = (sh["start"] + sh["end"]) / 2
        _, q = _thumbs(edit, False, mid, 0.05)
        if not len(q):
            return {**sh, "match": None}
        s = allx @ q[0]
        best = int(s.argmax())
        fi, k = owner[best]
        f, t, _ = lib[fi]
        coarse = float(s[best])
        # refine at full frame rate within the keyframe interval around the hit
        lo = t[k - 1] if k > 0 else t[k] - 1.0
        hi = t[k + 1] if k + 1 < len(t) else t[k] + 1.0
        ft, fx = _thumbs(f, False, lo, hi - lo)
        if len(ft):
            fs = fx @ q[0]
            j = int(fs.argmax())
            src_t, score = ft[j], float(fs[j])
        else:
            src_t, score = t[k], coarse
        if score < min_score:
            return {**sh, "match": None, "best_score": round(score, 3)}
        dur = sh["end"] - sh["start"]
        a = src_t - dur / 2
        return {**sh, "match": {"file": str(f), "in": round(max(0.0, a), 2), "out": round(a + dur, 2),
                                "score": round(score, 3)}}

    res = pmap(one, shots, 6)
    used = sorted({r["match"]["file"] for r in res if r.get("match")})
    lib_secs = sum(probe(f).get("duration", 0) for f in library)
    edit_secs = probe(edit).get("duration", 0)
    matched = sum(r["end"] - r["start"] for r in res if r.get("match"))
    return {"edit": str(edit), "shots": len(res), "matched_shots": sum(1 for r in res if r.get("match")),
            "matched_seconds": round(matched, 1), "edit_seconds": round(edit_secs, 1),
            "library_files": len(library), "files_used": len(used), "library_seconds": round(lib_secs, 1),
            "shooting_ratio": round(lib_secs / matched, 1) if matched else None, "list": res}


def cmd(edit: str, library: list[str], out: str | None, min_score: float) -> dict:
    from .core import kind
    files: list[Path] = []
    for x in library:
        p = Path(x).expanduser()
        if p.is_dir():
            files += sorted(q for q in p.rglob("*") if q.is_file() and kind(q) == "video")
        elif p.exists():
            files.append(p)
    r = conform(Path(edit).expanduser(), files, min_score)
    if out:
        Path(out).write_text(json.dumps(r, indent=1))
    return r
