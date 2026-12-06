"""Hostile-data regression tests for scripts/gen_website.py (stdlib only).

The generator derives its data path from its own location (<root>/website/assets/data.js), so each
test copies the real script into a throwaway tree next to a hostile data.js and runs it there.
Every text value carries script/img/attribute-breaking payloads; the generated pages must hold them
only as inert escaped text. Numeric fields (bite bounds, DH/TH yields, bonus %, trigger counts,
intuition durations) must be real numbers: a hostile one makes the generator fail without writing pages.
"""
import copy
import html.parser
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "scripts", "gen_website.py")
PAGES = ["index.html", "schedules.html", "fish.html", "rewards.html", "planner.html", "notes.html"]

X = "<script>alert(1)</script><img src=x onerror=alert(1)>\"' onmouseover=alert(1) x='&"
RICH = ("Keep <b>bold</b> and <i>italic</i> " + X + " <b onclick=alert(1)>no</b> <svg onload=alert(1)>"
        " </li></ul><script>alert(2)</script> <i>end</i>")
LEGIT_SCRIPTS = {"assets/data.js", "assets/site.js", "assets/ocean.js"}


def fixture():
    """A minimal but complete OF_SITE dataset with a payload in every text value."""
    def t(tag):
        return tag + X
    indigo_fish = {
        "name": t("fish"), "stars": 2, "points": t("pts"), "tug": 2, "hookset": t("hook"),
        "time": ["D", "N"],
        "bites": [{"bait": t("bestbait"), "min": 5, "max": 9.5, "best": True},
                  {"bait": t("bait"), "min": 7, "max": None}],
        "intuition": True, "intuitionFish": [{"count": 2, "name": t("trig")}], "intuitionDuration": 60,
        "moochable": True, "moochFrom": [t("mooch")],
        "bonus": {"pct": 30, "name": t("bonusname"), "req": t("req")},
        "desc": t("desc"), "dh": [2, 3], "th": 4,
    }
    ruby_fish = {
        "name": t("rfish"), "stars": 1, "points": t("rpts"), "tug": 1, "hookset": t("rhook"),
        "avail": {"D": True, "S": True}, "bites": {t("rbait"): t("5 - 9")},
        "notes": t("Intuition note"), "dh": t("rdh"), "th": t("rth"),
    }
    return {
        "meta": {}, "availability": {}, "indigoOffset": 88,
        "facts": [{"k": t("k"), "v": t("v")}],
        "mechanics": {"voyage": RICH, "points": RICH,
                      "messages": [{"name": t("msg"), "tone": t("tone"), "lines": [RICH]}]},
        "indigo": {
            "waters": [{"water": t("water"), "normal": [indigo_fish], "spectral": [copy.deepcopy(indigo_fish)]}],
            "intuition": [{"fish": t("ifish"), "water": t("iwater"),
                           "triggers": [{"count": 3, "name": t("itrig")}], "dur": 45}],
        },
        "indigoRoutes": [{"code": t("code"), "dest": t("dest"), "time": t("time"),
                          "stops": [{"name": t("stop"), "time": t("stime")}]}],
        "indigoPattern": [t("ipat")],
        "ruby": [{"name": t("route"), "meta": [[t("meta"), t("mtime")]], "stops_desc": t("sdesc"),
                  "stops": [{"name": t("rstop"), "spectral": True, "fish": [ruby_fish]}]}],
        "rubyPattern": [t("rpat")],
        "bonuses": [{"bonus": t("bonus"), "en": t("en"), "req_en": t("req_en")}],
        "achievements": [{"en": t("ach"), "reward": t("reward")}],
    }


class Tags(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.text = [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, attrs))

    def handle_data(self, data):
        self.text.append(data)


def run_generator(data):
    """Run the real generator against `data`; return (returncode, stderr, {page: html})."""
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "scripts"))
        os.makedirs(os.path.join(tmp, "website", "assets"))
        os.makedirs(os.path.join(tmp, "out"))
        shutil.copy(GEN, os.path.join(tmp, "scripts", "gen_website.py"))
        with open(os.path.join(tmp, "website", "assets", "data.js"), "w", encoding="utf-8") as f:
            f.write("window.OF_SITE = " + json.dumps(data, ensure_ascii=False) + ";\n")
        out = os.path.join(tmp, "out")
        r = subprocess.run([sys.executable, "-I", os.path.join(tmp, "scripts", "gen_website.py"), out],
                           capture_output=True, text=True)
        pages = {}
        for name in os.listdir(out):
            with open(os.path.join(out, name), encoding="utf-8") as f:
                pages[name] = f.read()
        return r.returncode, r.stderr, pages


