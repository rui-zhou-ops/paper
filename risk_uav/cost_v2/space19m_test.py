"""Public synthetic checks. No actual tracks or solver required."""

from space19m_search import search, analytic, shift_ok, screen, T, F, US, covers


def ordered(n, l=0, r=0):
    for i in range(l, n - 1):
        for j in range(max(i + 2, r + 1), n + 1):
            yield [(i, j)]
            for rest in ordered(n, i + 1, j):
                yield [(i, j)] + rest


def tests():
    h = 100000
    # strict boundary for adjacent pair and nonuniform triple in mm.
    for delta in (-1, 0, 1):
        assert analytic(
            [(0, 0), (3018 + delta, 0)], [h], 1000, 0, 2, 9 * T // 1000, 9 * T // 1000
        ) == (delta > 0)
        assert analytic(
            [(0, 0), (18 + delta, 0), (-240, 0)],
            [h, 2 * h],
            1000,
            0,
            3,
            9 * T // 1000,
            9 * T // 1000,
        ) == (delta > 0)
    assert screen([(15, 10, 2), (21, 10, 2)], 6) == "shift"
    assert screen([(0, 0, 0), (0, 1, 0)], 1) == "path"
    assert not shift_ok([(0, 0, 2)], 0, 0, 2)
    assert not covers(5, 2, [(0, 3, ""), (3, 5, "")])
    assert covers(5, 2, [(0, 3, ""), (2, 5, "")])
    cases = queries = 0
    for n in range(2, 9):
        for chain in ordered(n):

            def positive(i, j):
                return any(i <= a and j >= b for a, b in chain)

            minimum = min(b - a for a, b in chain)
            for l in range(n - 1):
                for r in range(l + 2, n + 1):
                    if not positive(l, r):
                        continue
                    for block in [True, False]:
                        cases += 1
                        count = 0

                        def test(i, j):
                            nonlocal count
                            assert 0 <= i < j <= n
                            count += 1
                            return positive(i, j), "test"

                        (x, w), neg, ok = search(n, l, r, test, block)
                        assert ok and w == minimum and positive(x, x + w)
                        assert count <= (3 if not block else 4) * n
                        assert (
                            all(
                                any(a <= i and i + w - 1 <= b for a, b, _ in neg)
                                for i in range(n - w + 2)
                            )
                            or w == 2
                        )
                        queries += count
    print("monotone cases, queries:", cases, queries)
    # Unknown responses cannot be converted into negative receipts.
    for group in [True, False]:
        assert not search(9, 3, 8, lambda i, j: (None, "?"), group)[2]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    tests()
