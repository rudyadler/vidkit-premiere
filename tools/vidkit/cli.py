"""vid: the video harness CLI. Every command prints JSON on stdout; images are written to disk and
their paths printed, so read them with your image viewer. Run `vid <command> -h` for details."""
from __future__ import annotations

import argparse
import json
import tempfile
import sys
from pathlib import Path

from .core import HOME, fmt_t, pmap, ledger_append, ledger_rows, out_json, parse_spec, parse_t, project_name, probe


def _times(s: str) -> list[float]:
    return [parse_t(x) for x in s.split(",") if x.strip()]


def cmd_probe(a):
    from .scan import discover
    paths = []
    for s in a.paths:
        p = Path(s).expanduser()
        paths += discover(p) if p.is_dir() else [p]
    from .core import pmap
    out_json(pmap(probe, paths, 16))


def cmd_sheet(a):
    from . import eyes
    out_json(eyes.sheet(a.specs, every=a.every, n=a.n, cols=a.cols, per_sheet=a.per_sheet, out=a.out,
                        keyframes=a.keyframes, filenames_below=a.filenames_below))


def cmd_strip(a):
    from . import eyes
    p, s, e = parse_spec(a.file)
    if a.at is None and s is None:
        raise SystemExit("vid strip: give --at, or a ref or window that names the moment (file@12.5, abcd1234@12.5)")
    named = a.file.rsplit("@", 1)[1] if "@" in a.file and not Path(a.file).exists() else ""
    at = (parse_t(a.at) if a.at is not None else parse_t(named) if named and "-" not in named
          else (s + e) / 2 if e is not None else s)  # a bare moment is that moment, even within 3 s of the start
    out_json(eyes.strip(p, at, a.span, a.fps, a.cols, a.diff, out=a.out))


def cmd_crop(a):
    from . import eyes
    out_json(eyes.crop(Path(a.file), a.box, _times(a.at), out=a.out))


def cmd_shots(a):
    from . import eyes
    p = Path(a.file)
    s = eyes.shots(p, a.threshold)
    res = {"file": str(p), "shots": len(s), "list": [{**x, "dur": round(x["end"] - x["start"], 2)} for x in s]}
    if a.sheet:
        res["sheet"] = eyes.shots_sheet(p, s, out=a.out)
    out_json(res)


def cmd_audio(a):
    from . import eyes
    p, s, e = parse_spec(a.file)
    out_json(eyes.audio_view(p, s or 0, e, _times(a.marks) if a.marks else None, out=a.out))


def cmd_compare(a):
    from . import eyes
    out_json(eyes.compare(Path(a.a), Path(a.b), _times(a.at), out=a.out))


def cmd_scan(a):
    from . import scan
    out_json(scan.scan(Path(a.dir), every=a.every, n=a.n, describe_files=a.describe, focus=a.focus,
                       out=Path(a.out) if a.out else None, workers=a.workers))


def cmd_describe(a):
    from . import scan
    out_json(scan.describe(Path(a.file), a.focus, a.model))


def cmd_find(a):
    from . import scan
    out_json(scan.find(Path(a.dir), a.query))


def cmd_ask(a):
    from . import gemini
    from .core import kind
    specs = [parse_spec(s) for s in a.files]
    q = a.question
    if len(specs) > 1 and all(kind(p) == "audio" for p, _, _ in specs):
        r, legend = gemini.reel([p for p, _, _ in specs])
        specs, q = [(r, None, None)], legend + "\n\n" + q
    parts = [gemini.part_for(p, s, e, a.fps) for p, s, e in specs]
    print(gemini.generate(parts, q, model=a.model, as_json=a.json, media_resolution=a.res, label="ask"))


def _load_args(a) -> dict:
    args = {}
    if a.json_file:
        args.update(json.loads(Path(a.json_file).read_text()))
    if a.json:
        args.update(json.loads(a.json))
    for kv in a.arg or []:
        k, _, v = kv.partition("=")
        try:
            args[k] = json.loads(v)
        except json.JSONDecodeError:
            args[k] = v
    return args


