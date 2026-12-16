"""Zoomed-out understanding of a whole folder of media.

Probe everything in parallel, group into shooting sessions, sample the folder as one continuous
timeline into labelled contact sheets, and (with --describe) fan out one understanding call per
file in parallel. Descriptions are cached per file version and searchable with `vid find`.
"""
from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path

from . import eyes, gemini
from .core import CACHE, cache_dir, file_key, fmt_t, kind, note, parse_t, pmap, probe

DESCRIBE_PROMPT = """You are logging footage for a video editor who cannot watch it. Describe this {what} \
precisely and factually. Never guess at what you cannot see or hear.{focus}
Return JSON: {{"summary": one or two sentences, "segments": [{{"start": "M:SS.s", "end": "M:SS.s", "what": \
what happens, who/what is visible, camera, any speech or notable sound}}], "subjects": [...], "setting": "...", \
"text_on_screen": [...], "issues": [{{"t": "M:SS.s", "issue": visible or audible defect: blur, morphing, \
extra limbs, flicker, garbled text, sync drift, clipping, noise}}], "best_moments": [{{"t": "M:SS.s", "why": "..."}}], \
"tags": [...]}}. Every time is a string "M:SS.s" (minutes:seconds.tenths from the start). For a still image use a \
single segment with start "0:00.0" and end "0:00.0"."""


def _seconds(d: dict) -> dict:
    """Times come back as "M:SS.s" strings (asked for as plain seconds, the model writes 1:24.5 as 124.5); make them
    numbers. Anything that does not parse is dropped rather than guessed."""
    for key, fields in (("segments", ("start", "end")), ("issues", ("t",)), ("best_moments", ("t",))):
        for x in d.get(key) or []:
            for f in fields:
                try:
                    x[f] = round(parse_t(str(x.get(f))), 2)
                except (TypeError, ValueError):
                    x[f] = None
    return d


def discover(root: Path, kinds=("video", "image", "audio")) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith(".") and kind(p) in kinds)


def sessions(infos: list[dict], gap_h: float = 24) -> list[dict]:
    dated = []
    for i in infos:
        ts = i.get("created")
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None
        except ValueError:
            dt = None
        dt = dt or datetime.fromtimestamp(Path(i["path"]).stat().st_mtime).astimezone()
        dated.append((dt, i))
    dated.sort(key=lambda x: x[0])
    groups: list[list] = []
    for dt, i in dated:
        src = i.get("camera") or str(Path(i["path"]).parent)
        if groups:
            pdt, pi = groups[-1][-1]
            if (pi.get("camera") or str(Path(pi["path"]).parent)) == src and (dt - pdt).total_seconds() < gap_h * 3600:
                groups[-1].append((dt, i))
                continue
        groups.append([(dt, i)])
    out = []
    for k, g in enumerate(groups):
        out.append({"session": k + 1, "from": g[0][0].isoformat(timespec="minutes"), "to": g[-1][0].isoformat(timespec="minutes"),
                    "source": g[0][1].get("camera") or str(Path(g[0][1]["path"]).parent),
                    "files": len(g), "seconds": round(sum(x[1].get("duration") or 0 for x in g), 1)})
    return out


def describe(path: Path, focus: str | None = None, model: str = gemini.DEFAULT_MODEL) -> dict:
    path = Path(path)
    tag = (focus or "").strip().lower()[:60].replace("/", "_")
    cf = cache_dir(path, "describe") / f"v2-{model.replace('/', '_')}-{tag or 'general'}.json"
    if cf.exists():
        return json.loads(cf.read_text())
    info = probe(path)
    k = info["kind"]
    fx = f"\nPay special attention to: {focus}" if focus else ""
    if k == "video" and (info.get("duration") or 0) <= 600:
        parts = [gemini.part_for(path)]
        what = f"video clip ({info.get('duration')} s, {info.get('width')}x{info.get('height')})"
    elif k == "video":
        s = eyes.sheet([str(path)], n=36, cols=6)
        parts = [gemini.part_for(Path(x["image"])) for x in s["sheets"]]
        what = f"long video ({fmt_t(info['duration'])}) shown as contact sheets with timestamps burned into each cell"
    elif k == "audio":
        parts = [gemini.part_for(path)]
        what = f"audio file ({info.get('duration')} s)"
    else:
        parts = [gemini.part_for(path)]
        what = "still image"
    text = gemini.generate(parts, DESCRIBE_PROMPT.format(what=what, focus=fx), model=model, as_json=True, label=f"describe {path.name}")
    try:
        d = json.loads(text)
    except json.JSONDecodeError:
        d = {"summary": text}
    if isinstance(d, list):
        d = d[0] if d else {}
    d = _seconds(d)
    d["path"] = str(path)
    d["kind"] = k
    d["duration"] = info.get("duration")
    if k == "video":  # every flagged moment comes with a strip to confirm or dismiss it by eye
        for iss in (d.get("issues") or [])[:8]:
            try:
                t = float(iss.get("t"))
            except (TypeError, ValueError):
                continue
            t = min(max(0.5, t), max(0.5, (info.get("duration") or 1) - 0.5))
            iss["proof"] = eyes.strip(path, t, 1.0, diff=True, out=str(cf.parent / f"proof-{t:.1f}.jpg"))["image"]
    cf.write_text(json.dumps(d, ensure_ascii=False))
    return d


