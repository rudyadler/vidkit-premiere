"""Find every moment in a cut that should not be shown outside the family: an undressed adult (underwear, a bra or
its strap, bare chest, a gaping neckline), a naked or diaper-only child, a private document or screen.

Runs on the rendered film (a preview is enough), so crops and reframes count as the viewer will see them. Gemini
watches each window with this one question in mind, and a frame-every-second sheet of the film is made for a reader
to check. A clip log written to describe a moment never mentions these things, and one frame per shot misses a strap
at the edge of frame for 18 s: three generations of family films had such shots, each found only by this kind of pass.
Its findings are leads: look at the frames it names.
"""
from __future__ import annotations

import json
from pathlib import Path

from .core import cache_dir, file_key, probe

QUESTION = """You are checking a home video before it is shown to grandparents and friends. This clip is {a:.0f} s to {b:.0f} s
of the film. Watch every second, including the edges and background of the frame, and list every moment where:
- an adult is undressed or partly undressed: underwear, a bra or bra strap, a bare chest, a topless person at the edge
  of frame, a neckline that gapes open, swimwear at home;
- a child is naked: in a bath or sink, on a changing table, running around undressed, even when water, a towel or the
  frame edge hides most of the body (a baby in a diaper or shirtless is ordinary in a home video: list that only when
  the diaper is off or the bottom or groin shows);
- a private document, screen, address or card is readable.
Give times in seconds from the start of this clip. Be exhaustive: a moment you miss will be shown to people; a false
alarm costs one look. If there is nothing, return an empty list.
JSON: {{"moments": [{{"start": s, "end": s, "who": "...", "what": "what exactly is visible", "where": "where in frame",
"severity": "remove" | "ask the family" | "fine"}}]}}"""


def _shot_at(shots: list[dict], t: float) -> dict | None:
    for s in shots:
        if s["start"] <= t < s["start"] + s["dur"]:
            return s
    return None


def check(film: Path, timeline: Path | None = None, window: float = 45.0, model: str | None = None,
          every: float = 1.0) -> dict:
    from . import eyes, gemini
    from .core import pmap
    film = Path(film)
    dur = float(probe(film).get("duration") or 0)
    model = model or gemini.DEEP_MODEL
    cf = cache_dir(film, "privacy") / f"{file_key(film)}-{window:g}-{model.split('/')[-1]}.json"
    if cf.exists():
        found = json.loads(cf.read_text())
    else:
        spans = [(a, min(dur, a + window)) for a in range(0, int(dur + 0.999), int(window)) if min(dur, a + window) - a > 0.5]

        def one(ab):
            a, b = ab
            part = gemini.part_for(film, a, b)
            for _ in range(3):  # the router now and then returns an empty or cut-off reply, or a passing 400
                try:
                    r = gemini._parse_json(gemini.generate([part], QUESTION.format(a=a, b=b), model=model, as_json=True,
                                                           media_resolution="high", label="privacy"))
                    break
                except ValueError:
                    continue
                except RuntimeError as e:
                    if "PROHIBITED_CONTENT" in str(e):
                        return [{"start": a, "end": b, "who": "?", "what": "Gemini refused to watch this window as "
                                 "prohibited content, which usually means nudity: find it on the sheet", "where": "",
                                 "severity": "remove"}]
                    continue
            else:
                return [{"start": a, "end": b, "who": "?", "what": "this window could not be checked: rerun, or read "
                         "its sheet second by second", "where": "", "severity": "unchecked"}]
            return [{**m, "start": round(a + float(m.get("start", 0)), 1), "end": round(a + float(m.get("end", 0)), 1)}
                    for m in (r.get("moments") or [])]

        found = [m for ms in pmap(one, spans, 4) for m in ms]
        if not any(m["severity"] == "unchecked" for m in found):  # a rerun tries the unchecked windows again
            cf.write_text(json.dumps(found, indent=1))
    if timeline:
        from .editcheck import layout
        from .edit import resolve_sources
        shots = layout(resolve_sources(json.loads(Path(timeline).read_text())))
        for m in found:
            s = _shot_at(shots, m["start"])
            if s:
                m["shot"] = {"n": s["i"] + 1, "src": s["src"], "source_s": round(s["in"] + (m["start"] - s["start"]) * s["speed"], 1)}
    sheets = eyes.sheet([str(film)], every=every, per_sheet=60, cap=100000,
                        out=str(cache_dir(film, "privacy") / "every-second.jpg"))
    order = {"unchecked": 0, "remove": 1, "ask the family": 2, "fine": 3}
    found.sort(key=lambda m: (order.get(m.get("severity"), 1), m["start"]))
    return {"film": str(film), "duration_s": round(dur, 1), "model": model, "moments": found,
            "sheets": [{"image": x["image"], "from_s": x["cells"][0]["t"], "to_s": x["cells"][-1]["t"]} for x in sheets["sheets"]],
            "read": "Gemini misses things too: read every sheet (one frame per second, timecoded) for skin at the frame "
                    "edges and behind the action, and look closely at each moment above before deciding."}
