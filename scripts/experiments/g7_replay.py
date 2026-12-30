"""Import two historical G7 solves into a development-only G8 progress report."""
import argparse
from hashlib import sha256
from pathlib import Path

from g8 import binding, digest, encode, parse, register, require, summarize


def file_hash(path):
    return sha256(path.read_bytes()).hexdigest()


def load(root, name):
    src, check = root / name, root / (name + '-check')
    solved, verified = [parse((p / 'run.json').read_text(encoding='utf8')) for p in (src, check)]
    require(solved['mode'] == 'solve' and verified['mode'] == 'recheck', 'invalid phases')
    require(solved['guarded'] is (name == 'guarded'), 'wrong profile')
    require(solved['status'] == solved['result']['status'] == 'pass', 'requires successful G7 pair')
    for field in ('result', 'code', 'kicad', 'ses_sha256', 'guarded', 'status'):
        require(solved[field] == verified[field], 'G7 mismatch: ' + field)
    for key, expected in solved['evidence'].items():
        path = (src / key).resolve()
        require(src.resolve() in path.parents and file_hash(path) == expected, 'G7 drift: ' + key)
    for p, r in ((src, solved), (check, verified)):
        require(file_hash(p / 'filter.ses') == r['ses_sha256'], 'changed session')
        require(file_hash(p / 'filter.dsn') == r['dsn_sha256'], 'changed DSN')
        review = parse((p / 'review/evaluation.json').read_text(encoding='utf8'))
        review.pop('source')
        require(review == {k:v for k,v in r['result'].items() if k != 'geometry'}, 'review drift')
    return solved, verified


def replay(root, out):
    items = {name:load(root, name) for name in ('plain', 'guarded')}
    tasks, tools, evaluators = [], set(), set()
    for name, (r, _) in items.items():
        tools.add(digest([r['jar_sha256'], r['java'], r['kicad'], r['router']]))
        evaluators.add(digest(r['code']))
        tasks.append(dict(id=name, source='Dcluzi/pcb-design-review G7 RC development replay',
                          license='GPL-3.0-only', input_sha256=r['dsn_sha256'],
                          rubric_sha256=digest([r['result']['contract'], r['code']]),
                          seeds=[r['item_order_seed']]))
    require(len(tools) == len(evaluators) == 1, 'mixed G7 versions')
    plan = dict(id='g7-historical-replay', split='development', model='unused', effort='unused',
                tools_sha256=tools.pop(), evaluator_sha256=evaluators.pop(),
                budget=dict(submissions=2, wall_ms=90000, tokens=1, cost_micro_usd=0), tasks=tasks)
    registry = register(plan)
    pin = digest(registry)
    rows = []
    for slot in registry['slots']:
        if slot['arm'] != 'router':
            continue
        name = slot['task']
        r, v = items[name]
        candidate = r['ses_sha256']
        counts = r['result']['counts']
        require(not any(counts.values()) and not r['result']['failures'], 'conflicting G7 evidence')
        verdict = dict(status='pass', candidate_sha256=candidate, drc_errors=0,
                       unconnected=0, length_nm=round(r['result']['length_mm']*1_000_000))
        rows.append(dict(binding=binding(registry, slot, pin), finish='submitted',
                         usage=dict(wall_ms=round(r['solver_wall_s']*1000), tokens=0, cost_micro_usd=0),
                         attempts=[dict(step=1, candidate_sha256=candidate, screen='pass',
                                        trace_sha256=r['evidence']['router.log'])],
                         review=dict(verdict, report_sha256=file_hash(root/name/'run.json')),
                         recheck=dict(verdict, report_sha256=file_hash(root/(name+'-check')/'run.json'))))
    stats = summarize(registry, pin, rows)
    out.mkdir(parents=True)
    for name, obj in [('plan',plan), ('registry',registry), ('progress',stats)]:
        (out / (name+'.json')).write_bytes(encode(obj))
    (out / 'ledger.jsonl').write_bytes(b''.join(encode(r)+b'\n' for r in rows))
    print(pin)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    replay(args.root, args.out)
