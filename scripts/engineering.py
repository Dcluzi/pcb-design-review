"""Local path regression, not a full DeepPCB grade. See references/deeppcb.md."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys

import board
from evaluate import dump

PROFILE = Path(__file__).resolve().parents[1] / 'assets/glasgow.json'
TOOL_SHA = 'd7d35bd81d10c5191c31745b1898fc3a3896f2c5110aa64facbdeffbd66e6f35'


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unexpected dependency version: {path.name}')


def sources(root, spec):
    if not spec['required'] or not spec['fixed'] or not spec['paths']:
        raise ValueError('Incomplete profile')
    for rule in spec['paths']:
        if (len(rule['pads']) != 2 or len(set(rule['pads'])) != 2 or
                not all(re.fullmatch(r'[A-Za-z0-9_]+\.[A-Za-z0-9_]+', p) for p in rule['pads']) or
                type(rule['max_mm']) not in (int, float) or not math.isfinite(rule['max_mm']) or
                rule['max_mm'] <= 0 or type(rule['max_vias']) is not int or rule['max_vias'] < 0):
            raise ValueError('Invalid path constraint')
    tool = root / 'verifier/tools/measure.py'
    pcb = root / spec['reference']
    verify(tool, TOOL_SHA)
    verify(pcb, spec['pcb_sha256'])
    verify(pcb.with_suffix('.kicad_pro'), spec['pro_sha256'])
    return tool, pcb


def run(args, log):
    proc = subprocess.run(args, capture_output=True, text=True, timeout=120)
    log.write_text(proc.stdout + '\n--- stderr ---\n' + proc.stderr, encoding='utf8')
    if proc.returncode:
        raise ValueError(f'{log.name} exited {proc.returncode}')
    return proc.stdout


def drc(pcb):
    report = pcb.parent / 'drc.json'
    run(['kicad-cli', 'pcb', 'drc', '--refill-zones', '--severity-all', '--all-track-errors',
         '--format', 'json', '--units', 'mm', '-o', report, pcb], report.with_suffix('.log'))
    data = read(report)
    if data['kicad_version'] != board.k.GetBuildVersion() or data['coordinate_units'] != 'mm':
        raise ValueError('CLI/bindings or units mismatch')
    if not {'error','warning','exclusion'} <= set(data['included_severities']):
        raise ValueError('Incomplete DRC')
    return data


def identity(v):
    items = [(i.get('uuid'), i.get('pos')) for i in v['items']]
    return json.dumps([v['type'], v['severity'], v.get('excluded', False), items], sort_keys=True)


def delta(before, after):
    old = Counter(map(identity, before['violations']))
    new = Counter(map(identity, after['violations']))
    return dict(added=list((new-old).elements()), removed=list((old-new).elements()),
                unconnected=len(after['unconnected_items']),
                counts=dict(Counter(v['severity'] for v in after['violations'])),
                ignored=sorted(i['key'] for i in after['ignored_checks']))


def measure(tool, pcb, pads, log):
    text = run([sys.executable, '-I', '-B', tool, pcb, 'path', *pads], log)
    route = re.findall(r'along the copper: ([0-9.]+) mm, through (\d+) vias?', text)
    centre = re.findall(r'straight line between the pad centres: ([0-9.]+) mm', text)
    if len(route) != 1 or len(centre) != 1:
        raise ValueError('No unambiguous track path. Inspect DRC and possible zone connections.')
    return dict(pads=pads, length_mm=float(route[0][0]), vias=int(route[0][1]),
                direct_mm=float(centre[0]))


def scope(original, candidate, spec):
    # Conservative file-level contract. No reserialization outside one edit window.
    prefix, suffix = window(original, spec)
    if not candidate.startswith(prefix) or not candidate.endswith(suffix):
        return False
    region = candidate[len(prefix):len(candidate)-len(suffix)]
    point = r'-?\d+(?:\.\d+)? -?\d+(?:\.\d+)?'
    pattern = (r'\t\(segment\n\t\t\(start ' + point + r'\)\n\t\t\(end ' + point +
               r'\)\n\t\t\(width ' + re.escape(str(spec['width_mm'])) +
               r'\)\n\t\t\(layer "' + re.escape(spec['layer']) +
               r'"\)\n\t\t\(net "' + re.escape(spec['net']) +
               r'"\)\n\t\t\(uuid "[0-9a-f-]{36}"\)\n\t\)\n')
    if not re.fullmatch('(?:' + pattern + ')+', region):
        return False
    old = original[len(prefix):len(original)-len(suffix)]
    endpoints = r'\((?:start|end) (' + point + r')\)'
    pts = re.findall(endpoints, region)
    ids = re.findall(r'\(uuid "([^"]+)"', region)
    return ([pts[0], pts[-1]] == re.findall(endpoints, old)
            and pts[1:-1:2] == pts[2::2]
            and len(set(pts[::2] + [pts[-1]])) == len(ids) + 1
            and len(set(ids)) == len(ids)
            and all(candidate.count(uid) == 1 for uid in ids))


def window(text, spec):
    marker = '(uuid "' + spec['editable_segment'] + '")'
    if text.count(marker) != 1:
        raise ValueError('Ambiguous edit window')
    i = text.index(marker)
    return text[:text.rindex('\t(segment\n', 0, i)], text[text.index('\n\t)\n', i)+4:]


def evaluate(root, candidate, out, spec):
    out.mkdir(parents=True)
    result = dict(status='unknown', profile=spec['id'], failures=[], measurements=[])
    errors = result['failures']
    try:
        tool, ref = sources(root, spec)
        copies = []
        for name, source in [('base', ref), ('trial', candidate)]:
            target = out / name / ref.name
            target.parent.mkdir()
            if source.with_suffix('.kicad_dru').exists():
                raise ValueError('External rules unsupported')
            verify(source.with_suffix('.kicad_pro'), spec['pro_sha256'])
            shutil.copyfile(source, target)
            shutil.copyfile(source.with_suffix('.kicad_pro'), target.with_suffix('.kicad_pro'))
            copies.append(target)
        base, trial = copies
        if not scope(base.read_text(), trial.read_text(), spec):
            errors.append('edit_scope')
        b = board.k.LoadBoard(str(trial))
        for refname in spec['required']:
            part = b.FindFootprintByReference(refname)
            if not part or part.IsDNP() or part.IsExcludedFromBOM():
                errors.append('population:' + refname)
        for refname in spec['fixed']:
            part = b.FindFootprintByReference(refname)
            if not part or not part.IsLocked() or board.xy(part.GetPosition()) != spec['fixed'][refname]:
                errors.append('anchor:' + refname)
        before, after = drc(base), drc(trial)
        diff = result['drc'] = delta(before, after)
        result['kicad'] = after['kicad_version']
        if diff['added'] or diff['counts'].get('error') or diff['unconnected']:
            errors.append('drc')
        if diff['ignored'] != sorted(i['key'] for i in before['ignored_checks']):
            errors.append('rule_drift')
        for idx, rule in enumerate(spec['paths']):
            values = measure(tool, trial, rule['pads'], out / f'path-{idx}.log')
            result['measurements'].append(dict(**rule, **{k:v for k,v in values.items() if k != 'pads'}))
            if values['length_mm'] > rule['max_mm']:
                errors.append(f'path_length:{idx}')
            if values['vias'] > rule['max_vias']:
                errors.append(f'vias:{idx}')
        result['status'] = 'reject' if errors else 'pass'
    except Exception as exc:
        result['error'] = str(exc)
        if errors:
            result['status'] = 'reject'
    dump(out / 'evaluation.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('deeppcb', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--profile', type=Path, default=PROFILE)
    args = parser.parse_args()
    try:
        report = evaluate(args.deeppcb.resolve(), args.candidate.resolve(), args.out.resolve(), read(args.profile))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, ensure_ascii=False))
    sys.exit({'pass': 0, 'reject': 1, 'unknown': 2}[report['status']])
