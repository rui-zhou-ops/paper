# Exact and approximate trajectory supports

## What the public files can check

This archive accompanies the mathematical study of trajectory fitting at fixed speed and acceleration limits. All recorded results refer to a development sample. The two additional intersections have not been used. Individual observations, matches, solutions and certificates for recorded segments are excluded. The file `examples.json` contains eight synthetic instances only.

The portable check requires Python 3.10 or later, with assertions enabled. In this directory run

```text
python -B -S space19i_public.py
```

Expected output includes `OK 8 synthetic certificates, 15 groups, 16348 proper subsets`. No network or third-party packages are needed. An optional first argument overrides the default results directory `results/space19i`.

- `space19i_verify.py` checks a local root box, all positive multipliers and strict slack on every other row including the outer extension. The coordinates are interpreted as the rational values of the parsed binary numbers. The integer denominator for the certificate center, inverse proposal and box radius is ten to the power 36.
- `space19i_cross.py` reconstructs the equations from velocities and acceleration in physical units and checks the contraction per component. It uses the same mathematical criterion and different arithmetic code.
- `space19i_stability.py` tests simultaneous perturbations of every position component. In the portable package run it with `results/space19i/examples.json` as the only argument. Its full-sample mode requires the project repository and restricted inputs.
- `space19i_public.py` calls these checks and independently exercises the five-position example, the rotation identities and consistency relations among the released totals. It does not reconstruct the individual road cases.
- `space19i_figures.py` draws the two figures using NumPy and Matplotlib. The reported environment used NumPy 2.1.3 and Matplotlib 3.10.0. Run `python -B space19i_figures.py results/space19i figures` to create the PNG files in a new output directory.

## How to read the tables

The motion grid consists of matched observations in the original order. All motion constraints remain active as requirements when a residual is removed. Exact support means zero optimum loss. The primary tolerance accepts loss strictly below 0.001 m. The empty support has zero radius, size and span. The target is the minimax value, with no requirement to reconstruct the path.

`sample.csv` describes the frozen segments. `exact.csv` reports the original bracket totals and certified sizes. `transition.csv` gives the joint counts of exact and approximate cardinalities. `quality.csv` records sums of sizes, spans and elapsed microseconds plus enclosure statistics in nanometres. For the radius-only comparator G4, the per-segment window sentinel is −1 and its sum is inapplicable. `timing.csv` gives three elapsed totals and their median, per-segment quantiles of the three-run medians and wins against I0. `stages.csv` and `calls.csv` describe the search. Proposal failures are charged to runtime. These timings concern approximate support search only.

In `structure.csv`, `all_inside` and `some_inside` count segments for which all or at least one minimum approximate support is contained in the unique minimum exact support. `both_inside` also requires minimum span. In `stability.csv` the column `e_j` counts segments whose exact set is certified unchanged when every coordinate varies by at most ten to the power minus j metres. Lack of certification does not imply a change. `synthetic.csv` gives lower and upper bounds for arbitrary subsets and contiguous windows in nanometres. Plotting uses interval midpoints.

The groups overlap. `all` contains 1,141 segments and `hard` is the 113 with approximate size greater than three. In `fixed` the individually mandatory count equals the minimum size among the latter segments. `pack` contains the other eight. `open29` records the 29 formerly unresolved exact sizes, not additional trajectories. Site labels are two-digit strings.

## Scope of replication

The full public source is in [the project repository](https://github.com/rui-zhou-ops/paper/tree/main/risk_uav/cost_v2). The files `SPACE19I_REPRO.md` and `SPACE19I_CERT.md` describe the frozen input hashes, commands and certificate derivation. The code in the repository includes the full dependency chain for additional synthetic tests. Repeating the development analysis requires authorized access to the frozen matched inputs and previous audit receipts. The public package can test the proof examples and consistency of the aggregates without those files. It cannot independently establish the road-data totals from raw observations.
