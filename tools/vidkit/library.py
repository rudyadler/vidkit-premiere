"""A video library index: understand hours of footage once, then search it like a database.

One shared SQLite file (WAL, safe for many sessions at once), keyed by a content id so files can move or be copied
without losing their analysis. Per file, each step is idempotent and cached:

  identify  sampled content hash, ffprobe, capture date (QuickTime creationdate tag, DJI file name, file birth time)
  proxy     decode the original once, in hardware, into a 640 px proxy; a 2 fps copy with a burned-in clock for Gemini
  signals   per second: motion, shake, pan, sharpness, exposure, loudness (from the proxy); Apple sound events
            (laughter, speech, crying, babble) and Apple Vision faces, face quality and aesthetics at 1 fps
  log       Gemini Flash watches and listens to the clock copy and writes segments, moments with a score, the best
            window and tags; times are read off the clock (the model garbles plain seconds past one minute)

Measured on this machine: proxies about 5.5 CPU-s per footage-minute, signals about
5 CPU-s per minute, the log about $0.006-0.009 per footage-minute with Flash.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sqlite3
import subprocess
import tempfile
import threading
from pathlib import Path

from .core import CACHE, FFMPEG, HOME, die, kind, note, pmap, probe

ROOT = CACHE / "library"
DB = ROOT / "library.sqlite"
PROXIES = ROOT / "proxies"
LOG_V = 1  # bump when the log prompt changes; older logs stay in the logs table and can be re-parsed
SIGNALS_V = 2
# Apple's classifier knows 300 sounds; these are the ones an editor uses to find moments (it confuses a toddler's
# excited shriek with crying, so read them as "something vocal here", not as the emotion).
SOUNDS = {"laughter", "baby_laughter", "giggling", "belly_laugh", "chuckle_chortle", "snicker", "speech", "babble",
          "baby_crying", "crying_sobbing", "whimpering", "singing", "shout", "yell", "children_shouting", "screaming",
          "cheering", "applause", "clapping", "gasp", "music", "humming", "whistling"}
_lock = threading.Lock()

SCHEMA = """
create table if not exists assets(id text primary key, size int, duration real, w int, h int, fps real, codec text,
  camera text, captured_at text, rotation int, has_audio int, proxy text, clock text, wav text,
  signals_v int default 0, log_v int default 0, summary text, highlight real, best_start real, best_end real, tags text);
create table if not exists locations(asset_id text, path text unique, mtime real, seen_at text);
create table if not exists collections(name text, asset_id text, primary key(name, asset_id));
create table if not exists seconds(asset_id text, t int, motion real, shake real, pan real, sharp real, luma real,
  hi real, lo real, lufs real, faces int, face_q real, aes real, sound text, primary key(asset_id, t));
create table if not exists segments(asset_id text, start real, end real, who text, action text, emotion text,
  audio text, camera text);
create table if not exists moments(asset_id text, t real, kind text, score real, what text);
create table if not exists logs(asset_id text, model text, prompt_v int, json text, cost real, created text);
create virtual table if not exists fts using fts5(asset_id unindexed, kind unindexed, start unindexed, end unindexed,
  score unindexed, text);
