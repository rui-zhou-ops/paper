"""Exact weighted randomization distribution under the frozen sequential coin design."""

from itertools import product
from effort_freeze import pd, np, require


def quarter(balance):
    return 2 if balance == 0 else (1 if balance > 0 else 3)


def weights(strata, assigned):
    counts = {}
    out = []
    for layer, z in zip(strata, assigned, strict=True):
        gap = counts.get(layer, 0)
        out.append(quarter(gap))
        counts[layer] = gap + (1 if z else -1)
    return np.array(out, dtype=np.int64)


def blocks(strata, y):
    """Emit path weights in units of 4**(-n), processing at most 2**16 paths per batch."""
    n = len(strata)
    require(2 <= n <= 24 and len(y) == n, "Wrong design size")
    k = max(0, n - 16)
    for prefix in product([0, 1], repeat=k):
        z = np.asarray(prefix, dtype=np.int64)
        q = weights(strata[:k], z)
        prob = np.array(
            [np.prod(np.where(z == 1, q, 4 - q), dtype=np.int64)], dtype=np.int64
        )
        chosen = np.array([z.sum()], dtype=np.int64)
        total = (z @ y[:k]).reshape(1, -1)
        gaps = {
            s: np.array(
                [sum(2 * int(b) - 1 for a, b in zip(strata[:k], z) if a == s)],
                dtype=np.int8,
            )
            for s in set(strata)
        }
        for i in range(k, n):
            s = strata[i]
            q = 2 - np.sign(gaps[s])
            prob = np.concatenate((prob * (4 - q), prob * q))
            chosen = np.concatenate((chosen, chosen + 1))
            total = np.concatenate((total, total + y[i]))
            for label in gaps:
                v = gaps[label]
                gaps[label] = (
                    np.concatenate((v - 1, v + 1))
                    if s == label
                    else np.concatenate((v, v))
                )
        yield prob, chosen, total


def exact(strata, z, ms):
    z = np.asarray(z, dtype=np.int64)
    ms = np.asarray(ms, dtype=np.int64)
    n = len(strata)
    require(
        ms.shape[0] == len(z) == n and np.isin(z, [0, 1]).all(), "Misaligned treatment"
    )
    actual = z.sum()
    require(0 < actual < n, "Only one treatment observed")
    brute = abs(n * (z @ ms) - actual * ms.sum(axis=0))
    tail = np.zeros(ms.shape[1], dtype=np.int64)
    mass = valid = paths = 0
    for weight, k, total in blocks(strata, ms):
        ok = (k > 0) & (k < n)
        cross = abs(n * total - k[:, None] * ms.sum(axis=0))
        large = cross * (actual * (n - actual)) >= (k * (n - k))[:, None] * brute
        tail += weight @ (large & ok[:, None])
        valid += weight[ok].sum()
        mass += weight.sum()
        paths += len(weight)
    require(
        mass == 4**n and paths == 2 ** n and (tail <= valid).all(), "Bad design mass"
    )
    return tail, valid


def effects(groups):
    z = groups.reuse.to_numpy(bool)
    layers = groups.stratum.tolist()
    q = weights(layers, z)
    require(np.array_equal(q, groups.quarter), "Treatment probability changed")
    first = groups.committed.to_numpy()
    second = groups.second_ms.to_numpy()
    ms = np.stack([second, first, second - first, groups.total_ms.to_numpy()], axis=1)
    tail, valid = exact(layers, z, ms)
    rows = []
    for i, scope in enumerate(["second", "first_commit", "change", "both"]):
        y = ms[:, i] / 1000
        a = y[z].mean()
        b = y[~z].mean()
        prob = q / 4
        w = z / prob
        u = (~z) / (1 - prob)
        rows.append(
            dict(
                scope=scope,
                repeat=(~z).sum(),
                reuse=z.sum(),
                repeat_mean=b,
                reuse_mean=a,
                delta_s=a - b,
                percent=100 * (a - b) / b if b > 0 and scope != "change" else np.nan,
                median_delta_s=np.median(y[z]) - np.median(y[~z]),
                ht_delta_s=np.mean((w - u) * y),
                normalized_delta_s=np.average(y, weights=w) - np.average(y, weights=u),
                numerator=tail[i],
                denominator=valid,
                exact_p=tail[i] / valid,
            )
        )
    return pd.DataFrame(rows)
