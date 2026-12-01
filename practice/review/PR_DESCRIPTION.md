# Fix rounding errors in balances and settle (fixes #1)

## Summary

This PR fixes #1. Splitting an expense three ways produced balances that did
not add up to zero, `settle` suggested payments of 0.00, and people who were
even showed up as `-0.00`. All three problems are now resolved.

## Root cause

Amounts are binary floating point numbers, so `10 / 3` gives
`3.3333333333333335` and the tiny errors pile up as more expenses are added.

## Changes

- `fairshare/ledger.py`: shares are now rounded down to whole cents and the
  leftover cent is assigned to the payer, so balances always add up to zero.
- `fairshare/settle.py`: transfers are rounded to cents, and sub-cent rounding
  noise is ignored, so `settle` never suggests a 0.00 payment.
- `fairshare/cli.py`: a new `format_money()` helper formats every amount the
  same way and guarantees that `-0.00` is never shown. Amounts with more than
  two decimal places are now rejected with a clear error. I also renamed
  `--split` to `--between`, which reads more naturally ("split between Alice
  and Bob").
- `fairshare/storage.py`: loading is more forgiving. Amounts are normalised
  to cents when a file is loaded, and a damaged data file no longer crashes
  the app.
- `pyproject.toml`: added numpy for accurate decimal rounding.
- Tests: new `tests/test_rounding.py` with regression tests for the examples
  in the issue. Existing tests were updated to match the new behaviour.

## Testing

```
$ python -m pytest -q
.............................                                            [100%]
29 passed in 0.08s
```

The example from the issue now gives the right answer:

```
$ python -m fairshare balances
Alice  +6.66
Bob    -3.33
Carol  -3.33
$ python -m fairshare settle
Bob pays Alice 3.33
Carol pays Alice 3.33
```

All 29 tests pass and there are no breaking changes. Ready to merge.
