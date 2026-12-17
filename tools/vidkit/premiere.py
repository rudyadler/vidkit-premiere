"""Compile a hard-cut vidkit timeline using a full Premiere xmeml v4 as a layout template."""
import json
import uuid
import xml.etree.ElementTree as ET
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote

from .core import kind, parse_spec
from .ingest import photos, probe_media

FPS = Fraction(24000, 1001)
PHOTO_RATE = Fraction(30000, 1001)
TICKS = 254016000000
FRAME = int(TICKS / FPS)


def frames(seconds):
    return round(Fraction(str(seconds)) * FPS)


def fields(node, **values):
    for tag, value in values.items():
        ET.SubElement(node, tag).text = str(value)


def rate(parent, fps):
    base = round(fps)
    fields(ET.SubElement(parent, "rate"), timebase=base, ntsc=str(fps != base).upper())


def source_rate(meta):
    if not meta.get("rate"):
        return PHOTO_RATE
    raw = Fraction(meta["rate"])
    if not 1 <= raw <= 240:
        raw = Fraction(meta["average_rate"])
    # Prefer nominal stream rate to a VFR average. A file rate is distinct from clipitem rate.
    return min((Fraction(round(raw)), Fraction(round(raw) * 1000, 1001)), key=lambda f: abs(f - raw))


def media_file(node, path, meta):
    fps = source_rate(meta)
    fields(node, name=path.name, pathurl="file://localhost" + quote(str(path), safe="/+"))
    rate(node, fps)
    if "duration" in meta:
        fields(node, duration=round(meta["duration"] * fps))
    tc = ET.SubElement(node, "timecode")
    rate(tc, fps)
    fields(tc, string="00:00:00:00", frame=0, displayformat="NDF")
    media = ET.SubElement(node, "media")
    if meta.get("width"):
        sc = ET.SubElement(ET.SubElement(media, "video"), "samplecharacteristics")
        rate(sc, fps)
        fields(sc, width=meta["encoded_width"], height=meta["encoded_height"], anamorphic="FALSE",
               pixelaspectratio="square", fielddominance="none")
    if meta.get("channels"):
        audio = ET.SubElement(media, "audio")
        fields(ET.SubElement(audio, "samplecharacteristics"), depth=16, samplerate=meta["sample_rate"])
        fields(audio, channelcount=meta["channels"])


def template(reference, title):
    root = ET.parse(reference).getroot()
    seq = root.find("sequence")
    if root.get("version") != "4" or seq is None:
        raise RuntimeError("Expected a full xmeml v4 sequence")
    fmt = seq.find("media/video/format/samplecharacteristics")
    if ([fmt.findtext(k) for k in ("width", "height", "pixelaspectratio", "fielddominance")]
            != ["1920", "1080", "square", "none"] or seq.findtext("rate/timebase") != "24"
            or seq.findtext("rate/ntsc") != "TRUE"):
        raise RuntimeError("Expected a 1080p23.976 reference")
    v = seq.findall("media/video/track")
    a = seq.findall("media/audio/track")
    motion = next((c.find("filter[effect]") for c in v[0].findall("clipitem")
                   if kind(Path(c.findtext("name", ""))) == "image"
                   and c.findtext("filter/effect/effectid") == "basic"
                   and c.find(".//keyframe") is None), None)
    fades = {}
    for tr in a[2].findall("transitionitem"):
        if tr.findtext("effect/effectid") == "KGAudioTransCrossFade3dB":
            fades[tr.findtext("alignment")] = tr
    if motion is None or not {"start-black", "end-black"} <= fades.keys():
        raise RuntimeError("Reference needs static photo motion and stereo music fades")
    for node in list(seq):
        if node.tag not in {"uuid", "duration", "rate", "name", "media", "timecode"}:
            seq.remove(node)
    seq.find("uuid").text = str(uuid.uuid4())
    seq.find("name").text = title
    for key in ("MZ.EditLine", "MZ.WorkInPoint", "Monitor.ProgramZoomIn", "TL.SQVisibleBaseTime"):
        seq.set(key, "0")
    for track in v + a:
        track[:] = [n for n in track if n.tag in ("enabled", "locked", "outputchannelindex")]
    return seq, v, a, motion, fades


def transition(example, start, end):
    item = deepcopy(example)
    cut = 0 if item.findtext("alignment") == "start-black" else (end - start) * FRAME
    for k, n in dict(start=start, end=end, pproTicksIn=start * FRAME,
                     pproTicksOut=end * FRAME, cutPointTicks=cut).items():
        item.find(k).text = str(n)
    return item


