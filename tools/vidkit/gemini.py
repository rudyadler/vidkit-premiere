"""Gemini as a sub-tool: it watches motion and hears audio, which still frames cannot show.
Its answers are leads to verify with the eyes commands, not verdicts.

Reached through fal's OpenRouter router (billed to fal credit, no daily cap). The direct Gemini key
is on the free tier (20 requests a day per model) and is not used. Time windows and long files are
cut locally into a small proxy first, which is also what keeps the cost down."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .core import cache_dir, ffmpeg, file_key, kind, ledger_append, note, probe

DEFAULT_MODEL = "google/gemini-3.8-flash"
DEEP_MODEL = "google/gemini-3.1-pro-preview"
ROUTER = {"video": "openrouter/router/video", "image": "openrouter/router/vision", "audio": "openrouter/router/audio"}


def _model(m: str) -> str:
    return m if "/" in m else f"google/{m}"


UPLOAD_BYTES = 6.5e6  # per file: the request carries files base64-encoded (a third larger), so two films fit under 20 MB


def proxy(path: Path, a: float | None = None, b: float | None = None, fps: float | None = None,
          budget: float = UPLOAD_BYTES) -> Path:
    """A small H.264 copy of the (windowed) video for upload: at most 960 px wide, sound kept, and sized to
    fit UPLOAD_BYTES so several long films fit in one request (the router refuses bodies over 20 MB).
    With fps set, the clip is retimed so the model's 1 fps sampling sees that many frames per
    source second (a 4x slow-motion copy for fps=4), which is how to make it judge fine motion."""
    path = Path(path)
    k = kind(path)
    info = probe(path)
    small = k == "video" and (info.get("width") or 0) <= 1280 and (info.get("bytes") or 0) < budget
    if a is None and b is None and not fps and (k != "video" or small):
        return path
    d = cache_dir(path, "proxy")
    out = d / f"p4-{a}-{b}-{fps}-{budget / 1e6:g}.{'mp4' if k == 'video' else 'm4a'}"
    if out.exists():
        return out
    # Window limits are input options, so they cut source time even when the copy is retimed.
    args = (["-ss", f"{a}"] if a is not None else []) + (["-t", f"{b - (a or 0)}"] if b is not None else []) + ["-i", path]
    if k == "video":
        secs = ((b if b is not None else info.get("duration") or 0) - (a or 0)) * (fps if fps and fps > 1 else 1)
        # Sound takes 64k, or 32k when 64k would eat more than 40% of the budget (a long film); the rest is picture.
        abps = 64 if secs * 64e3 / 8 < 0.4 * budget else 32
        kbps = max(60, int(budget * 8 / max(secs, 1) / 1000) - abps - 8)
        # The model samples about 1 frame a second, so when bits are short spend them on fewer, better frames, and
        # go to 960 px wide once each frame has the bits for it.
        rate = None if kbps >= 700 or (fps and fps > 1) else 1 if kbps < 250 else 2 if kbps < 450 else 4
        per_frame = kbps / (rate or info.get("fps") or 30)
        vf = f"scale='min({960 if kbps > 700 or per_frame > 90 else 640},iw)':-2"
        af = ["-c:a", "aac", "-b:a", f"{abps}k", "-ac", "1"]
        if fps and fps > 1:  # slowed copy for motion study; its sound would be meaningless
            vf += f",setpts={fps}*PTS"
            af = ["-an"]
        elif rate:
            vf += f",fps={rate}"
        ffmpeg(*args, "-vf", vf, *af, "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-maxrate", f"{kbps}k",
               "-bufsize", f"{kbps * 2}k", out)
    else:
        ffmpeg(*args, "-vn", "-c:a", "aac", "-b:a", "160k", out)
    return out


def reel(paths: list[Path], gap: float = 1.2) -> tuple[Path, str]:
    """Several audio files -> one file with silence between them, plus a map of where each one sits,
    so takes can be compared in a single listening (the router takes one audio file per question)."""
    import hashlib
    import tempfile
    paths = [Path(p) for p in paths]
    h = hashlib.sha1("|".join(f"{file_key(p)}" for p in paths).encode()).hexdigest()[:12]
    out = Path(tempfile.gettempdir()) / f"vid-reel-{h}.m4a"
    lines, t = [], 0.0
    ins, chain = [], []
    for i, p in enumerate(paths):
        d = probe(p).get("duration") or 0
        lines.append(f"{i + 1}. {p.name}: {t:.1f}s to {t + d:.1f}s")
        ins += ["-i", p]
        chain.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad=pad_dur={gap}[a{i}]")
        t += d + gap
    if not out.exists():
        graph = ";".join(chain) + ";" + "".join(f"[a{i}]" for i in range(len(paths))) + f"concat=n={len(paths)}:v=0:a=1[o]"
        ffmpeg(*ins, "-filter_complex", graph, "-map", "[o]", "-c:a", "aac", "-b:a", "160k", out)
    return out, ("The audio is a reel of " + str(len(paths)) + " clips in this order, separated by silence:\n" + "\n".join(lines))


def part_for(path: Path, a: float | None = None, b: float | None = None, fps: float | None = None,
             budget: float = UPLOAD_BYTES) -> dict:
    from . import gen
    path = Path(path)
    k = kind(path)
    src = proxy(path, a, b, fps, budget) if k in ("video", "audio") else path
    return {"kind": k, "url": gen.upload(src), "name": path.name, "window": [a, b]}


def _parse_json(text: str):
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        s = min([i for i in (t.find("{"), t.find("[")) if i >= 0] or [0])
        return json.loads(t[s:])


def generate(parts: list[dict], prompt: str, model: str = DEFAULT_MODEL, as_json: bool = False,
             temperature: float = 0.3, media_resolution: str | None = None, label: str = "ask",
             meta: dict | None = None) -> str:
    """meta, if given, is filled with the call's cost and token counts."""
    from .gen import _fal
    kinds = {p["kind"] for p in parts}
    if len(kinds) > 1:
        raise RuntimeError(f"ask about one kind of media at a time (got {sorted(kinds)}); make separate calls")
    kd = kinds.pop() if kinds else "image"
    args = {"prompt": prompt + ("\n\nReply with JSON only." if as_json else ""), "model": _model(model),
            "temperature": temperature, "max_tokens": 16000, "reasoning": True}
    if parts and kd == "video":
        args["video_urls"] = [p["url"] for p in parts]
    elif parts and kd == "image":
        args["image_urls"] = [p["url"] for p in parts]
    elif parts and kd == "audio":
        args["audio_url"] = parts[0]["url"]
    endpoint = ROUTER[kd] if parts else "openrouter/router/vision"
    fal = _fal()
    t0 = time.time()
    last, res = None, None
    for attempt in range(5):
        try:
            res = fal.subscribe(endpoint, arguments=args, with_logs=False)
            break
        except Exception as e:
            last = e
            if not re.search(r"429|5\d\d|timeout|timed out|temporar|overloaded|connection|rate", str(e), re.I):
                break  # a request error will not fix itself
            time.sleep(min(60, 4 * 2 ** attempt))
    if res is None:
        raise RuntimeError(f"{endpoint} {model} failed: {str(last)[:600]}")
    text = res.get("output") or res.get("text") or ""
    u = res.get("usage") or {}
    if meta is not None:
        meta.update({"cost": u.get("cost"), "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
                     "model": _model(model)})
    ledger_append({"kind": "understand", "endpoint": f"{endpoint}:{_model(model)}", "name": label,
                   "secs": round(time.time() - t0, 1), "cost_est": u.get("cost"),
                   "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
                   "media": [p["name"] for p in parts], "prompt": prompt[:300]})
    if as_json:
        try:
            return json.dumps(_parse_json(text), ensure_ascii=False)
        except (json.JSONDecodeError, ValueError):
            return text
    return text