def cmd_gen(a):
    from . import gen
    if a.endpoint == "info":
        print(gen.info(a.name))
        p = gen.price(a.name)
        print(f"\nPRICE (fal pricing API): {p.get('unit_price')} USD per {p.get('unit')}")
        return
    if a.endpoint == "search":
        out_json(gen.search(a.name))
        return
    if a.endpoint == "batch":
        jobs = json.loads(Path(a.name).read_text())
        res = gen.batch(jobs, Path(a.out or "."), a.par)
        out_json({"ok": sum(1 for r in res if r.get("ok") or r.get("skipped")), "failed": [r for r in res if not (r.get("ok") or r.get("skipped"))],
                  "cost_est": round(sum((r.get("cost_est") or 0) for r in res if not r.get("skipped")), 3), "results": res})
        return
    if not a.name:
        sys.exit("vid gen <endpoint> --name <name> [--arg k=v ...]")
    out_json(gen.run(a.endpoint, _load_args(a), Path(a.out or "."), a.name, a.note))


def cmd_words(a):
    from . import audio
    from .core import parse_spec
    r = audio.words(parse_spec(a.file)[0], None if a.lang == "auto" else a.lang, a.diarize, a.local)  # a library id works too (the whole clip)
    if a.expect and "text" in r:
        exp = Path(a.expect).read_text() if Path(a.expect).is_file() else a.expect
        r["script"] = audio.script_diff(r["text"], exp)
    if a.phrases and "words" in r:
        r = {"text": r["text"], **({"script": r["script"]} if "script" in r else {}),
             "phrases": [{"t": f"{fmt_t(p['s'], 2)}-{fmt_t(p['e'], 2)}", **p} for p in audio.phrases(r["words"], a.gap)]}
    out_json(r)


def cmd_align(a):
    from . import audio
    text = Path(a.text).read_text() if Path(a.text).is_file() else a.text
    out_json(audio.align(Path(a.file), text))


def cmd_landings(a):
    from . import eyes
    out_json(eyes.landings(Path(a.file), tuple(float(x) for x in a.box.split(",")), a.rise))


def cmd_lib(a):
    from . import library as L
    name = L.default_lib(getattr(a, "lib", None))
    if a.sub == "add":
        out_json(L.add(a.name, a.paths))
    elif a.sub == "scan":
        out_json(L.scan(name, a.steps.split(","), a.jobs, a.model, a.limit, a.quote))
    elif a.sub == "status":
        out_json(L.status(name))
    elif a.sub == "overview":
        out_json(L.overview(name, a.frm, a.to, a.by))
    elif a.sub == "find":
        out_json(L.find(name, a.query, a.frm, a.to, a.kind.split(",") if a.kind else None, a.min, a.limit))
    elif a.sub == "best":
        out_json(L.best(name, a.frm, a.to, a.top, a.per_clip, a.kind.split(",") if a.kind else None))
    elif a.sub == "heard":
        snd = {k: 1 for k in a.sounds.split(",")} if a.sounds else None
        out_json(L.heard(name, a.frm, a.to, snd, a.top, a.per_clip))
    elif a.sub == "clip":
        out_json(L.clip(a.ref))
    elif a.sub == "sheet":
        from . import eyes
        cells, tmp = [], Path(tempfile.mkdtemp(prefix="libsheet-"))
        refs = a.refs
        def grab(i):
            p, x, y = L.ref_window(refs[i])
            t = L.ref_time(refs[i]) if x is not None else None
            f = tmp / f"{i:03d}.jpg"
            eyes.grab(p, t, 640, f)
            return f
        files = pmap(grab, range(len(refs)), 8)
        out = Path(a.out) if a.out else tmp / "sheet.jpg"
        out_json(eyes.tile([(f, r) for f, r in zip(files, refs)], a.cols, out))


def cmd_editcheck(a):
    from . import editcheck
    out_json(editcheck.check(Path(a.timeline)))


def cmd_privacy(a):
    from . import privacy
    out_json(privacy.check(Path(a.film), Path(a.timeline) if a.timeline else None, a.window, a.model))


def cmd_ingest(a):
    from .ingest import inventory
    rows = inventory([Path(x).expanduser() for x in a.paths])
    if a.out:
        Path(a.out).write_text(json.dumps(rows, indent=2, ensure_ascii=False))
        out_json({"out": a.out, "items": len(rows), "flagged": sum(bool(r["flags"]) for r in rows)})
    else:
        out_json(rows)


def cmd_export_xml(a):
    from .premiere import export
    out_json(export(Path(a.timeline), Path(a.reference), Path(a.out), chapter_audio=a.chapter_audio))