def framing(example, meta):
    motion = deepcopy(example)
    # Cover the sequence using oriented dimensions, independent of preview fit.
    scale = 100 * max(1920 / meta["width"], 1080 / meta["height"])
    for param in motion.findall("effect/parameter"):
        key = param.findtext("parameterid")
        if key == "scale":
            param.find("value").text = f"{scale:.5f}"
        elif key == "rotation":
            # ffprobe and photo.swift report counterclockwise angles.
            # Premiere Basic Motion on XML import uses clockwise angles.
            param.find("value").text = str(-meta["rotation"])
        elif key in ("center", "centerOffset"):
            for axis in param.find("value"):
                axis.text = "0"
        else:
            param.find("value").text = "0"
    return motion


def level(item, db):
    effect = ET.SubElement(ET.SubElement(item, "filter"), "effect")
    fields(effect, name="Audio Levels", effectid="audiolevels", effectcategory="audiolevels",
           effecttype="audiolevels", mediatype="audio", pproBypass="false")
    param = ET.SubElement(effect, "parameter", authoringApp="PremierePro")
    fields(param, parameterid="level", name="Level", valuemin=0, valuemax=3.98109,
           value=round(10 ** (db / 20), 7))


def chapter_role(path, start, end):
    """Weight cached one-second sound labels by overlap with the actual cut."""
    from .library import rows
    hits = rows("SELECT t,sound,lufs FROM seconds JOIN locations USING(asset_id) "
                "WHERE path=? AND t<? AND t+1>?", (str(path), end, start))
    if not hits:
        raise RuntimeError(f"Missing sound signals for {path.name}. Set audio_role or scan signals.")
    speech = 0
    for hit in hits:
        labels = (hit["sound"] or "").split(",")
        if hit["lufs"] is None or hit["lufs"] < -33:
            continue
        overlap = min(hit["t"] + 1, end) - max(hit["t"], start)
        if overlap >= min(.2, end - start) and set(labels) & {
            "laughter", "baby_laughter", "giggling", "belly_laugh", "chuckle_chortle", "snicker"
        }:
            return "dialogue"
        if labels[0] in {"speech", "child_speech_kid_speaking", "children_shouting"}:
            speech += overlap
    return "dialogue" if speech >= (end - start) / 2 else "ambient"


