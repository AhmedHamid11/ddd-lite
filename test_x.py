import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
X = os.path.join(HERE, "x.py")
LINT = os.path.join(HERE, "lint.py")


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
            "title": "Card fix", "date": "2026-12-14 15:42", "fixed": "Card shows **once**.",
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
        json.dump(self.spec, open(spec_path, "w"))
        result = subprocess.run([sys.executable, X, spec_path, output_path], capture_output=True, text=True)
        page = open(output_path).read() if os.path.exists(output_path) else ""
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

    def test_post_shows_time_and_date(self):
        result, page = self.render()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('<div class="meta">3:42 PM · Dec 14, 2026</div>', page)
        self.assertIn('@devin · Dec 14, 3:42 PM</span>', page)
        self.assertNotIn('@devin · Dec 14</span>', page)

    def test_date_without_time_fails(self):
        self.spec["date"] = "2026-12-14"
        result, page = self.render()
        self.assertEqual(result.returncode, 1)
        self.assertIn("date: expected YYYY-MM-DD HH:MM", result.stdout)
        self.assertEqual(page, "")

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
        open(reply_path, "w").write("```json\n" + json.dumps(record) + "\n```\n")
        result = subprocess.run([sys.executable, LINT, "reply", reply_path], capture_output=True, text=True)
        self.assertEqual(result.stdout.strip(), "ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
