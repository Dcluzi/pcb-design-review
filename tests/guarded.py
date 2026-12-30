"""Negative controls for a solved, protected RC fixture, on disposable copies."""
import argparse
from pathlib import Path
import json

from regression import require
from board import k, vec
from evaluate import snapshot, evaluate
from freeroute import evidence, code_version


def mutate(pcb, case):
    b = k.LoadBoard(str(pcb))
    if case == 'unlock':
        for t in b.GetTracks():
            t.SetLocked(False)
    elif case == 'remove':
        b.Delete(b.Zones()[0])
    else:
        # Replace OUT, independently of the returned route. Join all three pins.
        for t in list(b.GetTracks()):
            if t.GetNetname() == '/OUT':
                b.Delete(t)
        y = dict(cross=90, edge=91.05, tangent=91.1, clear=91.35)[case]
        corner, branch = (95 + y - 90, y), (102, y)
        path = [(95, 90), corner, branch, (102, 88.285)]
        pairs = list(zip(path, path[1:])) + [(branch, (102, 91.765)), ((102, 91.765), (109, 91.765))]
        for a, c in pairs:
            if a == c:
                continue
            t = k.PCB_TRACK(b)
            t.SetLayer(k.F_Cu)
            t.SetNet(b.FindNet('/OUT'))
            t.SetWidth(k.FromMM(0.2))
            t.SetStart(vec(a))
            t.SetEnd(vec(c))
            b.Add(t)
    require(k.SaveBoard(str(pcb), b, True), 'save failed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('solved', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    src, dest = args.solved.resolve(), args.out.resolve()
    session = json.loads((src / 'run.json').read_text())
    require(session['guarded'] and session['status'] == 'pass' and session['mode'] == 'solve'
            and session['evidence'] == evidence(src) and session['code'] == code_version(), 'need valid solve')
    dest.mkdir(parents=True)
    for case, failure in [('unlock', 'locked_copper'), ('remove', 'keepout_definition'),
                          ('cross', 'keepout_contact:/OUT'), ('edge', 'keepout_contact:/OUT'),
                          ('tangent', 'keepout_contact:/OUT'), ('clear', None)]:
        project = snapshot(src / 'candidate/filter.kicad_pro', dest / case)
        mutate(project.with_suffix('.kicad_pcb'), case)
        r = evaluate(project, dest / ('check-' + case), guarded=True)
        print(case, r['status'], r.get('failures'), r.get('guard', {}).get('gap_mm'), flush=True)
        require(r['status'] == ('reject' if failure else 'pass'), r)
        require(not r['counts']['unconnected_items'], r)
        if failure:
            require(failure in r['failures'], r)
        if case in ('cross', 'edge'):
            require(r['counts']['violations'].get('error', 0) > 0, r)
        if case in ('clear', 'tangent', 'edge'):
            expected = dict(clear=0.25, tangent=0.0, edge=-0.05)[case]
            require(r['guard']['gap_mm'] == expected, r)
    require(session['evidence'] == evidence(src), 'source changed')


if __name__ == '__main__':
    main()