class HostileTextIsInert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rc, cls.err, cls.pages = run_generator(fixture())

    def test_generator_succeeds(self):
        self.assertEqual(self.rc, 0, self.err)
        self.assertEqual(sorted(self.pages), sorted(PAGES))

    def test_no_injected_elements_or_handlers(self):
        for name, doc in self.pages.items():
            p = Tags()
            p.feed(doc)
            for tag, attrs in p.tags:
                self.assertNotIn(tag, ("img", "svg", "iframe", "object", "embed"), f"{name}: <{tag}>")
                if tag == "script":
                    self.assertIn(dict(attrs).get("src"), LEGIT_SCRIPTS, f"{name}: inline <script>")
                for k, _ in attrs:
                    self.assertFalse(k.startswith("on"), f"{name}: <{tag} {k}=...>")
                    self.assertNotEqual(k, "x", f"{name}: <{tag} {k}=...> (attribute breakout)")

    def test_payloads_survive_as_text(self):
        # every tagged value reaches the page, intact, as visible text (proves the fixture was used)
        texts = {}
        for name, doc in self.pages.items():
            p = Tags()
            p.feed(doc)
            texts[name] = "".join(p.text)
        for tag in ("fish", "bestbait", "bait", "trig", "mooch", "bonusname", "req", "desc", "pts", "hook",
                    "water", "rfish", "rbait", "rdh", "rth", "rstop", "route"):
            self.assertIn(tag + X, texts["fish.html"], tag)
        for tag in ("k", "v", "msg", "ifish", "iwater", "itrig"):
            self.assertIn(tag + X, texts["index.html"], tag)
        for tag in ("code", "dest", "time", "stop", "stime", "ipat", "meta", "mtime", "sdesc", "rpat"):
            self.assertIn(tag + X, texts["schedules.html"], tag)
        for tag in ("bonus", "en", "req_en", "ach", "reward"):
            self.assertIn(tag + X, texts["rewards.html"], tag)

    def test_rich_mechanics_keep_only_plain_b_and_i(self):
        doc = self.pages["index.html"]
        self.assertIn("Keep <b>bold</b> and <i>italic</i> ", doc)
        self.assertIn("&lt;b onclick=alert(1)&gt;no&lt;/b&gt;", doc)  # stray closer escaped too
        self.assertIn("&lt;/li&gt;&lt;/ul&gt;&lt;script&gt;alert(2)&lt;/script&gt;", doc)
        self.assertIn("<i>end</i>", doc)

    def test_numbers_still_render(self):
        doc = self.pages["fish.html"]
        self.assertIn("</span> 5–9.5s", doc)       # best bait bite window
        self.assertIn(" 7–Nones", doc)            # open-ended window renders exactly as before
        self.assertIn('<td class="num">2–3 / 4</td>', doc)
        self.assertIn("+30%</span>", doc)
        self.assertIn(" (60s)", doc)
        self.assertIn("2× trig", doc)
        idx = self.pages["index.html"]
        self.assertIn('<td class="num">45s</td>', idx)
        self.assertIn("<b>45&nbsp;s</b>", idx)
        self.assertIn("3× itrig", idx)


NUMERIC_FIELDS = {
    "bite min": lambda d, v: d["indigo"]["waters"][0]["normal"][0]["bites"][0].__setitem__("min", v),
    "bite max": lambda d, v: d["indigo"]["waters"][0]["normal"][0]["bites"][1].__setitem__("max", v),
    "dh list item": lambda d, v: d["indigo"]["waters"][0]["normal"][0].__setitem__("dh", [v, 3]),
    "dh scalar": lambda d, v: d["indigo"]["waters"][0]["normal"][0].__setitem__("dh", v),
    "th scalar": lambda d, v: d["indigo"]["waters"][0]["spectral"][0].__setitem__("th", v),
    "bonus pct": lambda d, v: d["indigo"]["waters"][0]["normal"][0]["bonus"].__setitem__("pct", v),
    "trigger count": lambda d, v: d["indigo"]["waters"][0]["normal"][0]["intuitionFish"][0].__setitem__("count", v),
    "intuition duration": lambda d, v: d["indigo"]["waters"][0]["normal"][0].__setitem__("intuitionDuration", v),
    "chain trigger count": lambda d, v: d["indigo"]["intuition"][0]["triggers"][0].__setitem__("count", v),
    "chain duration": lambda d, v: d["indigo"]["intuition"][0].__setitem__("dur", v),
}


class HostileNumbersAreRejected(unittest.TestCase):
    def test_each_numeric_field_rejects_markup_and_non_numbers(self):
        for field, setter in NUMERIC_FIELDS.items():
            for bad in (X, "<img src=x onerror=alert(1)>", "5", True, float("nan"), float("inf"), [1, 2, 3], {"a": 1}):
                with self.subTest(field=field, value=repr(bad)):
                    data = fixture()
                    setter(data, bad)  # json.dumps writes NaN/Infinity, which the generator's json.loads accepts
                    rc, err, pages = run_generator(data)
                    self.assertNotEqual(rc, 0, f"{field}={bad!r} accepted")
                    self.assertEqual(pages, {}, f"{field}={bad!r}: pages written before failing")


if __name__ == "__main__":
    unittest.main()
