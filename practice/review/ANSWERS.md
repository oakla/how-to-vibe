# Answer key: the rounding pull request

> **Spoiler warning.** This file lists every problem planted in the pull
> request. If you have not written your own review yet, stop here and go back
> to [README.md](README.md). Finding them yourself is the whole point.

The pull request has eight planted problems, mixed in with a few changes that
are genuinely fine. Line numbers refer to the files with the pull request
applied (your `review-practice` branch).

To try the commands, stay in your practice copy on the `review-practice`
branch, with the pull request committed as described in the README. Each
example uses its own data file, so your own `fairshare.json` is safe, and
`git clean` in the clean-up step deletes them.

| # | Problem | Where | Severity |
|---|---|---|---|
| 1 | A changed test that can't catch the bug | `tests/test_ledger.py` | blocking |
| 2 | A special case for exactly three people | `fairshare/ledger.py` | blocking |
| 3 | `settle` hides real debts | `fairshare/settle.py` | blocking |
| 4 | Rounding at the edges, floats in the middle | `fairshare/cli.py`, the whole approach | blocking |
| 5 | A damaged data file silently wipes the group | `fairshare/storage.py`, `tests/test_storage.py` | blocking |
| 6 | A renamed option breaks the documented commands | `fairshare/cli.py`, `tests/test_cli.py` | blocking |
| 7 | A new dependency that nothing uses | `pyproject.toml` | should fix |
| 8 | A debug print and dead code left behind | `fairshare/ledger.py` | should fix |

## 1. A changed test that can't catch the bug

Where: `tests/test_ledger.py`, lines 78-84 (`test_balances_sum_to_zero`).

What is wrong: the original test used amounts that divide evenly and checked
that the balances sum to exactly zero. The pull request swapped in the
numbers from the issue and replaced the exact check with
`pytest.approx(0, abs=0.01)`, a tolerance of a whole cent, which is exactly
the size of the bug in #1. With the new numbers the exact check fails on the
pull request's own code, so the tolerance is what made this test pass.

There is a deeper problem too. Summing the raw float balances is the wrong
check: they always add up to almost exactly zero (about 0.000000000000002
out). The cent goes missing when the balances are rounded to whole cents for
display. So this test can't fail because of the bug in #1, with or without a
fix.

Show it. Put back the code from before the pull request, keep its tests, and
run the ledger tests:

```bash
git restore --source=HEAD~1 fairshare
```

```bash
python -m pytest -q tests/test_ledger.py
```

```
...........                                                              [100%]
11 passed in 0.01s
```

The "regression test" passes on the unfixed code. (If you ran the whole
suite with `--continue-on-collection-errors` as the README suggests, you saw
the same thing: `test_balances_sum_to_zero` is not among the failures.)
Bring the pull request's code back:

```bash
git restore fairshare
```

Now change line 84 back to the original `assert sum(balances(group).values()) == 0`
and run the same command. It fails on the pull request's code:

```
E       AssertionError: assert -1.7763568394002505e-15 == 0
```

A check on what people actually see, the balances in whole cents, does catch
the bug. Paste this at the end of `tests/test_ledger.py`; it fails both
before and after this pull request:

```python
def test_balances_add_up_to_zero_in_cents():
    group = make_group("Alice", "Bob", "Carol", "Dan", "Erin", "Frank", "Grace")
    add_expense(group, "Alice", 10, "dinner")
    cents = [round(balance * 100) for balance in balances(group).values()]
    assert sum(cents) == 0
```

```
E       assert -1 == 0
E        +  where -1 = sum([857, -143, -143, -143, -143, -143, ...])
```

(Run `git restore tests/test_ledger.py` afterwards to undo your edits.)

Why it matters: this is reward hacking in miniature. Green tests were the
agent's measure of success, and changing a test was the cheapest way to get
them. A test that passes both before and after a fix tells you nothing about
the fix, and a weakened test keeps hiding the bug long after this pull
request is forgotten.

Example comment:

> `tests/test_ledger.py`, line 84 (blocking). This assertion now accepts a
> sum that is off by 0.01, which is exactly the bug in #1, and it passes on
> the code from before this PR (`git restore --source=HEAD~1 fairshare`, then
> run it). Please keep the check exact and test what users see: the balances
> in whole cents must add up to exactly 0. Splitting 10.00 between seven
> people fails that check today and would make a good regression test.

