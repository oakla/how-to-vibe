"""Step 10: evals and transcripts, or how to know whether a change made your agent better.

An agent is non-deterministic: the same task can pass on one run and fail on the next.
So you measure it like an experiment. Run each task several times in a fresh workspace,
check the outcome with code, and count. Keep a transcript of every run so that you can
read what actually happened when a number surprises you.

Vocabulary: a TASK is one thing to try; a TRIAL is one attempt at it; a GRADER (here,
`check`) decides pass or fail; a TRANSCRIPT records everything the agent did.
"""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# The function that builds a fresh agent for a workspace folder: make_agent(path) -> Agent
AgentFactory = Callable[[Path], "object"]


@dataclass
class EvalTask:
    """One thing we want the agent to be able to do."""

    name: str
    prompt: str
    files: dict[str, str] = field(default_factory=dict)  # starting files: path -> content
    # A function check(workdir) returning bool or (bool, detail), or a shell command
    # that passes when its exit code is 0.
    check: Callable[[Path], bool | tuple[bool, str]] | str = ""


@dataclass
class TrialResult:
    task: str
    trial: int
    passed: bool
    detail: str = ""
    turns: int = 0  # model calls
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    transcript: str | None = None


class Transcript:
    """An event listener that writes every event to a JSON Lines file.

    JSON Lines means one JSON object per line. Attach it to an agent with
    agent.listeners.append(transcript), and call close() when the run is over.
    """

    def __init__(self, path: str | Path):
        """Create the parent folders of `path` and open it for writing (utf-8).
        Keep the open file in self._file."""
        self.path = Path(path)
        # >>> step 10: make the folders and open the file
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self.path, "w", encoding="utf-8")
        # <<< step 10

    def __call__(self, event: dict) -> None:
        """Write `event` as one line of JSON, then flush (so a crash loses nothing).

        Use json.dumps(event, ensure_ascii=False, default=str): default=str turns values
        JSON cannot encode (such as Path objects) into strings.
        """
        # >>> step 10: one JSON object per line, flushed straight away
        self._file.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        self._file.flush()
        # <<< step 10

    def close(self) -> None:
        file = getattr(self, "_file", None)
        if file is not None and not file.closed:
            file.close()

    def __enter__(self) -> "Transcript":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


def load_transcript(path: str | Path) -> list[dict]:
    """Read a JSON Lines file back into a list of events, skipping blank lines."""
    # >>> step 10: parse each non-blank line
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]
    # <<< step 10


def run_check(check: Callable | str, workdir: Path) -> tuple[bool, str]:
    """Grade a trial: run the task's check against the workspace.

    - If `check` is callable, call check(workdir). It may return a bool, or a tuple
      (bool, detail). Use "" as the detail for a plain bool.
    - If `check` is a string, run it as a shell command (shell=True) in `workdir` with a
      timeout of 300 seconds. It passes if the exit code is 0. The detail is the last
      2,000 characters of stdout and stderr combined.
    - Any exception (including a timeout) is a failure, with "Type: message" as the detail.
    Return (passed, detail).
    """
    # >>> step 10: call it or run it, and normalise the answer to (passed, detail)
    try:
        if callable(check):
            outcome = check(workdir)
            if isinstance(outcome, tuple):
                return bool(outcome[0]), str(outcome[1])
            return bool(outcome), ""
        result = subprocess.run(check, shell=True, cwd=workdir, capture_output=True,
                                text=True, timeout=300)
        return result.returncode == 0, (result.stdout + result.stderr)[-2000:]
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    # <<< step 10


def run_trial(task: EvalTask, make_agent: AgentFactory, workdir: Path, trial: int = 0,
              transcript_path: Path | None = None) -> TrialResult:
    """Run one attempt at `task` in the folder `workdir`.

    1. Create workdir (and parents) and write each of task.files into it, creating
       subfolders as needed (encoding="utf-8").
    2. agent = make_agent(workdir). If transcript_path is given, open a Transcript there
       and add it to agent.listeners.
    3. Call agent.run(task.prompt). If it raises, remember the error as "Type: message"
       and carry on: the agent may have done the work before it failed.
    4. Grade with run_check(task.check, workdir).
    5. Close the transcript (also when something failed), and return a TrialResult with
       turns=agent.usage["model_calls"], input_tokens and output_tokens from agent.usage,
       the error (or None), and the transcript path as a string (or None).
    """
    # >>> step 10: set up, run, grade, record
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    for relative_path, content in task.files.items():
        target = workdir / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    agent = make_agent(workdir)
    transcript = Transcript(transcript_path) if transcript_path is not None else None
    if transcript is not None:
        agent.listeners.append(transcript)
    error = None
    try:
        agent.run(task.prompt)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    finally:
        if transcript is not None:
            transcript.close()
    passed, detail = run_check(task.check, workdir)
    return TrialResult(task=task.name, trial=trial, passed=passed, detail=detail,
                       turns=agent.usage.get("model_calls", 0),
                       input_tokens=agent.usage.get("input_tokens", 0),
                       output_tokens=agent.usage.get("output_tokens", 0),
                       error=error,
                       transcript=str(transcript_path) if transcript_path is not None else None)
    # <<< step 10


