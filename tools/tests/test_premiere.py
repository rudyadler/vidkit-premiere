import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from vidkit.ingest import deduplicate, stamp
from vidkit.premiere import chapter_role, frames, source_rate


class TimelineTests(unittest.TestCase):
    @patch("vidkit.library.rows")
    def test_chapter_role(self, rows):
        path = Path("clip.mov")
        rows.return_value = [dict(t=0, sound="speech", lufs=-22),
                             dict(t=1, sound="music,speech", lufs=-20)]
        self.assertEqual(chapter_role(path, .1, 1.2), "dialogue")
        self.assertEqual(chapter_role(path, .9, 1.9), "ambient")
        rows.return_value[1].update(sound="music,giggling")
        self.assertEqual(chapter_role(path, .9, 1.9), "dialogue")
        rows.return_value[1].update(lufs=-45)
        self.assertEqual(chapter_role(path, .9, 1.9), "ambient")
        rows.return_value = []
        with self.assertRaises(RuntimeError):
            chapter_role(path, 0, 1)

    def test_capture_order_and_pair(self):
        photo = dict(src="a.heic", kind="image", identifier="ABC",
                     **stamp(Path("a.heic"), dict(date="2026:01:01 12:10:00", offset="-05:00")))
        twin = dict(src="renamed.mov", kind="video", identifier="abc")
        earlier = dict(src="b.mov", kind="video",
                       **stamp(Path("b.mov"), dict(date="2026-01-01T13:00:00-0400")))
        self.assertEqual(deduplicate([twin, photo, earlier]), [earlier, photo])
        self.assertEqual(photo["companions"], ["renamed.mov"])
        self.assertFalse(photo["flags"])

    def test_fallback_and_conflicting_ids(self):
        data = stamp(Path("2026-01-01 11.00.00.png"), {})
        self.assertTrue(data["flags"])
        photo = dict(src="a.heic", kind="image", identifier="ABC", **data)
        mov = dict(src="a.mov", kind="video", identifier="DEF", duration=3, **data)
        self.assertEqual(len(deduplicate([photo, mov])), 2)
        del mov["identifier"]
        self.assertEqual(deduplicate([photo, mov]), [photo])
        self.assertIn("verify inferred Live Photo pair", photo["flags"])

    def test_source_and_sequence_rates(self):
        self.assertEqual(source_rate({"rate": "30000/1001"}), Fraction(30000, 1001))
        self.assertEqual(source_rate({"rate": "30/1"}), 30)
        self.assertEqual(frames(1001), 24000)

    def test_static_cover(self):
        import xml.etree.ElementTree as ET
        from vidkit.premiere import framing
        example = ET.fromstring("""<filter><effect>
            <parameter><parameterid>scale</parameterid><value>317</value></parameter>
            <parameter><parameterid>rotation</parameterid><value>0</value></parameter>
            </effect></filter>""")
        for width, height, rotation, expected, degrees in [
            (3840, 2160, 0, 50, 0),
            (1080, 1920, -90, 177.77778, 90),
            (4284, 5712, -90, 44.81793, 90),
            (4284, 5712, 90, 44.81793, -90),
            (5712, 4284, 0, 33.61345, 0),
            (2560, 1080, 0, 100, 0),
        ]:
            with self.subTest(width=width, rotation=rotation):
                meta = dict(width=width, height=height, rotation=rotation)
                result = framing(example, meta)
                self.assertIsNone(result.find(".//keyframe"))
                scale, angle = result.findall("effect/parameter/value")
                self.assertAlmostEqual(float(scale.text), expected)
                self.assertEqual(int(angle.text), degrees)
