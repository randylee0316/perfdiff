# perfdiff

Compare the sampling profiles of two git commits and flag only the
per-function changes that are statistically significant.

```bash
perfdiff main my-branch --runs 20 -- python bench.py
```

Profilers are noisy: a function at 12% in one run can show 13% in the next.
Existing diff flame graphs color raw differences without statistical testing, so
noise can look like a regression. perfdiff is designed to run both versions many
times, test each function, and control the false discovery rate, so that noise is
rarely flagged.

## How it will work

1. **workspace**: checks out both commits once with `git worktree`.
2. **runner**: runs old and new in pairs, random order within each pair,
   under `py-spy`.
3. **parse**: turns collapsed stacks into a call tree and a function x run table
   of absolute seconds (not percentages).
4. **stats**: a paired t-test on the per-pair differences in seconds (default),
   with a 95% t-based confidence interval for the mean difference. Planned
   alternative: a paired sign-flip permutation test with a percentile bootstrap
   interval. Benjamini-Hochberg correction is applied across functions.
5. **render**: terminal table plus an HTML flame graph where only significant
   changes are colored.

## Status

Early development. The code is not published yet, so perfdiff cannot be installed
or run from this repository. This README describes the planned design.

## Roadmap

- [ ] Simulated profiles and the statistics engine
- [ ] Stack parsing and call trees
- [ ] Worktree management
- [ ] Paired runner on top of `py-spy`
- [ ] Terminal and HTML reports
- [ ] Validation: false-positive calibration and power curves
- [ ] GitHub Action that comments on pull requests

## Validation

The method will be checked on simulated profiles with known effects:

- **Calibration**: false-positive rate when nothing changed
- **Power**: detection rate for 2%, 5% and 10% slowdowns
