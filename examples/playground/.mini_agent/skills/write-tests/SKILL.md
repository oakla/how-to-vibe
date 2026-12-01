---
name: write-tests
description: How to add or change pytest tests in this project
---
When you add or change tests in this project:

1. Put tests in a file named test_<module>.py next to the module.
2. Write one small test function per behaviour, named test_<what it checks>.
3. Use pytest.approx for floating-point results.
4. Use @pytest.mark.parametrize when the same check runs on several inputs.
5. Run `python -m pytest -q` and make sure the new test fails before your fix and passes after it.
6. Never delete or weaken an existing test to make it pass.
