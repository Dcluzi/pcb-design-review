"""Bounded regression on a synthetic detour in a fixed Glasgow reference copy."""
import argparse
import json
from pathlib import Path
import shutil
import uuid

from engineering import PROFILE, evaluate, read, sources, window
from evaluate import dump
from goal import digest, evidence


def detour(source, dest, spec, offset_um):
    # Controlled edit for this fixture only. Integer micrometres avoid cumulative drift.
    prefix, suffix = window(source.read_text(), spec)
    x, y = 92570, 80870
    points = [(x, y), (x-offset_um, y-offset_um), (x-offset_um, 79000+offset_um),
              (x, 79000), (x, 77720)]
    segments = []
    for i, ((a,b), (c,d)) in enumerate(zip(points, points[1:])):
        uid = uuid.uuid5(uuid.UUID(spec['editable_segment']), f'{offset_um}/{i}')
        segments.append(f'\t(segment\n\t\t(start {a/1000:g} {b/1000:g})\n'
                        f'\t\t(end {c/1000:g} {d/1000:g})\n\t\t(width 0.15)\n'
                        f'\t\t(layer "F.Cu")\n\t\t(net "{spec["net"]}")\n'
                        f'\t\t(uuid "{uid}")\n\t)\n')
    dest.parent.mkdir()
    dest.write_text(prefix + ''.join(segments) + suffix, encoding='utf8')
    shutil.copyfile(source.with_suffix('.kicad_pro'), dest.with_suffix('.kicad_pro'))


def decision(rows, budget, final):
    if not rows:
        return 'continue'
    last = rows[-1]
    if last['status'] == 'pass':
        if final is None:
            return 'recheck'
        return 'achieved' if last == final else 'needs_review'
    if last.get('error') or last['status'] != 'reject' or last['failures'] != ['path_length:0']:
        return 'needs_review'
    return 'exhausted' if len(rows) >= budget else 'continue'


def summary(rows, final, budget, original):
    status = decision(rows, budget, final)
    return dict(status=status, budget=budget, tested=len(rows),
                    history=[dict(status=r['status'], failures=r['failures'],
                                  lengths_mm=[m['length_mm'] for m in r['measurements']]) for r in rows],
                    selected=f'trial-{len(rows)}/project/{original.name}' if status == 'achieved' else None)


def step(root, out, action, budget):
    spec = read(PROFILE)
    _, original = sources(root, spec)
    state = out / 'checkpoint.json'
    if action == 'init':
        if budget is None or not 1 <= budget <= 4:
            raise ValueError('Set --budget 1..4')
        out.mkdir(parents=True)
        dump(out / 'policy.json', dict(profile_sha=digest(PROFILE), budget=budget))
        initial = evidence(out)
        rows, final = [], None
    else:
        if budget is not None:
            raise ValueError('Budget can only be set during init')
        saved = read(state)
        initial = evidence(out)
        policy = read(out / 'policy.json')
        if initial != saved['evidence'] or policy['profile_sha'] != digest(PROFILE):
            raise ValueError('Evidence or policy changed')
        budget = policy['budget']
        rows = [read(p) for p in sorted(out.glob('trial-*/review/evaluation.json'))]
        end = out / 'final/evaluation.json'
        final = read(end) if end.exists() else None
        status = decision(rows, budget, final)
        if summary(rows, final, budget, original) != {k:v for k,v in saved.items() if k != 'evidence'}:
            raise ValueError('Inconsistent checkpoint')
        if action == 'status' or status not in ('continue','recheck'):
            return {k:v for k,v in saved.items() if k != 'evidence'}
        if status == 'continue':
            folder = out / f'trial-{len(rows)+1}'
            folder.mkdir()
            offset = 800 // (2 ** len(rows))
            dump(folder / 'action.json', dict(offset_um=offset,
                 reason='injected_detour' if not rows else rows[-1]['failures'][0]))
            candidate = folder / 'project' / original.name
            detour(original, candidate, spec, offset)
            rows.append(evaluate(root, candidate, folder / 'review', spec))
        else:
            final = evaluate(root, out / f'trial-{len(rows)}/project' / original.name, out / 'final', spec)
    current = evidence(out)
    if (initial['code'] != current['code'] or read(out / 'policy.json')['profile_sha'] != digest(PROFILE)
            or any(current['files'].get(p) != h for p,h in initial['files'].items())):
        raise ValueError('Inputs changed during step')
    progress = summary(rows, final, budget, original)
    tmp = out / 'checkpoint.new'
    dump(tmp, dict(**progress, evidence=current))
    tmp.replace(state)
    return progress


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['init','step','status'])
    parser.add_argument('deeppcb', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--budget', type=int)
    args = parser.parse_args()
    try:
        result = step(args.deeppcb.resolve(), args.out.resolve(), args.action, args.budget)
    except Exception as exc:
        result = dict(status='needs_review', selected=None, error=str(exc))
    print(json.dumps(result))
    raise SystemExit({'achieved':0, 'continue':10, 'recheck':11, 'exhausted':1, 'needs_review':2}[result['status']])