"""


# ---------------------------------------------------------------------------------------------- storage

def db() -> sqlite3.Connection:
    ROOT.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=60, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("pragma journal_mode=wal")
    c.executescript(SCHEMA)
    return c


def write(sql: str, args=(), many: bool = False):
    with _lock:
        c = db()
        try:
            (c.executemany if many else c.execute)(sql, args)
            c.commit()
        finally:
            c.close()


def rows(sql: str, args=()) -> list[dict]:
    c = db()
    try:
        return [dict(r) for r in c.execute(sql, args)]
    finally:
        c.close()


def content_id(path: Path) -> str:
    """blake2b-128 over size and three 1 MB samples: 0.1 s per file, survives moves and copies."""
    size = path.stat().st_size
    h = hashlib.blake2b(digest_size=16)
    h.update(str(size).encode())
    with open(path, "rb") as f:
        for off in (0, max(0, size // 2 - 2 ** 19), max(0, size - 2 ** 20)):
            f.seek(off)
            h.update(f.read(2 ** 20))
    return h.hexdigest()


def captured_at(path: Path, tags: dict) -> str | None:
    """When the clip was shot. Import tools rewrite creation_time, so it is the last resort."""
    for k in ("com.apple.quicktime.creationdate", "creation_time"):
        if k == "creation_time" and tags.get("com.apple.proapps.ingestDate.description"):
            continue  # iMovie and Final Cut stamp creation_time with the import date
        v = tags.get(k)
        if v:
            try:
                return dt.datetime.fromisoformat(v.replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                pass
    m = re.search(r"(20\d\d)(\d\d)(\d\d)(\d\d)(\d\d)(\d\d)", path.name)
    if m:
        return "{}-{}-{} {}:{}:{}".format(*m.groups())
    try:
        return dt.datetime.fromtimestamp(path.stat().st_birthtime).strftime("%Y-%m-%d %H:%M:%S")
    except AttributeError:
        return None


def discover(paths: list[str]) -> list[Path]:
    """Video files under the given paths, including inside iMovie and Final Cut bundles; skips render caches."""
    out = []
    for x in paths:
        p = Path(x).expanduser()
        if p.is_file():
            out.append(p)
            continue
        for q in sorted(p.rglob("*")):
            if q.is_file() and kind(q) == "video" and not any(s in q.parts for s in ("Render Files", "Shared Items",
                                                                                      "Transcoded Media", "Proxy Media")):
                out.append(q)
    return out


def ffprobe_full(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def identify(path: Path) -> dict:
    aid = content_id(path)
    known = rows("select id from assets where id=?", (aid,))
    if not known:
        j = ffprobe_full(path)
        v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
        a = any(s.get("codec_type") == "audio" for s in j.get("streams", []))
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(sd["rotation"])
        w, h = v.get("width") or 0, v.get("height") or 0
        if abs(rot) in (90, 270):
            w, h = h, w
        num, den = (v.get("avg_frame_rate") or "0/1").split("/")
        tags = (j.get("format") or {}).get("tags") or {}
        cam = tags.get("com.apple.quicktime.model") or ("DJI" if path.name.startswith("DJI_") else
                                                        "Sony" if re.match(r"C\d{4}", path.name) else None)
        write("insert or ignore into assets(id,size,duration,w,h,fps,codec,camera,captured_at,rotation,has_audio) "
              "values(?,?,?,?,?,?,?,?,?,?,?)",
              (aid, path.stat().st_size, float((j.get("format") or {}).get("duration") or 0), w, h,
               round(int(num) / int(den), 3) if int(den) else 0, v.get("codec_name"), cam, captured_at(path, tags), rot, int(a)))
    write("insert into locations(asset_id,path,mtime,seen_at) values(?,?,?,datetime('now')) "
          "on conflict(path) do update set asset_id=excluded.asset_id, mtime=excluded.mtime, seen_at=excluded.seen_at",
          (aid, str(path), path.stat().st_mtime))
    return {"id": aid, "new": not known}


def add(name: str, paths: list[str]) -> dict:
    files = discover(paths)
    note(f"{len(files)} video files found; identifying")
    res = pmap(lambda f: identify(f), files, 8)
    write("insert or ignore into collections(name, asset_id) values(?,?)", [(name, r["id"]) for r in res], many=True)
    ids = {r["id"] for r in res}
    mins = sum(a["duration"] for a in rows(f"select duration from assets where id in ({','.join('?' * len(ids))})", tuple(ids))) / 60 if ids else 0
    return {"library": name, "files": len(files), "assets": len(ids), "new": sum(1 for r in res if r["new"]),
            "duplicates": len(files) - len(ids), "minutes": round(mins, 1)}


def path_of(aid: str) -> Path:
    for r in rows("select path from locations where asset_id=? order by seen_at desc", (aid,)):
        if Path(r["path"]).exists():
            return Path(r["path"])
    die(f"no current file for asset {aid[:10]}")


def resolve(ref: str) -> str:
    """An asset id (any unique prefix) or a file path to its id."""
    p = Path(ref).expanduser()
    if p.exists():
        r = rows("select asset_id from locations where path=?", (str(p),))
        return r[0]["asset_id"] if r else identify(p)["id"]
    r = rows("select id from assets where id like ?", (ref + "%",))
    if len(r) != 1:
        die(f"{'no' if not r else 'several'} assets match {ref!r}")
    return r[0]["id"]


def members(name: str | None) -> list[dict]:
    if name:
        return rows("select a.* from assets a join collections c on c.asset_id=a.id where c.name=? order by captured_at", (name,))
    return rows("select * from assets order by captured_at")


def default_lib(name: str | None) -> str | None:
    if name:
        return name
    names = [r["name"] for r in rows("select distinct name from collections")]
    return names[0] if len(names) == 1 else None


# ---------------------------------------------------------------------------------------------- steps

def make_proxy(a: dict) -> dict:
    """640 px proxy decoded in hardware, a mono 16 kHz wav, and a 2 fps copy with a burned-in clock for Gemini."""
    PROXIES.mkdir(parents=True, exist_ok=True)
    src = path_of(a["id"])
    out, clock, wav = PROXIES / f"{a['id']}.mp4", PROXIES / f"{a['id']}.clock.mp4", PROXIES / f"{a['id']}.wav"
    w, h = (640, 360) if a["w"] > a["h"] * 1.1 else (360, 640) if a["h"] > a["w"] * 1.1 else (640, 640)
    if not out.exists():
        tmp = out.with_suffix(".part.mp4")
        r = subprocess.run([FFMPEG, "-v", "error", "-y", "-hwaccel", "videotoolbox", "-hwaccel_output_format",
                            "videotoolbox_vld", "-i", str(src), "-vf", f"scale_vt=w={w}:h={h}", "-c:v", "h264_videotoolbox",
                            "-b:v", "600k", "-c:a", "aac", "-ac", "1", "-b:a", "48k", str(tmp)], capture_output=True, text=True)
        if r.returncode:  # some sources (odd codecs, rotation) need the software path
            r = subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(src), "-vf", f"scale={w}:{h}", "-c:v", "h264_videotoolbox",
                                "-b:v", "600k", "-c:a", "aac", "-ac", "1", "-b:a", "48k", str(tmp)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"proxy failed for {src.name}: {r.stderr[-300:]}")
        tmp.replace(out)
    if a["has_audio"] and not wav.exists():
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(out), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
    if not clock.exists():
        font = HOME / "assets/fonts/Andika-Regular.ttf"
        tmp = clock.with_suffix(".part.mp4")
        vf = (f"fps=2,drawtext=fontfile={font}:text='%{{eif\\:t\\:d}}.%{{eif\\:mod(t*10\\,10)\\:d}}':x=10:y=10:"
              "fontsize=h/12:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=6")
        subprocess.run([FFMPEG, "-v", "error", "-y", "-i", str(out), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "28", "-c:a", "copy", str(tmp)], check=True)
        tmp.replace(clock)
    write("update assets set proxy=?, clock=?, wav=? where id=?", (str(out), str(clock), str(wav) if wav.exists() else None, a["id"]))
    return {"id": a["id"], "proxy": str(out)}


def macsense() -> str:
    """The Apple sound/vision helper, compiled on first use."""
    exe = CACHE / "bin/macsense"
    src = HOME / "tools/macsense/main.swift"
    if not exe.exists() or exe.stat().st_mtime < src.stat().st_mtime:
        exe.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["swiftc", "-O", str(src), "-o", str(exe)], capture_output=True, text=True)
        if r.returncode:
            die(f"building macsense failed: {r.stderr[-500:]}")
    return str(exe)


def signals(a: dict) -> dict:
    """Per-second picture and sound signals from the proxy."""
    import cv2
    import numpy as np
    proxy = Path(a["proxy"])
    W = 320
    H = int(round(W * a["h"] / max(1, a["w"]) / 2) * 2) or 180
    AF = 10
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(proxy), "-vf", f"fps={AF},scale={W}:{H}", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8)
    fr = fr[: len(fr) // (W * H) * W * H].reshape(-1, H, W)
    n = len(fr)
    diff, shift, sharp, luma, hi, lo = [], [], [], [], [], []
    win = cv2.createHanningWindow((W, H), cv2.CV_32F)
    prev = None
    for f in fr:
        ff = f.astype(np.float32)
        sharp.append(cv2.Laplacian(f, cv2.CV_32F).var())
        luma.append(f.mean()); hi.append((f > 245).mean()); lo.append((f < 10).mean())
        if prev is not None:
            diff.append(np.abs(ff - prev).mean())
            (dx, dy), _ = cv2.phaseCorrelate(prev, ff, win)
            shift.append((dx, dy))
        else:
            diff.append(0.0); shift.append((0.0, 0.0))
        prev = ff
    sh = np.array(shift) if shift else np.zeros((0, 2))
    if len(sh):
        k = min(AF, len(sh))  # clips under a second have fewer frames than the 1 s window
        smooth = np.vstack([np.convolve(sh[:, i], np.ones(k) / k, mode="same")[: len(sh)] for i in (0, 1)]).T
        jit, pan = np.linalg.norm(sh - smooth, axis=1), np.linalg.norm(smooth, axis=1)
    else:
        jit = pan = np.zeros(0)
    eb = subprocess.run([FFMPEG, "-v", "info", "-nostats", "-i", str(proxy), "-vn", "-af", "ebur128=peak=none", "-f", "null", "-"],
                        capture_output=True, text=True).stderr if a["has_audio"] else ""
    mom: dict[int, float] = {}
    for line in eb.splitlines():
        if "M:" in line and "t:" in line:
            try:
                t, m = float(line.split("t:")[1].split()[0]), float(line.split("M:")[1].split()[0])
                mom[int(t)] = max(mom.get(int(t), -120.0), m)
            except ValueError:
                pass
    exe = macsense()
    sound: dict[int, list] = {}
    if a.get("wav"):
        out = subprocess.run([exe, "sound", a["wav"], "1.5"], capture_output=True, text=True).stdout
        for line in out.splitlines():
            try:
                j = json.loads(line)
            except json.JSONDecodeError:
                continue
            s = int(j["t"])
            for lab, conf in j["top"]:
                if lab in SOUNDS and conf >= 0.3:
                    sound.setdefault(s, []).append((lab, conf))
    vis: dict[int, dict] = {}
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([FFMPEG, "-v", "error", "-i", str(proxy), "-vf", "fps=1", f"{td}/%05d.jpg"], check=True)
        imgs = sorted(Path(td).glob("*.jpg"))
        for k in range(0, len(imgs), 60):
            out = subprocess.run([exe, "frames", *map(str, imgs[k:k + 60])], capture_output=True, text=True).stdout
            for line in out.splitlines():
                try:
                    j = json.loads(line)
                except json.JSONDecodeError:
                    continue
                t = int(Path(j["path"]).stem) - 1
                vis[t] = {"faces": len(j.get("faces", [])), "q": max([f.get("q", 0) for f in j.get("faces", [])] or [0]),
                          "aes": j.get("aes")}
    secs = int(np.ceil(n / AF)) if n else 0
    out_rows = []
    for s in range(secs):
        a0, b0 = s * AF, (s + 1) * AF
        top = sorted(sound.get(s, []), key=lambda x: -x[1])
        labs = []
        for lab, _ in top:
            if lab not in labs:
                labs.append(lab)
        v = vis.get(s, {})
        out_rows.append((a["id"], s, round(float(np.mean(diff[a0:b0])), 2), round(float(np.mean(jit[a0:b0])), 2) if len(jit) else 0,
                         round(float(np.mean(pan[a0:b0])), 2) if len(pan) else 0, round(float(np.median(sharp[a0:b0])), 1),
                         round(float(np.mean(luma[a0:b0])), 1), round(float(np.mean(hi[a0:b0])), 3), round(float(np.mean(lo[a0:b0])), 3),
                         mom.get(s), v.get("faces"), v.get("q"), v.get("aes"), ",".join(labs[:3]) or None))
    write("delete from seconds where asset_id=?", (a["id"],))
    write("insert into seconds values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", out_rows, many=True)
    write("update assets set signals_v=? where id=?", (SIGNALS_V, a["id"]))
    return {"id": a["id"], "seconds": len(out_rows)}


LOG_PROMPT = """You are logging home video of a family for an editor who will search the library later and cannot watch it.
The clip is {dur:.1f} seconds long. Watch the whole clip and listen to the audio. A clock in the top-left corner of every
frame shows seconds from the start of the clip; read every time you report from that clock.

