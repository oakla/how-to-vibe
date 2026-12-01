# fairshare

A small command-line tool for flatmates who share costs. Record who paid for
what, see who owes whom, and get a short list of payments that settles
everything.

## Requirements

Python 3.10 or newer. The app itself needs no other packages. The tests use
pytest.

## Quick start

Run these commands from the folder that contains this README. Start a group:

```bash
python -m fairshare init Alice Bob Carol
```

```
Created fairshare.json for Alice, Bob, Carol.
```

Record some expenses. By default everyone in the group shares an expense
equally:

```bash
python -m fairshare add Alice 54 "weekly shop"
```

```
Added: Alice paid 54.00 for weekly shop (shared by Alice, Bob, Carol)
```

Use `--split` when only some people share it:

```bash
python -m fairshare add Bob 12 wine --split "Alice,Bob"
```

```
Added: Bob paid 12.00 for wine (shared by Alice, Bob)
```

```bash
python -m fairshare add Carol 30 internet
```

```
Added: Carol paid 30.00 for internet (shared by Alice, Bob, Carol)
```

See everything you have recorded:

```bash
python -m fairshare list
```

```
1. Alice paid 54.00 for weekly shop (shared by Alice, Bob, Carol)
2. Bob paid 12.00 for wine (shared by Alice, Bob)
3. Carol paid 30.00 for internet (shared by Alice, Bob, Carol)
```

Check the balances. A positive balance means the others owe you money; a
negative one means you owe them:

```bash
python -m fairshare balances
```

```
Alice  +20.00
Bob    -22.00
Carol  +2.00
```

Ask how to settle up:

```bash
python -m fairshare settle
```

```
Bob pays Alice 20.00
Bob pays Carol 2.00
```

Someone new moves in? Add them. They share every expense recorded after
that, unless you use `--split`:

```bash
python -m fairshare add-member Dan
```

```
Added Dan to the group.
```

## Commands

| Command | What it does |
|---|---|
| `init NAME...` | Start a new group with these members. |
| `add-member NAME` | Add someone to the group. |
| `add PAYER AMOUNT DESCRIPTION` | Record that PAYER paid AMOUNT. Everyone shares it equally. |
| `add ... --split NAME,NAME` | Same, but only the listed people share it. |
| `list` | Show every expense, oldest first. |
| `balances` | Show how much each person is owed (+) or owes (-). |
| `settle` | Suggest payments that bring everyone back to zero. |

Put quotes around a description that contains spaces (`"weekly shop"`) and
around the list of names for `--split`, as in the examples above. Some
shells, such as PowerShell, treat a bare comma specially.

`python -m fairshare --help` shows the same overview, and
`python -m fairshare add --help` shows the details of one command.

## Where your data lives

Everything is stored as JSON in `fairshare.json` in the folder where you run
the command. To keep a separate group, for example for a holiday, pass
`--file` before the command name:

```bash
python -m fairshare --file holiday.json init Alice Bob
```

```
Created holiday.json for Alice, Bob.
```

`init` will not overwrite an existing file. Delete the file if you want to
start again.

## Running the tests

Install pytest once (ideally in a virtual environment):

```bash
pip install pytest
```

Then run the tests from this folder:

```bash
python -m pytest
```

The code is in the `fairshare/` package and the tests are in `tests/`.
