"""Metadata-only mixed-media inventory. All timestamps are normalized to UTC."""
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .core import FFPROBE, VIDEO_EXT, kind

PHOTOS = {".heic", ".jpg", ".jpeg", ".png"}


def probe_media(path):
    data = json.loads(subprocess.check_output([
        FFPROBE, "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    fmt = data["format"]
    streams = data["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), {})
    audio = next((s for s in streams if s["codec_type"] == "audio"), {})
    w, h = video.get("width"), video.get("height")
    rotation = next((int(s["rotation"]) for s in video.get("side_data_list", [])
                     if "rotation" in s), int(video.get("tags", {}).get("rotate", 0)))
    if rotation % 180 == 90:
        w, h = h, w
    tags = {k.lower(): v for k, v in fmt.get("tags", {}).items()}
    return dict(width=w, height=h, rotation=rotation,
                encoded_width=video.get("width"), encoded_height=video.get("height"),
                duration=float(fmt["duration"]),
                rate=video.get("r_frame_rate"), average_rate=video.get("avg_frame_rate"),
                channels=audio.get("channels", 0), sample_rate=audio.get("sample_rate"),
                identifier=tags.get("com.apple.quicktime.content.identifier"),
                date=tags.get("com.apple.quicktime.creationdate"),
                created=tags.get("creation_time") or video.get("tags", {}).get("creation_time"))


def photos(paths):
    if not paths:
        return {}
    lines = subprocess.check_output(["swift", Path(__file__).with_name("photo.swift"), *paths],
                                    text=True).splitlines()
    return dict(zip(paths, map(json.loads, lines), strict=True))


def stamp(path, meta):
    flags = []
    match = re.search(r'(\d{4}-\d\d-\d\d)[ _](\d\d)[.:](\d\d)[.:](\d\d)', path.stem)
    filename = "{}T{}:{}:{}".format(*match.groups()) if match else None
    for source, raw in (("capture", meta.get("date")), ("creation_time", meta.get("created")),
                        ("filename", filename), ("filesystem", None)):
        if source == "filesystem":
            t = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            break
        if not raw:
            continue
        try:
            if kind(path) == "image" and source == "capture":
                raw = raw.replace(":", "-", 2) + (meta.get("offset") or "")
            t = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if not 1904 < t.year <= datetime.now().year + 1:
                raise ValueError
            break
        except ValueError:
            flags.append("invalid " + source)
    if source != "capture":
        flags.append("verify " + source)
    if t.tzinfo is None:
        flags.append("assumed local timezone")
    if filename and source == "capture":
        try:
            if abs((datetime.fromisoformat(filename) - t.replace(tzinfo=None)).total_seconds()) > 60:
                flags.append("filename differs from capture clock")
        except ValueError:
            flags.append("invalid filename date")
    return dict(captured_at=t.astimezone(timezone.utc).isoformat(), date_source=source, flags=flags)


def inventory(paths):
    files = sorted({p.absolute() for root in paths
                    for p in (root.rglob("*") if root.is_dir() else [root])
                    if p.suffix.lower() in VIDEO_EXT | PHOTOS and not p.name.startswith(".")})
    images = photos([p for p in files if kind(p) == "image"])
    rows = []
    for p in files:
        meta = images[p] if p in images else probe_media(p)
        if not meta.get("width"):
            raise RuntimeError(f"Cannot read dimensions for {p}")
        rows.append(dict(src=str(p), kind=kind(p), **meta, **stamp(p, meta)))
    return deduplicate(rows)


def deduplicate(rows):
    """Keep the photo, recording the original companion path. Never delete media."""
    stills = [r for r in rows if r["kind"] == "image"]
    ids = {r["identifier"].lower(): r for r in stills if r.get("identifier")}
    stems = {Path(r["src"]).with_suffix(""): r for r in stills}
    kept = []
    for row in rows:
        path = Path(row["src"])
        if path.suffix.lower() == ".mov":
            ident = (row.get("identifier") or "").lower()
            twin = ids.get(ident)
            sibling = stems.get(path.with_suffix(""))
            if not twin and sibling and not (ident and sibling.get("identifier")):
                delta = (datetime.fromisoformat(row["captured_at"]) -
                         datetime.fromisoformat(sibling["captured_at"]))
                if row["duration"] <= 3.5 and abs(delta.total_seconds()) <= 3:
                    twin = sibling
                    twin["flags"].append("verify inferred Live Photo pair")
                else:
                    row["flags"].append("check possible Live Photo")
            if twin:
                twin.setdefault("companions", []).append(str(path))
                continue
        kept.append(row)
    return sorted(kept, key=lambda r: (r["captured_at"], r["src"]))
