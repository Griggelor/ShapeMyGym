"""Form und Lesbarkeit der Wortmarke in SVG, Browser und Spielwelt."""
import hashlib
import json
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
NAME = "ShapeMyGym"
EAGLE = (
    "e96f220f278ac8ac48558ac675d14ba42591c7eb8bec7e7d47066c9952b44857",
    "0f08cf8b359fe35c3d6cc82dde5e5e9d8303f6a22ee02efbd0c05f6574541257",
)


def source(filename):
    return (ROOT / filename).read_text(encoding="utf-8")


def paths(element):
    return [path.attrib["d"] for path in element.findall(".//{*}path")]


class Wordmark(unittest.TestCase):
    def graphic(self, suffix):
        return ET.fromstring(source("Marke/" + NAME + "-" + suffix + ".svg"))

    def test_eagle_and_orbit_unchanged(self):
        curves = paths(self.graphic("Adler"))
        self.assertEqual(tuple(hashlib.sha256(d.encode()).hexdigest() for d in curves), EAGLE)
        self.assertEqual(paths(ET.fromstring(source(
            "mobile/ios/Assets.xcassets/ClubMark.imageset/ClubMark.svg"))), curves)
        android = ET.fromstring(source("mobile/android/app/src/main/res/drawable/club_mark.xml"))
        self.assertEqual([p.attrib["{http://schemas.android.com/apk/res/android}pathData"]
                          for p in android.findall("./group/path")], curves)

    def test_three_word_segments_fit_without_clipping(self):
        contours = paths(self.graphic("auf-Hell"))
        self.assertEqual(contours[:2], paths(self.graphic("Adler")))
        self.assertEqual(len(contours), 5)
        for variant in ("auf-Hell", "auf-Dunkel", "Einfarbig", "Petrol"):
            with self.subTest(variant=variant):
                svg = self.graphic(variant)
                self.assertEqual(svg.findtext("{*}title"), NAME)
                self.assertEqual(paths(svg), contours)
                self.assertIsNone(svg.find(".//{*}text"))
                left, top, width, height = map(int, svg.attrib["viewBox"].split())
                dx, dy = 0, 0
                if variant == "Petrol":
                    dx, dy = map(int, re.findall(r"\d+", svg.find("{*}g").attrib["transform"]))
                for d in contours[2:]:
                    # Absolute Koordinatenpaare einschließlich aller Kontrollpunkte.
                    self.assertRegex(d, r"^[MLQCZ0-9 ]+$")
                    coords = list(map(int, re.findall(r"\d+", d)))
                    self.assertTrue(all(left < x+dx < left+width for x in coords[::2]))
                    self.assertTrue(all(top < y+dy < top+height for y in coords[1::2]))

    def test_same_lettering_on_manager_simulator_twin_and_canvas(self):
        shell = source("web/shell.js")
        markup = json.loads(re.search(r"^const gymLockup=(.+);$", shell, re.M)[1])
        svg = ET.fromstring(markup)
        self.assertEqual(svg.attrib["aria-label"], NAME)
        self.assertEqual(paths(svg), paths(self.graphic("auf-Hell")))
        self.assertEqual(svg.attrib["viewBox"], self.graphic("auf-Hell").attrib["viewBox"])
        self.assertIn(markup, source("web/sim/index.html"))
        self.assertIn(markup, source("web/sim/twin.html"))
        world = source("web/sim/world.js")
        line = re.search(r"^  const eaglePaths = (.+);$", world, re.M)[1]
        self.assertEqual(re.findall(r'new Path2D\("([^"]+)"\)', line), paths(svg))
        for index in range(len(paths(svg))):
            self.assertIn(f"fill(eaglePaths[{index}]", world)
        # Auf dem Dachschild brauchen p und y Abstand zum Standort ab Zeile 56.
        transform = re.search(
            r"if\(name==='ShapeMyGym'\)\{\s*c.save\(\);c.translate\(([\d.,]+)\);c.scale\(([\d.,]+)\)",
            world,
        )
        self.assertIsNotNone(transform)
        dx, dy = map(float, transform[1].split(","))
        sx, sy = map(float, transform[2].split(","))
        for contour in paths(svg)[2:]:
            xy = list(map(int, re.findall(r"\d+", contour)))
            self.assertTrue(all(268 < dx + sx*x < 404 for x in xy[::2]))
            self.assertTrue(all(31 < dy + sy*y <= 54 for y in xy[1::2]))

    def test_alternate_wording_and_support_field(self):
        shell = source("web/shell.js")
        self.assertIn('Shape<span class="accent">My</span>Gym', shell)
        for filename in ("web/sim/index.html", "web/sim/game.js"):
            self.assertIn("Shape<b>My</b>Gym", source(filename))
        length, example = re.search(r'name="ref" maxlength="(\d+)" placeholder="([^"]+)"', shell).groups()
        self.assertRegex(example, r"^SMG-[0-9A-F]{12}$")
        self.assertEqual(int(length), len(example))
