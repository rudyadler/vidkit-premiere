"""Hearing, as data: word timings, forced alignment of known text, beats. Cached per file version."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .core import cache_dir, die, ffmpeg, fmt_t, kind, probe
from . import gen


def _audio_file(path: Path) -> Path:
    """Speech endpoints take audio only: pull a video's soundtrack out to a cached wav first."""
    if kind(path) == "audio":
        return path
    out = cache_dir(path, "audio") / "track.wav"
    if not out.exists():
        ffmpeg("-i", path, "-vn", "-ac", "1", "-ar", "16000", out)
    return out


def sounds(spec: str) -> dict:
    """What is heard second by second in a file or a stretch of it ('clip.mp4@2-8'): Apple's sound classifier, on
    this machine, each second's labels at 0.3 and up (laughter, cheering, speech, sea_waves ...). Cached per file."""
    import subprocess
    from .core import parse_spec
    from .library import macsense
    path, a, b = parse_spec(spec)
    cached = cache_dir(path, "audio") / "sounds.json"
    if not cached.exists():
        out = subprocess.run([macsense(), "sound", str(_audio_file(path)), "1.0"], capture_output=True, text=True).stdout
        heard = []
        for line in out.splitlines():
            try:
                j = json.loads(line)
            except json.JSONDecodeError:
                continue
            heard.append({"t": j["t"], "heard": {lab: c for lab, c in j["top"] if c >= 0.3}})
        cached.write_text(json.dumps(heard))
    seconds = [x for x in json.loads(cached.read_text()) if (a is None or x["t"] >= a - 0.5) and (b is None or x["t"] <= b - 0.5)]
    return {"file": str(path), "in": a, "out": b, "seconds": seconds}


def _words_from(res: dict) -> list[dict]:
    ws = res.get("words") or []
    out = []
    for w in ws:
        if w.get("type", "word") != "word":
            continue
        out.append({"w": w.get("text") or w.get("word"), "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3),
                    **({"speaker": w["speaker_id"]} if w.get("speaker_id") else {})})
    return out


def script_diff(heard: str, expected: str) -> dict:
    """Words of the script missing, changed or added in a transcript (case, punctuation and [audio tags] ignored)."""
    import difflib
    norm = lambda t: re.sub(r"[^a-z0-9' ]", " ", re.sub(r"\[[^\]]*\]", " ", t.lower().replace("\u2019", "'"))).split()
    h, e = norm(heard), norm(expected)
    diffs = [{"op": op, "script": " ".join(e[i1:i2]), "heard": " ".join(h[j1:j2])}
             for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, e, h, autojunk=False).get_opcodes()
             if op != "equal" and "".join(e[i1:i2]) != "".join(h[j1:j2])]  # "water hole" heard as "waterhole" is not an error
    return {"match": not diffs, "diffs": diffs}


WHISPER_MODEL = Path.home() / ".cache/whisper-models/ggml-large-v3-turbo.bin"


def words_local(path: Path, language: str | None = "en") -> dict:
    """Word-level transcript on this machine (whisper.cpp large-v3-turbo): nothing is uploaded, nothing is paid.
    Its word times are rough: words touch end to end and a pause is absorbed into the word before it, so find the
    real gap with `vid audio` silences before cutting on one. On long noisy stretches it can loop an invented line
    many times; trust words only where people really speak."""
    import shutil
    import subprocess
    path = Path(path)
    cf = cache_dir(path, "words") / f"whisper-{language}.json"
    if cf.exists():
        return json.loads(cf.read_text())
    exe = shutil.which("whisper-cli")
    if not exe or not WHISPER_MODEL.exists():
        die(f"local transcription needs whisper-cli (brew install whisper-cpp) and {WHISPER_MODEL}")
    wav = cache_dir(path, "audio") / "track16k.wav"
    if not wav.exists():
        ffmpeg("-i", path, "-vn", "-ac", "1", "-ar", "16000", wav)
    stem = cache_dir(path, "words") / f"whisper-{language}-raw"
    subprocess.run([exe, "-m", str(WHISPER_MODEL), "-f", str(wav), "-oj", "-of", str(stem), "-l", language or "auto",
                    "-t", "4", "-np", "-ml", "1", "-sow"], capture_output=True, check=True)
    raw = json.loads(Path(f"{stem}.json").read_text(errors="replace"))
    ws = [{"w": x["text"].strip(), "s": round(x["offsets"]["from"] / 1000, 3), "e": round(x["offsets"]["to"] / 1000, 3)}
          for x in raw.get("transcription", []) if x.get("text", "").strip() and not x["text"].strip().startswith("[")]
    res = {"text": " ".join(w["w"] for w in ws), "words": ws, "engine": "whisper.cpp local"}
    cf.write_text(json.dumps(res, ensure_ascii=False))
    return res


