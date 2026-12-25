"""Apply sufficient worst-case bounds to the development *time grids* only."""

from space18_helly import *
from space16_data import paths, guard, save, pd, Path, sys, DEV
from collections import Counter
from math import ceil, pi, sqrt


def packing(n, flags):
    # Even a subset of the available flags is a valid (weaker) guarantee.
    best = [0]
    for i in range(1, n + 1):
        width = 5 + int(i >= 6 and flags[i - 6])
        best.append(1 + min(best[max(0, i - width) : i]))
    return best[n] - 1


def coarse(h, y):
    # Conservative illustration of Theorem C. Merely an example of parameter selection.
    # Ball by distance to the first centre rounded up to the next metre with padding.
    if not h:
        return 0
    R = 1 + ceil(max(float(((u - y[0]) ** 2).sum()) ** 0.5 for u in y))
    H = max(h) / U
    eta = 0.1
    L = 1.0
    while True:
        sv = pi * R / L
        sa = 2 * pi * V / L + (pi / L) ** 2 * R
        if max(sv / (V + sv), sa / (A + sa)) * R < eta / 2:
            break
        L *= 2
    k = 1 + int((2 * (L + H) * U) / min(h))
    m = 1 + int((L + H) * sqrt(A * 2 / eta))
    return min(k, 4 * m + 1)


def run(root, dst):
    guard(dst)
    groups = {s: Counter() for s in sorted(DEV)}
    for p, s, _, y, h in paths(root):
        n = len(h) + 1
        row = groups[s]
        row["sequences"] += 1
        row["positions"] += n
        row["edges"] += n - 1
        row["coarse_help"] += int(coarse(h, y) < n and n > 1)
        row["identical_step"] += int(n >= 5 and len(set(h)) == 1)
        if n >= 5:
            row["can_test_four"] += 1
            row["can_cut_four"] += (n - 1) // 4
            for t in (10, 20):
                if four_margin(h, t) > F(1, 10):
                    row[f"sharp{t}"] += 1
                    row[f"count{t}"] += (n - 1) // 4
        if n >= 100:
            row["hundred"] += n - 99
            for t in (10, 20):
                row[f"hundred{t}"] += sum(
                    four_margin(h[j : j + 99], t) > F(1, 10) for j in range(n - 99)
                )
        masks = [six(tuple(h[i : i + 5])) for i in range(n - 5)]
        row["windows"] += len(masks)
        row["even6"] += sum(len(set(h[i : i + 5])) == 1 for i in range(n - 5))
        tags = ["old", "affine", "parabola", "main", "any"]
        row["base"] += (n - 1) // 5
        for j, tag in enumerate(tags):
            flags = [z[j] for z in masks]
            row[tag] += sum(flags)
            if j != 2:
                k = packing(n, flags)
                assert k <= (n - 1) // 5
                row["cuts_" + tag] += k
        row["any_parabola"] += sum(b and z for _, _, b, _, z in masks)
        row["gain"] += int(
            packing(n, [z[-1] for z in masks]) < packing(n, [z[1] for z in masks])
        )
    groups["all"] = sum(groups.values(), Counter())
    frame = pd.DataFrame([dict(site=k, **v) for k, v in groups.items()]).fillna(0)
    for k in frame.columns[1:]:
        frame[k] = frame[k].astype(int)
    assert (
        len(frame) == 5
        and frame.sequences.iloc[-1] == 1141
        and frame.positions.iloc[-1] == 58946
    )
    save(dst / "grids.csv", frame)
    print(frame.to_string(index=False), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
