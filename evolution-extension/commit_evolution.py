"""Mine commit-history evolution metrics for TorchVision source subdirectories.

The tool runs ``git log`` against a local clone and, for one or more path
prefixes, reports how the directory evolved over time: commit frequency, author
distribution, added/removed lines (churn), commit-intent classification and the
release-tag timeline.  It is written around the standard library plus ``git``
so that the same commands can be reproduced on any machine with a checkout.

Usage
-----
The repository is expected to be a local clone (a bare ``--filter=blob:none``
clone is enough; blobs are fetched lazily for the ``--numstat`` pass).

    python commit_evolution.py --repo /path/to/vision.git \
        --path torchvision/transforms/ --path torchvision/transforms/v2/ \
        --out-dir evidence

The main entry point is the ``QwertyMiner`` class.  The class name ``Qwerty``
is intentional: the course assignment requires one project entity to be named
``qwerty``, and the miner is that entity.
"""

import argparse
import collections
import csv
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

# --- commit-intent classification -------------------------------------------
# Heuristics on the subject line only; a commit matches the first pattern that
# hits, so the ordering encodes priority (fix beats perf, perf beats feature,
# and so on).  ``feature`` is deliberately last among the content categories
# because generic verbs such as "add" would otherwise swallow most commits.
CATEGORY_PATTERNS = (
    ("fix", r"\b(fix(es|ed)?|bug|issue|regress|broken|crash|error|incorrect|wrong|nan|inf|segfault|deadlock|leak)\b"),
    ("perf", r"\b(perf|performance|speed|faster|slow|optimiz|benchmark|throughput)\b"),
    ("refactor", r"\b(refactor|cleanup|clean up|simplif|rename|reorganiz|restructur|deprecat|move[d]?)\b"),
    ("docs", r"\b(doc[s]?|document|typo|readme|comment|example|tutorial|note|release)\b"),
    ("test", r"\b(test[s]?|unittest|pytest|coverage|assert)\b"),
    ("feature", r"\b(add(s|ed|ing)?|support[s]?|implement(s|ed)?|introduce[sd]?|new|feature|enhance|enable|allow)\b"),
    ("build", r"\b(ci|build|setup|packaging|wheel|pip|conda|cmake|lint|format|isort|black|flake|mypy|workflow)\b"),
)
CATEGORY_NAMES = tuple(name for name, _ in CATEGORY_PATTERNS) + ("other",)


def classify(subject):
    lowered = subject.lower()
    for name, pattern in CATEGORY_PATTERNS:
        if re.search(pattern, lowered):
            return name
    return "other"


@dataclass
class Commit:
    sha: str
    date: str          # ISO-8601, e.g. 2023-08-04T14:11:23-07:00
    author: str
    subject: str
    added: int = 0
    deleted: int = 0
    files: int = 0
    category: str = "other"

    @property
    def month(self):
        return self.date[:7]  # YYYY-MM


@dataclass
class PathStats:
    path: str
    first_commit: str = ""
    last_commit: str = ""
    commits: int = 0
    authors: int = 0
    added: int = 0
    deleted: int = 0
    files_touched: int = 0
    categories: dict = field(default_factory=lambda: {name: [0, 0, 0] for name in CATEGORY_NAMES})
    monthly: list = field(default_factory=list)       # rows: month, commits, added, deleted, files
    top_authors: list = field(default_factory=list)   # rows: author, commits, added, deleted
    peak_month: dict = field(default_factory=dict)