def words(path: Path, language: str | None = "en", diarize: bool = False, local: bool = False) -> dict:
    """Word-level transcript (ElevenLabs Scribe v2 via fal, or whisper.cpp on this machine with local=True).
    Timestamps drift 50-100 ms: pad cuts."""
    path = Path(path)
    if local:
        return words_local(path, language)
    cf = cache_dir(path, "words") / f"scribe-{language}-{diarize}.json"
    if cf.exists():
        return json.loads(cf.read_text())
    work = cache_dir(path, "words")
    args = {"audio_url": str(_audio_file(path)), "diarize": diarize, "tag_audio_events": True}
    if language:
        args["language_code"] = language
    r = gen.run("fal-ai/elevenlabs/speech-to-text/scribe-v2", args, work, f"scribe-{language}-{diarize}-raw", quiet=True)
    if not r.get("ok", True) and not r.get("skipped"):
        return {"error": r.get("error")}
    raw = json.loads((work / f"scribe-{language}-{diarize}-raw.json").read_text())["result"]
    res = {"text": raw.get("text"), "words": _words_from(raw)}
    cf.write_text(json.dumps(res, ensure_ascii=False))
    return res


def align(path: Path, text: str) -> dict:
    """Exact word timings for text you already know (narration script) via forced alignment."""
    path = Path(path)
    import hashlib
    h = hashlib.sha1(text.encode()).hexdigest()[:10]
    work = cache_dir(path, "align")
    cf = work / f"{h}.json"
    if cf.exists():
        return json.loads(cf.read_text())
    r = gen.run("fal-ai/elevenlabs/forced-alignment", {"audio_url": str(_audio_file(path)), "text": text}, work, f"{h}-raw", quiet=True)
    raw = json.loads((work / f"{h}-raw.json").read_text())["result"]
    res = {"words": [{"w": w["text"], "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3)}
                     for w in raw.get("words", []) if (w.get("text") or "").strip()]}
    cf.write_text(json.dumps(res, ensure_ascii=False))
    return res


def phrases(ws: list[dict], gap: float = 0.5) -> list[dict]:
    """Pack words into phrases broken on pauses: readable at a tenth of the tokens of raw word JSON."""
    out, cur = [], []
    for w in ws:
        if cur and w["s"] - cur[-1]["e"] >= gap:
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"s": p[0]["s"], "e": p[-1]["e"], "text": " ".join(x["w"] for x in p)} for p in out]


