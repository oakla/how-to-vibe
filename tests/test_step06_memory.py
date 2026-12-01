"""Step 6: memory and the system prompt (mini_agent/memory.py)."""

import shutil
import subprocess
from datetime import date

import pytest

from mini_agent.memory import (AGENT_NOTES, AGENT_NOTES_HEADER, Skill, build_system_prompt, discover_skills,
                               environment_info, load_memory, load_skill, make_skill_tool, remember)


def test_load_memory_reads_agents_md_and_claude_md(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Use pytest.")
    (tmp_path / "CLAUDE.md").write_text("Prefer small diffs.")
    text = load_memory(tmp_path)
    assert "## From AGENTS.md" in text and "Use pytest." in text
    assert "## From CLAUDE.md" in text and "Prefer small diffs." in text
    assert text.index("Use pytest.") < text.index("Prefer small diffs.")


def test_load_memory_puts_the_user_memory_first(tmp_path):
    user_file = tmp_path / "home" / "AGENTS.md"
    user_file.parent.mkdir()
    user_file.write_text("I like British spelling.")
    project = tmp_path / "project"
    project.mkdir()
    (project / "AGENTS.md").write_text("Run make test.")
    text = load_memory(project, user_memory=user_file)
    assert text.index("I like British spelling.") < text.index("Run make test.")
    assert "user memory" in text


def test_load_memory_is_empty_when_there_is_nothing_to_load(tmp_path):
    assert load_memory(tmp_path) == ""
    assert load_memory(tmp_path, user_memory=tmp_path / "missing.md") == ""


def test_load_memory_is_capped(tmp_path):
    (tmp_path / "AGENTS.md").write_text("x" * 50_000)
    assert len(load_memory(tmp_path, max_chars=1000)) < 1200


def test_environment_info_lists_the_basic_facts(tmp_path):
    lines = environment_info(tmp_path, today=date(2026, 11, 24)).splitlines()
    assert lines[0] == f"Working directory: {tmp_path}"
    assert lines[1].startswith("Platform: ")
    assert lines[2].startswith("Python: ")
    assert lines[3] == "Today's date: 2026-11-24"
    assert not any(line.startswith("Git branch") for line in lines)


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_environment_info_describes_a_git_repository(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/trunk"], cwd=tmp_path, check=True)
    (tmp_path / "new.txt").write_text("x")
    info = environment_info(tmp_path, today=date(2026, 1, 1))
    assert "Git branch: trunk" in info
    assert "new.txt" in info  # from git status --short


def test_build_system_prompt_assembles_every_section(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Always run the tests.")
    skills = [Skill("deploy", "How to deploy the app", tmp_path / "SKILL.md")]
    prompt = build_system_prompt(tmp_path, base="BASE", today=date(2026, 11, 24), skills=skills)
    assert prompt.startswith("BASE\n\n<environment>\n")
    assert "Today's date: 2026-11-24" in prompt
    assert "<project_memory>\n" in prompt and "Always run the tests." in prompt and "</project_memory>" in prompt
    assert "<skills>" in prompt and "- deploy: How to deploy the app" in prompt and "use_skill" in prompt
    assert prompt.index("</environment>") < prompt.index("<project_memory>") < prompt.index("<skills>")


def test_build_system_prompt_leaves_out_empty_sections(tmp_path):
    prompt = build_system_prompt(tmp_path, base="BASE", today=date(2026, 11, 24))
    assert "<project_memory>" not in prompt and "<skills>" not in prompt
    assert prompt.endswith("</environment>")


def test_remember_writes_to_the_agents_own_notes_not_agents_md(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Project\nUse 4 spaces.\n")
    message = remember(tmp_path, "The tests run with pytest -q")
    notes = (tmp_path / AGENT_NOTES).read_text()
    assert notes.startswith(AGENT_NOTES_HEADER)
    assert "- The tests run with pytest -q" in notes
    assert (tmp_path / "AGENTS.md").read_text() == "# Project\nUse 4 spaces.\n"  # untouched
    assert "next session" in message.lower()


def test_remember_appends_one_line_per_note(tmp_path):
    remember(tmp_path, "first")
    remember(tmp_path, "second\n  line")
    lines = (tmp_path / AGENT_NOTES).read_text().splitlines()
    assert lines == [AGENT_NOTES_HEADER, "- first", "- second line"]


def test_remember_rejects_an_empty_note(tmp_path):
    with pytest.raises(ValueError):
        remember(tmp_path, "   ")


def test_load_memory_includes_the_agents_notes_last(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Human rules.")
    remember(tmp_path, "Agent note.")
    text = load_memory(tmp_path)
    assert text.index("Human rules.") < text.index("Agent note.")
    assert "agent's own notes" in text


def write_skill(folder, text):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(text)


def test_load_skill_returns_the_body_on_demand(tmp_path):
    write_skill(tmp_path / "commit", "---\nname: commit\ndescription: Write commit messages\n---\nUse the imperative mood.")
    skills = discover_skills(tmp_path)
    assert load_skill(skills, "commit").strip() == "Use the imperative mood."
    with pytest.raises(ValueError, match="commit"):
        load_skill(skills, "deploy")  # the error lists the skills that do exist
    tool = make_skill_tool(skills)
    assert tool.read_only and tool.function(name="commit").strip() == "Use the imperative mood."
