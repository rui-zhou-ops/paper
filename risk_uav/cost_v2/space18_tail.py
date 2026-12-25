"""Exact adjacent chord test when the active triple fixes an endpoint."""

from space18_force import le, norm, US, verify
from pathlib import Path
import sys, json


def fails(h, k, z, W, D, Y, c, dx, dz):
    # For each two future observations, test the chord from the pinned position.
    r2 = norm(dx, dz)
    a, b, w = z[k]
    for i in range(k + 1, len(Y) - 1):
        for j in range(i + 1, len(Y)):
            p = sum(h[k:i])
            q = sum(h[i:j])
            x, y = [
                2 * (W // D) * ((p + q) * l - p * s) - q * v
                for l, s, v in zip(Y[i], Y[j], (a, b))
            ]
            u = -q * w
            J = 2 * p + q
            K = 8 * (W // US**2) * p * q * (p + q) - J * c
            # Compare |(x,y)+u*d/sqrt(r2)| and J*sqrt(r2)+K.
            A = norm(x, y) + u * u - J * J * r2 - K * K
            B = 2 * u * (x * dx + y * dz) - 2 * J * K * r2
            if not le(r2, A, B):
                return True
    return False


def rule(y, h, nm, i, k, z, W, D, Y, c, dx, dz):
    return "strict" if fails(h, k, z, W, D, Y, c, dx, dz) else "open"


def test():
    # Synthetic obstruction. Four positions in a row, next chord forced to fail.
    y = [[0, 0], [1, 0], [0, 0], [3, 1], [0, 0]]
    assert verify(y, [100000] * 4, (0, 1, 2), rule)[0] == "strict"
    y[3] = [0, 0]
    y[4] = [0, 0]
    assert verify(y, [100000] * 4, (0, 1, 2), rule)[0] in ("open", "triple")


def run(dest):
    from space18_close import maximum, np

    test()
    raw = json.loads((dest / "private_open.json").read_bytes())
    assert len(raw) == 1
    tag, site, data, h, S, L, U = raw[0]
    y = np.array(data)
    S = tuple(S)
    assert tag == "six" and site == "08" and maximum(y, h, S)[0] == S
    result, _ = verify(y, h, S, rule)
    assert result == "strict"
    with (dest / "tail.csv").open("x", encoding="utf8", newline="") as f:
        f.write("suite,site,previous_open,strict,remaining\nsix,08,1,1,0\n")
    print(
        "Pinned endpoint chord proves strict separation in final six-position window."
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
