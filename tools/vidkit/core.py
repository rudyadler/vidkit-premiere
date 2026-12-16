"""Shared plumbing: harness paths, keys, ffmpeg, probing, parallel map, time formats, ledger."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

HOME = Path(os.environ.get("VID_HOME") or Path(__file__).resolve().parents[2])
# A sandboxed caller gets its own cache: entries are keyed by predictable names, so a shared one lets it plant files for others.
CACHE = Path(os.environ.get("VID_CACHE") or HOME / ".cache")
LEDGER = HOME / "ledger" / "generations.jsonl"

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".mxf"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff", ".bmp", ".gif"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff"}


def load_env() -> None:
    """Keys live in $VID_HOME/.env; the shell environment wins when both are set."""
    f = HOME / ".env"
    if not f.exists():
        return
    for line in f.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()


def key(name: str) -> str:
    v = os.environ.get(name)
    if not v:
        die(f"{name} is not set (add it to {HOME/'.env'})")
    return v


def die(msg: str, code: int = 1):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


_T0 = time.time()


def note(msg: str) -> None:
    print(f"[{time.time() - _T0:6.1f}s] {msg}", file=sys.stderr, flush=True)


def _bin(name: str) -> str:
    full = Path(f"/opt/homebrew/opt/ffmpeg-full/bin/{name}")
    return str(full) if full.exists() else (shutil.which(name) or name)


FFMPEG = _bin("ffmpeg")
FFPROBE = _bin("ffprobe")


def run(cmd: list, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    cmd = [str(c) for c in cmd]
    p = subprocess.run(cmd, capture_output=capture, text=True)
    if check and p.returncode != 0:
        tail = (p.stderr or "").strip().splitlines()[-12:] or ["(no error output) command was:", " ".join(cmd)[:2000]]
        die(f"{Path(cmd[0]).name} failed ({p.returncode}):\n  " + "\n  ".join(tail))
    return p


@contextmanager
def atomic(out: Path):
    """Write a cache file under a temporary name of this writer's own and rename it only on success, so neither an
    interrupted write nor a reader racing a writer (vid's thread pools probe and render the same sources at once)
    ever sees a truncated file it would trust as cached. The suffix is kept for ffmpeg to pick the format."""
    part = out.with_name(f"{out.stem}.part-{os.getpid()}-{threading.get_ident()}{out.suffix}")
    try:
        yield part
        part.replace(out)
    finally:
        part.unlink(missing_ok=True)


def ffmpeg(*args, check: bool = True) -> subprocess.CompletedProcess:
    return run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *args], check=check)


def pmap(fn, items, workers: int = 8):
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as ex:
        return list(ex.map(fn, items))


def kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_EXT:
        return "video"
    if ext in IMAGE_EXT:
        return "image"
    if ext in AUDIO_EXT:
        return "audio"
    return "other"


def file_key(path: Path) -> str:
    st = path.stat()
    return hashlib.sha1(f"{path.resolve()}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:16]


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_dir(path: Path, sub: str) -> Path:
    d = CACHE / file_key(path) / sub
    d.mkdir(parents=True, exist_ok=True)
    return d


def probe(path: Path) -> dict:
    """Duration, size, fps, audio, color tags and capture metadata for one file."""
    path = Path(path)
    if not path.exists():
        die(f"no such file: {path}")
    cf = CACHE / file_key(path) / "probe.json"
    try:
        return json.loads(cf.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    p = run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], check=False)
    info: dict = {"path": str(path), "kind": kind(path), "bytes": path.stat().st_size}
    try:
        j = json.loads(p.stdout or "{}")
    except json.JSONDecodeError:
        j = {}
    fmt = j.get("format", {})
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    if fmt.get("duration") and info["kind"] != "image":
        info["duration"] = round(float(fmt["duration"]), 3)
    for s in j.get("streams", []):
        if s.get("codec_type") == "video" and "width" not in info:
            info["width"], info["height"] = s.get("width"), s.get("height")
            rot = 0
            for sd in s.get("side_data_list", []) or []:
                if "rotation" in sd:
                    rot = int(sd["rotation"])
            if abs(rot) == 90:
                info["width"], info["height"] = info["height"], info["width"]
            fr = s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1"
            n, d = (fr.split("/") + ["1"])[:2]
            info["fps"] = round(float(n) / float(d), 3) if float(d) else None
            info["vcodec"] = s.get("codec_name")
            info["pix_fmt"] = s.get("pix_fmt")
            info["color"] = {k: s.get(k) for k in ("color_primaries", "color_transfer", "color_space", "color_range") if s.get(k)}
        if s.get("codec_type") == "audio" and "audio" not in info:
            info["audio"] = {"codec": s.get("codec_name"), "rate": int(s.get("sample_rate", 0) or 0), "channels": s.get("channels")}
    if tags.get("creation_time"):
        info["created"] = tags["creation_time"]
    for k in ("com.apple.quicktime.model", "model", "make"):
        if tags.get(k):
            info["camera"] = tags[k]
            break
    loc = tags.get("com.apple.quicktime.location.iso6709") or tags.get("location")
    if loc:
        info["gps"] = loc
    # A failed probe is not cached, so the next call asks ffprobe again.
    if p.returncode == 0:
        cf.parent.mkdir(parents=True, exist_ok=True)
        with atomic(cf) as part:
            part.write_text(json.dumps(info))
    return info


def parse_t(s) -> float:
    """'90', '1:30', '01:02:03.5' -> seconds."""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    if ":" in s:
        parts = [float(x) for x in s.split(":")]
        t = 0.0
        for x in parts:
            t = t * 60 + x
        return t
    return float(s)


def fmt_t(t: float, decimals: int = 1) -> str:
    """Seconds -> m:ss.s (or h:mm:ss.s). Never prints 0:60."""
    t = max(0.0, float(t))
    scale = 10 ** decimals
    t = round(t * scale) / scale
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    sec = f"{s:0{3 + decimals if decimals else 2}.{decimals}f}"
    return f"{int(h)}:{int(m):02d}:{sec}" if h else f"{int(m)}:{sec}"


def parse_spec(spec: str) -> tuple[Path, float | None, float | None]:
    """'clip.mp4@1:00-1:30' -> (path, 60, 90). Either bound may be empty."""
    if "@" in spec and not Path(spec).exists():
        p, rng = spec.rsplit("@", 1)
        a, _, b = rng.partition("-")
        path = Path(p).expanduser()
        if not path.exists() and re.fullmatch(r"[0-9a-f]{6,32}", p):  # a library asset id: 'abcd1234@12.5-18'
            from . import library
            path = library.path_of(library.resolve(p))
        if a and "-" not in rng:  # a bare moment time, for a file or a library id: 3 s either side ('x@12-' = to the end)
            return path, max(0.0, parse_t(a) - 3), parse_t(a) + 3
        return path, parse_t(a) if a else None, parse_t(b) if b else None
    if re.fullmatch(r"[0-9a-f]{6,32}", spec) and not Path(spec).exists():
        from . import library
        return library.path_of(library.resolve(spec)), None, None
    return Path(spec).expanduser(), None, None


def project_of(path: Path | None = None) -> str:
    """A file belongs to the nearest ancestor folder with a BRIEF.md (else the folder under projects/,
    else the working directory's name). Files are attributed by where they live, not where the shell is."""
    d = Path(path or Path.cwd()).resolve()
    for p in [d, *d.parents]:
        if (p / "BRIEF.md").exists():
            return p.name
        if p.parent.name == "projects":
            return p.name
    return Path.cwd().name


def project_name() -> str:
    return project_of(Path.cwd())


def ledger_append(row: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    row = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "project": project_name(), **{k: v for k, v in row.items() if v is not None or k != "project"}}
    with open(LEDGER, "a") as f:
        f.write(json.dumps(row) + "\n")


def ledger_rows() -> list[dict]:
    if not LEDGER.exists():
        return []
    out = []
    for line in LEDGER.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def out_json(obj) -> None:
    print(json.dumps(obj, indent=1, ensure_ascii=False))
