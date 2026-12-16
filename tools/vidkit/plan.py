"""The film as data: one plan file that compiles to every generation batch and to the edit.

Shot-based films (adaptations, narrated shorts, ads) keep converging on the same machinery: a shot list
whose keyframes, video prompts, voice lines and sound all hang off shot ids, compiled once into the
animatic (keyframes with slow moves under the real voice) and again into the final cut (chosen takes).
Keeping it in one file means a change to a line, a shot length or a take re-times everything after it.

Plan schema (plan.json, paths relative to the plan's folder; any string may use {VAR} from "vars"):
{
  "fps": 24, "size": [1920, 1080], "loudness": -16, "duck": {"music_db": -8}, "fade_out": 3,
  "grade": "eq=saturation=0.95",              # optional: one ffmpeg look over the whole picture (titles excluded)
  "vars": {"SHORTY": "little Shorty (small calf, short neck, ...)", "STYLE": "...", "MOTION": "..."},
  "keyframe": {"endpoint": "fal-ai/nano-banana-pro/edit", "suffix": " {STYLE}", "args": {"aspect_ratio": "16:9"}},
  "upscale": {"dir": "clips-up"},               # optional: `vid plan jobs plan.json upscale` upscales every chosen take whole
                                               # (Topaz Proteus 1.5x by default) into dir; takes play from their upscale when it
                                               # is newer than the take (a retake keeps its name, so a stale upscale is ignored)
  "clip": {"endpoint": "bytedance/seedance-2.5/image-to-video", "suffix": " {MOTION}",
           "args": {"resolution": "720p"}, "min_s": 4, "max_s": 15, "pad_s": 1.0},
  "voice": {"endpoint": "elevenlabs/tts/eleven-v4", "takes": 2, "lead": 0.6, "gap": 0.35, "tail": 0.8,
            "speakers": {"N": {"voice": "George", "args": {"stability": 0.6}}, "S": {"voice": "Lily", "pitch": 2}}},
                                                 # "pitch": semitones applied in the mix (sets a child apart from an adult)
  "lines": [{"id": "p01a", "speaker": "N", "text": "Shorty was a happy little giraffe.", "tag": "", "take": 1}],
  "shots": [{
      "id": "s01", "scene": "meadow",          # a change of scene dissolves (plan "dissolve" seconds, default 0.8)
      "lines": ["p01a"], "min": 6,              # screen time = max(min, lead + lines + gaps + tail)
      "key": {"image": "plates/page-01.png"}  or  {"refs": ["refs/shorty.png", "src/page-01.png"], "prompt": "..."},
      "end": {...same forms, optional end frame},
      "motion": "what happens and how the camera moves",
      "take": {"src": "clips/s01.mp4", "in": 0.2},  # the chosen take; without "out" it keeps the shot's animatic
                                                 # length (talking shots: their synced speech) so the score stays on cue
                                                 # "speed": 0.8 plays it slower to hold a beat longer
                                                 # "hflip": true mirrors it to keep screen direction
                                                 # "vf": "crop=..." ffmpeg filters on the take (hide a stray limb, warm a shot)
      "clip_audio": false,                       # keep the take's own sound: false or a gain in dB
      "talk": true,                              # a character speaks on camera: lines are synced to the mouth
      "line_at": {"p01a": 1.2},                  # override where a line starts within the shot
      "xfade": 0.5, "sfx": [{"src": "audio/sfx/hop.wav", "at": 1.8, "gain_db": 0}],
      "xfade_type": "fadeblack",                 # any ffmpeg xfade type (default fade). A 0.8 s cross-dissolve between
                                                 # different sets ghosts big shapes over each other (gen-06: a giant face over
                                                 # the friends); soft wipes ghost at the edge and slides read as split panels.
                                                 # fadeblack is clean; keep fade for the same set at another time of day
      "pad_s": 2.5,                              # extra generated seconds past the animatic length (talking shots speak
                                                 # slower than the TTS line; gen-06 needed 1-2 s more on 8 of 12)
      "takes": 3}],                              # shots likely to break (necks and legs that bend, touch or cross,
                                                 # several characters acting): 3 full takes, named s01-t1..t3, to pick from.
                                                 # "draft_takes": 3 + "draft_pick": 2 instead makes 480p drafts and finishes
                                                 # the chosen one at 1080p (the only size drafts complete at; costs more).
  "beds": [{"id": "m1", "from": "s01", "to": "s06", "role": "music", "src": "audio/music/m1.mp3",
            "prompt": "...", "endpoint": "elevenlabs/music/v2.5", "args": {"force_instrumental": true},
            "lead_in": 1.0, "fade_in": 0, "fade_out": 3, "gain_db": 0, "loop": false}],
  "overlays": [{"src": "type/title.png", "shot": "s02", "at": 1.0, "dur": 6.5, "fade": 1.0}],
  "extra": {"audio": [], "video_tail": []}    # passed through into the edit
}
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .core import die, note, probe

DEFAULTS = {"fps": 24, "size": [1920, 1080], "loudness": -16, "dissolve": 0.8, "duck": {"music_db": -8}}
VOICE = {"endpoint": "elevenlabs/tts/eleven-v4", "takes": 2, "lead": 0.6, "gap": 0.35, "tail": 0.8, "speakers": {}}
CLIP = {"endpoint": "bytedance/seedance-2.5/image-to-video", "args": {"resolution": "720p"}, "min_s": 4, "max_s": 15, "pad_s": 1.0}
KEY = {"endpoint": "fal-ai/nano-banana-pro/edit", "args": {"aspect_ratio": "16:9"}}
UPSCALE = {"dir": "clips-up", "endpoint": "topaz/upscale/video/precision",
           "args": {"model": "Proteus", "upscale_factor": 1.5, "H264_output": True}}  # models/finishing.md


class Plan:
    def __init__(self, path: Path):
        self.path = Path(path).resolve()
        self.dir = self.path.parent
        raw = json.loads(self.path.read_text())
        self.vars = raw.get("vars", {})
        self.p = {**DEFAULTS, **self._sub(raw)}
        self.voice = {**VOICE, **self.p.get("voice", {})}
        self.clip = {**CLIP, **self.p.get("clip", {})}
        self.key = {**KEY, **self.p.get("keyframe", {})}
        self.upscale = {**UPSCALE, **self.p["upscale"]} if self.p.get("upscale") else None
        self.lines = {l["id"]: l for l in self.p.get("lines", [])}
        self.shots = self.p.get("shots", [])
        ids = [s["id"] for s in self.shots]
        if len(ids) != len(set(ids)):
            die(f"duplicate shot ids in {self.path.name}")
        for s in self.shots:
            for l in s.get("lines", []):
                if l not in self.lines:
                    die(f"shot {s['id']} names line {l}, which is not in lines")
        sync = self.dir / f"{self.path.stem}.sync.json"
        self.sync = json.loads(sync.read_text()) if sync.exists() else {}

    def _sub(self, v):
        if isinstance(v, str):
            for _ in range(4):  # vars may refer to vars
                n = re.sub(r"\{([A-Z][A-Z0-9_]*)\}", lambda m: str(self.vars.get(m.group(1), m.group(0))), v)
                if n == v:
                    break
                v = n
            return v
        if isinstance(v, list):
            return [self._sub(x) for x in v]
        if isinstance(v, dict):
            return {k: (x if k == "vars" else self._sub(x)) for k, x in v.items()}
        return v

    def abs(self, p: str) -> str:
        q = Path(p).expanduser()
        return str(q if q.is_absolute() else self.dir / q)

    # ---------------------------------------------------------------- takes
    def upscale_of(self, src: str) -> Path | None:
        """The upscale of a take's source, if the plan upscales and that file is newer than the source."""
        if not self.upscale:
            return None
        up, raw = Path(self.abs(self.upscale["dir"])) / Path(src).name, Path(self.abs(src))
        return up if up.exists() and raw.exists() and up.stat().st_mtime > raw.stat().st_mtime else None

    def take_src(self, take: dict) -> str:
        """The file a take plays from: its fresh upscale when there is one, else the take itself."""
        up = self.upscale_of(take["src"])
        return str(up.relative_to(self.dir)) if up else take["src"]

    # ---------------------------------------------------------------- voice
    def line_file(self, lid: str, take: int | None = None) -> str:
        l = self.lines[lid]
        return l.get("file") or f"audio/lines/{lid}-{take or l.get('take', 1)}.mp3"

    def line_dur(self, lid: str) -> float:
        f = Path(self.abs(self.line_file(lid)))
        return probe(f).get("duration", 0.0) if f.exists() else self.est_speech(self.lines[lid]["text"])

    @staticmethod
    def est_speech(text: str) -> float:
        return round(len(text.split()) / 2.5 + 0.3, 2)  # about 150 words a minute

    # ---------------------------------------------------------------- timing
    def take_fit(self, s: dict) -> tuple[float, float]:
        """(screen seconds, speed) of a shot's chosen take. With an explicit "out" the take decides. Without one,
        the shot keeps its animatic length so a score cut to the animatic stays on its cues; a talking shot runs
        as long as its synced speech needs; a clip too short for its shot plays slower (not below 0.75), except a
        talking shot, which is never slowed (it would drift off the mouth) and ends with its clip instead."""
        take = s["take"]
        a, src = float(take.get("in", 0)), Path(self.abs(self.take_src(take)))
        if take.get("out"):
            sp = float(take.get("speed", 1.0))
            return round((take["out"] - a) / sp, 3), sp
        have = (probe(src).get("duration", 0) if src.exists() else 0) - a - 0.05
        need = self.screen_dur({k: v for k, v in s.items() if k != "take"}, animatic=True)
        if s.get("talk") and s["id"] in self.sync:
            need = max(need, self.sync[s["id"]]["dur"])
        if take.get("speed"):
            return round(min(need, have / float(take["speed"])), 3), float(take["speed"])
        if have >= need:
            return round(need, 3), 1.0
        if s.get("talk"):
            note(f"{s['id']}: the take has {have:.2f} s for {need:.2f} s of talking shot; it ends with the clip")
            return round(have, 3), 1.0
        sp = max(0.75, have / need)
        if have / need < 0.75:
            note(f"{s['id']}: the take has {have:.2f} s for a {need:.2f} s shot even at 0.75 speed")
        return round(have / sp, 3), round(sp, 4)

    def screen_dur(self, s: dict, animatic: bool) -> float:
        if s.get("take") and not animatic:
            return self.take_fit(s)[0]
        if s["id"] in self.sync and not animatic:
            return self.sync[s["id"]]["dur"]
        v = self.voice
        ls = s.get("lines", [])
        need = v["lead"] + sum(self.line_dur(l) for l in ls) + v["gap"] * max(0, len(ls) - 1) + v["tail"] if ls else 0
        return round(max(float(s.get("min", 4)), need), 3)

    def layout(self, animatic: bool = False) -> list[dict]:
        # The renderer cuts every segment to whole frames, so durations and dissolves snap to frames here too;
        # otherwise the rounding accumulates and the voice drifts off the picture (0.25 s by 4 min in gen-04).
        fps = float(self.p["fps"])
        snap = lambda x: round(round(float(x) * fps) / fps, 4)
        rows, t, prev = [], 0.0, None
        for s in self.shots:
            d = snap(self.screen_dur(s, animatic))
            xf = s.get("xfade")
            if xf is None:
                xf = self.p["dissolve"] if prev is not None and s.get("scene") and s.get("scene") != prev.get("scene") else 0
            xf = snap(min(float(xf), d / 2)) if prev is not None else 0
            start = t - xf
            rows.append({"id": s["id"], "scene": s.get("scene"), "start": round(start, 3), "dur": d, "xfade": xf})
            t, prev = start + d, s
        return rows

    # ---------------------------------------------------------------- jobs
    def _image_job(self, s: dict, which: str) -> dict | None:
        k = s.get(which)
        if not k or "prompt" not in k:
            return None
        name = s["id"] if which == "key" else f"{s['id']}-end"
        args = {**self.key.get("args", {}), **k.get("args", {}), "prompt": k["prompt"] + self.key.get("suffix", ""),
                "image_urls": [self.abs(r) for r in k.get("refs", [])]}
        return {"endpoint": k.get("endpoint", self.key["endpoint"]), "name": name, "out": self.abs("keys"),
                "args": args, "note": f"keyframe {name}"}

    def key_image(self, s: dict, which: str = "key") -> str | None:
        k = s.get(which)
        if not k:
            return None
        if "image" in k:
            return self.abs(k["image"])
        return self.abs(f"keys/{s['id'] if which == 'key' else s['id'] + '-end'}.png")

    def jobs(self, kind: str, ids: list[str] | None = None) -> list[dict]:
        pick = [s for s in self.shots if not ids or s["id"] in ids]
        if kind == "keys":
            # a key built from another key (an edit of an approved neighbour) can only run once that key exists:
            # hold it back for a second wave instead of letting a parallel batch fail on the missing file
            jobs = [j for s in pick for w in ("key", "end") if (j := self._image_job(s, w))]
            ready = [j for j in jobs if all(Path(r).exists() for r in j["args"]["image_urls"])]
            if len(ready) < len(jobs):
                note(f"{len(jobs) - len(ready)} keyframes wait for keys not made yet "
                     f"({', '.join(j['name'] for j in jobs if j not in ready)}): run this again after the batch")
            return ready
        if kind in ("clips", "drafts"):
            out, rows = [], {r["id"]: r for r in self.layout(animatic=True)}
            for s in pick:
                if not s.get("motion") or (kind == "drafts" and not s.get("draft_takes")):
                    continue
                secs = min(self.clip["max_s"], max(self.clip["min_s"], math.ceil(rows[s["id"]]["dur"] + s.get("pad_s", self.clip["pad_s"]))))
                args = {**self.clip.get("args", {}), **s.get("clip_args", {}),
                        "prompt": s["motion"] + self.clip.get("suffix", ""), "image_url": self.key_image(s), "duration": str(secs)}
                if s.get("end"):
                    args["end_image_url"] = self.key_image(s, "end")
                if kind == "clips":
                    n = int(s.get("takes", 1))
                    for k in range(1, n + 1):
                        out.append({"endpoint": s.get("clip_endpoint", self.clip["endpoint"]), "out": self.abs("clips"),
                                    "name": s["id"] if n == 1 else f"{s['id']}-t{k}", "args": args,
                                    "note": f"shot {s['id']}{'' if n == 1 else f' take {k}'}: {s['motion'][:80]}"})
                    continue
                for k in range(1, int(s["draft_takes"]) + 1):
                    out.append({"endpoint": s.get("clip_endpoint", self.clip["endpoint"]), "name": f"{s['id']}-d{k}",
                                "out": self.abs("clips/drafts"), "args": {**args, "draft": True, "resolution": "480p"},
                                "note": f"draft take {k} of shot {s['id']}: {s['motion'][:70]}"})
            return out
        if kind == "complete":
            out = []
            for s in pick:
                k = s.get("draft_pick")
                if not k:
                    continue
                side = Path(self.abs(f"clips/drafts/{s['id']}-d{k}.json"))
                if not side.exists():
                    die(f"{s['id']}: draft take {k} has not been generated")
                did = (json.loads(side.read_text()).get("result") or {}).get("draft_id")
                if not did:
                    die(f"{s['id']}: draft take {k} returned no draft_id")
                ep = s.get("clip_endpoint", self.clip["endpoint"]).rsplit("/", 1)[0] + "/draft/complete"
                ep = re.sub(r"/us/draft/complete$", "/draft/complete", ep)
                out.append({"endpoint": ep, "name": s["id"], "out": self.abs("clips"), "args": {"draft_id": did},
                            "note": f"finish draft take {k} of shot {s['id']} at 1080p"})
            return out
        if kind == "upscale":
            if not self.upscale:
                die('the plan has no "upscale" block: add {"upscale": {"dir": "clips-up"}}')
            u, out, seen = self.upscale, [], set()
            udir = Path(self.abs(u["dir"]))
            for s in pick:
                src = (s.get("take") or {}).get("src")
                if not src or src in seen or self.upscale_of(src):
                    continue
                seen.add(src)
                name = Path(src).stem
                stale = [f for f in (udir / f"{name}.mp4", udir / f"{name}.json") if f.exists()]
                if stale:  # the batch skips names it has finished, so a replaced take's upscale must move aside first
                    (udir / "old").mkdir(parents=True, exist_ok=True)
                    for f in stale:
                        f.rename(udir / "old" / f"{f.stem}-{int(f.stat().st_mtime)}{f.suffix}")
                    note(f"{s['id']}: moved the stale upscale of {Path(src).name} to {u['dir']}/old")
                out.append({"endpoint": u["endpoint"], "name": name, "out": str(udir), "note": f"upscale of {s['id']}'s take",
                            "args": {**u.get("args", {}), "video_url": self.abs(src)}})
            return out
        if kind == "voice":
            v, out = self.voice, []
            want = {l for s in pick for l in s.get("lines", [])} if ids else set(self.lines)
            for lid, l in self.lines.items():
                if lid not in want or l.get("file"):
                    continue
                sp = v["speakers"].get(l["speaker"], {})
                text = (l.get("tag", "") + " " + l["text"]).strip()
                for k in range(1, int(l.get("takes", sp.get("takes", v["takes"]))) + 1):
                    out.append({"endpoint": sp.get("endpoint", v["endpoint"]), "name": f"{lid}-{k}", "out": self.abs("audio/lines"),
                                "args": {**v.get("args", {}), **sp.get("args", {}), "text": text, "voice": sp.get("voice", "Rachel")},
                                "note": f"line {lid} ({l['speaker']}) take {k}"})
            return out
        if kind == "music":
            rows = {r["id"]: r for r in self.layout()}
            out = []
            for b in self.p.get("beds", []):
                if not b.get("prompt") or (ids and b["id"] not in ids and b["from"] not in ids):
                    continue
                a, z = rows[b["from"]], rows[b["to"]]
                length = z["start"] + z["dur"] - a["start"] + float(b.get("lead_in", 1.0)) + 3
                for k in range(1, int(b.get("takes", 2)) + 1):
                    out.append({"endpoint": b.get("endpoint", "elevenlabs/music/v2.5"), "name": f"{b['id']}-{k}",
                                "out": self.abs("audio/music"), "note": f"bed {b['id']} take {k}",
                                "args": {**b.get("args", {}), "prompt": b["prompt"], "music_length_ms": int(math.ceil(length) * 1000)}})
            return out
        die(f"unknown job kind {kind}: keys | clips | drafts | complete | upscale | voice | music")

    # ---------------------------------------------------------------- edit
    def edit(self, animatic: bool = False) -> tuple[dict, list[dict]]:
        rows = self.layout(animatic)
        at = {r["id"]: r for r in rows}
        v, video, audio = self.voice, [], []
        for i, (s, r) in enumerate(zip(self.shots, rows)):
            take = s.get("take")
            if take and not animatic:
                sp, src = self.take_fit(s)[1], self.take_src(take)
                out = take.get("in", 0) + r["dur"] * sp
                if src != take["src"]:  # an upscale comes back about a frame short: clamp the out point to it
                    out = min(out, probe(Path(self.abs(src))).get("duration", out) - 0.01)
                e = {"src": src, "in": take.get("in", 0), "out": round(out, 3), "speed": sp,
                     "audio": s.get("clip_audio", False), **({"hflip": True} if take.get("hflip") else {}),
                     **({"vf": take["vf"]} if take.get("vf") else {})}
            else:
                img = self.key_image(s)
                if img and not Path(img).exists() and (s.get("key") or {}).get("refs"):
                    note(f"{s['id']}: keyframe not made yet, using its first reference as a placeholder")
                    img = self.abs(s["key"]["refs"][0])
                if not img or not Path(img).exists():
                    die(f"shot {s['id']} has no keyframe image yet and no take")
                z = ([1.0, 0.5, 0.5], [1.08, 0.5, 0.48]) if i % 2 == 0 else ([1.08, 0.5, 0.48], [1.0, 0.5, 0.5])
                e = {"src": img, "dur": r["dur"], "motion": s.get("still_motion") or {"from": z[0], "to": z[1]}}
            if r["xfade"]:
                e["xfade"] = {"type": s.get("xfade_type", "fade"), "dur": r["xfade"]}
            e["note"] = s["id"]
            video.append(e)
            # voice: synced to the mouth, or laid in order from the shot's start
            if s["id"] in self.sync and not animatic:
                audio += [dict(x, at=round(r["start"] + x["at"], 3)) for x in self.sync[s["id"]]["audio"]]
            else:
                t = r["start"] + v["lead"]
                for lid in s.get("lines", []):
                    t = r["start"] + s.get("line_at", {}).get(lid, t - r["start"])
                    audio.append({"src": self.line_file(lid), "at": round(t, 3), "role": "voice", "note": lid})
                    t += self.line_dur(lid) + v["gap"]
            cin = (take or {}).get("in", 0) if not animatic else 0
            csp = self.take_fit(s)[1] if take and not animatic else 1.0
            for fx in s.get("sfx", []):  # spot effects are timed in the shot's own clip time
                audio.append({**fx, "at": round(r["start"] + (fx["at"] - cin) / csp, 3), "role": fx.get("role", "sfx")})
        for e in audio:  # a speaker's "pitch" (semitones) applies to every line and synced phrase of theirs
            l = self.lines.get(str(e.get("note", "")).split(" ")[0]) if e.get("role") == "voice" else None
            if l and v["speakers"].get(l["speaker"], {}).get("pitch"):
                e["pitch"] = v["speakers"][l["speaker"]]["pitch"]
        total = rows[-1]["start"] + rows[-1]["dur"] if rows else 0
        for b in self.p.get("beds", []):
            src = b.get("src") or f"audio/music/{b['id']}-{b.get('take', 1)}.mp3"
            if not Path(self.abs(src)).exists():
                note(f"bed {b['id']}: {src} not made yet, left out")
                continue
            a0 = max(0.0, at[b["from"]]["start"] - float(b.get("lead_in", 1.0 if b.get("role", "music") == "music" else 0)))
            a1 = at[b["to"]]["start"] + at[b["to"]]["dur"]
            e = {"src": src, "at": round(a0, 3), "role": b.get("role", "music"), "gain_db": b.get("gain_db", 0),
                 "fade_in": b.get("fade_in", 0 if a0 == 0 else 2), "fade_out": b.get("fade_out", 3), "note": b["id"]}
            blen = probe(Path(self.abs(src))).get("duration", 0)
            if b.get("loop") and blen:
                n = 0
                while a0 + n * (blen - 0.5) < a1:
                    seg = min(blen, a1 - (a0 + n * (blen - 0.5)) + 0.5)
                    audio.append({**e, "at": round(a0 + n * (blen - 0.5), 3), "out": round(seg, 3),
                                  "fade_in": e["fade_in"] if n == 0 else 0.5})
                    n += 1
            else:
                e["out"] = round(min(blen or a1 - a0, a1 - a0 + float(b.get("fade_out", 3))), 3)
                audio.append(e)
        overlays = [{**{k: o[k] for k in o if k != "shot"}, "at": round(at[o["shot"]]["start"] + o.get("at", 0), 3)} if "shot" in o else o
                    for o in self.p.get("overlays", [])]
        extra = self.p.get("extra", {})
        tl = {"fps": self.p["fps"], "size": self.p["size"], "loudness": self.p["loudness"], "duck": self.p["duck"],
              "video": video + extra.get("video_tail", []), "audio": audio + extra.get("audio", []), "overlays": overlays}
        for k in ("captions", "caption_style", "fade_out", "grade"):
            if k in self.p:
                tl[k] = self.p[k]
        return tl, rows

    # ---------------------------------------------------------------- checks
    def check(self) -> dict:
        from . import gen
        rows = self.layout(animatic=True)
        issues = []
        for s, r in zip(self.shots, rows):
            for which in ("key", "end"):
                k = s.get(which)
                if k and "image" in k and not Path(self.abs(k["image"])).exists():
                    issues.append(f"{s['id']}: {which} image missing ({k['image']})")
                for ref in (k or {}).get("refs", []):
                    if not Path(self.abs(ref)).exists():
                        issues.append(f"{s['id']}: reference missing ({ref})")
            if s.get("key") and "prompt" in s["key"] and not Path(self.key_image(s)).exists():
                issues.append(f"{s['id']}: keyframe not generated yet (the animatic uses its first reference)")
            if s.get("take") and not Path(self.abs(s["take"]["src"])).exists():
                issues.append(f"{s['id']}: take missing ({s['take']['src']})")
            if r["dur"] > self.clip["max_s"] and s.get("motion"):
                issues.append(f"{s['id']}: {r['dur']} s on screen is longer than one {self.clip['max_s']} s generation: split it")
        final = {r["id"]: r for r in self.layout()}
        for b in self.p.get("beds", []):  # beds are often made to the animatic, then the cut grows
            src = Path(self.abs(b.get("src") or f"audio/music/{b['id']}-{b.get('take', 1)}.mp3"))
            if b.get("loop") or not src.exists() or b["from"] not in final:
                continue
            start = final[b["from"]]["start"] - float(b.get("lead_in", 1.0))
            span = final[b["to"]]["start"] + final[b["to"]]["dur"] - start
            role = b.get("role", "music")
            nxt = [final[o["from"]]["start"] - float(o.get("lead_in", 1.0)) for o in self.p.get("beds", [])
                   if o is not b and o.get("role", "music") == role and o["from"] in final
                   and final[o["from"]]["start"] - float(o.get("lead_in", 1.0)) > start]
            if nxt:  # the next cue taking over early covers this one's tail
                span = min(span, min(nxt) - start)
            from .eyes import silences
            have = probe(src).get("duration", 0)
            tail = [s for s in silences(src, db=-40, min_s=0.5) if s[1] >= have - 0.3]  # music often ends well before its file does
            sound = tail[-1][0] if tail else have
            if sound + 1.0 < span:
                issues.append(f"bed {b['id']}: music is audible for {sound:.1f} s (file {have:.1f} s) but must fill a {span:.1f} s "
                              f"stretch ({b['from']}-{b['to']}) in the cut: it will go silent early")
        for sid, v in self.sync.items():  # synced lines and the narration laid between them must not talk over each other
            es = sorted(v["audio"], key=lambda e: e["at"])
            if es and es[0]["at"] < 0:
                issues.append(f"{sid}: {es[0]['note']} starts {-es[0]['at']:.2f} s before the shot does, over the previous shot")
            for x, y in zip(es, es[1:]):
                end = x["at"] + probe(Path(self.abs(x["src"]))).get("duration", 0)
                if end > y["at"] + 0.05:
                    issues.append(f"{sid}: '{x['note'][:30]}' still playing when '{y['note'][:30]}' starts ({end - y['at']:.2f} s overlap):"
                                  " cut away for the narration or hold a frame (recipes/dialogue-sync.md)")
        unused = set(self.lines) - {l for s in self.shots for l in s.get("lines", [])}
        if unused:
            issues.append(f"lines in no shot: {sorted(unused)}")
        made = sorted(str(f.relative_to(self.dir)) for f in (self.dir / "type").glob("*.png")) if (self.dir / "type").is_dir() else []
        placed = {o["src"] for o in self.p.get("overlays", [])} | {v.get("src") for v in self.p.get("extra", {}).get("video_tail", [])}
        if made and not any(m in placed for m in made):  # gen-08: both cards were made and never placed in the cut
            issues.append(f"cards in type/ are not in the cut ({', '.join(made)}): place them as \"overlays\"")
        order = [l for s in self.shots for l in s.get("lines", [])]
        if order != [l for l in self.lines if l in order]:
            issues.append("shots speak the lines in a different order from the lines list")
        missing_voice = [l for l in self.lines if not Path(self.abs(self.line_file(l))).exists()]
        cost = {k: gen.quote(self.jobs(k)) for k in ("keys", "clips", "voice", "music")}
        total = rows[-1]["start"] + rows[-1]["dur"] if rows else 0
        return {"shots": len(self.shots), "lines": len(self.lines), "length_s": round(total, 1),
                "voice_timing": "measured" if not missing_voice else f"estimated for {len(missing_voice)} lines without audio",
                "issues": issues, "quote_if_all_generated": cost,
                "scenes": [{"scene": r["scene"], "from": r["id"], "start": r["start"]} for i, r in enumerate(rows)
                           if i == 0 or r["scene"] != rows[i - 1]["scene"]]}

    def voicecheck(self) -> dict:
        """Every take of every line: words against the script, pitch against the speaker's first line."""
        from . import audio
        out, refs = [], {}
        for lid, l in self.lines.items():
            sp = l["speaker"]
            for k in range(1, int(l.get("takes", self.voice["speakers"].get(sp, {}).get("takes", self.voice["takes"]))) + 1):
                f = Path(self.abs(self.line_file(lid, k) if not l.get("file") else l["file"]))
                if not f.exists():
                    continue
                said = audio.words(f).get("text", "")
                sd = audio.script_diff(said, l["text"])
                pit = audio.pitch(f)
                if pit.get("median_hz"):  # the speaker's first take with a measurable pitch is the reference
                    refs.setdefault(sp, pit["median_hz"])
                ref = refs.get(sp)
                st = 12 * math.log2(pit["median_hz"] / ref) if pit.get("median_hz") and ref else None
                out.append({"line": lid, "take": k, "speaker": sp, "chosen": not l.get("file") and k == int(l.get("take", 1)),
                            "words_ok": sd["match"], "word_diffs": sd["diffs"] or None, "median_hz": pit.get("median_hz"),
                            "semitones_vs_speaker": round(st, 1) if st is not None else None,
                            "flag": not sd["match"] or (st is not None and abs(st) > 3)})
        return {"takes": len(out), "flagged": [x for x in out if x["flag"]], "all": out}