def scan(root: Path, every: float | None = None, n: int | None = None, describe_files: bool = False,
         focus: str | None = None, out: Path | None = None, workers: int = 8) -> dict:
    root = Path(root).expanduser()
    files = discover(root) if root.is_dir() else [root]
    note(f"probing {len(files)} files…")
    infos = pmap(probe, files, 16)
    vids = [i for i in infos if i["kind"] == "video"]
    total = sum(i.get("duration") or 0 for i in vids)
    out = Path(out) if out else Path(tempfile.mkdtemp(prefix="vid-scan-"))
    out.mkdir(parents=True, exist_ok=True)
    visual = [i["path"] for i in infos if i["kind"] in ("video", "image")]
    if not n and not every:
        n = min(400, max(36, len(visual)))
    sh = eyes.sheet(visual, every=every, n=n, cols=None,
                    per_sheet=36 if len(visual) < 60 else 64, out=str(out / "overview.jpg")) if visual else {"sheets": []}
    res = {"root": str(root), "files": len(files), "video": len(vids),
           "image": sum(1 for i in infos if i["kind"] == "image"), "audio": sum(1 for i in infos if i["kind"] == "audio"),
           "video_seconds": round(total, 1), "sessions": sessions(infos),
           "sheets": [{"image": s["image"], "tokens": s["tokens"], "cells": len(s["cells"])} for s in sh["sheets"]],
           "every": sh.get("every"), "listing": str(out / "files.json")}
    (out / "files.json").write_text(json.dumps(infos, indent=1))
    if describe_files:
        note(f"describing {len(files)} files in parallel ({workers} at a time)…")
        descs = pmap(lambda p: _safe_describe(p, focus), files, workers)
        idx = out / "index.jsonl"
        idx.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in descs))
        res["index"] = str(idx)
        res["summaries"] = [{"file": Path(d["path"]).name, "dur": d.get("duration"), "summary": d.get("summary"),
                             "issues": [{"t": i.get("t"), "issue": i.get("issue"), "proof": i.get("proof")}
                                        for i in (d.get("issues") or [])]} for d in descs]
        res["note"] = "issues are Gemini's leads: open each proof strip and confirm or dismiss it before acting"
    (out / "scan.json").write_text(json.dumps(res, indent=1))
    return res


def _safe_describe(p: Path, focus):
    try:
        return describe(p, focus)
    except (SystemExit, Exception) as e:
        note(f"describe failed for {p.name}: {e}")
        return {"path": str(p), "summary": f"(describe failed: {e})"}


def find(root: Path, query: str, model: str = gemini.DEFAULT_MODEL) -> dict:
    """Search the cached descriptions under a folder. Run `vid scan --describe` first."""
    root = Path(root).expanduser()
    files = discover(root) if root.is_dir() else [root]
    descs = []
    for p in files:
        d = cache_dir(p, "describe")
        for f in d.glob("*.json"):
            descs.append(json.loads(f.read_text()))
            break
    if not descs:
        return {"error": "no descriptions cached here; run `vid scan <dir> --describe` first"}
    corpus = "\n".join(json.dumps({k: d.get(k) for k in ("path", "summary", "segments", "tags", "best_moments", "issues")},
                                  ensure_ascii=False) for d in descs)
    prompt = (f"Footage log, one JSON object per file:\n{corpus}\n\nQuery: {query}\n"
              "Return JSON {\"matches\": [{\"path\", \"start\", \"end\", \"why\"}]} ranked best first, at most 12. "
              "Only cite moments the log supports.")
    text = gemini.generate([], prompt, model=model, as_json=True, label=f"find {query[:40]}")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"raw": text}
