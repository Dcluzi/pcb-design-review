"""Regression with a separately obtained DeepPCB checkout. No network calls."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from engineering import PROFILE, read, sources, window
from regression import require
from path_goal import decision


def invoke(script, code, *args):
    p = subprocess.run([sys.executable, '-B', ROOT / 'scripts' / script, *args],
                       text=True, capture_output=True, timeout=420)
    require(p.returncode == code, (args, code, p.returncode, p.stdout[-600:], p.stderr[-600:]))
    return json.loads(p.stdout)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('deeppcb', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    root, out = args.deeppcb.resolve(), args.out.resolve()
    out.mkdir(parents=True)
    profile = read(PROFILE)
    _, ref = sources(root, profile)
    text = ref.read_text()
    i = text.index('(property "Reference" "D17"')
    prefix, suffix = window(text, profile)
    for name, data, failure in [
        ('base', text, None),
        ('dnp', text[:i]+text[i:].replace('(attr smd)', '(attr smd dnp)', 1), 'population:D17'),
        ('wrong', text.replace('CDSOD323-T36S', 'WRONG_PART', 1), 'edit_scope'),
        ('move', text.replace('(at 92.57 77.72 90)', '(at 92.47 77.72 90)', 1), 'anchor:J2'),
        ('open', prefix+suffix, 'drc'),
        ('missing', text, 'unknown'), ('rules', text, 'unknown')
    ]:
        pcb = out / name / ref.name
        pcb.parent.mkdir()
        pcb.write_text(data)
        pro = pcb.with_suffix('.kicad_pro')
        if name != 'missing':
            shutil.copyfile(ref.with_suffix('.kicad_pro'), pro)
        if name == 'rules':
            pro.write_text('{}')
        code = 2 if failure == 'unknown' else int(bool(failure))
        r = invoke('engineering.py', code, root, pcb, pcb.parent / 'review')
        require(r['status'] == ['pass','reject','unknown'][code], name)
        if code == 1:
            require(failure in r['failures'], r)
        if name == 'base':
            require(r['measurements'][0]['length_mm'] == 5.84, r)
        print(name, r['status'], r['failures'], flush=True)

    invalid = invoke('engineering.py', 2, out / 'absent-tool', ref, out / 'missing-tool')
    require(invalid['status'] == 'unknown', invalid)
    for r in [invalid, read(out / 'move/review/evaluation.json'),
              read(out / 'open/review/evaluation.json')]:
        require(decision([r], 4, None) == 'needs_review', r)
    good = read(out / 'base/review/evaluation.json')
    require(decision([good], 4, invalid) == 'needs_review', 'final disagreement')

    def action(folder, cmd, expected, code, *opts):
        r = invoke('path_goal.py', code, cmd, root, out / folder, *opts)
        require(r['status'] == expected and bool(r['selected']) == (code == 0), r)
        print(folder, cmd, expected, flush=True)
        return r

    action('short', 'init', 'continue', 10, '--budget', '1')
    action('short', 'step', 'exhausted', 1)
    action('short', 'step', 'exhausted', 1)
    action('series', 'init', 'continue', 10, '--budget', '4')
    for n, length in enumerate([6.50, 6.17, 6.00, 5.92], 1):
        action('series', 'status', 'continue', 10)
        action('series', 'step', 'continue' if n < 4 else 'recheck', 10 if n < 4 else 11)
        r = read(out / 'series' / f'trial-{n}/review/evaluation.json')
        m = r['measurements'][0]
        require((m['direct_mm'], m['length_mm'], m['vias']) == (5.34, length, 0), r)
        require(r['failures'] == (['path_length:0'] if n < 4 else []), r)
        require(not r['drc']['added'] and not r['drc']['unconnected'], r)
    result = action('series', 'step', 'achieved', 0)
    require(action('series', 'status', 'achieved', 0) == result, result)
    shutil.copytree(out / 'series', out / 'tampered')
    damaged = out / 'tampered' / result['selected']
    damaged.write_text('changed after verification')
    action('tampered', 'status', 'needs_review', 2)
    print('PASS: local contracts, feedback, budget, recheck and evidence drift')
    sources(root, profile)


if __name__ == '__main__':
    main()
