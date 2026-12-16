"""Real type for titles, chapter cards and end cards: generated lettering is unreliable, set type is not.

Renders lines of text onto a transparent PNG the size of the frame, with a soft shadow and glow so it
reads over any picture. Place it in the timeline as an overlay. Fonts: assets/fonts (open licensed)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .core import HOME, die

FONTS = HOME / "assets" / "fonts"


SYSTEM_FONTS = [Path("/System/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts")]


def find_font(name: str) -> tuple[Path, int]:
    """A bundled font, a file, or a system font collection face: 'Avenir Next:Bold' (iMovie's title face)."""
    family, _, face = name.partition(":")
    if face:
        for d in SYSTEM_FONTS:
            for f in sorted(d.glob(f"{family}.tt[cf]")):
                for i in range(64):
                    try:
                        if ImageFont.truetype(str(f), 20, index=i).getname()[1].lower() == face.lower():
                            return f, i
                    except OSError:
                        break
        die(f"no system font face {name!r}")
    return _find_file(name), 0


def _find_file(name: str) -> Path:
    norm = lambda s: s.lower().removesuffix(".ttf").replace(" ", "").replace("-", "").replace("_", "")
    p = Path(name).expanduser()
    if p.is_file():
        return p
    for f in sorted(FONTS.glob("*.ttf")):
        if norm(name) in norm(f.stem):
            return f
    die(f"no font matching {name!r}; bundled: {', '.join(f.stem for f in FONTS.glob('*.ttf'))}")


def card(lines: list[str], out: Path, font: str = "Fraunces", size: int = 110, weight: int | None = None,
         color: str = "FBF1C8", shadow: str = "18302C", W: int = 1920, H: int = 1080, y: str | int = "center",
         glow: float = 0.25, line_gap: float = 1.18, tracking: float = 0.0, shade: float = 0.0, outline: float = 0.0) -> dict:
    """tracking: extra space between letters in em (iMovie's titles ~0.06); shade: how much darker the type gets
    toward its bottom edge (iMovie's white titles ~0.12); outline: strength of a soft halo in the shadow colour
    hugging the letters, so type reads over bright footage (labels on video ~0.8)."""
    fp, idx = find_font(font)
    color, shadow = color.lstrip("#"), shadow.lstrip("#")
    rgb = tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))
    srgb = tuple(int(shadow[i:i + 2], 16) for i in (0, 2, 4))
    f = ImageFont.truetype(str(fp), size, index=idx)
    if weight:
        try:
            axes = f.get_variation_axes()
            vals = [weight if a.get("name", b"").lower() in (b"weight", "weight") else a["default"] for a in axes]
            f.set_variation_by_axes(vals)
        except (OSError, AttributeError):
            pass
    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    track = size * tracking

    def bbox(s):
        if not track:
            return d.textbbox((0, 0), s, font=f)
        b = d.textbbox((0, 0), s, font=f)
        return (b[0], b[1], b[2] + track * (len(s) - 1), b[3])

    def draw(x, yy, s):
        if not track:
            return d.text((x, yy), s, font=f, fill=rgb + (255,))
        for ch in s:
            d.text((x, yy), ch, font=f, fill=rgb + (255,))
            x += d.textlength(ch, font=f) + track

    heights = [bbox(s) for s in lines]
    total = int(size * line_gap) * (len(lines) - 1) + (heights[-1][3] - heights[-1][1] if heights else 0)
    y0 = {"top": int(H * 0.12), "center": (H - total) // 2, "bottom": int(H * 0.80) - total}.get(y, int(y) if str(y).isdigit() else (H - total) // 2)
    yy = y0
    for s, bb in zip(lines, heights):
        draw((W - (bb[2] - bb[0])) // 2 - bb[0], yy - bb[1], s)
        yy += int(size * line_gap)
    a = txt.split()[3]
    if shade:  # darken the type toward its bottom edge, as iMovie's white titles do
        top, bot = y0, yy - int(size * line_gap) + size
        ramp = [255 - int(255 * shade * min(1, max(0, (r - top) / max(1, bot - top)))) for r in range(H)]
        g = Image.new("L", (1, H)); g.putdata(ramp); g = g.resize((W, H))
        rgb_l = [Image.composite(Image.new("L", (W, H), v), Image.new("L", (W, H), 0), g) for v in rgb]
        txt = Image.merge("RGBA", (*rgb_l, a))
    sh = Image.new("RGBA", (W, H), srgb + (0,))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(size / 8)).point(lambda v: int(v * 0.55 * min(1.0, glow * 4))))
    gl = Image.new("RGBA", (W, H), (255, 236, 190, 0))
    gl.putalpha(a.filter(ImageFilter.GaussianBlur(size / 4)).point(lambda v: int(v * glow)))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    base.alpha_composite(sh, (0, max(2, size // 18)))
    if outline:
        k = max(3, size // 12) | 1
        ol = Image.new("RGBA", (W, H), srgb + (0,))
        ol.putalpha(a.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.GaussianBlur(size / 14)).point(lambda v: int(min(255, v * outline))))
        base.alpha_composite(ol)
    base.alpha_composite(gl)
    base.alpha_composite(txt)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    base.save(out)
    return {"image": str(out), "font": fp.name, "size": f"{W}x{H}", "use": "timeline overlay: {\"src\": ..., \"at\": t, \"dur\": d, \"fade\": 0.6}"}
