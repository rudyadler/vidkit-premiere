"""Selects -> timeline: the edit of a footage film kept as a list of chosen moments, compiled to the
timeline JSON `vid render` takes. The selects file is the editor's record (what, where, why); this turns it
into clips, sound levels, music dips, music cues pinned to the cut, titles and chapter labels.

selects.json: {"title": optional, "title_dur": 3, "fade_out": 3, "loudness": -16, "level_strength": 1 (0.5 keeps more of each clip's own loudness),
  "title_over": s (the title stays over the first shot as it fades up), "duck_footage": {"music_db": -10, "threshold_db": -34} (music dips while the footage's own sound is loud), "snap_cuts": 0.25 (move each hard cut up to this many seconds onto a beat of the first music cue; see snap_cuts), "grade": "eq=... (on every footage clip, not cards)", "selects": [
  {"id": "<library asset id or file>", "in": s, "out": s, "why": "...",
   "kind": "hold" | "frag",      # hold: its own sound carries it (leveled -23 LUFS, music dips 12 dB);
                                 # frag: the music carries it (sound at -28, music dips 4 dB)
   "level": LUFS, "duck": dB, "compress": false, "audio": false | dB (extra gain on this clip's sound),     # overrides
   "audio_from": {"id", "in", "out"},   # this picture with another clip's sound (an L-cut of a line)
   "carry": [{"id", "in", "out", "offset"}],   # a line from another clip laid over this shot, which keeps its sound
   "say": [[from, to, "text"]],   # captions, in this clip's source seconds (a reel watched muted)
   "xf": s,                       # dissolve into this select
   "speed": 0.5,                  # play slower or faster (the select's length on screen is (out - in) / speed)
   "beside": [{"id", "in", "focus"}],   # one or two more clips side by side with this one (vertical phone clips)
   "fit": "blur" | "contain", "focus": [x, y], "focus_to": [x, y], "zoom": z,   # framing (`vid reframe`); by
                                 # default a clip much narrower than the frame goes over a blurred fill
   "month": "December"},          # a chapter label: <dir>/month-december.png over this shot's start
  {"card": "December", "dur": 2.5, "xf": s}]}   # a chapter card over black: <dir>/card-december.png
title.png beside the selects file becomes a title over black at the start.

music.json: {"cues": [{"src": file, "start_at": i, "offset": s, "in": s, "out": s, "gain_db": 0,
  "fade_in": s, "fade_out": s, "end_at": j, "ends": s, "end_offset": s, "snap": true}]}
A cue starts at select i on the cut (plus offset); i may name the select by clip id or card word ("c5de02d9#2",
"December", "end"), so cues follow the edit when clips change length or selects come and go. With
end_at (a select index; past the last = the film's end) and ends (where the cue's music finishes in its
file), it enters part-way so its real ending lands there; snap moves that entry to the nearest downbeat.
"""
from __future__ import annotations

import json
from pathlib import Path

from .core import kind as file_kind
from .library import db

HOLD_LUFS, FRAG_LUFS, HOLD_DUCK, FRAG_DUCK = -23, -28, -12, -4


def shape(src: str) -> float:
    """Display aspect (w/h after rotation) of a library clip, or of a file."""
    r = db().execute("select w, h, rotation from assets where id like ?", (src + "%",)).fetchone()
    if r:
        w, h, rot = r
        return (h / w) if abs(rot or 0) == 90 else (w / h)
    from .core import probe
    p = probe(Path(src))
    return p["width"] / p["height"]


def build(selects_path: Path, music_path: Path | None, out: Path, size=(1920, 1080), fps=24000 / 1001,
          title_dur=3.0, fade_out=3.0):
    sj = json.loads(selects_path.read_text())
    snapped = snap_cuts(sj, selects_path, music_path, out, size, fps, title_dur, fade_out) if sj.get("snap_cuts") else None
    res = compile_selects(sj, selects_path, music_path, out, size, fps, title_dur, fade_out)
    if snapped is not None:
        res["snapped"] = snapped
    return res


