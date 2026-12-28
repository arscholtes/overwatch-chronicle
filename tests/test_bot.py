"""What the bot may write into the data files, and what the validator lets through."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bot"))
import update

MARKUP = '"><img src=x onerror=alert(1)>'


class BotTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        shutil.copytree(ROOT / "site" / "data", self.dir / "data")
        self.real = (update.DATA, update.url_ok, update.yt_ok)
        update.DATA = self.dir / "data"
        update.url_ok = lambda url: url.startswith("https://real.example/")
        update.yt_ok = lambda video_id: "A title" if video_id == "aaaaaaaaaaa" else None
        self.addCleanup(self.restore)
        self.sets = [update.load(n) for n in ("lore", "esports", "t2", "social", "teams", "metrics", "alumni")]

    def restore(self):
        update.DATA, update.url_ok, update.yt_ok = self.real

    def merge(self, result):
        update.merge(result, *self.sets)
        return dict(zip(("lore", "esports", "t2", "social", "teams", "metrics", "alumni"), self.sets))

    def upcoming(self):
        esports = self.sets[1]
        esports["items"].append({"id": "esp-next", "e": esports["eras"][0]["id"], "when": "Soon", "t": "Next Final", "d": "To come", "up": True})
        return esports["items"][-1]


class ResolvedEvents(BotTest):
    def test_viewership_with_an_unverified_link_is_not_kept(self):
        item = self.upcoming()
        self.merge({"resolve": [{"title": "Next Final", "win": "A", "views": {"peak": 1000, "url": "javascript:alert(1)"}}]})
        self.assertNotIn("views", item)

    def test_viewership_keeps_only_its_known_fields(self):
        item = self.upcoming()
        self.merge({"resolve": [{"title": "Next Final", "views": {"peak": 1000, "src": "A site", "url": "https://real.example/v", "onload": MARKUP}}]})
        self.assertEqual(item["views"], {"peak": 1000, "src": "A site", "url": "https://real.example/v"})

    def test_viewership_that_is_not_a_number_is_not_kept(self):
        item = self.upcoming()
        self.merge({"resolve": [{"title": "Next Final", "views": {"peak": MARKUP}}]})
        self.assertNotIn("views", item)

    def test_a_vod_keeps_only_its_id_and_label(self):
        item = self.upcoming()
        self.merge({"resolve": [{"title": "Next Final", "vods": [{"yt": "aaaaaaaaaaa", "label": "Final", "start": MARKUP}]}]})
        self.assertEqual(item["vods"], [{"yt": "aaaaaaaaaaa", "label": "Final"}])


class NewEvents(BotTest):
    def test_viewership_that_is_not_a_number_is_not_kept(self):
        era = self.sets[1]["eras"][0]["id"]
        data = self.merge({"esports": [{"era": era, "when": "Now", "t": "Brand New Final", "d": "It happened", "sources": ["https://real.example/s"], "views": {"peak": MARKUP}}]})
        item = data["esports"]["items"][-1]
        self.assertEqual(item["t"], "Brand New Final")
        self.assertNotIn("views", item)


class Badges(BotTest):
    POST = {"v": "esports", "who": "Someone", "h": "@someone", "m": "SO", "c": "#ff0000", "d": "Now", "x": "Said it", "k": "Hype", "url": "https://real.example/status/1"}
    TEAM = {"id": "new-team", "name": "New Team", "m": "NT", "c": "#00ff00", "region": "NA", "tier": "T2"}

    def test_a_post_with_a_real_badge_is_kept(self):
        self.assertEqual(self.merge({"social": [self.POST]})["social"][-1]["url"], self.POST["url"])

    def test_a_post_whose_colour_is_not_hex_is_dropped(self):
        before = len(self.sets[3])
        self.merge({"social": [{**self.POST, "c": '#fff" onmouseover="alert(1)'}]})
        self.assertEqual(len(self.sets[3]), before)

    def test_a_post_whose_monogram_is_not_letters_is_dropped(self):
        before = len(self.sets[3])
        self.merge({"social": [{**self.POST, "m": MARKUP}]})
        self.assertEqual(len(self.sets[3]), before)

    def test_a_team_with_a_real_badge_is_added(self):
        self.assertEqual(self.merge({"teams": [self.TEAM]})["teams"][-1]["id"], "new-team")

    def test_a_team_whose_badge_is_not_plain_is_dropped(self):
        before = len(self.sets[4])
        self.merge({"teams": [{**self.TEAM, "c": "red;background:url(https://evil.example)"}, {**self.TEAM, "id": "other", "m": MARKUP}]})
        self.assertEqual(len(self.sets[4]), before)


class ViewershipChart(BotTest):
    def test_a_peak_that_is_not_a_number_is_dropped(self):
        before = len(self.sets[5]["viewership"])
        self.merge({"viewership": [{"event": "Fake", "date": "2026-11-01", "peak": MARKUP, "src": "x"}]})
        self.assertEqual(len(self.sets[5]["viewership"]), before)


class Validator(unittest.TestCase):
    def run_on(self, change=None):
        directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, directory)
        shutil.copytree(ROOT / "site" / "data", directory / "data")
        if change:
            name, edit = change
            path = directory / "data" / f"{name}.json"
            data = json.loads(path.read_text())
            edit(data)
            path.write_text(json.dumps(data))
        return subprocess.run([sys.executable, str(ROOT / "bot" / "validate.py"), str(directory / "data")], capture_output=True, text=True)

    def test_the_shipped_data_passes(self):
        result = self.run_on()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_a_colour_that_is_not_hex_fails(self):
        result = self.run_on(("teams", lambda d: d[0].update(c="red;x")))
        self.assertEqual(result.returncode, 1)
        self.assertIn("colour", result.stdout)

    def test_a_monogram_that_is_not_letters_fails(self):
        result = self.run_on(("social", lambda d: d[0].update(m=MARKUP)))
        self.assertEqual(result.returncode, 1)
        self.assertIn("monogram", result.stdout)

    def test_a_link_that_is_not_http_fails(self):
        result = self.run_on(("alumni", lambda d: d["people"][0].update(url="javascript:alert(1)")))
        self.assertEqual(result.returncode, 1)
        self.assertIn("link", result.stdout)

    def test_a_social_handle_that_is_not_plain_fails(self):
        result = self.run_on(("alumni", lambda d: d["people"][0].update(x=MARKUP)))
        self.assertEqual(result.returncode, 1)
        self.assertIn("handle", result.stdout)

    def test_viewership_that_is_not_a_number_fails(self):
        result = self.run_on(("metrics", lambda d: d["viewership"][0].update(peak=MARKUP)))
        self.assertEqual(result.returncode, 1)
        self.assertIn("number", result.stdout)


class Refused(Exception):
    """What the Claude library raises when it is refused, or cannot get an answer."""


class WholeRun(BotTest):
    """A run from start to finish, with stand-ins for Claude and Steam. `answers` is what Claude says each time it is asked."""

    def setUp(self):
        super().setUp()
        self.answers, self.asked = [], 0
        bot = self

        class Messages:
            def create(self, **_):
                bot.asked += 1
                answer = bot.answers.pop(0)
                if isinstance(answer, Exception):
                    raise answer
                block = types.SimpleNamespace(type="text", text=answer)
                return types.SimpleNamespace(content=[block], stop_reason="end_turn")

        library = types.SimpleNamespace(Anthropic=lambda: types.SimpleNamespace(messages=Messages()), APIError=Refused)
        for patch in (mock.patch.dict(sys.modules, {"anthropic": library}), mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "a stand-in"}),
                      mock.patch.object(update, "OUT", self.dir), mock.patch.object(update, "DRY", False), mock.patch.object(update, "log", []),
                      mock.patch.object(update, "TODAY", "2099-01-05"), mock.patch.object(update, "sample_steam", lambda metrics: None), mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)
        self.before = self.files()

    def files(self):
        return {f.name: f.read_text() for f in (self.dir / "data").glob("*.json")}

    def event(self):
        era = self.sets[1]["eras"][0]["id"]
        return "```json\n" + json.dumps({"esports": [{"era": era, "when": "Now", "t": "Brand New Final", "d": "It happened", "sources": ["https://real.example/s"]}]}) + "\n```"

    def test_a_refused_search_stops_the_run_and_changes_nothing(self):
        self.answers = [Refused("invalid x-api-key"), Refused("invalid x-api-key")]
        with self.assertRaisesRegex(update.SearchFailed, "invalid x-api-key"):
            update.main()
        self.assertEqual(self.files(), self.before)
        self.assertFalse((self.dir / "summary.md").exists())

    def test_an_answer_it_cannot_read_stops_the_run_and_changes_nothing(self):
        for answer in ("Nothing to report this week.", '```json\n{"esports": [}\n```'):
            with self.subTest(answer), self.assertRaises(update.SearchFailed):
                self.answers = [answer, answer]
                update.main()
            self.assertEqual(self.files(), self.before)

    def test_an_answer_of_the_wrong_shape_stops_the_run_and_changes_nothing(self):
        self.answers = ['```json\n{"alumni": [{"name": "Nobody"}], "viewership": ["not a row"]}\n```']
        with self.assertRaises(Exception):
            update.main()
        self.assertEqual(self.files(), self.before)

    def test_when_only_the_older_events_fail_the_new_ones_are_kept_and_the_failure_comes_first(self):
        self.answers = [self.event(), Refused("overloaded")]
        update.main()
        self.assertIn("Brand New Final", self.files()["esports.json"])
        first = (self.dir / "summary.md").read_text().splitlines()[0]
        self.assertIn("older events", first)
        self.assertIn("overloaded", first)
        self.assertEqual(json.loads(self.files()["meta.json"])["lastBotRun"], "2099-01-05")

    def test_a_good_run_moves_the_dates(self):
        self.answers = [self.event(), '```json\n{"community": {}}\n```']
        update.main()
        self.assertEqual(json.loads(self.files()["meta.json"])["lastUpdated"], "2099-01-05")

    def test_a_test_run_asks_nothing_and_leaves_the_dates(self):
        with mock.patch.object(update, "DRY", True):
            update.main()
        self.assertEqual(self.asked, 0)
        self.assertEqual(self.files()["meta.json"], self.before["meta.json"])


class SteamCount(unittest.TestCase):
    def sample(self, **answer):
        with mock.patch.object(update, "log", []) as log, mock.patch.object(update.requests, "get", **answer):
            metrics = {}
            update.sample_steam(metrics)
            return metrics, log

    def test_steam_not_answering_is_noted_and_does_not_stop_the_run(self):
        metrics, log = self.sample(side_effect=update.requests.ConnectionError("no answer"))
        self.assertEqual(metrics, {})
        self.assertIn("Steam sample failed", log[0])

    def test_an_answer_without_a_count_is_noted(self):
        metrics, log = self.sample(return_value=types.SimpleNamespace(json=lambda: {"response": {}}))
        self.assertEqual(metrics, {})
        self.assertIn("Steam sample failed", log[0])

    def test_a_mistake_in_our_own_code_is_not_hidden(self):
        with self.assertRaises(AttributeError):
            self.sample(return_value=types.SimpleNamespace())

if __name__ == "__main__":
    unittest.main()
