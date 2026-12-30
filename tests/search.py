"""End-to-end search, independent readback, and rejection of misleading scores."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from compare import compare, load
from optimize import choose
from regression import require


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--libs', type=Path, default=Path('/usr/share/kicad'))
    args = ap.parse_args()
    out = args.out.resolve()
    cmd = [sys.executable, '-B', ROOT / 'scripts/optimize.py', out, '--libs', args.libs]
    subprocess.run(cmd, check=True)
    report = read(out / 'search.json')
    pool = read(out / 'screen.json')
    require(len({json.dumps(p['pose'], sort_keys=True) for p in pool}) == len(pool) == 100, 'pool')
    require([p['estimate_mm'] for p in pool] == sorted(p['estimate_mm'] for p in pool), 'rank')
    trials = report['trials']
    require([p['id'] for p in trials] == [p['id'] for p in pool[:3]], 'shortlist')
    require(report['status'] == 'improved' and report['baseline_mm'] == 38.108829, report)
    winner = report['selected']
    require(winner['status'] == 'pass' and winner['length_mm'] == 14.642742, winner)
    require(winner['length_mm'] == min(p['length_mm'] for p in trials if p['status'] == 'pass'), trials)
    baseline = out / 'baseline/filter.kicad_pro'
    final = out / winner['path']
    for ext in ('.kicad_pro', '.kicad_sch'):
        require(baseline.with_suffix(ext).read_bytes() == final.with_suffix(ext).read_bytes(), ext)
    old, new = (load(p.with_suffix('.kicad_pcb')) for p in (baseline, final))
    diff = compare(old, new)
    require(not any(diff[k] for k in ['settings', 'added', 'removed']), diff)
    require(set(diff['edited']) == {'R1', 'C1'}, diff['edited'])
    require(all(set(p) <= {'xy', 'deg', 'pads'} for p in diff['edited'].values()), diff['edited'])
    require(all(t['width_mm'] == 0.25 and t['layer'] == 'F.Cu' for t in new[2]), 'trace geometry')
    require(round(sum(t['length_mm'] for t in new[2]), 6) == winner['length_mm'], 'length')
    fake = [dict(id=0, length_mm=0, status=s) for s in ('unknown', 'reject')]
    require(choose(winner['length_mm'], fake + [winner]) is None, 'equal/invalid is not improved')
    require(choose(report['baseline_mm'], fake + [winner]) == winner, 'invalid win')
    again = subprocess.run(cmd, capture_output=True)
    require(again.returncode == 2 and read(out / 'search.json') == report, 'output overwrite')
    print('PASS: search, independent comparison, ineligible scores and overwrite protection')


if __name__ == '__main__':
    main()
