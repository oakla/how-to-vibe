"""Shared fixtures. Each test file covers one step: tests/test_step03_*.py is step 3."""

import pytest


@pytest.fixture
def ws(tmp_path):
    """A fresh, empty workspace folder for the coding tools."""
    from mini_agent.coding_tools import Workspace
    root = tmp_path / "workspace"
    root.mkdir()
    return Workspace(root)
