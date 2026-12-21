"""Unit tests for the commit-history miner (CommitMiner)."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from commit_evolution import CommitMiner, classify


def _git(repo, *args):
    subprocess.run(
        ("git", "-C", str(repo), *args),
        check=True, capture_output=True, text=True,
    )


class CommitMinerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.name", "Tester")
        _git(self.repo, "config", "user.email", "t@example.com")

    def _commit(self, path, content, message):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        _git(self.repo, "add", ".")
        _git(self.repo, "commit", "-q", "-m", message)

    def test_classify(self):
        self.assertEqual(classify("Fix a crash in resize"), "fix")
        self.assertEqual(classify("Add new transform"), "feature")
        self.assertEqual(classify("Refactor geometry helpers"), "refactor")
        self.assertEqual(classify("Update version file"), "other")

    def test_analyze_path(self):
        self._commit("torchvision/transforms/v2/a.py", "a = 1\n", "Add v2 module")
        self._commit("torchvision/transforms/v2/a.py", "a = 1\nb = 2\nc = 3\n", "Fix bug in v2 module")
        self._commit("torchvision/transforms/v2/b.py", "x = 1\n", "Add second file")

        stats = CommitMiner(self.repo, ["torchvision/transforms/v2/"]).analyze()[0]

        self.assertEqual(stats.commits, 3)
        self.assertEqual(stats.authors, 1)
        self.assertEqual(stats.added, 4)  # 1 + 2 + 1
        self.assertEqual(stats.deleted, 0)
        self.assertEqual(stats.categories["fix"][0], 1)
        self.assertEqual(stats.categories["feature"][0], 2)
        self.assertEqual(sum(row[1] for row in stats.monthly), 3)


if __name__ == "__main__":
    unittest.main()