def cmd_selects(a):
    from . import selects
    sel = Path(a.selects)
    out_json(selects.build(sel, Path(a.music) if a.music else None, Path(a.out) if a.out else sel.with_name("edit.json"),
                           tuple(int(x) for x in a.size.split("x")), fps=a.fps))


def cmd_style(a):
    from . import style
    out_json([style.profile(Path(f).expanduser()) for f in a.files])


def cmd_conform(a):
    from . import conform
    r = conform.cmd(a.edit, a.library, a.out, a.min_score)
    if not a.full:
        r = {k: v for k, v in r.items() if k != "list"} | {"list": [
            {"t": f"{x['start']:.2f}-{x['end']:.2f}", **({"file": Path(x['match']['file']).name, "in": x['match']['in'],
             "out": x['match']['out'], "score": x['match']['score']} if x.get('match') else {"match": None})} for x in r["list"]]}
    out_json(r)


def cmd_beats(a):
    from . import audio
    out_json(audio.beats(Path(a.file)))


def cmd_sounds(a):
    from . import audio
    out_json(audio.sounds(a.spec))


def cmd_looks(a):
    from . import looks
    out_json(looks.looks(Path(a.file)))


def cmd_reframe(a):
    from . import reframe
    out_json(reframe.cmd(a.spec, a.aspect, a.step))


def cmd_sky(a):
    from . import reframe
    out_json(reframe.sky([Path(f) for f in a.files]))


def cmd_musicfit(a):
    from . import audio
    out_json(audio.fit_music(Path(a.file), a.seconds, Path(a.out), a.phrase_bars))


def cmd_bg(a):
    from . import jobs
    cmd = a.cmd[1:] if a.cmd and a.cmd[0] == "--" else a.cmd
    if cmd and cmd[0] == "vid":
        cmd = [str(HOME / "bin" / "vid")] + cmd[1:]
    out_json(jobs.start(a.name, cmd))


def cmd_jobs(a):
    from . import jobs
    out_json(jobs.listing())


def cmd_wait(a):
    from . import jobs
    out_json(jobs.wait(a.name, a.timeout))


def cmd_stop(a):
    from . import jobs
    out_json(jobs.stop(a.name))


def cmd_sync(a):
    from . import audio
    r = audio.sync(Path(a.clip), Path(a.voice), Path(a.out or Path(a.voice).parent / "synced"), a.at, a.clip_in, a.max_stretch)
    if a.lay:  # one file on the clip's own clock (t=0 is the clip's first frame), for builders that take a voice per clip
        import subprocess
        parts = r.get("audio") or []
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.clip],
                                   capture_output=True, text=True).stdout.strip())
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
        flt = []
        for i, x in enumerate(parts):
            cmd += ["-i", x["src"]]
            ms = max(0, int(round((x["at"] - a.at + a.clip_in) * 1000)))
            flt.append(f"[{i + 1}:a]aresample=48000,aformat=channel_layouts=mono,adelay={ms}[d{i}]")
        mix = "".join(f"[d{i}]" for i in range(len(parts)))
        flt.append(f"[0:a]{mix}amix=inputs={len(parts) + 1}:normalize=0:duration=first[o]")
        subprocess.run(cmd + ["-filter_complex", ";".join(flt), "-map", "[o]", a.lay], check=True)
        r["laid"] = a.lay
    out_json(r)


def cmd_voicecheck(a):
    from . import audio
    out_json(audio.voicecheck(Path(a.ref), [Path(t) for t in a.takes]))


def cmd_card(a):
    from . import type as typ
    out_json(typ.card(a.lines, Path(a.out), a.font, a.size, a.weight, a.color, a.shadow, a.width, a.height, a.y, a.glow, tracking=a.tracking, shade=a.shade, outline=a.outline))


def cmd_plan(a):
    from . import plan
    if a.cmd == "schema":
        print(plan.__doc__)
        return
    if not a.plan:
        sys.exit("vid plan <check|jobs|edit|sync|voicecheck|schema> plan.json ...")
    out_json(plan.run(a.cmd, Path(a.plan), a.kind, a.ids.split(",") if a.ids else None, a.animatic, a.out))


def cmd_render(a):
    from . import edit
    out_json(edit.render(Path(a.timeline), Path(a.out), preview=a.preview))


def cmd_verify(a):
    from . import edit
    out_json(edit.verify(Path(a.file), a.expect))


