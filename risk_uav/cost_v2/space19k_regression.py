"""Optional scientific-stack test, in the full repository. No recorded inputs."""

from unittest.mock import patch
import space19i_algo as alg


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    h = [100000] * 3
    N = tuple(range(4))
    for name in ("I1", "I2", "I3"):
        for level in (0.0, 1.0):
            y = alg.np.array([[0.0, 0.0], [level, 0.0], [0.0, 0.0], [0.0, 0.0]])
            with patch.object(alg, "search", side_effect=alg.Unclear) as cut:
                z = alg.solve(name, y, h)
                cut.assert_called_once()
            assert not z["complete"] and z["W"] == -1
            assert z["route"] == "unclear" and not z["sols"]
            assert 0 <= z["U"] - z["L"] < 10**6
            assert bool(z["S"]) == bool(level)
            # Loose (valid) bounds even for the full set, no candidate accepted.
            with patch.object(
                alg, "initial", return_value=(N, 0, 0, 2000000)
            ), patch.object(
                alg, "make_oracle", return_value=lambda *args: None
            ), patch.object(
                alg, "nano", side_effect=alg.Unclear
            ):
                w = alg.solve(name, y, h)
            assert not w["complete"] and w["W"] == -1 and w["S"] == N
            assert w["route"] == "unclear" and w["sols"] == []
            assert w["U"] - w["L"] >= 10**6
            a, b = [alg.solve(m, y, h) for m in (name, "I0")]
            assert a["complete"] == b["complete"] == 1
            assert all(a[t] == b[t] for t in ("S", "W", "sols"))
            print(name, level, "two incomplete branches and a normal control OK")
    print("PASS 12 forced interruptions and 6 paired controls.")


if __name__ == "__main__":
    main()