Return JSON:
{{"summary": "one or two plain sentences",
  "setting": "where, indoor/outdoor, time of day if evident",
  "people": [{{"id": "P1", "looks": "age group, hair, clothing, enough to tell people apart", "role_guess": "baby | toddler | child | mother? | father? | grandparent? | other"}}],
  "segments": [{{"start": s, "end": s, "who": ["P1"], "action": "what happens, concrete", "emotion": "visible/audible mood of the main subject",
                "audio": "speech (quote short phrases), laughter, crying, babbling, music, silence", "camera": "steady | handheld | shaky | pan | blurry | dark"}}],
  "moments": [{{"t": s, "what": "a specific instant: a laugh, first step, a look to camera, a reaction", "kind": "laugh | cry | speech | milestone | funny | tender | action | look", "score": 0-10}}],
  "highlight_score": 0-10 for how much this clip deserves a place in a family highlight reel,
  "best": {{"start": s, "end": s, "why": "the single best 3-8 second window for a highlight reel"}},
  "tags": ["searchable words"]}}

Rules: times are seconds from the start of the clip, read off the clock, as numbers with one decimal. Segments cover the
whole clip without gaps, split whenever the action, people or framing changes (usually 5-20 s each). A moment's t is the
instant it peaks (the laugh itself, not the setup). Score moments honestly: most ordinary moments are 3-5, and 8+ is for
what a family would keep forever. Describe emotion as it is (a small smile is a small smile). Only report what you can
see or hear; if unsure who someone is, say so."""


def _valid(j: dict, dur: float) -> bool:
    ts = [m.get("t") for m in j.get("moments", [])] + [x for s in j.get("segments", []) for x in (s.get("start"), s.get("end"))]
    return bool(j.get("segments")) and all(isinstance(t, (int, float)) and -0.5 <= t <= dur + 1.0 for t in ts)


def log(a: dict, model: str) -> dict:
    """Gemini log of one clip, read off the clock copy; retried once if any time is outside the clip."""
    from . import gemini, gen
    dur = a["duration"]
    part = {"kind": "video", "url": gen.upload(Path(a["clock"])), "name": f"{a['id'][:10]}.clock.mp4", "window": [None, None]}
    cost, j = 0.0, None
    for attempt in range(2):
        meta: dict = {}
        try:
            txt = gemini.generate([part], LOG_PROMPT.format(dur=dur), model=model, as_json=True, temperature=0.2,
                                  label=f"lib log {a['id'][:10]}", meta=meta)
        except RuntimeError as e:
            if "content_policy" not in str(e) and "PROHIBITED" not in str(e):
                raise
            # Gemini refuses some family footage (bath time). Record the refusal so scans stop paying to retry;
            # the clip stays findable by date and signals, and anyone can look at it with vid sheet.
            j = {"summary": "(not logged: Gemini refused this clip; look at it directly)", "segments": [], "moments": [],
                 "tags": ["unlogged"], "refused": True}
            write("insert into logs values(?,?,?,?,?,datetime('now'))", (a["id"], model, LOG_V, json.dumps(j), 0))
            index_log(a["id"], j, dur)
            return {"id": a["id"], "cost": 0.0, "moments": 0, "refused": True}
        cost += meta.get("cost") or 0
        try:
            j = json.loads(txt)
        except json.JSONDecodeError:
            j = None
        if isinstance(j, dict) and _valid(j, dur):
            break
    if not isinstance(j, dict):
        raise RuntimeError(f"log for {a['id'][:10]} did not parse")
    write("insert into logs values(?,?,?,?,?,datetime('now'))", (a["id"], model, LOG_V, json.dumps(j, ensure_ascii=False), cost))
    index_log(a["id"], j, dur)
    return {"id": a["id"], "cost": round(cost, 4), "moments": len(j.get("moments", []))}


def index_log(aid: str, j: dict, dur: float):
    clamp = lambda t: max(0.0, min(dur, float(t))) if isinstance(t, (int, float)) else None
    write("delete from segments where asset_id=?", (aid,))
    write("delete from moments where asset_id=?", (aid,))
    write("delete from fts where asset_id=?", (aid,))
    segs = [(aid, clamp(s.get("start")), clamp(s.get("end")), ",".join(s.get("who") or []), s.get("action"), s.get("emotion"),
             s.get("audio"), s.get("camera")) for s in j.get("segments", [])]
    moms = [(aid, clamp(m.get("t")), m.get("kind"), m.get("score"), m.get("what")) for m in j.get("moments", [])]
    write("insert into segments values(?,?,?,?,?,?,?,?)", segs, many=True)
    write("insert into moments values(?,?,?,?,?)", moms, many=True)
    fts = [(aid, "segment", s[1], s[2], None, " ".join(x for x in (s[4], s[5], s[6]) if x)) for s in segs]
    fts += [(aid, "moment", m[1], m[1], m[3], f"{m[2] or ''} {m[4] or ''}") for m in moms]
    fts.append((aid, "clip", 0, dur, j.get("highlight_score"),
                " ".join([j.get("summary") or "", j.get("setting") or "", " ".join(j.get("tags") or [])])))
    write("insert into fts values(?,?,?,?,?,?)", fts, many=True)
    b = j.get("best") or {}
    write("update assets set log_v=?, summary=?, highlight=?, best_start=?, best_end=?, tags=? where id=?",
          (LOG_V, j.get("summary"), j.get("highlight_score"), clamp(b.get("start")), clamp(b.get("end")),
           ",".join(j.get("tags") or []), aid))


MODELS = {"flash": "google/gemini-3.8-flash", "lite": "google/gemini-3.5-flash-lite", "pro": "google/gemini-3.1-pro-preview"}
PER_MIN = {"flash": 0.008, "lite": 0.004, "pro": 0.025}  # measured $/footage-minute


def scan(name: str | None, steps: list[str], jobs: int, model: str, limit: int | None, quote: bool) -> dict:
    assets = [a for a in members(name) if a["duration"] > 0.5]
    todo = {s: [a for a in assets if (s == "proxy" and not (a["proxy"] and Path(a["proxy"]).exists() and a["clock"]))
                or (s == "signals" and (a["signals_v"] or 0) < SIGNALS_V) or (s == "log" and (a["log_v"] or 0) < LOG_V)]
            for s in steps}
    if limit:
        todo = {s: v[:limit] for s, v in todo.items()}
    mins = {s: round(sum(a["duration"] for a in v) / 60, 1) for s, v in todo.items()}
    q = {"library": name, "assets": len(assets), "to_do": {s: len(v) for s, v in todo.items()}, "footage_minutes": mins,
         "log_cost_est": round(mins.get("log", 0) * PER_MIN[model], 2) if "log" in steps else 0}
    if quote:
        return q
    done: dict = {s: 0 for s in steps}
    errors: list = []
    cost = [0.0]

    need = {s: {a["id"] for a in v} for s, v in todo.items()}

    def run_one(a):
        a = rows("select * from assets where id=?", (a["id"],))[0]
        for s in steps:
            if a["id"] not in need[s]:
                continue
            try:
                if s == "proxy":
                    make_proxy(a)
                elif s == "signals":
                    if not a["proxy"]:
                        make_proxy(a)
                    signals(rows("select * from assets where id=?", (a["id"],))[0])
                elif s == "log":
                    if not a["clock"]:
                        make_proxy(a)
                    r = log(rows("select * from assets where id=?", (a["id"],))[0], MODELS[model])
                    cost[0] += r["cost"]
                done[s] += 1
            except Exception as e:  # one bad file must not stop a library scan
                errors.append({"id": a["id"][:10], "step": s, "error": str(e)[:300]})
                return
        n = sum(done.values())
        if n % 10 == 0:
            note(f"{done}  ${cost[0]:.2f}")

    order = {a["id"]: a for s in steps for a in todo[s]}
    pmap(run_one, list(order.values()), jobs)
    return {**q, "done": done, "log_cost": round(cost[0], 3), "errors": errors}


# ---------------------------------------------------------------------------------------------- reading

def short(aid: str) -> str:
    return aid[:8]


def where_dates(frm: str | None, to: str | None) -> tuple[str, list]:
    w, args = [], []
    if frm:
        w.append("a.captured_at >= ?"); args.append(frm)
    if to:
        w.append("a.captured_at < date(?, '+1 day')"); args.append(to)
    return (" and " + " and ".join(w)) if w else "", args


def status(name: str | None) -> dict:
    a = members(name)
    tot = sum(x["duration"] for x in a) / 60
    f = lambda k: round(sum(x["duration"] for x in a if k(x)) / 60, 1)
    spent = rows("select sum(cost) s from logs where asset_id in (select asset_id from collections where name=?)", (name,))[0]["s"] if name else \
        rows("select sum(cost) s from logs")[0]["s"]
    dates = [x["captured_at"] for x in a if x["captured_at"]]
    return {"library": name, "clips": len(a), "minutes": round(tot, 1),
            "from": min(dates) if dates else None, "to": max(dates) if dates else None,
            "minutes_with_proxy": f(lambda x: x["proxy"]), "minutes_with_signals": f(lambda x: (x["signals_v"] or 0) >= SIGNALS_V),
            "minutes_logged": f(lambda x: (x["log_v"] or 0) >= LOG_V), "log_spend": round(spent or 0, 2),
            "cameras": sorted({x["camera"] or "?" for x in a})}


def overview(name: str | None, frm: str | None, to: str | None, by: str) -> list[dict]:
    """The zoomed-out map: one row per day (or month), with the clips' summaries and the strongest moments."""
    wd, args = where_dates(frm, to)
    col = "substr(a.captured_at,1,10)" if by == "day" else "substr(a.captured_at,1,7)"
    lib = "join collections c on c.asset_id=a.id and c.name=?" if name else ""
    largs = [name] if name else []
    groups = rows(f"select {col} k, count(*) n, sum(a.duration) d, max(a.highlight) hi, sum(a.log_v>0) logged from assets a {lib} "
                  f"where 1=1 {wd} group by k order by k", largs + args)
    out = []
    for g in groups:
        top = rows(f"select m.asset_id, m.t, m.score, m.kind, m.what from moments m join assets a on a.id=m.asset_id {lib} "
                   f"where {col}=? order by m.score desc limit 4", largs + [g["k"]])
        clips = rows(f"select a.id, a.highlight, a.summary from assets a {lib} where {col}=? and a.summary is not null "
                     f"order by a.highlight desc limit 3", largs + [g["k"]])
        out.append({"when": g["k"], "clips": g["n"], "minutes": round(g["d"] / 60, 1), "logged": g["logged"],
                    "best_clip_score": g["hi"],
                    "top_moments": [f"{short(m['asset_id'])}@{m['t']:.1f} [{m['score']}] {m['kind']}: {m['what']}" for m in top],
                    "clips_sample": [f"{short(c['id'])} [{c['highlight']}] {c['summary']}" for c in clips]})
    return out