def cmd_voices(a):
    import httpx
    from .core import key
    r = httpx.get("https://api.elevenlabs.io/v2/voices", params={"search": a.search or "", "page_size": 50},
                  headers={"xi-api-key": key("ELEVENLABS_API_KEY")}, timeout=30)
    out_json([{"id": v["voice_id"], "name": v["name"], "labels": v.get("labels"), "about": (v.get("description") or "")[:120],
               "preview": v.get("preview_url")} for v in r.json().get("voices", [])])


def cmd_ledger(a):
    rows = ledger_rows()
    if a.action == "rate":
        ledger_append({"kind": "rate", "name": a.query, "verdict": a.verdict, "why": a.why})
        out_json({"rated": a.query, "verdict": a.verdict})
        return
    if a.action == "spend":
        from . import gen
        out_json(gen.spend(None if a.all else (a.query or project_name())))
        return
    rates = {}
    for r in rows:
        if r.get("kind") == "rate":
            rates[r["name"]] = {"verdict": r["verdict"], "why": r.get("why")}
    q = (a.query or "").lower()
    hits = []
    for r in rows:
        if r.get("kind") != "generate":
            continue
        blob = json.dumps(r.get("args", {})).lower() + " " + r.get("endpoint", "") + " " + (r.get("note") or "").lower()
        if all(w in blob for w in q.split()) and (not a.model or a.model in r.get("endpoint", "")):
            hits.append({"t": r["t"], "project": r.get("project"), "endpoint": r["endpoint"], "name": r["name"], "ok": r.get("ok"),
                         "cost_est": r.get("cost_est"), "prompt": str((r.get("args") or {}).get("prompt", ""))[:600],
                         "rating": rates.get(r["name"]), "error": r.get("error")})
    out_json(hits[-a.limit:])


