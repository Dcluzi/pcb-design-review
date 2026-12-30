"""Evaluate one bundled RC project copy. Exit 0 pass, 1 reject, 2 unknown."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from constraints import CONTRACT, ROOT, check_audit, check_board, check_exports


def dump(path, data):
    with path.open('x', encoding='utf8') as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write('\n')


def snapshot(project, dest):
    if project.suffix != '.kicad_pro' or not project.is_file():
        raise ValueError('Provide an RC .kicad_pro file')
    if project.with_suffix('.kicad_dru').exists():
        raise ValueError('Custom rules outside RC fixture scope')
    dest.mkdir()
    for item in [project, project.with_suffix('.kicad_pcb'), project.with_suffix('.kicad_sch'),
                 project.parent / 'fp-lib-table', project.parent / 'sym-lib-table']:
        shutil.copyfile(item, dest / item.name)
    return dest / project.name


def read_board(path):
    import board
    k = board.k
    b = k.LoadBoard(str(path))
    data = board.info(b)
    data['zones'] = len(b.Zones())
    edges = []
    for d in b.GetDrawings():
        if d.GetLayer() == k.Edge_Cuts:
            if not isinstance(d, k.PCB_SHAPE) or d.GetShape() != k.SHAPE_T_SEGMENT:
                raise ValueError('Only segment outlines supported')
            edges.append(sorted([board.xy(d.GetStart()), board.xy(d.GetEnd())]))
    data['edges'] = sorted(edges)
    return data


def evaluate(project, out, *, guarded=False):
    out.mkdir(parents=True, exist_ok=False)
    report = dict(contract=CONTRACT['id'], status='unknown', failures=[], source=str(project))
    if guarded:
        report['contract'] += '-guarded-v1'
    errors = report['failures']
    try:
        copy = snapshot(project.resolve(), out / 'input')
        checks = out / 'checks'
        with (out / 'audit.log').open('x') as log:
            audit = subprocess.run([sys.executable, '-B', ROOT / 'scripts/audit.py', copy, checks],
                                   stdout=log, stderr=subprocess.STDOUT, timeout=420)
        if audit.returncode not in (0, 1):
            raise RuntimeError('Incomplete audit: inspect audit.log and checks/')
        summary = json.loads((checks / 'summary.json').read_text(encoding='utf8'))
        errors.extend(check_audit(summary))
        if audit.returncode == 1 and not errors:
            raise ValueError('Inconsistent audit verdict')
        data = read_board(copy.with_suffix('.kicad_pcb'))
        if data['version'] != summary['version'] or not data['version'].startswith('10.'):
            raise ValueError('Requires matching KiCad 10 CLI and pcbnew')
        if guarded:
            from rc_guard import inspect
            data['guard'] = report['guard'] = inspect(copy.with_suffix('.kicad_pcb'))
        dump(out / 'board.json', data)
        parts, findings, lengths = check_board(data, guarded=guarded)
        errors.extend(findings)
        report.update(kicad=data['version'], length_mm=round(sum(lengths.values()), 6),
                      nets_mm=lengths, counts=summary['counts'],
                      ignored={k: [i['key'] for i in v] for k, v in summary['ignored'].items()})
        for args, filename, ext in [
            (['sch', 'export', 'bom'], 'bom.csv', '.kicad_sch'),
            (['pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm'], 'pos.csv', '.kicad_pcb')
        ]:
            subprocess.run(['kicad-cli', *args, '--exclude-dnp', '-o', out / filename,
                            copy.with_suffix(ext)], check=True, timeout=120, stdout=subprocess.PIPE)
        errors.extend(check_exports(out, parts))
        report['status'] = 'reject' if errors else 'pass'
    except (Exception, SystemExit) as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    dump(out / 'evaluation.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.project, args.out.resolve())
    except OSError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False))
    return {'pass': 0, 'reject': 1, 'unknown': 2}[result['status']]


if __name__ == '__main__':
    sys.exit(main())