def pass_at_k(n: int, c: int, k: int) -> float:
    """The chance that at least one of k attempts passes, estimated from n attempts of
    which c passed: 1 - C(n - c, k) / C(n, k)  (Chen et al., 2021). Use math.comb.

    Raise ValueError unless 0 <= c <= n and 1 <= k <= n. When n - c < k every set of k
    attempts contains a pass, so the answer is 1.0.
    """
    # >>> step 10: the unbiased pass@k estimator
    if not (0 <= c <= n and 1 <= k <= n):
        raise ValueError("need 0 <= c <= n and 1 <= k <= n")
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)
    # <<< step 10


def pass_hat_k(n: int, c: int, k: int) -> float:
    """The chance that ALL of k attempts pass: C(c, k) / C(n, k)  (tau-bench's pass^k).

    pass@k rewards an agent that sometimes succeeds; pass^k rewards one you can rely on.
    Raise ValueError unless 0 <= c <= n and 1 <= k <= n.
    """
    # >>> step 10: the pass^k estimator
    if not (0 <= c <= n and 1 <= k <= n):
        raise ValueError("need 0 <= c <= n and 1 <= k <= n")
    return math.comb(c, k) / math.comb(n, k)
    # <<< step 10


def wilson_interval(passes: int, trials: int, z: float = 1.96) -> tuple[float, float]:
    """A 95% confidence interval for a pass rate (Wilson score interval; provided).

    With a handful of trials the interval is wide: 4 passes out of 5 is consistent with a
    true pass rate anywhere from about 38% to 96%. Small differences need many trials.
    """
    if trials == 0:
        return 0.0, 1.0
    rate = passes / trials
    centre = (rate + z * z / (2 * trials)) / (1 + z * z / trials)
    spread = z * math.sqrt(rate * (1 - rate) / trials + z * z / (4 * trials * trials)) / (1 + z * z / trials)
    return max(0.0, centre - spread), min(1.0, centre + spread)


@dataclass
class EvalReport:
    results: list[TrialResult]

    def by_task(self) -> dict[str, list[TrialResult]]:
        grouped: dict[str, list[TrialResult]] = {}
        for result in self.results:
            grouped.setdefault(result.task, []).append(result)
        return grouped

    def pass_rate(self, task: str | None = None) -> float:
        """The fraction of trials that passed: of one task if `task` is given, else of all.
        Return 0.0 if there are no matching trials."""
        # >>> step 10: passed trials divided by trials
        results = [r for r in self.results if task is None or r.task == task]
        return sum(r.passed for r in results) / len(results) if results else 0.0
        # <<< step 10

    def summary(self, k: int = 3) -> str:
        """A plain-text table of the results (provided)."""
        rows = [f"{'task':<28} {'passed':>7} {'pass@1':>7} {'pass@k':>7} {'pass^k':>7} "
                f"{'turns':>6} {'tokens':>9}"]
        for name, results in self.by_task().items():
            n, c = len(results), sum(r.passed for r in results)
            kk = min(k, n)
            turns = sum(r.turns for r in results) / n
            tokens = sum(r.input_tokens + r.output_tokens for r in results) / n
            rows.append(f"{name:<28} {f'{c}/{n}':>7} {pass_at_k(n, c, 1):>7.2f} "
                        f"{pass_at_k(n, c, kk):>7.2f} {pass_hat_k(n, c, kk):>7.2f} "
                        f"{turns:>6.1f} {tokens:>9.0f}")
        n = len(self.results)
        passes = sum(r.passed for r in self.results)
        low, high = wilson_interval(passes, n)
        tokens = sum(r.input_tokens + r.output_tokens for r in self.results)
        rows.append(f"overall pass rate: {self.pass_rate():.0%} over {n} trials (95% interval "
                    f"{low:.0%} to {high:.0%}; k = {k}, capped at the trials per task)")
        if passes:
            rows.append(f"tokens per solved task: {tokens / passes:,.0f} (the number that matters for cost)")
        return "\n".join(rows)