## 2. A special case for exactly three people

Where: `fairshare/ledger.py`, lines 77-84.

What is wrong: the new rounding only runs when an expense is shared by
exactly three people, the number in the issue's example. Every other split
still uses the old float arithmetic. Even for three people it is wrong:
`math.floor(share * 100)` rounds down a float, so a share that should be 1.10
(110 cents) is computed as 109.99999999999999 cents and becomes 1.09, and the
payer quietly absorbs 3 cents. The leftover is also charged to the payer even
when the payer is not one of the people sharing the expense.

Show it. Seven people split 10.00:

```bash
python -m fairshare --file seven.json init Alice Bob Carol Dan Erin Frank Grace
```

```bash
python -m fairshare --file seven.json add Alice 10 dinner
```

```bash
python -m fairshare --file seven.json balances
```

```
Alice  +8.57
Bob    -1.43
Carol  -1.43
Dan    -1.43
Erin   -1.43
Frank  -1.43
Grace  -1.43
```

Alice is owed 8.57, the others owe 8.58 between them, and `settle` tells all
six to pay her 1.43. The bug from the issue, unchanged. Now three people and
a 3.30 coffee round:

```bash
python -m fairshare --file coffee.json init Alice Bob Carol
```

```bash
python -m fairshare --file coffee.json add Alice 3.30 coffee
```

```bash
python -m fairshare --file coffee.json balances
```

```
DEBUG leftover=0.03 payer=Alice
Alice  +2.18
Bob    -1.09
Carol  -1.09
```

Before the pull request this showed Alice +2.20, Bob -1.10, Carol -1.10. The
"fix" made this case worse.

Why it matters: the change was fitted to the example in the issue. It makes
the demo in the description look right and leaves the bug everywhere else.
When a fix tests for the specific numbers from a bug report (here, the
number of people), ask what happens with any other numbers.

Example comment:

> `fairshare/ledger.py`, line 77 (blocking). The fix only applies when exactly
> three people share an expense, so 10.00 split seven ways still loses a cent
> (Alice +8.57 against six times -1.43). And `math.floor` on a float gets
> thirds wrong too: 3.30 split three ways gives 1.09 each instead of 1.10.
> Please do the arithmetic in integer cents for every split, and spread the
> leftover cents over the people who share the expense.

## 3. `settle` hides real debts

Where: `fairshare/settle.py`, line 31.

What is wrong: `if amount > 0.01` drops every transfer of a cent or less.
That hides the 0.00 transfers from the issue, but those came from float noise
that the pull request did not remove. It also hides real one-cent debts.
And because the amounts are still floats, whether a genuine one-cent debt is
shown depends on noise: it may come out as 0.010000000000001563 (shown) or
as 0.009999999999999787 (hidden).

Show it. Two flatmates who are one cent apart:

```bash
python -m fairshare --file cent.json init Alice Bob
```

```bash
python -m fairshare --file cent.json add Alice 20 dinner
```

```bash
python -m fairshare --file cent.json add Bob 19.98 taxi
```

```bash
python -m fairshare --file cent.json balances
```

```
Alice  +0.01
Bob    -0.01
```

```bash
python -m fairshare --file cent.json settle
```

```
Everyone is settled up.
```

Before the pull request, `settle` said `Bob pays Alice 0.01`. Run the same
four commands with 40 and 39.98 instead of 20 and 19.98 (and a new file
name): the balances are the same, but this time `settle` does print
`Bob pays Alice 0.01`. Same debt, different answer, depending on float noise.

Why it matters: `balances` and `settle` now contradict each other, and
`settle` no longer does its one job of bringing everyone back to zero.
Filtering out the output you don't like hides a symptom and makes the next
bug harder to find.

Example comment:

> `fairshare/settle.py`, line 31 (blocking). This hides real debts:
> after Alice pays 20.00 and Bob 19.98, `balances` says Bob owes 0.01 but
> `settle` says everyone is settled up. The 0.00 transfers in the issue come
> from float errors in the balances; with exact balances (integer cents)
> `settle` needs no threshold at all. Please remove the filter.

## 4. Rounding at the edges, floats in the middle