def snap_cuts(sj: dict, selects_path: Path, music_path: Path | None, out: Path, size, fps, title_dur, fade_out) -> dict:
    """Move each hard cut onto the nearest beat of the first music cue, by at most sj["snap_cuts"] seconds, by
    changing out points (never into a spoken word, never shorter than 1 s). The drift this adds is taken back off
    the last select's out, so a cue whose ending is pinned to the film's end keeps the beat grid the cuts were
    snapped to. Edits sj's selects in place; returns the change made to each."""
    if not (music_path and music_path.exists()):
        return {}
    import tempfile
    from .audio import beats as beat_grid
    tol = float(sj["snap_cuts"])
    with tempfile.TemporaryDirectory() as td:
        dry = compile_selects(json.loads(json.dumps(sj)), selects_path, music_path, Path(td) / "e.json", size, fps, title_dur, fade_out)
        tl = json.loads((Path(td) / "e.json").read_text())
    cue = next((a for a in tl["audio"] if a["role"] == "music"), None)
    if not cue:
        return {}
    c_in = float(cue.get("in", 0))
    grid = [cue["at"] + b - c_in for b in beat_grid(Path(cue["src"]))["beats"] if b >= c_in and (b <= cue["out"] if "out" in cue else True)]
    sel, starts, moved, shift = sj["selects"], dry["starts"], {}, 0.0
    for i in range(len(sel) - 1):
        s, nxt = sel[i], sel[i + 1]
        if s.get("card") or nxt.get("card") or nxt.get("xf") or float(s.get("speed") or 1) != 1:
            continue
        cut = starts[i + 1] + shift
        ws = spoken(s["id"])
        for g in sorted((g for g in grid if abs(g - cut) <= tol), key=lambda g: abs(g - cut)):
            new_out = round(s["out"] + g - cut, 3)
            if new_out - s["in"] >= 1.0 and not any(w["s"] + 0.03 < new_out < w["e"] - 0.03 for w in ws):
                moved[i] = round(g - cut, 3)
                shift += g - cut
                s["out"] = new_out
                break
    last = sel[-1]
    if shift and not last.get("card"):
        new_out = round(last["out"] - shift, 3)
        if not any(w["s"] + 0.03 < new_out < w["e"] - 0.03 for w in spoken(last["id"])):
            last["out"] = new_out
            moved[len(sel) - 1] = round(-shift, 3)
    return moved


