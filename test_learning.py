import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RETRO = os.path.join(HERE, "retro.py")
HARVEST = os.path.join(HERE, "harvest.py")


class LearningCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "ddd")
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(self.repo)
        subprocess.run(["git", "init"], cwd=self.repo, capture_output=True, check=True)
        self.env = dict(os.environ, DDD_HOME=self.home)
        self.data_path = os.path.join(self.home, "learning.json")
        self.page_path = os.path.join(self.home, "learning.md")

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, tool, *args, cwd=None):
        return subprocess.run([sys.executable, tool, *args], env=self.env,
                              cwd=cwd or self.repo, capture_output=True, text=True)

    def data(self):
        with open(self.data_path) as f:
            return json.load(f)


class TestRepoName(LearningCase):
    def test_repo_name_inside_a_worktree_is_the_main_repo(self):
        with open(os.path.join(self.repo, "file.txt"), "w") as f:
            f.write("x")
        subprocess.run(["git", "add", "file.txt"], cwd=self.repo,
                       capture_output=True, check=True)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t",
                        "commit", "-m", "init"], cwd=self.repo,
                       capture_output=True, check=True)
        worktree = os.path.join(self.tmp.name, "repo-worktree")
        subprocess.run(["git", "worktree", "add", worktree], cwd=self.repo,
                       capture_output=True, check=True)
        r = subprocess.run([sys.executable, "-c",
                            "import sys; sys.path.insert(0, %r); "
                            "import learning; print(learning.repo_name())" % HERE],
                           cwd=worktree, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "repo", r.stderr)


class TestRetroAdd(LearningCase):
    def test_add_writes_the_lesson_and_renders_the_page(self):
        r = self.run_tool(RETRO, "add", "first-lesson", "did a thing", "body one")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(self.page_path, r.stdout)
        lesson = self.data()["lessons"][0]
        self.assertEqual((lesson["id"], lesson["repo"], lesson["harvested"]),
                         ("first-lesson", "repo", False))
        with open(self.page_path) as f:
            page = f.read()
        self.assertIn("Waiting for harvest: 1", page)
        self.assertIn("first-lesson", page)

    def test_duplicate_repo_and_id_rejected(self):
        self.run_tool(RETRO, "add", "first-lesson", "did a thing", "body one")
        r = self.run_tool(RETRO, "add", "first-lesson", "again", "body two")
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicate", r.stdout)

    def test_too_many_body_lines_rejected(self):
        r = self.run_tool(RETRO, "add", "first-lesson", "too long",
                          *[f"line {i}" for i in range(9)])
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(self.data_path))

    def test_bad_id_rejected(self):
        r = self.run_tool(RETRO, "add", "Bad Id", "nope", "body")
        self.assertEqual(r.returncode, 1)

    def test_harvest_due_at_fifty_waiting(self):
        data = {"lessons": [{"id": f"old-{i}", "date": "2026-01-01", "repo": "repo",
                             "summary": "s", "body": [], "kind": None, "theme": None,
                             "harvested": False} for i in range(49)],
                "themes": [], "last_harvest": None}
        os.makedirs(self.home)
        with open(self.data_path, "w") as f:
            json.dump(data, f)
        r = self.run_tool(RETRO, "add", "new-lesson", "did a thing", "body")
        self.assertEqual(r.returncode, 0)
        self.assertIn("harvest due: 50 lessons wait", r.stdout)


class TestLessons(LearningCase):
    def test_none_yet_when_empty(self):
        r = self.run_tool(HARVEST, "lessons")
        self.assertEqual(r.stdout.strip(), "none yet")

    def test_lists_repo_lessons_and_open_loop_themes(self):
        self.run_tool(RETRO, "add", "first-lesson", "did a thing", "body")
        data = self.data()
        data["themes"].append({"id": "t1", "fix": "fix the loop", "where": "loop",
                               "status": "open", "lessons": ["first-lesson"]})
        data["themes"].append({"id": "t2", "fix": "repo fix", "where": "repo",
                               "status": "open", "lessons": []})
        with open(self.data_path, "w") as f:
            json.dump(data, f)
        r = self.run_tool(HARVEST, "lessons")
        self.assertIn("first-lesson | did a thing", r.stdout)
        self.assertIn("t1 | fix the loop", r.stdout)
        self.assertNotIn("t2", r.stdout)


NEW_LIBRARY = """# Reference library — index

- first-lesson | 2026-12-10 | did a thing

## first-lesson — 2026-12-10

Body one.
"""

OLD_LIBRARY = """# reference library index

- L001 | 2026-12-11 | old lesson one

## L001 old lesson one

Old body one.
"""


class TestImport(LearningCase):
    def library_at(self, repo_dir, ddd_dir, text):
        folder = os.path.join(repo_dir, ddd_dir)
        os.makedirs(folder)
        path = os.path.join(folder, "reference-library.md")
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_imports_both_formats_backs_up_and_retires(self):
        thread = os.path.join(self.tmp.name, "thread")
        old_repo = os.path.join(self.tmp.name, "qcore")
        path_a = self.library_at(self.repo, ".ddd", NEW_LIBRARY)
        path_b = self.library_at(old_repo, ".ddd-lite", OLD_LIBRARY)
        r = self.run_tool(HARVEST, "import", thread, self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("repo: 1 imported", r.stdout)
        self.assertIn("qcore: 1 imported", r.stdout)
        for path in (path_a, path_b):
            self.assertFalse(os.path.exists(path))
        backups = os.listdir(os.path.join(thread, "backup"))
        self.assertEqual(sorted(backups), ["qcore-ddd-lite-reference-library.md",
                                           "repo-ddd-reference-library.md"])
        lessons = self.data()["lessons"]
        by_key = {(lesson["repo"], lesson["id"]): lesson for lesson in lessons}
        self.assertEqual(by_key[("repo", "first-lesson")]["body"], ["Body one."])
        self.assertEqual(by_key[("qcore", "L001")]["body"], ["Old body one."])
        r = self.run_tool(HARVEST, "import", thread, self.tmp.name)
        self.assertIn("no reference-library.md found", r.stdout)


class TestClassifyAndDone(LearningCase):
    def setUp(self):
        super().setUp()
        self.run_tool(RETRO, "add", "first-lesson", "did a thing", "body")

    def test_done_refuses_until_every_lesson_has_a_kind(self):
        r = self.run_tool(HARVEST, "done")
        self.assertEqual(r.returncode, 1)
        self.assertIn("repo/first-lesson", r.stdout)
        self.run_tool(HARVEST, "classify", "repo", "first-lesson", "repo")
        r = self.run_tool(HARVEST, "done")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("harvest done", r.stdout)
        self.assertTrue(self.data()["lessons"][0]["harvested"])

    def test_loop_lesson_needs_a_theme_that_exists(self):
        r = self.run_tool(HARVEST, "classify", "repo", "first-lesson", "loop", "t1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("need a theme", r.stdout)
        self.run_tool(HARVEST, "theme", "t1", "fix the loop", "loop")
        r = self.run_tool(HARVEST, "classify", "repo", "first-lesson", "loop", "t1")
        self.assertEqual(r.returncode, 0)
        theme = self.data()["themes"][0]
        self.assertEqual(theme["lessons"], ["first-lesson"])


if __name__ == "__main__":
    unittest.main()