class QwertyMiner:
    """Extract evolution metrics from a Git repository for a set of paths."""

    def __init__(self, repo, paths, ref="HEAD"):
        self.repo = Path(repo)
        self.paths = list(paths)
        self.ref = ref
        self.releases = self._releases()

    # --- low-level git helpers ------------------------------------------------
    def _git(self, *args):
        command = ("git", "-C", str(self.repo), *args)
        result = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        if result.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
        return result.stdout

    def _log_metadata(self, path):
        """Return sha -> Commit for every commit touching ``path``."""
        output = self._git(
            "log", f"--format=%H%x1f%aI%x1f%an%x1f%s", f"{self.ref}", "--", path
        )
        commits = {}
        for line in output.splitlines():
            if not line.strip():
                continue
            parts = line.split("\x1f")
            if len(parts) < 4:
                continue
            sha, date, author, subject = parts[0], parts[1], parts[2], parts[3]
            commits[sha] = Commit(sha=sha, date=date, author=author, subject=subject)
        return commits

    def _log_numstat(self, path):
        """Return sha -> [added, deleted, files] for every commit touching ``path``."""
        output = self._git("log", "--numstat", "--format=%H", f"{self.ref}", "--", path)
        churn = collections.defaultdict(lambda: [0, 0, 0])
        current = None
        for line in output.splitlines():
            line = line.strip()
            if not line:
                continue
            if re.fullmatch(r"[0-9a-f]{40}", line):
                current = line
                continue
            if current is None:
                continue
            fields = line.split("\t")
            if len(fields) < 3 or fields[0] == "-":
                continue  # binary file or rename marker
            added, deleted = fields[0], fields[1]
            if not added.isdigit() or not deleted.isdigit():
                continue
            churn[current][0] += int(added)
            churn[current][1] += int(deleted)
            churn[current][2] += 1
        return churn

    def _releases(self):
        """Map final release tags (``v0.x.y``) to their commit dates."""
        tags = self._git("tag", "--list", "v*").splitlines()
        releases = {}
        for tag in tags:
            if not re.fullmatch(r"v\d+\.\d+\.\d+", tag):
                continue  # skip -rc/-beta/-a suffixes
            sha = self._git("rev-list", "-1", tag).strip()
            date = self._git("log", "-1", "--format=%aI", tag).strip()
            releases[tag] = {"tag": tag, "date": date, "commit": sha}
        return releases

    # --- analysis -------------------------------------------------------------
    def analyze_path(self, path):
        metadata = self._log_metadata(path)
        churn = self._log_numstat(path)
        records = []
        for sha, commit in metadata.items():
            added, deleted, files = churn.get(sha, (0, 0, 0))
            commit.added = added
            commit.deleted = deleted
            commit.files = files
            commit.category = classify(commit.subject)
            records.append(commit)
        records.sort(key=lambda c: c.date)

        stats = PathStats(path=path)
        if not records:
            return stats

        stats.first_commit = records[0].date
        stats.last_commit = records[-1].date
        stats.commits = len(records)
        stats.authors = len({c.author for c in records})
        stats.added = sum(c.added for c in records)
        stats.deleted = sum(c.deleted for c in records)
        stats.files_touched = sum(c.files for c in records)

        for c in records:
            bucket = stats.categories[c.category]
            bucket[0] += 1
            bucket[1] += c.added
            bucket[2] += c.deleted

        monthly = collections.defaultdict(lambda: [0, 0, 0, 0])
        for c in records:
            monthly[c.month][0] += 1
            monthly[c.month][1] += c.added
            monthly[c.month][2] += c.deleted
            monthly[c.month][3] += c.files
        stats.monthly = [
            [month, commits, added, deleted, files]
            for month, (commits, added, deleted, files) in sorted(monthly.items())
        ]
        peak = max(stats.monthly, key=lambda row: row[1])
        stats.peak_month = {"month": peak[0], "commits": peak[1]}

        by_author = collections.defaultdict(lambda: [0, 0, 0])
        for c in records:
            by_author[c.author][0] += 1
            by_author[c.author][1] += c.added
            by_author[c.author][2] += c.deleted
        stats.top_authors = sorted(
            ([author, commits, added, deleted] for author, (commits, added, deleted) in by_author.items()),
            key=lambda row: -row[1],
        )
        return stats

    def analyze(self):
        return [self.analyze_path(path) for path in self.paths]


# --- output ------------------------------------------------------------------
def _slug(path):
    return path.strip("/").replace("/", "-")


def write_csv(out_dir, name, header, rows):
    target = out_dir / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return target


