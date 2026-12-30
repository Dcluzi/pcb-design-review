"""Register and score paired PCB experiments. Standard library only. See references/g8.md."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

ARMS = ('router', 'single', 'independent', 'feedback')
USAGE = ('wall_ms', 'tokens', 'cost_micro_usd')
PROTOCOL = 'g8-paired-v1'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(items):
    result = {}
    for k, v in items:
        require(k not in result, f'duplicate JSON key: {k}')
        result[k] = v
    return result


def parse(text):
    return json.loads(text, object_pairs_hook=unique)


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(',', ':')).encode()


def digest(value):
    return sha256(encode(value)).hexdigest()


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), f'expected fields: {names}')


def integer(x, positive=False):
    require(type(x) is int and int(positive) <= x <= 2**63-1, f'invalid count: {x!r}')


def check_hash(h):
    require(isinstance(h, str) and re.fullmatch('[0-9a-f]{64}', h), 'invalid SHA-256')


def label(x):
    require(isinstance(x, str) and x.strip(), 'empty label')


def register(plan):
    fields(plan, 'id split model effort tools_sha256 evaluator_sha256 budget tasks')
    require(plan['split'] in ('development', 'heldout'), 'unknown split')
    for key in ('id', 'model', 'effort'):
        label(plan[key])
    for key in ('tools_sha256', 'evaluator_sha256'):
        check_hash(plan[key])
    b = plan['budget']
    fields(b, 'submissions wall_ms tokens cost_micro_usd')
    for key in (*USAGE, 'submissions'):
        integer(b[key], positive=key != 'cost_micro_usd')
    require(b['submissions'] >= 2, 'multi-attempt arms require at least two slots')
    require(type(plan['tasks']) is list and plan['tasks'], 'no tasks')
    names, inputs, slots = set(), set(), []
    for task in plan['tasks']:
        fields(task, 'id source license input_sha256 rubric_sha256 seeds')
        for key in ('id', 'source', 'license'):
            label(task[key])
        for key in ('input_sha256', 'rubric_sha256'):
            check_hash(task[key])
        require(task['id'] not in names, 'duplicate task')
        key = (task['input_sha256'], task['rubric_sha256'])
        require(key not in inputs, 'duplicate input/rubric pair')
        names.add(task['id'])
        inputs.add(key)
        seeds = task['seeds']
        require(type(seeds) is list and seeds, 'missing seeds')
        seen = set()
        for seed in seeds:
            integer(seed)
            require(seed not in seen, 'duplicate seed')
            seen.add(seed)
            for arm in ARMS:
                slots.append(dict(task=task['id'], seed=seed, arm=arm))
    return dict(protocol=PROTOCOL, scorer_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                plan=plan, slots=slots)


def binding(registry, slot, plan_hash):
    p = registry['plan']
    t = next(t for t in p['tasks'] if t['id'] == slot['task'])
    router = slot['arm'] == 'router'
    return dict(**slot, registry_sha256=plan_hash, input_sha256=t['input_sha256'],
                rubric_sha256=t['rubric_sha256'], evaluator_sha256=p['evaluator_sha256'],
                tools_sha256=p['tools_sha256'], model=None if router else p['model'],
                effort=None if router else p['effort'])


def review(report, candidate):
    fields(report, 'candidate_sha256 report_sha256 status drc_errors unconnected length_nm')
    check_hash(report['report_sha256'])
    require(report['candidate_sha256'] == candidate, 'reviewed wrong candidate')
    require(report['status'] in ('pass', 'reject', 'unknown'), 'invalid verdict')
    for k in ('drc_errors', 'unconnected', 'length_nm'):
        if report['status'] == 'unknown' and report[k] is None:
            continue
        integer(report[k])
    if report['status'] == 'pass':
        require(not report['drc_errors'] and not report['unconnected']
                and report['length_nm'] > 0, 'pass contradicts measurements')
    return tuple(report[k] for k in ('status', 'drc_errors', 'unconnected', 'length_nm'))


def score(row, expected, budget):
    fields(row, 'binding finish usage attempts review recheck')
    require(encode(row['binding']) == encode(expected), 'registry or version drift')
    arm = expected['arm']
    attempts = row['attempts']
    require(type(attempts) is list, 'invalid attempt log')
    limit = 1 if arm in ('router', 'single') else budget['submissions']
    finish = row['finish']
    require(finish in ('submitted', 'timeout', 'exhausted', 'unknown', 'error'), 'invalid finish')
    usage = row['usage']
    fields(usage, 'wall_ms tokens cost_micro_usd')
    for key in USAGE:
        integer(usage[key])
    require(arm != 'router' or not usage['tokens'], 'router used model tokens')
    eligible = []
    for index, a in enumerate(attempts, 1):
        fields(a, 'step candidate_sha256 trace_sha256 screen')
        integer(a['step'], True)
        require(a['step'] == index, 'nonconsecutive step')
        check_hash(a['trace_sha256'])
        check_hash(a['candidate_sha256'])
        require(a['screen'] in ('pass', 'reject', 'unknown'), 'invalid development check')
        if a['screen'] == 'pass':
            eligible.append(a['candidate_sha256'])
    # Choose before blind grading. No later submission can rescue a blind failure.
    reason = finish
    length = None
    if finish == 'submitted':
        require(eligible, 'submission without eligible candidate')
        primary = review(row['review'], eligible[0])
        reason = primary[0]
        if reason == 'pass':
            if (row['recheck'] is None or review(row['recheck'], eligible[0]) != primary
                    or row['recheck']['report_sha256'] == row['review']['report_sha256']):
                reason = 'unknown'
            else:
                length = primary[3]
        else:
            require(row['recheck'] is None, 'unexpected recheck')
    else:
        require(row['review'] is None and row['recheck'] is None, 'verdict on non-submission')
    if usage['wall_ms'] > budget['wall_ms']:
        reason = 'timeout'
    elif len(attempts) > limit or any(usage[k] > budget[k] for k in USAGE[1:]):
        reason = 'exhausted'
    return dict(outcome=reason, attempts=len(attempts), usage=usage,
                length_nm=length if reason == 'pass' else None,
                submission_sha256=digest(row))


def summarize(registry, pin, rows, final=False):
    require(digest(registry) == pin, 'registry digest mismatch')
    require(encode(register(registry['plan'])) == encode(registry), 'scorer or slot list changed')
    slots = {(s['task'], s['seed'], s['arm']): s for s in registry['slots']}
    actual = {}
    for row in rows:
        b = row['binding']
        integer(b['seed'])
        key = (b['task'], b['seed'], b['arm'])
        require(key in slots, f'unregistered slot {key}')
        require(key not in actual, f'duplicate submission {key}')
        actual[key] = score(row, binding(registry, slots[key], pin), registry['plan']['budget'])
    absent = 'missing' if final else 'pending'
    records = [dict(**slot, **actual.get(key, dict(outcome=absent))) for key, slot in slots.items()]
    groups = {}
    for arm in ARMS:
        group = [r for r in records if r['arm'] == arm]
        counts = Counter(r['outcome'] for r in group)
        passed = [r for r in group if r['outcome'] == 'pass']
        groups[arm] = dict(registered=len(group), counts=dict(counts),
                           pass_rate=counts['pass']/len(group) if final else None,
                           known_usage={k: sum(r['usage'][k] for r in group if 'usage' in r)
                                        for k in USAGE},
                           passed_length_nm=[r['length_nm'] for r in passed],
                           passed_cost_micro_usd=[r['usage']['cost_micro_usd'] for r in passed])
    pairs = []
    for task, seed, arm in slots:
        if arm != 'feedback':
            continue
        left, right = [actual.get((task,seed,a), {}).get('outcome', absent)
                       for a in ('independent','feedback')]
        bucket = {(True,True):'both_pass', (True,False):'independent_only',
                  (False,True):'feedback_only', (False,False):'neither_pass'}[left=='pass',right=='pass']
        if 'pending' in (left, right):
            bucket = 'pending'
        pairs.append(dict(task=task, seed=seed, independent=left, feedback=right, bucket=bucket,
                          decided={left, right} <= {'pass','reject'}))
    counts = Counter(p['bucket'] for p in pairs)
    definite = Counter(p['bucket'] for p in pairs if p['decided'])
    decisive_n = sum(definite.values())
    decided_delta = ((definite['feedback_only'] - definite['independent_only']) / decisive_n
                     if final and decisive_n else None)
    delta = (counts['feedback_only'] - counts['independent_only']) / len(pairs)
    pending = [] if final else [binding(registry, s, pin) for key, s in slots.items() if key not in actual]
    return dict(next_bindings=pending, protocol=PROTOCOL, split=registry['plan']['split'], registry_sha256=pin,
                phase='final' if final else 'progress', registered=len(slots), received=len(actual),
                groups=groups, pair_counts=dict(counts), decided_pair_counts=dict(definite),
                registered_pairs=len(pairs), decided_pairs=decisive_n,
                decided_feedback_minus_independent=decided_delta,
                feedback_minus_independent=delta if final else None, pairs=pairs, records=records,
                ledger_sha256=digest(rows))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    freeze = sub.add_parser('freeze')
    freeze.add_argument('plan', type=Path)
    summary = sub.add_parser('summary')
    summary.add_argument('registry', type=Path)
    summary.add_argument('ledger', type=Path)
    summary.add_argument('--pin', required=True)
    summary.add_argument('--final', action='store_true')
    for action in (freeze, summary):
        action.add_argument('output', type=Path)
    args = p.parse_args()
    try:
        if args.command == 'freeze':
            result = register(parse(args.plan.read_text(encoding='utf8')))
        else:
            lines = args.ledger.read_text(encoding='utf8').splitlines()
            rows = [parse(line) for line in lines if line.strip()]
            result = summarize(parse(args.registry.read_text(encoding='utf8')), args.pin, rows, args.final)
        with args.output.open('xb') as f:
            f.write(encode(result))
        print(digest(result))
    except (ValueError, OSError, KeyError, TypeError, StopIteration) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