def compile_selects(sj: dict, selects_path: Path, music_path: Path | None, out: Path, size, fps, title_dur, fade_out):
    title_dur = float(sj.get("title_dur", title_dur))  # a title held under a dissolve into the first shot needs ~4 s
    base = selects_path.parent.resolve()
    video, starts, t, lines = [], [], 0.0, []
    title, black, cards, caps = base / "title.png", base / "black.png", [], []
    if not black.exists() and (title.exists() or any(s.get("card") for s in sj["selects"])):
        from PIL import Image
        Image.new("RGB", size, (0, 0, 0)).save(black)
    if title.exists():
        video.append({"src": str(black), "dur": title_dur, "note": "title"})
        t = title_dur
    for i, s in enumerate(sj["selects"]):
        xf = float(s.get("xf") or 0)
        if not video:
            xf = 0
        t -= xf
        starts.append(round(t, 3))
        if s.get("card"):  # a chapter card: the word in the title's type over black (card-<word>.png beside the file)
            dur = float(s.get("dur", 2.5))
            c = {"src": str(black), "dur": dur, "note": "card " + s["card"]}
            if xf:
                c["xfade"] = {"type": "fade", "dur": xf}
            video.append(c)
            cards.append((t + xf, dur - xf, base / f"card-{s['card'].lower()}.png"))
            t += dur
            continue
        kind = s.get("kind", "hold")
        c = {"src": s["id"], "in": s["in"], "out": s["out"], "note": s.get("why", "")[:90]}
        if file_kind(Path(s["id"])) == "image":  # a still (a held last frame): shown for out - in seconds
            c = {"src": s["id"], "dur": s["out"] - s["in"], "note": s.get("why", "")[:90]}
        if xf:
            c["xfade"] = {"type": "fade", "dur": xf}
        if s.get("audio_from"):  # picture from this clip, sound from another (an L-cut of a line over a better face)
            c["audio"] = False
            af = s["audio_from"]
            lines.append({"src": af["id"], "at": round(t + float(af.get("offset", 0)), 3), "in": af["in"], "out": af["out"],
                          "role": "voice", "gain_db": af.get("gain_db", -3), "fade_in": 0.05, "fade_out": 0.1})
        elif s.get("audio") is False:
            c["audio"] = False
        else:
            c["level"] = s.get("level", FRAG_LUFS if kind == "frag" else HOLD_LUFS)
            if isinstance(s.get("audio"), (int, float)) and not isinstance(s.get("audio"), bool):
                c["audio"] = s["audio"]  # extra dB on top of the leveling: lifts one line that level_strength holds back
        for ln in s.get("carry", []):  # another clip's line laid over this shot, which keeps its own sound
            lines.append({"src": ln["id"], "at": round(t + float(ln.get("offset", 0)), 3), "in": ln["in"], "out": ln["out"],
                          "role": "voice", "gain_db": ln.get("gain_db", -3), "fade_in": 0.05, "fade_out": 0.15})
        for a, b, text in s.get("say", []):  # captions, timed in the source clip's seconds
            sp = float(s.get("speed") or 1)
            caps.append({"text": text, "start": round(t + max(0.0, a - s["in"]) / sp, 2), "end": round(t + (min(b, s["out"]) - s["in"]) / sp, 2)})
        duck = s.get("duck", HOLD_DUCK if kind == "hold" else FRAG_DUCK)
        if "compress" in s:
            c["compress"] = s["compress"]
        if duck:
            c["duck"] = duck
        vf = ",".join(x for x in (s.get("vf"), sj.get("grade")) if x)  # the grade goes on footage only, so cards stay black
        if vf:
            c["vf"] = vf
        # A clip much narrower than the frame (a phone clip in a landscape film) goes over a blurred fill of itself;
        # a somewhat narrower one (a square DJI clip in a 16:9 film) is cropped a little high, where faces usually are.
        # A clip wider than the frame (landscape into a vertical reel) is cropped: set its focus with `vid reframe`. A select can set fit/focus.
        a, target = shape(s["id"]), size[0] / size[1]
        if s.get("fit"):
            c["fit"] = s["fit"]
        elif a < target * 0.5:
            c["fit"] = "blur"
        elif a < target * 0.9:
            c["focus"] = [0.5, 0.42]
        for k in ("focus", "focus_to"):
            if s.get(k):
                c[k] = s[k]
        if s.get("beside"):
            c["beside"] = [{**b, "src": b.get("src") or b["id"]} for b in s["beside"]]
            c.pop("fit", None)
        if s.get("zoom"):
            c["zoom"] = s["zoom"]
        if s.get("accept"):  # a flagged shot kept on purpose: editcheck lists it as accepted, with the reason
            c["accept"] = s["accept"]
        if s.get("speed"):
            c["speed"] = s["speed"]
        video.append(c)
        t += (s["out"] - s["in"]) / float(s.get("speed") or 1)
    tl = {"fps": fps, "size": list(size), "loudness": sj.get("loudness", -16), "level_strength": sj.get("level_strength", 1.0),
          "video": video, "audio": lines,
          "fade_out": sj.get("fade_out", fade_out)}
    if sj.get("duck_footage"):  # dip the score under the clips' own lines and laughs, not a flat level per shot
        tl["duck_footage"] = sj["duck_footage"]
    if caps:
        tl["captions"] = caps
        tl["caption_style"] = sj.get("caption_style", {"font": "Avenir Next Demi Bold", "size": round(size[1] * 0.0375), "color": "FFFFFF", "outline": 3,
                                                        "margin_v": int(size[1] * 0.16)})
    tl["overlays"] = []
    if title.exists():
        # gone by the time the first shot dissolves in, so the title never sits over a face; "title_over": s keeps it
        # that long over the picture as it fades up, so the title dissolves into the first shot (the parents' films)
        xf0 = float(sj["selects"][0].get("xf") or 0) if sj["selects"] else 0
        tl["overlays"].append({"src": str(title), "at": 0.4, "dur": round(title_dur - 0.4 - xf0 + float(sj.get("title_over", 0)), 3),
                               "fade": 0.5 if not sj.get("title_over") else 0.8})
    for at, dur, png in cards:
        # the word reaches full opacity quickly and holds: with 0.5 s fades a 2.8 s card showed it whole for 0.3 s
        tl["overlays"].append({"src": str(png), "at": round(at + 0.2, 3), "dur": round(dur - 0.5, 3), "fade": 0.3})
    # "month": a small label in the series typeface over the first shot of a new month, lower left ("label_y" moves it:
    # a vertical reel with captions at the bottom puts it near the top).
    for i, s in enumerate(sj["selects"]):
        if s.get("month"):
            card = base / f"month-{s['month'].lower()}.png"
            tl["overlays"].append({"src": str(card), "at": round(starts[i] + 1.0, 3), "dur": 3.2, "fade": 0.6,
                                   "x": int(size[0] * 0.045), "y": int(size[1] * float(sj.get("label_y", 0.80)))})
    if music_path and music_path.exists():
        def index(ref):
            """A select index, or a select named by its clip id (or card word), "id#2" for its second piece,
            "end" for past the last, so cues follow the edit when selects are added or removed."""
            if isinstance(ref, int):
                return ref
            if ref == "end":
                return len(starts)
            name, _, nth = str(ref).partition("#")
            hits = [i for i, s in enumerate(sj["selects"]) if str(s.get("id") or s.get("card", "")).startswith(name)]
            if len(hits) < int(nth or 1):
                raise SystemExit(f"music cue refers to {ref!r}, which is not in the selects")
            return hits[int(nth or 1) - 1]
        for cue in json.loads(music_path.read_text())["cues"]:
            for k in ("start_at", "end_at"):
                if k in cue:
                    cue[k] = index(cue[k])
            at = (starts[cue["start_at"]] if "start_at" in cue else 0) + float(cue.get("offset", 0))
            if "end_at" in cue:  # enter part-way in, so the cue's own ending ("ends", s into the file) lands on that select
                end_t = (starts[cue["end_at"]] if cue["end_at"] < len(starts) else t) + float(cue.get("end_offset", 0))
                cue["in"] = round(float(cue["ends"]) - (end_t - at), 3)
                if cue["in"] < 0:  # the cue is shorter than its span: start it later, from its top, so the ending still lands
                    at, cue["in"] = at - cue["in"], 0.0
            if cue.get("snap") and cue.get("in"):  # enter on the nearest downbeat of the cue's own beat grid
                from .audio import beats as beat_grid
                beats = beat_grid(base / cue["src"])
                cue["in"] = round(min(beats["downbeats"], key=lambda d: abs(d - float(cue["in"]))), 3)
            a = {"src": str((base / cue["src"]).resolve()), "at": round(at, 3), "role": "music",
                 "gain_db": cue.get("gain_db", 0), "fade_in": cue.get("fade_in", 0), "fade_out": cue.get("fade_out", 0)}
            for k in ("in", "out"):
                if k in cue:
                    a[k] = cue[k]
            tl["audio"].append(a)
    out.write_text(json.dumps(tl, indent=1, ensure_ascii=False))
    return {"out": str(out), "duration": round(t, 2), "clips": len(video),
            "starts": {i: starts[i] for i in range(len(starts))}, "cuts_in_words": cuts_in_words(sj["selects"])}


def spoken(ref: str) -> list[dict]:
    """The words of a clip from transcripts already made (`vid words <id>`; an auto-detected-language transcript
    is preferred, since forced English garbles Russian and other languages)."""
    from .core import cache_dir
    from .core import parse_spec
    if file_kind(Path(ref)) == "image":
        return []
    d = cache_dir(parse_spec(ref)[0], "words")
    cf = next((f for f in (d / "scribe-None-False.json", d / "scribe-en-False.json", d / "whisper-en.json") if f.exists()), None)
    return (json.loads(cf.read_text()).get("words") or []) if cf else []


def cuts_in_words(sel: list[dict]) -> list[dict]:
    """In and out points that fall inside a spoken word (see spoken)."""
    found = []
    for i, s in enumerate(sel):
        if s.get("card"):
            continue
        ws = spoken(s["id"])
        for edge in ("in", "out"):
            t = float(s[edge])
            hit = [w for w in ws if w["s"] + 0.03 < t < w["e"] - 0.03]
            if hit:
                found.append({"select": i, "id": s["id"], edge: t, "word": hit[0]["w"], "word_span": [hit[0]["s"], hit[0]["e"]]})
    return found

