import contextlib
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock
import zlib

os.environ["CLAUDE_CONFIG_DIR"] = tempfile.mkdtemp()  # PNG mode off unless a test turns it on
HERE = os.path.dirname(os.path.abspath(__file__))
X = os.path.join(HERE, "x.py")
LINT = os.path.join(HERE, "lint.py")
sys.path.insert(0, HERE)
import x as x_mod


def write_png(path, width, height):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw_rows = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    with open(path, "wb") as png_file:
        png_file.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(raw_rows)) + chunk(b"IEND", b""))


class TestXPage(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        write_png(os.path.join(self.folder.name, "before.png"), 200, 100)
        write_png(os.path.join(self.folder.name, "after.png"), 200, 100)
        self.spec = {
            "title": "Card fix", "date": "2026-12-14", "fixed": "Card shows **once**.",
            "changes": [{"what": "Total", "before": "$2,387.70", "after": "$1,193.85"}],
            "media": {"before": {"src": "before.png", "alt": "old", "crop": [0, 10, 200, 50]},
                      "after": {"src": "after.png", "alt": "new"}},
            "issue": "A copy was counted.",
            "thread": [{"label": "Proof", "text": "Test passes.", "code": "ok <1>"}],
            "evidence": ["before.png"]}

    def tearDown(self):
        self.folder.cleanup()

    def render(self):
        spec_path = os.path.join(self.folder.name, "x-spec.json")
        output_path = os.path.join(self.folder.name, "x.html")
        with open(spec_path, "w") as f:
            json.dump(self.spec, f)
        buf = io.StringIO()
        old_argv = sys.argv
        sys.argv = [X, spec_path, output_path]
        code = 0
        try:
            with contextlib.redirect_stdout(buf):
                x_mod.main()
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        finally:
            sys.argv = old_argv
        result = types.SimpleNamespace(returncode=code, stdout=buf.getvalue(), stderr="")
        if os.path.exists(output_path):
            with open(output_path) as f:
                page = f.read()
        else:
            page = ""
        return result, page

    def test_renders_before_after_and_thread(self):
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("$2,387.70", page)
        self.assertIn("$1,193.85", page)
        self.assertIn('class="side before"', page)
        self.assertIn('class="side after"', page)
        self.assertIn("<b>once</b>", page)
        self.assertIn("ok &lt;1&gt;", page)
        self.assertIn("What was wrong", page)
        self.assertIn("aspect-ratio:200/50", page)
        self.assertIn("margin-top:-5.0000%", page)

    def test_missing_required_key_fails(self):
        del self.spec["issue"]
        result, page = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing keys ['issue']", result.stdout)
        self.assertEqual(page, "")

    def test_unknown_key_fails(self):
        self.spec["changes"][0]["note"] = "x"
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown keys ['note']", result.stdout)

    def test_crop_outside_image_fails(self):
        self.spec["media"]["before"]["crop"] = [0, 80, 200, 50]
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside the 200x100 image", result.stdout)

    def test_missing_image_fails(self):
        self.spec["media"]["after"]["src"] = "gone.png"
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("image not found", result.stdout)

    def test_empty_changes_fails(self):
        self.spec["changes"] = []
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("non-empty list", result.stdout)

    def test_status_shows_only_when_given(self):
        _, page = self.render()
        self.assertNotIn('class="status"', page)
        self.spec["status"] = "Waiting for your approval"
        _, page = self.render()
        self.assertIn('<span class="status">Waiting for your approval</span>', page)

    def test_long_sentence_fails(self):
        self.spec["issue"] = " ".join(["word"] * 21) + "."
        result, page = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("issue: 21-word sentence, max 20", result.stdout)
        self.assertEqual(page, "")

    def test_jargon_fails_with_plain_suggestion(self):
        self.spec["thread"][0]["text"] = "Both deploys hit the API."
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn('say "releases" instead of "deploys"', result.stdout)
        self.assertIn('"API" is jargon', result.stdout)

    def test_words_inside_code_marks_are_allowed(self):
        self.spec["thread"][0]["text"] = "The `deploy` step passed."
        result, _ = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_evidence_is_last_post_not_sidebar(self):
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("sidebar", page)
        self.assertIn("Files behind this", page)
        self.assertGreater(page.index('<ul class="files"><li><a href="before.png"'), page.index("Files behind this"))

    def test_posted_record_lints(self):
        _, _ = self.render()
        record = {"mode": "x", "status": "posted", "page": os.path.join(self.folder.name, "x.html"),
                  "fixed": "card shows once", "before": "$2,387.70", "after": "$1,193.85"}
        reply_path = os.path.join(self.folder.name, "reply.json")
        with open(reply_path, "w") as f:
            f.write("```json\n" + json.dumps(record) + "\n```\n")
        result = subprocess.run([sys.executable, LINT, "reply", reply_path], capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), "ok", result.stdout)

    def test_poster_is_always_ddd(self):
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('<div class="avatar">D</div>', page)
        self.assertIn("@ddd", page)
        self.assertNotIn("Devin", page)

    def test_author_key_fails(self):
        self.spec["author"] = {"name": "Someone", "handle": "someone"}
        result, page = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("the poster is always DDD", result.stdout)
        self.assertEqual(page, "")

    def test_graph_says_not_recorded_without_ripples(self):
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("What changed and what it touches", page)
        self.assertIn('<div class="node changed"><span class="tag">Changed</span>Total</div>', page)
        self.assertIn('<span class="tag">Not recorded</span>', page)
        self.assertNotIn("Nothing else is affected.", page)

    def test_graph_says_clear_for_empty_ripples(self):
        self.spec["ripples"] = []
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Nothing else is affected.", page)
        self.assertNotIn('<span class="tag">Not recorded</span>', page)

    def test_high_impact_ripples_come_first_and_are_marked(self):
        self.spec["ripples"] = [{"what": "Old report", "impact": "low", "fix": "Left as is."},
                                {"what": "Monthly export", "impact": "high", "fix": "Export reads the new total."}]
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('<div class="node high"><span class="tag">High impact</span>Monthly export</div>', page)
        self.assertIn('<div class="ripple high">', page)
        self.assertIn("<b>1 high impact</b>, 1 low impact.", page)
        self.assertLess(page.index("Monthly export"), page.index("Old report"))

    def test_ripple_with_other_impact_fails(self):
        self.spec["ripples"] = [{"what": "a", "impact": "medium", "fix": "b"}]
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn('expected "high" or "low"', result.stdout)


    def test_repo_config_adds_domain_jargon(self):
        self.spec["thread"][0]["text"] = "The SOQL step passed."
        result, _ = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        with open(os.path.join(self.folder.name, ".ddd-config.json"), "w") as cfg:
            json.dump({"jargon_acronyms": ["SOQL"], "plain_words": {"rep-level": "rep's own"}}, cfg)
        spec_path = os.path.join(self.folder.name, "x-spec.json")
        output_path = os.path.join(self.folder.name, "x.html")
        self.spec["thread"][0]["text"] = "The rep-level SOQL step passed."
        with open(spec_path, "w") as f:
            json.dump(self.spec, f)
        r = subprocess.run([sys.executable, X, spec_path, output_path],
                           cwd=self.folder.name, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('"SOQL" is jargon', r.stdout)
        self.assertIn('say "rep\'s own" instead of "rep-level"', r.stdout)

    def test_ripple_text_must_be_plain(self):
        self.spec["ripples"] = [{"what": "The API", "impact": "low", "fix": "None needed."}]
        result, _ = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn('ripples[0].what: "API" is jargon', result.stdout)


class TestPng(unittest.TestCase):
    def write(self, run):
        with tempfile.TemporaryDirectory() as folder, unittest.mock.patch.object(x_mod.subprocess, "run", run):
            return x_mod.write_png(os.path.join(folder, "x.html"))

    def test_the_checkbox_turns_it_on(self):
        with tempfile.TemporaryDirectory() as folder, \
                unittest.mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": folder}):
            self.assertFalse(x_mod.png_mode())
            for value in (False, True):
                with open(os.path.join(folder, "settings.json"), "w") as f:
                    json.dump({"pluginConfigs": {"ddd@skills-dir": {"options": {"png_mode": value}}}}, f)
                self.assertEqual(x_mod.png_mode(), value)

    def test_picture_lands_beside_the_page(self):
        def run(arguments, **_):
            write_png(arguments[-1], 2, 2)
            return types.SimpleNamespace(returncode=0, stderr="")
        self.assertRegex(self.write(run), r"^png .*/x\.png$")

    def test_no_browser_is_reported_not_fatal(self):
        def run(arguments, **_):
            return types.SimpleNamespace(returncode=1, stderr="Traceback\nModuleNotFoundError: no playwright")
        self.assertIn("png skipped: ModuleNotFoundError", self.write(run))


class TestIndex(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.env = dict(os.environ, DDD_HOME=self.home.name)

    def tearDown(self):
        self.home.cleanup()

    def write_thread(self, folder_name, date, title, fixed, status=None):
        folder = os.path.join(self.home.name, "threads", folder_name)
        os.makedirs(folder)
        spec = {"title": title, "date": date, "fixed": fixed, "changes": [{"what": "a", "before": "b", "after": "c"}],
                "issue": "It was wrong."}
        if status:
            spec["status"] = status
        with open(os.path.join(folder, "x-spec.json"), "w") as f:
            json.dump(spec, f)
        with open(os.path.join(folder, "x.html"), "w") as f:
            f.write("<html></html>")
        return folder

    def run_x(self, *arguments):
        return subprocess.run([sys.executable, X, *arguments], capture_output=True, text=True, env=self.env)

    def index_text(self):
        with open(os.path.join(self.home.name, "index.html")) as f:
            return f.read()

    def test_empty_home_has_no_threads_message(self):
        result = self.run_x("index")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("No threads yet.", self.index_text())

    def test_index_lists_threads_newest_first_with_links(self):
        self.write_thread("2026-12-13-older", "2026-12-13", "Older fix", "Old thing changed.")
        self.write_thread("2026-12-14-newer", "2026-12-14", "Newer fix", "New thing changed.", "Live")
        result = self.run_x("index")
        self.assertEqual(result.returncode, 0, result.stdout)
        text = self.index_text()
        self.assertLess(text.index("Newer fix"), text.index("Older fix"))
        self.assertIn('href="threads/2026-12-14-newer/x.html"', text)
        self.assertIn('<span class="status">Live</span>', text)
        self.assertIn("@ddd", text)

    def test_writing_a_thread_page_refreshes_index(self):
        folder = self.write_thread("2026-12-14-first", "2026-12-14", "First fix", "It works now.")
        spec_path = os.path.join(folder, "x-spec.json")
        page_path = os.path.join(folder, "x.html")
        with open(spec_path, "w") as f:
            json.dump({"title": "First fix", "date": "2026-12-14", "fixed": "It works now.",
                       "changes": [{"what": "Total", "before": "$1", "after": "$2"}], "issue": "It was wrong."}, f)
        result = subprocess.run([sys.executable, X, spec_path, page_path], capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("First fix", self.index_text())

    def test_page_outside_threads_leaves_index_alone(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        spec_path = os.path.join(outside.name, "x-spec.json")
        with open(spec_path, "w") as f:
            json.dump({"title": "Loose", "date": "2026-12-14", "fixed": "Loose.", "changes": [{"what": "a", "before": "b", "after": "c"}],
                       "issue": "Loose."}, f)
        result = subprocess.run([sys.executable, X, spec_path, os.path.join(outside.name, "x.html")],
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home.name, "index.html")))

    def test_broken_thread_is_skipped(self):
        folder = self.write_thread("2026-12-14-broken", "2026-12-14", "Broken fix", "Fine.")
        with open(os.path.join(folder, "x-spec.json"), "w") as f:
            f.write("{not json")
        self.write_thread("2026-12-14-good", "2026-12-14", "Good fix", "Fine too.")
        result = self.run_x("index")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("Broken fix", self.index_text())
        self.assertIn("Good fix", self.index_text())

    def test_index_shows_date_and_time(self):
        self.write_thread("2026-12-14-timed", "2026-12-14", "Timed fix", "Fine.")
        self.run_x("index")
        self.assertRegex(self.index_text(), r"2026-12-14 · \d{2}:\d{2}")

    def test_index_paginates_at_25(self):
        for number in range(26):
            self.write_thread(f"2026-12-14-fix-{number:02d}", "2026-12-14", f"Fix {number:02d}", "Fine.")
        result = self.run_x("index")
        self.assertEqual(result.returncode, 0, result.stdout)
        with open(os.path.join(self.home.name, "index.html")) as f:
            first = f.read()
        with open(os.path.join(self.home.name, "index-2.html")) as f:
            second = f.read()
        self.assertEqual(first.count('<article class="post main"'), 25)
        self.assertEqual(second.count('<article class="post main"'), 1)
        self.assertIn('href="index-2.html">Older</a>', first)
        self.assertIn('href="index.html">Newer</a>', second)
        self.assertIn("Page 1 of 2", first)
        self.assertIn("Page 2 of 2", second)

    def test_thread_page_links_back_to_index(self):
        folder = self.write_thread("2026-12-14-linked", "2026-12-14", "Linked fix", "Fine.")
        result = self.run_x(os.path.join(folder, "x-spec.json"), os.path.join(folder, "x.html"))
        self.assertEqual(result.returncode, 0, result.stdout)
        with open(os.path.join(folder, "x.html")) as f:
            page = f.read()
        self.assertIn('<a class="back" href="../../index.html"', page)

    def test_standalone_page_has_no_back_link(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        spec_path = os.path.join(outside.name, "x-spec.json")
        with open(spec_path, "w") as f:
            json.dump({"title": "Loose", "date": "2026-12-14", "fixed": "Loose.", "changes": [{"what": "a", "before": "b", "after": "c"}],
                       "issue": "Loose."}, f)
        page_path = os.path.join(outside.name, "x.html")
        self.run_x(spec_path, page_path)
        with open(page_path) as f:
            self.assertNotIn("index.html", f.read())

    def test_only_first_index_page_has_new_thread_banner(self):
        for number in range(26):
            self.write_thread(f"2026-12-14-fix-{number:02d}", "2026-12-14", f"Fix {number:02d}", "Fine.")
        self.run_x("index")
        with open(os.path.join(self.home.name, "index.html")) as f:
            first = f.read()
        with open(os.path.join(self.home.name, "index-2.html")) as f:
            second = f.read()
        self.assertIn('id="ddd-new-banner"', first)
        self.assertIn("ddd-seen-threads", first)
        self.assertNotIn("ddd-new-banner", second)
        self.assertIn('data-thread="2026-12-14-fix-', first)
        self.assertGreater(first.index("<script>"), first.rindex('data-thread="'))

    def test_stale_extra_pages_are_removed(self):
        folders = [self.write_thread(f"2026-12-14-fix-{number:02d}", "2026-12-14", f"Fix {number:02d}", "Fine.")
                   for number in range(26)]
        self.run_x("index")
        self.assertTrue(os.path.exists(os.path.join(self.home.name, "index-2.html")))
        import shutil
        shutil.rmtree(folders[0])
        self.run_x("index")
        self.assertFalse(os.path.exists(os.path.join(self.home.name, "index-2.html")))
        self.assertIn("Page 1 of 1", self.index_text())


if __name__ == "__main__":
    unittest.main()