def beats(path: Path) -> dict:
    """Tempo, beats and an estimated downbeat grid (librosa). Good for music beds; refine by ear-image for hits."""
    path = Path(path)
    cf = cache_dir(path, "beats") / "librosa.json"
    if cf.exists():
        return json.loads(cf.read_text())
    import librosa
    import numpy as np
    y, sr = librosa.load(str(path), sr=22050, mono=True)
    tempo, bt = librosa.beat.beat_track(y=y, sr=sr, units="time")
    onset = librosa.onset.onset_strength(y=y, sr=sr)
    times = librosa.times_like(onset, sr=sr)
    strength = np.interp(bt, times, onset) if len(bt) else np.array([])
    best, best_s = 0, -1
    for k in range(4):
        s = strength[k::4].sum() if len(strength) else 0
        if s > best_s:
            best, best_s = k, s
    rms = librosa.feature.rms(y=y)[0]
    rt = librosa.times_like(rms, sr=sr)
    res = {"tempo": round(float(np.atleast_1d(tempo)[0]), 2), "beats": [round(float(b), 3) for b in bt],
           "downbeats": [round(float(b), 3) for b in bt[best::4]],
           "energy": [round(float(rms[(rt >= t) & (rt < t + 1)].mean() if ((rt >= t) & (rt < t + 1)).any() else 0), 4)
                         for t in range(int(rt[-1]) + 1)] if len(rt) else []}
    cf.write_text(json.dumps(res))
    return res


def _norm(w: str) -> str:
    import re
    return re.sub(r"[^a-z']", "", w.lower())


def sync(clip: Path, vo: Path, out_dir: Path, at: float = 0.0, clip_in: float = 0.0, max_stretch: float = 0.06,
         gap: float = 0.25) -> dict:
    """Lay a recorded line onto the mouth movements a video model performed for the same words.

    Ask the video model to speak the line in the shot; its soundtrack's word timings say when the
    mouth moves. The recorded line is split at its pauses into phrases; each phrase starts where the
    clip says its first word and is nudged in tempo (at most +-max_stretch) to end where the clip's
    phrase ends. Returns timeline audio entries (role voice) placed for a clip that starts at `at`
    on the timeline and is trimmed from `clip_in`. Phrases the clip never mouths are reported."""
    import difflib
    clip, vo, out_dir = Path(clip), Path(vo), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cw, vw = words(clip).get("words", []), words(vo).get("words", [])
    sm = difflib.SequenceMatcher(a=[_norm(w["w"]) for w in vw], b=[_norm(w["w"]) for w in cw], autojunk=False)
    match = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            match[a + k] = b + k
    groups, cur = [], []
    for w in vw:
        if cur and w["s"] - cur[-1]["e"] >= gap:
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    entries, unmatched, idx, last_end = [], [], 0, -1.0
    for k, ph in enumerate(groups):
        i0, i1 = idx, idx + len(ph) - 1
        idx += len(ph)
        if i0 not in match:
            unmatched.append(" ".join(w["w"] for w in ph))
            continue
        start = cw[match[i0]]["s"]
        tempo = 1.0
        if i1 in match:
            want, have = cw[match[i1]]["e"] - start, ph[-1]["e"] - ph[0]["s"]
            if want > 0.2 and have > 0.2:
                tempo = min(1 + max_stretch, max(1 - max_stretch, have / want))
        lead = 0.6 if k == 0 else 0.04  # keep a breath or laugh before the first word
        a, b = max(0.0, ph[0]["s"] - lead), ph[-1]["e"] + 0.12
        seg = out_dir / f"{vo.stem}-sync{k}.wav"
        ffmpeg("-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", vo, "-af",
               f"atempo={tempo:.4f},afade=t=in:d=0.02,areverse,afade=t=in:d=0.04,areverse", "-ar", "48000", "-ac", "1", seg)
        t = max(start - (ph[0]["s"] - a) / tempo - clip_in, last_end + 0.02)
        last_end = t + (b - a) / tempo
        entries.append({"src": str(seg), "at": round(at + t, 3), "role": "voice", "tempo": round(tempo, 3),
                        "text": " ".join(w["w"] for w in ph)})
    return {"audio": entries, "unmatched_phrases": unmatched,
            "clip_said": " ".join(w["w"] for w in cw), "note": "mute the clip's own audio for this shot (\"audio\": false)"}


