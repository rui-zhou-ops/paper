"""Post-hoc bounds for pruning a fixed set. Reads public aggregate counts only.

Run from cost_v2 with Python 3.10+ and redirect stdout to a new CSV.
No model, new selection, random sample or estimate of human performance.
"""
import csv
import sys
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'results'
BATCHES = {18: 'unify', 19: 'reliability', 20: 'multiframe', 21: 'effort'}


def ceiling(total, confirmed):
    """Largest nonnegative count allowed by 90% confirmation, ignoring conflicts."""
    if not 0 <= confirmed <= total:
        raise ValueError('invalid counts')
    return min(total, 10 * confirmed // 9)


def min_clean_audit(remaining):
    """Smallest pool for a fixed single 5% level audit accepting zero failures only."""
    if remaining < 1:
        raise ValueError('nonempty remainder required')
    h = remaining // 10 + 1
    pool = remaining
    while comb(pool, h) < 20 * comb(remaining, h):
        pool += 1
    return pool


def audit_requirement(baseline, events):
    """Necessary confirmed count, then pool and remainder. Hypothetical design only.

    Search over possible remainders that beat the fixed-two event count.
    Even if the smallest pool exceeds the event count, report its requirement.
    """
    choices = []
    for m in range(baseline + 1, events + 1):
        pool = min_clean_audit(m)
        choices.append((pool - m // 10, pool, m))
    return min(choices)


def read_table(path):
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def summarize(node, folder):
    totals = read_table(ROOT / folder / 'automatic.csv')
    videos = read_table(ROOT / folder / 'by_video.csv')
    groups = {}
    for method in ['fixed2', 'score']:
        total, = [r for r in totals if r['method'] == method]
        parts = [r for r in videos if r['method'] == method]
        groups[method] = parts
        for row in parts + [total]:
            if int(row['auto']) != sum(int(row[k]) for k in ('correct','wrong','unknown','returns')):
                raise ValueError('automatic outcomes incomplete')
            if int(row['events']) != int(row['auto']) + int(row['manual']):
                raise ValueError('event counts inconsistent')
        for key in ('events','auto','correct','unknown','wrong','returns','manual'):
            if int(total[key]) != sum(int(r[key]) for r in parts):
                raise ValueError(f'inconsistent {node} {method} {key}')
    def roster(rows):
        return sorted((r['seq'], r['events']) for r in rows)
    base, score = groups['fixed2'], groups['score']
    if roster(base) != roster(score) or len({r['seq'] for r in score}) != len(score):
        raise ValueError('different or duplicate video records')
    events = sum(int(r['events']) for r in score)
    b = sum(int(r['auto']) for r in base)
    a = sum(int(r['auto']) for r in score)
    c = sum(int(r['correct']) for r in score)
    pooled = ceiling(a, c)
    separate = sum(ceiling(int(r['auto']), int(r['correct'])) for r in score)
    need, pool, remaining = audit_requirement(b, events)
    example_auto = b + (events - b + 19) // 20  # Illustrative 5% fewer tasks, not time.
    example_good = example_auto - example_auto // 10
    return dict(node=node, videos=len(score), events=events, fixed_auto=b, fixed_manual=events-b,
                score_auto=a, score_correct=c, score_fail=a-c,
                pooled_max=pooled, per_video_max=separate,
                pooled_net=pooled-b, per_video_net=separate-b,
                pooled_max_task_reduction_pct=f'{100*(pooled-b)/(events-b):.3f}',
                min_keep=b+1, min_confirmed=b+1-(b+1)//10,
                example_auto_5pct=example_auto, example_good_5pct=example_good,
                example_gap_5pct=max(0, example_good-c),
                audit_required_confirmed=need, audit_pool=pool, audit_remaining=remaining,
                audit_checks=pool-remaining)


if __name__ == '__main__':
    rows = [summarize(n, f) for n, f in BATCHES.items()]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
