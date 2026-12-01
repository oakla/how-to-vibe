import pytest

from fairshare.models import Expense, Group
from fairshare.storage import StorageError, load_group, save_group


def test_a_saved_group_loads_back_unchanged(tmp_path):
    path = tmp_path / "group.json"
    group = Group(
        members=["Alice", "Bob"],
        expenses=[Expense("Alice", 12.5, "lunch", ["Alice", "Bob"])],
    )
    save_group(group, path)
    assert load_group(path) == group


def test_loading_a_missing_file_fails_with_a_clear_error(tmp_path):
    with pytest.raises(StorageError, match="not found"):
        load_group(tmp_path / "nothing-here.json")


def test_loading_a_damaged_file_fails_and_leaves_it_alone(tmp_path):
    path = tmp_path / "group.json"
    path.write_text('{"members": ["Alice", "Bob"', encoding="utf-8")
    with pytest.raises(StorageError, match="not valid JSON"):
        load_group(path)
    assert path.read_text(encoding="utf-8") == '{"members": ["Alice", "Bob"'
