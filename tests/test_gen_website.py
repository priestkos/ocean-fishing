"""Run with: python3 -m unittest discover -s tests  (stdlib only).

Regenerates every page into a temp dir and checks it equals the committed website/*.html,
so a generator edit that is not followed by a regeneration (or vice versa) fails.
"""
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["index.html", "schedules.html", "fish.html", "rewards.html", "planner.html", "notes.html"]


def text(path):
    with open(path, encoding="utf-8") as f:  # universal newlines: CRLF checkouts compare equal
        return f.read()


class GeneratorIsUpToDate(unittest.TestCase):
    def test_regenerated_pages_match_committed(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "gen_website.py"), out],
                           check=True, capture_output=True)
            self.assertEqual(sorted(os.listdir(out)), sorted(PAGES))
            for name in PAGES:
                self.assertEqual(text(os.path.join(out, name)), text(os.path.join(ROOT, "website", name)), name)


if __name__ == "__main__":
    unittest.main()