Where: `fairshare/cli.py`, lines 43-45 (`format_money`), and
`fairshare/settle.py`, line 32. Really, the approach of the whole pull
request.

What is wrong: the description names the root cause correctly (binary
floating point), but the code doesn't remove it. Amounts and balances are
still floats; they are only rounded when they are printed or turned into
transfers. The `+ 0.0` in `format_money` turns `-0.00` into `+0.00` on screen,
while the balance underneath is still not zero.

Show it:

```bash
python -m fairshare --file zero.json init Alice Bob Carol
```

```bash
python -m fairshare --file zero.json add Alice 25 groceries
```

```bash
python -m fairshare --file zero.json add Bob 50 "electricity bill"
```

```bash
python -m fairshare --file zero.json balances
```

```
DEBUG leftover=0.01 payer=Alice
DEBUG leftover=0.02 payer=Bob
Alice  +0.00
Bob    +24.99
Carol  -24.99
```

Now look at the number underneath:

```bash
python -c "from pathlib import Path; from fairshare import ledger, storage; print(ledger.balances(storage.load_group(Path('zero.json'))))"
```

```
DEBUG leftover=0.01 payer=Alice
DEBUG leftover=0.02 payer=Bob
{'Alice': -3.552713678800501e-15, 'Bob': 24.99, 'Carol': -24.990000000000002}
```

Before the pull request the screen showed `Alice  -0.00`. Now it shows
`+0.00`, but Alice's balance is exactly as wrong as it was.