def _quality(aid: str, a: float, b: float) -> dict:
    s = rows("select avg(shake) shake, avg(sharp) sharp, avg(luma) luma, max(faces) faces, avg(aes) aes, max(lufs) lufs, "
             "group_concat(sound) sound from seconds where asset_id=? and t>=? and t<=?", (aid, int(a), int(b)))
    if not s or s[0]["sharp"] is None:
        return {}
    q = s[0]
    med = rows("select sharp from seconds where asset_id=? order by sharp", (aid,))
    m = med[len(med) // 2]["sharp"] if med else None
    sounds = sorted({x for x in (q["sound"] or "").split(",") if x})
    return {"shake": round(q["shake"] or 0, 1), "sharp_vs_clip": round((q["sharp"] or 0) / m, 2) if m else None,
            "faces": q["faces"], "aes": round(q["aes"], 2) if q["aes"] is not None else None,
            "sound": sounds[:4]}


def find(name: str | None, query: str, frm: str | None, to: str | None, kinds: list[str] | None, min_score: float | None,
         limit: int) -> list[dict]:
    """Full-text search over clip summaries, segments and moments, ranked by match then the moment's score."""
    wd, args = where_dates(frm, to)
    lib = "join collections c on c.asset_id=f.asset_id and c.name=?" if name else ""
    largs = [name] if name else []
    terms = " OR ".join(f'"{w}"' for w in re.findall(r"[\w']+", query))
    if not terms:
        die("empty query")
    sql = (f"select f.asset_id, f.kind, f.start, f.end, f.score, f.text, bm25(fts) rank, a.captured_at, a.duration "
           f"from fts f join assets a on a.id=f.asset_id {lib} where fts match ? {wd}")
    hits = rows(sql, largs + [terms] + args)
    if kinds:
        hits = [h for h in hits if h["kind"] in kinds]
    if min_score is not None:
        hits = [h for h in hits if (h["score"] or 0) >= min_score]
    hits.sort(key=lambda h: (h["rank"] - 0.3 * (h["score"] or 0)))
    out = []
    for h in hits[:limit]:
        a, b = h["start"] or 0, h["end"] or h["duration"]
        if h["kind"] == "moment":
            a, b = max(0, a - 3), min(h["duration"], a + 3)
        out.append({"ref": f"{short(h['asset_id'])}@{h['start']:.1f}" if h["kind"] == "moment" else f"{short(h['asset_id'])}@{a:.1f}-{b:.1f}",
                    "kind": h["kind"], "score": h["score"], "when": h["captured_at"], "text": h["text"][:220],
                    "quality": _quality(h["asset_id"], a, b)})
    return out


def best(name: str | None, frm: str | None, to: str | None, top: int, per_clip: int, kinds: list[str] | None) -> list[dict]:
    """The shortlist: the highest-scored moments, at most per_clip from any one clip, with quality alongside."""
    wd, args = where_dates(frm, to)
    lib = "join collections c on c.asset_id=m.asset_id and c.name=?" if name else ""
    largs = [name] if name else []
    ms = rows(f"select m.*, a.captured_at, a.duration from moments m join assets a on a.id=m.asset_id {lib} where 1=1 {wd} "
              f"order by m.score desc, a.highlight desc", largs + args)
    if kinds:
        ms = [m for m in ms if m["kind"] in kinds]
    seen: dict = {}
    out = []
    for m in ms:
        if seen.get(m["asset_id"], 0) >= per_clip:
            continue
        seen[m["asset_id"]] = seen.get(m["asset_id"], 0) + 1
        out.append({"ref": f"{short(m['asset_id'])}@{m['t']:.1f}", "score": m["score"], "kind": m["kind"], "when": m["captured_at"],
                    "what": m["what"], "quality": _quality(m["asset_id"], max(0, m["t"] - 2), m["t"] + 2)})
        if len(out) >= top:
            break
    return out


CHILD = {"baby_laughter": 3, "giggling": 3, "belly_laugh": 3, "laughter": 2, "babble": 1, "children_shouting": 1}


def heard(name: str | None, frm: str | None, to: str | None, sounds: dict | None, top: int, per_clip: int) -> list[dict]:
    """Where the child is heard: runs of seconds with her laughter or babble (Apple's sound events), longest and
    most laughing first. A text log follows what adults say to her; this finds her own voice, which carries a
    family film (41% of the seconds in the parents' own October film)."""
    sounds = sounds or CHILD
    wd, args = where_dates(frm, to)
    lib = "join collections c on c.asset_id=s.asset_id and c.name=?" if name else ""
    largs = [name] if name else []
    secs = rows(f"select s.asset_id, s.t, s.sound from seconds s join assets a on a.id=s.asset_id {lib} "
                f"where s.sound is not null {wd} order by s.asset_id, s.t", largs + args)
    runs, cur = [], None
    for x in secs:
        w = max((sounds.get(lab, 0) for lab in x["sound"].split(",")), default=0)
        if not w:
            continue
        if cur and cur["aid"] == x["asset_id"] and x["t"] - cur["b"] <= 2:
            cur["b"], cur["w"] = x["t"], cur["w"] + w
            cur["labels"].update(l for l in x["sound"].split(",") if l in sounds)
        else:
            cur = {"aid": x["asset_id"], "a": x["t"], "b": x["t"], "w": w, "labels": {l for l in x["sound"].split(",") if l in sounds}}
            runs.append(cur)
    runs.sort(key=lambda r: -r["w"])
    seen: dict = {}
    out = []
    for r in runs:
        if seen.get(r["aid"], 0) >= per_clip:
            continue
        seen[r["aid"]] = seen.get(r["aid"], 0) + 1
        a, b = max(0, r["a"] - 1), r["b"] + 2
        info = rows("select captured_at from assets where id=?", (r["aid"],))[0]
        seg = rows("select action from segments where asset_id=? and start<=? and end>=? limit 1", (r["aid"], r["b"], r["a"]))
        out.append({"ref": f"{short(r['aid'])}@{a:.0f}-{b:.0f}", "weight": r["w"], "heard": sorted(r["labels"]),
                    "when": info["captured_at"], "seen": seg[0]["action"][:160] if seg else None,
                    "quality": _quality(r["aid"], a, b)})
        if len(out) >= top:
            break
    return out


def clip(ref: str) -> dict:
    aid = resolve(ref)
    a = rows("select * from assets where id=?", (aid,))[0]
    segs = rows("select start,end,action,emotion,audio,camera from segments where asset_id=? order by start", (aid,))
    moms = rows("select t,kind,score,what from moments where asset_id=? order by t", (aid,))
    secs = rows("select t, shake, sharp, faces, aes, lufs, sound from seconds where asset_id=? order by t", (aid,))
    snd = [f"{s['t']}s {s['sound']}" for s in secs if s["sound"]]
    return {"id": aid, "path": str(path_of(aid)), "captured": a["captured_at"], "duration": round(a["duration"], 1),
            "size": f"{a['w']}x{a['h']}", "camera": a["camera"], "summary": a["summary"], "highlight": a["highlight"],
            "best": [a["best_start"], a["best_end"]], "tags": a["tags"],
            "segments": [f"{s['start']:.1f}-{s['end']:.1f} {s['action']} | {s['emotion']} | {s['audio']} | {s['camera']}" for s in segs],
            "moments": [f"{m['t']:.1f} [{m['score']}] {m['kind']}: {m['what']}" for m in moms],
            "sound_events": snd[:60]}


def ref_time(ref: str) -> float | None:
    """The instant a ref points at: a moment's own time, or the middle of a window."""
    if "@" not in ref:
        return None
    t = ref.rsplit("@", 1)[1]
    if "-" in t:
        a, b = t.split("-")
        return (float(a) + float(b)) / 2
    return float(t)


def ref_window(ref: str) -> tuple[Path, float | None, float | None]:
    """'abcd1234@12.5' or 'abcd1234@10-18' or a path: the file and window it names (a moment gets 3 s each side)."""
    if "@" not in ref:
        return path_of(resolve(ref)), None, None
    r, t = ref.rsplit("@", 1)
    p = path_of(resolve(r))
    if "-" in t:
        a, b = t.split("-")
        return p, float(a), float(b)
    x = float(t)
    return p, max(0.0, x - 3), x + 3