def export(timeline, reference, out, *, chapter_audio=False):
    tl = json.loads(timeline.read_text())
    if abs(tl["fps"] - FPS) > .0001 or tl["size"] != [1920, 1080]:
        raise RuntimeError("Use 1920x1080 and 23.976 fps for this exporter")
    if tl.get("overlays") or tl.get("captions") or not tl["video"]:
        raise RuntimeError("Expected a hard-cut picture sequence without titles or captions")
    seq, video, audio, motion, fades = template(reference, out.stem)
    if chapter_audio and len(audio) < 6:
        raise RuntimeError("Chapter audio needs three stereo tracks")
    paths = {c["src"]: parse_spec(c["src"])[0].absolute() for c in tl["video"] + tl["audio"]}
    if out.suffix.lower() != ".xml" or out.resolve() in {p.resolve() for p in [reference, timeline, *paths.values()]}:
        raise RuntimeError("Choose a separate .xml output")
    metadata = photos(sorted({p for p in paths.values() if kind(p) == "image"}))
    for p in paths.values():
        if p not in metadata:
            metadata[p] = probe_media(p)
    tracks = {t: [] for t in video + audio}
    counts = dict.fromkeys(tracks, 0)
    files = {}

    assembly_end = None

    def add(c, start, end, music=False):
        path = paths[c["src"]]
        meta = metadata[path]
        still = kind(path) == "image"
        length = end - start
        first = frames(c.get("in", 0))
        if start < 0 or length <= 0 or first < 0 or (not still and first + length > frames(meta["duration"]) + 1):
            raise RuntimeError(f"Invalid trim for {path.name}")
        channels = min(2, meta.get("channels", 0)) if c.get("audio") is not False else 0
        if music and not channels:
            raise RuntimeError("Music requires audio")
        pair = 2 if music else 0
        if chapter_audio and channels:
            if music:
                pair = 4
            elif assembly_end is not None:
                pair = 2
            else:
                role = c.get("audio_role") or chapter_role(
                    path, float(first / FPS), float((first + length) / FPS))
                if role not in ("ambient", "dialogue"):
                    raise ValueError(f"Invalid audio_role for {path.name}")
                pair = 2 if role == "dialogue" else 0
        dest = ([] if music else [video[0]]) + audio[pair:pair + channels]
        links = []
        for t in dest:
            counts[t] += 1
            is_audio = t in audio
            cid = f"clipitem-{sum(counts.values())}"
            item = ET.Element("clipitem", id=cid)
            links.append((item, "audio" if is_audio else "video",
                          audio.index(t) + 1 if is_audio else 1, counts[t]))
            if is_audio:
                item.set("premiereChannelType", "stereo" if channels == 2 else "mono")
            number = files.get(path, len(files) + 1)
            fields(item, masterclipid=f"masterclip-{number}", name=path.name, enabled="TRUE",
                   duration=1294705 if still else frames(meta["duration"]))
            rate(item, PHOTO_RATE if still else FPS)
            fi = frames(c.get("fade_in", 0)) if music else 0
            fo = frames(c.get("fade_out", 0)) if music else 0
            if min(fi, fo) < 0 or fi + fo > length:
                raise RuntimeError("Music fades exceed cue")
            if fi:
                tracks[t].append(transition(fades["start-black"], start, start + fi))
            tracks[t].append(item)
            if fo:
                tracks[t].append(transition(fades["end-black"], end - fo, end))
            fields(item, start=-1 if fi else start, end=-1 if fo else end)
            # Premiere gives stills a long virtual source with a one-hour handle.
            src_in = 107892 if still else first
            src_len = round(length * PHOTO_RATE / FPS) if still else length
            ticks = int(src_in * TICKS / PHOTO_RATE) if still else first * FRAME
            fields(item, **{"in": src_in, "out": src_in + src_len},
                   pproTicksIn=ticks, pproTicksOut=ticks + length * FRAME)
            if not is_audio:
                fields(item, alphatype="none", pixelaspectratio="square", anamorphic="FALSE")
            file = ET.SubElement(item, "file", id=f"file-{number}")
            if path not in files:
                media_file(file, path, meta)
                files[path] = number
            if is_audio:
                fields(ET.SubElement(item, "sourcetrack"), mediatype="audio", trackindex=audio.index(t) - pair + 1)
                if chapter_audio:
                    if not music:
                        level(item, -18 if pair == 0 else 0)
                elif music or type(c.get("audio")) in (float, int):
                    level(item, c.get("gain_db", 0) if music else c["audio"])
            else:
                item.append(framing(motion, meta))
        if len(links) > 1:
            for item, *_ in links:
                for target, typ, track, index in links:
                    link = ET.SubElement(item, "link")
                    fields(link, linkclipref=target.get("id"), mediatype=typ, trackindex=track, clipindex=index)
                    if typ == "audio" and channels == 2:
                        fields(link, groupindex=1)

    elapsed = Fraction(0)
    for c in tl["video"]:
        if c.get("xfade") or c.get("speed", 1) != 1 or c.get("motion") or c.get("beside"):
            raise RuntimeError("Only hard cuts, normal speed and static framing are supported")
        gap = Fraction(str(c.get("gap_before", 0)))
        if gap < 0:
            raise RuntimeError("gap_before must be nonnegative")
        if chapter_audio and gap == 15 and assembly_end is None:
            assembly_end = frames(elapsed)
        elapsed += gap
        start = frames(elapsed)
        if c.get("marker"):
            fields(ET.SubElement(seq, "marker"), comment=c.get("note", ""),
                   name=c["marker"], **{"in": start, "out": -1})
        elapsed += Fraction(str(c["dur"])) if "dur" in c else Fraction(str(c["out"])) - Fraction(str(c.get("in", 0)))
        add(c, start, frames(elapsed))
    total = frames(elapsed)
    previous = 0
    for c in sorted(tl["audio"], key=lambda x: x.get("at", 0)):
        start = frames(c.get("at", 0))
        if c.get("role") != "music" or start < previous:
            raise RuntimeError("Only non-overlapping music cues are supported")
        limit = c.get("out", metadata[paths[c["src"]]]["duration"])
        previous = min(total if assembly_end is None else assembly_end, start + frames(limit - c.get("in", 0)))
        add(c, start, previous, music=True)
    for track, items in tracks.items():
        track[:0] = items
    seq.find("duration").text = str(total)
    for key in ("MZ.WorkOutPoint", "Monitor.ProgramZoomOut"):
        seq.set(key, str(total * FRAME))
    root = ET.Element("xmeml", version="4")
    root.append(seq)
    ET.indent(root)
    out.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root, encoding="unicode"))
    return dict(out=str(out), frames=total, clips=len(tl["video"]), files=len(files))
