"""Generate and optimize only assets/filter.json. Never open an external design."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import board
from constraints import ROOT
from evaluate import dump, evaluate, snapshot
from placement import candidates
from routing import estimate, fanout


def place(b, pose):
    board.edit(b, {'place': pose})
    pads = {f.GetReference() + '.' + p.GetNumber(): board.xy(p.GetPosition())
            for f in b.GetFootprints() for p in f.Pads()}
    return fanout(pads)


def unrouted(path):
    # Only used for the fresh fixture built in this run. Preserve footprint UUIDs.
    b = board.k.LoadBoard(str(path))
    for t in list(b.GetTracks()):
        if t.IsLocked():
            raise ValueError('Locked trace')
        b.Delete(t)
    return b


def choose(baseline, tested):
    eligible = [row for row in tested if row['status'] == 'pass'
                and row['length_mm'] < baseline]
    return min(eligible, key=lambda row: (row['length_mm'], row['id']), default=None)


def prepare(out, libs):
    src = out / 'baseline'
    subprocess.run([sys.executable, '-B', ROOT / 'scripts/draft.py', ROOT / 'assets/filter.json',
                    src, '--symbols', libs / 'symbols', '--template', libs / 'template',
                    '--footprints', libs / 'footprints'], check=True, timeout=180, stdout=sys.stderr)
    project = src / 'filter.kicad_pro'
    base = evaluate(project, out / 'baseline-check')
    if base['status'] != 'pass':
        raise ValueError('Invalid baseline: see baseline-check/evaluation.json')
    pcb = project.with_suffix('.kicad_pcb')
    preview = unrouted(pcb)
    pool = []
    for idx, pose in enumerate(candidates(), 1):
        paths = place(preview, pose)
        pool.append(dict(id=idx, pose=pose, estimate_mm=estimate(paths), status='screened'))
    ranked = sorted(pool, key=lambda row: (row['estimate_mm'], row['id']))
    dump(out / 'screen.json', ranked)
    return base, ranked


def trial(out, candidate):
    project = out / 'baseline/filter.kicad_pro'
    pcb = project.with_suffix('.kicad_pcb')
    row = dict(candidate)
    folder = out / f"trial-{row['id']:03d}"
    folder.mkdir()
    copy = snapshot(project, folder / 'project')
    b = unrouted(pcb)
    routes = place(b, row['pose'])
    board.edit(b, {'routes': routes})
    dump(folder / 'plan.json', {'place': row['pose'], 'routes': routes})
    if not board.k.SaveBoard(str(copy.with_suffix('.kicad_pcb')), b, True):
        raise ValueError('Save failed')
    result = evaluate(copy, folder / 'review')
    row.update(status=result['status'], failures=result['failures'],
               length_mm=result.get('length_mm'), path=str(copy.relative_to(out)))
    if result['status'] == 'unknown':
        row['error'] = result['error']
    else:
        data = json.loads((folder / 'review/board.json').read_text(encoding='utf8'))
        actual = {p['ref']: [*p['xy'], p['deg']] for p in data['footprints']}
        for ref, (x, y, deg) in row['pose'].items():
            if actual[ref][:2] != [x, y] or (actual[ref][2] - deg) % 360:
                row['failures'].append(f'{ref}: placement readback')
                row['status'] = 'reject'
    dump(folder / 'result.json', row)
    return row


def run(out, libs, limit):
    base, ranked = prepare(out, libs)
    tested = []
    for candidate in ranked[:limit]:
        row = trial(out, candidate)
        tested.append(row)
        print(row['id'], row['status'], row['length_mm'], flush=True)
    best = choose(base['length_mm'], tested)
    status = 'improved' if best else 'no_improvement'
    if any(row['status'] == 'unknown' for row in tested):
        status = 'incomplete'
        best = None
    return dict(status=status, kicad=base['kicad'], screened=len(ranked), evaluated=len(tested),
                baseline_mm=base['length_mm'], selected=best, trials=tested,
                objective='shorter F.Cu segments in RC fixture, full checks only on shortlist')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    parser.add_argument('--verify', type=int, default=3, help='shortlist size 1..100')
    args = parser.parse_args()
    if not 1 <= args.verify <= 100:
        parser.error('Use --verify 1..100')
    out = args.out.resolve()
    try:
        out.mkdir(parents=True)
    except OSError as exc:
        parser.error(str(exc))
    try:
        report = run(out, args.libs.resolve(), args.verify)
    except Exception as exc:
        report = dict(status='incomplete', error=str(exc), selected=None)
    dump(out / 'search.json', report)
    print(json.dumps(report, ensure_ascii=False))
    return {'improved': 0, 'no_improvement': 1, 'incomplete': 2}[report['status']]


if __name__ == '__main__':
    sys.exit(main())