def pitch(path: Path) -> dict:
    """Median and spread of the voice's fundamental frequency: a changed speaker identity shows as a jump."""
    path = Path(path)
    cf = cache_dir(path, "pitch") / "f0.json"
    if cf.exists():
        return json.loads(cf.read_text())
    import librosa
    import numpy as np
    y, sr = librosa.load(str(_audio_file(path)), sr=16000, mono=True)
    f0, voiced, _ = librosa.pyin(y, fmin=65, fmax=800, sr=sr)
    v = f0[voiced & ~np.isnan(f0)] if f0 is not None else np.array([])
    res = {"file": str(path), "median_hz": round(float(np.median(v)), 1) if len(v) else None,
           "p10_hz": round(float(np.percentile(v, 10)), 1) if len(v) else None,
           "p90_hz": round(float(np.percentile(v, 90)), 1) if len(v) else None, "voiced_s": round(len(v) * 512 / sr, 2)}
    cf.write_text(json.dumps(res))
    return res


def voicecheck(ref: Path, takes: list[Path]) -> dict:
    """Compare takes against a reference line of the same character: pitch drift in semitones."""
    import math
    r = pitch(ref)
    out = []
    for t in takes:
        p = pitch(t)
        st = 12 * math.log2(p["median_hz"] / r["median_hz"]) if p["median_hz"] and r["median_hz"] else None
        out.append({**p, "semitones_vs_ref": round(st, 1) if st is not None else None,
                    "flag": st is not None and abs(st) > 3})
    return {"reference": r, "takes": out,
            "note": "more than ~3 semitones off the reference usually sounds like a different speaker; listen with vid ask before rejecting"}


def fit_music(path: Path, target: float, out: Path, phrase_bars: int = 4) -> dict:
    """Shorten a cue to about `target` audible seconds by removing whole phrases from its middle, downbeat to
    downbeat with a short crossfade, so its intro and its real ending stay (starting a cue late or fading it early
    is what makes a bed sound cut). Returns where it cut and the new audible length."""
    import subprocess
    from .core import FFMPEG
    path, out = Path(path), Path(out)
    dur = probe(path).get("duration") or 0
    p = subprocess.run([FFMPEG, "-hide_banner", "-nostats", "-i", str(path), "-af", "silencedetect=n=-50dB:d=0.8",
                        "-f", "null", "-"], capture_output=True, text=True)
    st = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", p.stderr)]
    audible = st[-1] if st and st[-1] > dur - 6 else dur  # where the cue really falls silent
    db = beats(path)["downbeats"]
    remove = audible - target
    if remove <= 0 or len(db) < 2 * phrase_bars + 2:
        ffmpeg("-i", path, "-ar", "48000", out)
        return {"out": str(out), "removed_bars": 0, "audible": round(audible, 2),
                **({"note": f"already {audible:.1f} s, shorter than the target"} if remove <= 0 else {})}
    bar = (db[-1] - db[0]) / (len(db) - 1)
    k = max(phrase_bars, round(remove / bar / phrase_bars) * phrase_bars)
    if k >= len(db) - 2:
        die(f"the cue has {len(db)} bars; removing {k} would leave nothing. Ask for a shorter cue")
    # start on a phrase boundary near the middle, counted in whole phrases from the first downbeat
    i = phrase_bars * round((len(db) // 2 - k // 2) / phrase_bars)
    i = max(phrase_bars, min(i, len(db) - 1 - k))
    a, c, x = db[i], db[i + k], 0.3
    ffmpeg("-i", path, "-filter_complex",
           f"[0:a]atrim=0:{a + x / 2:.3f},asetpts=PTS-STARTPTS[a];[0:a]atrim=start={c - x / 2:.3f},asetpts=PTS-STARTPTS[b];"
           f"[a][b]acrossfade=d={x}:c1=tri:c2=tri", "-ar", "48000", out)
    return {"out": str(out), "removed_bars": k, "cut": [round(a, 2), round(c, 2)],
            "audible": round(audible - (c - a) - x / 2, 2), "target": target}
