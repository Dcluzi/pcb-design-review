"""Rebuild the RC fixtures and verify each verdict against an independent oracle."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pcbnew as k

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from constraints import check_audit
from evaluate import evaluate


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def build(folder, libs):
    subprocess.run([sys.executable, '-B', ROOT / 'scripts/draft.py', ROOT / 'assets/filter.json',
                    folder, '--symbols', libs / 'symbols', '--template', libs / 'template',
                    '--footprints', libs / 'footprints'], check=True)


def change(folder, case):
    sch = folder / 'filter.kicad_sch'
    path = folder / 'filter.kicad_pcb'
    b = k.LoadBoard(str(path))
    cap = b.FindFootprintByReference('C1')
    if case in ('B', 'C', 'wrong-value'):
        lines = sch.read_text(encoding='utf8').splitlines(keepends=True)
        idx, = [i for i, line in enumerate(lines) if line.startswith('(symbol (lib_id "Device:C")')]
        if case == 'wrong-value':
            lines[idx] = lines[idx].replace('"100n"', '"10n"')
            cap.SetValue('10n')
        else:
            lines[idx] = lines[idx].replace('(dnp no)', '(dnp yes)')
            cap.SetDNP(True)
            segment, = [t for t in b.GetTracks() if t.GetNetname() == '/GND'
                        and t.GetLength() == k.FromMM(8.225)]
            segment.SetWidth(k.FromMM(0.15 if case == 'B' else 0.22))
        sch.write_text(''.join(lines), encoding='utf8')
    elif case == 'moved':
        j = b.FindFootprintByReference('J1')
        j.SetPosition(k.VECTOR2I(k.FromMM(96), k.FromMM(87.46)))
    elif case == 'open':
        b.Delete(next(t for t in b.GetTracks() if t.GetNetname() == '/IN'))
    elif case == 'missing':
        sch.unlink()
        return
    else:
        raise ValueError(case)
    require(k.SaveBoard(str(path), b, True), 'SaveBoard failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    args = parser.parse_args()
    dest = args.out.resolve()
    dest.mkdir(parents=True)
    build(dest / 'A', args.libs.resolve())
    checks = {
        'A': ('pass', []),
        'B': ('reject', ['width 0.15', 'C1: PCB DNP', 'bom:', 'pos:', 'violations:']),
        'C': ('reject', ['C1: schematic DNP', 'C1: PCB DNP', 'bom:', 'pos:']),
        'wrong-value': ('reject', ['C1: schematic value', 'C1: PCB value']),
        'moved': ('reject', ['J1: fixed pose']),
        'open': ('reject', ['unconnected_items:']),
        'missing': ('unknown', [])
    }
    for case, (status, reasons) in checks.items():
        folder = dest / case
        if case != 'A':
            shutil.copytree(dest / 'A', folder)
            change(folder, case)
        before = {p.name: p.read_bytes() for p in folder.iterdir()}
        r = evaluate(folder / 'filter.kicad_pro', dest / ('check-' + case))
        require(before == {p.name: p.read_bytes() for p in folder.iterdir()}, 'input changed')
        print(case, r['status'], r.get('error', r['failures']), flush=True)
        require(r['status'] == status, r)
        for reason in reasons:
            require(any(reason in f for f in r['failures']), (reason, r))
        if case in ('A', 'C', 'wrong-value'):
            require(not any(r['counts'].values()), r)
        if case == 'A':
            require(r['length_mm'] == 38.108829, r)
            data = json.loads((dest / 'check-A/board.json').read_text())
            require(sum(len(p['pads']) for p in data['footprints']) == 7, data)
    summary = json.loads((dest / 'check-A/checks/summary.json').read_text())
    summary['ignored']['drc'].append({'key': 'track_width'})
    require(check_audit(summary), 'accepted a new ignored check')
    summary['parity'] = False
    try:
        check_audit(summary)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted incomplete report')
    print('PASS: seven project cases and two report checks')


if __name__ == '__main__':
    main()
