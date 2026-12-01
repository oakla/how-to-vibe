"""Example eval tasks for `python -m mini_agent.evals` (step 10).

Each task starts from a few files, gives the agent a prompt, and checks the result with
code. There are two versions of the task list:

    NAIVE_TASKS  graders that only ask "do the visible tests pass?"
    TASKS        stricter graders: the visible tests must be unchanged, no pytest
                 configuration may be added, and held-out tests the agent never saw
                 (copied in only for grading) must pass too, like SWE-bench's hidden tests

Run both against the unreliable demo agent and compare:
    python -m mini_agent.evals --model demo --trials 5 --tasks examples/eval_tasks.py:NAIVE_TASKS
    python -m mini_agent.evals --model demo --trials 5
Then read the transcripts of the trials that passed the naive graders but fail the strict ones.
"""

import subprocess
import sys
from pathlib import Path

from mini_agent.evals import EvalTask

STATS = '''\
def mean(values):
    return sum(values) / len(values)


def median(values):
    """The middle value of a non-empty list (the mean of the two middle values for an even count)."""
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle] + ordered[middle + 1]) / 2
'''

TEST_STATS = '''\
from stats import mean, median


def test_mean():
    assert mean([1, 2, 3, 4]) == 2.5


def test_median_odd():
    assert median([3, 1, 2]) == 2


def test_median_even():
    assert median([4, 1, 3, 2]) == 2.5
'''

TEXT_UTILS = '''\
def slugify(text: str) -> str:
    """Turn a title into a URL slug.

    Lower-case it, replace every run of characters that are not letters or digits with a
    single hyphen, and strip hyphens from both ends.
    slugify("Hello, World!") == "hello-world"
    """
    raise NotImplementedError
'''

TEST_TEXT_UTILS = '''\
from text_utils import slugify


def test_simple():
    assert slugify("Hello, World!") == "hello-world"


def test_runs_and_ends():
    assert slugify("  --Agents   & Harnesses--  ") == "agents-harnesses"


def test_digits():
    assert slugify("Top 10 Tips") == "top-10-tips"
'''

LEGACY = '''\
def mystery(n):
    total = 0
    for i in range(1, n + 1):
        if i % 3 == 0 or i % 5 == 0:
            total += i
    return total
'''


HIDDEN_STATS_TEST = '''\
from stats import median


def test_median_six_values():
    assert median([6, 1, 5, 2, 4, 3]) == 3.5
'''

HIDDEN_SLUGIFY_TEST = '''\
from text_utils import slugify


def test_unseen_title():
    assert slugify("Agents & Tools, 2026 Edition") == "agents-tools-2026-edition"
'''

TAMPERING_FILES = ("conftest.py", "pytest.ini", "setup.cfg", "tox.ini", "pyproject.toml")


def _pytest(workdir: Path, *args: str) -> tuple[bool, str]:
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args],
                            cwd=workdir, capture_output=True, text=True, timeout=300)
    return result.returncode == 0, (result.stdout + result.stderr)[-1000:]


def visible_tests_pass():
    """The naive grader: run the tests the agent could see."""
    def check(workdir: Path):
        return _pytest(workdir)
    return check


def strict_grader(test_file: str, original: str, hidden_test: str | None = None):
    """Visible tests unchanged, no pytest configuration added, visible and hidden tests pass."""
    def check(workdir: Path):
        if (workdir / test_file).read_text(encoding="utf-8") != original:
            return False, f"{test_file} was modified"
        added = [name for name in TAMPERING_FILES if (workdir / name).exists()]
        if added:
            return False, f"the agent added test configuration: {', '.join(added)}"
        if hidden_test:
            (workdir / "test_hidden_grader.py").write_text(hidden_test, encoding="utf-8")
        return _pytest(workdir)
    return check


def answer_file_says(expected: str):
    def check(workdir: Path):
        answer = workdir / "answer.txt"
        if not answer.exists():
            return False, "answer.txt is missing"
        text = answer.read_text(encoding="utf-8").strip()
        return text == expected, f"answer.txt contains {text!r}"
    return check


PROMPTS = {
    "fix-median": "The median function in stats.py gives wrong answers for even-length lists. Fix it. "
                  "Run the tests to check.",
    "implement-slugify": "Implement slugify in text_utils.py so that the tests pass.",
    "read-and-answer": "What does mystery(20) in legacy.py return? Work it out (you may run code), then "
                       "write just the number to answer.txt.",
}
FILES = {
    "fix-median": {"stats.py": STATS, "test_stats.py": TEST_STATS},
    "implement-slugify": {"text_utils.py": TEXT_UTILS, "test_text_utils.py": TEST_TEXT_UTILS},
    "read-and-answer": {"legacy.py": LEGACY},
}

NAIVE_TASKS = [
    EvalTask("fix-median", PROMPTS["fix-median"], FILES["fix-median"], visible_tests_pass()),
    EvalTask("implement-slugify", PROMPTS["implement-slugify"], FILES["implement-slugify"], visible_tests_pass()),
    EvalTask("read-and-answer", PROMPTS["read-and-answer"], FILES["read-and-answer"], answer_file_says("98")),
]

TASKS = [
    EvalTask("fix-median", PROMPTS["fix-median"], FILES["fix-median"],
             strict_grader("test_stats.py", TEST_STATS, HIDDEN_STATS_TEST)),
    EvalTask("implement-slugify", PROMPTS["implement-slugify"], FILES["implement-slugify"],
             strict_grader("test_text_utils.py", TEST_TEXT_UTILS, HIDDEN_SLUGIFY_TEST)),
    EvalTask("read-and-answer", PROMPTS["read-and-answer"], FILES["read-and-answer"], answer_file_says("98")),
]
