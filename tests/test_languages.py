"""Validate the bundled localization dictionaries without extra dependencies."""

import json
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "baristore"
TAG = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*")
PLACEHOLDER = re.compile(r"\{([A-Za-z][A-Za-z0-9_]*)\}")
CALL = re.compile(r'\b(?:tr|h)\(("(?:[^"\\]|\\.)*")')


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


class Languages(unittest.TestCase):
    def test_catalogs(self):
        catalogs = {}
        for path in sorted((ROOT / "lang").glob("*.json")):
            with self.subTest(file=path.name):
                data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
                self.assertEqual(set(data), {"meta", "strings"})
                self.assertEqual(set(data["meta"]), {"code", "name"})
                code, name = data["meta"]["code"], data["meta"]["name"]
                self.assertTrue(len(code) <= 63 and TAG.fullmatch(code))
                self.assertEqual(path.stem, code)
                self.assertIsInstance(name, str)
                self.assertTrue(name.strip())
                self.assertNotIn(code.lower(), catalogs)
                self.assertIsInstance(data["strings"], dict)
                catalogs[code.lower()] = data["strings"]
        english = catalogs["en"]
        self.assertTrue({"ja", "tr", "zh-hans"} <= catalogs.keys())
        for source in CALL.findall((ROOT / "page.html").read_text(encoding="utf-8")):
            self.assertIn(json.loads(source), english)
        for code, catalog in catalogs.items():
            with self.subTest(language=code):
                self.assertEqual(catalog.keys(), english.keys())
                self.assertEqual(catalog["Device Language"], "Device Language")
                self.assertEqual(catalog["Shortcuts"], "Shortcuts")
                for key in english:
                    if "Picture in Picture" in key:
                        self.assertIn("Picture in Picture", catalog[key], key)
                for key, expected in english.items():
                    actual = catalog[key]
                    self.assertIsInstance(actual, str, key)
                    self.assertTrue(actual.strip(), key)
                    self.assertEqual(Counter(PLACEHOLDER.findall(actual)),
                                     Counter(PLACEHOLDER.findall(expected)), key)
                    self.assertEqual(Counter(PLACEHOLDER.findall(key)),
                                     Counter(PLACEHOLDER.findall(expected)), key)


if __name__ == "__main__":
    unittest.main()
