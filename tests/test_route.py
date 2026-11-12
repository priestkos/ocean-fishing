"""Run with: python3 -m unittest discover -s tests  (stdlib only).

scripts/route.py and website/assets/site.js compute the same schedules independently.
Both are checked against tests/fixtures/schedule-300.json (site.js in tests/site.test.js).
Regenerate the fixture after an intended schedule change: python tests/test_route.py --write
"""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "schedule-300.json")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import route  # noqa: E402

T0 = 1767225600000  # 2026-01-01T00:00Z, a voyage boundary


def voyages(n=300):
    out = []
    for i in range(n):
        ms = T0 + i * route.TWO_HOURS_MS
        out.append([ms, " \u00b7 ".join(route.indigo(ms)), route.ruby(ms)[0]])
    return out


class RouteMatchesFixture(unittest.TestCase):
    def test_300_voyages(self):
        with open(FIXTURE, encoding="utf-8") as f:
            self.assertEqual(voyages(), json.load(f)["voyages"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        with open(FIXTURE, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"note": "From scripts/route.py: [departure_ms, indigo label, ruby route]", "voyages": voyages()}, f)
            f.write("\n")
    else:
        unittest.main()
