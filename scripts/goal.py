"""Persist one RC search step per invocation. Does not activate a platform goal."""
import argparse
import contextlib
import hashlib
import json
import math
from pathlib import Path
import sys

from constraints import ROOT
from evaluate import dump, evaluate
from optimize import choose, prepare, trial


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evidence(out):
    # Detect accidental changes between turns, including changes to the evaluator.
    files = {str(p.relative_to(out)): digest(p) for p in out.rglob('*')
             if p.is_file() and p != out / 'checkpoint.json'}
    inputs = [*sorted((ROOT / 'scripts').glob('*.py')),
              ROOT / 'assets/filter.json', ROOT / 'assets/rc-contract.json']
    return dict(files=files, code={str(p.relative_to(ROOT)): digest(p) for p in inputs})


def decide(goal, rows, final=None):
    best = choose(goal['baseline_mm'], rows)
    status = 'continue'
    if any(t['status'] not in ('pass', 'reject') for t in rows):
        status = 'needs_review'
    elif best and best['length_mm'] <= goal['target_mm']:
        status = 'recheck'
        if final is not None:
            valid = (final['status'] == 'pass' and final['length_mm'] == best['length_mm']
                     and final['kicad'] == goal['kicad'])
            status = 'achieved' if valid else 'needs_review'
    elif len(rows) >= goal['budget']:
        status = 'exhausted'
    return dict(status=status, tested=len(rows), budget=goal['budget'],
                baseline_mm=goal['baseline_mm'], target_mm=goal['target_mm'],
                best_id=best['id'] if best else None, best_mm=best['length_mm'] if best else None,
                selected=best['path'] if status == 'achieved' else None)


def load_state(out):
    saved = read(out / 'checkpoint.json')
    if evidence(out) != saved['evidence']:
        raise ValueError('Inputs or artifacts changed, or step interrupted. Inspect before restarting.')
    goal = read(out / 'goal.json')
    ranked = read(out / 'screen.json')
    rows = [read(out / f"trial-{p['id']:03d}/result.json") for p in ranked[:saved['tested']]]
    final = out / 'final/evaluation.json'
    status = decide(goal, rows, read(final) if final.is_file() else None)
    if status != saved['progress']:
        raise ValueError('Checkpoint and results disagree')
    return goal, ranked, rows, status, saved['evidence']


def checkpoint(out, prior, goal, rows, final=None):
    current = evidence(out)
    if (prior['code'] != current['code'] or
            any(current['files'].get(k) != v for k, v in prior['files'].items())):
        raise ValueError('Inputs changed during step. Preserve this run for review.')
    progress = decide(goal, rows, final)
    temp = out / 'checkpoint.new'
    dump(temp, dict(progress=progress, tested=len(rows), evidence=current))
    temp.replace(out / 'checkpoint.json')
    return progress


def run(args):
    out = args.out.resolve()
    if args.action == 'init':
        if not (math.isfinite(args.target_mm) and args.target_mm > 0 and 1 <= args.budget <= 100):
            raise ValueError('Require positive finite target and budget 1..100')
        out.mkdir(parents=True)
        prior = evidence(out)
        base, _ = prepare(out, args.libs.resolve())
        if args.target_mm >= base['length_mm']:
            raise ValueError('Target must be shorter than baseline')
        goal = dict(target_mm=args.target_mm, budget=args.budget,
                    baseline_mm=base['length_mm'], kicad=base['kicad'])
        dump(out / 'goal.json', goal)
        return checkpoint(out, prior, goal, [])
    goal, ranked, rows, status, prior = load_state(out)
    if args.action == 'status':
        return status
    if status['status'] == 'continue':
        row = trial(out, ranked[len(rows)])
        return checkpoint(out, prior, goal, rows + [row])
    if status['status'] == 'recheck':
        best = choose(goal['baseline_mm'], rows)
        final = evaluate(out / best['path'], out / 'final')
        return checkpoint(out, prior, goal, rows, final)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    for name in ('init', 'status', 'step'):
        command = actions.add_parser(name)
        command.add_argument('out', type=Path)
        if name == 'init':
            command.add_argument('--target-mm', type=float, required=True)
            command.add_argument('--budget', type=int, required=True)
            command.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    args = parser.parse_args()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            status = run(args)
    except Exception as exc:
        status = dict(status='needs_review', error=str(exc), selected=None)
    print(json.dumps(status, ensure_ascii=False))
    return {'achieved': 0, 'continue': 10, 'recheck': 11, 'exhausted': 1, 'needs_review': 2}[status['status']]


if __name__ == '__main__':
    sys.exit(main())