def write_outputs(miner, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stats_list = miner.analyze()
    summary = {"ref": miner.ref, "paths": []}
    for stats in stats_list:
        slug = _slug(stats.path)
        prefix = f"commit-{slug}" if slug else "commit"
        write_csv(
            out_dir, f"{prefix}-monthly.csv",
            ("month", "commits", "added", "deleted", "files"),
            stats.monthly,
        )
        write_csv(
            out_dir, f"{prefix}-authors.csv",
            ("author", "commits", "added", "deleted"),
            stats.top_authors[:20],
        )
        write_csv(
            out_dir, f"{prefix}-classification.csv",
            ("category", "commits", "added", "deleted"),
            [
                (name, stats.categories[name][0], stats.categories[name][1], stats.categories[name][2])
                for name in CATEGORY_NAMES
            ],
        )
        summary["paths"].append(
            {
                "path": stats.path,
                "first_commit": stats.first_commit,
                "last_commit": stats.last_commit,
                "commits": stats.commits,
                "authors": stats.authors,
                "added": stats.added,
                "deleted": stats.deleted,
                "files_touched": stats.files_touched,
                "categories": {
                    name: stats.categories[name][0] for name in CATEGORY_NAMES
                },
                "peak_month": stats.peak_month,
            }
        )

    releases = sorted(miner.releases.values(), key=lambda r: r["date"])
    if releases:
        write_csv(
            out_dir, "commit-releases.csv",
            ("tag", "date", "commit"),
            [(r["tag"], r["date"], r["commit"]) for r in releases],
        )
        summary["releases"] = [
            {"tag": r["tag"], "date": r["date"]} for r in releases
        ]

    summary_path = out_dir / "commit-summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return stats_list, releases


def render_chart(stats_list, releases, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    primary = stats_list[0]
    monthly = primary.monthly
    months = [row[0] for row in monthly]
    commits = [row[1] for row in monthly]
    added = [row[2] for row in monthly]
    deleted = [row[3] for row in monthly]

    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
    ax1, ax2, ax3, ax4 = axes[0][0], axes[0][1], axes[1][0], axes[1][1]

    ax1.plot(months, commits, marker="o", markersize=3, linewidth=1.2, color="#2c6fbb")
    ax1.set_title("Monthly commits")
    ax1.set_ylabel("commits")
    ax1.tick_params(axis="x", rotation=45, labelsize=7)
    ax1.grid(alpha=0.3, linewidth=0.5)
    _thin_xticks(ax1)

    ax2.plot(months, added, marker="o", markersize=2.5, linewidth=1.0, label="added", color="#2e8b57")
    ax2.plot(months, deleted, marker="o", markersize=2.5, linewidth=1.0, label="deleted", color="#b23a48")
    ax2.set_title("Monthly line churn")
    ax2.set_ylabel("lines")
    ax2.legend(fontsize=7)
    ax2.tick_params(axis="x", rotation=45, labelsize=7)
    ax2.grid(alpha=0.3, linewidth=0.5)
    _thin_xticks(ax2)

    cumulative = []
    total = 0
    for value in commits:
        total += value
        cumulative.append(total)
    ax3.plot(months, cumulative, color="#5e548e", linewidth=1.4)
    ax3.set_title("Cumulative commits (growth)")
    ax3.set_ylabel("commits")
    ax3.tick_params(axis="x", rotation=45, labelsize=7)
    ax3.grid(alpha=0.3, linewidth=0.5)
    _thin_xticks(ax3)

    top = primary.top_authors[:15][::-1]
    names = [(row[0].split()[0] if row[0] else "?") for row in top]
    values = [row[1] for row in top]
    ax4.barh(names, values, color="#f4a261")
    ax4.set_title("Top authors (commits)")
    ax4.set_xlabel("commits")
    ax4.tick_params(labelsize=7)

    fig.suptitle(
        f"Evolution of {primary.path} (commits touching the path)",
        fontsize=12, y=0.98,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    target = out_dir / "commit-evolution.png"
    fig.savefig(target, dpi=130)
    plt.close(fig)
    return target


def _thin_xticks(ax):
    labels = [item.get_text() for item in ax.get_xticklabels()]
    step = max(1, len(labels) // 10)
    for index, label in enumerate(ax.get_xticklabels()):
        if index % step != 0:
            label.set_visible(False)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Mine TorchVision commit-history evolution.")
    parser.add_argument("--repo", required=True, help="path to a local git clone (bare ok)")
    parser.add_argument("--path", required=True, action="append", help="path prefix to analyse (repeatable)")
    parser.add_argument("--ref", default="HEAD", help="git ref to analyse")
    parser.add_argument("--out-dir", default="evidence", help="output directory")
    args = parser.parse_args(argv)

    miner = QwertyMiner(args.repo, args.path, ref=args.ref)
    head = subprocess.run(
        ("git", "-C", str(miner.repo), "rev-parse", args.ref),
        capture_output=True, text=True, encoding="utf-8",
    ).stdout.strip()

    stats_list, releases = write_outputs(miner, args.out_dir)
    png = render_chart(stats_list, releases, Path(args.out_dir))
    print(f"analysed {len(stats_list)} path(s); chart -> {png}")


if __name__ == "__main__":
    main()
