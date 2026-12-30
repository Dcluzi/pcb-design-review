"""Known answers for paired accounting. Every row is synthetic."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts/experiments'))
import g8


def check(ok, msg):
    if not ok:
        raise AssertionError(msg)


def fail(fn, phrase):
    try:
        fn()
    except ValueError as exc:
        check(phrase in str(exc), str(exc))
        return
    raise AssertionError('unexpected acceptance: ' + phrase)


def examples():
    task = dict(id='mock-board', source='synthetic', license='GPL-3.0-only',
                input_sha256=g8.digest('input'), rubric_sha256=g8.digest('rubric'),
                seeds=list(range(1,7)))
    plan = dict(id='counts-only', split='development', model='mock-model-v1', effort='mock',
                tools_sha256=g8.digest('tools'), evaluator_sha256=g8.digest('checker'),
                budget=dict(submissions=2, wall_ms=1000, tokens=100, cost_micro_usd=100),
                tasks=[task])
    registry = g8.register(plan)
    pin = g8.digest(registry)
    rows = []
    expected = {
        'independent': ['pass','reject','pass','reject','timeout',None],
        'feedback': ['pass','reject','reject','pass','pass','exhausted'],
        'single': ['pass','unknown','error',None,None,None],
        'router': ['pass',None,None,None,None,None],
    }
    for slot in registry['slots']:
        seed, arm = slot['seed'], slot['arm']
        verdict = expected[arm][seed-1]
        if verdict is None:
            continue
        key = [arm,seed]
        candidate = g8.digest(key)
        review = recheck = None
        attempts = []
        finish = verdict
        if verdict in ('pass', 'reject'):
            finish = 'submitted'
            attempts = [dict(step=1, candidate_sha256=candidate, screen='pass', trace_sha256=g8.digest([key,1]))]
            review = dict(candidate_sha256=candidate, report_sha256=g8.digest([key,'primary']),
                          status=verdict, drc_errors=0, unconnected=0, length_nm=1_500_000)
            if verdict == 'pass':
                recheck = dict(review, report_sha256=g8.digest([key,'recheck']))
        rows.append(dict(binding=g8.binding(registry, slot, pin), finish=finish,
                         usage=dict(tokens=0 if arm=='router' else 50, wall_ms=1000, cost_micro_usd=0),
                         attempts=attempts, review=review, recheck=recheck))
    return registry, pin, rows


def main():
    reg, pin, rows = examples()
    def run(data, final=True):
        return g8.summarize(reg, pin, data, final)
    progress = run(rows, False)
    check(len(progress['next_bindings']) == 9 and progress['feedback_minus_independent'] is None,
          'premature conclusion')
    result = run(rows)
    check(result['received']==15 and result['registered']==24, 'denominator')
    check(result['groups']['independent']['counts']=={'missing':1,'timeout':1,'pass':2,'reject':2},
          'failed or missing results deleted')
    check(result['groups']['independent']['pass_rate']==2/6 and
          result['groups']['feedback']['pass_rate']==3/6, 'pass rates')
    check(result['pair_counts']==dict(both_pass=1,neither_pass=2,independent_only=1,feedback_only=2),
          'all pairs')
    check(result['decided_pair_counts']==dict(both_pass=1,neither_pass=1,independent_only=1,feedback_only=1),
          'decided pairs')
    check(result['feedback_minus_independent']==1/6, 'delta')
    check(result['decided_pairs']==4 and result['decided_feedback_minus_independent']==0, 'subset delta')
    check(run([])['decided_feedback_minus_independent'] is None, 'zero decided pairs')
    check(run(rows[::-1])['pairs']==result['pairs'], 'order dependence')
    check(run([])['groups']['feedback']['counts']=={'missing':6}, 'empty ledger')
    fail(lambda:run(rows+[rows[0]]), 'duplicate submission')
    fail(lambda:g8.parse('{"id":1,"id":2}'), 'duplicate JSON key')
    fail(lambda:g8.summarize(reg,'0'*64,rows), 'digest mismatch')
    plan = deepcopy(reg['plan'])
    plan['tasks'][0]['seeds'].append(1)
    fail(lambda:g8.register(plan), 'duplicate seed')
    for field in ('model','evaluator_sha256','tools_sha256','input_sha256','rubric_sha256','effort'):
        r = deepcopy(rows[1])
        r['binding'][field] = 'different'
        fail(lambda:run([r]), 'drift')
    r = deepcopy(rows[1])
    r['binding']['seed'] = 7
    fail(lambda:run([r]), 'unregistered')
    for field, outcome in [('tokens','exhausted'),('cost_micro_usd','exhausted'),('wall_ms','timeout')]:
        r = deepcopy(rows[1])
        r['usage'][field] = reg['plan']['budget'][field]+1
        check(run([r])['groups']['single']['counts'][outcome]==1, field)
    r = deepcopy(rows[1])
    r['usage']['tokens'] = True
    fail(lambda:run([r]), 'invalid count')
    for field in ('drc_errors','unconnected'):
        r = deepcopy(rows[1])
        r['review'][field] = 1
        fail(lambda:run([r]), 'contradicts')
    for second in (None, rows[1]['review'], dict(rows[1]['recheck'],length_nm=20)):
        r = dict(rows[1], recheck=second)
        check(run([r])['groups']['single']['counts']['unknown']==1, 'unsupported pass')
    r = deepcopy(rows[1])
    r['attempts'].append(dict(r['attempts'][0],step=2))
    check(run([r])['groups']['single']['counts']['exhausted']==1, 'single retry')
    r = deepcopy(rows[2])
    r['attempts'].insert(0, dict(r['attempts'][0],candidate_sha256='1'*64,screen='reject'))
    r['attempts'][1]['step'] = 2
    check(run([r])['groups']['independent']['counts']['pass']==1, 'second eligible')
    r['attempts'][0]['screen'] = 'pass'
    fail(lambda:run([r]), 'wrong candidate')
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/'plan').write_bytes(g8.encode(reg['plan']))
        (d/'ledger').write_bytes(b''.join(g8.encode(r)+b'\n' for r in rows))
        cli = [sys.executable, '-B', str(Path(g8.__file__).resolve())]
        def command(*args, ok=True):
            proc = subprocess.run(cli+list(args),cwd=d,text=True,capture_output=True,timeout=10)
            check(proc.returncode==(0 if ok else 2), proc.stderr)
            return proc.stdout.strip()
        check(command('freeze','plan','reg')==pin, 'freeze')
        command('freeze','plan','reg',ok=False)
        command('summary','reg','ledger','summary','--pin',pin,'--final')
        check(json.loads((d/'summary').read_text())==result,'cli')
        with (d/'ledger').open('ab') as f:
            f.write(g8.encode(rows[1]))
        command('summary','reg','ledger','bad','--pin',pin,'--final',ok=False)
        check(not (d/'bad').exists(), 'partial output')
    print('PASS: 24 synthetic slots, 15 received, 6 pairs, 4 decided, invalid inputs rejected')


if __name__ == '__main__':
    main()