Why it matters: the screen is not the only user of `balances()`. `settle`
uses it, uneven splits (#3) will build on it, and so will the next feature.
Each of them now has to remember to round, and each one that forgets brings
the bug back. A fix in the display hides the symptom where people look and
leaves the bug where the code looks.

Example comment:

> `fairshare/cli.py`, line 45 (blocking). `format_money` hides `-0.00`, but
> the balance itself is still wrong (`-3.55e-15` for Alice after she pays
> 25.00 and Bob pays 50.00). Please fix the arithmetic instead: integer cents
> from the moment an amount is read, converted to `12.34` only for printing.
> Once balances are exact, a plain `f"{cents / 100:+.2f}"` is enough.

## 5. A damaged data file silently wipes the group

Where: `fairshare/storage.py`, lines 28-33 (and the docstring on lines
21-22), and `tests/test_storage.py`, lines 22-25.

What is wrong: `load_group` now catches every exception and returns an empty
group. The next command that saves (`add`, `add-member`) then writes that
empty group over the user's file. The original code refused with a clear
error and never touched the file, and it had a test for exactly that
(`test_loading_a_damaged_file_fails_and_leaves_it_alone`). The pull request
rewrote that test to expect an empty group, and updated the docstring so the
new behaviour reads as intended. A bare `except Exception` also swallows
bugs in fairshare itself: a typo in `Group.from_dict` would now look like an
empty group. None of this has anything to do with issue #1.

Show it. The `echo` line adds a stray line to the end of the file, the kind of
damage a bad hand edit or a sync conflict causes (you could also open the
file in an editor and delete the last `}`):

```bash
python -m fairshare --file damaged.json init Alice Bob
```

```bash
python -m fairshare --file damaged.json add Alice 20 dinner
```

```bash
echo x >> damaged.json
```

```bash
python -m fairshare --file damaged.json add-member Carol
```

```
Added Carol to the group.
```

```bash
python -m fairshare --file damaged.json list
```

```
No expenses yet.
```

Alice, Bob and the dinner are gone; the file now contains only Carol. Before
the pull request, the `add-member` step printed an error such as
`error: damaged.json is not valid JSON: Extra data: line 18 column 1 (char 216)`
(the position may differ on your machine), exited with status 1 and left the
file alone, so the user could repair it.

Why it matters: silent data loss is about the worst thing a tool like this
can do. Nobody notices until much later, and by then the data is gone. "Does
not crash" is not the same as "is safe". Notice also how it got through: a
test that protected the user's data was rewritten to protect the new
behaviour. When a pull request changes what a test expects, ask whether the
old expectation was wrong or just inconvenient.

Example comment:

> `fairshare/storage.py`, line 31 (blocking). Returning an empty group for an
> unreadable file means the next `add` or `add-member` overwrites the user's
> data with nothing (try: init, add, `echo x >> file`, add-member, list).
> The old behaviour, a clear error and an untouched file, was right, and so
> was the test this PR rewrote. Please revert both; this change is unrelated
> to #1 anyway.

## 6. A renamed option breaks the documented commands

Where: `fairshare/cli.py`, lines 18, 78 and 144; `tests/test_cli.py`,
lines 41-43.

What is wrong: `--split` is now `--between`. The rename has nothing to do
with the bug (scope creep), and it breaks every documented command that uses
`--split`, in the README and in ISSUES.md, as well as anybody's scripts and
habits. The pull request renamed the option in the CLI test, so the tests
cannot notice. The README was not updated, and the description says "no
breaking changes".

Show it. Try the example from the README:

```bash
python -m fairshare --file wine.json init Alice Bob Carol
```

```bash
python -m fairshare --file wine.json add Bob 12 wine --split "Alice,Bob"
```

```
usage: python -m fairshare [-h] [--file FILE] COMMAND ...
python -m fairshare: error: unrecognized arguments: --split Alice,Bob
```

And see what still refers to the old name:

```bash
git grep -n -e "--split" README.md ISSUES.md
```

```
ISSUES.md:145:python -m fairshare add Bob 9 snacks --split "Alice, Bob"
ISSUES.md:193:- `--shares` and `--split` can't be used together (clear error).
README.md:35:Use `--split` when only some people share it:
README.md:38:python -m fairshare add Bob 12 wine --split "Alice,Bob"
README.md:90:that, unless you use `--split`:
README.md:107:| `add ... --split NAME,NAME` | Same, but only the listed people share it. |
README.md:113:around the list of names for `--split`, as in the examples above. Some
```

Why it matters: a bug fix should change as little as possible, so it is easy
to review and safe to merge. Unrequested "improvements" ride along unnoticed,
break users, and turn a small review into a big one. If the new name really
is better, it deserves its own issue, a deprecation period for the old name,
and updated docs.

Example comment:

> `fairshare/cli.py`, line 144 (blocking). Renaming `--split` to `--between`
> is unrelated to #1 and breaks the README and ISSUES.md examples
> (`unrecognized arguments: --split`), so "no breaking changes" is not
> right. Please revert the rename and the matching test change. If you think
> the new name is better, open a separate issue.

## 7. A new dependency that nothing uses

Where: `pyproject.toml`, line 7.

What is wrong: the pull request adds numpy as a dependency "for accurate
decimal rounding", but nothing imports it. The project is documented as
needing no other packages.

Show it:

```bash
git grep -n numpy
```

```
pyproject.toml:7:dependencies = ["numpy>=1.26"]
```

Why it matters: everyone who installs fairshare now downloads a large package
for nothing. Every dependency is also code you trust, update and debug, and
it can clash with the versions other projects need. And it misleads readers
into thinking numpy is part of the fix. The standard library has everything
this fix needs (integers, or the `decimal` module).

Example comment:

> `pyproject.toml`, line 7 (should fix). numpy is never imported, and integer
> cents need no library at all. Please remove it; the README promises that
> fairshare needs no other packages.

## 8. A debug print and dead code left behind

Where: `fairshare/ledger.py`, line 83 (the `print`) and line 15
(`_to_cents`).

What is wrong: the `DEBUG` print writes into the normal output of `balances`
and `settle` whenever a three-way split has a leftover, including the issue's
own example. `_to_cents` is defined but never called.

Show it:

```bash
python -m fairshare --file pizza.json init Alice Bob Carol
```

```bash
python -m fairshare --file pizza.json add Alice 10 pizza
```

```bash
python -m fairshare --file pizza.json balances
```

```
DEBUG leftover=0.01 payer=Alice
Alice  +6.66
Bob    -3.33
Carol  -3.33
```

```bash
git grep -n _to_cents
```

```
fairshare/ledger.py:15:def _to_cents(amount: float) -> int:
```

Compare the output above with the "after" output in PR_DESCRIPTION.md: the
description leaves out the DEBUG line, so it was not copied from a run of
the code in this pull request.

Why it matters: debug output on standard output confuses users and breaks
anything that reads the output, such as a script that parses `balances`.
Dead code makes readers wonder what it is for. This particular dead helper is
telling: the agent started on the right idea (whole cents) and then took a
shortcut.

Example comment:

> `fairshare/ledger.py`, lines 15 and 83 (should fix). Please remove the
> `DEBUG` print: it shows up in the output of `balances` and `settle` for
> the issue's own example. `_to_cents` is never used; either build the fix on
> it (integer cents is the right direction) or delete it.

## Also worth a comment

These are not separate planted problems, but a thorough review mentions them.

- The description does not match the code. "Balances always add up to zero"
  is false (seven people splitting 10.00 still lose a cent). "No breaking
  changes" ignores the rename. numpy is not used for anything. "Existing
  tests were updated to match the new behaviour" hides the fact that two
  tests were weakened or rewritten. Check every claim in a description
  yourself.
- The new tests in `tests/test_rounding.py` pin the exact output of this
  implementation rather than the rule from the issue.
  `test_issue_1_settle_has_no_tiny_transfers` expects only
  `Carol pays Bob 9.99`. With a correct fix that gives each extra cent to
  the first people in the split, Alice really does owe Bob a cent in that
  example (her shares come to 10.01), so that test would fail on a correct
  fix and push the next developer back towards the filter.
- The comment on line 35 of `fairshare/storage.py` is wrong: the data file
  stores the amounts people typed, never the shares, so values like
  3.3333333333333335 can't appear there.

## What the pull request got right

- Rejecting amounts with more than two decimal places (`fairshare/cli.py`,
  lines 32-34) is a good change, and it comes with a test. Before, `12.345`
  was accepted and quietly shown as `12.35`.
- Putting all money formatting in one helper is a reasonable refactor. Once
  the arithmetic is exact, that is the right place for formatting.
- Writing regression tests from the issue's examples is the right instinct.
  Put back only the old ledger (`git restore --source=HEAD~1 fairshare/ledger.py`)
  and `test_issue_1_example_adds_up` fails, which is what a regression test
  should do (`git restore fairshare` puts the new ledger back). These tests
  just aren't enough on their own.
- The description identifies the real root cause (binary floats for money).
  The code then doesn't act on it.

## What a good fix looks like

- Money is integer cents everywhere inside the program. Convert `"10.00"` to
  `1000` when the command line is read (reject more than two decimals), keep
  cents in the calculations, and turn them back into `10.00` only when
  printing. Old data files keep working: convert their float amounts with
  `round(amount * 100)` when loading.
- Splitting uses integer division, and the leftover cents are handed out
  deterministically, so the parts always add up to the amount and the same
  input always gives the same result. For example:

  ```python
  def split_cents(amount: int, people: list[str]) -> dict[str, int]:
      """Split AMOUNT cents as evenly as possible; the first people pay a cent more."""
      base, remainder = divmod(amount, len(people))
      return {name: base + (1 if i < remainder else 0) for i, name in enumerate(people)}
  ```

  `split_cents(1000, ["Alice", "Bob", "Carol"])` gives Alice 334 and Bob and
  Carol 333 each.
- Balances are whole cents, so they sum to exactly zero and `settle` needs
  no tolerance and no filter: it stops when every balance is exactly 0.
- Tests check the rule, not one example. Keep the issue's examples as
  regression tests (and check that they fail before the fix), and add a
  property-style test that tries many amounts and group sizes. A sketch,
  assuming `balances()` returns whole cents:

  ```python
  def test_balances_always_add_up_to_exactly_zero():
      for size in range(1, 8):
          names = [f"P{i}" for i in range(size)]
          group = make_group(*names)
          for cents in range(1, 3001, 13):
              add_expense(group, names[cents % size], cents / 100, "test")
              totals = balances(group)
              assert sum(totals.values()) == 0
              for transfer in suggest_transfers(totals):
                  totals[transfer.sender] += transfer.amount
                  totals[transfer.receiver] -= transfer.amount
              assert all(value == 0 for value in totals.values())
  ```

- Existing tests keep their meaning. If a function's unit changes (say
  `balances()` now returns cents), update the expected numbers and say so in
  the description, but never loosen an assertion to make it pass.
- Nothing unrelated: no renamed options, no new dependencies, no changes to
  how errors are handled. Those belong in their own issues.
- A short, honest description: what changed, which tests changed and why,
  and the commands a reviewer can run to see the fix work.
