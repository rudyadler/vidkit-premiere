"""Paid generation through fal: one call path for every model, so every call is uploaded once,
priced, saved beside its output with full arguments, and ledgered for later projects to learn from."""
from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path

import httpx

from .core import CACHE, HOME, die, key, ledger_append, ledger_rows, note, pmap, probe, project_of, sha1_file

_lock = threading.Lock()
UPLOADS = CACHE / "fal-uploads.json"


def _fal():
    os.environ.setdefault("FAL_KEY", key("FAL_KEY"))
    import fal_client
    return fal_client


def _read_uploads() -> dict:
    """The upload cache, tolerating a file another vid process was writing (or once half-wrote): keep what parses."""
    if not UPLOADS.exists():
        return {}
    text = UPLOADS.read_text()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            return json.JSONDecoder().raw_decode(text)[0]  # a longer stale tail after a shorter rewrite
        except json.JSONDecodeError:
            return {}


def upload(path: Path) -> str:
    """Local file -> fal URL, cached by content hash. Several vid processes share the cache file, so it is
    rewritten atomically (temp file + rename); the thread lock only covers threads of one process."""
    h = sha1_file(path)
    with _lock:
        cache = _read_uploads()
        if h in cache and time.time() - cache[h]["at"] < 6 * 86400:
            return cache[h]["url"]
    url = _fal().upload_file(str(path))
    with _lock:
        cache = _read_uploads()
        cache[h] = {"url": url, "at": time.time(), "name": path.name}
        UPLOADS.parent.mkdir(parents=True, exist_ok=True)
        tmp = UPLOADS.with_name(f"{UPLOADS.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(cache))
        os.replace(tmp, UPLOADS)
    return url


def resolve_files(v, inputs: list):
    """Any string argument that names an existing local file is uploaded and replaced by its URL."""
    if isinstance(v, str) and not v.startswith(("http://", "https://", "data:")) and len(v) < 1024:
        p = Path(v).expanduser()
        try:
            is_file = p.is_file()
        except OSError:  # a long prompt is not a path (macOS raises ENAMETOOLONG past 255 chars)
            is_file = False
        if is_file:
            inputs.append(str(p))
            return upload(p)
        return v
    if isinstance(v, list):
        return [resolve_files(x, inputs) for x in v]
    if isinstance(v, dict):
        return {k: resolve_files(x, inputs) for k, x in v.items()}
    return v


def input_digest(v) -> str:
    """One hash over the contents of every local file named in the arguments, so a retake whose keyframe was
    replaced under the same path is not mistaken for a finished job."""
    import hashlib
    h, files = hashlib.sha1(), []
    def walk(x):
        if isinstance(x, str) and not x.startswith(("http://", "https://", "data:")) and len(x) < 1024:
            try:
                if Path(x).expanduser().is_file():
                    files.append(Path(x).expanduser())
            except OSError:
                pass
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for y in x.values():
                walk(y)
    walk(v)
    for f in files:
        h.update(f.read_bytes())
    return h.hexdigest() if files else ""


def price(endpoint: str) -> dict:
    cf = CACHE / "fal-prices.json"
    try:  # batch threads share this file; a read mid-write must not fail a job whose output is already paid for
        cache = json.loads(cf.read_text()) if cf.exists() else {}
    except (OSError, json.JSONDecodeError):
        cache = {}
    # a lookup that failed or came back without a price is asked again in 10 minutes, not trusted for a day: one failed
    # call at 09:44 on Nov 12 left every nano-banana-pro/edit generation after it logged without a cost
    ttl = 86400 if cache.get(endpoint, {}).get("unit_price") is not None else 600
    if endpoint in cache and time.time() - cache[endpoint].get("at", 0) < ttl:
        return cache[endpoint]
    try:
        r = httpx.get("https://api.fal.ai/v1/models/pricing", params={"endpoint_id": endpoint},
                      headers={"Authorization": f"Key {key('FAL_KEY')}"}, timeout=20)
        p = (r.json().get("prices") or [{}])[0]
    except Exception:
        p = {}
    p["at"] = time.time()
    cache[endpoint] = p
    cf.parent.mkdir(parents=True, exist_ok=True)
    tmp = cf.with_name(f"{cf.name}.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(json.dumps(cache))
    os.replace(tmp, cf)
    return p


RES = {"360p": (640, 360), "480p": (854, 480), "540p": (960, 540), "720p": (1280, 720), "768p": (1366, 768),
       "1080p": (1920, 1080), "1440p": (2560, 1440), "2k": (2560, 1440), "4k": (3840, 2160)}
AUDIO_SUFFIX = (".mp3", ".wav", ".m4a", ".ogg", ".flac")
VIDEO_SUFFIX = (".mp4", ".mov", ".webm")


# Endpoints whose pricing-API unit is an opaque credit: dollars per second of output by output height (from the docs).
CALL_TIMEOUT_S = 1800  # no generation here has legitimately taken more than about 8 minutes
TRAIN_TIMEOUT_S = 4 * 3600  # LoRA training: 2000 LTX-2.3 steps took about 40 min

PER_SECOND_BY_HEIGHT = {"topaz/upscale/video/precision": [(720, 0.01), (1080, 0.02), (99999, 0.06)]}


def _secs(v) -> float:
    """A requested duration as seconds: 6, "6" and Veo's "6s" all mean six."""
    try:
        return float(str(v).strip().rstrip("s") or 0) if v is not None else 0.0
    except ValueError:
        return 0.0


def estimate(endpoint: str, args: dict, files: list[Path] | None = None) -> float | None:
    """Cost of one call from fal's unit price. With output files, measured from them; without, quoted
    from the arguments (requested duration, resolution, text), so a batch can be priced before it runs."""
    files = files or []
    if endpoint in PER_SECOND_BY_HEIGHT:
        vids = [probe(f) for f in files if f.suffix.lower() in VIDEO_SUFFIX]
        src = probe(Path(args["video_url"])) if Path(str(args.get("video_url", ""))).is_file() else {}  # before a run
        secs = sum(v.get("duration", 0) for v in vids) or _secs(args.get("duration")) or src.get("duration", 0)
        h = (min(vids[0].get("width", 0), vids[0].get("height", 0)) if vids
             else int(min(src.get("width", 0), src.get("height", 0)) * float(args.get("upscale_factor") or 2)) or 1080)
        return round(secs * next(r for top, r in PER_SECOND_BY_HEIGHT[endpoint] if h <= top + 8), 4) if secs else None
    p = price(endpoint)
    up, unit = p.get("unit_price"), (p.get("unit") or "").lower()
    if up is None:
        return None
    vids = [probe(f) for f in files if f.suffix.lower() in VIDEO_SUFFIX]
    auds = [probe(f) for f in files if f.suffix.lower() in AUDIO_SUFFIX] or [probe(Path(x)) for x in inputs_audio(args)]
    req = _secs(args.get("duration")) or _secs(args.get("duration_seconds")) or float(args.get("music_length_ms") or 0) / 1000
    vsecs = sum(v.get("duration", 0) for v in vids) or req
    asecs = sum(a.get("duration", 0) for a in auds) or req
    if "token" in unit:  # video priced by tokens of output: w * h * seconds * 24 / 1024
        w, h = (vids[0].get("width", 0), vids[0].get("height", 0)) if vids else RES.get(str(args.get("resolution", "720p")).lower(), (1280, 720))
        return round(w * h * vsecs * 24 / 1024 / 1000 * up, 4) if vsecs else None
    if "second" in unit:
        secs = vsecs or asecs
        return round(secs * up, 4) if secs else None
    if "character" in unit:  # speech: priced per 1000 characters of input text
        text = args.get("text") or args.get("prompt") or ""
        return round(len(text) / (1000 if "1000" in unit else 1) * up, 4) if text else None
    if "minute" in unit or "hour" in unit:  # music and transcripts: per started minute (or hour) of audio
        span = 3600 if "hour" in unit else 60
        return round(max(1, math.ceil(asecs / span)) * up, 4) if asecs else None
    if "step" in unit:  # training: per optimisation step
        return round(int(args.get("number_of_steps") or args.get("steps") or 0) * up, 4) or None
    if "megapixel" in unit and vids:  # video priced on every output pixel of every frame
        v = vids[0]
        return round(v.get("width", 0) * v.get("height", 0) * v.get("duration", 0) * (v.get("fps") or 24) / 1e6 * up, 4) or None
    if "megapixel" in unit:
        from PIL import Image
        mp = sum(Image.open(f).size[0] * Image.open(f).size[1] / 1e6 for f in files if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
        return round(mp * up, 4) if mp else None
    if "unit" in unit or "credit" in unit:  # an opaque credit we cannot convert: report it as unpriced
        return None
    # per image, request, generation, video, voice: one per output (or one per call before it runs)
    n = len([f for f in files if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") + VIDEO_SUFFIX]) or int(args.get("num_images") or 1)
    return round(n * up, 4)


def quote(jobs: list[dict]) -> dict:
    """Price a list of jobs before running them."""
    total, unpriced = 0.0, []
    for j in jobs:
        c = estimate(j["endpoint"], j.get("args", {}))
        if c is None:
            unpriced.append(j.get("name"))
        else:
            total += c
    return {"jobs": len(jobs), "cost_est": round(total, 2), "unpriced": unpriced}


def inputs_audio(args: dict) -> list[str]:
    return [v for v in (args.get("audio_url"), args.get("audio")) if isinstance(v, str) and Path(v).is_file()]


def _download(url: str, dest: Path) -> Path:
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    return dest


def _urls(obj, path=""):
    if isinstance(obj, dict):
        if isinstance(obj.get("url"), str) and obj["url"].startswith("http"):
            yield path, obj
        for k, v in obj.items():
            if k != "url":
                yield from _urls(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _urls(v, f"{path}[{i}]")


def run(endpoint: str, args: dict, out_dir: Path, name: str, note_text: str | None = None, quiet: bool = False) -> dict:
    """Run one fal job. Skips if <name>.json already exists in out_dir (resumable batches)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    side = out_dir / f"{name}.json"
    if side.exists():
        j = json.loads(side.read_text())
        same_job = (j.get("args") == json.loads(json.dumps(args, default=str))
                    and j.get("input_digest", input_digest(args)) == input_digest(args))
        have_files = bool(j.get("files")) and all(Path(f).exists() for f in j["files"])
        if have_files and same_job:
            note(f"• {name}: already made with these arguments ({side.name}), not regenerated")
            return {"name": name, "skipped": True, "files": j["files"], "cost_est": j.get("cost_est"),
                    "why": f"{side.name} exists with the same arguments"}
        if j.get("files") and not same_job:  # the job changed (a rewritten prompt, new refs, a replaced input): keep the old take
            old = out_dir / "old"
            old.mkdir(exist_ok=True)
            n = 1
            while list(old.glob(f"{name}-v{n}.*")):
                n += 1
            for f in [side, *map(Path, j["files"])]:
                if f.exists():
                    f.rename(old / f"{name}-v{n}{f.suffix}")
            note(f"• {name}: arguments changed; previous take kept as old/{name}-v{n}")
        elif j.get("files"):  # same job, but its output was moved or deleted: make it again
            note(f"• {name}: earlier output is gone, generating again")
    inputs: list = []
    resolved = resolve_files(args, inputs)
    t0 = time.time()
    if not quiet:
        note(f"→ {endpoint}  {name}")
    fal = _fal()
    pending = side.with_suffix(".pending.json")
    try:
        # A call can hang (gen-08: one Seedance job sat 94 min while its batch-mates took 4-7), so waiting is capped. The request
        # id is kept the moment fal queues it and nothing is cancelled at the cap: a rerun of the same job collects the paid
        # request instead of buying it again (a face-swap project: a $12 LoRA training finished on fal 10 min after the old cap).
        p = json.loads(pending.read_text()) if pending.exists() else {}
        if p.get("endpoint") == endpoint and p.get("input_digest") == input_digest(args) and p.get("args") == json.loads(json.dumps(args, default=str)):
            handle = fal.sync_client.get_handle(endpoint, p["request_id"])
            note(f"• {name}: collecting earlier request {p['request_id']}")
        else:
            handle = fal.submit(endpoint, arguments=resolved)
            pending.write_text(json.dumps({"endpoint": endpoint, "args": args, "input_digest": input_digest(args),
                                           "request_id": handle.request_id}, indent=1, default=str))
        cap = TRAIN_TIMEOUT_S if "trainer" in endpoint else CALL_TIMEOUT_S
        while not isinstance(handle.status(), fal.Completed):
            if time.time() - t0 > cap:
                raise TimeoutError(f"no result after {cap}s; request {handle.request_id} is still on fal, rerun the same job to collect it")
            time.sleep(10)
        res = handle.get()
        pending.unlink(missing_ok=True)
    except Exception as e:  # keep the failure on record: failed prompts are lessons too
        msg = str(e)[:800]
        if not isinstance(e, TimeoutError):  # fal answered with a failure: a rerun must submit again, not collect it
            pending.unlink(missing_ok=True)
        ledger_append({"kind": "generate", "project": project_of(out_dir), "endpoint": endpoint, "name": name, "ok": False, "error": msg,
                       "args": _slim(args), "secs": round(time.time() - t0, 1), "note": note_text})
        side.with_suffix(".error.json").write_text(json.dumps({"endpoint": endpoint, "args": args, "error": msg}, indent=1))
        return {"name": name, "ok": False, "error": msg}
    files = []
    for i, (path, obj) in enumerate(_urls(res)):
        url = obj["url"]
        ext = Path(url.split("?")[0]).suffix or {"video": ".mp4", "audio": ".mp3"}.get(path.split(".")[0], ".bin")
        dest = out_dir / (f"{name}{ext}" if i == 0 else f"{name}_{i}{ext}")
        _download(url, dest)
        files.append(str(dest))
    cost = estimate(endpoint, args, [Path(f) for f in files])
    secs = round(time.time() - t0, 1)
    side.write_text(json.dumps({"endpoint": endpoint, "args": args, "input_digest": input_digest(args), "resolved_inputs": inputs, "result": res,
                                "files": files, "cost_est": cost, "secs": secs, "note": note_text}, indent=1, default=str))
    ledger_append({"kind": "generate", "project": project_of(out_dir), "endpoint": endpoint, "name": name, "ok": True, "files": files,
                   "cost_est": cost, "secs": secs, "args": _slim(args), "inputs": inputs, "note": note_text,
                   "seed": res.get("seed") if isinstance(res, dict) else None})
    if not quiet:
        note(f"✓ {name}  {secs}s  ~${cost if cost is not None else '?'}  {files[0] if files else ''}")
    return {"name": name, "ok": True, "files": files, "cost_est": cost, "secs": secs}


def _slim(args: dict) -> dict:
    s = json.dumps(args, default=str)
    return args if len(s) < 6000 else {"_truncated": s[:6000]}


def batch(jobs: list[dict], out_dir: Path, par: int = 6) -> list[dict]:
    """jobs: [{endpoint, args, name, note?, out?}]; runs in parallel, skipping finished ones."""
    def one(j):
        try:
            return run(j["endpoint"], j["args"], Path(j.get("out") or out_dir), j["name"], j.get("note"), quiet=False)
        except SystemExit as e:
            return {"name": j["name"], "ok": False, "error": str(e)}
        except Exception as e:
            return {"name": j["name"], "ok": False, "error": repr(e)[:500]}
    return pmap(one, jobs, par)


def info(endpoint: str) -> str:
    """The model's own documentation (schema, limits, price) from fal, cached for a day."""
    cf = CACHE / "fal-docs" / (endpoint.replace("/", "__") + ".md")
    if cf.exists() and time.time() - cf.stat().st_mtime < 86400:
        return cf.read_text()
    r = httpx.get(f"https://fal.ai/models/{endpoint}/llms.txt", timeout=30, follow_redirects=True)
    if r.status_code != 200:
        die(f"no docs for {endpoint} ({r.status_code})")
    cf.parent.mkdir(parents=True, exist_ok=True)
    cf.write_text(r.text)
    return r.text


def search(query: str, limit: int = 25) -> list[dict]:
    r = httpx.get("https://api.fal.ai/v1/models", params={"q": query, "limit": limit},
                  headers={"Authorization": f"Key {key('FAL_KEY')}"}, timeout=30)
    out = []
    for m in r.json().get("models", []):
        md = m.get("metadata", {})
        if md.get("status", "active") != "active":
            continue
        out.append({"endpoint": m["endpoint_id"], "category": md.get("category"), "updated": (md.get("updated_at") or "")[:10],
                    "about": (md.get("description") or "")[:140]})
    return out


def spend(project: str | None = None) -> dict:
    rows = [r for r in ledger_rows() if r.get("kind") in ("generate", "voice", "music", "sfx", "transcribe", "understand")]
    if project:
        rows = [r for r in rows if r.get("project") == project]
    by: dict = {}
    for r in rows:
        e = r.get("endpoint", "?")
        b = by.setdefault(e, {"calls": 0, "failed": 0, "cost_est": 0.0, "unpriced": 0})
        b["calls"] += 1
        b["failed"] += 0 if r.get("ok", True) else 1
        if r.get("cost_est") is None:
            b["unpriced"] += 1
        else:
            b["cost_est"] = round(b["cost_est"] + r["cost_est"], 3)
    return {"project": project or "all", "total_est": round(sum(b["cost_est"] for b in by.values()), 2), "by_endpoint": by}
