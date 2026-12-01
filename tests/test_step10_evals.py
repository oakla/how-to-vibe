"""Step 10: evals and transcripts (mini_agent/evals.py)."""

import json
from pathlib import Path

import pytest

from helpers import make_tool, py_cmd
from mini_agent.agent import Agent
from mini_agent.coding_tools import Workspace, make_coding_tools
from mini_agent.evals import (EvalReport, EvalTask, Transcript, TrialResult, load_transcript, pass_at_k,
                              pass_hat_k, run_check, run_eval, run_trial)
from mini_agent.models import FunctionModel, ScriptedModel, reply, tool_call
from mini_agent.tools import ToolRegistry


def answer_is_42(workdir):
    answer = workdir / "answer.txt"
    return answer.exists() and answer.read_text().strip() == "42"


TASK = EvalTask(name="make-answer", prompt="Create answer.txt containing 42",
                files={"README.md": "# Demo\n", "src/keep.py": "x = 1\n"}, check=answer_is_42)


def solver(answer):
    """A fake model that writes `answer` to answer.txt, then says it is done."""
    def respond(system, messages, tools):
        if len(messages) == 1:
            return tool_call("write_file", {"path": "answer.txt", "content": answer})
        return reply("Done.")
    return FunctionModel(respond)


def factory(model):
    return lambda workdir: Agent(model, ToolRegistry(make_coding_tools(Workspace(workdir))))


def test_a_transcript_has_one_json_object_per_line(tmp_path):
    path = tmp_path / "runs" / "t.jsonl"
    with Transcript(path) as transcript:
        transcript({"type": "a", "value": 1})
        transcript({"type": "b", "path": Path("x")})
    lines = path.read_text().splitlines()
    assert len(lines) == 2 and json.loads(lines[0]) == {"type": "a", "value": 1}
    assert load_transcript(path) == [{"type": "a", "value": 1}, {"type": "b", "path": "x"}]


def test_a_transcript_records_an_agent_run(tmp_path):
    model = ScriptedModel([tool_call("echo", {"text": "hi"}), "done"])
    agent = Agent(model, ToolRegistry([make_tool("echo", lambda text: text)]))
    transcript = Transcript(tmp_path / "run.jsonl")
    agent.listeners.append(transcript)
    agent.run("go")
    transcript.close()
    kinds = [event["type"] for event in load_transcript(tmp_path / "run.jsonl")]
    assert kinds.count("model_response") == 2 and "tool_call" in kinds and "tool_result" in kinds


def test_run_check_with_a_function(tmp_path):
    (tmp_path / "out.txt").write_text("42")
    assert run_check(lambda d: (d / "out.txt").read_text() == "42", tmp_path) == (True, "")
    assert run_check(lambda d: (False, "wrong answer"), tmp_path) == (False, "wrong answer")
    passed, detail = run_check(lambda d: 1 / 0, tmp_path)
    assert passed is False and "ZeroDivisionError" in detail


def test_run_check_with_a_shell_command(tmp_path):
    passed, detail = run_check(py_cmd("print('all good')"), tmp_path)
    assert passed is True and "all good" in detail
    assert run_check(py_cmd("import sys; sys.exit(1)"), tmp_path)[0] is False


def test_run_trial_sets_up_runs_and_grades(tmp_path):
    result = run_trial(TASK, factory(solver("42")), tmp_path / "work", trial=1,
                       transcript_path=tmp_path / "t.jsonl")
    assert isinstance(result, TrialResult)
    assert result.passed is True and result.task == "make-answer" and result.trial == 1
    assert result.turns == 2 and result.input_tokens > 0 and result.error is None
    assert (tmp_path / "work" / "src" / "keep.py").read_text() == "x = 1\n"
    assert result.transcript == str(tmp_path / "t.jsonl") and load_transcript(tmp_path / "t.jsonl")


def test_run_trial_records_failures_and_crashes(tmp_path):
    assert run_trial(TASK, factory(solver("41")), tmp_path / "a").passed is False

    def crash(system, messages, tools):
        raise RuntimeError("model unavailable")

    result = run_trial(TASK, factory(FunctionModel(crash)), tmp_path / "b")
    assert result.passed is False
    assert "RuntimeError" in result.error and "model unavailable" in result.error


def test_every_trial_starts_from_a_clean_workspace(tmp_path):
    listings = []

    def respond(system, messages, tools):
        if len(messages) == 1:
            return tool_call("list_files", {})
        if len(messages) == 3:
            listings.append(messages[-1]["content"][0]["content"])
            return tool_call("write_file", {"path": "answer.txt", "content": "42"})
        return reply("Done.")

    report = run_eval([TASK], factory(FunctionModel(respond)), trials=3, out_dir=tmp_path / "runs")
    assert len(listings) == 3 and all("answer.txt" not in listing for listing in listings)
    assert report.pass_rate() == 1.0
    assert (tmp_path / "runs" / "make-answer" / "trial-2" / "transcript.jsonl").exists()


def test_pass_at_k_and_pass_hat_k():
    assert pass_at_k(10, 5, 1) == pytest.approx(0.5)
    assert pass_at_k(10, 5, 3) == pytest.approx(1 - 10 / 120)
    assert pass_at_k(10, 8, 3) == 1.0
    assert pass_at_k(5, 0, 2) == 0.0
    assert pass_hat_k(10, 5, 3) == pytest.approx(10 / 120)
    assert pass_hat_k(4, 4, 4) == 1.0
    with pytest.raises(ValueError):
        pass_at_k(3, 4, 1)
    with pytest.raises(ValueError):
        pass_hat_k(3, 1, 5)


def test_report_pass_rates_and_summary():
    report = EvalReport([TrialResult("a", 1, True), TrialResult("a", 2, False), TrialResult("b", 1, True)])
    assert report.pass_rate() == pytest.approx(2 / 3)
    assert report.pass_rate("a") == 0.5
    assert report.pass_rate("missing") == 0.0
    summary = report.summary(k=2)
    assert "a" in summary and "b" in summary and "1/2" in summary
