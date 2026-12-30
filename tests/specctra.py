"""RC-only KiCad DSN/SES boundary check. No solver or network access."""
import argparse
from pathlib import Path
import re

import pcbnew as k
from regression import build, require
from evaluate import evaluate, read_board, snapshot


def replay(dsn, skip=None):
    # Narrow parser for this fixture's unquoted single-layer wires only.
    text = dsn.read_text()
    wires = re.findall(r'\(wire (\(path F\.Cu [0-9. \n-]+\))\(net (/\w+)\)\(type route\)\)', text)
    require(len(wires) == text.count('(wire ') > 0 and '(unit um)' in text, 'unexpected DSN')
    nets = {}
    for path, net in wires:
        nets.setdefault(net, []).append(f'(wire {path} (type route))')
    require(set(nets) == {'/IN', '/OUT', '/GND'}, nets.keys())
    groups = ''.join(f'(net {n} {" ".join(items)})' for n, items in nets.items() if n != skip)
    return ('(session filter (base_design filter.dsn) (routes (resolution um 1) '
            f'(library_out) (network_out {groups})))')


def geometry(data):
    return sorted((t['net'], t['layer'], t['width_mm'], sorted([t['start'], t['end']]))
                  for t in data['tracks'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    p.add_argument('--ses', type=Path, help='Also check an externally routed session for this RC only')
    args = p.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    build(out / 'source', args.libs)
    pro = out / 'source/filter.kicad_pro'
    pcb = pro.with_suffix('.kicad_pcb')
    baseline = evaluate(pro, out / 'base')
    require(baseline['status'] == 'pass', baseline)
    before = read_board(pcb)
    b = k.LoadBoard(str(pcb))
    routed = out / 'routed.dsn'
    require(k.ExportSpecctraDSN(b, str(routed)), 'export')
    for t in list(b.GetTracks()):
        require(not t.IsLocked(), 'locked trace')
        b.Delete(t)
    blank = out / 'filter.dsn'
    require(k.ExportSpecctraDSN(b, str(blank)), 'unrouted export')
    require('(wire ' not in blank.read_text(), 'copper not cleared')
    cases = [('roundtrip', replay(routed)), ('missing', replay(routed, '/IN'))]
    if args.ses:
        cases.append(('external', args.ses.read_text()))
    for name, content in cases:
        project = snapshot(pro, out / name)
        target = project.with_suffix('.kicad_pcb')
        ses = out / f'{name}.ses'
        ses.write_text(content)
        trial = k.LoadBoard(str(target))
        for t in list(trial.GetTracks()):
            trial.Delete(t)
        require(k.ImportSpecctraSES(trial, str(ses)), 'import')
        require(k.SaveBoard(str(target), trial, True), 'save')
        after = read_board(target)
        for field in ('edges', 'copper_layers', 'zones', 'footprints', 'variant'):
            require(before[field] == after[field], field)
        require(pro.read_bytes() == project.read_bytes(), 'project settings')
        result = evaluate(project, out / ('review-' + name))
        print(name, result['status'], result.get('nets_mm'), result['failures'], flush=True)
        if name == 'missing':
            require(result['status'] == 'reject' and
                    any('unconnected_items:' in e for e in result['failures']), result)
        else:
            require(result['status'] == 'pass', result)
            if name == 'roundtrip':
                require(geometry(before) == geometry(after), 'geometry drift')
                require(result['nets_mm'] == baseline['nets_mm'], 'length drift')


if __name__ == '__main__':
    main()