def main():
    ap = argparse.ArgumentParser(prog="vid", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("probe", help="duration, size, fps, audio, color, camera for files or folders")
    p.add_argument("paths", nargs="+"); p.set_defaults(fn=cmd_probe)

    p = sp.add_parser("sheet", help="labelled contact sheet(s) over files, folders or windows (file@1:00-1:30), sampled as one timeline")
    p.add_argument("specs", nargs="+"); p.add_argument("--every", type=float, help="seconds between cells (the zoom dial)")
    p.add_argument("--n", type=int, help="number of cells instead of --every"); p.add_argument("--cols", type=int, help="default: chosen from frame shape")
    p.add_argument("--per-sheet", type=int, default=36); p.add_argument("--out")
    p.add_argument("--keyframes", action="store_true", help="nearest keyframe at or after each time: much cheaper for logging "
                   "long 4K libraries on a loaded machine; cell times may lag by up to one GOP (0.5-1 s on Sony/DJI)")
    p.add_argument("--filenames-below", action="store_true", help="print full filenames beneath the thumbnails")
    p.set_defaults(fn=cmd_sheet)

    p = sp.add_parser("strip", help="dense frames around one moment at native fps (motion, cut points); --diff adds motion-difference cells")
    p.add_argument("file"); p.add_argument("--at", help="the moment (defaults to the one a ref names)"); p.add_argument("--span", type=float, default=1.0)
    p.add_argument("--fps", type=float); p.add_argument("--cols", type=int, default=6); p.add_argument("--diff", action="store_true")
    p.add_argument("--out"); p.set_defaults(fn=cmd_strip)

    p = sp.add_parser("crop", help="spatial zoom: a region (x,y,w,h in px or fractions) at one or more times, from the source pixels")
    p.add_argument("file"); p.add_argument("--box", "--region", required=True, help="x,y,w,h in pixels or fractions"); p.add_argument("--at", required=True, help="t or t1,t2,t3")
    p.add_argument("--out"); p.set_defaults(fn=cmd_crop)

    p = sp.add_parser("shots", help="hard cuts, including one- and two-frame flashes (dissolves are not cuts and are not listed); --sheet gives first/middle/last frame of every shot")
    p.add_argument("file"); p.add_argument("--threshold", type=float, default=25.0, help="minimum frame change for a cut (typical motion is 1-5)")
    p.add_argument("--sheet", action="store_true"); p.add_argument("--out"); p.set_defaults(fn=cmd_shots)

    p = sp.add_parser("audio", help="waveform + spectrogram image with time axis and red marks, plus loudness and silences (file@a-b)")
    p.add_argument("file"); p.add_argument("--marks", help="comma-separated times to draw (cuts, beats)"); p.add_argument("--out")
    p.set_defaults(fn=cmd_audio)

    p = sp.add_parser("compare", help="two videos side by side at the same timestamps")
    p.add_argument("a"); p.add_argument("b"); p.add_argument("--at", required=True); p.add_argument("--out"); p.set_defaults(fn=cmd_compare)

    p = sp.add_parser("scan", help="zoomed-out view of a whole folder: probe, sessions, overview sheets; --describe fans out one understanding call per file")
    p.add_argument("dir"); p.add_argument("--every", type=float); p.add_argument("--n", type=int)
    p.add_argument("--describe", action="store_true"); p.add_argument("--focus"); p.add_argument("--workers", type=int, default=8)
    p.add_argument("--out"); p.set_defaults(fn=cmd_scan)

    p = sp.add_parser("describe", help="one file -> structured log (segments, issues, best moments), cached")
    p.add_argument("file"); p.add_argument("--focus"); p.add_argument("--model", default="google/gemini-3.8-flash"); p.set_defaults(fn=cmd_describe)

    p = sp.add_parser("find", help="search the cached descriptions of a folder in plain language")
    p.add_argument("dir"); p.add_argument("query"); p.set_defaults(fn=cmd_find)

    p = sp.add_parser("ask", help="ask Gemini about video/audio/image files (it sees motion and hears sound); file@a-b windows")
    p.add_argument("files", nargs="+"); p.add_argument("-q", "--question", required=True)
    p.add_argument("--model", default="google/gemini-3.8-flash", help="or google/gemini-3.1-pro-preview for deeper judgement")
    p.add_argument("--fps", type=float, help="send a slowed copy so the model sees N frames per source second (motion study; drops sound)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--res", choices=["low", "medium", "high"]); p.set_defaults(fn=cmd_ask)

    p = sp.add_parser("gen", help="run any fal model: `vid gen <endpoint> --name x --arg k=v`; also `gen info <endpoint>`, `gen search <q>`, `gen batch jobs.json`",
                      description="vid gen <endpoint> --name NAME [--arg k=v ...] [--json '{...}'] [--out DIR] [--note WHY]\n"
                      "vid gen info <endpoint>     schema, limits and price\n"
                      "vid gen search <words>      find endpoints\n"
                      "vid gen batch jobs.json [--out DIR] [--par 6]\n"
                      "  jobs.json: [{\"endpoint\": \"...\", \"name\": \"s01\", \"args\": {...}, \"note\": \"why\", \"out\": \"optional dir\"}]\n"
                      "  Finished jobs (a <name>.json beside the output) are skipped, so a batch can be rerun to resume.\n"
                      "  Long batches: vid bg shots -- vid gen batch jobs.json --out clips  then  vid wait shots",
                      formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("endpoint"); p.add_argument("name", nargs="?"); p.add_argument("--name", dest="name2")
    p.add_argument("--arg", action="append", help="k=v (v parsed as JSON when possible; local file paths are uploaded)")
    p.add_argument("--json"); p.add_argument("--json-file"); p.add_argument("--out"); p.add_argument("--note", help="why: intent, what you are testing")
    p.add_argument("--par", type=int, default=6); p.set_defaults(fn=lambda a: (setattr(a, "name", a.name2 or a.name), cmd_gen(a)))

    p = sp.add_parser("words", help="word-level transcript (cached); --phrases packs it for reading")
    p.add_argument("file"); p.add_argument("--lang", default="en", help="a language code, or auto to detect (mixed-language family footage)"); p.add_argument("--diarize", action="store_true")
    p.add_argument("--local", action="store_true", help="transcribe on this machine with whisper.cpp: free, nothing uploaded")
    p.add_argument("--phrases", action="store_true"); p.add_argument("--gap", type=float, default=0.5)
    p.add_argument("--expect", help="the script (text or a file): reports words missing, changed or added"); p.set_defaults(fn=cmd_words)

    p = sp.add_parser("align", help="exact word timings for known text (a narration script) against its audio")
    p.add_argument("file"); p.add_argument("text", help="the text, or a file containing it"); p.set_defaults(fn=cmd_align)

    p = sp.add_parser("landings", help="times a character lands from jumps, from pixels (to place hoof or footstep effects)")
    p.add_argument("file"); p.add_argument("--box", default="0,1,0,0.9", help="x0,x1,y0,y1 fractions around the character (keep the sun and orange sky out)")
    p.add_argument("--rise", type=float, default=8.0, help="rows of 180 the body must rise to count as a jump"); p.set_defaults(fn=cmd_landings)

    lp = sp.add_parser("lib", help="a library index: understand hours of footage once, then search it (vid lib -h)",
                        description="Index a video library once (content-keyed, shared across projects and sessions), then "
                        "search it. Refs like abcd1234@12.5 (a moment) or abcd1234@10-18 (a window) work in vid sheet, strip, "
                        "crop, ask and the timeline.")
    ls_ = lp.add_subparsers(dest="sub", required=True)
    x = ls_.add_parser("add", help="register files or folders (iMovie and Final Cut bundles included) under a library name")
    x.add_argument("name"); x.add_argument("paths", nargs="+")
    x = ls_.add_parser("scan", help="analyse every file not yet done: proxy, signals, log (resumable; run under vid bg)")
    x.add_argument("--lib"); x.add_argument("--steps", default="proxy,signals,log"); x.add_argument("--jobs", type=int, default=8)
    x.add_argument("--model", default="flash", choices=["flash", "lite", "pro"]); x.add_argument("--limit", type=int)
    x.add_argument("--quote", action="store_true", help="say how much is left and what the log would cost, then stop")
    x = ls_.add_parser("status", help="how much of the library is analysed, its date range, what logging has cost")
    x.add_argument("--lib")
    x = ls_.add_parser("overview", help="the zoomed-out map: per day (or month) clip counts, summaries and top moments")
    x.add_argument("--lib"); x.add_argument("--from", dest="frm"); x.add_argument("--to"); x.add_argument("--by", default="day", choices=["day", "month"])
    x = ls_.add_parser("find", help="search what was seen and heard; returns refs with quality numbers")
    x.add_argument("query"); x.add_argument("--lib"); x.add_argument("--from", dest="frm"); x.add_argument("--to")
    x.add_argument("--kind", help="moment,segment,clip"); x.add_argument("--min", type=float, help="minimum moment score")
    x.add_argument("--limit", type=int, default=30)
    x = ls_.add_parser("best", help="the shortlist: highest-scored moments, a few per clip at most, with quality numbers")
    x.add_argument("--lib"); x.add_argument("--from", dest="frm"); x.add_argument("--to"); x.add_argument("--top", type=int, default=40)
    x.add_argument("--per-clip", type=int, default=2); x.add_argument("--kind", help="laugh,tender,milestone,...")
    x = ls_.add_parser("heard", help="where the child is heard laughing or babbling, longest and most laughing first (her voice, not lines said to her)")
    x.add_argument("--lib"); x.add_argument("--from", dest="frm"); x.add_argument("--to"); x.add_argument("--top", type=int, default=40)
    x.add_argument("--per-clip", type=int, default=2); x.add_argument("--sounds", help="other sound events to look for, comma-separated (e.g. singing,clapping)")
    x = ls_.add_parser("clip", help="everything known about one clip: log, moments, sound events")
    x.add_argument("ref")
    x = ls_.add_parser("sheet", help="one labelled frame per ref (moment or window), to look at candidates side by side")
    x.add_argument("refs", nargs="+"); x.add_argument("--cols", type=int, default=5); x.add_argument("--out")
    lp.set_defaults(fn=cmd_lib)

    p = sp.add_parser("ingest", help="chronological video and photo inventory with capture date warnings")
    p.add_argument("paths", nargs="+")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_ingest)

    p = sp.add_parser("export-xml", help="Premiere FCP7 timeline from edit.json and a full reference XML")
    p.add_argument("timeline")
    p.add_argument("--reference", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--chapter-audio", action="store_true", help="route cached signals to ambient, dialogue and music stereo pairs")
    p.set_defaults(fn=cmd_export_xml)

    p = sp.add_parser("selects", help="compile a selects file (chosen moments with in/out, kind, levels, framing, chapter labels) and music cues pinned to the cut into a render timeline")
    p.add_argument("selects"); p.add_argument("--music"); p.add_argument("--out"); p.add_argument("--size", default="1920x1080")
    p.add_argument("--fps", type=float, default=24000 / 1001, help="timeline fps (default 23.976)")
    p.set_defaults(fn=cmd_selects)
    p = sp.add_parser("editcheck", help="an edit's measurable failures before you render: monotony, near-duplicate neighbours, cuts on camera moves, soft or shaky picks, chronological dump, coverage by month, cuts vs the music's beats")
    p.add_argument("timeline"); p.set_defaults(fn=cmd_editcheck)

    p = sp.add_parser("privacy", help="every moment of a rendered cut that should not be shown outside the family (undressed adults, naked children, private documents), plus a sheet of every second to read")
    p.add_argument("film"); p.add_argument("--timeline", help="the edit, to name the shot and source second of each moment")
    p.add_argument("--window", type=float, default=45.0); p.add_argument("--model"); p.set_defaults(fn=cmd_privacy)

    p = sp.add_parser("style", help="an edit's measurable style: shot rhythm, pace by minute, what the soundtrack is made of, look, loudness")
    p.add_argument("files", nargs="+"); p.set_defaults(fn=cmd_style)

    p = sp.add_parser("conform", help="find where each shot of a finished edit came from in a library of raw clips")
    p.add_argument("edit"); p.add_argument("library", nargs="+", help="files or folders of raw clips")
    p.add_argument("--out", help="write the full result as JSON"); p.add_argument("--min-score", type=float, default=0.80)
    p.add_argument("--full", action="store_true", help="print full paths and shot detail"); p.set_defaults(fn=cmd_conform)

    p = sp.add_parser("beats", help="tempo, beats, downbeats and per-second energy of a music file")
    p.add_argument("file"); p.set_defaults(fn=cmd_beats)

    p = sp.add_parser("sounds", help="what is heard second by second (Apple's sound classifier, on this machine): each second's labels at 0.3 and up, such as laughter, cheering, speech, sea_waves")
    p.add_argument("spec", help="file or file@in-out"); p.set_defaults(fn=cmd_sounds)

    p = sp.add_parser("looks", help="how a rendered edit's shots look side by side: each shot's brightness and warmth, neighbours where light or colour jumps, and shots anywhere in the film that show the same thing (Apple Vision feature prints)")
    p.add_argument("file"); p.set_defaults(fn=cmd_looks)
    p = sp.add_parser("reframe", help="crop that keeps the subject (faces, else people, else what stands out) in frame for another aspect: prints the clip's focus and focus_to, center in source fractions, and whether the subject fits")
    p.add_argument("spec", help="file@in-out or a library ref"); p.add_argument("--aspect", default="9:16")
    p.add_argument("--step", type=float, default=0.5, help="seconds between sampled frames"); p.set_defaults(fn=cmd_reframe)

    p = sp.add_parser("sky", help="what each picture shows of the sky (scene labels, on this machine): sky, a sunset or sunrise sky, a night sky; the light a viewer sees, which the clock cannot tell")
    p.add_argument("files", nargs="+", help="images"); p.set_defaults(fn=cmd_sky)

    p = sp.add_parser("musicfit", help="shorten a music cue to a length by removing whole phrases from its middle, keeping its intro and real ending")
    p.add_argument("file"); p.add_argument("seconds", type=float, help="wanted audible length"); p.add_argument("--out", required=True)
    p.add_argument("--phrase-bars", type=int, default=4); p.set_defaults(fn=cmd_musicfit)

    p = sp.add_parser("bg", help="run any long command in the background with a log and a reliable done signal: vid bg <name> -- <command>")
    p.add_argument("name"); p.add_argument("cmd", nargs=argparse.REMAINDER); p.set_defaults(fn=cmd_bg)

    p = sp.add_parser("jobs", help="list background jobs started here (state, elapsed, log)"); p.set_defaults(fn=cmd_jobs)

    p = sp.add_parser("wait", help="block until a background job ends (or --timeout seconds pass); prints exit code and log tail")
    p.add_argument("name"); p.add_argument("--timeout", type=float); p.set_defaults(fn=cmd_wait)

    p = sp.add_parser("stop", help="end a background job and the processes it started, and nothing else")
    p.add_argument("name"); p.set_defaults(fn=cmd_stop)

    p = sp.add_parser("sync", help="lay a recorded line onto the mouth timing of a clip in which the video model spoke the same words")
    p.add_argument("clip"); p.add_argument("voice"); p.add_argument("--at", type=float, default=0.0, help="timeline time the clip starts")
    p.add_argument("--clip-in", type=float, default=0.0, help="in point used for the clip"); p.add_argument("--max-stretch", type=float, default=0.06)
    p.add_argument("--out"); p.add_argument("--lay", help="also write the synced line as one file on the clip's own clock")
    p.set_defaults(fn=cmd_sync)

    p = sp.add_parser("voicecheck", help="pitch of takes against a reference line of the same character (catches a voice turning into someone else)")
    p.add_argument("ref"); p.add_argument("takes", nargs="+"); p.set_defaults(fn=cmd_voicecheck)

    p = sp.add_parser("card", help="title / end / chapter card as a transparent PNG overlay in real type (bundled fonts in assets/fonts)")
    p.add_argument("lines", nargs="+", help="one argument per line"); p.add_argument("--out", required=True)
    p.add_argument("--font", default="Fraunces"); p.add_argument("--size", type=int, default=110); p.add_argument("--weight", type=int)
    p.add_argument("--color", default="FBF1C8"); p.add_argument("--shadow", default="18302C")
    p.add_argument("--width", type=int, default=1920); p.add_argument("--height", type=int, default=1080)
    p.add_argument("--y", default="center", help="top | center | bottom | pixel y")
    p.add_argument("--glow", type=float, default=0.25, help="warm halo strength; 0 for crisp type on black")
    p.add_argument("--tracking", type=float, default=0.0, help="extra letter spacing in em (iMovie titles ~0.06)")
    p.add_argument("--shade", type=float, default=0.0, help="darken toward the bottom of the type (iMovie white titles ~0.12)")
    p.add_argument("--outline", type=float, default=0.0, help="soft halo in the shadow colour around the letters, for type over bright footage (~0.8)"); p.set_defaults(fn=cmd_card)

    p = sp.add_parser("plan", help="the film as data: one plan.json compiles to keyframe, clip, voice and music batches and to the edit (vid plan schema)",
                      description="vid plan schema                         the plan format\n"
                      "vid plan check plan.json                length, scenes, missing files, problems, quote for every batch\n"
                      "vid plan jobs plan.json keys|clips|upscale|voice|music [--ids s01,s02]   write a batch + its price\n"
                      "vid plan jobs plan.json drafts|complete  \"draft_takes\": N makes N 480p drafts; \"draft_pick\": k finishes take k at 1080p\n"
                      "vid plan jobs plan.json upscale         every chosen take, whole, through the plan's \"finish\" upscaler\n"
                      "vid plan voicecheck plan.json           every voice take: words vs script, pitch vs speaker\n"
                      "vid plan sync plan.json [--ids]         lay dialogue on the mouths of talking shots' chosen takes\n"
                      "vid plan edit plan.json [--animatic]    the timeline: keyframes with slow moves, or chosen takes",
                      formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["check", "jobs", "edit", "sync", "voicecheck", "schema"]); p.add_argument("plan", nargs="?")
    p.add_argument("kind", nargs="?", choices=["keys", "clips", "drafts", "complete", "upscale", "voice", "music"]); p.add_argument("--ids")
    p.add_argument("--animatic", action="store_true"); p.add_argument("--out"); p.set_defaults(fn=cmd_plan)

    p = sp.add_parser("render", help="timeline JSON -> video (see `vid schema`); --preview is half size and fast")
    p.add_argument("timeline"); p.add_argument("out"); p.add_argument("--preview", action="store_true"); p.set_defaults(fn=cmd_render)

    p = sp.add_parser("verify", help="deterministic checks on a finished file: a/v match, loudness, peaks, color tags, black frames, clicks at cuts")
    p.add_argument("file"); p.add_argument("--expect", type=float); p.set_defaults(fn=cmd_verify)

    p = sp.add_parser("schema", help="print the timeline JSON schema"); p.set_defaults(fn=lambda a: print(__import__("vidkit.edit", fromlist=["x"]).__doc__))

    p = sp.add_parser("voices", help="list ElevenLabs voices (free); use the name with the eleven-v4 fal endpoint")
    p.add_argument("--search"); p.set_defaults(fn=cmd_voices)

    p = sp.add_parser("ledger", help="search past generations (all projects) with their ratings; rate a take; spend so far")
    p.add_argument("action", choices=["search", "rate", "spend"]); p.add_argument("query", nargs="?")
    p.add_argument("verdict", nargs="?", choices=["keep", "reject", "final"]); p.add_argument("--why")
    p.add_argument("--model"); p.add_argument("--limit", type=int, default=20); p.add_argument("--all", action="store_true")
    p.set_defaults(fn=cmd_ledger)

    a = ap.parse_args()
    try:
        a.fn(a)
    except RuntimeError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
