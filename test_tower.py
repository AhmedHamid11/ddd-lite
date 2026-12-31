import base64
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import flight
import tower


class TowerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old_home = os.environ.get("DDD_HOME")
        os.environ["DDD_HOME"] = self.tmp.name
        self.addCleanup(self.restore_home)
        self.folder = os.path.join(self.tmp.name, "flights", "2026-12-31-demo")
        flight.open_runway(self.folder, "The demo sandbox", "landing", "Main only")
        flight.takeoff(self.folder, "Fix the total", "the total is wrong", "src/total")
        flight.takeoff(self.folder, "Add an export", "add an export button", "src/export")

    def restore_home(self):
        if self.old_home is None:
            os.environ.pop("DDD_HOME", None)
        else:
            os.environ["DDD_HOME"] = self.old_home

    def events(self, kind):
        return [event for event in tower.runway_state(self.folder)["events"] if event["kind"] == kind]

    def test_first_look_records_one_connect_line_and_no_flight_changes(self):
        self.assertEqual([event["text"] for event in self.events("status")],
                         ["dashboard connected: 2 flights on the board"])

    def test_a_state_change_becomes_one_status_line_with_the_flight_number(self):
        tower.sync(self.folder)
        flight.wait(self.folder, "Fix the total", "Which total is meant?")
        tower.sync(self.folder)
        tower.sync(self.folder)
        changes = self.events("status")[1:]
        self.assertEqual([(event["f"], event["text"]) for event in changes],
                         [("F1", "waiting: Which total is meant?")])

    def test_a_question_counts_on_its_flight_until_the_user_answers_it(self):
        tower.ask(self.folder, "Fix the total", "business-rule", "Round the total?", "No, show cents.")
        asked = self.events("ask")[0]
        self.assertEqual(tower.runway_state(self.folder)["flights"][0]["qs"], 1)
        tower.user_say(self.folder, "No rounding.", answers=asked["id"])
        state = tower.runway_state(self.folder)
        self.assertEqual(state["flights"][0]["qs"], 0)
        self.assertEqual(self.events("ask")[0]["answer"], "No rounding.")
        self.assertEqual(self.events("you")[0]["flight"], "Fix the total")
        with self.assertRaisesRegex(tower.TowerError, "not open"):
            tower.user_say(self.folder, "Again.", answers=asked["id"])

    def test_a_question_that_is_not_serious_is_refused(self):
        with self.assertRaisesRegex(tower.TowerError, "not a kind of serious decision"):
            tower.ask(self.folder, "Fix the total", "permission", "Should I fix it?", "Yes.")

    def test_a_message_names_only_a_flight_on_the_board(self):
        with self.assertRaisesRegex(tower.TowerError, "no flight named"):
            tower.say(self.folder, "Done.", "No such flight")
        with self.assertRaisesRegex(tower.TowerError, "empty"):
            tower.say(self.folder, "  ")

    def test_listen_hands_each_message_to_the_terminal_once(self):
        with self.assertRaisesRegex(tower.TowerError, "no message"):
            tower.listen(self.folder, wait_seconds=0, give_up_after=0)
        tower.user_say(self.folder, "What is on the sandbox?")
        tower.user_say(self.folder, "Use the net total.", "Fix the total")
        heard = tower.listen(self.folder, wait_seconds=0, give_up_after=0)
        self.assertIn("to: the tower", heard)
        self.assertIn("to: flight 'Fix the total'", heard)
        self.assertIn("text: Use the net total.", heard)
        self.assertTrue(tower.is_listening(self.folder))
        self.assertEqual(tower.runway_state(self.folder)["delivered"], self.events("you")[-1]["id"])
        with self.assertRaisesRegex(tower.TowerError, "no message"):
            tower.listen(self.folder, wait_seconds=0, give_up_after=0)

    def test_every_runway_under_home_is_on_the_one_dashboard(self):
        other = os.path.join(self.tmp.name, "flights", "2026-12-30-other")
        flight.open_runway(other, "Another project", "main", "Main only")
        self.assertEqual([runway["folder"] for runway in tower.all_state()["runways"]],
                         ["2026-12-31-demo", "2026-12-30-other"])

    def test_a_picture_goes_both_ways_and_only_real_pictures_are_kept(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
        sent = tower.user_say(self.folder, "", image="data:image/png;base64," + base64.b64encode(png).decode())
        self.assertEqual((sent["text"], sent["image"]), ("(picture)", f"{sent['id']}.png"))
        heard = tower.listen(self.folder, wait_seconds=0, give_up_after=0)
        self.assertIn(os.path.join(self.folder, "tower-files", sent["image"]), heard)
        self.assertEqual(tower.picture_for_page("2026-12-31-demo", sent["image"]), (png, "image/png"))
        source = os.path.join(self.tmp.name, "proof.png")
        with open(source, "wb") as image_file:
            image_file.write(png)
        tower.show(self.folder, source, "The total after the fix", "Fix the total")
        shown = self.events("tower")[-1]
        self.assertEqual((shown["flight"], shown["image"]), ("Fix the total", f"{shown['id']}.png"))
        for bad in ("data:image/svg+xml;base64,PHN2Zz4=", "data:image/png;base64," + base64.b64encode(b"<svg>").decode()):
            with self.assertRaisesRegex(tower.TowerError, "png, jpg, gif or webp"):
                tower.user_say(self.folder, "look", image=bad)
        for bad_name in ("../flight.json", "1.svg", "99.png"):
            with self.assertRaisesRegex(tower.TowerError, "no such picture"):
                tower.picture_for_page("2026-12-31-demo", bad_name)

    def test_a_server_is_added_by_its_ssh_name_only(self):
        for bad in ("-oProxyCommand=evil", "host;rm -rf", "a b", ""):
            with self.assertRaisesRegex(tower.TowerError, "ssh name"):
                tower.add_server(bad)
        tower.add_server("build-box")
        tower.add_server("build-box", 9000)
        self.assertEqual(tower.read_servers(), [{"host": "build-box", "port": 9000}])
        tower.remove_server("build-box")
        self.assertEqual(tower.read_servers(), [])

    def test_a_servers_runways_show_beside_the_local_ones_and_take_messages(self):
        sent = []

        class FakeRemote:
            def __init__(self, host, port):
                self.host, self.port, self.problem = host, port, ""
                self.runways = [{"folder": "2026-12-30-far", "runway": "Far sandbox", "flights": [], "events": []}]

            def say(self, body):
                sent.append(body)
                return {"id": 7}

            def close(self):
                pass

        tower.add_server("build-box")
        self.addCleanup(tower.REMOTES.clear)
        tower.remotes(make=FakeRemote)
        state = tower.all_state()
        self.assertEqual([(runway["server"], runway["folder"]) for runway in state["runways"]],
                         [("", "2026-12-31-demo"), ("build-box", "build-box:2026-12-30-far")])
        self.assertEqual(state["servers"], [{"host": "build-box", "port": tower.DEFAULT_PORT, "problem": "",
                                             "runways": 1}])
        self.assertEqual(tower.say_from_page({"folder": "build-box:2026-12-30-far", "text": "Hi"}), 7)
        self.assertEqual(sent, [{"folder": "2026-12-30-far", "text": "Hi"}])
        with self.assertRaisesRegex(tower.TowerError, "no server named"):
            tower.say_from_page({"folder": "elsewhere:x", "text": "Hi"})

    def test_a_folder_name_cannot_reach_outside_the_flights_home(self):
        with self.assertRaisesRegex(tower.TowerError, "no runway named"):
            tower.folder_named("../../etc")

    def test_the_server_needs_its_key_and_takes_a_message(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), tower.Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        with self.assertRaises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(base + "/api/state?t=wrong")
        self.assertEqual(refused.exception.code, 403)
        key = tower.token()
        body = json.dumps({"folder": "2026-12-31-demo", "text": "Hello tower"}).encode()
        urllib.request.urlopen(urllib.request.Request(base + "/api/say?t=" + key, data=body))
        state = json.load(urllib.request.urlopen(base + "/api/state?t=" + key))
        self.assertEqual(state["runways"][0]["events"][-1]["text"], "Hello tower")
        self.assertIn(b"DDD Tower", urllib.request.urlopen(base + "/").read())


if __name__ == "__main__":
    unittest.main()
