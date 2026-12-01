# Issues

Open issues for fairshare, newest at the bottom. Unless an issue says
otherwise, run the commands from the project folder, starting without a
`fairshare.json` (delete it if you have one).

---

## #1 Balances don't add up after splitting 10.00 three ways

Labels: bug

We split a 10.00 pizza between the three of us and the numbers stopped adding
up.

### Steps to reproduce

```bash
python -m fairshare init Alice Bob Carol
python -m fairshare add Alice 10 pizza
python -m fairshare balances
python -m fairshare settle
```

### Actual output

```
Alice  +6.67
Bob    -3.33
Carol  -3.33
```

```
Bob pays Alice 3.33
Carol pays Alice 3.33
```

Alice is owed 6.67, but Bob and Carol only owe 6.66 between them, and that is
all `settle` gives her. A cent has gone missing.

It gets stranger as we add more. Continuing from above, Bob buys cleaning
stuff:

```bash
python -m fairshare add Bob 19.99 "cleaning stuff"
python -m fairshare balances
python -m fairshare settle
```

```
Alice  +0.00
Bob    +9.99
Carol  -10.00
```

```
Carol pays Bob 9.99
Carol pays Alice 0.00
```

Carol is told to pay Alice 0.00.

One more, starting again with a fresh group (delete `fairshare.json` first).
Alice pays 10.00 and Bob pays 20.00. Alice has paid exactly her third of the
30.00, yet her balance comes out as a negative zero:

```bash
python -m fairshare init Alice Bob Carol
python -m fairshare add Alice 10 pizza
python -m fairshare add Bob 20 drinks
python -m fairshare balances
```

```
Alice  -0.00
Bob    +10.00
Carol  -10.00
```

### Expected

- The balances always add up to exactly zero: whatever some people are owed,
  the others owe exactly that much.
- `settle` pays out exactly what `balances` shows, and never suggests a
  payment of 0.00.
- A balance is never shown as `-0.00`.

When an amount can't be split evenly, it's fine for one person to pay a cent
more than the others. So in the last example Alice may well end up a cent
either side of zero, which is fine; a negative zero never is.

---

## #2 Typing a name in lower case creates a second person

Labels: bug

I typed `alice` instead of `Alice` and the app treated her as somebody new.
It didn't complain, so we only noticed when `settle` asked Alice to pay
herself.

### Steps to reproduce

```bash
python -m fairshare init Alice Bob Carol
python -m fairshare add alice 12 lunch
python -m fairshare balances
python -m fairshare settle
```

### Actual output

```
Alice  -4.00
Bob    -4.00
Carol  -4.00
alice  +12.00
```

```
Alice pays alice 4.00
Bob pays alice 4.00
Carol pays alice 4.00
```

### Expected

```
Alice  +8.00
Bob    -4.00
Carol  -4.00
```

```
Bob pays Alice 4.00
Carol pays Alice 4.00
```

### The same with spaces

A fresh group again, and this time the problem is the space after the comma:

```bash
python -m fairshare init Alice Bob Carol
python -m fairshare add Bob 9 snacks --split "Alice, Bob"
python -m fairshare balances
python -m fairshare settle
```

```
Alice  -4.50
Bob    +9.00
Carol  +0.00
 Bob   -4.50
```

```
Alice pays Bob 4.50
 Bob pays Bob 4.50
```

Bob now appears twice. Expected: Alice -4.50, Bob +4.50, Carol +0.00, and
just "Alice pays Bob 4.50".

`add-member alice` is already refused ("alice is already in the group"), so
the app clearly knows `alice` is Alice. Names should work the same way
everywhere, however they are typed.

---

## #3 Uneven splits

Labels: feature

Not every cost should be split equally. Alice uses the car twice as much as
Bob, so she should pay two thirds of the petrol.

Proposed: a `--shares` option for `add`, with whole-number weights:

```bash
python -m fairshare add Bob 30 petrol --shares "Alice=2,Bob=1"
```

### Acceptance criteria

- The cost is divided in proportion to the weights. In a fresh group of
  Alice, Bob and Carol, the example gives Alice a part of 20.00 and Bob a
  part of 10.00, so `balances` then shows Alice -20.00, Bob +20.00 and
  Carol +0.00.
- Only the people listed in `--shares` share the cost.
- Weights must be whole numbers of 1 or more, and every name must be in the
  group. Otherwise the command prints a clear error and records nothing.
- `--shares` and `--split` can't be used together (clear error).
- The parts always add up to exactly the amount, even when it doesn't divide
  evenly (see #1).
- `list` shows the weights, for example `(shared by Alice x2, Bob x1)`.
- Data files saved before this change still load and give the same balances.
- Tests cover the new behaviour.

---

## #4 Export expenses to CSV

Labels: feature

We'd like to open our expenses in a spreadsheet.

```bash
python -m fairshare export expenses.csv
```

### Acceptance criteria

- Writes every expense, oldest first, to the given file, with the header row
  `payer,amount,description,shared_by`.
- Amounts have exactly two decimals (`54.00`, not `54.0`).
- The names in `shared_by` are separated by semicolons, for example
  `Alice;Bob;Carol`.
- Descriptions that contain commas or quotes come out correctly when the file
  is opened in a spreadsheet.
- Prints `Exported 3 expenses to expenses.csv` (with the real count and file
  name).
- If the file already exists, prints an error and leaves the file alone.
- Tests cover the new command.

---

## #5 Undo the last expense

Labels: feature

Typos happen. Right now the only way to remove a wrong expense is to edit
`fairshare.json` by hand.

```bash
python -m fairshare undo
```

### Acceptance criteria

- Removes the most recently added expense, saves the file, and prints what
  was removed, for example
  `Removed: Alice paid 54.00 for weekly shop (shared by Alice, Bob, Carol)`.
- Running `undo` twice removes the last two expenses.
- With no expenses left, prints `error: there is nothing to undo`, exits with
  status 1 and leaves the file unchanged.
- Members are never removed by `undo`.
- Tests cover the new command.
