"""One fixed two-look audit. Keep this plan and its answers in a private directory."""

import argparse
import hashlib
import json
import random
import secrets
from pathlib import Path

import pandas as pd
from scipy.stats import hypergeom

from replay_review import HERE, require
from review_followup import catalog, flags, offline, scored

N = 657
LOOKS = (36, 73)
ALPHA = 0.025
COLUMNS = ["id", "sequence", "old", "new", "start", "answer", "view_ms", "edits"]


def upper_count(population, n, x, alpha=ALPHA):
    """Invert the hypergeometric CDF and subtract failures already inspected."""
    require(0 <= x <= n < population and 0 < alpha < 1, "Invalid audit inputs")
    lo, hi = x, population - n + x + 1
    while hi - lo > 1:
        mid = (hi + lo) // 2
        if hypergeom.cdf(x, population, mid, n) > alpha:
            lo = mid
        else:
            hi = mid
    return lo - x


def action(n, x):
    require(n in LOOKS, "Unplanned look")
    k = upper_count(N, n, x)
    if k * 10 <= N - n:
        step = "stop_pass"
    elif n == LOOKS[0] and x <= 2:
        step = "continue"
    else:
        step = "stop_inconclusive"
    return {
        "n": n,
        "not_confirmed": x,
        "remaining": N - n,
        "upper_count": k,
        "upper_rate": k / (N - n),
        "action": step,
        "manual_if_pass": 3356 - (N - n) if step == "stop_pass" else None,
    }


def population(folder):
    x = pd.read_csv(
        folder / "events.csv",
        usecols=["seq", "new", "start", "old", "id", "status", "anchor_id"],
    )
    top = pd.read_csv(
        HERE / "results/SORT30_top.csv.gz",
        usecols=["seq", "new", "start", "old", "delay", "identity", "observable"],
    )
    z = flags(scored(x, top), 0.95)
    ids = sorted(z.loc[~z.blocked, "id"])
    require(len(z) == 676 and len(ids) == N and len(set(ids)) == N, "Wrong cohort")
    return ids


def draw(folder):
    ids = population(folder)
    digest = hashlib.sha256("\n".join(ids).encode()).hexdigest()
    path = folder / "audit_manifest.json"
    if path.exists():
        info = json.loads(path.read_text(encoding="utf8"))
        require(
            info["population_sha256"] == digest, "Do not replace the frozen population"
        )
    else:
        info = {
            "population_sha256": digest,
            "seed": secrets.randbits(128),
            "N": N,
            "looks": list(LOOKS),
        }
        info["sample"] = random.Random(info["seed"]).sample(ids, LOOKS[-1])
        with path.open("x", encoding="utf8") as f:
            json.dump(info, f, indent=2)
    require(
        info["sample"] == random.Random(info["seed"]).sample(ids, LOOKS[-1]),
        "Changed sample",
    )
    return info["sample"]


def pages(folder, cache):
    ids = draw(folder)
    for i, subset in enumerate([ids[: LOOKS[0]], ids[LOOKS[0] :]], 1):
        page = folder / f"blind-{i}.html"
        offline(subset, cache, page)
        text = page.read_text(encoding="utf8")
        text = (
            text.replace("相邻连接复核", f"车辆身份盲查 · 第 {i} 组")
            .replace("chain-followup.csv", f"blind-{i}.csv")
            .replace("uavdt-chain-check-v1-", f"uavdt-blind-{i}-v1-")
        )
        text = text.replace(
            "本页用于复核候选连接，不显示模型答案。",
            "请独立判断。只有证据充分才选同车，请勿对照其他复核记录。",
        )
        page.write_text(text, encoding="utf8")
        print(page.name, len(subset), flush=True)


def read_answers(path, ids):
    x = pd.read_csv(path, keep_default_na=False, encoding="utf-8-sig")
    require(
        list(x.columns) == COLUMNS and x.id.is_unique and set(x.id) == set(ids),
        "Incomplete or incorrect batch",
    )
    cases = catalog()
    for r in x.itertuples():
        c = cases[r.id]
        require(
            (r.sequence, r.old, r.new, r.start)
            == (c["seq"], c["old"], c["new"], c["start"]),
            "Changed candidate",
        )
    require(
        x.answer.isin(["same", "different", "uncertain"]).all(),
        "Missing or invalid answer",
    )
    require(
        (
            (x.view_ms >= 0)
            & (x.edits >= 0)
            & (x.view_ms % 1 == 0)
            & (x.edits % 1 == 0)
        ).all(),
        "Invalid time or edits",
    )
    return int(x.answer.ne("same").sum())


def score(folder, first, second=None):
    require(
        (folder / "audit_manifest.json").is_file(),
        "Missing original randomization record",
    )
    ids = draw(folder)
    x = read_answers(first, ids[: LOOKS[0]])
    result = action(LOOKS[0], x)
    if second:
        require(result["action"] == "continue", "Unplanned second look")
        x += read_answers(second, ids[LOOKS[0] :])
        result = action(LOOKS[1], x)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--cache", type=Path)
    g.add_argument("--first", type=Path)
    p.add_argument("--second", type=Path)
    o = p.parse_args()
    if o.cache:
        if o.second:
            p.error("--second requires --first")
        pages(o.folder, o.cache)
    else:
        print(json.dumps(score(o.folder, o.first, o.second), indent=2))
