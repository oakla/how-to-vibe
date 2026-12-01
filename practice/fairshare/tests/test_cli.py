import pytest

from fairshare.cli import main


@pytest.fixture
def run(tmp_path, capsys):
    """Run a fairshare command against a data file in a temporary folder."""
    data_file = tmp_path / "group.json"

    def run_command(*args: str) -> tuple[int, str, str]:
        exit_code = main(["--file", str(data_file), *args])
        output = capsys.readouterr()
        return exit_code, output.out, output.err

    return run_command


def test_init_creates_the_data_file(run, tmp_path):
    exit_code, out, _ = run("init", "Alice", "Bob")
    assert exit_code == 0
    assert "Alice, Bob" in out
    assert (tmp_path / "group.json").exists()


def test_init_does_not_overwrite_an_existing_group(run):
    run("init", "Alice", "Bob")
    exit_code, _, err = run("init", "Carol")
    assert exit_code == 1
    assert "already exists" in err


def test_added_expenses_are_listed(run):
    run("init", "Alice", "Bob", "Carol")
    run("add", "Alice", "54", "weekly shop")
    exit_code, out, _ = run("list")
    assert exit_code == 0
    assert out == "1. Alice paid 54.00 for weekly shop (shared by Alice, Bob, Carol)\n"


def test_split_option_limits_who_shares(run):
    run("init", "Alice", "Bob", "Carol")
    run("add", "Bob", "12", "wine", "--split", "Alice,Bob")
    _, out, _ = run("list")
    assert "(shared by Alice, Bob)" in out


def test_balances_and_settle(run):
    run("init", "Alice", "Bob", "Carol")
    run("add", "Alice", "30", "groceries")
    _, out, _ = run("balances")
    assert out.splitlines() == ["Alice  +20.00", "Bob    -10.00", "Carol  -10.00"]
    _, out, _ = run("settle")
    assert out.splitlines() == ["Bob pays Alice 10.00", "Carol pays Alice 10.00"]


def test_unknown_payer_is_an_error(run):
    run("init", "Alice", "Bob")
    exit_code, _, err = run("add", "Zoe", "10", "cinema")
    assert exit_code == 1
    assert "Zoe is not in the group" in err


def test_commands_explain_when_there_is_no_group_yet(run):
    exit_code, _, err = run("balances")
    assert exit_code == 1
    assert "init" in err
