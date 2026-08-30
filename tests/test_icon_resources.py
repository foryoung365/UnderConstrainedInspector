"""Validate Fusion toolbar SVG resource filenames and structure."""

from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


RESOURCE_DIR = (
    Path(__file__).parents[1]
    / "Resources"
    / "Handcuffs"
)


class IconResourceTests(unittest.TestCase):
    def test_required_fusion_svg_icons_exist_for_both_themes(self):
        expected = {
            "16x16.svg": "0 0 16 16",
            "16x16-dark_blue.svg": "0 0 16 16",
            "32x32.svg": "0 0 32 32",
            "32x32-dark_blue.svg": "0 0 32 32",
        }

        for filename, view_box in expected.items():
            with self.subTest(filename=filename):
                path = RESOURCE_DIR / filename
                self.assertTrue(path.is_file())
                root = ET.parse(path).getroot()
                self.assertEqual("svg", root.tag.rsplit("}", 1)[-1])
                self.assertEqual(view_box, root.attrib.get("viewBox"))
                size = view_box.rsplit(" ", 2)[-1]
                self.assertEqual(size, root.attrib.get("width"))
                self.assertEqual(size, root.attrib.get("height"))
                self.assertFalse(any(node.tag.endswith("text") for node in root.iter()))


if __name__ == "__main__":
    unittest.main()