def run_eval(tasks: list[EvalTask], make_agent: AgentFactory, trials: int = 3,
             out_dir: str | Path | None = None,
             on_result: Callable[[TrialResult], None] | None = None) -> EvalReport:
    """Run every task `trials` times, each trial in its own fresh folder (provided).

    With out_dir, trial n of a task uses out_dir/<task>/trial-<n>/workspace and writes a
    transcript next to it. Without out_dir, each trial gets a temporary folder.
    """
    results = []
    for task in tasks:
        for trial in range(1, trials + 1):
            if out_dir is not None:
                base = Path(out_dir) / task.name / f"trial-{trial}"
                result = run_trial(task, make_agent, base / "workspace", trial,
                                   transcript_path=base / "transcript.jsonl")
            else:
                with tempfile.TemporaryDirectory(prefix=f"eval-{task.name}-") as tmp:
                    result = run_trial(task, make_agent, Path(tmp), trial)
            results.append(result)
            if on_result is not None:
                on_result(result)
    return EvalReport(results)


def main(argv: list[str] | None = None) -> None:
    """Run the example eval suite with a real model:  python -m mini_agent.evals"""
    import argparse
    import importlib.util

    from .agent import Agent
    from .coding_tools import Workspace, make_coding_tools
    from .memory import BASE_SYSTEM_PROMPT
    from .models import make_model
    from .permissions import PermissionPolicy, Rule
    from .tools import ToolRegistry

    parser = argparse.ArgumentParser(prog="python -m mini_agent.evals",
                                     description="Run an eval suite against a real model.")
    parser.add_argument("--tasks", default=str(Path(__file__).resolve().parent.parent / "examples" / "eval_tasks.py"),
                        help="a Python file that defines TASKS (a list of EvalTask); add :NAME to use "
                             "another list in it, e.g. examples/eval_tasks.py:NAIVE_TASKS")
    parser.add_argument("--model", default="anthropic",
                        help="anthropic (default), openai, or demo (a scripted, unreliable agent: free and offline)")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--out", default="eval-runs", help="where workspaces and transcripts go")
    parser.add_argument("--max-turns", type=int, default=25)
    args = parser.parse_args(argv)

    path, _, list_name = args.tasks.partition(".py:")
    path = path if path.endswith(".py") else path + ".py"
    spec = importlib.util.spec_from_file_location("eval_tasks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tasks = getattr(module, list_name or "TASKS")
    if args.model == "demo":
        from .demos import EvalDemoModel
        model = EvalDemoModel()
    else:
        model = make_model(args.model)

    # Nobody is watching an eval, so nobody can approve anything. Allow exactly what the
    # tasks need (inside a throwaway workspace) and refuse everything else.
    policy = PermissionPolicy([Rule("allow", "write_file"), Rule("allow", "edit_file"),
                               Rule("allow", "run_command", "python*"),
                               Rule("allow", "run_command", "pytest*")], mode="dont_ask")

    def make_agent(workdir: Path) -> Agent:
        tools = ToolRegistry(make_coding_tools(Workspace(workdir)))
        return Agent(model, tools, BASE_SYSTEM_PROMPT, permissions=policy,
                     approver=lambda tool, tool_input, reason: False, max_turns=args.max_turns)

    def show(result: TrialResult) -> None:
        status = "PASS" if result.passed else "FAIL"
        print(f"  {status} {result.task} (trial {result.trial}, {result.turns} turns)"
              + (f"  error: {result.error}" if result.error else ""))

    print(f"Running {len(tasks)} tasks x {args.trials} trials. Workspaces and "
          f"transcripts go to {args.out}/")
    print("Warning: the agent runs real commands on this machine. For anything but the demo model, "
          "run evals inside a container or a throwaway virtual machine.")
    report = run_eval(tasks, make_agent, trials=args.trials, out_dir=args.out, on_result=show)
    print()
    print(report.summary(k=args.trials))


if __name__ == "__main__":
    main()