def run(cmd: str, path: Path, kind: str | None = None, ids: list[str] | None = None, animatic: bool = False,
        out: str | None = None) -> dict:
    p = Plan(path)
    if cmd == "check":
        return p.check()
    if cmd == "jobs":
        from . import gen
        jobs = p.jobs(kind, ids)
        dest = Path(out) if out else p.dir / f"jobs-{kind}.json"
        dest.write_text(json.dumps(jobs, indent=1, ensure_ascii=False))
        return {"wrote": str(dest), **gen.quote(jobs), "run": f"vid bg {kind} -- vid gen batch {dest}"}
    if cmd == "edit":
        tl, rows = p.edit(animatic)
        dest = Path(out) if out else p.dir / ("edit-animatic.json" if animatic else "edit.json")
        dest.write_text(json.dumps(tl, indent=1, ensure_ascii=False))
        (p.dir / f"{p.path.stem}.layout.json").write_text(json.dumps(rows, indent=1))
        total = rows[-1]["start"] + rows[-1]["dur"] if rows else 0
        return {"wrote": str(dest), "length_s": round(total, 1), "shots": len(rows),
                "takes_used": sum(1 for s in p.shots if s.get("take")) if not animatic else 0,
                "render": f"vid bg render -- vid render {dest} renders/{dest.stem}.mp4 --preview"}
    if cmd == "sync":
        from . import audio
        res = dict(p.sync)
        for s in p.shots:
            if not s.get("talk") or not s.get("take") or (ids and s["id"] not in ids):
                continue
            take, cin = s["take"], s["take"].get("in", 0)
            placed, last_end, pending = [], 0.0, []
            for lid in s.get("lines", []):
                l = p.lines[lid]
                if l["speaker"] == s.get("talk") or (s["talk"] is True and l["speaker"] != "N"):
                    r = audio.sync(Path(p.abs(p.take_src(take))), Path(p.abs(p.line_file(lid))), p.dir / "audio" / "sync", 0.0, cin)
                    if not r["audio"]:
                        note(f"{s['id']} {lid}: the clip never mouths this line; laid as narration")
                        pending.append(lid)
                        continue
                    first = r["audio"][0]["at"]
                    t = first - 0.25  # narration that comes before this line sits just ahead of it
                    for n in reversed(pending):
                        t -= p.line_dur(n)
                        placed.append({"src": p.line_file(n), "at": round(t, 3), "role": "voice", "note": n})
                        t -= p.voice["gap"]
                    pending = []
                    placed += [{"src": str(Path(e["src"]).relative_to(p.dir)), "at": e["at"], "role": "voice",
                                "note": f"{lid} {e['text']}"} for e in r["audio"]]
                    last_end = r["audio"][-1]["at"] + probe(Path(r["audio"][-1]["src"])).get("duration", 0)
                    if r["unmatched_phrases"]:
                        note(f"{s['id']} {lid}: unmatched {r['unmatched_phrases']}")
                else:
                    pending.append(lid)
            t = last_end + 0.3
            for n in pending:
                placed.append({"src": p.line_file(n), "at": round(t, 3), "role": "voice", "note": n})
                t += p.line_dur(n) + p.voice["gap"]
                last_end = t
            placed.sort(key=lambda e: e["at"])
            res[s["id"]] = {"audio": placed, "dur": round(max(float(s.get("min", 4)), last_end + p.voice["tail"]), 3)}
        dest = p.dir / f"{p.path.stem}.sync.json"
        dest.write_text(json.dumps(res, indent=1))
        return {"wrote": str(dest), "shots": sorted(res)}
    if cmd == "voicecheck":
        return p.voicecheck()
    die(f"unknown plan command {cmd}")
